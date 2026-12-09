import {useCallback,useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {ArrowUpRight,Moon,Sun} from 'lucide-react'
import type {Demo, Run} from './types'
import {api} from './api'
import {Workspace} from './Workspace'
import {Research} from './Research'
import {DocumentReview} from './DocumentReview'
import {Landing,DemoGallery} from './Intro'
import './styles.css'
import './Workspace.css'
import './DocumentReview.css'

type View = 'home'|'workspace'|'demos'|'research'|'review'
function reviewJob(){return /^#review\/([0-9a-f]{32})$/.exec(location.hash)?.[1]}
function route():View {
  const page=location.hash.slice(1)
  if(reviewJob()) return 'review'
  return page==='workspace'||page==='demos'||page==='research'?page:'home'
}

function App(){
  const [view,setView]=useState(route)
  const [review,setReview]=useState(reviewJob)
  const [history,setHistory]=useState<Run[]>([])
  const [demos,setDemos]=useState<Demo[]>([])
  const [active,setActive]=useState<string|null>(null)
  const [connected,setConnected]=useState(false)
  const [theme,setTheme]=useState(()=>localStorage.getItem('paperproof-theme'))
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [newSource,setNewSource]=useState(0)
  const dark=(theme??(view==='workspace'?'dark':'light'))==='dark'
  const refresh=useCallback(()=>{
    api<Run[]>('/api/jobs').then(items=>{
      setConnected(true)
      setHistory(items)
      setActive(value=>value??items[0]?.id??null)
    }).catch(()=>setConnected(false))
  },[])
  useEffect(()=>{
    refresh()
    api<Demo[]>('/api/demos').then(setDemos).catch(()=>{})
    const timer=window.setInterval(refresh,1300)
    function hash(){setView(route());setReview(reviewJob());window.scrollTo(0,0)}
    window.addEventListener('hashchange',hash)
    return()=>{clearInterval(timer);window.removeEventListener('hashchange',hash)}
  },[refresh])
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light'},[dark])
  function navigate(next:View) {
    location.hash=next==='home'?'':next
    setView(next)
    window.scrollTo(0,0)
  }
  async function create(url:string,options:RequestInit) {
    setBusy(true)
    setError('')
    try {
      const run=await api<Run>(url,options)
      setHistory(items=>[run,...items.filter(item=>item.id!==run.id)])
      setActive(run.id)
      navigate('workspace')
      refresh()
    } catch(failure) {
      setError(failure instanceof Error?failure.message:'This run could not be started.')
    } finally {setBusy(false)}
  }
  function select(id:string){setError('');setActive(id)}
  return <>
    <header className="site-header">
      <div className="masthead">
        <a href="#" className="brand" aria-label="PaperProof home"><img src="/paperproof.svg" width="33" height="33" alt=""/><svg className="wordmark" viewBox="0 0 130 26" aria-hidden="true"><text x="0" y="20">PaperProof</text></svg></a>
        <nav aria-label="Main navigation">
          <a href="#workspace" aria-current={view==='workspace'?'page':undefined}>Workspace</a>
          <a href="#demos" aria-current={view==='demos'?'page':undefined}>Demos</a>
          <a href="#research" aria-current={view==='research'?'page':undefined}>Research lab</a>
        </nav>
        <div className="mast-actions">
          <span className="connection"><i data-online={connected}/>{connected?'Local session':'Connecting'}</span>
          <button className="icon-btn theme-toggle" aria-label={dark?'Switch to light theme':'Switch to dark theme'}
            title={dark?'Switch to light theme':'Switch to dark theme'} onClick={()=>{
              const next=dark?'light':'dark'
              localStorage.setItem('paperproof-theme',next)
              setTheme(next)
            }}>{dark?<Sun size={17}/>:<Moon size={17}/>}</button>
        </div>
      </div>
    </header>
    {view==='home'&&<Landing onAnalyze={()=>{setNewSource(n=>n+1);navigate('workspace')}} onDemos={()=>navigate('demos')}/>}
    {view==='workspace'&&<Workspace history={history} demos={demos} active={active} select={select} create={create}
      busy={busy} error={error} dismissError={()=>setError('')} newSource={newSource}/>}
    {view==='demos'&&<>
      {error&&<div className="site-alert" role="alert">{error}</div>}
      {busy&&<div className="site-alert" role="status">Submitting demonstration…</div>}
      <DemoGallery onRun={id=>busy?undefined:create('/api/jobs/demo/'+id,{method:'POST'})}/>
    </>}
    {view==='research'&&<Research/>}
    {view==='review'&&review&&<DocumentReview key={review} job={review}/>}
    {view!=='workspace'&&<footer className="site-footer">
      <span>PaperProof <span aria-hidden="true">/</span> Document integrity research</span>
      <a href="#research">Explore the evidence <ArrowUpRight size={14}/></a>
    </footer>}
  </>
}

createRoot(document.getElementById('root')!).render(<App/>)
