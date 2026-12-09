"""Read-only reconciliation and evaluation of the Phase 3B/3C exploratory pilot."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sys
import unicodedata

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK/'phase3a/evaluation'))
from contract import ARMS, HEX, read, relative, sha, verify_engine, verify_seal, write
from evaluate_blind import adjudicate, interval, source_id, TARGETS

PREDICTION = 'e6b4aa9ead62ba92c67acac718f5ca2171a07f643e9c792742abdf6511062fc9'
ENGINE = 'f2cecba1dec119845216a8bf176f32df4b557589ac6d5f62a6f7692f3853916a'
PROTOCOL = '1641522d49cf02694a048c34d90e790940a4f3f29dac14106400f3aeb3686fa3'
METRICS = ('recovery', 'excluded_restoration', 'retention', 'usable_links')
STATES = {'present','absent','uncertain'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keyed(rows, key):
    result = {}
    for row in rows:
        value = key(row)
        require(value not in result, f'duplicate identifier: {value}')
        result[value] = row
    return result


def csv_read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def csv_write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        columns = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def match(path, digest):
    require(sha(path)==digest, f'hash mismatch: {path}')


def verify_manifest(manifest, root):
    seen = set()
    for row in manifest.read_text(encoding='utf-8-sig').splitlines():
        value,key = row.split(maxsplit=1)
        relative(key)
        require(key not in seen and HEX.fullmatch(value), f'bad manifest record: {manifest}/{key}')
        seen.add(key)
        path = root/key
        require(path.resolve().is_relative_to(root.resolve()), f'unsafe manifest path: {path}')
        match(path,value)
    return dict(path=manifest.relative_to(WORK).as_posix(), sha256=sha(manifest), files=len(seen))


def integrity(review_root):
    blinded, restricted = review_root/'Blinded_Adjudication', review_root/'Restricted_Labels'
    run = WORK/'phase3b/sealed-run'
    packet = WORK/'phase3b/reviewer-output'
    custody = WORK/'phase3b/private-custody'
    receipt = read(blinded/'ADJUDICATION_RECEIPT.json')
    require(verify_engine(WORK/'phase3a/execution')==ENGINE,'frozen engine mismatch')
    match(WORK/'phase2/RESEARCH_PROTOCOL.md', PROTOCOL)
    meta,predictions = verify_seal(run,PREDICTION)
    require(meta['engine_manifest_sha256']==ENGINE,'run engine differs')
    manifests = []
    scope = [
        (restricted/'SOURCE_SHA256SUMS.txt',WORK/'Engine_Input','source_manifest_sha256'),
        (restricted/'SOURCE_ANNOTATIONS_SHA256SUMS.txt',restricted,'source_annotation_manifest_sha256'),
        (restricted/'RESTRICTED_SHA256SUMS.txt',restricted,'restricted_manifest_sha256'),
        (blinded/'ADJUDICATION_SHA256SUMS.txt',blinded,None),
        (packet/'ARTIFACT_SHA256SUMS',packet,'reviewer_artifact_manifest_sha256'),
        (WORK/'phase3a/evaluation/EVALUATOR_SHA256SUMS',WORK/'phase3a/evaluation',None),
    ]
    for manifest,root,key in scope:
        if key:
            match(manifest,receipt[key])
        manifests.append(verify_manifest(manifest,root))
    sources = read(restricted/'source-annotations.json')
    frozen = read(blinded/'FROZEN_UNIT_OBSERVATIONS.json')
    masked = read(blinded/'MASKED_ANNOTATIONS.json')
    for path,key in [(restricted/'source-annotations.json','frozen_source_annotations_sha256'),
                     (blinded/'FROZEN_UNIT_OBSERVATIONS.json','unit_review_sha256'),
                     (blinded/'MASKED_ANNOTATIONS.json','evaluator_sha256'),
                     (packet/'PACKET.json','packet_sha256'),
                     (WORK/'phase3b/paperproof-phase3b-reviewer-output.zip','reviewer_zip_sha256')]:
        match(path,receipt[key])
    require((blinded/'FROZEN_UNIT_OBSERVATIONS.sha256').read_text().split()[0]==receipt['unit_review_sha256'],
            'unit freeze sidecar mismatch')
    for name,info in receipt['rubrics'].items():
        require(info['same_bytes_as_frozen_reference'],'rubric mismatch reported')
        match(packet/'rubrics'/name,info['sha256'])
    cases = read(packet/'PACKET.json')['cases']
    require(set(cases)==set(predictions['cases'])==set(sources['case_order']) and len(cases)==18,
            'unexpected case coverage')
    require(frozen['packet_sha256']==masked['packet_sha256']==receipt['packet_sha256'],
            'annotation packet mismatch')
    require(sources['source_collection_sha256']==sha(WORK/'Engine_Input/collection.json')==
            read(run/'input-receipt.json')['collection_sha256'],'source collection receipt mismatch')
    slots = keyed((o | {'case':case} for case,outputs in cases.items() for o in outputs),lambda o:o['export_id'])
    require(len(slots)==72 and all(len(x)==4 for x in cases.values()),'missing packet slots')
    for record in slots.values():
        match(packet/record['pdf'],record['sha256'])
    def mtime(path):
        return datetime.fromtimestamp(path.stat().st_mtime,timezone.utc)
    times = {
        'source_freeze': datetime.fromisoformat(sources['source_freeze_utc']),
        'prediction_seal_file': mtime(run/'PREDICTION_SEAL.json'),
        'unit_review_freeze': datetime.fromisoformat(frozen['unit_freeze_utc']),
        'adjudication_freeze': datetime.fromisoformat(receipt['freeze_utc']),
    }
    require(list(times.values())==sorted(times.values()) and times['adjudication_freeze']<datetime.now(timezone.utc),
            'freeze chronology mismatch')
    require(not receipt['arm_mapping_accessed'] and not receipt['contamination_observed'],
            'adjudication reports possible exposure')
    # Check the custody commitment before reading the mapping.
    handoff = read(custody/'HANDOFF_RECEIPT.json')
    require(handoff['arm_mapping_sha256']=='7c7e5244b5cb914410104fe15b1ef97652704565634ded6635c6b94caf4fa662',
            'mapping receipt differs from Phase 3B commitment')
    match(custody/'ARM_MAPPING.json',handoff['arm_mapping_sha256'])
    audit = dict(engine_manifest_sha256=ENGINE,protocol_sha256=PROTOCOL,prediction_digest=PREDICTION,
                 primary_pdf_hashes_verified=len(slots),sealed_files=len(read(run/'PREDICTION_SEAL.json')['files']),
                 manifests=manifests,chronology_utc={k:v.isoformat() for k,v in times.items()},
                 evaluation_mapping_read_utc=datetime.now(timezone.utc).isoformat(),reviewer_attestation_only=True,
                 independently_timestamped_or_access_audited=False)
    mapping = read(custody/'ARM_MAPPING.json')
    require(mapping['packet_sha256']==receipt['packet_sha256'] and mapping['prediction_digest']==PREDICTION
            and mapping['engine_digest']==ENGINE,'mapping commitment binding mismatch')
    require(set(mapping['mapping'])==set(cases),'incomplete arm mapping')
    for case, assignments in mapping['mapping'].items():
        require(set(assignments)=={o['export_id'] for o in cases[case]} and sorted(assignments.values())==sorted(ARMS),
                f'duplicate or missing mapping: {case}')
        for opaque, arm in assignments.items():
            require(slots[opaque]['sha256']==predictions['cases'][case]['arms'][arm]['pdf_sha256'],
                    f'mapped artifact does not match: {case}/{opaque}')
    return audit,predictions['cases'],masked,sources,frozen,mapping['mapping'],blinded,restricted


def unmask(masked,sources,frozen,mapping,blinded,restricted):
    source = keyed(sources['pages'],lambda r:r['case'])
    mask = keyed(masked['pages'],lambda r:r['case'])
    baseline = keyed(read(restricted/'baseline-judgments.json')['pages'],lambda r:r['case'])
    require(set(source)==set(mask)==set(baseline)==set(mapping),'unmask case mismatch')
    unit_rows=keyed(frozen['judgments'],lambda r:(r['case'],r['export_id'],r['id']))
    unit_csv=keyed(csv_read(blinded/'UNIT_LEVEL_JUDGMENTS.csv'),lambda r:(r['case'],r['export_id'],r['unit_id']))
    link_csv=keyed(csv_read(blinded/'HYPERLINK_JUDGMENTS.csv'),lambda r:(r['case'],r['export_id'],r['unit_id']))
    layout_csv=keyed(csv_read(blinded/'LAYOUT_JUDGMENTS.csv'),lambda r:(r['case'],r['export_id']))
    records,layouts,gold=[],{},[]
    for case, assignments in mapping.items():
        expected=set(assignments)
        original=keyed(source[case]['units'],lambda r:r['id'])
        reference=keyed(baseline[case]['units'],lambda r:r['id'])
        reviewed=keyed(mask[case]['units'],lambda r:r['id'])
        require(set(original)==set(reviewed)==set(reference),f'missing or extra annotated unit: {case}')
        require(set(mask[case]['layout'])==expected,f'missing layout slot: {case}')
        match(restricted/'evidence'/case/'default.pdf',baseline[case]['baseline_sha256'])
        layouts[case]={}
        for opaque,arm in assignments.items():
            item=layout_csv.pop((case,opaque))
            require(item['judgment']==mask[case]['layout'][opaque],f'layout disagreement: {case}/{opaque}')
            for field in ('critical_units','preexisting_units','unresolved_units','observed_layout_issues','noncritical_changes','evidence'):
                item[field]=json.loads(item[field])
            layouts[case][arm]=item
        normalized=[]
        for id, u in reviewed.items():
            src, base=original[id],reference[id]
            require(source_id(case,src['locator'])==id,f'malformed source ID: {case}/{id}')
            require(set(u['observed'])==expected,f'missing arm observation: {case}/{id}')
            for k in ('locator','kind','policy'):
                require(u[k]==src[k]==base[k],f'annotation disagreement: {case}/{id}/{k}')
            require(u.get('source_link_usable')==src.get('source_link_usable'),f'source link disagreement: {case}/{id}')
            observations={}
            for opaque,arm in assignments.items():
                key=(case,opaque,id)
                row=unit_rows.pop(key)
                c=unit_csv.pop(key)
                require(u['observed'][opaque]==row['observed']==c['observation'] and
                        row['visual']==c['visual_observation'] and row['observed'] in STATES and row['visual'] in STATES,
                        f'unit observation mismatch: {key}')
                for k in ('locator','kind','policy'):
                    require(row[k]==u[k]==c[k],f'observation identity mismatch: {key}/{k}')
                require(c['frozen_baseline_observation']==base['judgment'] and
                        c['frozen_baseline_visibility']==base['visual'],f'frozen reference mismatch: {key}')
                if u['kind']=='link':
                    link=link_csv.pop(key)
                    require(link['observation']==row['observed'] and link['visual_observation']==row['visual'],
                            f'link observation mismatch: {key}')
                observations[arm]=row
            records.append({'case':case,'id':id,'source':src,'reference':base,'arms':observations})
            normalized.append(u | {'observed':{a:r['observed'] for a,r in observations.items()}})
        gold.append({'case':case,'layout':{a:r['judgment'] for a,r in layouts[case].items()},'units':normalized})
    require(not any((unit_rows,unit_csv,link_csv,layout_csv)),'unmatched identity rows remain')
    require(len(records)==491 and sum(len(x['arms']) for x in records)==1964,'annotation count mismatch')
    return records,layouts,{'schema':'paperproof.annotations.v1','pages':gold}


def counts(records,arm,comparison):
    result=Counter()
    for r in records:
        unit=r['source']
        current=r['arms'][arm]
        base=r['arms']['default'] if comparison=='experimental_default' else r['reference']
        state=base['observed'] if comparison=='experimental_default' else base['judgment']
        metrics=[]
        if unit['policy']=='required':
            if state!='uncertain':
                metrics.append(('retention' if state=='present' else 'recovery',current['observed']))
            else:
                result['unknown_required_baseline']+=1
            if unit['kind']=='link':
                if unit['source_link_usable'] is True:
                    metrics.append(('usable_links',current['observed']))
                elif unit['source_link_usable'] is None:
                    result['unknown_required_link_source']+=1
        if unit['policy']=='excluded':
            if base['visual']=='absent':
                metrics.append(('excluded_restoration',current['visual']))
            elif base['visual']=='uncertain':
                result['unknown_excluded_baseline']+=1
        if current['observed']=='uncertain':
            result['uncertain_judgments']+=1
        result['all_judgments']+=1
        for metric,value in metrics:
            result[f'{metric}_den']+=1
            result[f'{metric}_yes']+=value=='present'
            result[f'{metric}_unknown']+=value=='uncertain'
    return result


def metrics(count,metric):
    n,d,u=(count[f'{metric}_{key}'] for key in ('yes','den','unknown'))
    low,high=(n/d,(n+u)/d) if d else (None,None)
    return dict(numerator=n,denominator=d,uncertain=u,rate=low,
                conservative=high if metric=='excluded_restoration' else low,
                optimistic=low if metric=='excluded_restoration' else high,
                wilson_lower=interval(n,d)[0] if d else None,
                wilson_upper=interval(n,d)[1] if d else None)


def gate(row):
    if not row['denominator']:
        return 'INDETERMINATE'
    t=TARGETS[row['metric']]
    if row['metric']=='excluded_restoration':
        return 'MET' if row['conservative']<=t else 'NOT MET' if row['optimistic']>t else 'INDETERMINATE'
    return 'MET' if row['conservative']>=t else 'NOT MET' if row['optimistic']<t else 'INDETERMINATE'


def phrase(text):
    return ' '.join(unicodedata.normalize('NFC',text).casefold().split())


def alignment(src, inv):
    if inv is None:
        return 'no_inventory_identity'
    if inv['path']!=src['locator'] or src['kind']!=inv['kind']:
        return 'locator_or_kind_disagreement'
    if phrase(src['text'])!=phrase(inv['text']):
        return 'text_or_state_disagreement'
    if src['kind']=='link' and (not src.get('resolved_target') or src['resolved_target']!=inv.get('target')):
        return 'target_unavailable_or_disagreement'
    if src['kind']=='cell':
        s,i=src['relationship'],inv.get('relation')
        col=s.get('cell_index',s.get('column_index'))
        if (not i or s.get('table')!=i['table'] or s.get('row')!=inv['path'].rsplit('/',1)[0]
            or col!=i['column']+1 or
            ('column_span' in s and s['column_span']!=i['colSpan']) or
            ('row_span' in s and s['row_span']!=i['rowSpan'])):
            return 'cell_structure_disagreement'
    return 'aligned'


def accuracy(records,pred,inventory):
    group_counts={}
    checks=[]
    for label,cases in groups(pred).items():
        for arm in ARMS:
            c=Counter()
            for r in records:
                case,id,src=r['case'],r['id'],r['source']
                if case not in cases:
                    continue
                c['annotated']+=1
                outcome=r['arms'][arm]['observed']
                inv=inventory[case].get(id)
                match_status=alignment(src,inv)
                c[match_status]+=1
                engine=pred[case]['arms'][arm]['units'].get(id)
                status=engine['status'] if engine else 'missing'
                if label=='all':
                    checks.append(dict(case=case,arm=arm,id=id,alignment=match_status,review=outcome,engine=status))
                if match_status!='aligned':
                    continue
                c['review_uncertain']+=outcome=='uncertain'
                c['engine_abstained']+=status in ('uncertain','missing')
                if outcome=='uncertain':
                    continue
                c['review_decided']+=1
                c['review_present']+=outcome=='present'
                if status in ('uncertain','missing'):
                    c['abstained_decided_gold']+=1
                    c['abstained_positive_gold']+=outcome=='present'
                elif status=='verified':
                    c['tp' if outcome=='present' else 'fp']+=1
                else:
                    c['fn' if outcome=='present' else 'tn']+=1
            group_counts[label,arm]=c
    return group_counts,checks


def groups(predictions):
    return {'all':set(predictions)} | {k:{c for c,p in predictions.items() if p['kind']==k}
                                      for k in ('synthetic','public_snapshot')}


def bootstrap(cases,per_case,metric,first,second):
    rng=random.Random(20261208)
    pairs=[]
    for case in sorted(cases):
        a,b=(per_case[case,arm] for arm in (first,second))
        require(a[f'{metric}_den']==b[f'{metric}_den'],f'paired denominator mismatch: {case}/{metric}')
        pairs.append((a[f'{metric}_yes']-b[f'{metric}_yes'],a[f'{metric}_den']))
    positive=sum(d>0 for _,d in pairs)
    denominator=sum(d for _,d in pairs)
    delta=sum(n for n,_ in pairs)
    values=[]
    for _ in range(10000 if positive>=2 else 0):
        sample=rng.choices(pairs,k=len(pairs))
        d=sum(i[1] for i in sample)
        if d:
            values.append(sum(i[0] for i in sample)/d)
    values.sort()
    return dict(delta_numerator=delta,denominator=denominator,paired_documents=len(pairs),opportunity_documents=positive,
                rate=delta/denominator if denominator else None,valid_resamples=len(values),
                zero_denominator_resamples=10000-len(values) if positive>=2 else None,
                bootstrap_lower=values[int(.025*(len(values)-1))] if values else None,
                bootstrap_upper=values[int(.975*(len(values)-1))] if values else None)


def transitions(records,first,second):
    c=Counter()
    for r in records:
        src=r['source']['policy']
        key='visual' if src=='excluded' else 'observed'
        a,b=(r['arms'][arm][key] for arm in (first,second))
        c[f'{src}_{a}_to_{b}']+=1
    return dict(c)


def main(out,review_root):
    preserved=(review_root,WORK/'phase3b',WORK/'phase3a',WORK/'phase2',WORK/'phase2b',
               WORK/'Engine_Input',WORK/'PaperProof_Phase1')
    require(not any(out.is_relative_to(p) or p.is_relative_to(out) for p in preserved),
            'analysis output must be separate from all original artifacts')
    audit,pred,masked,sources,frozen,mapping,blinded,restricted=integrity(review_root)
    records,layouts,gold=unmask(masked,sources,frozen,mapping,blinded,restricted)
    stock=adjudicate(pred,gold)
    require(not any(a['counts'].get('missing_page_annotation',0) for a in stock['aggregate'].values()),
            'sealed evaluator reports missing annotation pages')
    out.mkdir(parents=True,exist_ok=True)
    write(out/'INTEGRITY_CHECKS.json',audit | {'aligned_source_rows':491,'masked_observation_rows':1964,
          'unique_cases':18,'mapped_primary_outputs':72,'missing_observations':0,'duplicate_identifiers':0})
    inventory={c:keyed(read(WORK/'phase3b/sealed-run/inventory'/f'{c}.json'),lambda r:r['id']) for c in pred}
    per_group=groups(pred)
    per_doc={c:[r for r in records if r['case']==c] for c in pred}
    overall_rows=[]
    per_case={}
    for baseline in ('experimental_default','independent_reference'):
        for scope,cases in per_group.items():
            subset=[r for r in records if r['case'] in cases]
            for arm in ARMS:
                c=counts(subset,arm,baseline)
                for metric in METRICS:
                    row=dict(baseline=baseline,scope=scope,arm=arm,metric=metric,**metrics(c,metric),
                             unknown_required_baseline=c['unknown_required_baseline'],
                             unknown_excluded_baseline=c['unknown_excluded_baseline'],
                             unknown_required_link_source=c['unknown_required_link_source'])
                    row['exploratory_gate']=gate(row)
                    overall_rows.append(row)
                if baseline=='experimental_default' and scope=='all':
                    for m in ('recovery','retention','usable_links'):
                        s=stock['aggregate'][arm]['metrics'][m]
                        result=metrics(c,m)
                        require(all(result[k]==s[k] for k in ('numerator','denominator','uncertain')),
                                f'frozen evaluator discrepancy: {arm}/{m}')
        if baseline=='experimental_default':
            per_case={(case,arm):counts(rows,arm,baseline) for case,rows in per_doc.items() for arm in ARMS}
    accuracy_counts,alignment_rows=accuracy(records,pred,inventory)
    csv_write(out/'VERIFICATION_ALIGNMENT.csv',alignment_rows)
    technical={(r['case'],r['arm']):r for r in csv_read(WORK/'phase3b/per-document-arms.csv')}
    doc_rows=[]
    for case, rows in per_doc.items():
        baseline=pred[case]['arms']['default']
        for arm in ARMS:
            record=pred[case]['arms'][arm]
            layout=layouts[case][arm]
            a=set(layout['critical_units'])
            b=set(layouts[case]['default']['critical_units'])
            changes=[note for note in layout['noncritical_changes']
                     if not note.lower().startswith(('no noncritical','no material','no layout'))]
            line=dict(case=case,stratum=pred[case]['kind'],arm=arm,opaque_export=layout['export_id'],
                      annotated_units=len(rows),engine_inventory_units=len(inventory[case]),
                      engine_abstentions=technical[case,arm]['uncertain'],
                      reviewer_uncertain=per_case[case,arm]['uncertain_judgments'],
                      pdf_pages=record['pages'],page_delta_vs_default=record['pages']-baseline['pages'],
                      page_delta_vs_reference=record['pages']-int(layout['frozen_reference_pages']),
                      pdf_bytes=record['bytes'],byte_delta_vs_default=record['bytes']-baseline['bytes'],
                      seconds=technical[case,arm]['elapsed_seconds'],
                      timing_scope='search only' if arm=='adaptive' else 'export plus verification',
                      candidate_exports=record.get('candidate_exports'),interventions=record.get('interventions'),
                      fallback=record.get('fallback'),layout_review=layout['judgment'],
                      critical_unit_count=len(a),new_critical_units_vs_default=len(a-b),
                      noncritical_note_count=len(changes),
                      layout_notes=json.dumps(layout['noncritical_changes'],ensure_ascii=False))
            for metric in METRICS:
                for k,v in metrics(per_case[case,arm],metric).items():
                    line[f'{metric}_{k}']=v
            line['paired_transitions_vs_default']=json.dumps(transitions(rows,'default',arm),sort_keys=True)
            doc_rows.append(line)
    layout_tallies={}
    for scope,cases in per_group.items():
        for arm in ARMS:
            these=[r for r in doc_rows if r['case'] in cases and r['arm']==arm]
            c=Counter(r['layout_review'] for r in these)
            layout_tallies[f'{scope}/{arm}']={'critical':c['critical'],'uncertain':c['uncertain'],'n':len(these),
                'critical_vs_experimental_default':sum(r['new_critical_units_vs_default']>0 for r in these),
                'noncritical_changes_docs':sum(bool(r['noncritical_note_count']) for r in these),
                'noncritical_notes':sum(r['noncritical_note_count'] for r in these)}
            for label,count in [('critical_layout',c['critical']),('noncritical_layout',sum(bool(r['noncritical_note_count']) for r in these))]:
                overall_rows.append(dict(baseline='independent_reference_layout_review',scope=scope,arm=arm,metric=label,
                     numerator=count,denominator=len(these),uncertain=c['uncertain'],rate=count/len(these),
                     conservative=(count+c['uncertain'])/len(these),optimistic=count/len(these),
                     exploratory_gate=('NOT MET' if count else 'INDETERMINATE' if c['uncertain'] else 'MET')
                     if label=='critical_layout' else None))
            overall_rows.append(dict(baseline='experimental_default_paired_layout',scope=scope,arm=arm,
                metric='critical_layout_new_affected_document',numerator=sum(r['new_critical_units_vs_default']>0 for r in these),
                denominator=len(these),uncertain=c['uncertain']))
            totals={
                'reviewer_uncertain':(sum(r['reviewer_uncertain'] for r in these),sum(r['annotated_units'] for r in these)),
                'engine_abstentions':(sum(int(r['engine_abstentions']) for r in these),sum(r['engine_inventory_units'] for r in these)),
                'page_count_changes':(sum(r['page_delta_vs_default']!=0 for r in these),len(these)),
            }
            for label,(n,d) in totals.items():
                overall_rows.append(dict(baseline='arm_summary',scope=scope,arm=arm,metric=label,
                                         numerator=n,denominator=d,rate=n/d if d else None))
            for label,value in {
                'pdf_bytes_total':sum(r['pdf_bytes'] for r in these),
                'pdf_pages_total':sum(r['pdf_pages'] for r in these),
                'wall_seconds_total':round(sum(float(r['seconds']) for r in these),5),
                'reported_candidates_total':sum(r['candidate_exports'] for r in these),
                'interventions_total':sum(r['interventions'] for r in these),
            }.items():
                overall_rows.append(dict(baseline='arm_summary',scope=scope,arm=arm,metric=label,amount=value,
                    note=these[0]['timing_scope'] if label=='wall_seconds_total' else None))
            acc=accuracy_counts[scope,arm]
            aligned,decided,tp,tn,fp,fn=(acc[key] for key in ('aligned','review_decided','tp','tn','fp','fn'))
            for label,(n,d) in {
                'verification_alignment':(aligned,acc['annotated']),
                'verification_precision':(tp,tp+fp),
                'verification_recall_decided':(tp,tp+fn),
                'verification_recall_including_abstentions':(tp,acc['review_present']),
                'verification_abstention_aligned':(acc['engine_abstained'],aligned),
                'verification_accuracy_decided':(tp+tn,tp+tn+fp+fn),
                'verification_positive_coverage_review_decided':(tp+fp,decided),
                'verification_confirmed_positive_coverage_review_decided':(tp,decided),
            }.items():
                overall_rows.append(dict(baseline='aligned_review',scope=scope,arm=arm,metric=label,
                                         numerator=n,denominator=d,rate=n/d if d else None))
    csv_write(out/'FINAL_METRICS.csv',overall_rows)
    csv_write(out/'PER_DOCUMENT_COMPARISON.csv',doc_rows)
    paired={}
    for scope,cases in per_group.items():
        best=max(ARMS[:3],key=lambda a:sum(per_case[c,a]['recovery_yes'] for c in cases))
        paired[scope]={'strongest_fixed_recovery':best,
            'comparisons':{f'adaptive_minus_{other}/{metric}':bootstrap(cases,per_case,metric,'adaptive',other)
                           for other in dict.fromkeys(('default','blanket',best)) for metric in METRICS}}
    final={'metrics':overall_rows,'layout':layout_tallies,
        'verification_accuracy':{f'{scope}/{arm}':dict(c) for (scope,arm),c in accuracy_counts.items()},
        'paired':paired,
        'transitions':{f'{scope}/{a}_to_{b}':transitions([r for r in records if r['case'] in cases],a,b)
                      for scope,cases in per_group.items() for a,b in [('default','adaptive'),('blanket','adaptive')]},
        'case_details':{case:{'layout':layouts[case],
            'transitions_default_adaptive':transitions(rows,'default','adaptive'),
            'transitions_blanket_adaptive':transitions(rows,'blanket','adaptive'),
            'adaptive_log':read(WORK/'phase3b/sealed-run/logs'/f'{case}-decisions.json')}
            for case,rows in per_doc.items()},
        'frozen_evaluator_visibility_sensitivity':{a:v['metrics']['excluded_restoration']
                                                  for a,v in stock['aggregate'].items()}}
    write(out/'ANALYSIS_RESULTS.json',final)
    for arm in ARMS:
        print(arm, [r for r in overall_rows if r['scope']=='all' and r['arm']==arm and
                    r['baseline']=='experimental_default'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--published-review-root',type=Path,default=WORK/'Final Evaluation')
    args=p.parse_args()
    main(args.out.resolve(),args.published_review_root.resolve())
