import test from 'node:test'
import assert from 'node:assert/strict'
import {byteSize, countRate, filterUnits, findingRect, outcomeOf, precisionCounts} from '../frontend/model.ts'
import type {Finding, Unit} from '../frontend/types.ts'

const finding: Finding = {
  display:'uncertain',page:2,rectangle:[10,20,50,70],
  structural:{status:'present'},visual:{status:'uncertain'},functional:{status:'uncertain'}
}

test('finding only highlights its known finite region on the matching page',()=>{
  assert.deepEqual(findingRect(finding,2,[100,100]),{left:'10%',top:'20%',width:'40%',height:'50%'})
  assert.equal(findingRect(finding,1,[100,100]),null)
  assert.equal(findingRect({...finding,rectangle:null},2,[100,100]),null)
  assert.equal(findingRect({...finding,rectangle:[-1,2,50,70]},2,[100,100]),null)
  assert.equal(findingRect({...finding,display:'unsupported'},2,[100,100]),null)
})

test('inventory search, policy and predicted status combine',()=>{
  const unit: Unit={id:'1',text:'Permit Notice',kind:'text',path:'body:1/p:1',headings:['Decisions'],
    diagnoses:[],policy:{policy:'required',confidence:'medium',origin:'inferred',evidence:[]},findings:{adaptive:finding}}
  assert.deepEqual(filterUnits([unit],'DECISIONS','uncertain','required'),[unit])
  assert.deepEqual(filterUnits([unit],'permit','verified','required'),[])
  assert.deepEqual(filterUnits([unit],'permit','uncertain','excluded'),[])
})

test('count proportions preserve unavailable denominators',()=>{
  assert.equal(countRate(200,201),'99.5%')
  assert.equal(countRate(0,0),'N/A')
  assert.equal(byteSize(2048),'2.0 KB')
})

test('omitted zero false positives in the frozen sparse counters produce 100 percent',()=>{
  assert.deepEqual(precisionCounts({tp:199}),[199,199])
  assert.deepEqual(precisionCounts({tp:200,fp:1}),[200,201])
  assert.equal(countRate(...precisionCounts({tp:204})),'100.0%')
})

test('comparison identifies restored, unwanted and impaired content from verifier and policy evidence',()=>{
  const verified={...finding,display:'verified' as const}
  const absent={...finding,rectangle:null,structural:{status:'absent'}}
  const unit:Unit={id:'article',text:'Public notice',kind:'text',path:'body:1/p:1',headings:[],diagnoses:[],
    policy:{policy:'required',confidence:'medium',origin:'inferred',evidence:[]},findings:{default:absent,adaptive:verified}}
  assert.equal(outcomeOf(unit,'adaptive'),'recovered')
  assert.equal(outcomeOf({...unit,policy:{...unit.policy,policy:'excluded'}},'adaptive'),'unwanted')
  assert.equal(outcomeOf({...unit,findings:{adaptive:{...finding,display:'missing'}}},'adaptive'),'impaired')
  assert.equal(outcomeOf({...unit,findings:{default:finding,adaptive:verified}},'adaptive'),'present')
  assert.equal(outcomeOf(unit,'blanket'),'uncertain')
})
