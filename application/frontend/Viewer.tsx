import {ArrowDownToLine,ChevronLeft,ChevronRight,Columns2,Expand,Focus,Maximize2,Minimize2,Minus,Plus,ScanLine,Square} from 'lucide-react'
import {useCallback,useEffect,useRef,useState} from 'react'
import {armName,artifact,evidencePage,findingRect,outcomeOf,OUTCOMES} from './model'
import type {Arm,Report,Unit} from './types'

type Size = {width:number;height:number}
type Fit = 'width'|'page'
const INITIAL_ZOOM=100

function sheetWidth(size:[number,number]|undefined,space:Size,fit:Fit,zoom:number) {
  return size?Math.min(space.width,fit==='page'?space.height*size[0]/size[1]:Infinity)*zoom/100:0
}

function PdfPane({report,arm,page,zoom,unit,annotations,space,fit,onDownload}:{
  report:Report;arm:Arm;page:number;zoom:number;unit?:Unit;annotations:boolean;space:Size;fit:Fit;
  onDownload:(message:string)=>void
}) {
  const output=report.outputs[arm]!
  const size=output.page_sizes[page-1]
  const finding=unit?.findings[arm]
  const rectangle=annotations?findingRect(finding,page,size):null
  const outcome=unit?outcomeOf(unit,arm):'present'
  const width=sheetWidth(size,space,fit,zoom)
  return <div className="pdf-pane">
    <header className="pdf-label">
      <i className={'arm-mark '+arm}/>
      <strong>{armName(report,arm)}</strong>
      <span>{output.pages} {output.pages===1?'page':'pages'}</span>
      <a className="icon-btn" title={'Download '+armName(report,arm)+(report.audit?'':' PDF')}
        aria-label={'Download '+armName(report,arm)+(report.audit?'':' PDF')}
        href={artifact(report.job,arm+'.pdf')} onClick={()=>onDownload(armName(report,arm)+' download requested.')}><ArrowDownToLine size={16}/></a>
    </header>
    {size?<div className="pdf-sheet" style={{width,aspectRatio:size.join(' / ')}}>
      <img src={'/api/jobs/'+report.job+'/pages/'+arm+'/'+page} alt={armName(report,arm)+' page '+page}/>
      {rectangle&&<div className={'inspection-overlay '+outcome} style={rectangle} aria-label="Located content evidence"/>}
    </div>:<p className="pdf-empty">No page {page} in this output.</p>}
  </div>
}

export function Viewer({report,unit,revision,arm,onArm,focusMode,setFocusMode,showSource,onSource,onDownload}:{
  report:Report;unit?:Unit;revision:number;arm:'adaptive'|'blanket';onArm:(arm:'adaptive'|'blanket')=>void;
  focusMode:boolean;setFocusMode:(value:boolean)=>void;showSource:boolean;onSource:(value:boolean)=>void;
  onDownload:(message:string)=>void
}) {
  const [page,setPage]=useState(1)
  const [zoom,setZoom]=useState(INITIAL_ZOOM)
  const [fit,setFit]=useState<Fit>('width')
  const [layout,setLayout]=useState<'split'|'single'>(()=>window.innerWidth<790?'single':'split')
  const [solo,setSolo]=useState<'default'|'comparison'>('comparison')
  const [annotations,setAnnotations]=useState(true)
  const [fullscreen,setFullscreen]=useState(false)
  const [space,setSpace]=useState<Size>({width:360,height:600})
  const [screenMessage,setScreenMessage]=useState('')
  const section=useRef<HTMLElement>(null)
  const scroll=useRef<HTMLDivElement>(null)
  const audit=Boolean(report.audit)
  const regenerated=Boolean(report.candidate_audit)
  const single=audit||regenerated
  const columns=!single&&layout==='split'?2:1
  const shown:Arm[]=audit?['default']:regenerated?['adaptive']:layout==='split'?['default',arm]:[solo==='default'?'default':arm]
  const pages=Math.max(...shown.map(item=>report.outputs[item]!.pages))
  const pageNumber=Math.min(page,pages)
  const sheetWidths=shown.map(item=>sheetWidth(report.outputs[item]!.page_sizes[pageNumber-1],space,fit,zoom))
  const zoomedWidth=zoom>100?columns*(Math.max(...sheetWidths)+20):undefined
  const selectedPage=unit?(shown.includes(arm)?evidencePage(report,unit,arm):null) ??
    (shown.includes('default')?evidencePage(report,unit,'default'):null):null

  useEffect(()=>{
    const narrow=window.matchMedia('(max-width: 789px)')
    function adapt(event:MediaQueryListEvent){if(event.matches)setLayout('single')}
    narrow.addEventListener('change',adapt)
    return()=>narrow.removeEventListener('change',adapt)
  },[])

  useEffect(()=>{
    const box=scroll.current
    if(!box) return
    const observer=new ResizeObserver(()=>{
      const gutter=box.clientWidth<520?12:40
      setSpace({width:Math.max(75,(box.clientWidth-2)/columns-gutter),
                height:Math.max(130,box.clientHeight-82)})
    })
    observer.observe(box)
    return()=>observer.disconnect()
  },[columns,showSource])
  useEffect(()=>{
    if(!revision) return
    onSource(false)
    if(selectedPage) setPage(selectedPage)
    else if(!single&&unit&&layout==='single') {
      const other=solo==='default'?arm:'default'
      const otherPage=evidencePage(report,unit,other)
      if(otherPage){setSolo(other==='default'?'default':'comparison');setPage(otherPage)}
    }
  },[revision,selectedPage,onSource,unit,layout,solo,report,arm,single])
  useEffect(()=>{
    const canvas=scroll.current
    if(!canvas) return
    if(!unit||!annotations||!revision||!selectedPage||selectedPage!==pageNumber) {
      canvas.scrollTop=0
      return
    }
    const node=canvas.querySelector('.inspection-overlay')
    if(node) {
      const upper=node.getBoundingClientRect().top-canvas.getBoundingClientRect().top+canvas.scrollTop
      if(upper>canvas.scrollTop+canvas.clientHeight-90||upper<canvas.scrollTop+50) canvas.scrollTop=Math.max(0,upper-130)
    }
  },[pageNumber,revision,unit,annotations,selectedPage])
  useEffect(()=>{
    function changed(){setFullscreen(document.fullscreenElement===section.current)}
    document.addEventListener('fullscreenchange',changed)
    return()=>document.removeEventListener('fullscreenchange',changed)
  },[])
  const toggleFullscreen=useCallback(async ()=>{
    try {
      if(document.fullscreenElement===section.current) await document.exitFullscreen()
      else if(section.current?.requestFullscreen) await section.current.requestFullscreen()
      else throw new Error('UI full screen unavailable')
      setScreenMessage('')
    } catch {
      setFocusMode(true)
      setScreenMessage('Browser full screen unavailable. Panels are hidden for focus.')
    }
  },[setFocusMode])
  const step=useCallback((delta:number)=>setPage(p=>Math.max(1,Math.min(pages,Math.min(p,pages)+delta))),[pages])
  const zoomBy=useCallback((delta:number)=>setZoom(p=>Math.max(55,Math.min(220,p+delta))),[])
  useEffect(()=>{
    function key(event:KeyboardEvent) {
      const target=event.target
      if(event.altKey||event.ctrlKey||event.metaKey||
        (target instanceof HTMLElement&&target.closest('input,select,textarea,button,a,[contenteditable=true]')))return
      if(showSource) return
      switch(event.key) {
        case 'ArrowLeft':step(-1);break
        case 'ArrowRight':step(1);break
        case '+':case '=':zoomBy(15);break
        case '-':zoomBy(-15);break
        case '0':setFit('width');setZoom(INITIAL_ZOOM);break
        case 'f':case 'F':void toggleFullscreen();break
        default:return
      }
      event.preventDefault()
    }
    window.addEventListener('keydown',key)
    return()=>window.removeEventListener('keydown',key)
  },[step,zoomBy,showSource,toggleFullscreen])

  return <section className="viewer" aria-label="Document canvas" ref={section}>
    <div className="canvas-title">
      <h2>{regenerated?'Regenerated document':'Document comparison'}</h2>
      <div className="segmented" aria-label="Preview view">
        <button aria-pressed={!showSource} onClick={()=>onSource(false)}>{audit?'Uploaded PDF':regenerated?'New PDF':'PDFs'}</button>
        <button aria-pressed={showSource} onClick={()=>onSource(true)}>Source</button>
      </div>
      <button className="icon-btn focus-tool" aria-label={focusMode?'Exit focus mode':'Enter focus mode'} title={focusMode?'Exit focus mode':'Focus mode'}
        onClick={()=>setFocusMode(!focusMode)}><Focus size={17}/></button>
    </div>
    {showSource?<div className="capture-view">
      <header><strong>Captured source</strong><span>{report.source.blocked_resource_count} requests blocked during replay</span></header>
      {report.source.capture_scope&&<p className="capture-scope-note">Snapshot reports {report.source.capture_scope.region==='main'?'the main document region':'the document body'}.
        {' '}{report.source.capture_scope.open} open and {report.source.capture_scope.closed} closed sections.
        {' '}{report.source.capture_scope.hidden} hidden and {report.source.capture_scope.unsupported} unsupported branches omitted before review.</p>}
      <img alt="Offline source webpage preview" src={artifact(report.job,'source.png')}/>
      <p>Offline preview. Inspect the captured page before interpreting {audit?'verification findings':'its PDF exports'}.</p>
    </div>:<>
      <div className="canvas-tools">
        {!single&&<div className="tool-group">
          {layout==='split'&&report.outputs.blanket&&<label className="comparison-picker"><span className="sr-only">Compare with</span>
            <select value={arm} onChange={e=>{onArm(e.target.value as 'adaptive'|'blanket');setPage(1)}}>
              <option value="adaptive">Adaptive</option><option value="blanket">Blanket</option>
            </select>
          </label>}
          <button className="icon-btn" aria-label="Side-by-side view" aria-pressed={layout==='split'} title="Side by side" onClick={()=>setLayout('split')}><Columns2 size={17}/></button>
          <button className="icon-btn" aria-label="Single-document view" aria-pressed={layout==='single'} title="Single document" onClick={()=>setLayout('single')}><Square size={15}/></button>
          {layout==='single'&&<select aria-label="Single document" value={solo==='default'?'default':arm} onChange={e=>{
            const output=e.target.value as Arm
            setSolo(output==='default'?'default':'comparison')
            if(output!=='default') onArm(output)
          }}>
            <option value="default">Default</option><option value="adaptive">Adaptive</option>{report.outputs.blanket&&<option value="blanket">Blanket</option>}
          </select>}
        </div>}
        <div className="tool-group">
          <button className="icon-btn" aria-label="Previous page" disabled={pageNumber<=1} onClick={()=>step(-1)}><ChevronLeft size={16}/></button>
          <span className="page-number" aria-label={`Page ${pageNumber} of ${pages}`}>{pageNumber}<span>/</span>{pages}</span>
          <button className="icon-btn" aria-label="Next page" disabled={pageNumber>=pages} onClick={()=>step(1)}><ChevronRight size={16}/></button>
        </div>
        <div className="tool-group">
          <select aria-label="Page fit" value={fit} onChange={e=>{setFit(e.target.value as Fit);setZoom(INITIAL_ZOOM)}}>
            <option value="width">Fit width</option><option value="page">Fit page</option>
          </select>
          <button className="icon-btn zoom-tool" aria-label="Zoom out" disabled={zoom<=55} onClick={()=>zoomBy(-15)}><Minus size={15}/></button>
          <span className="zoom-number">{zoom}%</span>
          <button className="icon-btn zoom-tool" aria-label="Zoom in" disabled={zoom>=220} onClick={()=>zoomBy(15)}><Plus size={15}/></button>
        </div>
        <div className="tool-group tools-end">
          <button className="icon-btn" aria-pressed={annotations} aria-label="Inspection overlays" title="Inspection overlays" onClick={()=>setAnnotations(!annotations)}><ScanLine size={17}/></button>
          <button className="icon-btn" aria-label={fullscreen?'Exit full screen':'Full screen'} title="Full screen (F)" onClick={()=>void toggleFullscreen()}>
            {fullscreen?<Minimize2 size={16}/>:<Maximize2 size={16}/>}
          </button>
        </div>
      </div>
      <div className={'pdf-scroll '+(columns===1?'single':'')} tabIndex={0} aria-label="Scrollable PDF pages" ref={scroll}>
        <div className="pdf-deck" style={{minWidth:zoomedWidth}}>
          {shown.map(item=><PdfPane key={item} report={report} arm={item} page={pageNumber} zoom={zoom} unit={unit}
            annotations={annotations} space={space} fit={fit} onDownload={onDownload}/>)}
        </div>
      </div>
      <div className="canvas-note">
        <Expand size={14}/>
        <span>{screenMessage||(unit&&annotations?
          selectedPage?`${OUTCOMES[outcomeOf(unit,audit?'default':arm)]} · ${!audit&&shown.includes('default')&&!evidencePage(report,unit,'default')?'No matched location in the default PDF. ':''}Viewer overlay marks matched evidence.`:
            'No reliable page location. Review this finding in the inspector.':
          single?'PDF preview · Overlays are visible only in the viewer.':'Synchronized pages · Overlays are visible only in the viewer.')}</span>
        <kbd title="Change page with left and right arrow keys">← →</kbd>
      </div>
    </>}
  </section>
}
