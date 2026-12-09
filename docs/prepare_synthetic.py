"""Create a standalone, label-free collection from the released synthetic cases."""
import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfile

ROOT=Path(__file__).resolve().parents[1]/'Engine_Input'
EXPECTED_COLLECTION='4f9939741bc6d048aa06477dbdba062ede0aa93b8800b499372a27d6166db7ed'


def prepare(destination):
    raw=(ROOT/'collection.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=EXPECTED_COLLECTION:
        raise ValueError('The historical source manifest hash differs.')
    collection=json.loads(raw)
    collection['cases']=[case for case in collection['cases'] if case['kind']=='synthetic']
    assets={item['path']:item['sha256'] for case in collection['cases'] for item in case['resources']}
    for name,expected in assets.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Synthetic asset hash differs: {name}')
    destination.mkdir(parents=True,exist_ok=False)
    for name in assets:
        path=destination/name
        path.parent.mkdir(parents=True,exist_ok=True)
        copyfile(ROOT/name,path)
    (destination/'collection.json').write_bytes((json.dumps(collection,indent=2)+'\n').encode('utf-8'))
    print(f"Prepared {len(collection['cases'])} synthetic cases without labels.")


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('destination',type=Path)
    prepare(cli.parse_args().destination)
