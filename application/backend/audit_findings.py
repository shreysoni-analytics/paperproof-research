"""Section summaries and before/after evidence for live PDF audits."""
from collections import defaultdict

import pymupdf

from .pdf_audit import normalized_words

ISSUES = {'missing', 'impaired'}
UNRESOLVED = {'uncertain', 'unsupported'}
INTERFACE = {'search', 'navigation', 'accessibility', 'control'}


def classify(unit):
    rule = unit['policy']
    if rule['origin'] == 'user':
        return rule['policy']
    interface = unit.get('scope', {}).get('interface')
    if interface in INTERFACE:
        return 'optional'
    if interface == 'interactive' and rule['policy'] == 'excluded':
        return 'uncertain'
    return rule['policy']


def status(unit, arm):
    return unit['findings'][arm]['audit_status']


def section_summary(units, arm='default', matched=True):
    groups = {}
    table_rows = defaultdict(list)
    interface = []
    omitted = []
    exclusion_conflicts = []
    for unit in units:
        scope = unit.get('scope', {})
        rule = classify(unit)
        result = status(unit, arm)
        if rule == 'excluded':
            if result != 'present':
                omitted.append(unit['id'])
            elif unit['policy']['origin']=='user':
                exclusion_conflicts.append(unit['id'])
            continue
        if scope.get('interface') in INTERFACE and unit['policy']['origin'] != 'user':
            if result != 'present':
                interface.append(unit['id'])
            continue
        section = scope.get('section') or {'id':'document', 'title':'Document'}
        group = groups.setdefault(section['id'], {'id':section['id'],'title':section['title'],
            'issues':[], 'unresolved':[], 'rows':[]})
        if result in ISSUES and rule == 'required':
            group['issues'].append(unit['id'])
        if result in UNRESOLVED:
            group['unresolved'].append(unit['id'])
        if scope.get('row') and unit['kind'] == 'cell' and scope['screen_visible'] and rule == 'required':
            table_rows[scope['row']].append((group,unit))
    # Absence of a whole row's cell text is a review signal. Keep every
    # underlying cell verdict, including abstentions about table associations.
    if matched:
        for row, cells in table_rows.items():
            if len(cells)>=2 and len({unit['text'] for _,unit in cells})>=2 and all(
                unit['findings'][arm]['structural']['status']=='absent' for _,unit in cells
            ):
                cells[0][0]['rows'].append({'id':row,'units':[unit['id'] for _,unit in cells]})
    sections = [group for group in groups.values() if group['issues'] or group['unresolved'] or group['rows']]
    return {'sections':sections,'interface':interface,'omissions':omitted,'exclusion_conflicts':exclusion_conflicts,
            'counts':{'source_items':len(units),
                      'required_issues':sum(u['policy']['policy']=='required' and status(u,arm) in ISSUES for u in units),
                      'unresolved':sum(status(u,arm) in UNRESOLVED for u in units)}}


def compare_sections(original, candidate, arm):
    before = {unit['id']:unit for unit in original}
    if before.keys() != {unit['id'] for unit in candidate}:
        raise ValueError('The regenerated document inventory differs from the approved source audit.')
    groups = {}
    for unit in candidate:
        previous = before[unit['id']]
        was, now = status(previous,'default'), status(unit,arm)
        rule = classify(unit)
        section = unit.get('scope',{}).get('section') or {'id':'document','title':'Document'}
        group = groups.setdefault(section['id'], {'id':section['id'],'title':section['title'],
            'restored':[], 'remaining':[], 'unresolved':[], 'newly_verified':[], 'excluded_visible':[], 'regressed':[]})
        if rule=='required':
            if was in ISSUES and now=='present':
                group['restored'].append(unit['id'])
            if now in ISSUES:
                group['remaining'].append(unit['id'])
            if now in UNRESOLVED:
                group['unresolved'].append(unit['id'])
            if was=='present' and now!='present':
                group['regressed'].append(unit['id'])
        if now=='present' and was!='present':
            if rule=='excluded':
                group['excluded_visible'].append(unit['id'])
            elif was not in ISSUES or rule!='required':
                group['newly_verified'].append(unit['id'])
    return [group for group in groups.values() if any(isinstance(value,list) and value for value in group.values())]


def blocks(path):
    with pymupdf.open(path) as pdf:
        for page in pdf:
            for block in page.get_text('blocks'):
                if block[6]==0:
                    yield page.number+1,' '.join(block[4].split())


def possible_additions(original, regenerated, units):
    # Compare meaningful extractable spans, independent of page breaks. Layout
    # changes and short, nontext or poorly extracted additions need human review.
    def spans(words):
        return zip(words,words[1:],words[2:])

    known = set()
    original_text = ' '.join(text for _,text in blocks(original))
    originals = normalized_words(original_text)
    known.update(spans(originals))
    vocabulary = set(originals)
    for unit in units:
        words = normalized_words(unit['text'])
        known.update(spans(words))
        vocabulary.update(words)
    raw = []
    seen = set()
    for page, text in blocks(regenerated):
        words = normalized_words(text)
        if len(words)<6:
            continue
        covered = set()
        for index, span in enumerate(spans(words)):
            if span in known:
                covered.update(range(index,index+3))
        uncovered = [word for index,word in enumerate(words) if index not in covered]
        key = tuple(words)
        if (len(uncovered)>=3 or any(word not in vocabulary and len(word)>=2 for word in uncovered)) and key not in seen:
            seen.add(key)
            raw.append({'page':page,'text':text[:280]})
    return {'total':len(raw),'examples':raw[:20],
            'limitations':'Checks extractable text spans. Reading order and line breaks may create false alarms; short text, graphics and link destinations require review.'}
