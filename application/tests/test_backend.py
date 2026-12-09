import hashlib
import io
import json
import os
from pathlib import Path
import socket
import ssl
import sys
from time import monotonic,sleep
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend import sources
from backend.capture_quality import assess_capture
from backend.server import create_app
from backend import storage
from backend.worker import readable_status


def zip_bytes(resources):
    buffer=io.BytesIO()
    with ZipFile(buffer,'w') as archive:
        for name,data in resources.items():
            archive.writestr(name,data)
    return buffer.getvalue()


def test_extension_scope_is_bounded_and_roundtrips_in_saved_snapshot(tmp_path):
    tag=b'<meta name="paperproof-capture-v1" content="main;open=1;closed=9;hidden=23;unsupported=4">'
    payload=tag+b'<main><p>Approved contents of the page.</p></main>'
    snapshot=sources.upload_snapshot('capture.html',payload)
    snapshot.save(tmp_path/'source')
    assert sources.Snapshot.load(tmp_path/'source').capture_scope=={
        'region':'main','open':1,'closed':9,'hidden':23,'unsupported':4}
    assert sources.upload_snapshot('capture.html',payload.replace(b'hidden=23',b'hidden=7000')).capture_scope is None
    assert snapshot.trusted_demo is False


def wait_for(client,id):
    end=monotonic()+35
    while monotonic()<end:
        job=client.get(f'/api/jobs/{id}').json()
        if job['state'] in ('completed','failed'):
            return job
        sleep(.25)
    pytest.fail('job did not reach a terminal state')


def test_valid_archive_keeps_styles_and_disables_scripts():
    payload=zip_bytes({'site/index.html':'<link href="theme.css" rel="stylesheet"><main><h1>Report</h1></main>',
                       'site/theme.css':'h1{color:navy}'})
    snapshot=sources.upload_snapshot('site.zip',payload)
    assert snapshot.url.endswith('/site/index.html')
    assert len(snapshot.resources)==2
    assert snapshot.engine_source('id')['kind']=='public_snapshot'


@pytest.mark.parametrize('name,payload',[
    ('file.pdf',b'%PDF-1.4'),('file.html',b'\x00plain'),('archive.zip',b'broken'),
    ('file.html',b'<main><img src="file:///C:/private.png"></main>'),
])
def test_unsupported_inputs(name,payload):
    with pytest.raises(sources.SourceError):
        sources.upload_snapshot(name,payload)


def test_archive_traversal_and_wrong_digest():
    with pytest.raises(sources.SourceError,match='unsafe'):
        sources.upload_snapshot('site.zip',zip_bytes({'../index.html':'<main>Report</main>'}))
    url='https://offline.invalid/'
    manifest={'schema':'paperproof.source-collection.v1','cases':[{'url':url,'resources':[
        {'url':url,'path':'index.html','sha256':'0'*64}]}]}
    with pytest.raises(sources.SourceError,match='digest'):
        sources.upload_snapshot('site.zip',zip_bytes({'collection.json':json.dumps(manifest),
                                                      'index.html':'<main>Report</main>'}))


def test_zip_size_ratio_and_total_limits():
    html=b'<main>Example</main>'
    with pytest.raises(sources.SourceError,match='3 MB'):
        sources.archive_assets(zip_bytes({'index.html':html,'large.css':b'x'*(sources.ASSET_LIMIT+1)}))
    compact=io.BytesIO()
    with ZipFile(compact,'w',compression=ZIP_DEFLATED) as archive:
        archive.writestr('index.html',html)
        archive.writestr('large.css',b'x'*256_000)
    with pytest.raises(sources.SourceError,match='compression ratio'):
        sources.archive_assets(compact.getvalue())
    with pytest.raises(sources.SourceError,match='expanded-size'):
        sources.archive_assets(zip_bytes({f'{i}.css':b'x'*2_800_000 for i in range(7)}))


def test_ssrf_rejects_dangerous_schemes_and_private_dns(monkeypatch):
    for url in ('file:///C:/file','http://example.org','https://alice@example.org','https://host.local/',
                'https://example.org:7443','https://example.org\\@localhost/'):
        with pytest.raises(sources.SourceError):
            sources.safe_url(url)
    monkeypatch.setattr(socket,'getaddrinfo',lambda *args,**kwargs:[
        (None,None,None,None,('93.184.216.34',443)),(None,None,None,None,('192.168.1.1',443))])
    with pytest.raises(sources.SourceError,match='private'):
        sources.public_addresses('example.org')
    monkeypatch.setattr(socket,'getaddrinfo',lambda *args,**kwargs:[
        (None,None,None,None,('::1',443,0,0))])
    with pytest.raises(sources.SourceError,match='private'):
        sources.public_addresses('example.org')


def test_capture_redirect_is_validated_before_opening_second_socket(monkeypatch):
    calls=[]
    def lookup(host):
        return { 'example.org':'93.184.216.34', '127.0.0.1':'127.0.0.1'}[host]
    monkeypatch.setattr(socket,'getaddrinfo',lambda host,*a,**k:[
        (None,None,None,None,(lookup(host),443))])

    class Redirect:
        status=302
        def getheader(self,name):
            return 'https://127.0.0.1/' if name=='Location' else None

    class Connection:
        def __init__(self,host,address,timeout): calls.append((host,address))
        def request(self,*args,**kwargs): pass
        def getresponse(self): return Redirect()
        def close(self): pass
    monkeypatch.setattr(sources,'PinnedConnection',Connection)
    with pytest.raises(sources.SourceError,match='private'):
        sources.fetch('https://example.org',monotonic()+2,1000)
    assert calls==[('example.org','93.184.216.34')]


def test_same_host_redirect_checks_resolution_again(monkeypatch):
    answers=iter(['93.184.216.34','192.168.0.1'])
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**k:[(None,None,None,None,(next(answers),443))])
    opened=[]

    class RedirectConnection:
        status=302
        def __init__(self,host,address,timeout): opened.append(address)
        def request(self,*args,**kwargs): pass
        def getresponse(self): return self
        def getheader(self,name): return '/redirected'
        def close(self): pass

    monkeypatch.setattr(sources,'PinnedConnection',RedirectConnection)
    with pytest.raises(sources.SourceError,match='private'):
        sources.fetch('https://example.org/',monotonic()+2,1000)
    assert opened==['93.184.216.34']


def test_nonpublic_ranges_are_filtered_before_connect(monkeypatch):
    for address in ('169.254.1.1','100.64.0.1','0.0.0.0','224.0.0.1','::ffff:127.0.0.1','64:ff9b::a00:1','2002:a00:100::1'):
        monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**k:[(None,None,None,None,(address,443))])
        with pytest.raises(sources.SourceError,match='special-use'):
            sources.public_addresses('example.org')


def test_tls_connect_uses_pinned_address_but_original_tls_identity(monkeypatch):
    route=[]
    class Stream:
        def close(self): pass
    monkeypatch.setattr(socket,'create_connection',lambda dest,timeout:route.append(dest) or Stream())
    monkeypatch.setattr(ssl.SSLContext,'wrap_socket',lambda self,stream,server_hostname:route.append(server_hostname) or stream)
    conn=sources.PinnedConnection('example.org','93.184.216.34',2)
    conn.connect()
    assert route==[('93.184.216.34',443),'example.org']


def test_real_upload_worker_artifacts_and_security(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert client.get('/api/health',headers={'Host':'external.example'}).status_code==403
        assert client.post('/api/jobs/demo/disclosure',headers={'Origin':'https://external.example'}).status_code==403
        assert client.post('/api/jobs/file?name=fake.pdf',content=b'%PDF').status_code==422
        markup=b'''<!doctype html><main><h1>Script stayed disabled</h1>
          <script>document.querySelector('h1').innerText='Script ran'</script>
          <img src="https://blocked.invalid/a.png"><p>Independent source statement.</p></main>'''
        id=client.post('/api/jobs/file?name=notice.html',content=markup).json()['id']
        job=wait_for(client,id)
        assert job['state']=='completed',job.get('error')
        base=f'/api/jobs/{id}'
        report=client.get(base+'/report').json()
        actual={u['text'] for u in report['units']}
        assert 'Script stayed disabled' in actual and 'Script ran' not in actual
        assert report['source']['blocked_resource_count']>=1
        assert report['source']['capture_quality']==job['capture_quality']
        assert {'missing_resources','javascript_dependency'} <= {signal['kind'] for signal in job['capture_quality']['signals']}
        response=client.get(base+'/artifact/default.pdf')
        assert response.content.startswith(b'%PDF') and len(response.content)==report['outputs']['default']['bytes']
        assert client.get(base+'/pages/default/1').content.startswith(b'\x89PNG')
        assert client.get(base+'/artifact/report.json').json()==report
        assert 'Live application analysis' in client.get(base+'/artifact/report.md').text
        assert 'Capture quality' in client.get(base+'/artifact/report.md').text
        assert client.get(base+'/artifact/worker.log').status_code==404
        assert client.get(base+'/pages/adaptive/0').status_code==404
        assert client.post(base+'/policy',json={'overrides':{'not-a-unit':'required'}}).status_code==422


def test_public_capture_failure_is_persisted(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        id=client.post('/api/jobs/url',json={'url':'https://127.0.0.1/'}).json()['id']
        job=wait_for(client,id)
        assert job['state']=='failed' and 'private' in job['error']
        assert client.get(f'/api/jobs/{id}/report').status_code==404
        assert client.get('/api/jobs').json()[0]['state']=='failed'


def test_json_admission_is_bounded(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for host in ('user@localhost','localhost/path','localhost:bad','127.0.0.1:99999'):
            assert client.get('/api/health',headers={'Host':host}).status_code==403
        assert client.post('/api/jobs/url',json={'url':'x'*50_000}).status_code==413
        assert client.post('/api/jobs/url',content=iter([b'{"url":',b'"https://example.org/"}'])).status_code==411
        assert client.get('/api/jobs').json()==[]


def test_display_does_not_turn_absent_extraction_into_proven_loss():
    raw={'status':'uncertain','visual':{'status':'uncertain','reason':'no mapped glyphs'},
          'functional':{'status':'not_applicable'}}
    assert readable_status(raw)=='uncertain'
    assert readable_status(raw|{'visual':{'status':'uncertain','reason':'unsupported raster geometry'}})=='unsupported'


@pytest.mark.parametrize('details,expected',[
    ({'title':'Continue shopping','actions':['Continue shopping'],
      'text':'Click the button below to continue shopping.'},'access_interstitial'),
    ({'headings':['Sign in to continue'],'password':True},'login'),
    ({'headings':['Before you continue'],'actions':['Reject all','Accept all']},'consent'),
    ({'title':'404 Not Found'},'error_page'),
    ({'text':''},'sparse_content'),
    ({'text':'Products','hasScript':True},'javascript_dependency'),
])
def test_capture_quality_surfaces_only_possible_replay_issues(details,expected):
    evidence={'title':'','headings':[],'actions':[], 'text':'This complete static notice contains eleven ordinary words about public records.',
              'password':False,'hasScript':False,'hasImage':False}|details
    result=assess_capture(evidence)
    assert result['status']=='review'
    assert expected in {signal['kind'] for signal in result['signals']}


def test_capture_quality_avoids_common_footer_and_script_false_positives():
    evidence={'title':'Public notice','headings':['Library news'],'actions':['Continue shopping','Sign in','Accept all'],
              'text':'We use cookies in this example footer. The first section of the document explains ' * 15,
              'password':False,'hasScript':True,'hasImage':True}
    result=assess_capture(evidence)
    assert result['status']=='captured' and result['signals']==[]
    result=assess_capture(evidence,omitted_resources=2)
    assert result['status']=='review' and result['signals'][0]['kind']=='missing_resources'


def test_capture_quality_warning_preserves_interstitial_exports_and_empty_preview(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        markup=b'''<!doctype html><title>Continue shopping</title><main><h1>Continue shopping</h1>
          <p>Click the button below to continue shopping.</p><button>Continue shopping</button></main>'''
        id=client.post('/api/jobs/file?name=capture.html',content=markup).json()['id']
        job=wait_for(client,id)
        assert job['state']=='completed',job.get('error')
        assert [s['kind'] for s in job['capture_quality']['signals']]==['access_interstitial']
        base=f'/api/jobs/{id}'
        assert client.get(base+'/artifact/source.png').content.startswith(b'\x89PNG')
        assert client.get(base+'/artifact/adaptive.pdf').content.startswith(b'%PDF')
        assert client.get(base+'/report').json()['source']['capture_quality']['status']=='review'

        id=client.post('/api/jobs/file?name=empty.html',content=b'<html><body><main></main></body></html>').json()['id']
        job=wait_for(client,id)
        assert job['state']=='failed'
        assert [s['kind'] for s in job['capture_quality']['signals']]==['sparse_content']
        assert client.get(f'/api/jobs/{id}/artifact/source.png').content.startswith(b'\x89PNG')


def test_audit_ingress_limits_and_requires_both_files(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        base='/api/jobs/audit?name=source.html&pdf_name=original.pdf'
        assert client.post(base,content=b'%PDF-1.4').status_code==422
        assert client.post(base,content=b'%PDF-1.4',headers={'X-PaperProof-Source-Bytes':'15'}).status_code==422
        assert client.post(base,content=b'%PDF-1.4',headers={'X-PaperProof-Source-Bytes':'12000001'}).status_code==422
        body=b'<main>Source approved by user.</main>'
        headers={'X-PaperProof-Source-Bytes':str(len(body))}
        assert client.post(base,content=body+b'wrong file',headers=headers).status_code==422
        assert client.get('/api/jobs').json()==[]


def test_audit_preserves_original_and_stops_an_unrelated_pair(tmp_path):
    import pymupdf

    title='Riverside stormwater inspection checklist'
    first='Inspect the drainage pipe downstream of the old bridge.'
    second='Photograph the sediment buildup after each heavy storm.'
    missing='Record the flooded access points in the inspection register.'
    html=f'<!doctype html><title>{title}</title><main><h1>{title}</h1><p>{first}</p><p>{second}</p><p>{missing}</p></main>'.encode()

    def make_pdf(heading,paragraphs):
        with pymupdf.open() as pdf:
            pdf.set_metadata({'title':heading})
            page=pdf.new_page()
            for index,line in enumerate([heading,*paragraphs]):
                page.insert_text((30,40+25*index),line,fontsize=12)
            return pdf.tobytes()

    original=make_pdf(title,[first,second])
    unrelated=make_pdf('Contemporary chamber music tour',[
        'Violinists rehearse the opening movement with a small ensemble.',
        'Evening performances feature works written for two grand pianos.',
    ])

    with TestClient(create_app(tmp_path)) as client:
        def audit(payload):
            response=client.post('/api/jobs/audit?name=source.html&pdf_name=original.pdf',content=html+payload,
                                 headers={'X-PaperProof-Source-Bytes':str(len(html))})
            assert response.status_code==202,response.text
            job=wait_for(client,response.json()['id'])
            assert job['state']=='completed',job.get('error')
            base=f"/api/jobs/{job['id']}"
            assert client.get(base+'/artifact/default.pdf').content==payload
            assert client.get(base+'/artifact/adaptive.pdf').status_code==404
            assert client.get(base+'/artifact/source.png').content.startswith(b'\x89PNG')
            assert client.get(base+'/pages/default/1').content.startswith(b'\x89PNG')
            return base,client.get(base+'/report').json()

        base,report=audit(original)
        assert report['audit']['match']['status']=='matched' and report['audit']['verification_run']
        assert report['audit']['sha256']==hashlib.sha256(original).hexdigest()
        assert set(report['outputs'])=={'default'}
        absent=next(unit for unit in report['units'] if unit['text']==missing)
        assert absent['findings']['default']['audit_status']=='missing'
        assert absent['findings']['default']['status']=='uncertain'
        assert absent['scope']['group']=='visible'

        refresh=client.post(base+'/policy',json={'overrides':{}})
        assert refresh.status_code==202,refresh.text
        refreshed=wait_for(client,refresh.json()['id'])
        refreshed_base=f"/api/jobs/{refreshed['id']}"
        assert not refreshed['guided']
        assert client.get(refreshed_base+'/artifact/default.pdf').content==original
        assert client.get(refreshed_base+'/report').json()['section_review']==report['section_review']

        guided=client.post(base+'/policy',json={'overrides':{absent['id']:'required'}})
        assert guided.status_code==202,guided.text
        child=wait_for(client,guided.json()['id'])
        child_base=f"/api/jobs/{child['id']}"
        child_report=client.get(child_base+'/report').json()
        assert child['parent']==report['job'] and child_report['guided']
        assert client.get(child_base+'/artifact/default.pdf').content==original
        assert next(unit for unit in child_report['units'] if unit['id']==absent['id'])['policy']['origin']=='user'

        candidate=client.post(child_base+'/candidate')
        assert candidate.status_code==202,candidate.text
        cand_job=wait_for(client,candidate.json()['id'])
        assert cand_job['state']=='completed',cand_job.get('error')
        cand_report=client.get(f"/api/jobs/{cand_job['id']}/report").json()
        assert cand_report['candidate_for']==child['id'] and 'audit' not in cand_report
        repeated=cand_report['candidate_audit']
        assert repeated['compared'] and repeated['verification_run']
        assert repeated['original_sha256']==report['audit']['sha256']
        assert repeated['regenerated_sha256']==hashlib.sha256(
            client.get(f"/api/jobs/{cand_job['id']}/artifact/adaptive.pdf").content).hexdigest()
        assert any(absent['id'] in section['restored'] for section in repeated['changes'])
        assert any('Independently re-auditing' in event['name'] for event in cand_job['events'])
        assert client.get(base+'/artifact/default.pdf').content==original

        other_base,other=audit(unrelated)
        assert other['audit']['match']['status']=='mismatch'
        assert not other['audit']['verification_run'] and not other['units']
        assert client.post(other_base+'/candidate').status_code==409
        assert 'verification stopped' in client.get(other_base+'/artifact/report.md').text.lower()


def test_sections_identify_changed_values_table_rows_and_intentional_omissions(tmp_path):
    from playwright.sync_api import sync_playwright

    title='Reservoir mechanical inspection protocol'
    numeric='Operating pressure stays at 350 kilopascals throughout the inspection.'
    incomplete='Close the isolation valve before loosening the gauge and then drain the return pipe.'
    excluded='Decorative seasonal note printed only in the internal edition.'
    button='Maintenance requires a certified pump technician'
    interface='Search equipment records'
    source=f'''<!doctype html><title>{title}</title><main><h1>{title}</h1>
    <p>Technicians inspect the lower reservoir monthly during the scheduled shutdown.</p>
    <p>Store all maintenance documents in the facilities archive.</p>
    <search><h2>{interface}</h2><input type="search"></search>
    <section><h2>Inspection details</h2><p>Upstream controls belong to the northern maintenance team.</p>
    <p>{numeric}</p><p>{excluded}</p></section>
    <section><h2>Inspection details</h2><p>Downstream controls belong to the southern maintenance team.</p>
    <p>{incomplete}</p><div role="button">{button}</div>
    <table><thead><tr><th>Seal type</th><th>Approved material</th></tr></thead>
    <tbody><tr><td>Upper flange</td><td>Polymer compound</td></tr>
    <tr><td>Return collar</td><td>Graphite packing</td></tr></tbody></table></section></main>'''
    printed=source.replace(numeric,numeric.replace('350','380')).replace(incomplete,
        'Close the isolation valve before loosening the gauge.').replace(f'<p>{excluded}</p>','').replace(
        '<tr><td>Return collar</td><td>Graphite packing</td></tr>','').replace(
        f'<search><h2>{interface}</h2><input type="search"></search>','')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',chromium_sandbox=True)
        page=browser.new_page()
        page.set_content(printed)
        original=page.pdf(format='A4')
        browser.close()
    html=source.encode()
    with TestClient(create_app(tmp_path)) as client:
        response=client.post('/api/jobs/audit?name=inspection.html&pdf_name=inspection.pdf',
                             content=html+original,headers={'X-PaperProof-Source-Bytes':str(len(html))})
        assert response.status_code==202,response.text
        job=wait_for(client,response.json()['id'])
        base=f"/api/jobs/{job['id']}"
        report=client.get(base+'/report').json()
        units={unit['text']:unit for unit in report['units']}
        check=units[numeric]['findings']['default']
        assert check['audit_status']=='impaired' and '380' in check['structural']['observed']
        assert units[incomplete]['findings']['default']['audit_status']=='missing'
        repeated=[group for group in report['section_review']['sections'] if group['title']=='Inspection details']
        assert len(repeated)==2 and repeated[0]['id']!=repeated[1]['id']
        assert units[numeric]['id'] in repeated[0]['issues']
        assert units[incomplete]['id'] in repeated[1]['issues']
        assert {units[text]['id'] for text in ('Return collar','Graphite packing')} in [
            set(row['units']) for row in repeated[1]['rows']]
        assert units[interface]['id'] in report['section_review']['interface']
        assert units[button]['audit_policy']!='excluded'
        overrides={units[excluded]['id']:'excluded',units[interface]['id']:'required'}
        guided=client.post(base+'/policy',json={'overrides':overrides})
        assert guided.status_code==202,guided.text
        run=wait_for(client,guided.json()['id'])
        guided_base=f"/api/jobs/{run['id']}"
        result=client.get(guided_base+'/report').json()['section_review']
        assert units[excluded]['id'] in result['omissions']
        assert units[interface]['id'] not in result['interface']
        assert any(units[interface]['id'] in section['issues'] for section in result['sections'])
        assert client.get(guided_base+'/artifact/default.pdf').content==original
        candidate=client.post(guided_base+'/candidate')
        assert candidate.status_code==202,candidate.text
        run=wait_for(client,candidate.json()['id'])
        assert run['state']=='completed',run.get('error')
        repeated=client.get(f"/api/jobs/{run['id']}/report").json()['candidate_audit']
        assert any(units[excluded]['id'] in section['excluded_visible'] for section in repeated['changes'])


def test_pdf_addition_screen_distinguishes_reflow_from_new_text(tmp_path):
    import pymupdf
    from backend.audit_findings import possible_additions

    source=['Technicians inspect the lower reservoir monthly.', 'Store maintenance documents in the facilities archive.']

    def make_pdf(name, lines):
        path=tmp_path/name
        with pymupdf.open() as pdf:
            page=pdf.new_page()
            for index, text in enumerate(lines):
                page.insert_text((22,35+35*index),text)
            pdf.save(path)
        return path

    original=make_pdf('original.pdf',[source[1]])
    regenerated=make_pdf('new.pdf',[' '.join(source),'An unscheduled security review requires two additional clearances.'])
    result=possible_additions(original,regenerated,[{'text':text} for text in source])
    assert result['total']==1 and 'clearances' in result['examples'][0]['text']


def test_extension_origin_authentication_limits_and_generated_pdf_audit(tmp_path,monkeypatch):
    ext='abcdefghijklmnoabcdefghijklmnopq'[:32].replace('q','a')
    secret='local_bridge_test_key_'+'A'*32
    monkeypatch.setenv('PAPERPROOF_EXTENSION_ID',ext)
    monkeypatch.setenv('PAPERPROOF_BRIDGE_TOKEN',secret)
    root='http://127.0.0.1:8040'
    origin='chrome-extension://'+ext
    headers={'Origin':origin,'Authorization':'Bearer '+secret,'Content-Type':'text/html'}
    html=b'''<!doctype html><title>Stormwater inspection guide</title>
    <meta name="paperproof-capture-v1" content="main;open=0;closed=0;hidden=0;unsupported=0">
    <main><h1>Stormwater inspection guide</h1>
    <p>Inspect the lower drainage outlet after prolonged heavy rainfall.</p>
    <p>Record sediment depth in the maintenance log before clearing debris.</p></main>'''
    with TestClient(create_app(tmp_path),base_url=root) as client:
        endpoint='/api/extension/export'
        assert client.post(endpoint,content=html,headers=headers|{'Origin':'https://example.org'}).status_code==403
        assert client.post(endpoint,content=html,headers=headers|{'Authorization':'wrong'}).status_code==401
        assert client.post(endpoint,content=html,headers=headers|{'Host':'localhost:8040'}).status_code==403
        assert client.post('/api/jobs/url',json={'url':'https://www.irs.gov/'},headers={'Origin':origin}).status_code==403
        preflight=client.options(endpoint,headers={'Origin':origin,'Access-Control-Request-Method':'POST',
            'Access-Control-Request-Headers':'authorization, content-type'})
        assert preflight.status_code==204 and preflight.headers['Access-Control-Allow-Origin']==origin
        assert client.post(endpoint,content=b'x'*(2_000_001),headers=headers).status_code==413
        assert client.post(endpoint,content=b'<p>Not an approved capture</p>',headers=headers).status_code==422
        response=client.post(endpoint,content=html,headers=headers)
        assert response.status_code==202,response.text
        id=response.json()['id']
        result=wait_for(client,id)
        assert result['state']=='completed',result
        report=client.get(f'/api/jobs/{id}/report').json()
        assert report['managed_export'] and report['audit']['verification_run']
        assert set(report['outputs'])=={'default'}
        assert client.get(f'/api/jobs/{id}/artifact/default.pdf').content.startswith(b'%PDF-')
        status=client.post(f'/api/extension/status/{id}',headers=headers)
        assert status.status_code==200 and status.json()['state']=='completed'
        assert 'units' not in status.json() and 'source' not in status.json()
        assert client.post(f'/api/extension/status/{id}',content=b'body',headers=headers).status_code==413


@pytest.mark.skipif(os.name!='nt',reason='Windows readers can deny replacement while holding a file handle')
def test_atomic_job_status_update_retries_a_windows_sharing_error(tmp_path,monkeypatch):
    path=tmp_path/'state.json'
    path.write_text('{"state":"queued"}',encoding='utf-8')
    replace=os.replace
    calls=[]
    def blocked_once(source,dest):
        calls.append(dest)
        if len(calls)==1:
            raise PermissionError('transient reader')
        replace(source,dest)
    monkeypatch.setattr(os,'replace',blocked_once)
    storage.write(path,{'state':'running'})
    assert calls==[path,path] and storage.read(path)=={'state':'running'}
    assert list(tmp_path.iterdir())==[path]


@pytest.mark.skipif(os.name!='nt',reason='Tests transient Windows read sharing errors')
def test_job_status_read_retries_during_atomic_replacement(tmp_path,monkeypatch):
    path=tmp_path/'state.json'
    path.write_text('{"state":"running"}',encoding='utf-8')
    original=Path.read_text
    calls=[]

    def read_after_replace(target,*args,**kwargs):
        calls.append(target)
        if len(calls)==1:
            raise PermissionError('replacement in progress')
        return original(target,*args,**kwargs)

    monkeypatch.setattr(Path,'read_text',read_after_replace)
    assert storage.read(path)=={'state':'running'}
    assert calls==[path,path]
