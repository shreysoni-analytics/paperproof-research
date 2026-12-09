"""Headless Chromium acceptance run against the built frontend and real worker."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
from time import monotonic, sleep
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright


def run(base,screenshots):
    steps=[]
    screenshots.mkdir(parents=True,exist_ok=True)
    errors=[]
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(channel='chrome',chromium_sandbox=True)
        context=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1,accept_downloads=True)
        page=context.new_page()
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('console',lambda message:errors.append(message.text) if message.type=='error'
                and not message.text.startswith('Failed to load resource: the server responded with a status of 422') else None)
        page.goto(base,wait_until='networkidle')
        expect(page.get_by_role('heading',name=re.compile('The PDF exported successfully'))).to_be_visible()
        page.get_by_role('button',name='Default PDF',exact=True).click()
        page.get_by_role('button',name='Adaptive PDF',exact=True).click()
        expect(page.get_by_role('img',name=re.compile('Adaptive PDF crop.*Leave frosted jars'))).to_be_visible()
        page.screenshot(path=screenshots/'00-landing.png',full_page=True,animations='disabled')
        page.get_by_role('button',name='Explore a demonstration').click()
        page.get_by_role('button',name=re.compile('Known failure')).click()
        page.get_by_role('button',name='Blanket PDF',exact=True).click()
        page.screenshot(path=screenshots/'06-gallery-overlay.png',full_page=True,animations='disabled')
        page.get_by_role('button',name=re.compile('Selective recovery')).click()
        page.get_by_role('button',name='Adaptive PDF',exact=True).click()
        page.screenshot(path=screenshots/'07-gallery-disclosure.png',full_page=True,animations='disabled')

        def wait_report(id):
            deadline=monotonic()+45
            while monotonic()<deadline:
                state=page.request.get(f'{base}/api/jobs/{id}').json()
                if state['state']=='failed':
                    raise AssertionError(state.get('error'))
                if state['state']=='completed':
                    return page.request.get(f'{base}/api/jobs/{id}/report').json()
                sleep(.2)
            raise AssertionError('job did not complete')

        def click_run(button,path):
            with page.expect_response(lambda res:res.url.endswith(path) and res.request.method=='POST') as event:
                button.click()
            assert event.value.status==202,event.value.text()
            return event.value.json()['id']

        def demo(name,title):
            id=click_run(page.get_by_role('button',name=f'Run {title}'),f'/api/jobs/demo/{name}')
            report=wait_report(id)
            expect(page.get_by_role('img',name='Adaptive recovery page 1')).to_be_visible(timeout=10000)
            return id,report

        id=click_run(page.get_by_role('button',name='Run this demonstration'),'/api/jobs/demo/disclosure')
        report=wait_report(id)
        expect(page.get_by_role('img',name='Adaptive recovery page 1')).to_be_visible(timeout=10000)
        results=[u for u in report['units'] if 'Leave frosted jars' in u['text'] or 'Return missing-lid crates' in u['text']]
        assert len(results)==2 and all(x['findings']['adaptive']['display']=='verified' for x in results)
        assert all(x['findings']['default']['display']!='verified' for x in results)
        page.screenshot(path=screenshots/'01-workspace.png',full_page=True,animations='disabled')
        page.get_by_role('button',name='Enter focus mode').click()
        expect(page.get_by_role('complementary',name='Findings inspector')).to_have_count(0)
        page.get_by_role('button',name='Exit focus mode').click()
        page.get_by_role('button',name='Single-document view').click()
        expect(page.get_by_role('img',name='Default print page 1')).to_have_count(0)
        page.get_by_role('combobox',name='Single document').select_option('default')
        expect(page.get_by_role('img',name='Default print page 1')).to_be_visible()
        page.get_by_role('button',name='Side-by-side view').click()
        page.get_by_role('button',name='Full screen',exact=True).click()
        expect(page.get_by_role('button',name='Exit full screen').or_(page.get_by_text(re.compile('Browser full screen unavailable')))).to_be_visible()
        if page.evaluate('Boolean(document.fullscreenElement)'):
            page.get_by_role('button',name='Exit full screen').click()
        else:
            expect(page.get_by_text(re.compile('Browser full screen unavailable'))).to_be_visible()
            page.get_by_role('button',name='Exit focus mode').click()
        page.get_by_role('combobox',name='Page fit').select_option('page')
        page.get_by_role('combobox',name='Page fit').select_option('width')
        expect(page.get_by_role('img',name='Default print page 1')).to_be_visible()
        with page.expect_download() as pdf_download:
            page.get_by_role('link',name='Download Adaptive recovery PDF').click()
        actual=Path(pdf_download.value.path()).read_bytes()
        expected=page.request.get(f'{base}/api/jobs/{id}/artifact/adaptive.pdf').body()
        assert actual.startswith(b'%PDF') and sha256(actual).digest()==sha256(expected).digest()
        assert len(actual)==report['outputs']['adaptive']['bytes']
        with page.expect_download() as json_download:
            page.get_by_role('link',name='Download JSON report').click()
        assert json.loads(Path(json_download.value.path()).read_text(encoding='utf-8'))==report
        steps.append('Actual disclosure job, two recovered units, matching PDF and JSON downloads')

        page.get_by_role('button',name='Source',exact=True).click()
        expect(page.get_by_role('img',name='Offline source webpage preview')).to_be_visible()
        page.get_by_role('button',name='PDFs',exact=True).click()
        page.get_by_role('button',name='Select items').click()
        page.get_by_role('checkbox',name=re.compile('Select Leave frosted jars')).check()
        page.get_by_role('combobox',name='Apply policy to selected items').select_option('required')
        page.get_by_role('button',name='Hide inspector').click()
        page.get_by_role('button',name='Toggle inspector').click()
        expect(page.get_by_text('1 pending policy change',exact=True)).to_be_visible()
        page.get_by_role('button',name='Clear',exact=True).click()
        page.get_by_role('textbox',name='Search source content').fill('Leave frosted jars')
        page.get_by_role('button',name=re.compile('Leave frosted jars')).click()
        expect(page.get_by_label('Located content evidence')).to_be_visible()
        page.get_by_role('button',name='Inspection overlays').click()
        expect(page.get_by_label('Located content evidence')).to_have_count(0)
        page.get_by_role('button',name='Inspection overlays').click()
        page.get_by_role('button',name='Zoom in').click()
        expect(page.get_by_text('115%',exact=True)).to_be_visible()
        page.get_by_role('button',name='Zoom out').click()
        page.screenshot(path=screenshots/'05-selective-recovery.png',full_page=True,animations='disabled')
        page.get_by_role('combobox',name=re.compile('Override policy for Leave frosted')).select_option('excluded')
        guided=click_run(page.get_by_role('button',name='Run guided policy'),f'/api/jobs/{id}/policy')
        guided_report=wait_report(guided)
        assert guided_report['guided']
        assert any(u['policy']['origin']=='user' and u['policy']['policy']=='excluded' for u in guided_report['units'])
        page.get_by_role('button',name='Run details').click()
        expect(page.get_by_text('User-guided recovery was not evaluated in the frozen exploratory pilot.')).to_be_visible(timeout=10000)
        steps.append('Source preview, inventory search, matched overlays, bulk policy drafts and separate guided run')

        _,trade=demo('tradeoff','Hollowtree clinic signpost')
        assert trade['outputs']['blanket']['pages']==1
        assert page.request.get(base+'/api/research/archive/tradeoff/blanket').body().startswith(b'%PDF')
        overlay,fail=demo('overlay','Maple Sound delivery docket')
        target=next(u for u in fail['units'] if 'Lot M-19' in u['text'])
        assert target['findings']['adaptive']['display']=='missing' and target['findings']['blanket']['display']=='verified'
        assert fail['recovery']['fallback']
        page.get_by_role('combobox',name='Compare with').select_option('blanket')
        expect(page.get_by_role('img',name='Blanket recovery page 1')).to_be_visible()
        page.screenshot(path=screenshots/'02-known-failure.png',full_page=True,animations='disabled')
        steps.append('Trade-off run with archived PDF and overlay failure independently inspected in three real PDFs')

        page.get_by_role('link',name='Research lab').click()
        expect(page.get_by_role('heading',name='Research laboratory')).to_be_visible(timeout=10000)
        expect(page.get_by_text('Adaptive positive-decision precision')).to_be_visible()
        expect(page.get_by_text('99.5%',exact=True)).to_be_visible()
        for arm,count in [('Screen media',199),('Blanket recovery',204)]:
            row=page.get_by_role('row').filter(has=page.get_by_role('rowheader',name=arm,exact=True))
            expect(row.get_by_role('cell',name=f'100.0% {count}/{count}',exact=True)).to_be_visible()
        expect(page.get_by_text(re.compile('formal independent holdout remains unexecuted'))).to_be_visible()
        page.screenshot(path=screenshots/'03-research-lab.png',full_page=True,animations='disabled')
        steps.append('Frozen research laboratory, precision label, metrics and formal-holdout disclosure')

        page.get_by_role('link',name='Workspace',exact=True).click()
        page.get_by_role('button',name='Upload',exact=True).click()
        page.locator('#source-file').set_input_files({'name':'bad.pdf','mimeType':'application/pdf','buffer':b'%PDF'})
        page.get_by_role('button',name='Analyze file').click()
        expect(page.get_by_role('alert')).to_contain_text('unsupported')
        page.get_by_role('button',name='Dismiss error').click()
        buffer=io.BytesIO()
        with ZipFile(buffer,'w') as archive:
            archive.writestr('index.html','<!doctype html><link rel="stylesheet" href="theme.css"><main><h1>Saved capture test</h1><p>Zip replay.</p><p style="display:none">A hidden budget note.</p></main>')
            archive.writestr('theme.css','h1 { color: #164965; }')
        page.locator('#source-file').set_input_files({'name':'capture.zip','mimeType':'application/zip','buffer':buffer.getvalue()})
        zipped=click_run(page.get_by_role('button',name='Analyze file'),'/api/jobs/file?name=capture.zip')
        zipped_report=wait_report(zipped)
        assert zipped_report['source']['mode']=='snapshot'
        assert any(u['text']=='A hidden budget note.' and u['findings']['adaptive']['display']=='uncertain'
                   for u in zipped_report['units'])
        if zipped_report['source'].get('capture_quality',{}).get('status')=='review':
            page.get_by_role('button',name='PDFs',exact=True).click(timeout=10000)
        page.get_by_role('combobox',name='Filter verification status').select_option('uncertain',timeout=10000)
        expect(page.get_by_role('button',name=re.compile('A hidden budget note.*Uncertain'))).to_be_visible()

        interstitial=b'<!doctype html><title>Continue shopping</title><main><h1>Continue shopping</h1><p>Click the button below to continue shopping.</p><button>Continue shopping</button></main>'
        page.locator('#source-file').set_input_files({'name':'interstitial.html','mimeType':'text/html','buffer':interstitial})
        flagged=click_run(page.get_by_role('button',name='Analyze file'),'/api/jobs/file?name=interstitial.html')
        flag_report=wait_report(flagged)
        assert flag_report['source']['capture_quality']['status']=='review'
        assert 'access_interstitial' in {signal['kind'] for signal in flag_report['source']['capture_quality']['signals']}
        expect(page.get_by_text('Export completed, but the captured page may not represent the intended webpage.')).to_be_visible(timeout=10000)
        expect(page.get_by_role('img',name='Offline source webpage preview')).to_be_visible()
        expect(page.get_by_role('complementary',name='Capture review')).to_be_visible()
        expect(page.get_by_label('Estimated document outcomes')).to_have_count(0)
        page.screenshot(path=screenshots/'08-capture-warning.png',full_page=True,animations='disabled')

        html=b'<style>section+section{break-before:page}</style><section><h1>Page one</h1></section><section><h1>Page two</h1></section>'
        missing_route=re.compile(r'/api/jobs/[0-9a-f]{32}/report$')
        page.route(missing_route,lambda route:route.fulfill(status=200,content_type='text/plain',body='Unavailable report'),times=1)
        page.locator('#source-file').set_input_files({'name':'pages.html','mimeType':'text/html','buffer':html})
        multipage=click_run(page.get_by_role('button',name='Analyze file'),'/api/jobs/file?name=pages.html')
        assert wait_report(multipage)['outputs']['default']['pages']==2
        page.get_by_role('button',name='Retry loading report').click(timeout=10000)
        page.get_by_role('button',name='PDFs',exact=True).click()
        page.get_by_role('button',name='Next page').click()
        expect(page.get_by_role('img',name='Default print page 2')).to_be_visible()
        expect(page.get_by_role('img',name='Adaptive recovery page 2')).to_be_visible()
        page.get_by_label('Scrollable PDF pages').focus()
        page.keyboard.press('ArrowLeft')
        expect(page.get_by_role('img',name='Default print page 1')).to_be_visible()
        page.get_by_role('button',name='URL',exact=True).click()
        page.get_by_label('Public HTTPS address').fill('https://127.0.0.1/')
        click_run(page.get_by_role('button',name='Analyze URL'),'/api/jobs/url')
        expect(page.get_by_role('alert')).to_contain_text('private',timeout=12000)
        steps.append('Invalid upload rejected, ZIP replay and uncertainty, interstitial review, report retry, synchronized navigation and private URL block')

        # Leave the working workspace on a real, successful demonstration.
        page.get_by_role('button',name='Demos',exact=True).click()
        final,_=demo('disclosure','Juneway glass collection')
        page.set_viewport_size({'width':1920,'height':1080})
        page.get_by_role('button',name='Switch to light theme').click()
        assert page.locator('html').get_attribute('data-theme')=='light'
        page.screenshot(path=screenshots/'09-light-workspace.png',full_page=True,animations='disabled')
        page.get_by_role('button',name='Switch to dark theme').click()
        page.set_viewport_size({'width':2560,'height':1440})
        page.screenshot(path=screenshots/'10-dark-workspace-1440p.png',full_page=True,animations='disabled')
        page.set_viewport_size({'width':390,'height':844})
        expect(page.get_by_role('img',name='Default print page 1')).to_have_count(0)
        expect(page.get_by_role('img',name='Adaptive recovery page 1')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
        assert page.evaluate("document.querySelector('.brand').getBoundingClientRect().right <= document.querySelector('.masthead nav a').getBoundingClientRect().left")
        page.screenshot(path=screenshots/'04-mobile.png',full_page=True,animations='disabled')
        assert not errors,errors
        browser.close()
    return {'real_browser':True,'steps':steps,'final_demo':final,'errors':errors}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8040')
    parser.add_argument('--screenshots',type=Path,default=Path('screenshots'))
    opts=parser.parse_args()
    print(json.dumps(run(opts.base,opts.screenshots),indent=2))
