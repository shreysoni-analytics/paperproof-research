"""Check the public release inventory and independently anchored research bytes."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MANIFEST='RELEASE_INTEGRITY.json'
LOCAL={'__pycache__','.pytest_cache','.venv','node_modules','.npm-cache','dist','browsers','local-data','.git','.reproduction'}
RESEARCH_ENGINE='f2cecba1dec119845216a8bf176f32df4b557589ac6d5f62a6f7692f3853916a'
RESEARCH_SEAL='e6b4aa9ead62ba92c67acac718f5ca2171a07f643e9c792742abdf6511062fc9'


def read(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8'))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def collect():
    files={}
    for directory,dirs,names in ROOT.walk():
        dirs[:]=sorted(set(dirs)-LOCAL)
        for name in sorted(names):
            path=directory/name
            relative=path.relative_to(ROOT).as_posix()
            if relative==MANIFEST:
                continue
            if path.is_symlink() or not path.is_file():
                raise ValueError(f'Unexpected link or non-regular file: {relative}')
            files[relative]={'bytes':path.stat().st_size,'sha256':digest(path)}
    return files


def check(name,expected):
    path=ROOT/name
    if digest(path)!=expected:
        raise ValueError(f'Research anchor mismatch: {name}')


def check_research():
    for base,manifest in [('phase3a/execution','ENGINE_SHA256SUMS'),('phase3a/evaluation','EVALUATOR_SHA256SUMS')]:
        path=f'{base}/{manifest}'
        if base=='phase3a/execution':
            check(path,RESEARCH_ENGINE)
        else:
            check(path,read('phase3d/FINAL_INTEGRITY_MANIFEST.json')['source_anchors'][path])
        for line in (ROOT/path).read_text(encoding='utf-8').splitlines():
            sha,name=line.split('  ',1)
            check(f'{base}/{name}',sha)
    phase3d=read('phase3d/FINAL_INTEGRITY_MANIFEST.json')
    for name,sha in phase3d['source_anchors'].items():
        if (ROOT/name).is_file():
            check(name,sha)
    for name,sha in phase3d['derived_outputs_relative_to_phase3d'].items():
        path=f'phase3d/{name}'
        if (ROOT/path).is_file():
            check(path,sha)
    seal=read('phase3b/sealed-run/PREDICTION_SEAL.json')
    if (ROOT/'phase3b/prediction-digest.txt').read_text(encoding='ascii').strip()!=RESEARCH_SEAL:
        raise ValueError('Prediction digest differs from the historical commitment.')
    files=list((ROOT/'phase3b/sealed-run/pdf').glob('*.pdf'))
    expected={f'{case}__{arm}.pdf' for case in ('s07','s09','s10') for arm in ('default','screen','blanket','adaptive')}
    if {p.name for p in files}!=expected:
        raise ValueError('The released evidence set differs from the synthetic allowlist.')
    for path in files:
        check(f'phase3b/sealed-run/pdf/{path.name}',seal['files'][f'pdf/{path.name}'])
    collection=read('Engine_Input/collection.json')
    for case in collection['cases']:
        for asset in case['resources']:
            name='Engine_Input/'+asset['path']
            if case['kind']=='synthetic':
                check(name,asset['sha256'])
            elif (ROOT/name).exists():
                raise ValueError(f'Third-party snapshot asset included: {name}')
    return len(files)


def main():
    manifest=read(MANIFEST)
    observed=collect()
    if observed!=manifest['files']:
        changed=sorted(k for k in observed.keys()|manifest['files'].keys() if observed.get(k)!=manifest['files'].get(k))
        raise ValueError(f'Public release inventory differs: {changed}')
    count=check_research()
    print(f"Verified {len(observed)} files excluding the manifest, frozen engine, evaluator, synthetic sources and {count} archived PDFs.")


if __name__=='__main__':
    main()
