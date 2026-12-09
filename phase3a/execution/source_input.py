"""Closed source-only snapshot schema. No policy or outcome annotation input."""
import hashlib
from urllib.parse import urlsplit

from contract import HEX, ID, WINDOWS_DEVICES, plain_tree, read, relative, sha

MIME = {
    '.html':{'text/html'},'.htm':{'text/html'},'.css':{'text/css'},
    '.png':{'image/png'},'.jpg':{'image/jpeg'},'.jpeg':{'image/jpeg'},
    '.webp':{'image/webp'},'.gif':{'image/gif'},'.ico':{'image/x-icon','image/vnd.microsoft.icon'},
    '.woff':{'font/woff','application/font-woff'},'.woff2':{'font/woff2'},'.ttf':{'font/ttf'},
}


def keys(value,expected,name):
    if not isinstance(value,dict) or set(value)!=set(expected):
        raise ValueError(f'{name} requires exactly these fields: {sorted(expected)}')


def check_url(original):
    if not isinstance(original,str) or any(ord(c)<=32 for c in original):
        raise ValueError('invalid resource URL')
    parts = urlsplit(original)
    if (parts.scheme not in ('https','http') or not parts.hostname or parts.username is not None
        or parts.password is not None or parts.fragment or '\\' in original):
        raise ValueError(f'only explicit HTTP(S) snapshot URLs are accepted: {original}')


def load_input(root):
    paths = plain_tree(root)
    manifest = paths.pop('collection.json')
    raw = read(manifest)
    keys(raw,('schema','cases'),'collection')
    if raw['schema']!='paperproof.source-collection.v1' or not isinstance(raw['cases'],list) or not raw['cases']:
        raise ValueError('collection schema mismatch or empty case list')
    cases, declared = {},{}
    for case in raw['cases']:
        keys(case,('id','kind','url','resources'),'source case')
        name = case['id']
        if not isinstance(name,str) or not ID.fullmatch(name) or name.upper() in WINDOWS_DEVICES or name in cases:
            raise ValueError(f'unsafe or duplicate case ID: {name}')
        if case['kind'] not in ('synthetic','public_snapshot'):
            raise ValueError(f'unknown source type: {case["kind"]}')
        check_url(case['url'])
        urls = {}
        if not isinstance(case['resources'],list):
            raise ValueError('resources must be an array')
        for asset in case['resources']:
            keys(asset,('url','path','mime','sha256'),'source asset')
            path = relative(asset['path'])
            check_url(asset['url'])
            mime = asset['mime']
            base_mime = mime.removesuffix('; charset=utf-8') if isinstance(mime,str) else None
            if (path.parts[0]!='assets' or asset['path'] not in paths or
                base_mime not in MIME.get(path.suffix.lower(),set()) or
                (mime!=base_mime and base_mime not in ('text/html','text/css')) or
                not isinstance(asset['sha256'],str) or not HEX.fullmatch(asset['sha256']) or asset['url'] in urls):
                raise ValueError(f'invalid or duplicate asset: {asset}')
            previous = declared.setdefault(asset['path'],asset['sha256'])
            if previous != asset['sha256']:
                raise ValueError('conflicting hashes for an input path')
            urls[asset['url']] = asset
        if case['url'] not in urls or not urls[case['url']]['mime'].startswith('text/html'):
            raise ValueError(f'missing entry HTML: {name}')
        cases[name] = case
    if set(declared)!=set(paths):
        raise ValueError(f'undeclared files in the input directory: {sorted(set(paths)-set(declared))}')
    for name,digest in declared.items():
        if sha(paths[name])!=digest:
            raise ValueError(f'snapshot hash mismatch: {name}')
    receipt = {'schema':'paperproof.input-receipt.v1','collection_sha256':sha(manifest),'cases':cases}
    return list(cases.values()),receipt


def replay_case(root, descriptor):
    resources = {}
    for asset in descriptor['resources']:
        path = root/asset['path']
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink() or path.is_junction():
            raise ValueError('snapshot path escaped its read-only input directory')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=asset['sha256']:
            raise ValueError(f'snapshot changed after validation: {asset["path"]}')
        resources[asset['url']] = (raw,asset['mime'])
    return {**descriptor,'sources':resources}
