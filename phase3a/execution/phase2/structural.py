"""Find candidate occurrences and keep page and glyph identity."""
from dataclasses import dataclass
import re
import unicodedata

import pymupdf as pdf


@dataclass
class Hit:
    page: int
    glyphs: list

    @property
    def rect(self):
        box = pdf.Rect()
        for char, rect in self.glyphs:
            if not char.isspace():
                box |= rect
        return box


def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def _index(page, sorted_order):
    chars, boxes = [], []

    def append(value, box):
        for char in unicodedata.normalize('NFKC', value).casefold():
            if char.isspace():
                if not chars or chars[-1] == ' ':
                    continue
                char = ' '
            chars.append(char)
            boxes.append(box)

    options = pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES
    data = page.get_text('rawdict', flags=options, clip=pdf.INFINITE_RECT(), sort=sorted_order)
    for block in data['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                for char in span['chars']:
                    append(char['c'], pdf.Rect(char['bbox']))
            append(' ', None)
    return ''.join(chars), boxes


class StructuralIndex:
    def __init__(self, document):
        self.pages = [[_index(page, order) for order in (False, True)] for page in document]
        self.traces = []
        for page in document:
            spans = []
            for span in page.get_texttrace():
                chars, boxes = [], []
                for code, _, _, rect in span['chars']:
                    for char in unicodedata.normalize('NFKC', chr(code)).casefold():
                        if char.isspace() and (not chars or chars[-1] == ' '):
                            continue
                        chars.append(' ' if char.isspace() else char)
                        boxes.append(pdf.Rect(rect))
                spans.append((''.join(chars), boxes))
            self.traces.append(spans)

    def locate(self, text):
        phrase = normalize(text)
        if not phrase:
            return {'status': 'uncertain', 'reason': 'empty source text'}, []
        pattern = re.compile(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)')
        hits = {}
        page_disagreement = False
        for page, indexes in enumerate(self.pages):
            matches_per_order = []
            for stream, boxes in indexes:
                boxes_seen = set()
                for match in pattern.finditer(stream):
                    glyphs = [(c, b) for c, b in zip(match.group(), boxes[match.start():match.end()])
                              if b is not None and not c.isspace()]
                    key = (page, tuple(tuple(rect) for _, rect in glyphs))
                    hits[key] = Hit(page, glyphs)
                    boxes_seen.add(key)
                matches_per_order.append(boxes_seen)
            page_disagreement |= matches_per_order[0] != matches_per_order[1]
        if hits:
            return {'status': 'present', 'matches': len(hits), 'reading_order_disagreement': page_disagreement}, list(hits.values())
        trace_hits = []
        for page, spans in enumerate(self.traces):
            for stream, boxes in spans:
                for match in pattern.finditer(stream):
                    trace_hits.append(Hit(page, [(char, box) for char, box in
                                                 zip(match.group(), boxes[match.start():match.end()])
                                                 if not char.isspace()]))
        if trace_hits:
            return {'status': 'present', 'matches': len(trace_hits), 'reading_order_disagreement': True,
                    'source': 'paint trace only; ordinary extraction disagrees'}, trace_hits
        digits = re.compile(r'\d+(?:[.,]\d+)*')
        if digits.search(phrase):
            template = r'\d+(?:[.,]\d+)*'.join(re.escape(segment) for segment in digits.split(phrase))
            for indexes in self.pages:
                for stream, _ in indexes:
                    match = re.search(r'(?<!\w)' + template + r'(?!\w)', stream)
                    if match:
                        return {'status': 'mismatch', 'reason': 'numeric value differs',
                                'observed': match.group()}, []
        return {'status': 'absent', 'reason': 'no complete normalized phrase in either extraction order'}, []
