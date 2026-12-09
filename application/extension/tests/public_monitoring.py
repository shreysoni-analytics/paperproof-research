"""Observe monitor signals on explicitly selected public pages in current sandboxed Chrome."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from helpers import EXTENSION

TARGETS=(
    'https://www.irs.gov/faqs',
    'https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeprint_event',
    'https://example.org/',
)


def run():
    script=(EXTENSION/'monitor.js').read_text(encoding='utf-8')
    observations=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',chromium_sandbox=True,args=['--disable-background-networking'])
        for url in TARGETS:
            context=browser.new_context(accept_downloads=False)
            host=urlsplit(url).netloc
            context.route('**/*',lambda route:route.continue_() if (
                route.request.method=='GET' and urlsplit(route.request.url).netloc==host and
                route.request.resource_type in ('document','stylesheet','script')
            ) else route.abort())
            page=context.new_page()
            result={'url':url}
            try:
                response=page.goto(url,wait_until='domcontentloaded',timeout=30_000)
                result['http_status']=response.status if response else None
                cdp=context.new_cdp_session(page)
                frame=cdp.send('Page.getFrameTree')['frameTree']['frame']['id']
                world=cdp.send('Page.createIsolatedWorld',{'frameId':frame,'worldName':'paperproof-public-validation'})
                cid=world['executionContextId']
                setup="""globalThis.receipt=null;globalThis.chrome={runtime:{
                    onMessage:{addListener(){},removeListener(){}},
                    sendMessage:async value=>{if(value.kind==='monitor-scan')globalThis.receipt=value;return {allowed:true}}
                }};"""
                out=cdp.send('Runtime.evaluate',{'expression':setup+script,'contextId':cid})
                if 'exceptionDetails' in out:
                    raise RuntimeError('The isolated inspection failed to start.')
                for _ in range(10):
                    page.wait_for_timeout(400)
                    record=cdp.send('Runtime.evaluate',{'expression':'globalThis.receipt',
                        'contextId':cid,'returnByValue':True})['result'].get('value')
                    if record is not None:
                        result['inspection']=record
                        break
                else:
                    result['error']='No source inspection receipt.'
            except Exception as error:
                result['error']=str(error).splitlines()[0]
            finally:
                context.close()
            observations.append(result)
        browser.close()
    return observations


if __name__=='__main__':
    print(json.dumps(run(),indent=2))
