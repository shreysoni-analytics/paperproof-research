async function openReview(tab) {
  const destination=new URL(chrome.runtime.getURL('review.html'))
  try {
    if (!Number.isInteger(tab.id) || new URL(tab.url).protocol!=='https:') throw new Error('Unsupported tab')
    const [source]=await chrome.scripting.executeScript({target:{tabId:tab.id},world:'ISOLATED',
      func:()=>document.location.protocol==='https:' && window.top===window.self})
    if (!source?.result || !source.documentId) throw new Error('No accessible source document')
    destination.hash=new URLSearchParams({tab:String(tab.id),document:source.documentId}).toString()
  } catch {
    destination.hash='unavailable'
  }
  await chrome.tabs.create({url:destination.href})
}

const LOCAL='http://127.0.0.1/*'
const RULES={
  collapsed:['Expandable content','A closed disclosure has a content branch. Check whether the intended answers or instructions should appear in print.'],
  print:['Print style may hide content','An inspectable print rule targets visible source content. Preview or audit a PDF to check the result.'],
  clipped:['Clipped or scrollable content','Some content extends beyond the visible boundary of its container. A PDF may preserve only the visible part.'],
  deferred:['Content may still be loading','The source reports a busy region or a progress indicator. Review the loaded content before saving.'],
  covered:['Content may be obscured','An overlapping positioned element covers a sampled point. It might print differently.'],
  embedded:['Embedded content may need review','Canvas or framed content can be lost when a webpage is saved as a static snapshot. Inspect it before exporting.']
}
const DEFAULT={enabled:false,sites:[],retention:14,limit:150}
const CAP=300
let mutations=Promise.resolve()
function serialized(task) {
  const next=mutations.then(task,task)
  mutations=next.catch(()=>{})
  return next
}
const get=async key=>(await chrome.storage.local.get(key))[key]
const settings=async()=>({...DEFAULT,...await get('settings')})
const writeSettings=value=>chrome.storage.local.set({settings:value})
const siteOf=value=>{
  try {
    const url=new URL(value)
    return url.protocol==='https:'&&!url.port&&!url.username&&!url.password&&
      /^(?:[a-z0-9-]+\.)+[a-z]{2,24}$/.test(url.hostname)&&
      !/\.(?:localhost|local|internal|lan|invalid|home\.arpa)$/.test(url.hostname)?url.origin:null
  } catch {return null}
}
const hostPattern=site=>site+'/*'
const tabKey=id=>'tab-'+id
const tabData=async id=>(await chrome.storage.session.get(tabKey(id)))[tabKey(id)]
const setTab=(id,value)=>chrome.storage.session.set({[tabKey(id)]:value})
const pairing=async()=>(await chrome.storage.session.get('pairing')).pairing
const digest=async value=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value))),
  byte=>byte.toString(16).padStart(2,'0')).join('')

async function badge(id,risks=0) {
  try {
    await chrome.action.setBadgeText({tabId:id,text:risks?String(Math.min(99,risks)):''})
    if(risks) await chrome.action.setBadgeBackgroundColor({tabId:id,color:'#a45c26'})
  } catch {}
}

async function approved(url) {
  const site=siteOf(url)
  const state=await settings()
  return Boolean(site&&state.enabled&&state.sites.includes(site)&&
    await chrome.permissions.contains({origins:[hostPattern(site)]}))
}

async function applySites() {
  const state=await settings()
  const sites=[]
  for (const site of state.sites) {
    if (await chrome.permissions.contains({origins:[hostPattern(site)]})) sites.push(site)
  }
  if (sites.length!==state.sites.length) await writeSettings({...state,sites})
  const current=await chrome.scripting.getRegisteredContentScripts()
  if (current.some(script=>script.id==='paperproof-monitor'))
    await chrome.scripting.unregisterContentScripts({ids:['paperproof-monitor']})
  const patterns=state.enabled?sites.map(hostPattern):[]
  if(patterns.length) await chrome.scripting.registerContentScripts([{id:'paperproof-monitor',matches:patterns,
    js:['monitor.js'],runAt:'document_idle',allFrames:false,persistAcrossSessions:true}])
  for(const tab of await chrome.tabs.query({})) {
    if (!tab.id || tab.incognito) continue
    const site=siteOf(tab.url)
    if (site&&state.enabled&&sites.includes(site)) {
      await chrome.scripting.executeScript({target:{tabId:tab.id},files:['monitor.js']}).catch(()=>{})
    } else {
      await chrome.tabs.sendMessage(tab.id,{kind:'monitor-stop'},{frameId:0}).catch(()=>{})
      await chrome.storage.session.remove(tabKey(tab.id))
      await badge(tab.id)
    }
  }
}

function retained(rows,state) {
  const cutoff=Date.now()-state.retention*86400000
  return rows.filter(row=>row.updated>=cutoff).sort((a,b)=>b.updated-a.updated).slice(0,state.limit)
}
async function history() {
  const rows=(await get('history'))||[]
  const keep=retained(rows,await settings())
  if(keep.length!==rows.length) await chrome.storage.local.set({history:keep})
  return keep
}
async function store(rows) {await chrome.storage.local.set({history:retained(rows,await settings())})}

async function fromMonitor(message,sender) {
  const id=sender.tab?.id
  if (!id || sender.tab.incognito || sender.frameId!==0 || !sender.documentId ||
      !siteOf(sender.url) || !await approved(sender.url)) return {allowed:false}
  if(message.kind==='monitor-authorize') return {allowed:true}
  const url=new URL(sender.url)
  const active=await chrome.tabs.get(id).catch(()=>null)
  if(!active || active.url!==sender.url) return {allowed:false}
  const prior=await tabData(id)
  if(message.kind==='monitor-print') {
    if(prior?.blocked||!['beforeprint','afterprint'].includes(message.phase)) return {}
    await setTab(id,{...prior,site:url.origin,document:sender.documentId,
      print:{phase:message.phase,time:Date.now()}})
    return {}
  }
  if(message.blocked) {
    await setTab(id,{site:url.origin,document:sender.documentId,blocked:true,riskIds:[]})
    await badge(id)
    return {}
  }
  const risks=(Array.isArray(message.risks)?message.risks:[]).filter(item=>Object.hasOwn(RULES,item.kind)&&
    Number.isInteger(item.count)&&item.count>0&&item.count<=99&&/^[a-z][a-z0-9-]{0,19}$/.test(item.element)).slice(0,6)
  const page=await digest(url.origin+url.pathname)
  const signature=JSON.stringify(risks)
  const time=Date.now()
  const rows=await history()
  const ids=[]
  let changed=false
  for (const {kind,count,element} of risks) {
    const key=page+'-'+kind
    const old=rows.find(row=>row.id===key)
    ids.push(key)
    if (!old && prior?.page===page && prior.signature===signature) continue
    if (old?.count===count && old.element===element) continue
    const [label,reason]=RULES[kind]
    const row={id:key,kind:'risk',site:url.origin,label,reason,count,element,created:old?.created??time,
      updated:time,review:'unreviewed',verification:'unverified',recovery:'not run'}
    if(old) rows.splice(rows.indexOf(old),1)
    rows.push(row)
    changed=true
  }
  if (changed) await store(rows)
  await setTab(id,{site:url.origin,document:sender.documentId,riskIds:ids,
    page,signature,
    print:prior?.document===sender.documentId?prior.print:undefined,
    count:risks.length,nodes:Math.min(500,Number(message.nodes)||0),ms:Math.min(500,Number(message.ms)||0),
    limited:Boolean(message.limited),scanned:time})
  await badge(id,risks.length)
  return {}
}

async function localRequest(suffix,body) {
  const config=await pairing()
  if(!config) throw new Error('Pair PaperProof with the local app in the side panel first.')
  const base='http://127.0.0.1:'+config.port
  let response
  try {
    response=await fetch(base+'/api/extension/'+suffix,{method:'POST',body,credentials:'omit',redirect:'error',
      cache:'no-store',headers:{Authorization:'Bearer '+config.key,...(body?{'Content-Type':'text/html'}:{})},
      signal:AbortSignal.timeout(7000)})
  } catch {
    throw new Error('The local app is unavailable or Chrome blocked the connection. Start the paired app and retry.')
  }
  if(response.status===401||response.status===403) throw new Error('Pairing was refused. Check the extension ID, port and current session key.')
  if(!response.ok) {
    const details=await response.json().catch(()=>null)
    throw new Error(typeof details?.detail==='string'?details.detail:'The local app declined the request.')
  }
  return {base,result:await response.json()}
}

async function checkPending(includeCompleted=false) {
  if(!await pairing()) return
  const rows=await history()
  let changed=false
  for (const row of rows.filter(row=>row.kind==='audit'&&(row.verification==='queued'||row.verification==='running'||
    includeCompleted&&row.verification==='completed')).slice(0,6)) {
    let state
    try {state=(await localRequest('status/'+row.job)).result} catch {break}
    if(state.state===row.verification && state.confirmed===row.confirmed &&
      (state.recovery??'not run')===row.recovery && state.candidate===row.candidate) continue
    row.verification=state.state
    row.updated=Date.now()
    row.match=state.match
    row.sections=state.sections
    row.unresolved=state.unresolved
    row.verified=state.verified
    row.confirmed=state.confirmed
    row.recovery=state.recovery??'not run'
    row.candidate=state.candidate
    changed=true
  }
  if(changed) await store(rows)
}

function siteList(value) {return value.filter(site=>siteOf(site)===site).slice(0,30)}
async function fromPage(message,sender) {
  const page=new URL(sender.url).pathname
  if(message.kind==='export-approved') {
    if(page!=='/review.html' || typeof message.html!=='string' ||
      new TextEncoder().encode(message.html).length>2_000_000 || !siteOf(message.site)) throw new Error('The approved snapshot is invalid.')
    const {base,result}=await localRequest('export',message.html)
    if(!/^[0-9a-f]{32}$/.test(result.id)) throw new Error('The local app did not return a valid job.')
    await serialized(async()=>{
      const rows=await history()
      const now=Date.now()
      rows.push({id:result.id,job:result.id,base,kind:'audit',site:siteOf(message.site),
        label:String(message.title||'Approved export').slice(0,120),created:now,updated:now,
        verification:'queued',review:'unreviewed',recovery:'not run'})
      await store(rows)
    })
    await chrome.tabs.create({url:base+'/#review/'+result.id})
    return {job:result.id}
  }
  if(!['/panel.html','/inbox.html'].includes(page)) throw new Error('The extension request is unavailable.')
  if(message.kind==='capture') {
    const tab=await chrome.tabs.get(message.tab).catch(()=>null)
    if(!tab || !tab.active || tab.incognito) throw new Error('Select the intended source tab first.')
    await openReview(tab)
    return {}
  }
  return serialized(async()=>{
    const config=await settings()
    switch(message.kind) {
      case 'site-update': {
        const site=siteOf(message.site)
        if(!site) throw new Error('Choose a supported public HTTPS website.')
        if(message.enabled&&!config.sites.includes(site)&&config.sites.length>=30)
          throw new Error('Remove an approved site before adding another.')
        if(message.enabled && !await chrome.permissions.contains({origins:[hostPattern(site)]}))
          throw new Error('Chrome did not grant access to this website.')
        config.sites=siteList(message.enabled?[...new Set([...config.sites,site])]:config.sites.filter(s=>s!==site))
        if(message.enabled) config.enabled=true
        await writeSettings(config)
        if(!message.enabled) await chrome.permissions.remove({origins:[hostPattern(site)]}).catch(()=>false)
        await applySites()
        return {}
      }
      case 'preferences':
        if(typeof message.enabled==='boolean') config.enabled=message.enabled
        if(Number.isInteger(message.retention)) config.retention=Math.min(90,Math.max(1,message.retention))
        if(Number.isInteger(message.limit)) config.limit=Math.min(CAP,Math.max(10,message.limit))
        await writeSettings(config)
        await history()
        await applySites()
        return {}
      case 'connect':
        if(!Number.isInteger(message.port)||message.port<1025||message.port>65535||
           !/^[A-Za-z0-9+/=_-]{32,128}$/.test(message.key) ||
           !await chrome.permissions.contains({origins:[LOCAL]})) throw new Error('Enter the local app port and current pairing key.')
        await chrome.storage.session.set({pairing:{port:message.port,key:message.key}})
        return {}
      case 'disconnect':
        await chrome.storage.session.remove('pairing')
        await chrome.permissions.remove({origins:[LOCAL]}).catch(()=>false)
        return {}
      case 'inbox-edit': {
        const rows=await history()
        if(message.action==='clear') await store([])
        else if(message.action==='delete') await store(rows.filter(row=>row.id!==message.id))
        else if(['reviewed','dismissed','unreviewed'].includes(message.action)) {
          const row=rows.find(row=>row.id===message.id)
          if(row) {row.review=message.action;await store(rows)}
        }
        return {}
      }
      case 'inbox':
      case 'panel': {
        const id=Number.isInteger(message.tab)?message.tab:null
        const tab=id?await chrome.tabs.get(id).catch(()=>null):null
        return {settings:config,site:tab?.incognito?null:siteOf(tab?.url),scan:tab?await tabData(id):null,
          manual:Boolean(tab&&!tab.incognito&&tab.url?.startsWith('https://')),
          connected:Boolean(await pairing()),rows:await history()}
      }
      case 'refresh-audits':
        await checkPending(true)
        return {}
      default: throw new Error('Unknown PaperProof command.')
    }
  })
}

chrome.runtime.onMessage.addListener((message,sender,respond)=>{
  if(!message||typeof message.kind!=='string') return
  const internal=sender.id===chrome.runtime.id&&sender.url?.startsWith(chrome.runtime.getURL(''))
  const work=internal?fromPage(message,sender):sender.id===chrome.runtime.id&&
    message.kind.startsWith('monitor-')?serialized(()=>fromMonitor(message,sender)):null
  if(!work) return
  work.then(value=>respond({ok:true,...value}),error=>respond({ok:false,error:String(error.message||error).slice(0,240)}))
  return true
})
chrome.action.onClicked.addListener(tab=>{void chrome.sidePanel.open({windowId:tab.windowId}).catch(()=>{})})
chrome.tabs.onUpdated.addListener((id,change)=>{
  if(change.status==='loading'||change.url) {void chrome.storage.session.remove(tabKey(id));void badge(id)}
})
chrome.tabs.onRemoved.addListener(id=>{void chrome.storage.session.remove(tabKey(id))})
chrome.permissions.onRemoved.addListener(()=>{void serialized(applySites)})
function initialize() {
  void chrome.storage.local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'})
  void serialized(async()=>{await applySites();await history()})
  void chrome.alarms.create('paperproof-history',{periodInMinutes:.5})
}
chrome.runtime.onInstalled.addListener(initialize)
chrome.runtime.onStartup.addListener(initialize)
chrome.alarms.onAlarm.addListener(alarm=>{
  if(alarm.name==='paperproof-history') void serialized(async()=>{await history();await checkPending(true)})
})
