"""Execute the frozen arms against an offline source collection without annotations."""
import argparse
from collections import Counter
from importlib.metadata import distribution, version
import os
from pathlib import Path
import platform
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT))
from contract import ARMS, read, sha, verify_engine, write
from source_input import load_input, replay_case


def verify_runtime():
    config = read(ROOT/'RUNTIME.json')
    if (platform.python_version()!=config['python'] or platform.platform()!=config['platform'] or
        platform.machine()!=config['machine']):
        raise ValueError('host platform or Python does not match the frozen environment')
    for name,want in config['distributions'].items():
        if version(name)!=want:
            raise ValueError(f'wrong frozen dependency version: {name}')
        installed=distribution(name)
        for path,expected in config['distribution_files'][name].items():
            if sha(Path(installed.locate_file(path)))!=expected:
                raise ValueError(f'frozen dependency payload mismatch: {name}/{path}')
    browser_home = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
    if not browser_home or not Path(browser_home).is_absolute():
        raise ValueError('set PLAYWRIGHT_BROWSERS_PATH to the absolute external browser cache path')
    for name,expected in config['browser_files'].items():
        if sha(Path(browser_home)/name)!=expected:
            raise ValueError(f'Chromium runtime hash mismatch: {name}')
    for name,expected in config['system_fonts'].items():
        if sha(Path(os.environ['WINDIR'])/'Fonts'/name)!=expected:
            raise ValueError(f'system font hash mismatch: {name}')
    return config


def failure(state,stage,error):
    return {'state':state,'failure_stage':stage,'error_type':type(error).__name__,
            'error':str(error),'units':{},'pdf':None}


def fixed_export(browser,source,blocked,destination,arm):
    from recovery import assert_location,offline_page
    from fixed_arms import prepare
    ctx,page=offline_page(browser,source,blocked)
    try:
        operations=prepare(page,arm)
        assert_location(page,source)
        page.pdf(path=destination,format='A4',print_background=True)
        assert_location(page,source)
        return operations
    finally:
        ctx.close()


def attach_pdf(run,record,destination):
    import pymupdf
    from recovery import pdf_metadata
    record.update(pdf=destination.relative_to(run).as_posix(),pdf_sha256=sha(destination),**pdf_metadata(destination))
    record['rendered_pages']=[]
    try:
        with pymupdf.open(destination) as document:
            for page in document:
                path=run/'renders'/f'{destination.stem}__p{page.number+1:04}.png'
                page.get_pixmap(dpi=96,alpha=False).save(path)
                record['rendered_pages'].append(path.relative_to(run).as_posix())
        record['render_state']='ok'
    except Exception as error:
        record.update(render_state='failed',render_error=str(error))


def run_case(browser,root,descriptor,out):
    from diagnosis import collect
    from policy import infer
    from recovery import choose,offline_page
    from verifier import verify
    name=descriptor['id']
    blocked=set()
    case={'kind':descriptor['kind'],'inventory_state':'failed','arms':{}}
    units=[]
    source=None
    policies={}
    try:
        source=replay_case(root,descriptor)
        ctx,page=offline_page(browser,source,blocked)
        try:
            units,context=collect(page,name)
            policies=infer(units,context)
        finally:
            ctx.close()
        case['inventory_state']='ok'
    except Exception as error:
        case['inventory_error']={'type':type(error).__name__,'detail':str(error)}
    write(out/'inventory'/f'{name}.json',units)
    write(out/'logs'/f'{name}-policy.json',policies)
    ordered=sorted(units,key=lambda unit:unit['intent']!='likely_content')
    base_file=out/'pdf'/f'{name}__default.pdf'
    for arm in ARMS[:3]:
        started=perf_counter()
        file=out/'pdf'/f'{name}__{arm}.pdf'
        try:
            if source is None:
                raise ValueError('snapshot became unavailable after input receipt')
            operations=fixed_export(browser,source,blocked,file,arm)
            record={'state':'ok','interventions':operations,'candidate_exports':1,
                    'export_seconds':round(perf_counter()-started,5),'units':{}}
        except Exception as error:
            case['arms'][arm]=failure('export_failed','fixed_export',error)
            continue
        try:
            if case['inventory_state']!='ok':
                raise ValueError('source inventory unavailable')
            record['units']=verify(file,ordered)
        except Exception as error:
            record.update(failure('verification_failed','verification',error))
        record['verification_and_export_seconds']=round(perf_counter()-started,5)
        try:
            attach_pdf(out,record,file)
        except Exception as error:
            record.update(failure('export_failed','invalid_pdf',error))
        case['arms'][arm]=record
    base=case['arms']['default']
    started=perf_counter()
    decisions=None
    if base['state']!='ok':
        record=failure('blocked','adaptive_prerequisite',ValueError(f'default arm state: {base["state"]}'))
    else:
        try:
            file,findings,decisions,_=choose(browser,source,units,context,policies,base['units'],base_file,out,blocked)
            record={'state':'ok','units':findings,'interventions':decisions['selected_interventions'],
                    'candidate_exports':decisions['candidate_exports'],'fallback':decisions['fallback'],
                    'search_seconds':round(perf_counter()-started,5)}
            attach_pdf(out,record,file)
        except Exception as error:
            record=failure('export_failed','adaptive_execution',error)
    case['arms']['adaptive']=record
    case['blocked_requests']=sorted(blocked)
    write(out/'logs'/f'{name}-decisions.json',decisions if decisions is not None else
          {'state':record['state'],'failure_stage':record.get('failure_stage'),'error':record.get('error')})
    return case


def run(source_root,out,expected_engine):
    engine=verify_engine(ROOT)
    if engine!=expected_engine:
        raise ValueError('engine differs from the custodian-recorded manifest digest')
    config=verify_runtime()
    source_root=source_root.absolute()
    out=out.absolute()
    locations=[ROOT.resolve(),source_root.resolve(),out.resolve()]
    if any(a.is_relative_to(b) for a in locations for b in locations if a!=b) or len(set(locations))!=3:
        raise ValueError('execution package, sources and outputs require separate non-nested directories')
    cases,receipt=load_input(source_root)
    sys.path.insert(0,str(ROOT/'phase2b'))
    sys.path.insert(1,str(ROOT/'phase2'))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch()
        if browser.version!=config['chromium']:
            raise ValueError('launched Chromium differs from the frozen runtime')
        out.mkdir(parents=True,exist_ok=False)
        for folder in ('pdf','renders','inventory','logs'):
            (out/folder).mkdir()
        write(out/'input-receipt.json',receipt)
        run_meta={'schema':'paperproof.run.v1','state':'running','arms':list(ARMS),
                  'planned_case_ids':[c['id'] for c in cases],'engine_manifest_sha256':engine,
                  'input_receipt_sha256':sha(out/'input-receipt.json'),'chromium':browser.version}
        write(out/'RUN.json',run_meta)
        output={'schema':'paperproof.predictions.v1','cases':{}}
        try:
            for case in cases:
                output['cases'][case['id']]=run_case(browser,source_root,case,out)
                write(out/'predictions.json',output)
                print(case['id'],flush=True)
        finally:
            browser.close()
        totals=Counter(arm['state'] for case in output['cases'].values() for arm in case['arms'].values())
        write(out/'RUN.json',run_meta | {'state':'complete','arm_states':dict(totals)})
    print(dict(totals))
    return 0 if totals['ok']==len(cases)*len(ARMS) else 2


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--sources',type=Path)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--expected-engine-digest')
    cli.add_argument('--verify-engine',action='store_true')
    args=cli.parse_args()
    if args.verify_engine:
        print(verify_engine(ROOT))
    elif args.sources is None or args.out is None or args.expected_engine_digest is None:
        cli.error('--sources, --out, and --expected-engine-digest are required for execution')
    else:
        sys.exit(run(args.sources,args.out,args.expected_engine_digest))
