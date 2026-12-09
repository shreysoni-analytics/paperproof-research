import {createSnapshot,redactText,sectionsOf} from './snapshot.mjs'

const element=id=>document.getElementById(id)
const input=id=>element(id)
const source=new URLSearchParams(location.hash.slice(1))
const tabId=Number(source.get('tab'))
const documentId=source.get('document')
const canCapture=Number.isInteger(tabId)&&tabId>0&&!!documentId
let capture=null
let finalHtml=''
let excluded=new Set()
let redactions=[]
let sections=[]

function message(text,error=false) {
  const status=element('message')
  status.textContent=text
  status.dataset.error=String(error)
  status.setAttribute('role',error?'alert':'status')
}

function refresh() {
  input('approval').checked=false
  element('save').disabled=true
  element('export-pdf').disabled=true
  element('export-status').textContent=''
  const base={excluded,redactions}
  const reviewWithLinks=createSnapshot(capture,{...base,withLinks:true})
  const parsed=new DOMParser().parseFromString(reviewWithLinks,'text/html')
  const destinations=[...new Set(Array.from(parsed.querySelectorAll('a[href]'),a=>a.getAttribute('href')))].sort()
  element('link-list').hidden=!destinations.length
  element('destinations').replaceChildren(...destinations.map(url=>{
    const row=document.createElement('li')
    row.textContent=url
    return row
  }))
  input('links').disabled=!destinations.length
  finalHtml=input('links').checked?reviewWithLinks:createSnapshot(capture,base)
  element('preview').srcdoc=createSnapshot(capture,{...base,preview:true})
  element('capture-title').textContent=parsed.title
  for(const {section,checked,description} of sections) {
    checked.disabled=[...excluded].some(path=>section.path.startsWith(path+'.'))
    description.textContent=`${section.tag.toUpperCase()} · ${redactText(section.text,redactions)}`
  }
  element('redaction-status').textContent=redactions.length
    ?`${redactions.length} manual redaction ${redactions.length===1?'rule':'rules'} applied. Check the preview.`
    :'Case-insensitive. Review the updated preview.'
  element('undo').hidden=!redactions.length
  element('approval').disabled=!parsed.querySelector('main')?.textContent.trim()
  if (new TextEncoder().encode(finalHtml).byteLength>2_000_000) {
    element('approval').disabled=true
    message('The snapshot exceeds PaperProof’s 2 MB HTML limit. Exclude sections and try again.',true)
  } else if (element('approval').disabled) {
    message('The snapshot contains no supported readable material.',true)
  } else {
    message('Review the captured material before saving.')
  }
}

function showCapture(value) {
  capture=value
  excluded=new Set()
  redactions=[]
  input('links').checked=false
  element('capture-start').hidden=true
  element('review').hidden=false
  element('capture-origin').textContent=`${value.origin} · ${new Date(value.capturedAt).toLocaleString()}`
  const c=value.count
  const counts=[`${c.expanded} expanded, ${c.collapsed} closed`,`${c.hidden} hidden ${c.hidden===1?'region':'regions'} omitted`,
    `${c.controls} controls or form regions omitted`,`${c.unsupported} unsupported elements omitted`,`${c.redactions} automatic redactions`]
  element('counts').textContent=(c.truncated?'Capture limit reached. Some content is outside this snapshot. ':'')+counts.join(' · ')
  const list=sectionsOf(value)
  sections=[]
  element('sections').replaceChildren(...list.map(section=>{
    const label=document.createElement('label')
    const checked=document.createElement('input')
    checked.type='checkbox'
    checked.checked=true
    const description=document.createElement('span')
    description.textContent=`${section.tag.toUpperCase()} · ${section.text}`
    label.className='check'
    label.style.paddingInlineStart=`${Math.min(section.depth,5)*8}px`
    checked.addEventListener('change',()=>{
      if(checked.checked) excluded.delete(section.path)
      else excluded.add(section.path)
      refresh()
    })
    sections.push({section,checked,description})
    label.append(checked,description)
    return label
  }))
  element('section-note').textContent=list.length>=180
    ?'Clearing a checkbox removes that section and its contents. For other material use phrase redaction or discard the capture.'
    :'Clearing a checkbox removes that section and its contents.'
  refresh()
  element('capture-title').tabIndex=-1
  element('capture-title').focus()
}

async function startCapture() {
  const button=element('capture')
  button.disabled=true
  message('Reading the selected Chrome document…')
  try {
    const [result]=await chrome.scripting.executeScript({target:{tabId,documentIds:[documentId]},world:'ISOLATED',files:['capture.js']})
    if (!result?.result || result.documentId!==documentId) throw new Error('Document no longer available')
    if (result.result.error) message(result.result.error,true)
    else showCapture(result.result)
  } catch {
    message('Chrome no longer permits access to this document. Return to the source tab and open PaperProof Capture again.',true)
  } finally {button.disabled=false}
}

function redactPhrase() {
  const phrase=input('phrase').value.trim()
  input('phrase').value=''
  if (!phrase || redactions.length>=30 || redactions.includes(phrase)) return
  redactions.push(phrase)
  refresh()
  input('phrase').focus()
}

element('capture').disabled=!canCapture
if (!canCapture) message('Open an ordinary HTTPS source tab, then click the PaperProof Capture icon in Chrome.',true)
element('capture').addEventListener('click',startCapture)
element('redact').addEventListener('click',redactPhrase)
input('phrase').addEventListener('keydown',event=>{if(event.key==='Enter') redactPhrase()})
element('undo').addEventListener('click',()=>{redactions.pop();refresh();input('phrase').focus()})
input('links').addEventListener('change',refresh)
input('approval').addEventListener('change',()=>{
  element('save').disabled=!input('approval').checked
  element('export-pdf').disabled=!input('approval').checked
})
element('clear').addEventListener('click',()=>{
  capture=null
  finalHtml=''
  excluded.clear()
  redactions.length=0
  sections=[]
  input('phrase').value=''
  element('preview').removeAttribute('srcdoc')
  for(const id of ['capture-title','capture-origin','counts','sections','destinations']) element(id).replaceChildren()
  element('review').hidden=true
  element('capture-start').hidden=false
  message('The capture was discarded from this review tab.')
  element('capture').focus()
})
element('save').addEventListener('click',()=>{
  if(!input('approval').checked||input('approval').disabled||!finalHtml) return
  const url=URL.createObjectURL(new Blob([finalHtml],{type:'text/html;charset=utf-8'}))
  const download=document.createElement('a')
  download.href=url
  download.download=`paperproof-snapshot-${new Date().toISOString().slice(0,10)}.html`
  download.click()
  setTimeout(()=>URL.revokeObjectURL(url),10000)
  message('Download requested. Open the downloaded HTML in PaperProof to continue.')
})
element('export-pdf').addEventListener('click',async()=>{
  if(!input('approval').checked||input('approval').disabled||!finalHtml||!capture)return
  const button=element('export-pdf')
  button.disabled=true
  element('export-status').textContent='Sending the approved snapshot to the local app…'
  try {
    const result=await chrome.runtime.sendMessage({kind:'export-approved',html:finalHtml,site:capture.origin,
      title:element('capture-title').textContent})
    if(!result?.ok) throw new Error(result?.error||'The local export could not be started.')
    element('export-status').textContent='The local export is queued. PaperProof Review will show the result.'
    input('approval').checked=false
    element('save').disabled=true
  } catch(error) {
    element('export-status').textContent=error.message
  } finally {button.disabled=!input('approval').checked||input('approval').disabled}
})
