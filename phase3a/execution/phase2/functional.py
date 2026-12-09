"""Conservative link and table checks grounded in PDF coordinates."""
from urllib.parse import urlsplit

import pymupdf as pdf


def _result(status, reason):
    return dict(status=status, reason=reason)


def hyperlink(document, unit, hit):
    target = unit.get('target') or ''
    if urlsplit(target).scheme not in ('http', 'https', 'mailto'):
        return _result('uncertain', 'unsupported source URI scheme or missing href')
    matched_label = []
    for link in document[hit.page].get_links():
        annotation = link['from'] & document[hit.page].rect
        area = annotation.get_area()
        label_area = hit.rect.get_area()
        if area and label_area and (annotation & hit.rect).get_area() / label_area >= .25:
            if area > 12 * label_area:
                return _result('uncertain', 'link region too large to attribute to this label')
            matched_label.append(link.get('uri'))
    if matched_label == [target]:
        return _result('usable', 'exact URI and annotation overlaps matching visible label')
    if target in matched_label:
        return _result('uncertain', 'overlapping annotations have competing targets')
    return _result('failed', 'incorrect target or no usable annotation over label')


def table_cell(index, unit, hit):
    relation = unit.get('relation')
    if (not relation or relation['row'] == 0 or relation['column'] == 0):
        return _result('uncertain', 'no data-cell relationship to verify')
    if relation['complex'] or relation['headerIds']:
        return _result('uncertain', 'spans or explicit header IDs require manual review')
    anchors = []
    for key in ('rowHeader', 'columnHeader'):
        text = relation[key]
        matches = index.locate(text)[1] if text else []
        if len(matches) != 1 or matches[0].page != hit.page:
            return _result('uncertain', f'{key} unavailable or ambiguous on cell page')
        anchors.append(matches[0].rect)
    row, column = anchors
    rect = hit.rect
    y = (rect.y0 + rect.y1) / 2
    row_y = (row.y0 + row.y1) / 2
    aligned_x = abs(rect.x0 - column.x0) <= 12 or abs(rect.x1 - column.x1) <= 12 or (
        min(rect.x1, column.x1) - max(rect.x0, column.x0) > min(rect.width, column.width) * .5)
    if abs(y - row_y) <= max(row.height, rect.height) * .65 and aligned_x and column.y1 < y:
        return _result('associated', 'cell aligns with source row and column headers')
    return _result('failed', 'matched value is outside its expected row or column')
