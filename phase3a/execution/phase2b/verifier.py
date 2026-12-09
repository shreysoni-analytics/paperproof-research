"""Phase 2B verifier with conservative, geometry-conditioned correspondence."""
from collections import Counter
from functools import lru_cache
import re
from urllib.parse import urlsplit

import pymupdf as pdf

import shared
from functional import table_cell
from structural import Hit, StructuralIndex, normalize
from visual import assess

CORE_BUDGET = 120
REMOVABLE = str.maketrans('', '', '\u00ad\u200b\ufeff')


def layout_key(text):
    text = normalize(text.translate(REMOVABLE))
    # A typographic paragraph marker may be joined or separated by an export boundary.
    return re.sub(r' *¶', '¶', text)


class Index(StructuralIndex):
    def __init__(self, document):
        super().__init__(document)
        self.locate = lru_cache(maxsize=2500)(self.locate)

    def locate(self, text):
        result, hits = super().locate(text)
        key = layout_key(text)
        if hits or result['status'] != 'absent' or not key:
            return result, hits
        if not (any(char in text for char in ('¶', '\u00ad','\u200b','\ufeff')) or
                any(any(char in stream for char in ('\u00ad','\u200b','\ufeff'))
                    for indexes in self.pages for stream,_ in indexes)):
            return result,hits
        if not hasattr(self,'equivalent'):
            self.equivalent = []
            for indexes in self.pages:
                variants = []
                for stream,boxes in indexes:
                    chars, positions = [], []
                    for char,box in zip(stream,boxes):
                        if not char.translate(REMOVABLE):
                            continue
                        if char == '¶' and chars and chars[-1] == ' ':
                            chars.pop()
                            positions.pop()
                        chars.append(char)
                        positions.append(box)
                    variants.append((''.join(chars),positions))
                self.equivalent.append(variants)
        matches = {}
        pattern = re.compile(r'(?<!\w)'+re.escape(key)+r'(?!\w)')
        for page,indexes in enumerate(self.equivalent):
            for stream,boxes in indexes:
                for m in pattern.finditer(stream):
                    chars = [(c,b) for c,b in zip(m.group(),boxes[m.start():m.end()])
                             if b is not None and not c.isspace()]
                    if chars:
                        matches[(page,tuple(tuple(b) for _,b in chars))] = Hit(page,chars)
        if matches:
            return {'status':'present','source':'exact typographic-equivalence mapping','matches':len(matches)},list(matches.values())
        return result,[]


def lines(hit):
    groups = []
    for char,box in hit.glyphs:
        if groups and abs(box.y0-groups[-1][-1][1].y0) <= max(2,box.height*.45):
            groups[-1].append((char,box))
        else:
            groups.append([(char,box)])
    return [Hit(hit.page,g) for g in groups]


def link_check(document, unit, hit, page_links=None):
    target = unit.get('target') or ''
    if urlsplit(target).scheme not in ('http','https','mailto'):
        return {'status':'uncertain','reason':'unsupported source URI scheme or absent href'}
    page = document[hit.page]
    annotations = page_links if page_links is not None else page.get_links()
    for line in lines(hit):
        line_rect = line.rect
        if line_rect.is_empty:
            return {'status':'uncertain','reason':'empty label line'}
        qualifying = []
        for item in annotations:
            rect = item['from'] & page.rect
            if (rect & line_rect).get_area() < .25*line_rect.get_area():
                continue
            if rect.get_area() > 12*line_rect.get_area():
                centers = [(b.tl+b.br)*.5 for _,b in line.glyphs]
                if (rect.height > 2.25*line_rect.height or not all(rect.contains(pt) for pt in centers)):
                    return {'status':'uncertain','reason':'large annotation lacks a defensible row-label association'}
            qualifying.append(item.get('uri'))
        if not qualifying or target not in qualifying:
            return {'status':'failed','reason':'incorrect target or missing annotation at label'}
        if len(qualifying) != 1:
            return {'status':'uncertain','reason':'competing annotations at label'}
    return {'status':'usable','reason':'exact target and unambiguous clickable label geometry'}


def visual_check(document, hit):
    if len(hit.glyphs) <= 320 and hit.rect.get_area() <= 100_000:
        return assess(document,hit)
    pieces = lines(hit)
    if not 1 < len(pieces) <= 14 or any(len(p.glyphs) > 320 or p.rect.get_area() > 100_000 for p in pieces):
        return {'status':'uncertain','reason':'unsupported raster geometry or segmentation budget'}
    verdicts = [assess(document,piece) for piece in pieces]
    statuses = {v['status'] for v in verdicts}
    if statuses == {'visible'}:
        status = 'visible'
    elif statuses == {'invisible'}:
        status = 'invisible'
    elif 'partial' in statuses or {'visible','invisible'} <= statuses:
        status = 'partial'
    else:
        status = 'uncertain'
    return {'status':status,'reason':'all mapped visual lines checked independently','line_evidence':verdicts}


def verify(path, units, visual_budget=CORE_BUDGET, improved=True):
    if not improved:
        from verification import verify as old_verify
        return old_verify(path,units,visual_budget)
    with pdf.open(path) as doc:
        index = Index(doc)
        counts = Counter(layout_key(u['text']) for u in units)
        link_counts = Counter((layout_key(u['text']),u.get('target')) for u in units if u.get('kind')=='link')
        links = {p.number:p.get_links() for p in doc}
        findings = {}
        for unit in units:
            phrase = layout_key(unit['text'])
            structural,hits = index.locate(unit['text'])
            visual = {'status':'uncertain','reason':'no mapped glyphs'}
            functional = {'status':'not_applicable'}
            hit = hits[0] if len(hits)==1 and counts[phrase]==1 else None
            if hit is None and unit.get('kind')=='link' and hits and link_counts[phrase,unit.get('target')]==1:
                competing_text = any(other.get('kind') != 'link' and layout_key(other['text']) == phrase for other in units)
                matches = [h for h in hits if link_check(doc,unit,h,links[h.page])['status']=='usable']
                if len(matches)==1 and not competing_text:
                    hit = matches[0]
                    structural = structural | {'identity':'unique target and annotation geometry'}
            if hits and hit is None:
                visual['reason'] = 'duplicate identity unresolved'
            if hit is not None:
                if visual_budget:
                    visual_budget -= 1
                    visual = visual_check(doc,hit)
                else:
                    visual['reason'] = 'per-export visual budget exhausted'
            kind = unit.get('kind')
            if kind in ('cell','link'):
                functional = {'status':'uncertain','reason':'unique visible correspondence required'}
                if hit is not None and visual['status']=='visible':
                    functional = link_check(doc,unit,hit,links[hit.page]) if kind=='link' else table_cell(index,unit,hit)
            if structural['status']=='mismatch' or visual['status'] in ('invisible','partial') or functional['status']=='failed':
                status = 'failed'
            elif visual['status']=='visible' and functional['status'] in ('not_applicable','usable','associated'):
                status = 'verified'
            else:
                status = 'uncertain'
            findings[unit['id']] = {'status':status,'structural':structural,'visual':visual,'functional':functional,
                                     'page':hit.page+1 if hit else None,'rectangle':list(hit.rect) if hit else None}
        return findings
