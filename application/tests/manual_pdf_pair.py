"""Re-audit a locally retained full/incomplete PDF pair without changing the original jobs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request, urlopen

import pymupdf


def job_files(folder):
    report=json.loads((folder/'report.json').read_text(encoding='utf-8'))
    manifest=json.loads((folder/'source/manifest.json').read_text(encoding='utf-8'))
    if len(manifest['resources'])!=1:
        raise ValueError('This regression expects the same self-contained HTML snapshot in both jobs.')
    asset=manifest['resources'][0]
    source=(folder/'source'/asset['file']).read_bytes()
    assert sha256(source).hexdigest()==asset['sha256']
    return source, folder/'pdf'/f"{report['source_id']}__default.pdf", report


def run(base, full, incomplete, expected_sections, data=None):
    def request(path, data=None, headers=None, *, as_json=True):
        with urlopen(Request(base+path,data,headers or {}),timeout=20) as response:
            return json.load(response) if as_json else response.read()

    def wait(job):
        path=f'/api/jobs/{job}'
        deadline=monotonic()+115
        while monotonic()<deadline:
            state=request(path)
            if state['state']=='failed':
                raise RuntimeError(state.get('error','The job failed.'))
            if state['state']=='completed':
                return request(path+'/report')
            sleep(.5)
        raise TimeoutError('The job did not reach a terminal state.')

    sources, originals, initial, audited = [], [], [], []
    for label, folder in [('complete',full),('incomplete',incomplete)]:
        source, path, previous=job_files(folder)
        original=path.read_bytes()
        digest=sha256(original).hexdigest()
        assert previous['audit']['sha256']==digest
        job=request(f'/api/jobs/audit?name=snapshot.html&pdf_name={label}.pdf',source+original,
                    {'X-PaperProof-Source-Bytes':str(len(source))})['id']
        report=wait(job)
        assert report['audit']['match']['status']=='matched' and report['audit']['sha256']==digest
        assert request(f'/api/jobs/{job}/artifact/default.pdf',as_json=False)==original
        sources.append(source)
        originals.append((path,digest))
        initial.append(previous)
        audited.append(report)
    assert sources[0]==sources[1]

    summaries={}
    for label, report, previous, (path,digest) in zip(('complete','incomplete'),audited,initial,originals):
        review=report['section_review']
        assert review['counts']['source_items']==len(previous['units'])
        assert {(u['path'],u['kind'],u['text']):u['findings']['default'] for u in report['units']}=={
            (u['path'],u['kind'],u['text']):u['findings']['default'] for u in previous['units']}
        topics=[group['title'] for group in review['sections'] if group['issues'] or group['rows']]
        assert set(topics)==(set() if label=='complete' else set(expected_sections)),topics
        by_id={unit['id']:unit for unit in report['units']}
        interface={by_id[key]['scope']['interface'] for key in review['interface']
                   if by_id[key]['findings']['default']['audit_status'] in ('missing','impaired')}
        with pymupdf.open(path) as pdf:
            links=sum(len(page.get_links()) for page in pdf)
        summaries[label]={'job':report['job'],'raw_counts':review['counts'],'sections':topics,
                          'interface_issue_types':sorted(interface),'link_annotations':links,'sha256':digest}

    parent=audited[1]['job']
    child=request(f'/api/jobs/{parent}/candidate',b'')['id']
    result=wait(child)
    re_audit=result['candidate_audit']
    assert re_audit['compared'] and re_audit['verification_run']
    assert re_audit['original_sha256']==originals[1][1]
    assert re_audit['regenerated_sha256']==sha256(request(f'/api/jobs/{child}/artifact/adaptive.pdf',as_json=False)).hexdigest()
    if data is not None:
        for job in (parent,child):
            manifest=data/job/'source/manifest.json'
            assert re_audit['source_manifest_sha256']==sha256(manifest.read_bytes()).hexdigest()
    restored={section['title']:len(section['restored']) for section in re_audit['changes'] if section['restored']}
    assert set(expected_sections)<=restored.keys()
    assert all(sha256(path.read_bytes()).hexdigest()==digest for path,digest in originals)
    summaries['separate']={'job':child,'matched':re_audit['match']['status'],'restored':restored,
                           'counts':re_audit['section_review']['counts'],
                           'link_annotations':re_audit['link_annotations'],
                           'possible_text_additions':re_audit['possible_additions']['total'],
                           'regenerated_sha256':re_audit['regenerated_sha256']}
    return summaries


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base',default='http://127.0.0.1:8049')
    cli.add_argument('--full',type=Path,required=True)
    cli.add_argument('--incomplete',type=Path,required=True)
    cli.add_argument('--section',action='append',required=True)
    cli.add_argument('--data',type=Path,help='Data directory of the isolated running service')
    args=cli.parse_args()
    print(json.dumps(run(args.base,args.full,args.incomplete,args.section,args.data),indent=2))
