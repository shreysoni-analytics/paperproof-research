import json
from pathlib import Path
import sys

import pytest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'execution'))
sys.path.insert(0,str(HERE/'evaluation'))
from contract import ARMS, completed_data, hash_bytes, sha, verify_engine, verify_seal, write
from evaluate_blind import adjudicate, source_id
from seal_predictions import seal
from source_input import load_input


def snapshot(root):
    (root/'assets').mkdir()
    file=root/'assets/page.html'
    file.write_bytes(b'<html><body><h1>Test</h1></body></html>')
    url='https://smoke.invalid/'
    case={'id':'check','kind':'synthetic','url':url,
          'resources':[{'url':url,'path':'assets/page.html','mime':'text/html','sha256':sha(file)}]}
    write(root/'collection.json',{'schema':'paperproof.source-collection.v1','cases':[case]})


def test_source_only_input_rejects_extra_gold_file(tmp_path):
    snapshot(tmp_path)
    cases,_=load_input(tmp_path)
    assert cases[0]['id']=='check'
    write(tmp_path/'labels.json',{'should_never_load':True})
    with pytest.raises(ValueError,match='undeclared files'):
        load_input(tmp_path)


def test_source_hash_and_closed_schema(tmp_path):
    snapshot(tmp_path)
    manifest=tmp_path/'collection.json'
    data=json.loads(manifest.read_text())
    data['cases'][0]['labels']={}
    write(manifest,data)
    with pytest.raises(ValueError,match='exactly'):
        load_input(tmp_path)
    del data['cases'][0]['labels']
    write(manifest,data)
    (tmp_path/'assets/page.html').write_text('replaced')
    with pytest.raises(ValueError,match='snapshot hash'):
        load_input(tmp_path)


def test_source_rejects_path_outside_assets_and_duplicate_json(tmp_path):
    snapshot(tmp_path)
    manifest=tmp_path/'collection.json'
    data=json.loads(manifest.read_text())
    data['cases'][0]['resources'][0]['path']='../private.html'
    write(manifest,data)
    with pytest.raises(ValueError,match='unsafe relative'):
        load_input(tmp_path)
    manifest.write_text('{"schema":"duplicate","schema":"paperproof.source-collection.v1","cases":[]}')
    with pytest.raises(ValueError,match='duplicate JSON key'):
        load_input(tmp_path)


def sealed_shape(root):
    (root/'inventory').mkdir()
    write(root/'inventory/check.json',[])
    write(root/'input-receipt.json',{'cases':{'check':{}}})
    write(root/'RUN.json',{'schema':'paperproof.run.v1','state':'complete','planned_case_ids':['check'],
        'arms':list(ARMS),'engine_manifest_sha256':'a'*64,'input_receipt_sha256':sha(root/'input-receipt.json')})
    write(root/'predictions.json',{'schema':'paperproof.predictions.v1','cases':{
        'check':{'inventory_state':'failed','arms':{arm:{'state':'export_failed','pdf':None,'units':{}} for arm in ARMS}}}})


def test_frozen_receipt_reproducible_tamper_evident_and_one_shot(tmp_path):
    sealed_shape(tmp_path)
    receipt=seal(tmp_path)
    assert verify_seal(tmp_path,receipt)[0]['planned_case_ids']==['check']
    with pytest.raises(ValueError,match='cannot be replaced'):
        seal(tmp_path)
    (tmp_path/'new.txt').write_text('outside the seal')
    with pytest.raises(ValueError,match='does not match'):
        verify_seal(tmp_path,receipt)


def test_completed_matrix_never_drops_failed_arm(tmp_path):
    sealed_shape(tmp_path)
    record=tmp_path/'predictions.json'
    data=json.loads(record.read_text())
    del data['cases']['check']['arms']['adaptive']
    write(record,data)
    with pytest.raises(ValueError,match='incomplete arm'):
        completed_data(tmp_path)


def test_engine_receipt_detects_mutation_and_extra_files(tmp_path):
    file=tmp_path/'engine.py'
    file.write_text('code')
    manifest=tmp_path/'ENGINE_SHA256SUMS'
    manifest.write_bytes(f'{sha(file)}  engine.py\n'.encode())
    assert verify_engine(tmp_path)==sha(manifest)
    file.write_text('altered')
    with pytest.raises(ValueError,match='frozen engine changed'):
        verify_engine(tmp_path)


def arm(state='ok',units=None):
    return {'state':state,'pdf':'synthetic.pdf' if state in ('ok','verification_failed') else None,'units':units or {}}


def unit(locator,policy,observations,kind='text',usable=None):
    return {'locator':locator,'policy':policy,'kind':kind,'observed':observations,'source_link_usable':usable}


def test_evaluation_retains_failed_exports_and_uncertain_outcomes():
    predictions={'a':{'inventory_state':'ok','arms':{k:arm() for k in ARMS}}}
    predictions['a']['arms']['adaptive']=arm('export_failed')
    rows=[
        unit('body:1/p:1','required',{'default':'absent','adaptive':'present'}),
        unit('body:1/p:2','required',{'default':'present'}),
        unit('body:1/nav:1/p:1','excluded',{'default':'absent'}),
    ]
    result=adjudicate(predictions,{'schema':'paperproof.annotations.v1','pages':[{'case':'a','units':rows}]})
    adaptive=result['aggregate']['adaptive']
    assert adaptive['metrics']['recovery']['numerator']==0
    assert adaptive['metrics']['recovery']['denominator']==adaptive['metrics']['recovery']['uncertain']==1
    assert adaptive['metrics']['retention']['denominator']==1
    assert adaptive['metrics']['excluded_restoration']['conservative_upper']==1
    assert adaptive['metrics']['usable_links']['rate'] is None
    assert adaptive['counts']['review_conflicts_with_missing_artifact']==1
    assert adaptive['gates']['critical_layout']['status']=='inconclusive'


def test_independent_review_of_unsupported_cell_and_missing_annotation():
    locator='body:1/table:1/tr:1/td:1'
    id=source_id('a',locator)
    evidence={'status':'uncertain','functional':{'reason':'unsupported span'}}
    predictions={name:{'inventory_state':'ok','arms':{k:arm() for k in ARMS}} for name in ('a','b')}
    predictions['a']['arms']['adaptive']=arm(units={id:evidence})
    rows=[unit(locator,'required',{'default':'absent','adaptive':'present'},'cell')]
    result=adjudicate(predictions,{'schema':'paperproof.annotations.v1','pages':[{'case':'a','units':rows}]})
    adaptive=result['aggregate']['adaptive']
    assert adaptive['metrics']['recovery']['rate']==1
    assert adaptive['counts']['prediction_abstentions']==adaptive['counts']['missing_page_annotation']==1
    assert adaptive['gates']['recovery']['status']=='inconclusive'
    assert result['cases']['a']['adaptive']['units'][0]['engine_evidence']==evidence
    assert result['cases']['b']['adaptive']['metrics']['recovery']['rate'] is None


def test_failed_baseline_does_not_invent_recovery_denominator():
    predictions={'a':{'inventory_state':'failed','arms':{k:arm() for k in ARMS}}}
    predictions['a']['arms']['default']=arm('export_failed')
    rows=[unit('body:1/a:1','required',{'default':'absent','adaptive':'present'},'link',True)]
    result=adjudicate(predictions,{'schema':'paperproof.annotations.v1','pages':[{'case':'a','units':rows}]})
    adaptive=result['aggregate']['adaptive']
    assert adaptive['metrics']['recovery']['rate'] is None
    assert adaptive['metrics']['usable_links']['numerator']==1
    assert adaptive['counts']['unknown_baseline']==1
    assert adaptive['gates']['usable_links']['status']=='inconclusive'
