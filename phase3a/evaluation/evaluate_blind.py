"""Evaluate already-sealed exports in an independent annotation environment."""
import argparse
from collections import Counter
import hashlib
from math import sqrt
from pathlib import Path
import random
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import ARMS, read, sha, verify_seal, write

STATES={'present','absent','uncertain'}
POLICY={'required','optional','excluded','uncertain'}
METRICS=('recovery','excluded_restoration','retention','usable_links')
TARGETS={'recovery':.90,'excluded_restoration':.05,'retention':.99,'usable_links':.95}
LOCATOR=re.compile(r'[a-z][a-z0-9_.:-]*:[1-9][0-9]*(/[a-z][a-z0-9_.:-]*:[1-9][0-9]*)*')


def source_id(case,locator):
    if not isinstance(locator,str) or not LOCATOR.fullmatch(locator):
        raise ValueError(f'invalid source locator: {locator!r}')
    return hashlib.sha256(f'{case}\0{locator}'.encode()).hexdigest()[:24]


def count_metric(counts,name,state):
    counts[name+'_denominator']+=1
    counts[name]+=state=='present'
    counts[name+'_uncertain']+=state=='uncertain'


def interval(n,d):
    if not d:
        return None
    z=1.95996398454
    p=n/d
    base=1+z*z/d
    center=(p+z*z/(2*d))/base
    half=z*sqrt(p*(1-p)/d+z*z/(4*d*d))/base
    return [max(0,center-half),min(1,center+half)]


def metrics(counts):
    result={}
    for name in METRICS:
        n,d,u=(counts[name+key] for key in ('','_denominator','_uncertain'))
        result[name]={'numerator':n,'denominator':d,'uncertain':u,'rate':n/d if d else None,
                      'conservative_upper':(n+u)/d if d else None,'wilson_95':interval(n,d)}
    return result


def usable_observation(unit,arm,record):
    expected=unit['observed'].get(arm,'uncertain')
    # A delivered PDF may still be reviewed independently after a verifier failure.
    if record['state'] in ('export_failed','blocked') or not record.get('pdf'):
        return 'uncertain', expected!='uncertain'
    return expected,False


def normalize_gold(labels,planned):
    if labels.get('schema')!='paperproof.annotations.v1' or not isinstance(labels.get('pages'),list):
        raise ValueError('unsupported annotation schema')
    gold={}
    for page in labels['pages']:
        case=page['case']
        if case not in planned or case in gold:
            raise ValueError(f'unknown or duplicate annotated case: {case}')
        seen=set()
        layout=page.get('layout',{})
        if set(layout)-set(ARMS) or set(layout.values())-{'clear','critical','uncertain'}:
            raise ValueError(f'invalid layout review: {case}')
        for unit in page['units']:
            id=source_id(case,unit['locator'])
            if id in seen or unit.get('id',id)!=id:
                raise ValueError(f'mismatched or duplicate source identity: {case}/{id}')
            if unit['kind'] not in ('text','link','cell') or unit['policy'] not in POLICY:
                raise ValueError(f'invalid source policy or kind: {case}/{id}')
            if set(unit['observed'])-set(ARMS) or set(unit['observed'].values())-STATES:
                raise ValueError(f'invalid observations: {case}/{id}')
            target=unit.get('source_link_usable')
            if target is not None and type(target) is not bool:
                raise ValueError(f'invalid source-link adjudication: {case}/{id}')
            seen.add(id)
        gold[case]=page
    return gold


def adjudicate(predictions,labels):
    gold=normalize_gold(labels,predictions.keys())
    per_case, totals={}, {arm:Counter() for arm in ARMS}
    for case,forecast in predictions.items():
        page=gold.get(case,{'units':[]})
        per_case[case]={}
        for arm,record in forecast['arms'].items():
            counts=Counter()
            counts['planned_cases']+=1
            counts['missing_page_annotation']+=case not in gold
            counts['empty_page_annotation']+=case in gold and not page['units']
            counts['arm_'+record['state']]+=1
            counts['inventory_failed']+=forecast['inventory_state']!='ok'
            requested_layout=page.get('layout',{}).get(arm,'uncertain')
            layout=requested_layout if record.get('pdf') and record['state'] not in ('export_failed','blocked') else 'uncertain'
            counts['critical_layout']+=layout=='critical'
            counts['unknown_layout']+=layout=='uncertain'
            counts['engine_units']=len(record['units'])
            counts['engine_uncertain_units']=sum(r.get('status')=='uncertain' for r in record['units'].values())
            details=[]
            for unit in page['units']:
                id=source_id(case,unit['locator'])
                baseline,_=usable_observation(unit,'default',forecast['arms']['default'])
                observed,conflict=usable_observation(unit,arm,record)
                counts['review_conflicts_with_missing_artifact']+=conflict
                counts['unknown_baseline']+=baseline=='uncertain'
                counts['uncertain_policy']+=unit['policy']=='uncertain'
                engine=record['units'].get(id)
                counts['unmapped_annotated_units']+=engine is None
                counts['review_abstentions']+=observed=='uncertain'
                status=engine['status'] if engine else 'uncertain'
                counts['prediction_abstentions']+=status=='uncertain'
                if status!='uncertain' and observed!='uncertain':
                    counts['decided_predictions']+=1
                    counts['prediction_disagreements']+=(status=='verified')!=(observed=='present')
                if unit['policy']=='required':
                    if baseline!='uncertain':
                        count_metric(counts,'retention' if baseline=='present' else 'recovery',observed)
                    if unit['kind']=='link' and unit.get('source_link_usable') is True:
                        count_metric(counts,'usable_links',observed)
                    elif unit['kind']=='link' and unit.get('source_link_usable') is None:
                        counts['unknown_source_links']+=1
                if unit['policy']=='excluded' and baseline=='absent':
                    count_metric(counts,'excluded_restoration',observed)
                details.append({'id':id,'policy':unit['policy'],'baseline':baseline,'adjudicated':observed,
                                'prediction':status,'engine_evidence':engine})
            totals[arm].update(counts)
            per_case[case][arm]={'counts':dict(counts),'metrics':metrics(counts),'layout':layout,
                                'requested_layout':requested_layout,'arm_state':record['state'],'units':details}
    pooled={}
    for arm,counts in totals.items():
        values=metrics(counts)
        coverage_gap=bool(counts['missing_page_annotation'] or counts['empty_page_annotation'] or
                          totals['default']['arm_export_failed'] or totals['default']['arm_blocked'])
        gates={}
        for name,threshold in TARGETS.items():
            value=values[name]['conservative_upper' if name=='excluded_restoration' else 'rate']
            if value is None:
                result='not_applicable'
            elif (value>threshold if name=='excluded_restoration' else value<threshold):
                result='missed'
            else:
                result='inconclusive' if coverage_gap else 'met'
            gates[name]={'threshold':threshold,'status':result}
        gates['critical_layout']={'threshold':0,'status':'missed' if counts['critical_layout'] else
                                  'inconclusive' if counts['unknown_layout'] or coverage_gap else 'met'}
        overall='missed' if any(g['status']=='missed' for g in gates.values()) else (
                'met' if all(g['status']=='met' for g in gates.values()) else 'inconclusive')
        pooled[arm]={'counts':dict(counts),'metrics':values,'gates':gates,'conjunctive_status':overall}
    return {'cases':per_case,'aggregate':pooled,'paired_recovery':paired(per_case,pooled)}


def paired(cases,pooled):
    fixed=[arm for arm in ARMS[:3] if pooled[arm]['metrics']['recovery']['rate'] is not None]
    if not fixed:
        return {'status':'not_applicable','paired_pages':0}
    strongest=max(fixed,key=lambda arm:pooled[arm]['metrics']['recovery']['rate'])
    rows=[]
    for page in cases.values():
        f=page[strongest]['metrics']['recovery']
        a=page['adaptive']['metrics']['recovery']
        if f['denominator'] and f['denominator']==a['denominator']:
            rows.append((a['numerator']-f['numerator'],a['denominator']))
    if not rows:
        return {'status':'not_applicable','fixed_arm':strongest,'paired_pages':0}
    difference=sum(n for n,_ in rows)/sum(d for _,d in rows)
    rng=random.Random(20261208)
    draws=[]
    if len(rows)>1:
        for _ in range(2000):
            sample=rng.choices(rows,k=len(rows))
            draws.append(sum(n for n,_ in sample)/sum(d for _,d in sample))
        draws.sort()
    return {'status':'descriptive','fixed_arm':strongest,'paired_pages':len(rows),
            'adaptive_minus_fixed':difference,'page_bootstrap_95':[draws[49],draws[1949]] if draws else None}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('run','labels','out'):
        cli.add_argument('--'+name,required=True,type=Path)
    cli.add_argument('--expected-digest',required=True)
    cli.add_argument('--expected-engine-digest',required=True)
    args=cli.parse_args()
    paths=[args.run.resolve(),args.labels.resolve(),args.out.resolve()]
    if any(path.is_relative_to(paths[0]) for path in paths[1:]) or paths[1]==paths[2]:
        cli.error('keep labels and evaluation output outside the sealed export tree')
    run,predictions=verify_seal(args.run,args.expected_digest)
    if run['engine_manifest_sha256']!=args.expected_engine_digest:
        cli.error('run used a different engine than the independently recorded freeze')
    labels=read(args.labels)
    if (labels.get('prediction_digest')!=args.expected_digest or
        labels.get('engine_manifest_sha256')!=args.expected_engine_digest):
        cli.error('annotation translation is not bound to this prediction and engine receipt')
    result=adjudicate(predictions['cases'],labels)
    result.update(schema='paperproof.evaluation.v1',prediction_digest=args.expected_digest,
                  engine_manifest_sha256=args.expected_engine_digest,annotation_sha256=sha(args.labels))
    if args.out.exists():
        cli.error('refusing to overwrite evaluation output')
    write(args.out,result)
