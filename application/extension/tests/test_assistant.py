"""Browser acceptance for the v0.2 extension, inbox and loopback handoff."""
import argparse
import json
import os
from pathlib import Path
from shutil import copyfile
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import urlopen

import pymupdf
from playwright.sync_api import expect, sync_playwright

from helpers import EXTENSION

SITE='https://guide.example.org'
OTHER='https://unapproved.example.org'
HTML='''<!doctype html><meta charset=utf-8><title>County transit rider guide</title>
<style>@media print {.print-hidden {display:none}}</style>
<main><h1>County transit rider guide</h1>
<p>Keep the published schedule during weekend maintenance.</p>
<p>Connect at the south terminal before the last departure.</p>
<p class="print-hidden">Present your bicycle ticket at the staffed entrance.</p>
<details><summary>Evening travel</summary><p>Accessible minibuses run after the station closes.</p></details>
<section id="dynamic"></section></main>'''
CONTROL='''<!doctype html><title>Print styling control</title>
<style>@media print {.sample{display:none}.sample{display:block}}</style>
<main><p class="sample">The sample paragraph remains visible in the printed result.</p></main>'''


def wait_until(check, limit=15):
    end=monotonic()+limit
    while monotonic()<end:
        if value:=check():
            return value
        sleep(.18)
    raise AssertionError('Expected browser state did not arrive')


def launch(pw,profile,extension):
    return pw.chromium.launch_persistent_context(profile,channel='chromium',headless=True,
        chromium_sandbox=True,viewport={'width':1200,'height':900},accept_downloads=True,
        args=[f'--disable-extensions-except={extension}',f'--load-extension={extension}',
              '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])


def fixtures(route):
    url=route.request.url
    if url==SITE+'/private':
        route.fulfill(body='<title>Account dashboard</title><input type="password" value="TEST_SECRET">',content_type='text/html')
    elif url==SITE+'/print-control':
        route.fulfill(body=CONTROL,content_type='text/html')
    elif url in (SITE+'/',OTHER+'/'):
        route.fulfill(body=HTML,content_type='text/html; charset=utf-8')
    else:
        route.abort()


def worker_of(browser):
    return browser.service_workers[0] if browser.service_workers else browser.wait_for_event('serviceworker')


def backend(profile,extension_id):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    key='paired_test_key_not_a_real_credential_'+'A'*32
    env=os.environ|{'PAPERPROOF_DATA':str(profile/'jobs'),'PAPERPROOF_EXTENSION_ID':extension_id,
                    'PAPERPROOF_BRIDGE_TOKEN':key}
    log=profile/'backend.log'
    with log.open('wb') as stream:
        process=subprocess.Popen([sys.executable,'-B','-m','uvicorn','backend.server:create_app','--factory',
            '--host','127.0.0.1','--port',str(port),'--no-proxy-headers'],cwd=EXTENSION.parent,
            env=env,stdout=stream,stderr=subprocess.STDOUT)
    def online():
        if process.poll() is not None:
            raise AssertionError(log.read_text(encoding='utf-8',errors='replace'))
        try:
            with urlopen(base+'/api/health',timeout=.5) as response:
                return response.status==200
        except OSError:
            return False
    try:
        wait_until(online)
    except Exception:
        process.terminate()
        process.wait(timeout=10)
        raise
    return process,base,port,key


def run(screenshots):
    if screenshots:
        screenshots.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='paperproof-assistant-') as location, sync_playwright() as pw:
        root=Path(location)
        staging=root/'extension'
        staging.mkdir()
        for file in EXTENSION.iterdir():
            if file.is_file():
                copyfile(file,staging/file.name)
        manifest=json.loads((staging/'manifest.json').read_text(encoding='utf-8'))
        # Playwright cannot accept Chrome's native optional-host dialog. These
        # test-only grants let the shipped app exercise its independent allowlist.
        manifest['host_permissions']=[SITE+'/*',OTHER+'/*','http://127.0.0.1/*']
        (staging/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
        profile=root/'chrome'
        observations={}
        with launch(pw,profile,staging) as browser:
            browser.route(SITE+'/**',fixtures)
            browser.route(OTHER+'/**',fixtures)
            worker=worker_of(browser)
            assert worker.evaluate("async () => (await chrome.sidePanel.getOptions({})).path")=='panel.html'
            ext=worker.url.rsplit('/',1)[0]
            source=browser.pages[0]
            source.goto(SITE+'/')
            tab_id=worker.evaluate("async url => (await chrome.tabs.query({url}))[0].id",SITE+'/*')
            key='tab-'+str(tab_id)
            scan=lambda:worker.evaluate("async key => (await chrome.storage.session.get(key))[key]",key)
            records=lambda:worker.evaluate("async () => (await chrome.storage.local.get('history')).history||[]")
            assert not scan() and not records()
            panel=browser.new_page()
            panel.set_viewport_size({'width':380,'height':1000})
            # Opening the side panel document as a page makes it the active tab.
            # Model Chrome's side-panel container by selecting the source tab.
            panel.add_init_script(f'''const tabQuery=chrome.tabs.query.bind(chrome.tabs);
                chrome.tabs.query=async query=>query.active?[await chrome.tabs.get({tab_id})]:tabQuery(query);''')
            panel.goto(ext+'/panel.html')
            expect(panel.get_by_role('button',name='Monitor this site')).to_be_visible()
            panel.get_by_role('button',name='Monitor this site').click()
            source.bring_to_front()
            result=wait_until(lambda:(state if (state:=scan()) and state.get('count')==2 else None))
            assert set(result['riskIds']) and len(records())==2
            assert worker.evaluate("id=>chrome.action.getBadgeText({tabId:id})",tab_id)=='2'
            observations['initial']=dict(nodes=result['nodes'],ms=result['ms'])
            expect(panel.get_by_text('2 potential risks',exact=True)).to_be_visible()
            if screenshots:
                panel.screenshot(path=screenshots/'01-chrome-side-panel.png')
            original=list(records())
            source.evaluate("document.querySelector('h1').classList.add('cosmetic-change')")
            wait_until(lambda:(scan() or {}).get('scanned',0)>result['scanned'])
            assert records()==original
            source.evaluate("document.querySelector('#dynamic').setAttribute('aria-busy','true')")
            wait_until(lambda:(scan() or {}).get('count')==3)
            assert len(records())==3
            source.evaluate("document.querySelector('#dynamic').removeAttribute('aria-busy')")
            wait_until(lambda:(scan() or {}).get('count')==2)
            with pymupdf.open(stream=source.pdf()) as pdf:
                assert 'Present your bicycle ticket' not in pdf[0].get_text()
            observations['print_signal']=wait_until(lambda:(scan() or {}).get('print'),limit=12)['phase']
            source.evaluate("""() => {const fragment=document.createDocumentFragment();
                for(let i=0;i<1500;i++) fragment.append(document.createElement('p'));
                document.querySelector('#dynamic').append(fragment)}""")
            stress=wait_until(lambda:(current if (current:=scan()) and current.get('limited') else None))
            assert stress['nodes']<=500
            observations['large_dom']=dict(nodes=stress['nodes'],ms=stress['ms'])
            source.goto(SITE+'/print-control')
            wait_until(lambda:(scan() or {}).get('count')==1)
            with pymupdf.open(stream=source.pdf()) as pdf:
                assert 'The sample paragraph remains visible' in pdf[0].get_text()
            observations['print_rule_checks']={'true_risk':1,'false_alarm':1}
            source.goto(SITE+'/private')
            wait_until(lambda:(scan() or {}).get('blocked'))
            assert 'TEST_SECRET' not in json.dumps(records()) and len(records())==4
            other=browser.new_page()
            other.goto(OTHER+'/')
            assert not worker.evaluate("async () => (await chrome.scripting.getRegisteredContentScripts())[0].matches.includes('https://unapproved.example.org/*')")
            source.goto(SITE+'/')
            source.bring_to_front()
            wait_until(lambda:(scan() or {}).get('count')==2)
            expect(panel.get_by_role('button',name='Remove site access')).to_be_visible()
            panel.get_by_role('button',name='Remove site access').click()
            wait_until(lambda:not worker.evaluate("async () => (await chrome.scripting.getRegisteredContentScripts()).length"))
            source.reload()
            assert not scan()
            assert len(records())==4
            if screenshots:
                inbox=browser.new_page()
                inbox.goto(ext+'/inbox.html')
                expect(inbox.get_by_text('4 records',exact=True)).to_be_visible()
                inbox.screenshot(path=screenshots/'02-review-inbox.png')
        with launch(pw,profile,staging) as browser:
            browser.route(SITE+'/**',fixtures)
            browser.route(OTHER+'/**',fixtures)
            worker=worker_of(browser)
            ext=worker.url.rsplit('/',1)[0]
            inbox=browser.new_page()
            inbox.goto(ext+'/inbox.html')
            expect(inbox.get_by_text('4 records',exact=True)).to_be_visible()
            inbox.get_by_role('searchbox').fill('loading')
            expect(inbox.get_by_text('1 record',exact=True)).to_be_visible()
            inbox.get_by_role('button',name='Mark reviewed').click()
            expect(inbox.get_by_role('button',name='Mark unreviewed')).to_be_visible()
            inbox.get_by_role('button',name='Dismiss').click()
            expect(inbox.get_by_role('button',name='Restore',exact=True)).to_be_visible()
            inbox.get_by_role('button',name='Delete',exact=True).click()
            expect(inbox.get_by_text('0 records',exact=True)).to_be_visible()
            inbox.get_by_role('searchbox').fill('')
            inbox.once('dialog',lambda dialog:dialog.accept())
            inbox.get_by_role('button',name='Clear inbox history').click()
            expect(inbox.get_by_text('0 records',exact=True)).to_be_visible()

        # Use a separate browser profile for the transfer tests, so restored
        # tabs from the restart test cannot compete with the source tab.
        with launch(pw,root/'bridge-chrome',staging) as browser:
            browser.route(SITE+'/**',fixtures)
            worker=worker_of(browser)
            ext=worker.url.rsplit('/',1)[0]
            inbox=browser.new_page()
            inbox.goto(ext+'/inbox.html')
            process,base,port,secret=backend(root,ext.rsplit('/',1)[1])
            try:
                source=browser.new_page()
                source.goto(SITE+'/')
                panel=browser.new_page()
                panel.goto(ext+'/panel.html')
                panel.locator('#preferences').evaluate('el=>el.open=true')
                panel.get_by_label('Local port').fill(str(port))
                panel.get_by_label('Session pairing key').fill(secret)
                panel.get_by_role('button',name='Pair local app').click()
                expect(panel.get_by_role('button',name='Disconnect local app')).to_be_visible()
                handshake=worker.evaluate("""async () => {
                    try { return await localRequest('status/'+'f'.repeat(32)) }
                    catch(error) { return error.message }
                }""")
                assert handshake=='Local job not found.',handshake
                source.bring_to_front()
                with browser.expect_page(timeout=15_000) as capture:
                    worker.evaluate("async () => openReview((await chrome.tabs.query({active:true,currentWindow:true}))[0])")
                page=capture.value
                page.get_by_role('button',name='Capture this tab').click()
                expect(page.get_by_role('heading',name='County transit rider guide')).to_be_visible()
                page.get_by_role('checkbox',name='I reviewed this snapshot and removed sensitive information.').check()
                with browser.expect_page(timeout=15_000) as review_opened:
                    page.get_by_role('button',name='Save with PaperProof').click()
                review=review_opened.value
                expect(review.get_by_role('link',name='Download audited PDF')).to_be_visible(timeout=60_000)
                assert review.url.startswith(base+'/#review/')
                report=review.request.get(base+'/api/jobs/'+review.url.split('/')[-1]+'/report').json()
                assert report['managed_export'] and report['audit']['verification_run']
                assert report['audit']['match']['status']=='matched'
                assert 'Cookie' not in report['source']['notes']
                if screenshots:
                    review.screenshot(path=screenshots/'03-audited-browser-export.png')
                inbox.get_by_role('button',name='Refresh audits').click()
                expect(inbox.get_by_text('PDF audit complete',exact=True)).to_be_visible(timeout=10_000)
                process.terminate()
                process.wait(timeout=10)
                page.get_by_role('checkbox',name='I reviewed this snapshot and removed sensitive information.').check()
                page.get_by_role('button',name='Save with PaperProof').click()
                expect(page.get_by_text('The local app is unavailable',exact=False)).to_be_visible(timeout=12_000)
                expect(inbox.get_by_text('1 record',exact=True)).to_be_visible()
            except Exception:
                failure=root/'backend.log'
                if failure.exists():
                    print(failure.read_text(encoding='utf-8',errors='replace')[-2500:],flush=True)
                print('Extension reply:',page.locator('#export-status').text_content() if 'page' in locals() else '',flush=True)
                raise
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
    return observations


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--screenshots',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.screenshots),indent=2))
