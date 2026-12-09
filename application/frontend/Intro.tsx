import {useEffect,useState} from 'react'
import {ArrowDownToLine,ArrowRight,ArrowUpRight} from 'lucide-react'
import {api} from './api'
import type {Demo,Research} from './types'
import './Intro.css'

type EvidenceView = 'source' | 'default' | 'adaptive' | 'blanket'

const EVIDENCE_LABELS: Record<EvidenceView,string> = {
  source:'Source webpage', default:'Default PDF', adaptive:'Adaptive PDF', blanket:'Blanket PDF',
}

const DISCLOSURE_LINES = [
  'Leave frosted jars on the lower shelf.',
  'Return missing-lid crates to table seven.',
]

type Story = {
  id:string;case:string;title:string;label:string;headline:string;issue:string;attempt:string;outcome:string;lesson:string;quoteLabel:string;
  lines:string[];views:EvidenceView[];descriptions:Partial<Record<EvidenceView,string>>;
}

const STORIES: Story[] = [
  {
    id:'disclosure',case:'s07',title:'Juneway glass collection',label:'Selective recovery',
    headline:'Two instructions inside a closed section.',
    issue:'The original page places two collection instructions inside “Collector exceptions,” a section the reader can open. It was closed when Chromium printed the page.',
    attempt:'PaperProof opened only the affected section and exported it again.',
    outcome:'The archived adaptive PDF contains both required instructions. The review found no excluded content brought back in this case.',
    lesson:'A small, targeted change was enough to keep the instructions with the rest of the document.',
    quoteLabel:'The restored instructions',lines:DISCLOSURE_LINES,
    views:['source','default','adaptive'],
    descriptions:{source:'The source page with the collector exceptions section closed.',default:'Default PDF crop showing the closed section and neither instruction.',
      adaptive:`Adaptive PDF crop showing both instructions below the open collector exceptions section. ${DISCLOSURE_LINES.join(' ')}`},
  },
  {
    id:'tradeoff',case:'s09',title:'Hollowtree clinic signpost',label:'Recovery trade-off',
    headline:'More visible content can make a worse export.',
    issue:'The webpage uses tabs to switch counters. Chromium printed the default counter and left the second counter’s required instructions out.',
    attempt:'Adaptive recovery restored a device-preference prompt. Blanket recovery also made both tab controls visible.',
    outcome:'Reviewers counted one excluded restoration for adaptive and three for blanket. Both required Counter B units remained missing in the adaptive output.',
    lesson:'The engine can misread whether interface text belongs in a printable document. A change can therefore add clutter while an important omission persists.',
    quoteLabel:'An excluded prompt both methods brought back',lines:['Remember my counter selection on this device.'],
    views:['source','default','adaptive','blanket'],
    descriptions:{source:'Clinic webpage with two counter buttons and the first counter selected.',default:'Default PDF crop showing the first counter without the original two tab controls.',
      adaptive:'Adaptive PDF crop showing the first counter and the restored device-preference prompt.',blanket:'Blanket PDF crop showing both tab controls and the restored device-preference prompt.'},
  },
  {
    id:'overlay',case:'s10',title:'Maple Sound delivery docket',label:'Known failure',
    headline:'The text exists in the PDF. The reader cannot see it.',
    issue:'The source page places a diagnostic note below the docket. In print, that note moved over the lot and receiver and covered both lines.',
    attempt:'Visual verification found the obstruction. The adaptive engine found no candidate intervention and kept the default PDF.',
    outcome:'Both required lines stayed covered in that adaptive output. Blanket recovery exposed them by using the screen layout.',
    lesson:'Searchable or extractable text can still be unreadable to somebody looking at the page.',
    quoteLabel:'The required lines still covered in adaptive',lines:['Lot M-19','Assigned receiver: Dye Works Annex.'],
    views:['source','default','adaptive','blanket'],
    descriptions:{source:'Delivery docket webpage with the diagnostics below the document information.',default:'Default PDF crop showing diagnostics over the lot and receiver.',
      adaptive:'Adaptive PDF crop still showing the diagnostic overlay covering required docket information.',blanket:'Blanket PDF crop showing a visible lot number and assigned receiver.'},
  },
]

function ArchivePanel({story,view,onView,views,compact=false}:{
  story:Story;view:EvidenceView;onView:(view:EvidenceView)=>void;views:EvidenceView[];compact?:boolean;
}) {
  return <figure className={'intro-evidence'+(compact?' intro-evidence--compact':'')}>
    <div className="intro-evidence-toolbar">
      <div className="intro-evidence-tabs" role="group" aria-label="Compare archived evidence">
        {views.map(item=><button key={item} type="button" aria-pressed={item===view} onClick={()=>onView(item)}>{EVIDENCE_LABELS[item]}</button>)}
      </div>
      <span className="intro-evidence-label">{view==='source'?'Offline source':'Page 1 crop'}</span>
    </div>
    <div className="intro-paper">
      <img src={`/evidence/${story.case}-${view}.png`} alt={story.descriptions[view]} draggable="false"/>
    </div>
    <figcaption className="intro-evidence-caption">
      <span>{view==='source'?'Rendered from the original synthetic webpage.':'Rendered from the sealed exploratory PDF.'}</span>
      {view!=='source'&&<a href={`/api/research/archive/${story.id}/${view}`} download aria-label={`Download archived ${EVIDENCE_LABELS[view]}`}><ArrowDownToLine size={15}/> PDF</a>}
    </figcaption>
  </figure>
}

function LandingEvidence({report}:{report:Research}) {
  const metric=(arm:string,name:string)=>{
    const row=report.metrics.find(value=>value.arm===arm&&value.metric===name&&value.baseline==='experimental_default')
    return row?`${row.numerator}/${row.denominator}`:'—'
  }
  return <dl className="intro-metrics">
    <div><dt>{metric('adaptive','recovery')}</dt><dd>Required units recovered with adaptive recovery</dd></div>
    <div><dt>{metric('adaptive','excluded_restoration')} <span>vs {metric('blanket','excluded_restoration')}</span></dt><dd>Unwanted restorations, adaptive versus blanket</dd></div>
    <div><dt>{metric('adaptive','retention')}</dt><dd>Required units already present that adaptive kept</dd></div>
  </dl>
}

export function Landing({onAnalyze,onDemos}:{onAnalyze:()=>void;onDemos:()=>void}) {
  const [view,setView]=useState<EvidenceView>('adaptive')
  const [research,setResearch]=useState<Research>()
  const [evidenceError,setEvidenceError]=useState(false)
  useEffect(()=>{
    const request=new AbortController()
    api<Research>('/api/research',{signal:request.signal}).then(setResearch).catch(()=>{
      if(!request.signal.aborted)setEvidenceError(true)
    })
    return ()=>request.abort()
  },[])

  return <main className="paper-intro intro-landing">
    <div className="intro-width">
      <section className="intro-hero" aria-labelledby="intro-headline">
        <div className="intro-hero-copy">
          <p className="intro-kicker"><span/>Webpage-to-PDF inspection</p>
          <h1 id="intro-headline">The PDF exported successfully. <em>Did everything survive?</em></h1>
          <p className="intro-lede">A webpage can lose important information when it becomes a PDF. PaperProof shows what survived, what is missing, and what a targeted recovery could bring back.</p>
          <div className="intro-actions">
            <button className="intro-action intro-action-primary" onClick={onAnalyze}>Analyze a document <ArrowRight size={17}/></button>
            <button className="intro-action intro-action-secondary" onClick={onDemos}>Explore a demonstration <ArrowUpRight size={15}/></button>
          </div>
        </div>
        <div className="intro-hero-demo">
          <p className="intro-kicker">From the exploratory archive</p>
          <ArchivePanel story={STORIES[0]} view={view} onView={setView} views={['default','adaptive']} compact/>
          <div className="intro-crop-context" aria-live="polite">
            <strong>{view==='adaptive'?'Two required instructions recovered':'Two instructions missing'}</strong>
            <p>{view==='adaptive'?'PaperProof opened “Collector exceptions” before printing again.':'The “Collector exceptions” section was closed when the browser printed the page.'}</p>
          </div>
        </div>
      </section>

      <section className="intro-section intro-method" aria-labelledby="intro-method">
        <header><p className="intro-kicker">Method</p><h2 id="intro-method">From webpage to evidence.</h2></header>
        <div className="intro-method-steps">
          <div><h3>Capture the source</h3><p>Use a saved HTML file, a webpage snapshot, or a public HTTPS page.</p></div>
          <div><h3>Check the export</h3><p>Compare the page with what is present, visible, and usable in the PDF.</p></div>
          <div><h3>Try a targeted repair</h3><p>Where the evidence supports it, PaperProof tries a local change and checks the new PDF.</p></div>
        </div>
      </section>

      <section className="intro-section intro-study" aria-labelledby="intro-study">
        <div className="intro-study-heading">
          <header><p className="intro-kicker">Exploratory research</p><h2 id="intro-study">The trade-off we measured.</h2></header>
          <a className="intro-action intro-action-secondary" href="#research">Read the study <ArrowUpRight size={15}/></a>
        </div>
        {research?<><LandingEvidence report={research}/>
          <p className="intro-study-scope">{research.n_docs} unseen documents in the exploratory study. {research.recovery_scope} {research.formal_status}</p></>
          :<p className="intro-study-scope" role="status">{evidenceError?'The archived results are currently unavailable.':'Loading the archived measurements…'}</p>}
      </section>
    </div>
  </main>
}

export function DemoGallery({onRun}:{onRun:(demoId:string)=>void|Promise<void>}) {
  const [story,setStory]=useState<Story>(STORIES[0])
  const [view,setView]=useState<EvidenceView>('adaptive')
  const [demos,setDemos]=useState<Demo[]>([])
  const [running,setRunning]=useState(false)
  const [error,setError]=useState('')
  useEffect(()=>{
    const request=new AbortController()
    api<Demo[]>('/api/demos',{signal:request.signal}).then(setDemos).catch(()=>{})
    return ()=>request.abort()
  },[])
  const demo=demos.find(item=>item.id===story.id)
  async function run(){
    setRunning(true)
    setError('')
    try{await onRun(story.id)}
    catch(reason){setError(reason instanceof Error?reason.message:'The live demonstration could not start.')}
    finally{setRunning(false)}
  }

  return <main className="paper-intro intro-gallery">
    <div className="intro-width">
      <header className="intro-gallery-heading">
        <p className="intro-kicker"><span/>Demonstrations</p>
        <h1>Three exports, three outcomes.</h1>
        <p className="intro-lede">Follow each webpage from source to PDF. The archive includes a recovery, a trade-off, and a case the engine could not fix.</p>
      </header>

      <div className="intro-case-nav" role="group" aria-label="Choose a demonstration">
        {STORIES.map(item=><button key={item.id} type="button" aria-pressed={story.id===item.id} onClick={()=>{
          setStory(item);setView('adaptive');setError('')
        }}><strong>{item.label}</strong><small>{item.title}</small></button>)}
      </div>

      <section className="intro-story" aria-label={demo?.title??story.title}>
        <div className="intro-story-visual">
          <p className="intro-kicker">Archived experimental evidence</p>
          <ArchivePanel story={story} view={view} onView={setView} views={story.views}/>
          <div className="intro-story-run">
            <button className="intro-action intro-action-primary" type="button" onClick={run} disabled={running}>{running?'Starting a new run…':'Run this demonstration'} <ArrowRight size={17}/></button>
            <p>Starts a new analysis of the original fixture. The archived result stays separate.</p>
          </div>
          {error&&<p className="intro-demo-error" role="alert">{error}</p>}
        </div>
        <article className="intro-story-copy">
          <p className="intro-kicker">{demo?.title??story.title}</p>
          <h2>{story.headline}</h2>
          <dl>
            <div><dt>What happened</dt><dd>{story.issue}</dd></div>
            <div><dt>What PaperProof tried</dt><dd>{story.attempt}</dd></div>
            <div><dt>What the review found</dt><dd>{story.outcome}</dd></div>
          </dl>
          <figure className="intro-story-quote"><figcaption>{story.quoteLabel}</figcaption>
            <blockquote><ul>{story.lines.map(line=><li key={line}>{line}</li>)}</ul></blockquote>
          </figure>
          <p className="intro-story-lesson">{story.lesson}</p>
        </article>
      </section>
    </div>
  </main>
}
