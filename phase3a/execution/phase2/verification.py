"""Return structural, visual and functional evidence for each input unit ID."""
from collections import Counter

import pymupdf

from functional import hyperlink, table_cell
from structural import StructuralIndex, normalize
from visual import assess


def verify(path, units, visual_budget=60):
    with pymupdf.open(path) as document:
        index = StructuralIndex(document)
        counts = Counter(normalize(unit['text']) for unit in units)
        findings = {}
        for unit in units:
            structural, hits = index.locate(unit['text'])
            visual = {'status': 'uncertain', 'reason': 'unlocated ink may require manual review'}
            functional = {'status': 'not_applicable'}
            hit = hits[0] if len(hits) == 1 else None
            if hits and (len(hits) != 1 or counts[normalize(unit['text'])] != 1):
                visual['reason'] = 'duplicate text cannot be uniquely mapped to this source identity'
                # Nested parent/link duplicates are not resolved by phrase counts.
            elif hit is not None and visual_budget > 0:
                visual_budget -= 1
                visual = assess(document, hit)
            elif hit is not None:
                visual['reason'] = 'per-export visual budget exhausted'
            if unit.get('kind') in ('link', 'cell'):
                functional = {'status': 'uncertain', 'reason': 'unique visible correspondence required'}
                if hit and visual['status'] == 'visible':
                    functional = hyperlink(document, unit, hit) if unit['kind'] == 'link' else table_cell(index, unit, hit)
            if structural['status'] == 'mismatch' or visual['status'] in ('invisible', 'partial') or functional['status'] == 'failed':
                status = 'failed'
            elif visual['status'] == 'visible' and functional['status'] in ('not_applicable', 'usable', 'associated'):
                status = 'verified'
            else:
                status = 'uncertain'
            findings[unit['id']] = dict(status=status, structural=structural, visual=visual,
                                         functional=functional, page=hit.page+1 if hit else None,
                                         rectangle=list(hit.rect) if hit else None)
        return findings
