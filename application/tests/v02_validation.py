"""Targeted application validation with authored passage labels and browser PDFs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic, sleep

import pymupdf
from playwright.sync_api import expect, sync_playwright

CASES={
    'reservoir': ('Regional reservoir inspection',[
        ('Inspect the lower intake after each period of heavy rainfall.','present'),
        ('Lock the inspection gate after replacing the pressure sensor.','missing'),
        ('Use 350 kilopascals for the operating pressure during the test.','changed'),
        ('Save the maintenance log in the facilities archive before leaving.','present'),
    ]),
    'library': ('County library closure guide',[
        ('Renew loan periods at the service desk before the building closes.','present'),
        ('Return borrowed equipment through the blue cabinet next to reception.','missing'),
        ('Arrange home delivery through the published accessibility contact.','present'),
    ]),
    'station': ('Railway passenger assistance notice',[
        ('Report the faulty ticket reader in the northern passenger shelter.','present'),
        ('Keep the back entrance clear while passengers are boarding.','duplicate'),
        ('Keep the back entrance clear while passengers are boarding.','duplicate'),
    ]),
}


def await_job(http,base,id):
    url=base+'/api/jobs/'+id
    end=monotonic()+80
    while monotonic()<end:
        response=http.get(url)
        assert response.ok,response.text()
        state=response.json()
        assert state['state']!='failed',state
        if state['state']=='completed':
            return http.get(url+'/report').json()
        sleep(.24)
    raise AssertionError('Local audit did not finish.')


def run(base,screenshots):
    if screenshots:
        screenshots.mkdir(parents=True,exist_ok=True)
    counts=Counter()
    detailed=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',chromium_sandbox=True)
        context=browser.new_context(viewport={'width':1440,'height':1050},accept_downloads=True)
        native=context.new_page()
        for name,(title,rows) in CASES.items():
            parts=[f'<h1>{title}</h1>']
            printed=parts[:]
            for i,(text,label) in enumerate(rows):
                if i==1:
                    heading='<h2>Instructions for the appointment</h2>' if name!='library' else '<h2>Equipment and access</h2>'
                    parts.append(heading)
                    printed.append(heading)
                tag={'reservoir':'p','library':'li','station':'blockquote'}[name]
                parts.append(f'<{tag}>{text}</{tag}>')
                if label!='missing':
                    printed.append(f'<{tag}>{text.replace("350","380") if label=="changed" else text}</{tag}>')

            def html(markup):
                return f'<!doctype html><title>{title}</title><main>{"".join(markup)}</main>'

            native.set_content(html(printed))
            uploaded=native.pdf(format='A4')
            with pymupdf.open(stream=uploaded) as pdf:
                extraction=' '.join(' '.join(p.get_text().split()) for p in pdf)
            for text,label in rows:
                if label in ('missing','changed'):
                    assert text not in extraction
                else:
                    assert text in extraction
                if label=='changed':
                    assert text.replace('350','380') in extraction
                if label=='duplicate':
                    assert extraction.count(text)==2
            source=html(parts).encode()
            response=context.request.post(base+f'/api/jobs/audit?name={name}.html&pdf_name={name}.pdf',
                data=source+uploaded,headers={'X-PaperProof-Source-Bytes':str(len(source))})
            assert response.status==202,response.text()
            job=response.json()['id']
            report=await_job(context.request,base,job)
            assert report['audit']['sha256']==sha256(uploaded).hexdigest() and report['audit']['verification_run']
            assert context.request.get(base+'/api/jobs/'+job+'/artifact/default.pdf').body()==uploaded
            for text,label in set(rows):
                cases=[unit for unit in report['units'] if unit['text']==text]
                expected=2 if label=='duplicate' else 1
                assert len(cases)==expected,(name,text,len(cases))
                for unit in cases:
                    value=unit['findings']['default']['audit_status']
                    classification={'missing':'positive','impaired':'positive','present':'negative'}.get(value,'abstain')
                    truth='positive' if label in ('missing','changed') else 'negative'
                    counts[(truth,classification)]+=1
                    detailed.append({'case':name,'ground_truth':label,'prediction':value})

            if name=='reservoir':
                review=context.new_page()
                review.goto(base+'/#review/'+job)
                expect(review.get_by_role('heading',name='Regional reservoir inspection')).to_be_visible()
                warning=review.get_by_role('button',name='Lock the inspection gate',exact=False)
                expect(warning).to_be_visible()
                warning.click()
                expect(review.get_by_text('The audit found no reliable page region for this passage.',exact=False)).to_be_visible()
                assert review.get_by_label('Located PDF evidence').count()==0
                review.get_by_role('button',name='Use 350 kilopascals',exact=False).click()
                expect(review.get_by_text('Observed PDF text',exact=False)).to_contain_text('380')
                review.get_by_role('button',name='Mark reviewed',exact=True).click()
                expect(review.get_by_text('Reviewed',exact=True)).to_be_visible()
                review.get_by_role('button',name='Confirm loss after review',exact=True).click()
                expect(review.get_by_text('Confirmed',exact=True)).to_be_visible()
                review.reload()
                expect(review.get_by_text('Confirmed',exact=True)).to_be_visible()
                review.get_by_role('button',name='Dismiss',exact=True).click()
                expect(review.get_by_text('Dismissed findings (1)',exact=True)).to_be_visible()
                review.get_by_text('Dismissed findings (1)',exact=True).click()
                review.locator('summary').filter(has_text='Instructions for the appointment').click()
                review.get_by_role('button',name='Restore finding',exact=True).click()
                expect(warning).to_be_visible()
                warning.click()
                if screenshots:
                    review.screenshot(path=screenshots/'04-section-evidence.png')
                with review.expect_response(lambda r:r.url.endswith('/candidate') and r.request.method=='POST') as regen:
                    review.get_by_role('button',name='Generate and re-audit',exact=False).click()
                assert regen.value.status==202,regen.value.text()
                candidate_id=regen.value.json()['id']
                candidate=await_job(context.request,base,candidate_id)
                assert candidate['candidate_audit']['verification_run']
                assert candidate['candidate_audit']['original_sha256']==sha256(uploaded).hexdigest()
                assert any(section['restored'] for section in candidate['candidate_audit']['changes'])
                expect(review.get_by_role('heading',name='What changed')).to_be_visible(timeout=12_000)
                review.locator('summary').filter(has_text='Instructions for the appointment').click()
                warning.click()
                expect(review.get_by_label('Located PDF evidence')).to_be_visible()
                if screenshots:
                    review.screenshot(path=screenshots/'05-regenerated-review.png')
                assert context.request.get(base+'/api/jobs/'+job+'/artifact/default.pdf').body()==uploaded
        browser.close()
    tp=counts[('positive','positive')]
    fp=counts[('negative','positive')]
    judged=sum(counts.values())
    defects=sum(value for (truth,_),value in counts.items() if truth=='positive')
    abstentions=sum(value for (_,classification),value in counts.items() if classification=='abstain')
    return {'units':judged,'true_positives':tp,'false_alarms':fp,'defects':defects,'abstentions':abstentions,
            'precision':tp/(tp+fp) if tp+fp else None,'recall_including_abstentions':tp/defects if defects else None,
            'verification_coverage':(judged-abstentions)/judged,'predictions':detailed}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8052')
    parser.add_argument('--screenshots',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.base,args.screenshots),indent=2))
