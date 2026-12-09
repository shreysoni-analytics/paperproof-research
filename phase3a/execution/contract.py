"""Platform-independent artifact contracts for sealing and independent verification."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

ARMS = ('default','screen','blanket','adaptive')
ARM_STATES = {'ok','export_failed','verification_failed','blocked'}
SEAL = 'PREDICTION_SEAL.json'
ENGINE = 'ENGINE_SHA256SUMS'
ID = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
HEX = re.compile(r'[0-9a-f]{64}')
WINDOWS_DEVICES = {'CON','PRN','AUX','NUL'} | {f'{kind}{i}' for kind in ('COM','LPT') for i in range(10)}


def _unique(items):
    result = {}
    for key,value in items:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def read(path):
    def invalid_constant(value):
        raise ValueError(f'invalid JSON constant: {value}')

    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=_unique,
                      parse_constant=invalid_constant)


def canonical(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def write(path,value):
    path.write_bytes(canonical(value))


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def relative(name):
    if (not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_.\-/]+',name) or
        any(part in ('','.','..') or part.endswith('.') or part.split('.')[0].upper() in WINDOWS_DEVICES
            for part in name.split('/'))):
        raise ValueError(f'unsafe relative artifact path: {name!r}')
    return PurePosixPath(name)


def plain_tree(root):
    paths = {}
    for path in (root,*root.rglob('*')):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f'linked or junction path is prohibited: {path}')
        if path.is_file():
            name = path.relative_to(root).as_posix()
            relative(name)
            paths[name] = path
        elif not path.is_dir():
            raise ValueError(f'not a regular file or directory: {path}')
    if len({n.casefold() for n in paths}) != len(paths):
        raise ValueError('case-folded file path collision')
    return paths


def verify_engine(root):
    files = plain_tree(root)
    receipt = files.pop(ENGINE)
    expected = {}
    for line in receipt.read_text(encoding='ascii').splitlines():
        digest,name = line.split('  ',1)
        relative(name)
        if not HEX.fullmatch(digest) or name in expected:
            raise ValueError('invalid engine manifest entry')
        expected[name] = digest
    if set(expected)!=set(files):
        raise ValueError(f'engine file-set mismatch: {sorted(set(expected)^set(files))}')
    for name,digest in expected.items():
        if sha(files[name])!=digest:
            raise ValueError(f'frozen engine changed: {name}')
    return sha(receipt)


def completed_data(root):
    run = read(root/'RUN.json')
    predictions = read(root/'predictions.json')
    if run.get('state')!='complete' or run.get('schema')!='paperproof.run.v1':
        raise ValueError('run did not finish its planned matrix')
    if predictions.get('schema')!='paperproof.predictions.v1':
        raise ValueError('unsupported prediction schema')
    jobs = run['planned_case_ids']
    if not jobs or len(jobs)!=len(set(jobs)) or any(not ID.fullmatch(k) or k.upper() in WINDOWS_DEVICES for k in jobs):
        raise ValueError('invalid planned case IDs')
    if set(jobs)!=set(predictions['cases']) or run['arms']!=list(ARMS):
        raise ValueError('some planned cases or arms are missing')
    source = root/'input-receipt.json'
    if sha(source)!=run['input_receipt_sha256'] or set(read(source)['cases'])!=set(jobs):
        raise ValueError('input receipt mismatch')
    for case in jobs:
        item = predictions['cases'][case]
        if set(item['arms'])!=set(ARMS):
            raise ValueError(f'incomplete arm matrix: {case}')
        if item['inventory_state'] not in ('ok','failed'):
            raise ValueError(f'invalid inventory status: {case}')
        units = read(root/f'inventory/{case}.json')
        ids = [u['id'] for u in units]
        if len(ids)!=len(set(ids)) or any(not re.fullmatch(r'[0-9a-f]{24}',id) for id in ids):
            raise ValueError(f'invalid or duplicate inventory IDs: {case}')
        for arm,record in item['arms'].items():
            if record['state'] not in ARM_STATES:
                raise ValueError(f'invalid arm status: {case}/{arm}')
            if record['state']=='ok':
                if set(record['units'])!=set(ids) or item['inventory_state']!='ok':
                    raise ValueError(f'missing or unexpected predictions: {case}/{arm}')
            elif record['units']:
                raise ValueError(f'failed arm cannot report successful predictions: {case}/{arm}')
            pdf = record.get('pdf')
            if record['state']=='ok' and pdf is None:
                raise ValueError(f'valid export missing PDF reference: {case}/{arm}')
            if pdf is not None:
                relative(pdf)
                if pdf!=f'pdf/{case}__{arm}.pdf' or sha(root/pdf)!=record['pdf_sha256']:
                    raise ValueError(f'PDF reference or hash mismatch: {case}/{arm}')
            for page in record.get('rendered_pages',[]):
                relative(page)
                if not (root/page).is_file():
                    raise ValueError(f'missing rendered page {page}')
    return run,predictions


def bundle_receipt(root):
    files = plain_tree(root)
    files.pop(SEAL,None)
    run,_ = completed_data(root)
    body = {'schema':'paperproof.prediction-seal.v1','engine_manifest_sha256':run['engine_manifest_sha256'],
            'input_receipt_sha256':run['input_receipt_sha256'],
            'files':{name:sha(path) for name,path in sorted(files.items())}}
    return body | {'digest':hash_bytes(canonical(body))}


def verify_seal(root,expected):
    if not HEX.fullmatch(expected):
        raise ValueError('expected digest must be an independently recorded lowercase SHA-256')
    receipt = read(root/SEAL)
    if receipt.get('digest')!=expected or bundle_receipt(root)!=receipt:
        raise ValueError('frozen prediction bundle does not match the independently recorded digest')
    return completed_data(root)
