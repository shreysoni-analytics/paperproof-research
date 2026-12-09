"""Commit or verify the exact completed run bytes, with no access to annotations."""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import SEAL, bundle_receipt, canonical, verify_seal


def seal(run):
    target = run/SEAL
    if target.exists():
        raise ValueError('a sealed result cannot be replaced')
    receipt = bundle_receipt(run)
    with target.open('xb') as stream:
        stream.write(canonical(receipt))
    verify_seal(run,receipt['digest'])
    return receipt['digest']


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('run',type=Path)
    cli.add_argument('--verify',metavar='EXPECTED_SHA256')
    args=cli.parse_args()
    if args.verify:
        verify_seal(args.run,args.verify)
        print(args.verify)
    else:
        print(seal(args.run))
