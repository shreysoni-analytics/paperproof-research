import {useEffect,useRef,useState} from 'react'
import {ArrowDownToLine,ArrowLeft,ArrowUpRight,FileSearch} from 'lucide-react'
import {api,post} from './api'
import {artifact,findingRect,outcomeOf,words} from './model'
import type {Arm,Report,Run,Unit} from './types'

type Decision='reviewed'|'dismissed'|'confirmed'
const PAGE_HELP='The marked region is where the verifier located evidence for this source item.'

function reason(unit:Unit,arm:Arm) {
  const result=unit.findings[arm]
  if(result?.structural.observed)return 'A different numeric value appeared in extracted PDF text.'
  if(result?.audit_status==='missing')return 'The verifier could not match the complete passage in the PDF. Inspect the pages before confirming a loss.'
  if(result?.audit_status==='impaired')return 'The available evidence indicates a problem with the rendered content or its function.'
  if(result?.audit_status==='present')return 'The verifier found supporting evidence for this source item in the PDF.'
  return result?.visual.reason||result?.functional.reason||'The available checks could not settle this item.'
}

function PageEvidence({report,unit,arm,page}:{report:Report;unit?:Unit;arm:Arm;page:number}) {
  const size=report.outputs[arm]?.page_sizes[page-1]
  if(!size)return null
  const rectangle=unit&&findingRect(unit.findings[arm],page,size)
  return <figure className="review-paper">
    <div style={{aspectRatio:size.join(' / ')}}>
      <img loading={unit?'eager':'lazy'} src={'/api/jobs/'+report.job+'/pages/'+arm+'/'+page} alt={'Rendered PDF page '+page}/>
      {rectangle&&<span className="review-marker" style={rectangle} aria-label="Located PDF evidence"/>}
    </div>
    <figcaption>Page {page}{rectangle?' · '+PAGE_HELP:''}</figcaption>
  </figure>
}

function ReviewResult({report,name}:{report:Report;name:string}) {
  const [selected,setSelected]=useState<string>()
  const [page,setPage]=useState(1)
  const [marks,setMarks]=useState<Record<string,Decision>>({})
  const [saving,setSaving]=useState(false)
  const [failure,setFailure]=useState('')
  const evidence=useRef<HTMLElement>(null)
  const candidate=report.candidate_audit
  const audit=report.audit
  const review=report.section_review??candidate?.section_review
  const arm:Arm=candidate?'adaptive':'default'
  const units=new Map(report.units.map(unit=>[unit.id,unit]))
  const item=selected?units.get(selected):undefined
  const flagged=review?.sections.filter(section=>section.issues.length||section.rows.length)??[]
  const active=flagged.filter(section=>marks[section.id]!=='dismissed')
  const archived=flagged.filter(section=>marks[section.id]==='dismissed')
  const result=item?.findings[arm]
  const resultPage=result?.page
  const matchedRegion=resultPage?findingRect(result,resultPage,report.outputs[arm]?.page_sizes[resultPage-1]):null
  const unresolved=review?.counts.unresolved??0
  const ready=audit?.verification_run??candidate?.verification_run??false
  const restoration=candidate?.changes.filter(group=>group.restored.length||group.regressed.length||
    group.excluded_visible.length||group.remaining.length||group.newly_verified.length)??[]

  useEffect(()=>{
    let active=true
    api<Record<string,Decision>>('/api/jobs/'+report.job+'/review-status').then(value=>{if(active)setMarks(value)})
      .catch(error=>{if(active)setFailure(error.message)})
    return()=>{active=false}
  },[report.job])
  async function mark(id:string,value?:Decision) {
    try {setMarks(await api('/api/jobs/'+report.job+'/review-status',post({section:id,decision:value??null})));setFailure('')}
    catch(error){setFailure(error instanceof Error?error.message:'Unable to save this decision.')}
  }
  function select(id:string) {
    setSelected(id)
    requestAnimationFrame(()=>{evidence.current?.focus();evidence.current?.scrollIntoView({block:'nearest',behavior:'smooth'})})
  }
  function unitList(ids:string[]) {
    return <ul className="review-units">{[...new Set(ids)].map(id=>{
      const unit=units.get(id)
      if(!unit)return null
      const outcome=outcomeOf(unit,arm)
      return <li key={id}><button onClick={()=>select(id)}>
        <span>{unit.text}</span><small>{outcome==='missing'?'Text unmatched':words(outcome)}</small>
      </button></li>
    })}</ul>
  }
  function sectionCard(section:typeof flagged[number],open=false) {
    return <details className="review-section" key={section.id} open={open||undefined}>
      <summary><span>{section.title}</span><small>{marks[section.id]?words(marks[section.id]):
        `${section.issues.length} item warnings${section.rows.length?' · table evidence':''}`}</small></summary>
      <p>Review the source passage and any matching PDF evidence before using this document.</p>
      {unitList(section.issues)}
      {section.rows.map(row=><div key={row.id}><h3>Possible missing table row</h3>{unitList(row.units)}</div>)}
      <div className="review-actions">
        <button onClick={()=>mark(section.id,'reviewed')}>Mark reviewed</button>
        <button onClick={()=>mark(section.id,'confirmed')}>Confirm loss after review</button>
        <button onClick={()=>mark(section.id,marks[section.id]==='dismissed'?undefined:'dismissed')}>
          {marks[section.id]==='dismissed'?'Restore finding':'Dismiss'}
        </button>
      </div>
    </details>
  }
  async function regenerate() {
    setSaving(true);setFailure('')
    try {
      const run=await api<Run>('/api/jobs/'+report.job+'/candidate',{method:'POST'})
      location.hash='review/'+run.id
    } catch(error){setFailure(error instanceof Error?error.message:'Unable to start regeneration.')}
    finally {setSaving(false)}
  }
  return <main className="document-review">
    <header className="review-heading">
      <a href={candidate?'#review/'+candidate.parent:'#workspace'}><ArrowLeft size={14}/> {candidate?'Original audit':'Workspace'}</a>
      <p className="review-label">PaperProof Review · {candidate?'Separate PDF re-audit':report.managed_export?'Audited browser export':'Existing PDF audit'}</p>
      <h1>{audit?.match.source_title||candidate?.match.source_title||name}</h1>
      <p className="review-lead">{!ready?'Content comparison could not be completed.':flagged.length?
        `${flagged.length} ${flagged.length===1?'section needs':'sections need'} review for possible loss or impairment.`:
        'No required sections were flagged for possible loss in this audit.'}</p>
      {!!unresolved&&<p className="review-warning">{unresolved} {unresolved===1?'item remains':'items remain'} unresolved. Read their evidence before relying on this document.</p>}
      {audit?.match.status==='uncertain'&&<p className="review-warning">{audit.match.summary}</p>}
      {candidate&&!candidate.compared&&<p className="review-warning">{candidate.match.summary}</p>}
      {failure&&<p className="review-warning" role="alert">{failure}</p>}
      <div className="review-actions">
        {report.outputs[arm]&&<a className="review-main-action" href={artifact(report.job,arm+'.pdf')}><ArrowDownToLine size={16}/>
          Download {candidate?'regenerated PDF':report.managed_export?'audited PDF':'original PDF'}</a>}
        <a href={artifact(report.job,'report.md')}>Integrity report <ArrowDownToLine size={15}/></a>
        <a href={artifact(report.job,'report.json')}>JSON report <ArrowDownToLine size={15}/></a>
      </div>
    </header>

    {!ready&&<p className="review-callout">{audit?.match.summary||candidate?.match.summary||'Use the workspace to open or rerun this report.'}</p>}
    <div className="review-columns">
      <div>
        {!!active.length&&<section className="review-group"><h2>Sections to review</h2>
          {active.map((section,i)=>sectionCard(section,i===0))}</section>}
        {!!archived.length&&<details className="review-group"><summary>Dismissed findings ({archived.length})</summary>
          {archived.map(section=>sectionCard(section))}</details>}
        {candidate&&<section className="review-group"><h2>What changed</h2>
          <p>A new document was generated from the approved snapshot and audited again.</p>
          {restoration.map(group=><details className="review-section" key={group.id}>
            <summary>{group.title}<small>{group.restored.length} restored, {group.remaining.length} still flagged</small></summary>
            {!!group.restored.length&&<><h3>Restored passages</h3>{unitList(group.restored)}</>}
            {!!group.remaining.length&&<><h3>Remaining issues</h3>{unitList(group.remaining)}</>}
            {!!group.regressed.length&&<><h3>Previously verified items that need review</h3>{unitList(group.regressed)}</>}
            {!!group.excluded_visible.length&&<><h3>Unwanted restored content</h3>{unitList(group.excluded_visible)}</>}
            {!!group.newly_verified.length&&<><h3>Newly verified items</h3>{unitList(group.newly_verified)}</>}
          </details>)}
          {candidate.possible_additions&&<details className="review-section">
            <summary>Text blocks flagged as possible additions ({candidate.possible_additions.total})</summary>
            <p>{candidate.possible_additions.limitations}</p>
            {candidate.possible_additions.examples.map((block,index)=><blockquote key={index}><small>Page {block.page}</small><p>{block.text}</p></blockquote>)}
          </details>}
        </section>}
        {!!review&&<section className="review-group"><h2>What still needs a decision</h2>
          {!!unresolved&&<details className="review-section"><summary>Unresolved or unsupported ({unresolved})</summary>
            <p>Repeated content, extraction, link function and table relationships can prevent verification.</p>
            {unitList(report.units.filter(unit=>['uncertain','unsupported'].includes(outcomeOf(unit,arm))).map(unit=>unit.id))}
          </details>}
          {!!review.interface.length&&<details className="review-section"><summary>Browser interface evidence ({review.interface.length})</summary>{unitList(review.interface)}</details>}
          {!!review.omissions.length&&<details className="review-section"><summary>Marked for omission ({review.omissions.length})</summary>{unitList(review.omissions)}</details>}
          {!!review.exclusion_conflicts?.length&&<details className="review-section"><summary>Visible despite an explicit exclusion</summary>{unitList(review.exclusion_conflicts)}</details>}
          <details className="review-section"><summary>Technical audit counts</summary>
            <p>{review.counts.source_items} source items · {review.counts.required_issues} required unmatched or impaired · {review.counts.unresolved} unresolved</p>
          </details>
        </section>}
      </div>
      <section ref={evidence} tabIndex={-1} className="review-evidence" aria-label="Selected evidence">
        <h2><FileSearch size={18}/> Source and PDF evidence</h2>
        {item?<><p className="review-label">{words(item.kind)} · {words(item.audit_policy??item.policy.policy)}</p>
          <blockquote>{item.text}</blockquote><p>{reason(item,arm)}</p>
          {result?.structural.observed&&<p className="review-warning">Observed PDF text · {result.structural.observed}</p>}
          {matchedRegion&&resultPage?<PageEvidence report={report} unit={item} arm={arm} page={resultPage}/>:
            <p>The audit found no reliable page region for this passage. Open full PDF inspection to review the pages.</p>}
        </>:<p>Choose a source passage to inspect its matching evidence.</p>}
        {audit?.match.status==='matched'&&ready&&<div className="review-recover">
          <h3>Generate a separate PDF</h3>
          <p>Reprint the approved source with optional recovery and audit the resulting PDF. The original remains available.</p>
          <button className="review-main-action" disabled={saving} onClick={()=>void regenerate()}>Generate and re-audit <ArrowUpRight size={15}/></button>
        </div>}
      </section>
    </div>
    {!!report.outputs[arm]&&<details className="review-group full-inspection">
      <summary>Full PDF inspection</summary>
      <div className="review-actions">
        <button disabled={page===1} onClick={()=>setPage(page-1)}>Previous</button>
        <span>Page {page} of {report.outputs[arm]!.pages}</span>
        <button disabled={page===report.outputs[arm]!.pages} onClick={()=>setPage(page+1)}>Next</button>
      </div>
      <PageEvidence report={report} arm={arm} page={page}/>
    </details>}
  </main>
}

export function DocumentReview({job}:{job:string}) {
  const [state,setState]=useState<Run>()
  const [report,setReport]=useState<Report>()
  const [error,setError]=useState('')
  useEffect(()=>{
    let disposed=false
    let timer:number
    const update=async()=>{
      try {
        const state=await api<Run>('/api/jobs/'+job)
        if(disposed)return
        setState(state)
        if(state.state==='completed') {
          const result=await api<Report>('/api/jobs/'+job+'/report')
          if(!disposed)setReport(result)
        } else if(state.state!=='failed')timer=window.setTimeout(update,1100)
      } catch(error){if(!disposed)setError(error instanceof Error?error.message:'Local review could not be loaded.')}
    }
    void update()
    return()=>{disposed=true;window.clearTimeout(timer)}
  },[job])
  if(report)return <ReviewResult report={report} name={state?.title||'Document'}/>
  return <main className="document-review"><header className="review-heading"><a href="#workspace"><ArrowLeft size={14}/> Workspace</a>
    <p className="review-label">PaperProof Review</p><h1>{state?.title||'Opening local review'}</h1>
    <p className="review-lead">{error||state?.error||state?.events.at(-1)?.name||'Connecting to the local application…'}</p>
    {error&&<button className="review-main-action" onClick={()=>location.reload()}>Retry local connection</button>}
  </header></main>
}
