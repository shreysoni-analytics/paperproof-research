"""Use the Chrome extension's capture and serializer for authorized app checks."""
import json
from pathlib import Path
import subprocess

EXTENSION = Path(__file__).resolve().parents[1]


def collect_rendered(page):
    """Capture the main frame in an isolated Chromium world, without navigation."""
    cdp = page.context.new_cdp_session(page)
    try:
        frame = cdp.send('Page.getFrameTree')['frameTree']['frame']['id']
        world = cdp.send('Page.createIsolatedWorld', {'frameId': frame, 'worldName': 'paperproof-validation'})
        script = (EXTENSION/'capture.js').read_text(encoding='utf-8')
        result = cdp.send('Runtime.evaluate', {'expression': script, 'contextId': world['executionContextId'],
                          'returnByValue': True})
        if result.get('exceptionDetails'):
            raise RuntimeError('Capture script did not complete in the authorized tab.')
        capture = result['result']['value']
        if 'error' in capture:
            raise ValueError(capture['error'])
        return capture
    finally:
        cdp.detach()


def serialize_snapshot(capture, *, with_links=False, excluded=(), redactions=()):
    """Run the production, dependency-free serializer with explicit review choices."""
    runner = """
import {createSnapshot} from './snapshot.mjs'
import fs from 'node:fs'
const data=JSON.parse(fs.readFileSync(0,'utf8'))
process.stdout.write(createSnapshot(data.capture,{withLinks:data.withLinks,excluded:new Set(data.excluded),redactions:data.redactions}))
"""
    result = subprocess.run(['node', '--input-type=module', '-e', runner], cwd=EXTENSION,
                            input=json.dumps({'capture': capture, 'withLinks': with_links,
                                              'excluded': list(excluded), 'redactions': list(redactions)}),
                            encoding='utf-8', capture_output=True, timeout=20, check=True)
    return result.stdout
