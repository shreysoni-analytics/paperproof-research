import {ArrowLeft,ArrowUpRight,Check,Filter,PanelRightClose,Search} from 'lucide-react'
import {useMemo,useState} from 'react'
import type {Arm,Policy,Report,ScopeGroup,Unit} from './types'
import {armName,byteSize,outcomeOf,OUTCOMES,POLICIES,priorityFinding,SCOPE_NAMES,words,type Outcome} from './model'
import {SectionFindings} from './SectionFindings'

type Override = 'required'|'excluded'
type Overrides = Record<string,Override>

export function OutcomeText({outcome,audit=false}:{outcome:Outcome;audit?:boolean}) {
  return <span className={'outcome '+outcome}><i/>{audit&&outcome==='missing'?'Text unmatched':OUTCOMES[outcome]}</span>
}

const CAUSES:Record<string,string>={
  collapsed_ancestor:'The source placed this content inside a closed section.',
  print_hidden:'Print styles may have hidden this part of the page.',
  overflow_clip:'The content may be clipped by a constrained container.',
  clipping:'The content may be clipped by a constrained container.',
  occlusion:'Another element overlapped the content in the page evidence.',
  low_contrast:'Text and background colors may have made content hard to see.',
  annotation:'The export’s link annotation did not pass verification.',
  unresolved:'The evidence did not identify a reliable cause.',
}
const ACTIONS:Record<string,string>={
  expand:'Opened the affected section before exporting.',
  unhide:'Made the affected content visible before exporting.',
  reveal:'Revealed the affected content before exporting.',
  unclip:'Removed the local clipping constraint before exporting.',
  contrast:'Adjusted the local text contrast before exporting.',
}

function UnitEvidence({report,unit,arm,change,onChange,onShow}:{
  report:Report;unit:Unit;arm:Arm;change:Override|undefined;
  onChange:(value:Override|'')=>void;onShow:()=>void
}) {
  const before=outcomeOf(unit,'default')
  const after=outcomeOf(unit,arm)
  const policy=unit.audit_policy??unit.policy.policy
  const candidate=report.recovery.attempts.find(row=>row.candidate===report.recovery.selected_candidate)
  const reason=unit.diagnoses.find(item=>item.action&&candidate?.applied?.some(action=>
    action.applied&&action.path===item.action?.path&&action.op===item.action?.op))??
    unit.diagnoses.find(row=>row.confidence==='high')??unit.diagnoses[0]
  const applied=arm==='adaptive'&&reason?.action&&candidate?.applied?.some(action=>
    action.applied&&action.path===reason.action?.path&&action.op===reason.action?.op)?reason.action:null
  const explanations:Record<Outcome,string>={
    recovered:'This item was not verified in the default PDF. The selected output contains verifiable evidence for it.',
    missing:(report.audit||report.candidate_audit)?'A complete text match could not be found in this PDF. Inspect the pages before confirming a loss.':'The available PDF evidence indicates this content is missing.',
    impaired:'Some content was located, but visibility or functionality could not be verified.',
    unwanted:'The selected export surfaced an item marked excluded.',
    uncertain:'The available checks could not confirm this content.',
    unsupported:'This content needs review beyond the checks the engine supports.',
    present:'The available checks verified this content in the selected export.',
  }
  return <div className="evidence-content">
    <p className="inspector-label">{words(unit.kind)}{unit.headings.length?' · '+unit.headings.at(-1):''}</p>
    <h3>{unit.text}</h3>
    {report.audit||report.candidate_audit?<div className="single-verdict"><small>{report.audit?'Uploaded PDF':'Re-audited PDF'}</small><OutcomeText outcome={after} audit/></div>:<div className="before-after">
      <div><small>Default</small><OutcomeText outcome={before}/></div>
      <ArrowUpRight size={14}/>
      <div><small>{arm==='adaptive'?'Adaptive':'Blanket'}</small><OutcomeText outcome={after}/></div>
    </div>}
    {unit.scope&&<p className="scope-evidence"><strong>{SCOPE_NAMES[unit.scope.group]}</strong> · {unit.scope.reason}
      {unit.scope.print_visible===false&&unit.scope.screen_visible===true?' Hidden in print CSS.':''}</p>}
    <div className="explanation">
      <h4>What happened</h4><p>{explanations[after]}</p>
      {unit.findings[arm]?.structural.observed&&<p>Different value in the PDF text: {unit.findings[arm]?.structural.observed}</p>}
      {reason&&<p>{CAUSES[reason.cause]??'The inspection recorded potential evidence of '+words(reason.cause).toLowerCase()+'.'}</p>}
      <h4>Why it matters</h4><p>{policy==='required'?'This item is marked as content the export should preserve.':
        policy==='excluded'?'This item is marked to stay out of the export.':
        policy==='optional'?'The export policy permits this item but does not require it.':
        'The export policy could not determine whether this item should be included.'}</p>
      {!report.audit&&<><h4>What changed</h4><p>{applied?ACTIONS[applied.op]??'The selected candidate applied a local change to this region.':
        arm==='blanket'?'This comparison uses whole-page recovery.':
        report.recovery.fallback?'Adaptive recovery retained the default PDF.':
        'The report does not attribute a selected intervention to this item.'}</p></>}
      <p className="muted">Verification reflects the available evidence. Review the source and output when the outcome is uncertain.</p>
    </div>
    <button className="plain-action" onClick={onShow}>Show in comparison <ArrowUpRight size={14}/></button>
    {!report.candidate_audit&&<label className="policy-edit"><span>Export policy <small>{unit.policy.origin==='user'?'User override':'Inferred · '+unit.policy.confidence+' confidence'}</small></span>
      <select aria-label={'Override policy for '+unit.text.slice(0,70)} value={change??''} onChange={e=>onChange(e.target.value as Override|'')}>
        <option value="">{words(policy)}</option><option value="required">Require</option><option value="excluded">Exclude</option>
      </select>
    </label>}
    {unit.scope?.interface&&<p className="muted">Source interface classification · {words(unit.scope.interface)}</p>}
    <details className="inspector-details">
      <summary>Technical evidence</summary>
      <code>{unit.path}</code>
      <p>Engine policy {words(unit.policy.policy)} · {unit.policy.evidence.join(' · ')}</p>
      {unit.diagnoses.map((item,i)=><p key={i}><b>{words(item.cause)}</b> · {item.evidence}</p>)}
      {[...new Set<Arm>(['default',arm])].map(item=><div key={item} className="technical-checks">
        <strong>{armName(report,item)}</strong>
        {(['structural','visual','functional'] as const).map(key=>{
          const result=unit.findings[item]?.[key]
          return <p key={key}>{words(key)} · {result?words(result.status):'Unavailable'}{result?.reason&&<small>{result.reason}</small>}</p>
        })}
      </div>)}
    </details>
  </div>
}

export function Inspector({report,selected,arm,onSelect,busy,guided,collapse,hidden}:{
  report:Report;selected?:Unit;arm:Arm;onSelect:(id:string)=>void;busy:boolean;
  guided:(rules:Overrides)=>void;collapse:()=>void;hidden:boolean
}) {
  const hasSections=!!(report.section_review||report.candidate_audit)
  const [view,setView]=useState<'sections'|'list'|'evidence'|'run'>(hasSections?'sections':'list')
  const [back,setBack]=useState<'sections'|'list'>(hasSections?'sections':'list')
  const [search,setSearch]=useState('')
  const [filter,setFilter]=useState<Outcome|'all'>('all')
  const [policy,setPolicy]=useState<Policy|'all'>('all')
  const [scope,setScope]=useState<ScopeGroup|'all'>('all')
  const [priority,setPriority]=useState(false)
  const [changes,setChanges]=useState<Overrides>({})
  const [bulk,setBulk]=useState(false)
  const [checked,setChecked]=useState<string[]>([])
  const [limit,setLimit]=useState(35)
  const hasScope=report.units.some(unit=>unit.scope)
  const scopeCounts=report.units.reduce<Partial<Record<ScopeGroup,number>>>((groups,unit)=>{
    const group=unit.scope?.group
    if(group)groups[group]=(groups[group]??0)+1
    return groups
  },{})
  const visible=useMemo(()=>{
    const query=search.trim().toLowerCase()
    return report.units.filter(u=>(filter==='all'||outcomeOf(u,arm)===filter)&&
      (scope==='all'||u.scope?.group===scope)&&(!priority||priorityFinding(u,arm))&&
      (policy==='all'||(u.audit_policy??u.policy.policy)===policy)&&(!query||[u.text,u.path,...u.headings].some(text=>text.toLowerCase().includes(query))))
  },[search,filter,policy,scope,priority,arm,report.units])
  const picked=checked.filter(id=>visible.some(unit=>unit.id===id))
  const toggled=Object.keys(changes).length
  return <aside className="inspector" aria-label="Findings inspector" hidden={hidden}>
    <div className="rail-heading"><h2>Inspector</h2>
      <button className="icon-btn" aria-label="Hide inspector" title="Hide inspector" onClick={collapse}><PanelRightClose size={16}/></button>
    </div>
    <div className="inspector-tabs" aria-label="Inspector sections">
      {hasSections&&<button aria-pressed={view==='sections'} onClick={()=>setView('sections')}>Sections</button>}
      <button aria-pressed={view==='list'} onClick={()=>setView('list')}>{hasSections?'All items':'Findings'}</button>
      <button aria-pressed={view==='evidence'} disabled={!selected} onClick={()=>setView('evidence')}>Evidence</button>
      <button aria-pressed={view==='run'} onClick={()=>setView('run')}>Run details</button>
    </div>
    <div className={'inspector-scroll '+view} tabIndex={0} aria-label={view==='list'?'Scrollable findings':undefined}>
    {view==='sections'&&<SectionFindings report={report} arm={arm} onUnit={id=>{
      if(!id){setView('list');return}
      onSelect(id);setBack('sections');setView('evidence')
    }}/>}
    {view==='list'&&<>
      <div className="findings-filters">
        <label className="search-field"><Search size={15}/><input aria-label="Search source content" placeholder="Search content" value={search} onChange={e=>{setSearch(e.target.value);setLimit(35)}}/></label>
        <div className="filter-grid">
          <select aria-label="Filter verification status" value={filter} onChange={e=>{setFilter(e.target.value as Outcome|'all');setLimit(35)}}>
            <option value="all">Any finding</option>{Object.entries(OUTCOMES).map(([key,name])=><option key={key} value={key}>{report.audit&&key==='missing'?'Text unmatched':name}</option>)}
          </select>
          <select aria-label="Filter export policy" value={policy} onChange={e=>{setPolicy(e.target.value as Policy|'all');setLimit(35)}}>
            <option value="all">Any policy</option>{POLICIES.map(item=><option key={item} value={item}>{words(item)}</option>)}
          </select>
        </div>
        {hasScope&&<div className="scope-tools">
          <select aria-label="Filter source scope" value={scope} onChange={e=>{setScope(e.target.value as ScopeGroup|'all');setLimit(35)}}>
            <option value="all">Any source scope</option>{Object.entries(SCOPE_NAMES).map(([value,name])=><option key={value} value={value}>{name} ({scopeCounts[value as ScopeGroup]??0})</option>)}
          </select>
          <button className="text-button" aria-pressed={priority} onClick={()=>{setPriority(!priority);setLimit(35)}}>{priority?'Show all priorities':'Review visible issues'}</button>
        </div>}
        <div className="list-caption"><span>{visible.length} of {report.units.length} source items</span>
          {!report.candidate_audit&&<button className="text-button" aria-pressed={bulk} onClick={()=>{setBulk(!bulk);setChecked([])}}>{bulk?'Done':'Select items'}</button>}</div>
        {bulk&&<div className="bulk-tools">
          <label><input type="checkbox" checked={!!visible.length&&picked.length===visible.length}
            onChange={e=>setChecked(e.target.checked?visible.map(u=>u.id):[])}/> All filtered</label>
          <select aria-label="Apply policy to selected items" value="" disabled={!picked.length} onChange={e=>{
            const rule=e.target.value as Override
            setChanges(old=>({...old,...Object.fromEntries(picked.map(id=>[id,rule]))}))
            setBulk(false);setChecked([])
          }}><option value="" disabled>Set policy ({picked.length})</option><option value="required">Require selected</option><option value="excluded">Exclude selected</option></select>
        </div>}
      </div>
      <div className="finding-list">
        {visible.slice(0,limit).map(unit=><div className={'finding-row '+(unit.id===selected?.id?'selected':'')} key={unit.id}>
          {bulk&&<input type="checkbox" aria-label={'Select '+unit.text.slice(0,70)} checked={checked.includes(unit.id)} onChange={e=>setChecked(ids=>
            e.target.checked?[...ids,unit.id]:ids.filter(id=>id!==unit.id))}/>}
          <button onClick={()=>{onSelect(unit.id);setBack('list');setView('evidence')}} aria-current={unit.id===selected?.id?true:undefined}>
            <strong>{unit.text}</strong>
            <span className="finding-meta"><OutcomeText outcome={outcomeOf(unit,arm)} audit={Boolean(report.audit||report.candidate_audit)}/><span>{changes[unit.id]?words(changes[unit.id])+' · draft':words(unit.audit_policy??unit.policy.policy)}</span></span>
            {unit.scope&&<small className="finding-scope">{SCOPE_NAMES[unit.scope.group]}{unit.scope.screen_visible&&unit.scope.print_visible===false?' · Hidden in print':''}</small>}
          </button>
        </div>)}
        {!visible.length&&<p className="rail-empty"><Filter size={16}/> No source items match.</p>}
      </div>
      {visible.length>limit&&<button className="more-button" onClick={()=>setLimit(limit+35)}>Show {Math.min(visible.length-limit,35)} more</button>}
    </>}
    {view==='evidence'&&selected&&<>
      <button className="plain-action evidence-back" onClick={()=>setView(back)}><ArrowLeft size={14}/> Back to {back==='sections'?'sections':'findings'}</button>
      <UnitEvidence report={report} unit={selected} arm={arm} change={changes[selected.id]} onShow={()=>onSelect(selected.id)}
        onChange={value=>setChanges(prior=>{const next={...prior};if(value)next[selected.id]=value;else delete next[selected.id];return next})}/>
    </>}
    {view==='run'&&<div className="run-details">
      <h3>Export details</h3>
      <dl>{Object.entries(report.outputs).map(([item,output])=><div key={item}><dt>{armName(report,item as Arm)}</dt><dd>{output.pages} {output.pages===1?'page':'pages'} · {byteSize(output.bytes)} · {output.seconds.toFixed(2)} s {item==='adaptive'?'search':''}</dd></div>)}
      <div><dt>Elapsed time</dt><dd>{report.seconds.toFixed(2)} s</dd></div>
      {report.browser_version&&<div><dt>Runtime</dt><dd>Chrome {report.browser_version}</dd></div>}</dl>
      <h3>Original engine counts</h3>
      <dl>{Object.entries(report.outputs).map(([item,output])=><div key={item}><dt>{armName(report,item as Arm)}</dt><dd>
        {Object.entries(output.findings).map(([status,count])=>`${words(status)} ${count}`).join(' · ')||'Verification unavailable'}</dd></div>)}</dl>
      {hasScope&&<><h3>Source scope</h3><dl>{Object.entries(SCOPE_NAMES).map(([value,name])=>
        <div key={value}><dt>{name}</dt><dd>{scopeCounts[value as ScopeGroup]??0}</dd></div>)}</dl></>}
      {report.audit?<>
        <h3>Uploaded original</h3><p>{report.audit.pdf_name}</p><p>Verification keeps this file unchanged.</p>
      </>:<><h3>Recovery decisions</h3>
      <p>{report.recovery.fallback?'Adaptive recovery retained the default PDF.':`Adaptive recovery selected candidate ${report.recovery.selected_candidate}.`}
        {' '}{report.recovery.candidate_exports} candidate exports.</p>
      {report.recovery.attempts.map(row=><details className="inspector-details" key={row.candidate}>
        <summary>Candidate {row.candidate} · {row.candidate===report.recovery.selected_candidate?'Selected':row.accepted?'Eligible':'Rejected'}</summary>
        {row.actions.map((action,i)=><p key={i}>{words(action.op)} <code>{action.path}</code></p>)}
        {row.score!==undefined&&<p>Objective {row.score} · {row.required_gains?.length??0} estimated required gains · {row.seconds.toFixed(2)} s</p>}
        {row.rejections?.map((rule,i)=><p key={i}>{words(rule.reason)} {rule.id&&<code>{rule.id}</code>}</p>)}
        {row.error&&<p>{row.error}</p>}
      </details>)}
      </>}
      <h3>Source notes</h3>
      {report.source.notes.map(note=><p key={note}>{note}</p>)}
      {report.guided&&<p>User-guided recovery was not evaluated in the frozen exploratory pilot.</p>}
    </div>}
    </div>
    {!!toggled&&!report.candidate_audit&&<div className="policy-submit">
      <p><Check size={14}/> {toggled} pending policy {toggled===1?'change':'changes'}</p>
      <small>Runs a separate export with your choices. The previous run stays in your history.</small>
      <div><button className="text-button" onClick={()=>setChanges({})}>Clear</button>
        <button className="primary" disabled={busy} onClick={()=>guided(changes)}>Run guided policy</button></div>
    </div>}
  </aside>
}
