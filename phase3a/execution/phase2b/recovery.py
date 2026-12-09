"""Candidate planning, clean export, and independent label-blind selection."""
from dataclasses import asdict
import math
from pathlib import Path
import shutil
from time import perf_counter
from urllib.parse import urldefrag

import pymupdf

from diagnosis import Action, diagnoses
from shared import HERE
from verifier import verify

JAVASCRIPT = (HERE/'apply_actions.js').read_text(encoding='utf-8')
VIEWPORT = {'width':1280,'height':720}
ACTION_LIMIT = 4
CANDIDATE_LIMIT = {'synthetic':6,'public_snapshot':3}


def offline_page(browser, source, blocked):
    ctx = browser.new_context(viewport=VIEWPORT,locale='en-US',timezone_id='UTC',
        java_script_enabled=source['kind']=='synthetic',service_workers='block',accept_downloads=False)
    page = ctx.new_page()
    ctx.on('page',lambda popup: popup.close() if popup != page else None)
    main_pending = True

    def request(route):
        nonlocal main_pending
        req = route.request
        url = urldefrag(req.url).url
        initial = False
        if req.is_navigation_request():
            initial = main_pending and url == source['url'] and req.frame == page.main_frame
            if initial:
                main_pending = False
            else:
                blocked.add(url)
                route.abort()
                return
        if req.method != 'GET' or url not in source['sources']:
            blocked.add(url)
            route.abort()
            return
        content,mime = source['sources'][url]
        headers = {'Content-Type':mime}
        if initial:
            headers['Content-Security-Policy'] = "form-action 'none'; object-src 'none'; frame-src 'none'; connect-src 'none'"
        route.fulfill(status=200,headers=headers,body=content)

    ctx.route('**/*',request)
    try:
        page.goto(source['url'],wait_until='load',timeout=20_000)
        assert_location(page,source)
        return ctx,page
    except Exception:
        ctx.close()
        raise


def assert_location(page,source):
    if urldefrag(page.url).url != source['url']:
        raise ValueError('Source navigation escaped the intended replay document')


def _operation_rank(action):
    order = {'expand':0,'unclip':1,'print_display':2,'print_visibility':2,'print_opacity':2,
             'scroll':3,'contrast':4,'keep_together':5}
    return order[action.op],action.path,action.value


def apply(page, actions):
    page.emulate_media(media='print')
    operations = []
    style_actions = [asdict(a) for a in sorted(actions,key=_operation_rank) if a.op!='scroll']
    if style_actions:
        operations.extend(page.evaluate(JAVASCRIPT,style_actions))
    for action in actions:
        if action.op=='scroll':
            page.emulate_media(media='screen')
            operations.extend(page.evaluate(JAVASCRIPT,[asdict(action)]))
            page.wait_for_timeout(180)
            page.evaluate('window.scrollTo(0,0)')
            page.emulate_media(media='print')
    return operations


def proposals(units, baseline, policies, context, limit):
    priorities = {}
    by_goal = {}
    explanations = {}
    for unit in units:
        id = unit['id']
        issues = diagnoses(unit,baseline[id],context)
        if issues:
            explanations[id] = issues
        if policies[id]['policy'] != 'required':
            continue
        actions = frozenset(Action(**d['action']) for d in issues if d['action'])
        if not actions:
            continue
        by_goal[id] = actions
        for candidate in (actions,*[frozenset([action]) for action in actions]):
            if len(candidate)<=ACTION_LIMIT:
                priorities.setdefault(candidate,set()).add(id)
    bundles = sorted(set(by_goal.values()),key=lambda x:(-sum(v==x for v in by_goal.values()),
                                                        len(x),sorted(x)))[:5]
    if len(bundles)>1:
        combined = frozenset().union(*bundles)
        if len(combined)<=ACTION_LIMIT:
            priorities.setdefault(combined,set()).update(id for id,ops in by_goal.items() if ops <= combined)
    for candidate in priorities:
        priorities[candidate].update(id for id,ops in by_goal.items() if ops <= candidate)
    ranked = sorted(priorities,key=lambda x:(-len(priorities[x]),len(x),sorted(x)))[:limit]
    return [(tuple(sorted(x)),sorted(priorities[x])) for x in ranked],explanations


def pdf_metadata(path):
    with pymupdf.open(path) as doc:
        sizes = [[round(p.rect.width,2),round(p.rect.height,2)] for p in doc]
    return {'pages':len(sizes),'bytes':path.stat().st_size,'page_sizes':sizes}


def _overlap(record1, record2):
    if record1['page'] != record2['page'] or not record1['rectangle'] or not record2['rectangle']:
        return 0
    first, second = pymupdf.Rect(record1['rectangle']),pymupdf.Rect(record2['rectangle'])
    minimum = min(first.get_area(),second.get_area())
    return (first & second).get_area()/minimum if minimum else 0


def measure(units, policies, base, candidate, base_meta, candidate_meta, actions):
    ids = {u['id']:u for u in units}
    reasons, gain, uncertain_restore, optional_loss = [],[],[],[]
    for id, finding in candidate.items():
        previous = base[id]
        policy = policies[id]
        before,after = previous['status'],finding['status']
        if policy['policy']=='required':
            if before=='verified' and after!='verified':
                reasons.append({'reason':'baseline_required_regressed','id':id,'candidate':after})
            if before!='verified' and after=='verified':
                gain.append(id)
        if policy['policy']=='optional' and before=='verified' and after!='verified':
            optional_loss.append(id)
        newly_mapped = previous['structural']['status']!='present' and finding['structural']['status']=='present'
        newly_visible = previous['visual']['status']!='visible' and finding['visual']['status']=='visible'
        # A structural hit with unresolved visibility is enough to block restoration of explicit exclusions.
        uncovered = newly_mapped and finding['visual']['status'] not in ('invisible',)
        if policy['policy']=='excluded' and policy['confidence'] in ('high','explicit') and (uncovered or newly_visible):
            reasons.append({'reason':'excluded_restored_or_at_risk','id':id})
        if policy['policy'] in ('optional','uncertain') and (uncovered or newly_visible):
            uncertain_restore.append(id)
    common = [id for id in ids if base[id]['status']==candidate[id]['status']=='verified']
    moved = [id for id in common if base[id]['page']!=candidate[id]['page']]
    shifted = [id for id in common if id not in moved and
               max(abs(a-b) for a,b in zip(base[id]['rectangle'],candidate[id]['rectangle']))>12]
    overlap_ids = [id for id in common if policies[id]['policy']=='required'][:100]
    for j,a in enumerate(overlap_ids):
        for b in overlap_ids[j+1:]:
            x,y = ids[a]['path'],ids[b]['path']
            if x.startswith(y+'/') or y.startswith(x+'/'):
                continue
            if _overlap(base[a],base[b])<.1 and _overlap(candidate[a],candidate[b])>.35:
                reasons.append({'reason':'new_required_overlap','ids':[a,b]})
    delta = candidate_meta['pages']-base_meta['pages']
    if abs(delta)>max(2,math.ceil(base_meta['pages']*.5)):
        reasons.append({'reason':'large_pagination_change','delta':delta})
    cost = len(actions)+sum(2 for action in actions if action.op=='scroll')
    score = 10*len(gain)-3*len(uncertain_restore)-2*len(optional_loss)-3*abs(delta)-.15*(len(moved)+len(shifted))-cost
    return {'score':round(score,4),'rejections':reasons,'required_gains':gain,'uncertain_restoration':uncertain_restore,
            'lost_optional':optional_loss,'page_delta':delta,'moved':moved,'shifted_over_12pt':shifted,
            'cost_proxy':cost,'accepted':not reasons and bool(gain) and score>0}


def choose(browser,source,units,context,policies,baseline,base_file,folder,blocked,variant='adaptive'):
    started = perf_counter()
    directory = folder/'candidates'/source['id']/variant
    directory.mkdir(parents=True,exist_ok=False)
    limit = CANDIDATE_LIMIT[source['kind']]
    candidates,explanations = proposals(units,baseline,policies,context,limit)
    base_meta = pdf_metadata(base_file)
    ordered = sorted(units,key=lambda u:(u['intent']!='likely_content',))
    attempts = []
    best = None
    first = None
    for number,(actions,goals) in enumerate(candidates,1):
        started_candidate = perf_counter()
        out = directory/f'{number:02d}.pdf'
        info = {'candidate':number,'goals':goals,'actions':[asdict(a) for a in actions]}
        try:
            ctx,page = offline_page(browser,source,blocked)
            try:
                info['applied'] = apply(page,actions)
                assert_location(page,source)
                if not all(action['applied'] for action in info['applied']):
                    raise ValueError('candidate operation unavailable in fresh snapshot')
                page.pdf(path=out,format='A4',print_background=True)
                assert_location(page,source)
                info['export_seconds'] = round(perf_counter()-started_candidate,5)
            finally:
                ctx.close()
            predictions = verify(out,ordered)
            meta = pdf_metadata(out)
            result = measure(units,policies,baseline,predictions,base_meta,meta,actions)
            info.update(result,**meta,pdf=out.relative_to(folder).as_posix())
            rank = (-result['score'],len(actions),tuple(actions))
            if result['accepted']:
                proposal = (rank,number,predictions,out)
                if first is None:
                    first = proposal
                if best is None or rank<best[0]:
                    best = proposal
        except (ValueError,RuntimeError) as exception:
            info.update(accepted=False,error=str(exception))
        info['seconds'] = round(perf_counter()-started_candidate,5)
        attempts.append(info)
    selected = folder/'pdf'/f'{source["id"]}__{variant}.pdf'
    result = best[2] if best else baseline
    shutil.copyfile(best[3] if best else base_file,selected)
    outstanding = [id for id,r in result.items() if policies[id]['policy']=='required' and r['status']!='verified']
    selected_attempt = next((item for item in attempts if best and best[1]==item['candidate']),None)
    logs = {'selected_candidate':best[1] if best else None,'first_accepted_candidate':first[1] if first else None,
            'state':'partially_verified' if outstanding else 'estimated_required_verified',
            'unresolved_required':outstanding,'attempts':attempts,'seconds':round(perf_counter()-started,5),
            'diagnoses':explanations,'arm_pdf':selected.relative_to(folder).as_posix(),
            'selected_interventions':len(selected_attempt['actions']) if selected_attempt else 0,
            'fallback':best is None,'candidate_exports':sum('pdf' in a for a in attempts)}
    return selected,result,logs,(first[2] if first else baseline)
