const el=id=>document.getElementById(id)
const panel=document.body.dataset.view==='panel'
const kind=panel?'panel':'inbox'
let data, tab, siteSignature

async function ask(kind,fields={}) {
  const reply=await chrome.runtime.sendMessage({kind,...fields})
  if(!reply?.ok) throw new Error(reply?.error||'PaperProof is unavailable.')
  return reply
}
function say(text='') {el('notice').textContent=text}
function node(tag,text='',className='') {
  const e=document.createElement(tag)
  e.textContent=text
  if(className)e.className=className
  return e
}
const oneOf=(n,one,many)=>n===1?one:many
function link(text,href) {
  const a=node('a',text)
  a.href=href
  a.target='_blank'
  a.rel='noopener'
  return a
}
function button(text,action,className='quiet') {
  const b=node('button',text,className)
  b.type='button'
  b.addEventListener('click',()=>void perform(action))
  return b
}
function update(row,action) {return ask('inbox-edit',{id:row.id,action})}

function card(row,detail=false) {
  const article=node('article','','card '+row.kind)
  const time=new Date(row.updated).toLocaleString()
  const status=row.kind==='risk'?'Possible risk · No PDF compared':
    row.verification==='completed'?(row.verified?'PDF audit complete':'PDF comparison stopped'):
    row.verification==='failed'?'PDF export failed':'Local PDF export '+row.verification
  article.append(node('span',status,'stamp'),node('h3',row.label),
    node('small',row.site+' · '+time+(detail?' · Historical record':'')))
  if(row.kind==='risk') {
    article.append(node('p',row.reason),node('p',row.count+' sampled '+oneOf(row.count,'element','elements')+
      ' · example markup <'+row.element+'>'))
    if(!detail) article.append(link('Review finding ↗','inbox.html#'+encodeURIComponent(row.id)))
  } else {
    if(row.verification==='completed') {
      article.append(node('p',row.verified?
        `${row.sections} ${oneOf(row.sections,'section needs','sections need')} review. ${row.unresolved} unresolved items. ${row.match==='uncertain'?'Source pairing is uncertain.':''}`:
        'Verification stopped before comparing content.'))
      if(row.confirmed) article.append(node('p',row.confirmed+' '+oneOf(row.confirmed,'section confirmed','sections confirmed')+' by a reviewer.'))
    }
    article.append(link(row.verification==='completed'?'Open PDF findings ↗':'Open local export ↗',
      row.base+'/#review/'+row.job))
    if(row.candidate&&row.recovery==='completed') {
      const recovery=node('p')
      recovery.append(link('Open regenerated audit ↗',row.base+'/#review/'+row.candidate))
      article.append(recovery)
    }
  }
  if(detail) {
    article.append(node('p','Review: '+row.review+' · Verification: '+row.verification+' · Recovery: '+row.recovery))
    const actions=node('div','','actions')
    actions.append(button(row.review==='reviewed'?'Mark unreviewed':'Mark reviewed',()=>update(row,row.review==='reviewed'?'unreviewed':'reviewed')),
      button(row.review==='dismissed'?'Restore':'Dismiss',()=>update(row,row.review==='dismissed'?'unreviewed':'dismissed')),
      button('Delete',()=>update(row,'delete'),'danger'))
    article.append(actions)
  }
  return article
}

function renderPanel() {
  const {site,scan,settings,rows,connected}=data
  const permitted=site&&settings.sites.includes(site)
  const active=permitted&&settings.enabled
  const current=scan?.site===site?scan:null
  const items=rows.filter(row=>current?.riskIds?.includes(row.id))
  el('source').textContent=site||(data.manual?'Manual capture is available on this HTTPS page.':'Open PaperProof from a supported HTTPS page.')
  el('mode').textContent=active?'Monitoring this site':permitted?'Monitoring paused':'Monitoring off for this site'
  el('headline').textContent=current?.blocked?'Monitoring skipped':items.length?
    items.length+' potential '+oneOf(items.length,'risk','risks'):'Print integrity'
  el('monitor').hidden=!site
  el('monitor').textContent=permitted?'Remove site access':'Monitor this site'
  el('capture').disabled=!tab?.id||!data.manual
  el('monitor-state').textContent=current?.blocked?'This page has signs of sensitive, account, or private content. No content was stored.':
    !active?'Automatic inspection is disabled here.':
    !current?.scanned?'Waiting for the supported document to load.':
    items.length?'These signals need a PDF audit or print preview to establish what was lost.':
    current.count?'This inspection found signals whose inbox records have been cleared.':
    'No potential risks were found in the inspected area. A PDF audit can still find missing content.'
  el('risks').replaceChildren(...items.map(row=>card(row)))
  el('native').textContent=current?.print?
    'Chrome signaled a print preview or print event. Choose a saved PDF in the local app to audit its actual contents.':
    current?.limited?'Inspection reached its sampling limit.':''
  el('audits').replaceChildren(...rows.filter(row=>row.kind==='audit'&&row.review!=='dismissed').slice(0,3).map(row=>card(row)))
  if(!el('audits').childElementCount) el('audits').append(node('p','Approved exports appear here.'))
  el('enabled').checked=settings.enabled
  if(document.activeElement!==el('days')) el('days').value=settings.retention
  if(document.activeElement!==el('limit')) el('limit').value=settings.limit
  el('disconnect').hidden=!connected
  el('connection').textContent=connected?'Pairing key stored for this Chrome session. The local app must be running.':'Local app pairing is off.'
  const signature=settings.sites.join(',')
  if(siteSignature!==signature) {
    siteSignature=signature
    el('sites').replaceChildren(...settings.sites.map(site=>{
      const li=node('li',site)
      li.append(button('Remove',()=>ask('site-update',{site,enabled:false})))
      return li
    }))
    if(!settings.sites.length) el('sites').append(node('li','No approved sites.'))
  }
}

function renderInbox() {
  const focus=location.hash.slice(1)
  const selected=data.rows.find(row=>row.id===focus)
  el('selected').hidden=!selected
  el('selected').replaceChildren(...(selected?[card(selected,true)]:[]))
  const query=el('search').value.trim().toLowerCase()
  const rows=data.rows.filter(row=>(!el('kind').value||row.kind===el('kind').value)&&
    (!el('review').value||row.review===el('review').value)&&
    (!query||[row.site,row.label,row.reason].filter(Boolean).join(' ').toLowerCase().includes(query)))
  el('result-count').textContent=rows.length+' '+oneOf(rows.length,'record','records')
  el('records').replaceChildren(...rows.map(row=>card(row,true)))
  if(!rows.length) el('records').append(node('p','No matching records.'))
}
async function refresh() {
  if(panel) [tab]=await chrome.tabs.query({active:true,currentWindow:true})
  data=await ask(kind,{tab:tab?.id})
  if(panel) renderPanel()
  else renderInbox()
}
async function perform(action) {
  try {await action();say();await refresh()} catch(error){say(error.message)}
}
function bind(id,event,handler) {el(id).addEventListener(event,handler)}
bind('refresh','click',()=>void perform(()=>ask('refresh-audits')))
if(panel) {
  el('extension-id').textContent=chrome.runtime.id
  bind('monitor','click',()=>{
    const site=data?.site
    if(!site) return
    if(data.settings.sites.includes(site)) {void perform(()=>ask('site-update',{site,enabled:false}));return}
    if(data.settings.sites.length>=30) {say('Remove an approved site before adding another.');return}
    const grant=chrome.permissions.request({origins:[site+'/*']})
    void perform(async()=>{
      if(!await grant) throw new Error('Site access was declined.')
      await ask('site-update',{site,enabled:true})
    })
  })
  bind('capture','click',()=>void perform(()=>ask('capture',{tab:tab?.id})))
  bind('enabled','change',()=>void perform(()=>ask('preferences',{enabled:el('enabled').checked})))
  bind('retention','submit',event=>{
    event.preventDefault()
    void perform(()=>ask('preferences',{retention:Number(el('days').value),limit:Number(el('limit').value)}))
  })
  bind('pair','submit',event=>{
    event.preventDefault()
    const grant=chrome.permissions.request({origins:['http://127.0.0.1/*']})
    const key=el('key').value.trim()
    el('key').value=''
    void perform(async()=>{
      if(!await grant) throw new Error('Chrome declined loopback access.')
      await ask('connect',{port:Number(el('port').value),key})
    })
  })
  bind('disconnect','click',()=>void perform(()=>ask('disconnect')))
  chrome.tabs.onActivated.addListener(()=>void refresh().catch(error=>say(error.message)))
  setInterval(()=>void refresh().catch(error=>say(error.message)),2500)
} else {
  for(const id of ['search','kind','review']) bind(id,'input',()=>{if(data)renderInbox()})
  bind('clear','click',()=>{
    if(confirm('Clear all extension inbox metadata? The local app keeps its approved source and PDF files.'))
      void perform(()=>ask('inbox-edit',{action:'clear'}))
  })
  addEventListener('hashchange',()=>{if(data)renderInbox()})
}
void refresh().catch(error=>say(error.message))
