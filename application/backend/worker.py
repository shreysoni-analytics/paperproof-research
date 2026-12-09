"""Application adapter around the frozen, read-only PaperProof engine."""
from collections import Counter
from hashlib import file_digest
from pathlib import Path
import sys
from time import perf_counter

from .audit_findings import classify,compare_sections,possible_additions,section_summary
from .capture_quality import assess_capture,collect_preview_signals
from .inventory_scope import describe_scope,inspect_scope
from .sources import ROOT, Snapshot, SourceError, public_snapshot
from .storage import progress,read,write

ENGINE = ROOT/'phase3a/execution'
ENGINE_SHA256 = 'f2cecba1dec119845216a8bf176f32df4b557589ac6d5f62a6f7692f3853916a'
MAX_PAGES=48
MIN_CHROME=(158,0,8127,108)


def load_engine():
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(ENGINE))
    from contract import verify_engine
    if verify_engine(ENGINE)!=ENGINE_SHA256:
        raise SourceError('The local engine does not match the frozen Phase 2B release.')
    sys.path.insert(0,str(ENGINE/'phase2b'))
    sys.path.insert(1,str(ENGINE/'phase2'))


def readable_status(finding):
    if finding['status']=='verified':
        return 'verified'
    visual, functional = finding['visual'], finding['functional']
    explanations = (visual.get('reason','')+' '+functional.get('reason','')).lower()
    if any(marker in explanations for marker in ('unsupported','require manual review','no data-cell relationship')):
        return 'unsupported'
    return 'missing' if finding['status']=='failed' else 'uncertain'


def size_check(page):
    page.emulate_media(media='print')
    count,height,depth=page.evaluate("""() => {
      const all = [...document.querySelectorAll('*')];
      return [all.length, document.documentElement.scrollHeight,
        Math.max(0,...all.slice(0,9000).map(el=>el.scrollHeight))];
    }""")
    if count>8300 or max(height,depth)>42_000:
        raise SourceError('The source exceeds the local page complexity or print height limit.')


def render_pages(pdf_path,directory):
    import pymupdf
    directory.mkdir(parents=True,exist_ok=True)
    with pymupdf.open(pdf_path) as document:
        if len(document)>MAX_PAGES or pdf_path.stat().st_size>18_000_000:
            raise SourceError('The export exceeds the 48-page or 18 MB processing limit.')
        for page in document:
            page.get_pixmap(dpi=112,alpha=False).save(directory/f'{page.number+1}.png')


def markdown(report):
    comparisons=['| Output | Pages | Bytes | Stage time |','|---|---:|---:|---:|']
    for arm,summary in report['outputs'].items():
        comparisons.append(f"| {arm} | {summary['pages']} | {summary['bytes']} | {summary['seconds']:.2f} s |")
    quality=report['source']['capture_quality']
    audit=report.get('audit')
    lines=['# PaperProof integrity report','',
           'Live application analysis. The findings are engine predictions.',
           f"Browser runtime: Chrome {report['browser_version']}.",
           'User-guided policy, when used, was unevaluated in the frozen exploratory pilot.',
           '',f"Source mode: {report['source']['mode']}",'',
           '## Capture quality','',quality['headline'],
           *[f"- {signal['message']}" for signal in quality['signals']],'',
           *[f"- {note}" for note in report['source']['notes']],'',*comparisons,'']
    if scope:=report['source'].get('capture_scope'):
        lines.extend([f"Snapshot reported {scope['open']} open sections and {scope['closed']} closed sections, "
                      f"with {scope['hidden']} hidden and {scope['unsupported']} unsupported branches omitted before review.",''])
    if audit:
        lines.extend(['## Uploaded PDF identity','',audit['match']['summary'],
                      *[f"- {evidence}" for evidence in audit['match']['evidence']],
                      '',f"Original SHA-256: `{audit['sha256']}`",''])
        if not audit['verification_run']:
            return '\n'.join(lines+['PDF integrity verification stopped before comparing content.'])+'\n'
        if review:=report.get('section_review'):
            lines.extend(['## Section findings','',
                *[f"- {group['title']} — {len(group['issues'])} unmatched or impaired, "
                  f"{len(group['rows'])} table row signals, {len(group['unresolved'])} unresolved"
                  for group in review['sections']],
                '',f"{len(review['interface'])} browser interface findings are available in the JSON report.",
                f"Original unresolved count: {review['counts']['unresolved']}.",''])
        lines.extend(['“Missing” means no full match in text extraction on this apparently matched pair.',
                      'Manual review is required for a visual absence claim.','',
                      '| Unit | Source scope | Export policy | Uploaded PDF | Function |','|---|---|---|---|---|'])
    else:
        if report.get('candidate_for'):
            lines.extend(['This candidate was generated separately from the source snapshot. The uploaded PDF was preserved.',''])
            if review:=report.get('candidate_audit'):
                lines.extend(['## Separate PDF re-audit','',review['match']['summary'],
                    f"Approved source manifest SHA-256: `{review['source_manifest_sha256']}`",
                    f"Uploaded PDF SHA-256: `{review['original_sha256']}`",
                    f"Regenerated PDF SHA-256: `{review['regenerated_sha256']}`",''])
                if review['compared']:
                    links=review['link_annotations']
                    lines.extend([f"Link annotations in the uploaded and regenerated PDFs: {links['original']} and {links['regenerated']}.",''])
                    for group in review['changes']:
                        if group['restored'] or group['remaining'] or group['regressed'] or group['excluded_visible']:
                            lines.append(f"- {group['title']} — {len(group['restored'])} restored, "
                              f"{len(group['remaining'])} still unmatched or impaired, {len(group['unresolved'])} unresolved, "
                              f"{len(group['regressed'])} newly needing review, {len(group['excluded_visible'])} newly visible despite exclusion.")
                    lines.extend(['',f"Possible additional text blocks: {review['possible_additions']['total']}.",
                                  review['possible_additions']['limitations'],''])
        lines.extend(['Adaptive stage timing covers candidate search. Default and blanket timings include export and verification.',
                      '',f"Candidate exports: {report['recovery']['candidate_exports']}",
                      f"Selected candidate: {report['recovery']['selected_candidate'] or 'none, default retained'}",'',
                      '| Unit | Source scope | Export policy | Default | Adaptive |','|---|---|---|---|---|'])
    for unit in report['units']:
        safe=unit['text'].replace('|','\\|').replace('\n',' ').replace('<','&lt;').replace('>','&gt;')
        rule=unit['policy']
        default=unit['findings']['default']
        adaptive=unit['findings'].get('adaptive',{})
        values=f"{default['audit_status']} | {default['functional']['status']}" if audit else f"{default['display']} | {adaptive.get('audit_status',adaptive.get('display','unavailable'))}"
        lines.append(f"| {safe} | {unit.get('scope',{}).get('group','unknown')} | {rule['policy']} ({rule['origin']}) | {values} |")
    return '\n'.join(lines)+'\n'


def file_sha256(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def audit_units(units, signals, inspected, policies, findings, match):
    from .pdf_audit import audit_status,visible_content

    assessed = []
    for unit in units:
        finding = findings[unit['id']]
        finding['display'] = readable_status(finding)
        finding['audit_status'] = audit_status(unit,finding,visible_content(unit,signals),match)
        record = {key:unit[key] for key in ('id','text','kind','path','headings')} | {
            'policy':policies[unit['id']],'diagnoses':[],'scope':describe_scope(unit,signals,inspected),
            'findings':{'default':finding}}
        record['audit_policy'] = classify(record)
        assessed.append(record)
    return assessed


def run_audit(folder,command,snapshot,browser_version,capture_quality,blocked,started,
              units,signals,inspected,source_title):
    from .pdf_audit import assess_pair,open_uploaded_pdf
    from policy import infer
    from verifier import verify

    source_id=command['source_id']
    path=folder/'pdf'/f'{source_id}__default.pdf'
    progress(folder,'Checking source and uploaded PDF identity')
    before=perf_counter()
    metadata,digest,pdf=open_uploaded_pdf(path)
    match=assess_pair(units,signals,source_title,snapshot.url,pdf)
    verification_run=match['status']!='mismatch'
    assessed=[]
    if verification_run:
        progress(folder,'Verifying uploaded PDF structure, visibility and function')
        policies=infer(units,signals,command.get('overrides'))
        ordered=sorted(units,key=lambda unit:unit['intent']!='likely_content')
        findings=verify(path,ordered)
        assessed=audit_units(units,signals,inspected,policies,findings,match)
    else:
        progress(folder,'Pair identity mismatch',detail='The source and uploaded PDF appear to be different documents.')
    metadata.update(interventions=0,seconds=round(perf_counter()-before,4),findings=dict(Counter(
        unit['findings']['default']['display'] for unit in assessed)))
    progress(folder,'Rendering uploaded PDF evidence')
    render_pages(path,folder/'pages'/'default')
    report={'schema':'paperproof.application-report.v1','job':folder.name,'source_id':source_id,
            'engine_sha256':ENGINE_SHA256,'guided':bool(command.get('overrides')),'browser_version':browser_version,
            'source':{'mode':snapshot.mode,'url':snapshot.url,'notes':snapshot.notes,
                      'blocked_resource_count':len(blocked),'capture_quality':capture_quality,'capture_scope':snapshot.capture_scope},
            'outputs':{'default':metadata},'units':assessed,'seconds':round(perf_counter()-started,4),
            'audit':{'pdf_name':command['audit_pdf_name'],'sha256':digest,'verification_run':verification_run,'match':match},
            'recovery':{'state':'not_applicable','selected_candidate':None,'first_accepted_candidate':None,'fallback':False,
                        'candidate_exports':0,'selected_interventions':0,'attempts':[],'seconds':0,'unresolved_required':[]}}
    if command.get('managed_export'):
        report['managed_export']=True
    if verification_run:
        report['section_review']=section_summary(assessed,matched=match['status']=='matched')
    write(folder/'report.json',report)
    (folder/'report.md').write_text(markdown(report),encoding='utf-8')
    progress(folder,'PDF audit ready' if verification_run else 'Comparison stopped. Original PDF and pairing report ready.',
             state='completed')


def re_audit_candidate(folder, parent, path, source_url, source_title, units, ordered, signals, inspected, policies):
    from .pdf_audit import assess_pair,open_uploaded_pdf
    from verifier import verify

    base = folder.parent/parent
    original = read(base/'report.json')
    original_pdf = base/'pdf'/f"{original['source_id']}__default.pdf"
    source_digest = file_sha256(folder/'source'/'manifest.json')
    if source_digest!=file_sha256(base/'source'/'manifest.json'):
        raise SourceError('The approved source manifest changed before the separate PDF audit.')
    original_digest = file_sha256(original_pdf)
    if original_digest!=original['audit']['sha256']:
        raise SourceError('The uploaded original changed since its audit.')
    progress(folder,'Independently re-auditing generated PDF against the approved source')
    start = perf_counter()
    metadata,digest,pdf = open_uploaded_pdf(path)
    original_links=original['outputs']['default'].get('link_annotations')
    if original_links is None:
        original_links=open_uploaded_pdf(original_pdf)[0]['link_annotations']
    match = assess_pair(units,signals,source_title,source_url,pdf)
    # Run a fresh verification of the final on-disk PDF after candidate selection.
    findings = verify(path,ordered) if match['status']!='mismatch' else {}
    assessed = audit_units(units,signals,inspected,policies,findings,match) if findings else []
    compared = bool(assessed) and match['status']=='matched'
    review = {
        'parent':parent,'original_sha256':original_digest,'regenerated_sha256':digest,'source_manifest_sha256':source_digest,
        'match':match,'verification_run':bool(findings),'compared':compared,
        'link_annotations':{'original':original_links,'regenerated':metadata['link_annotations']},
        'section_review':section_summary(assessed,matched=compared) if assessed else None,
        'changes':compare_sections(original['units'],assessed,'default') if compared else [],
        'possible_additions':possible_additions(original_pdf,path,units) if compared else None,
        'seconds':round(perf_counter()-start,4)}
    return review,findings


def run(folder):
    started=perf_counter()
    command=read(folder/'input.json')
    progress(folder,'Verifying frozen engine')
    load_engine()
    from playwright.sync_api import sync_playwright
    from diagnosis import collect,diagnoses
    from policy import infer
    from recovery import choose,offline_page,pdf_metadata,assert_location
    from verifier import verify
    from fixed_arms import prepare

    progress(folder,'Capturing source')
    if (folder/'source'/'manifest.json').is_file():
        snapshot=Snapshot.load(folder/'source')
    else:
        snapshot=public_snapshot(command['url'])
        snapshot.save(folder/'source')
    source=snapshot.engine_source(command['source_id'])
    blocked=set()
    (folder/'pdf').mkdir(exist_ok=True)
    progress(folder,'Inventory and source preview')
    with sync_playwright() as playwright:
        # Keep the live application browser separate from the historical experiment's browser.
        from playwright.sync_api import Error as PlaywrightError
        try:
            browser=playwright.chromium.launch(channel='chrome',chromium_sandbox=True,
                args=['--host-resolver-rules=MAP * ~NOTFOUND','--disable-background-networking'])
        except PlaywrightError as error:
            raise SourceError('Install or update Google Chrome and allow it to run with its sandbox enabled.') from error
        try:
            browser_version=browser.version
            if tuple(map(int,browser_version.split('.')))<MIN_CHROME:
                raise SourceError('Update Google Chrome to 158.0.8127.108 or later before analyzing documents.')
            context,page=offline_page(browser,source,blocked)
            try:
                page.screenshot(path=folder/'source.png',timeout=8000)
                capture_quality=assess_capture(collect_preview_signals(page),replay_failures=len(blocked),
                    omitted_resources=snapshot.omitted_resources,trusted_demo=snapshot.trusted_demo)
                progress(folder,'Source preview available',capture_quality=capture_quality)
                size_check(page)
                page.emulate_media(media='screen')
                inspected=inspect_scope(page)
                if 'audit_pdf_name' in command or 'candidate_for' in command:
                    source_title=page.evaluate("document.title || document.querySelector('h1')?.innerText || ''")[:240]
                units,signals=collect(page,source['id'])
            finally:
                context.close()
            if not units:
                raise SourceError('No supported text, link or table content was found in the source.')
            if 'audit_pdf_name' in command and not command.get('managed_export'):
                return run_audit(folder,command,snapshot,browser_version,capture_quality,blocked,started,
                                 units,signals,inspected,source_title)
            progress(folder,'Inferring export policy',detail=f'{len(units)} source units inventoried.')
            decisions=infer(units,signals,command.get('overrides'))
            ordered=sorted(units,key=lambda u:u['intent']!='likely_content')
            results,outputs={},{}
            arms=('default','blanket') if command.get('compare_blanket') else ('default',)
            for arm in arms:
                progress(folder,f'Exporting {arm} PDF')
                begin=perf_counter()
                target=folder/'pdf'/f'{source["id"]}__{arm}.pdf'
                context,page=offline_page(browser,source,blocked)
                try:
                    count=prepare(page,arm)
                    assert_location(page,source)
                    page.pdf(path=target,format='A4',print_background=True)
                    assert_location(page,source)
                finally:
                    context.close()
                metadata=pdf_metadata(target)
                if metadata['pages']>MAX_PAGES or metadata['bytes']>18_000_000:
                    raise SourceError('The export exceeded the PDF resource limit.')
                if command.get('managed_export'):
                    return run_audit(folder,command,snapshot,browser_version,capture_quality,blocked,started,
                                     units,signals,inspected,source_title)
                progress(folder,f'Verifying {arm} structure, visibility and function')
                results[arm]=verify(target,ordered)
                outputs[arm]=metadata|{'interventions':count,'seconds':round(perf_counter()-begin,4)}
            default=folder/'pdf'/f'{source["id"]}__default.pdf'
            progress(folder,'Diagnosing missing or uncertain units')
            diagnoses_log={u['id']:diagnoses(u,results['default'][u['id']],signals) for u in units}
            progress(folder,'Building and verifying adaptive candidates')
            adaptive, results['adaptive'], recovery, _=choose(
                browser,source,units,signals,decisions,results['default'],default,folder,blocked)
            outputs['adaptive']=pdf_metadata(adaptive)|{'interventions':recovery['selected_interventions'],
                                                      'seconds':recovery['seconds']}
        finally:
            browser.close()
    progress(folder,'Rendering evidence and assembling reports')
    for arm,metadata in outputs.items():
        file=folder/'pdf'/f'{source["id"]}__{arm}.pdf'
        render_pages(file,folder/'pages'/arm)
        metadata['findings']=dict(Counter(readable_status(row) for row in results[arm].values()))
    report={'schema':'paperproof.application-report.v1','job':folder.name,'source_id':source['id'],
            'engine_sha256':ENGINE_SHA256,'guided':bool(command.get('overrides')),
            'browser_version':browser_version,
            'source':{'mode':snapshot.mode,'url':snapshot.url,'notes':snapshot.notes,
                      'blocked_resource_count':len(blocked),'capture_quality':capture_quality,'capture_scope':snapshot.capture_scope},'outputs':outputs,
            'recovery':recovery,'seconds':round(perf_counter()-started,4),
            'units':[{'id':u['id'],'text':u['text'],'kind':u['kind'],'path':u['path'],'headings':u['headings'],
                      'policy':decisions[u['id']],'diagnoses':diagnoses_log[u['id']],'scope':describe_scope(u,signals,inspected),
                      'findings':{arm:rows[u['id']]|{'display':readable_status(rows[u['id']])}
                                  for arm,rows in results.items()}} for u in units]}
    if 'candidate_for' in command:
        report['candidate_for']=command['candidate_for']
        report['candidate_audit'],fresh=re_audit_candidate(folder,command['candidate_for'],adaptive,snapshot.url,
            source_title,units,ordered,signals,inspected,decisions)
        for unit in report['units']:
            unit['audit_policy']=classify(unit)
            if fresh:
                unit['findings']['adaptive']=fresh[unit['id']]
            else:
                unit['findings'].pop('adaptive')
    write(folder/'report.json',report)
    (folder/'report.md').write_text(markdown(report),encoding='utf-8')
    progress(folder,'Reports and PDF evidence ready',state='completed')


if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    try:
        run(folder)
    except Exception as error:
        progress(folder,'Analysis stopped',state='failed',detail=str(error)[:500] or type(error).__name__)
        raise
