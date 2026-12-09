"""Test glyph-local ink via PDF rasterization with and without the text."""
import pymupdf as pdf

DPI = 144


def _changed_pixels(original, muted, box):
    changed = 0
    peak = 0
    first, second = original.samples_mv, muted.samples_mv
    scale = DPI / 72
    x0, y0 = max(0, int(box.x0*scale)-original.x), max(0, int(box.y0*scale)-original.y)
    x1 = min(original.width, int(box.x1*scale+1)-original.x)
    y1 = min(original.height, int(box.y1*scale+1)-original.y)
    for y in range(y0, y1):
        for x in range(x0, x1):
            at = (y*original.width + x)*3
            difference = max(abs(first[at] - second[at]), abs(first[at+1] - second[at+1]),
                             abs(first[at+2] - second[at+2]))
            changed += difference >= 4
            peak = max(peak, difference)
    return changed, peak


def assess(document, hit):
    page = document[hit.page]
    if page.rotation:
        return {'status': 'uncertain', 'reason': 'rotated pages unsupported'}
    rect = hit.rect
    region = rect & page.rect
    if region.is_empty:
        return {'status': 'invisible', 'reason': 'matching glyphs outside displayed page'}
    if not hit.glyphs or region.get_area() > 100_000 or len(hit.glyphs) > 320:
        return {'status': 'uncertain', 'reason': 'visual analysis budget exceeded'}
    # A text-only knockout retains images and vector graphics, including occluders.
    # A pre-existing annotation would be applied by the knockout operation as well.
    if any(a.type[0] == pdf.PDF_ANNOT_REDACT for a in (page.annots() or ())):
        return {'status': 'uncertain', 'reason': 'page already contains redactions'}
    original = page.get_pixmap(clip=region, dpi=DPI, annots=False)
    with pdf.open() as copy:
        copy.insert_pdf(document, from_page=hit.page, to_page=hit.page, links=False)
        target = copy[0]
        # Keep neighboring text intact by placing a knockout at each glyph's center.
        centers = set()
        for _, glyph in hit.glyphs:
            if glyph.is_empty:
                continue
            point = (glyph.tl + glyph.br) * .5
            key = (point.x, point.y)
            if key not in centers and page.rect.contains(point):
                centers.add(key)
                target.add_redact_annot(pdf.Rect(point.x-.1, point.y-.1, point.x+.1, point.y+.1), fill=False, cross_out=False)
        if not centers:
            return {'status': 'uncertain', 'reason': 'glyph centers outside page but boundary intersects'}
        # Overlapping extracted glyphs can be removed together; ink cannot be attributed safely.
        hit_boxes = {tuple(box) for _, box in hit.glyphs}
        for block in page.get_text('rawdict', flags=pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES, clip=region)['blocks']:
            for line in block.get('lines', []):
                for span in line['spans']:
                    for char in span['chars']:
                        if char['c'].isspace() or tuple(char['bbox']) in hit_boxes:
                            continue
                        box = pdf.Rect(char['bbox'])
                        if any(char['c'].casefold() == letter and
                               (box & glyph).get_area() >= .85 * glyph.get_area()
                               for letter, glyph in hit.glyphs if glyph.get_area()):
                            continue
                        if any(box.x0 < x < box.x1 and box.y0 < y < box.y1 for x, y in centers):
                            return {'status': 'uncertain', 'reason': 'overlapping extracted glyphs; attribution ambiguous'}
        if not target.apply_redactions(images=0, graphics=0, text=0):
            return {'status': 'uncertain', 'reason': 'text knockout could not be applied'}
        muted = target.get_pixmap(clip=region, dpi=DPI, annots=False)
        if (original.width, original.height) != (muted.width, muted.height):
            return {'status': 'uncertain', 'reason': 'raster dimensions disagree'}
        glyph_results = [_changed_pixels(original, muted, glyph & page.rect) if (glyph & page.rect).get_area() else (0,0)
                         for _, glyph in hit.glyphs]
    supported = sum(pixels >= 2 for pixels, _ in glyph_results)
    ratio = supported / len(glyph_results)
    peak = max(contrast for _, contrast in glyph_results)
    status = 'visible'
    reason = 'raster ink responds at glyph locations'
    if peak < 4:
        status, reason = 'invisible', 'no attributable visible ink above the raster noise floor'
    elif ratio < .8 or region.get_area() < .95 * rect.get_area():
        status, reason = 'partial', 'ink absent for multiple glyphs or bounds cross page edge'
    elif peak < 60:
        status, reason = 'uncertain', 'low contrast; legibility unresolved'
    return {'status': status, 'reason': reason, 'glyph_ink_fraction': ratio,
            'peak_channel_delta': peak, 'raster_dpi': DPI}
