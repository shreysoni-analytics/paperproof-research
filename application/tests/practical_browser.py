"""Browser acceptance for uploading, reviewing and auditing the user's PDF."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from time import monotonic, sleep

from playwright.sync_api import expect, sync_playwright


SOURCE = b'''<!doctype html><meta name="paperproof-capture-v1" content="main;open=0;closed=1;hidden=1;unsupported=0">
<title>Regional Flood Preparedness Guide</title>
<nav><a href="https://example.org/help">Help and support</a></nav><main>
<h1>Regional Flood Preparedness Guide</h1>
<p>Keep battery powered radios with emergency supply provisions.</p>
<p>Residents should practice safe evacuation procedures before storms.</p>
<p>Record every designated shelter contact on a printed card.</p>
<details><summary>Special access</summary><p>Review backup arrangements for transportation and accessibility.</p></details>
<p hidden>Hidden interface label for testing.</p></main>'''
MISSING = b'<p>Record every designated shelter contact on a printed card.</p>'
UNRELATED = '''<title>Antique Ceramic Collections</title><h1>Antique Ceramic Collections</h1>
<p>Glazed porcelain vases exhibit cobalt pigments and decorative motifs.</p>
<p>Collectors document kiln construction, pottery origins, and antique signatures.</p>'''


def run(base, screenshots):
    screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',chromium_sandbox=True)
        context=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
        native=context.new_page()
        native.set_content(SOURCE.replace(MISSING,b'').decode())
        original=native.pdf(format='A4',print_background=True)
        native.set_content(UNRELATED)
        unrelated=native.pdf(format='A4',print_background=True)
        native.close()
        page=context.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(base+'/#workspace')

        def submit(button,target):
            with page.expect_response(lambda res:target in res.url and res.request.method=='POST') as event:
                button.click()
            assert event.value.status==202,event.value.text()
            return event.value.json()['id']

        def report(job):
            url=base+'/api/jobs/'+job
            deadline=monotonic()+60
            while monotonic()<deadline:
                state=page.request.get(url).json()
                assert state['state']!='failed',state.get('error')
                if state['state']=='completed':
                    return page.request.get(url+'/report').json()
                sleep(.3)
            raise AssertionError('Job did not finish')

        page.get_by_role('button',name='Capture from Chrome').click()
        expect(page.get_by_text('chrome://extensions')).to_be_visible()
        page.screenshot(path=screenshots/'01-chrome-workflow.png',animations='disabled')
        page.get_by_role('button',name='Audit with the saved snapshot').click()
        page.get_by_label('HTML snapshot or ZIP').set_input_files({'name':'flood.html','mimeType':'text/html','buffer':SOURCE})
        pdf_field=page.get_by_label('Existing PDF',exact=True)
        pdf_field.set_input_files({'name':'flood.pdf','mimeType':'application/pdf','buffer':original})
        expect(page.get_by_role('button',name='Audit PDF')).to_be_disabled()
        page.get_by_role('checkbox',name=re.compile('I approved')).check()
        job=submit(page.get_by_role('button',name='Audit PDF'),'/api/jobs/audit?')
        audit=report(job)
        assert audit['audit']['verification_run'] and audit['audit']['match']['status']=='matched',audit['audit']
        assert audit['audit']['sha256']==sha256(original).hexdigest()
        assert set(audit['outputs'])=={'default'}
        assert audit['source']['capture_scope']=={'region':'main','open':0,'closed':1,'hidden':1,'unsupported':0}
        assert any(item['scope']['group']=='collapsed' for item in audit['units'])
        assert any(item['scope']['group']=='navigation' for item in audit['units'])
        expect(page.get_by_role('img',name='Offline source webpage preview')).to_be_visible(timeout=12000)
        expect(page.get_by_text('0 open and 1 closed sections',exact=False)).to_be_visible()
        expect(page.get_by_role('complementary',name='Capture review')).to_be_visible()
        page.screenshot(path=screenshots/'02-audit-source-review.png',animations='disabled')
        page.get_by_role('button',name='Review uploaded PDF').click()
        expect(page.get_by_role('img',name='Uploaded PDF page 1')).to_be_visible()
        with page.expect_download() as download:
            page.get_by_role('link',name='Download Uploaded PDF').click()
        assert Path(download.value.path()).read_bytes()==original
        guide=re.compile('^Regional Flood Preparedness Guide$')
        page.locator('summary').filter(has_text=guide).click()
        page.screenshot(path=screenshots/'06-audit-sections.png',animations='disabled')
        missing=page.get_by_role('button',name=re.compile('Record every designated shelter contact'))
        expect(missing).to_contain_text('Text unmatched')
        missing.click()
        expect(page.get_by_text('A complete text match could not be found',exact=False)).to_be_visible()
        page.screenshot(path=screenshots/'03-existing-pdf-findings.png',animations='disabled')
        page.get_by_role('combobox',name=re.compile('Override policy for Record every')).select_option('required')
        guided_id=submit(page.get_by_role('button',name='Run guided policy'),'/policy')
        guided=report(guided_id)
        assert guided['guided'] and guided['audit']['sha256']==audit['audit']['sha256']
        assert any(item['policy']['origin']=='user' for item in guided['units'])
        page.get_by_role('button',name='Review uploaded PDF').click(timeout=12000)
        page.get_by_role('button',name='Run details').click()
        expect(page.get_by_text('Original engine counts',exact=True)).to_be_visible()
        child=submit(page.get_by_role('button',name='Generate and re-audit a separate PDF'),'/candidate')
        generated=report(child)
        assert generated['candidate_for']==guided_id
        assert 'adaptive' in generated['outputs'] and 'audit' not in generated
        repeated=generated['candidate_audit']
        assert repeated['compared'] and repeated['original_sha256']==sha256(original).hexdigest()
        assert any(item['restored'] for item in repeated['changes'])
        expect(page.get_by_role('heading',name='Separate PDF re-audit')).to_be_visible()
        with page.expect_download() as regenerated:
            page.get_by_role('link',name='Download Regenerated PDF').click()
        assert sha256(Path(regenerated.value.path()).read_bytes()).hexdigest()==repeated['regenerated_sha256']
        expect(page.get_by_text('New PDF generated from the saved source.',exact=True)).to_be_visible(timeout=12000)
        page.locator('summary').filter(has_text=guide).click()
        page.screenshot(path=screenshots/'04-separate-candidate.png',animations='disabled')
        page.set_viewport_size({'width':390,'height':844})
        page.get_by_role('button',name='Open section findings').click()
        expect(page.get_by_role('heading',name='What changed in the new PDF')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({'width':1440,'height':1000})
        sources=page.get_by_role('button',name='Toggle sources')
        if sources.get_attribute('aria-expanded')=='false':
            sources.click()
        pdf_field.set_input_files({'name':'unrelated.pdf','mimeType':'application/pdf','buffer':unrelated})
        page.get_by_role('checkbox',name=re.compile('I approved')).check()
        different=submit(page.get_by_role('button',name='Audit PDF'),'/api/jobs/audit?')
        bad=report(different)
        assert bad['audit']['match']['status']=='mismatch' and not bad['audit']['verification_run'] and not bad['units']
        expect(page.get_by_label('Document match evidence')).to_contain_text('Verification stopped',timeout=12000)
        page.screenshot(path=screenshots/'05-mismatch-stopped.png',animations='disabled')
        assert page.request.get(base+'/api/jobs/'+different+'/artifact/default.pdf').body()==unrelated
        assert not errors,errors
        browser.close()
    return {'matched':job,'guided':guided_id,'candidate':child,'mismatch':different,'page_errors':errors}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base',default='http://127.0.0.1:8048')
    cli.add_argument('--screenshots',default='screenshots/practical-upgrade',type=Path)
    args=cli.parse_args()
    print(json.dumps(run(args.base,args.screenshots),indent=2))
