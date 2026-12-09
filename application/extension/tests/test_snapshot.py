"""Defensive regressions for the shipping extension scripts and approval flow."""
import argparse
import json
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from helpers import EXTENSION, collect_rendered, serialize_snapshot

HOST = 'https://paperproof-test.invalid/'
HTML = '''<!doctype html><head><title>Trail checklist</title><meta name="csrf" content="HEAD_SECRET_SENTINEL"></head>
<main><h1>Trail checklist</h1><p style="text-align: center; font-style: italic">Visible note.</p>
<div hidden>HIDDEN_SENTINEL</div><div aria-hidden="true">ARIA_SENTINEL</div>
<details><summary>Closed rules</summary><p>CLOSED_SENTINEL</p></details>
<details open><summary>Open rules</summary><p>Bring two spare batteries.</p></details>
<div role="search"><h2>Search the trail guide</h2><button>Search</button></div>
<h2><button aria-expanded="true" aria-controls="private-section-id" onclick="alert('never')">Winter access and hours</button></h2>
<div id="private-section-id"><p>It opens from dawn until dusk in winter.</p></div>
<button data-private="ATTRIBUTE_SENTINEL">Approvals require a certified mountain guide</button>
<form><input value="FIELD_SENTINEL"><input type="hidden" name="session" value="TOKEN_SENTINEL"></form>
<label for="item">Pack one blue umbrella</label><input type="checkbox" id="item" checked>
<p contenteditable>EDITABLE_SENTINEL</p>
<p id="dynamic"></p>
<p>Contact person@example.org. Booking reference: ALPHANUM99.</p>
<p>Passenger <span>Avery</span> <em>River</em></p>
<p>Remove this separate section.</p>
<table><caption>Parts</caption><thead><tr><th scope="col">Part</th><th>Quantity</th></tr></thead><tbody><tr><td>Bolt</td><td>4</td></tr></tbody></table>
<p><a href="https://example.org/guide">Gear guide</a><a href="https://example.org/?token=LINK_SENTINEL">Account</a>
<a href="javascript:void(0)">Active label</a></p>
<iframe srcdoc="FRAME_SENTINEL"></iframe><div id="shadow"></div><canvas></canvas></main>
<script>
  document.querySelector('#dynamic').textContent='A line rendered by JavaScript.';
  document.querySelector('#shadow').attachShadow({mode:'closed'}).textContent='SHADOW_SENTINEL';
  document.cookie='cookie=COOKIE_SENTINEL';localStorage.setItem('private','STORAGE_SENTINEL');
  sessionStorage.setItem('private','SESSION_SENTINEL');
</script>'''

SENSITIVE = ['HEAD_SECRET_SENTINEL','HIDDEN_SENTINEL','ARIA_SENTINEL','CLOSED_SENTINEL','FIELD_SENTINEL','ATTRIBUTE_SENTINEL',
             'TOKEN_SENTINEL','EDITABLE_SENTINEL','FRAME_SENTINEL','SHADOW_SENTINEL','COOKIE_SENTINEL',
             'STORAGE_SENTINEL','SESSION_SENTINEL','LINK_SENTINEL','ALPHANUM99','person@example.org']


def approved_output(path):
    text=path.read_text(encoding='utf-8')
    for secret in SENSITIVE+['Avery','River','Remove this separate section.']:
        assert secret not in text, secret
    assert 'https://example.org/guide' in text
    assert '<th scope="col"' in text and '<details open' in text
    assert 'A line rendered by JavaScript.' in text and 'Pack one blue umbrella' in text
    assert '<script' not in text and '<iframe' not in text and '<input' not in text
    assert re.search(r'<meta name="paperproof-capture-v1" content="main;open=2;closed=1;hidden=\d+;unsupported=\d+">',text)
    assert all(f'data-paperproof-ui="{kind}"' in text for kind in ['search','control','interactive'])
    assert 'data-paperproof-disclosure="open"' in text and 'Winter access and hours' in text
    assert 'Approvals require a certified mountain guide' in text
    assert not any(active in text for active in ('<button','onclick','aria-controls','private-section-id'))
    assert '[redacted]' in text


def load(playwright,profile,source):
    return playwright.chromium.launch_persistent_context(profile,channel='chromium',headless=True,
        viewport={'width':1400,'height':1000},accept_downloads=True,args=[f'--disable-extensions-except={source}',
        f'--load-extension={source}','--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND'])


def run(screenshots=None):
    manifest=json.loads((EXTENSION/'manifest.json').read_text(encoding='utf-8'))
    permissions={'activeTab','scripting','sidePanel','storage','alarms'}
    assert set(manifest['permissions'])==permissions
    assert set(manifest['optional_host_permissions'])=={'https://*/*','http://127.0.0.1/*'}
    assert not {'host_permissions','content_scripts','optional_permissions','externally_connectable'} & manifest.keys()
    with TemporaryDirectory(prefix='paperproof-extension-test-') as location, sync_playwright() as playwright:
        root=Path(location)
        with load(playwright,root/'unmodified-profile',EXTENSION) as production:
            worker=production.service_workers[0] if production.service_workers else production.wait_for_event('serviceworker')
            assert worker.evaluate('chrome.action.onClicked.hasListeners()')
            assert set(worker.evaluate('chrome.runtime.getManifest().permissions'))==permissions

        # Chromium's toolbar is outside the Playwright page surface. Run the real action
        # handler and review UI with a test-only host grant for a mocked HTTPS fixture.
        # The packaged extension never includes this grant.
        staged=root/'fixture-extension'
        staged.mkdir()
        for path in EXTENSION.iterdir():
            if path.is_file(): copyfile(path,staged/path.name)
        manifest['host_permissions']=[HOST+'*']
        (staged/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
        with load(playwright,root/'fixture-profile',staged) as browser:
            requests=[]
            def fixture(route):
                url=route.request.url
                requests.append(url)
                if url==HOST: route.fulfill(status=200,body=HTML,content_type='text/html; charset=utf-8')
                else: route.abort()

            browser.route('https://**',fixture)
            source=browser.pages[0]
            source.goto(HOST)
            capture=collect_rendered(source)
            assert capture['count']['expanded']==2 and capture['count']['collapsed']==1
            assert capture['count']['controls']>=3 and capture['count']['unsupported']>=2
            plain=serialize_snapshot(capture)
            assert 'href=' not in plain and 'Bring two spare batteries.' in plain
            assert 'text-align:center' in plain and 'font-style:italic' in plain
            assert all(secret not in plain for secret in SENSITIVE)

            worker=browser.service_workers[0] if browser.service_workers else browser.wait_for_event('serviceworker')
            with browser.expect_page() as new:
                worker.evaluate("async () => openReview((await chrome.tabs.query({active:true,currentWindow:true}))[0])")
            review=new.value
            assert urlsplit(review.url).scheme=='chrome-extension'
            expect(review.get_by_role('button',name='Capture this tab')).to_be_enabled()
            review.get_by_role('button',name='Capture this tab').click()
            expect(review.get_by_role('heading',name='Trail checklist')).to_be_visible()
            frame=review.frame_locator('#preview')
            expect(frame.get_by_text('A line rendered by JavaScript.')).to_be_visible()
            expect(frame.get_by_text('Pack one blue umbrella')).to_be_visible()
            with review.expect_download() as saved:
                review.locator('#sections').evaluate("node => node.parentElement.open=true")
                review.get_by_role('checkbox',name='P · Remove this separate section.').uncheck()
                review.get_by_label('Redact a word or phrase').fill('Avery River')
                review.get_by_role('button',name='Redact',exact=True).click()
                review.get_by_label('Keep the reviewed HTTPS link destinations').check()
                expect(frame.get_by_text('Gear guide')).to_be_visible()
                assert frame.get_by_role('link').count()==0
                expect(frame.get_by_text('Avery',exact=False)).to_have_count(0)
                expect(frame.get_by_text('Remove this separate section.')).to_have_count(0)
                expect(review.get_by_role('button',name='Save sanitized HTML')).to_be_disabled()
                review.get_by_label('I reviewed this snapshot and removed sensitive information.').check()
                if screenshots:
                    screenshots.mkdir(parents=True,exist_ok=True)
                    review.screenshot(path=screenshots/'chrome-capture-review.png',full_page=True)
                review.get_by_role('button',name='Save sanitized HTML').click()
            approved_output(saved.value.path())
            review.get_by_role('button',name='Discard capture').click()
            expect(review.get_by_role('button',name='Capture this tab')).to_be_visible()
            assert requests==[HOST],requests

            source.bring_to_front()
            source.set_content('<title>Sign in</title><p>Sign in</p><input type=password>')
            expect(source.get_by_text('Sign in')).to_be_visible()
            try:
                collect_rendered(source)
            except ValueError as error:
                assert 'access check' in str(error)
            else:
                raise AssertionError('An access-check screen was erroneously captured')
    print('Chrome extension load, least-privilege manifest, real review UI, sanitizer, user approval, download and access-check refusal passed.')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--screenshots',type=Path)
    run(cli.parse_args().screenshots)
