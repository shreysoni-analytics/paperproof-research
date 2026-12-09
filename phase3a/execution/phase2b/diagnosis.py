"""Tie each plausible failure mechanism to an observed element or ancestor."""
from dataclasses import asdict, dataclass
import re

from shared import HERE

DOM = (HERE/'dom_evidence.js').read_text(encoding='utf-8')


@dataclass(frozen=True, order=True)
class Action:
    op: str
    path: str
    value: str = ''


def collect(page, source_id):
    from inventory import inventory
    screen = page.evaluate(DOM,None)
    page.emulate_media(media='print')
    printed = page.evaluate(DOM,None)
    page.emulate_media(media='screen')
    units = inventory(page,source_id)
    paths = {u['path'] for u in units}
    for path in list(paths):
        while '/' in path:
            path = path.rsplit('/',1)[0]
            paths.add(path)
    revealed = page.evaluate(DOM,sorted(paths))
    return units,{path:{'screen':screen.get(path,{}),'print':printed.get(path,{}),
                        'revealed':revealed.get(path,{})} for path in sorted(paths)}


def brightness(css):
    channels = re.findall(r'\d+(?:\.\d+)?',css)
    if len(channels) not in (3,4) or (len(channels)==4 and float(channels[-1])!=1):
        return None
    values = [float(c)/255 for c in channels[:3]]
    scaled = [x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in values]
    return sum(x*y for x,y in zip(scaled,(.2126,.7152,.0722)))


def diagnoses(unit, finding, context):
    if finding['status']=='verified':
        return []
    path = unit['path']
    snapshots = context[path]
    screen, printed = snapshots['screen'], snapshots['print']
    causes = []

    def record(cause, responsible, confidence, evidence, action=None):
        causes.append(dict(cause=cause, responsible=responsible, confidence=confidence,
                           evidence=evidence, action=asdict(action) if action else None))

    for blocker in printed.get('blockers',[]):
        ancestor = blocker['path']
        screen_ancestor = context.get(ancestor,{}).get('screen',{})
        if not screen_ancestor or screen_ancestor.get('blockers'):
            continue
        if blocker['display']=='none' and screen_ancestor['display']!='none':
            record('print_visibility',ancestor,'high','print display:none, screen display present',
                   Action('print_display',ancestor,screen_ancestor['display']))
        elif blocker['visibility']=='hidden':
            record('print_visibility',ancestor,'high','print visibility:hidden, screen visible',
                   Action('print_visibility',ancestor))
        elif float(blocker['opacity'])==0:
            record('print_visibility',ancestor,'high','print opacity zero, screen nonzero',
                   Action('print_opacity',ancestor))
    for ancestor in set(printed.get('disclosures',[])+screen.get('disclosures',[])):
        record('collapsed_ancestor',ancestor,'high','closed native disclosure contains unit',Action('expand',ancestor))
    revealed_clipping = snapshots['revealed'].get('clipping',[]) if screen.get('disclosures') else []
    clippers = {clip['path']:clip for clip in printed.get('clipping',[])+screen.get('clipping',[])+revealed_clipping}
    for ancestor in sorted(clippers):
        record('overflow_clipping',ancestor,'high',f'DOM protrudes outside {clippers[ancestor]["bounds"]}',
               Action('unclip',ancestor))
    if not screen and any(o['state'].startswith('scroll_') for o in unit['observations']):
        ancestor = path
        while '/' in ancestor and not context.get(ancestor,{}).get('screen'):
            ancestor = ancestor.rsplit('/',1)[0]
        record('deferred_content',ancestor,'medium','unit appeared during bounded scrolling',
               Action('scroll',ancestor))
    fg,bg = brightness(printed.get('color','')),brightness(printed.get('background',''))
    if fg is not None and bg is not None and finding['visual']['status'] in ('invisible','uncertain'):
        if not printed.get('hidden') and (max(fg,bg)+.05)/(min(fg,bg)+.05)<3:
            record('low_contrast',path,'medium','computed foreground/background ratio below 3:1',
                   Action('contrast',path,'#151515' if bg>.18 else '#fff'))
    if printed.get('crossing') and finding['visual']['status'] in ('invisible','partial','uncertain'):
        record('occlusion',printed['crossing'],'medium','different element receives center hit-test; inspect raster')
    if finding['visual']['status']=='partial' and not clippers and printed.get('bounds'):
        _,top,_,bottom = printed['bounds']
        if int(top/1122)!=int(bottom/1122):
            record('pagination',path,'low','partial ink and approximate A4 boundary intersects CSS box',
                   Action('keep_together',path) if printed['breakInside']=='auto' else None)
    if unit.get('kind')=='link' and finding['functional']['status']=='failed':
        record('annotation',path,'high',finding['functional']['reason']+'; preserve source href')
    if not causes:
        record('unresolved',path,'low','no sufficiently localized DOM and PDF evidence')
    return sorted(causes,key=lambda c:(c['cause'],c['responsible'] or ''))
