import {ArrowRight,FileCheck2,FileText,Monitor} from 'lucide-react'
import {useState} from 'react'

export type Workflow='generate'|'audit'|'capture'
type Submit=(url:string,options:RequestInit)=>void

export function WorkflowPicker({current,onChange}:{current:Workflow;onChange:(mode:Workflow)=>void}) {
  return <div className="workflow-picker" aria-label="Analysis workflow">
    <button aria-pressed={current==='audit'} onClick={()=>onChange('audit')}><FileCheck2 size={15}/> Audit an existing PDF</button>
    <button aria-pressed={current==='capture'} onClick={()=>onChange('capture')}><Monitor size={15}/> Capture from Chrome</button>
    <button aria-pressed={current==='generate'} onClick={()=>onChange('generate')}><FileText size={15}/> Generate and recover a PDF</button>
  </div>
}

export function AuditForm({submit,busy}:{submit:Submit;busy:boolean}) {
  const [source,setSource]=useState<File|null>(null)
  const [pdf,setPdf]=useState<File|null>(null)
  const [approved,setApproved]=useState(false)
  const tooLarge=Boolean(source&&source.size>12_000_000||pdf&&pdf.size>18_000_000)
  return <form className="source-form audit-form" onSubmit={event=>{
    event.preventDefault()
    if(!source||!pdf||!approved||tooLarge)return
    const params=new URLSearchParams({name:source.name,pdf_name:pdf.name})
    submit('/api/jobs/audit?'+params,{method:'POST',headers:{'X-PaperProof-Source-Bytes':String(source.size)},body:new Blob([source,pdf])})
  }}>
    <p>Compare a PDF you already have with an approved snapshot of the same page.</p>
    <label htmlFor="audit-source">HTML snapshot or ZIP</label>
    <input id="audit-source" type="file" accept=".html,.htm,.zip" required onChange={e=>{setSource(e.target.files?.[0]??null);setApproved(false)}}/>
    <label htmlFor="audit-pdf">Existing PDF</label>
    <input id="audit-pdf" type="file" accept=".pdf,application/pdf" required onChange={e=>{setPdf(e.target.files?.[0]??null);setApproved(false)}}/>
    <label className="audit-approval"><input type="checkbox" checked={approved} onChange={e=>setApproved(e.target.checked)}/>
      <span>I approved the source snapshot and selected its PDF.</span></label>
    {tooLarge&&<p role="alert">Use a snapshot up to 12 MB and a PDF up to 18 MB.</p>}
    <button className="primary" disabled={busy||!source||!pdf||!approved||tooLarge}>Audit PDF <ArrowRight size={14}/></button>
  </form>
}

export function ChromeCapture({onImport,onGenerate}:{onImport:()=>void;onGenerate:()=>void}) {
  return <div className="capture-guide">
    <p>Save the page you can already see in Chrome, including sections you opened yourself.</p>
    <ol><li>Open <code>chrome://extensions</code> in Chrome.</li><li>Enable Developer mode, then choose <b>Load unpacked</b> and select PaperProof’s <code>application/extension</code> folder.</li>
      <li>On the loaded page, open the extension. Review and redact the capture before saving it to this device.</li></ol>
    <button className="primary" onClick={onImport}>Audit with the saved snapshot <ArrowRight size={13}/></button>
    <button className="text-button" onClick={onGenerate}>Generate from the snapshot</button>
  </div>
}
