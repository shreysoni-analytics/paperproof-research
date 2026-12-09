import {ArrowDownToLine,ArrowRight,ChevronDown,CircleAlert,FileText,FolderOpen,Globe,PanelLeft,PanelLeftClose,PanelRight,Plus,Upload,X} from 'lucide-react'
import {useEffect,useState} from 'react'
import type {CaptureQuality,Demo,Report,Run} from './types'
import {api,post} from './api'
import {artifact,summarize,words} from './model'
import {Viewer} from './Viewer'
import {Inspector} from './Inspector'
import {AuditForm,ChromeCapture,WorkflowPicker,type Workflow} from './WorkflowInputs'

type Submit=(url:string,options:RequestInit)=>void
const MODES:Record<string,string>={demo:'Live demo',url:'Public webpage',html:'HTML upload',snapshot:'Saved snapshot',audit:'Existing PDF audit',candidate:'New PDF from source'}

function Intake({demos,items,run,select,submit,busy,hide,start,hidden}:{demos:Demo[];items:Run[];run?:Run;select:(id:string)=>void;
  submit:Submit;busy:boolean;hide:()=>void;start:number;hidden:boolean}) {
  const [mode,setMode]=useState<'demo'|'upload'|'url'>(start?'upload':'demo')
  const [workflow,setWorkflow]=useState<Workflow>('generate')
  const [file,setFile]=useState<File|null>(null)
  const [url,setUrl]=useState('')
  const [open,setOpen]=useState(true)
  useEffect(()=>{if(start){setOpen(true);setMode('upload');setWorkflow('generate')}},[start])
  return <aside className="project-rail" aria-label="Sources and projects" hidden={hidden}>
    <div className="rail-heading"><h2>Project</h2><button className="icon-btn" aria-label="Hide sources" title="Hide sources" onClick={hide}><PanelLeftClose size={16}/></button></div>
    <div className="project-scroll">
      <button className="rail-disclosure" aria-expanded={open} onClick={()=>setOpen(!open)}>
        <Plus size={16}/> Add a source <ChevronDown size={14}/>
      </button>
      {open&&<div className="source-controls">
        <WorkflowPicker current={workflow} onChange={setWorkflow}/>
        {workflow==='audit'&&<AuditForm submit={submit} busy={busy}/>}
        {workflow==='capture'&&<ChromeCapture onImport={()=>setWorkflow('audit')}
          onGenerate={()=>{setMode('upload');setWorkflow('generate')}}/>}
        {workflow==='generate'&&<>
        <div className="segmented source-tabs" aria-label="Source mode">
          <button aria-pressed={mode==='demo'} onClick={()=>setMode('demo')}>Demos</button>
          <button aria-pressed={mode==='upload'} onClick={()=>setMode('upload')}>Upload</button>
          <button aria-pressed={mode==='url'} onClick={()=>setMode('url')}>URL</button>
        </div>
        {mode==='demo'&&<div className="rail-demos">
          {demos.map(demo=><button key={demo.id} disabled={busy} aria-label={'Run '+demo.title}
            onClick={()=>submit('/api/jobs/demo/'+demo.id,{method:'POST'})}><span>{demo.label}</span><ArrowRight size={14}/></button>)}
          <a href="#demos">View archived cases <ArrowRight size={13}/></a>
        </div>}
        {mode==='upload'&&<form className="source-form" onSubmit={event=>{
          event.preventDefault()
          if(file)submit('/api/jobs/file?name='+encodeURIComponent(file.name),{method:'POST',body:file})
        }}>
          <label className="file-drop" htmlFor="source-file"><Upload size={16}/><strong>{file?.name??'Choose a local file'}</strong><small>HTML or webpage ZIP · 12 MB</small>
            <input id="source-file" type="file" accept=".html,.htm,.zip" onChange={event=>setFile(event.currentTarget.files?.[0]??null)}/>
          </label>
          <button className="primary" disabled={!file||busy}>Analyze file <ArrowRight size={14}/></button>
        </form>}
        {mode==='url'&&<form className="source-form" onSubmit={event=>{event.preventDefault();submit('/api/jobs/url',post({url:url.trim()}))}}>
          <label htmlFor="source-url">Public HTTPS address</label><input id="source-url" type="url" placeholder="https://example.org" value={url} required onChange={event=>setUrl(event.target.value)}/>
          <small>Captures a saved view for offline inspection.</small>
          <button className="primary" disabled={!url.trim()||busy}>Analyze URL <ArrowRight size={14}/></button>
        </form>}
        </>}
      </div>}
      <div className="project-history">
        <h3>Recent runs <span>{items.length}</span></h3>
        {items.length===0&&<p>Run an analysis to start your history.</p>}
        <div>{items.map(item=><button key={item.id} className={run?.id===item.id?'current':''}
          aria-current={run?.id===item.id?true:undefined} onClick={()=>select(item.id)}>
          {item.mode==='url'?<Globe size={15}/>:<FileText size={15}/>}
          <span><strong>{item.title}</strong><small>{item.guided?'User-guided run':MODES[item.mode]??words(item.mode)}</small></span>
          <i className={item.mode==='audit'&&item.state==='completed'?'audit-ready':item.state}
            title={item.mode==='audit'&&item.state==='completed'?'Audit report available':words(item.state)}
            aria-label={item.mode==='audit'&&item.state==='completed'?'Audit report available':words(item.state)}/>
        </button>)}</div>
      </div>
    </div>
  </aside>
}

function CaptureNotice({quality,completed,onReview,onUpload}:{quality:CaptureQuality;completed:boolean;onReview:()=>void;onUpload:()=>void}) {
  return <section className="capture-notice" aria-label="Capture quality warning">
    <CircleAlert size={19}/>
    <div><strong>{completed?'Export completed, but the captured page may not represent the intended webpage.':quality.headline}</strong>
      <ul>{quality.signals.slice(0,2).map(signal=><li key={signal.kind}>{signal.message}</li>)}</ul>
      {quality.signals.length>2&&<details><summary>All capture signals</summary><ul>
        {quality.signals.slice(2).map(signal=><li key={signal.kind}>{signal.message}</li>)}</ul></details>}
      <div><button className="text-button" onClick={onReview}>Review captured source</button><button className="text-button" onClick={onUpload}>Upload HTML or ZIP</button></div>
    </div>
  </section>
}

function ProgressView({run,unavailable,retry,showIntake}:{run?:Run;unavailable?:string;retry:()=>void;showIntake:()=>void}) {
  return <section className="work-placeholder">
    <div className="progress-content">
      {!run?<><FolderOpen size={30}/><h2>Start an analysis</h2><p>Open a webpage snapshot, paste a public URL, or run a demonstration.</p>
        <button className="plain-action" onClick={showIntake}>Choose a source <ArrowRight size={15}/></button></>:
      <>
        <FileText size={28}/><h2>{run.state==='failed'?'Analysis stopped':unavailable?'Report unavailable':run.state==='completed'?'Loading report':'Preparing comparison'}</h2>
        {run.error&&<p className="error-text" role="alert">{run.error}</p>}
        {unavailable&&<><p role="alert">{unavailable}</p><button className="outline-button" onClick={retry}>Retry loading report</button></>}
        {!unavailable&&<ol aria-label="Processing progress" aria-live="polite">{run.events.map((event,i)=>
          <li className={i===run.events.length-1?'latest':''} key={i}><span>{event.name}</span>{event.detail&&<small>{event.detail}</small>}</li>)}</ol>}
      </>}
    </div>
  </section>
}

type WorkspaceProps={history:Run[];demos:Demo[];active:string|null;select:(id:string)=>void;create:Submit;
  busy:boolean;error:string;dismissError:()=>void;newSource:number}

export function Workspace({history,demos,active,select,create,busy,error,dismissError,newSource}:WorkspaceProps) {
  const large=()=>window.innerWidth>1050
  const [left,setLeft]=useState(large)
  const [right,setRight]=useState(large)
  const [focus,setFocus]=useState(false)
  const [sourceRequest,setSourceRequest]=useState(newSource)
  const [report,setReport]=useState<Report|null>(null)
  const [loadError,setLoadError]=useState<{id:string;message:string}>()
  const [attempt,setAttempt]=useState(0)
  const [download,setDownload]=useState('')
  const run=history.find(item=>item.id===active)
  const current=report?.job===run?.id?report:null

  useEffect(()=>{
    if(newSource){setSourceRequest(newSource);setLeft(true);setFocus(false)}
  },[newSource])
  useEffect(()=>{
    const narrow=window.matchMedia('(max-width: 789px)')
    function adapt(event:MediaQueryListEvent){if(event.matches){setLeft(false);setRight(false)}}
    narrow.addEventListener('change',adapt)
    return()=>narrow.removeEventListener('change',adapt)
  },[])
  useEffect(()=>{
    let ignore=false
    if(run?.state==='completed') api<Report>('/api/jobs/'+run.id+'/report').then(data=>{
      if(!ignore){setReport(data);setLoadError(undefined)}
    }).catch(failure=>{if(!ignore)setLoadError({id:run.id,message:failure.message})})
    return()=>{ignore=true}
  },[run?.id,run?.state,attempt])
  useEffect(()=>{
    if(!download)return
    const end=window.setTimeout(()=>setDownload(''),3200)
    return()=>clearTimeout(end)
  },[download])
  function jumpToPanel(name:string) {
    if(window.innerWidth<790) requestAnimationFrame(()=>document.querySelector(name)?.scrollIntoView({block:'start'}))
  }
  function upload(){setLeft(true);setFocus(false);setSourceRequest(n=>n+1);jumpToPanel('.project-rail')}
  function toggleRail(rail:'left'|'right') {
    setFocus(false)
    if(rail==='left'){if(!left)jumpToPanel('.project-rail');setLeft(!left)}
    else {if(!right)jumpToPanel('.inspector');setRight(!right)}
  }
  const showLeft=left&&!focus
  const showRight=right&&!focus
  const quality=current?.source.capture_quality??run?.capture_quality
  const failedPreview=run?.state==='failed'&&quality
  const unavailable=loadError?.id===run?.id?loadError?.message:undefined
  return <main className="workbench">
    <header className="work-header">
      <div className="work-ident"><button className="icon-btn" title="Toggle sources" aria-label="Toggle sources" aria-expanded={showLeft} onClick={()=>toggleRail('left')}><PanelLeft size={18}/></button>
        <div><p>Document integrity</p><h1>{run?.title??'Analysis workspace'}</h1></div>
      </div>
      <div className="work-actions">
        <span className="run-status" title={run?.mode==='audit'?'Audit execution status':'Export execution status'}><i
          data-state={run?.mode==='audit'&&run.state==='completed'?(current?.audit?.match.status==='mismatch'?'failed':'audit-ready'):run?.state}/>
          {run?.state==='completed'?(run.mode==='audit'?(current?.audit?.verification_run?'Audit report ready':'Review required'):'Export completed'):
            run?.state==='failed'?'Run stopped':run?.state==='running'?'Processing':run?.state==='queued'?'Queued':'Ready'}</span>
        {current&&<>
          {(current.audit||current.candidate_audit)&&<a className="outline-button report-link" href={'#review/'+current.job}
            aria-label="Open PaperProof Review"><FileText size={15}/> <span>Review</span></a>}
          <a className="outline-button report-link" aria-label="Download integrity report" href={artifact(current.job,'report.md')} onClick={()=>setDownload('Integrity report download requested.')}><ArrowDownToLine size={15}/> <span>Report</span></a>
          <a className="outline-button report-link" aria-label="Download JSON report" href={artifact(current.job,'report.json')} onClick={()=>setDownload('JSON report download requested.')}>JSON</a>
        </>}
        {current&&<button className="icon-btn" title="Toggle inspector" aria-label="Toggle inspector" aria-expanded={showRight} onClick={()=>toggleRail('right')}><PanelRight size={18}/></button>}
      </div>
    </header>
    <div className="work-deck" data-left={showLeft} data-right={showRight&&Boolean(current)}>
      <Intake demos={demos} items={history} run={run} select={select} submit={create} busy={busy} start={sourceRequest} hide={()=>setLeft(false)} hidden={!showLeft}/>
      {current?<ReadyWorkspace key={current.job} report={current} quality={quality} focus={focus} setFocus={setFocus}
        showRight={showRight} setRight={setRight} upload={upload} create={create} busy={busy} download={setDownload}
        error={error} dismiss={dismissError} mode={run?.mode} select={select}/>:<div className="work-center">
        {error&&<div className="work-alert" role="alert">{error}<button className="icon-btn" aria-label="Dismiss error" onClick={dismissError}><X size={16}/></button></div>}
        {run&&failedPreview&&<><CaptureNotice quality={quality} completed={false} onUpload={upload} onReview={()=>
          document.getElementById('failed-source')?.scrollIntoView({block:'nearest'})}/>
          <div className="capture-view"><img id="failed-source" alt="Offline source webpage preview" src={artifact(run.id,'source.png')}/></div></>}
        <ProgressView run={run} unavailable={unavailable} retry={()=>{setLoadError(undefined);setAttempt(n=>n+1)}} showIntake={()=>setLeft(true)}/>
      </div>}
    </div>
    {download&&<div className="download-toast" role="status">{download}</div>}
  </main>
}

function ReadyWorkspace({report,quality,focus,setFocus,showRight,setRight,upload,create,busy,download,error,dismiss,mode,select}:{
  report:Report;quality?:CaptureQuality;focus:boolean;setFocus:(value:boolean)=>void;showRight:boolean;setRight:(value:boolean)=>void;
  upload:()=>void;create:Submit;busy:boolean;download:(message:string)=>void;error:string;dismiss:()=>void;mode?:string;select:(job:string)=>void
}) {
  const [unitId,setUnit]=useState<string>()
  const [revision,setRevision]=useState(0)
  const [arm,setArm]=useState<'adaptive'|'blanket'>('adaptive')
  const audit=report.audit
  const candidate=report.candidate_audit
  const review=report.section_review??candidate?.section_review
  const flagged=review?.sections.filter(section=>section.issues.length||section.rows.length)??[]
  const restored=candidate?.changes.filter(section=>section.restored.length)??[]
  const [source,setSource]=useState(Boolean(audit)||(!candidate&&quality?.status==='review'))
  const [sourceReviewed,setSourceReviewed]=useState(Boolean(candidate))
  const analysisArm=audit?'default':arm
  const stats=summarize(report,analysisArm)
  const selected=report.units.find(unit=>unit.id===unitId)
  const reviewingCapture=(quality?.status==='review'||!!audit)&&source&&!sourceReviewed
  const auditStopped=Boolean(audit&&!audit.verification_run)
  function changeSource(value:boolean){if(!value)setSourceReviewed(true);setSource(value)}
  return <>
    <div className="work-center">
      {error&&<div className="work-alert" role="alert">{error}<button className="icon-btn" aria-label="Dismiss error" onClick={dismiss}><X size={16}/></button></div>}
      {!focus&&!reviewingCapture&&!auditStopped&&!review&&!candidate&&<div className="run-outcomes" aria-label="Estimated document outcomes">
        <div className="outcome-heading"><strong>{audit?'Uploaded PDF findings':arm==='adaptive'?'Adaptive outcome':'Blanket outcome'}</strong><small>{audit?'Verification evidence':'Engine estimates'}</small></div>
        <div className="outcome-count"><b>{audit?report.units.length:stats.recovered}</b><span>{audit?'source items':'recovered'}</span></div>
        <div className="outcome-count"><b>{stats.requiredMissing}</b><span>{audit?'required unmatched or impaired':'required missing or impaired'}</span></div>
        {!audit&&<div className="outcome-count"><b>{stats.unwanted}</b><span>unwanted</span></div>}
        <div className="outcome-count"><b>{stats.unresolved}</b><span>unresolved</span></div>
      </div>}
      {!focus&&!reviewingCapture&&!auditStopped&&(review||candidate)&&<section className="section-overview" aria-label="PDF audit summary">
        <div>
          <h2>{candidate?'Separate PDF re-audit':flagged.length?
            `${flagged.length} ${flagged.length===1?'section needs':'sections need'} review`:
            'No required sections flagged for possible loss'}</h2>
          {candidate&&<p>{candidate.compared?
            `Restored evidence in ${restored.length} ${restored.length===1?'section':'sections'}. ${flagged.length?`${flagged.length} still need review for possible loss.`:'No sections flagged for possible loss in the new PDF.'}`:
            'The regenerated PDF could not be reliably compared with the uploaded PDF.'}</p>}
          {!candidate&&!!flagged.length&&<p>{flagged.slice(0,2).map(section=>section.title).join(' · ')}{flagged.length>2?' and more':''}</p>}
          {!!review?.counts.unresolved&&<p>{review.counts.unresolved} {review.counts.unresolved===1?'item remains':'items remain'} unresolved. Review before relying on the PDF.</p>}
        </div>
        {!showRight&&<button className="outline-button" onClick={()=>{setRight(true);requestAnimationFrame(()=>
          document.querySelector('.inspector')?.scrollIntoView({block:'nearest'}))}}>Open section findings</button>}
      </section>}
      {!focus&&<div className="run-provenance" aria-label="Run status">
        <span>Capture <b>{quality?.status==='review'?'Needs review':quality?.status==='captured'?'Captured offline':'Source available'}</b></span>
        <span>Verification <b>{auditStopped?'Not run':reviewingCapture?'Review capture first':stats.unresolved?'Review unresolved items':'Evidence available'}</b></span>
        <span>{audit?'Document match':'Recovery'} <b>{audit?words(audit.match.status):arm==='blanket'?'Whole page':report.recovery.fallback?'Default retained':'Candidate selected'}</b></span>
        {report.guided&&<span title="User-guided recovery was not evaluated in the frozen exploratory pilot.">User-guided export</span>}
      </div>}
      {mode==='candidate'&&<div className="audit-notice"><strong>New PDF generated from the saved source.</strong>
        {candidate&&<button className="text-button" onClick={()=>select(candidate.parent)}>Open original audit</button>}</div>}
      {audit?.match.status==='matched'&&!reviewingCapture&&<div className="audit-action">
        <button className="primary" disabled={busy} onClick={()=>create('/api/jobs/'+report.job+'/candidate',{method:'POST'})}>
          Generate and re-audit a separate PDF
        </button>
        <p>Content present in the reviewed source can appear in the new PDF. Your original stays available in this audit.</p>
      </div>}
      {audit&&<section className={'audit-notice '+audit.match.status} aria-label="Document match evidence">
        <strong>{audit.match.summary}</strong>{auditStopped&&<p>The uploaded PDF remains available. Choose a matching source and PDF to run verification.</p>}
        <details><summary>How the documents were checked</summary><ul>{audit.match.evidence.map(item=><li key={item}>{item}</li>)}</ul>
          <p>Original SHA-256 <code>{audit.sha256}</code></p></details>
        {audit.verification_run&&!review&&!reviewingCapture&&<button className="text-button" disabled={busy}
          onClick={()=>create('/api/jobs/'+report.job+'/policy',post({overrides:{}}))}>Re-audit with section findings</button>}
      </section>}
      {!audit&&quality?.status==='review'&&<CaptureNotice quality={quality} completed onReview={()=>setSource(true)} onUpload={upload}/>}
      {audit&&quality?.status==='review'&&<CaptureNotice quality={quality} completed={false} onReview={()=>setSource(true)} onUpload={upload}/>}
      <Viewer report={report} unit={selected} revision={revision} arm={arm} onArm={setArm}
        focusMode={focus} setFocusMode={setFocus} showSource={Boolean(source)} onSource={changeSource} onDownload={download}/>
    </div>
    {showRight&&reviewingCapture&&
      <aside className="inspector" aria-label="Capture review"><div className="rail-heading"><h2>Capture review</h2></div>
        <div className="evidence-content capture-instructions"><h3>Check what was captured.</h3>
          <p>{auditStopped?'This pair did not pass the document check. You can inspect the uploaded PDF or choose a new pair.':'Compare the source preview with the page you intended. If it matches, continue to the PDF findings.'}</p>
          <button className="plain-action" onClick={()=>changeSource(false)}>{audit?'Review uploaded PDF':'Open PDF comparison'} <ArrowRight size={14}/></button></div></aside>}
    {showRight&&!reviewingCapture&&auditStopped&&<aside className="inspector" aria-label="Audit stopped"><div className="rail-heading"><h2>Audit stopped</h2></div><div className="evidence-content capture-instructions"><p>The document match check kept this pair out of verification. The original file is available for inspection.</p></div></aside>}
    <Inspector report={report} selected={selected} arm={analysisArm} onSelect={id=>{setUnit(id);setRevision(n=>n+1)}}
      hidden={!showRight||reviewingCapture||auditStopped} collapse={()=>setRight(false)} busy={busy}
      guided={overrides=>create('/api/jobs/'+report.job+'/policy',post({overrides}))}/>
  </>
}
