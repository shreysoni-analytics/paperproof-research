"""Prepare arm-masked PDF packets and translate separately frozen annotations."""
import argparse
from pathlib import Path
import secrets
import shutil
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import ARMS, read, sha, verify_seal, write


def issue(run,digest,engine_digest,packet,private):
    meta,predictions=verify_seal(run,digest)
    if meta['engine_manifest_sha256']!=engine_digest:
        raise ValueError('the sealed run is from a different frozen engine')
    paths=[p.resolve() for p in (run,packet,private)]
    if len(set(paths))!=3 or any(a.is_relative_to(b) for a in paths for b in paths if a!=b):
        raise ValueError('run, reviewer packet and private custody must be separate directories')
    if packet.exists() or private.exists():
        raise ValueError('refusing to replace an existing custody packet or mapping')
    packet.mkdir(parents=True)
    private.mkdir(parents=True)
    public={}
    mapping={}
    for case in meta['planned_case_ids']:
        public[case]=[]
        mapping[case]={}
        arms=list(ARMS)
        secrets.SystemRandom().shuffle(arms)
        for arm in arms:
            id='e_'+secrets.token_hex(12)
            record=predictions['cases'][case]['arms'][arm]
            pdf=record.get('pdf')
            destination=packet/f'{id}.pdf'
            if pdf:
                shutil.copyfile(run/pdf,destination)
                if sha(destination)!=record['pdf_sha256']:
                    raise ValueError('reviewer PDF differs from frozen PDF')
            public[case].append({'export_id':id,'pdf':destination.name if pdf else None,
                                 'sha256':record['pdf_sha256'] if pdf else None})
            mapping[case][id]=arm
    write(packet/'PACKET.json',{'schema':'paperproof.review-packet.v1','cases':public})
    write(private/'ARM_MAPPING.json',{'schema':'paperproof.arm-mapping.v1','prediction_digest':digest,
          'engine_digest':engine_digest,'packet_sha256':sha(packet/'PACKET.json'),'mapping':mapping})
    return sha(private/'ARM_MAPPING.json')


def translate(review_file,mapping_file,review_digest,mapping_digest,out):
    if sha(review_file)!=review_digest or sha(mapping_file)!=mapping_digest:
        raise ValueError('review or arm mapping does not match its independent commitment')
    review=read(review_file)
    private=read(mapping_file)
    if review.get('schema')!='paperproof.masked-annotations.v1' or review['packet_sha256']!=private['packet_sha256']:
        raise ValueError('review does not match its issued packet')
    if out.exists():
        raise ValueError('refusing to overwrite translated annotations')
    translated=[]
    for page in review['pages']:
        mapping=private['mapping'][page['case']]
        layout={mapping[id]:status for id,status in page.get('layout',{}).items()}
        units=[unit | {'observed':{mapping[id]:state for id,state in unit['observed'].items()}}
               for unit in page['units']]
        translated.append(page | {'layout':layout,'units':units})
    write(out,{'schema':'paperproof.annotations.v1','pages':translated,
               'prediction_digest':private['prediction_digest'],'engine_manifest_sha256':private['engine_digest'],
               'masked_annotations_sha256':review_digest,'arm_mapping_sha256':mapping_digest})
    return sha(out)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='command',required=True)
    build=sub.add_parser('issue')
    for arg in ('run','packet','private'):
        build.add_argument('--'+arg,type=Path,required=True)
    build.add_argument('--expected-digest',required=True)
    build.add_argument('--expected-engine-digest',required=True)
    key=sub.add_parser('translate')
    for arg in ('review','mapping','out'):
        key.add_argument('--'+arg,type=Path,required=True)
    key.add_argument('--review-sha256',required=True)
    key.add_argument('--mapping-sha256',required=True)
    options=cli.parse_args()
    if options.command=='issue':
        print(issue(options.run,options.expected_digest,options.expected_engine_digest,options.packet,options.private))
    else:
        print(translate(options.review,options.mapping,options.review_sha256,options.mapping_sha256,options.out))
