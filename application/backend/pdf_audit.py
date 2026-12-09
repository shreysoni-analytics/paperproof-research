"""Application-only checks for the bytes and apparent identity of an uploaded PDF."""
from hashlib import file_digest
from math import ceil, isfinite
import re
import unicodedata
from urllib.parse import urlsplit

import pymupdf

from .sources import SourceError

PDF_UPLOAD_LIMIT = 18_000_000
MAX_PDF_PAGES = 48
MAX_RENDER_POINTS = 2000
MAX_RENDER_PIXELS = 70_000_000
MAX_PDF_TEXT = 350_000
MAX_PDF_OBJECTS = 25_000
MAX_ANCHORS = 60


def normalized_words(value):
    folded = unicodedata.normalize('NFKC', value).casefold()
    return re.findall(r'\w+', folded)


def compact_title(value):
    return ' '.join(value.split())[:240]


def open_uploaded_pdf(path):
    """Bound parser work inside the existing supervised worker process."""
    size = path.stat().st_size
    if not 0 < size <= PDF_UPLOAD_LIMIT:
        raise SourceError('The uploaded PDF exceeds the 18 MB limit.')
    text_parts = []
    page_sizes = []
    extracted_length = 0
    pixels = 0
    link_annotations = 0
    try:
        with pymupdf.open(path) as pdf:
            if not pdf.is_pdf or pdf.is_repaired:
                raise SourceError('The uploaded file is not an intact PDF.')
            if pdf.needs_pass or pdf.is_encrypted:
                raise SourceError('Encrypted PDFs are not supported. Supply an unlocked copy you are allowed to audit.')
            if not 0 < pdf.page_count <= MAX_PDF_PAGES or pdf.xref_length() > MAX_PDF_OBJECTS:
                raise SourceError('The uploaded PDF exceeds the page or object budget for local audit.')
            metadata = pdf.metadata or {}
            for page in pdf:
                width, height = page.rect.width, page.rect.height
                if not all(isfinite(edge) and 0 < edge <= MAX_RENDER_POINTS for edge in (width, height)):
                    raise SourceError('An uploaded PDF page exceeds the local raster dimensions.')
                pixels += ceil(width*112/72)*ceil(height*112/72)
                if pixels > MAX_RENDER_PIXELS:
                    raise SourceError('The uploaded PDF exceeds the local rendering pixel budget.')
                page_sizes.append([round(width,2),round(height,2)])
                link_annotations += len(page.get_links())
                text = page.get_text('text', sort=True)
                extracted_length += len(text)
                if extracted_length > MAX_PDF_TEXT:
                    raise SourceError('The uploaded PDF exceeds the text budget for local audit.')
                text_parts.append(text)
    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise SourceError('The uploaded file is not a readable PDF.') from error
    with path.open('rb') as stream:
        digest = file_digest(stream,'sha256').hexdigest()
    return ({'pages':len(page_sizes),'bytes':size,'page_sizes':page_sizes,'link_annotations':link_annotations},digest,
            {'title':compact_title(metadata.get('title') or ''),
             'hints':' '.join((metadata.get(key) or '')[:1500] for key in ('title','subject','keywords')),
             'text':'\n'.join(text_parts)})


def visible_content(unit, context):
    screen = context.get(unit['path'],{}).get('screen',{})
    return (screen and not (screen.get('hidden') or screen.get('disclosures') or screen.get('inert'))
            and not set(screen.get('landmarks',())) & {'navigation','contentinfo','complementary'})


def source_anchors(units, context):
    phrases = {}
    for unit in units:
        if unit['kind'] not in ('text','heading','link') or not visible_content(unit,context):
            continue
        words = normalized_words(unit['text'][:1500])
        if not 4 <= len(words) <= 48 or len(set(words)) < 3:
            continue
        phrases.setdefault(' '.join(words),None)
    candidates = list(phrases)
    if len(candidates)>4*MAX_ANCHORS:
        candidates = [candidates[i*(len(candidates)-1)//(4*MAX_ANCHORS-1)] for i in range(4*MAX_ANCHORS)]
    anchors = []
    # Keep evidence spread across the source and avoid overcounting text nested inside a longer unit.
    for phrase in candidates:
        if any(f' {phrase} ' in f' {other} ' or f' {other} ' in f' {phrase} ' for other in anchors):
            continue
        anchors.append(phrase)
    if len(anchors) <= MAX_ANCHORS:
        return anchors
    return [anchors[i*(len(anchors)-1)//(MAX_ANCHORS-1)] for i in range(MAX_ANCHORS)]


def assess_pair(units, context, source_title, source_url, pdf):
    anchors = source_anchors(units,context)
    pdf_words = normalized_words(pdf['text'])
    stream = ' '+' '.join(pdf_words)+' '
    matching = sum(f' {anchor} ' in stream for anchor in anchors)
    source_words = {word for anchor in anchors for word in anchor.split() if len(word)>=4}
    overlap = len(source_words & set(pdf_words))/len(source_words) if source_words else 0
    title_words = normalized_words(source_title)
    title_agrees = len(title_words)>=3 and (title_words==normalized_words(pdf['title']) or
                  f" {' '.join(title_words)} " in stream)
    origin = urlsplit(source_url)
    path = (origin.hostname or '') + origin.path.rstrip('/')
    url_agrees = bool(origin.hostname and not origin.hostname.endswith('.invalid') and origin.path.rstrip('/') and
                      re.search(re.escape(path)+r'(?=[\s"\'?#/)]|$)',pdf['hints']+'\n'+pdf['text'],re.I))

    evidence = [f'{matching} of {len(anchors)} sampled visible content anchors matched in PDF text extraction.']
    if title_agrees:
        evidence.append('The source title appears in the PDF title or extracted text.')
    if url_agrees:
        evidence.append('The source page address appears in PDF metadata or extracted text. It is an unverified provenance clue.')
    if len(pdf_words)<12:
        evidence.append('The PDF has little extractable text. A scanned document or text stored as graphics may need manual review.')

    ratio = matching/len(anchors) if anchors else 0
    if matching>=2 and (ratio>=0.25 or title_agrees or url_agrees) or matching>=1 and title_agrees:
        status, summary = 'matched','The retained source and uploaded PDF share identifiable content.'
    elif (not matching and len(anchors)>=2 and len(pdf_words)>=12 and overlap<.25 and
          not (title_agrees or url_agrees)):
        status, summary = 'mismatch','The uploaded PDF and source appear to represent different documents. Verification stopped.'
    else:
        status, summary = 'uncertain','There is insufficient evidence to establish that the PDF and source represent the same document.'
    return {'status':status,'summary':summary,'evidence':evidence,'matched_units':matching,
            'sampled_units':len(anchors),'source_title':compact_title(source_title),'pdf_title':pdf['title']}


def audit_status(unit, finding, screen_visible, match):
    if finding['display']=='unsupported':
        return 'unsupported'
    if finding['status']=='verified':
        return 'present'
    if finding['status']=='failed':
        return 'impaired'
    # This remains a structural signal, without asserting that unmapped text is visually absent.
    if (finding['structural']['status']=='absent' and match['status']=='matched' and
        match['matched_units']>=2 and unit['kind'] in ('text','heading') and screen_visible):
        return 'missing'
    return 'uncertain'
