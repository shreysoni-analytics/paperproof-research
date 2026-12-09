const TAGS = new Set('article section main header footer aside nav address h1 h2 h3 h4 h5 h6 p div span blockquote pre code samp kbd q strong b em i u s sup sub small mark abbr time cite dfn bdi bdo ul ol li dl dt dd table caption thead tbody tfoot tr th td details summary figure figcaption a br hr'.split(' '))
const VOID = new Set(['br','hr'])
const ESCAPE = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}
const escape = value => String(value).replace(/[&<>"']/g,char=>ESCAPE[char])
const SAFE_COLOR = /^(?:transparent|rgba?\([\d., %]+\))$/
const POLICY = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
const PAGE_STYLE = `:root{color-scheme:light}body{margin:24px;color:#222;background:#fff;font:16px/1.5 Arial,sans-serif;overflow-wrap:anywhere}
main{max-width:76ch;margin:auto}h1,h2,h3,h4,h5,h6{line-height:1.2}nav,aside,footer,header{margin-block:1em}p{margin-block:.65em}
table{border-collapse:collapse;max-width:100%;margin-block:.85em}th,td{border:1px solid #bcbdb7;padding:.45em .65em;vertical-align:top}
caption{font-weight:bold;text-align:left;padding:.45em 0}a{color:#23578a;text-decoration:underline}pre{white-space:pre-wrap}
details{margin-block:.65em}summary{font-weight:600}blockquote{border-inline-start:2px solid #aaa;margin-inline:1em;padding-inline-start:.8em}`

function captureMetadata(capture) {
  const scope=capture.scope==='document body'?'body':'main'
  const value=key=>{
    const count=capture.count?.[key]
    return Number.isInteger(count)?Math.min(6500,Math.max(0,count)):0
  }
  return `${scope};open=${value('expanded')};closed=${value('collapsed')};hidden=${value('hidden')};unsupported=${value('unsupported')}`
}

function scrub(value,phrases) {
  return phrases.reduce((text,phrase)=>{
    const literal=phrase.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')
    return text.replace(new RegExp(literal,'gi'),'[redacted]')
  },String(value))
}

function styleText(style={}) {
  const rules=[]
  if (SAFE_COLOR.test(style.color)) rules.push(`color:${style.color}`)
  if (SAFE_COLOR.test(style.background)) rules.push(`background-color:${style.background}`)
  if (/^(italic|oblique|normal)$/.test(style.fontStyle)) rules.push(`font-style:${style.fontStyle}`)
  if (/^[1-9]00$/.test(style.fontWeight)) rules.push(`font-weight:${style.fontWeight}`)
  if (/^(start|end|left|right|center|justify)$/.test(style.align)) rules.push(`text-align:${style.align}`)
  if (Number.isInteger(style.size) && style.size>=9 && style.size<=52) rules.push(`font-size:${style.size}px`)
  if (/^(underline|line-through)$/.test(style.decoration)) rules.push(`text-decoration-line:${style.decoration}`)
  return rules.length?` style="${escape(rules.join(';'))}"`:''
}

function publicLink(href) {
  if (typeof href!=='string'||href.length>500) return ''
  try {
    const url=new URL(href)
    if (url.protocol!=='https:'||url.username||url.password||url.port||url.search||url.hash||
        !/^(?:[a-z0-9-]+\.)+[a-z]{2,24}$/.test(url.hostname)||
        /\.(?:local|localhost|internal|lan|test|invalid|home\.arpa)$/.test(url.hostname)||
        !/^\/(?:[a-z0-9._~\/-]{0,220})$/i.test(url.pathname)||
        /(?:^|\/)(?:login|log-in|signin|sign-in|logout|auth|oauth|account|profile|password|session|token|checkout|payment|manage-booking|reservation)(?:\/|$)/i.test(url.pathname)||
        url.pathname.split('/').some(segment=>/[a-z0-9]{24}/i.test(segment)||/^\d{7,}$/.test(segment))) return ''
    return url.origin+url.pathname
  } catch { return '' }
}

export function textOf(node) {
  if (typeof node.text==='string') return node.text
  return (node.parts??[]).map(textOf).join(/^(?:pre|p|div|main|section|article|li|td|th|tr|h[1-6])$/.test(node.tag)?' ':'')
}

function containsAcrossNodes(node,phrases) {
  if ((node.parts??[]).length<2 || !phrases.length) return false
  const parts=node.parts.map(part=>textOf(part).toLowerCase())
  return ['', ' '].some(separator=>{
    let cursor=0
    const spans=parts.map(part=>{
      const span=[cursor,cursor+part.length]
      cursor=span[1]+separator.length
      return span
    })
    const text=parts.join(separator)
    return phrases.some(phrase=>{
      const value=phrase.toLowerCase()
      let index=text.indexOf(value)
      while(index!==-1){
        if (!spans.some(([start,end])=>index>=start && index+value.length<=end)) return true
        index=text.indexOf(value,index+1)
      }
      return false
    })
  })
}

function exportNode(node,options,path) {
  const {phrases,withLinks,preview,excluded}=options
  if (excluded.has(path)) return ''
  if (typeof node.text==='string') return escape(scrub(node.text,phrases))
  const tag=TAGS.has(node.tag)?node.tag:'div'
  const attrs=node.attrs??{}
  let attributes=''
  if (/^(search|navigation|accessibility|control|interactive)$/.test(attrs.ui??'')) attributes+=` data-paperproof-ui="${attrs.ui}"`
  if (/^(open|closed)$/.test(attrs.disclosure??'')) attributes+=` data-paperproof-disclosure="${attrs.disclosure}"`
  if (/^[1-6]$/.test(attrs.headingLevel??'')) attributes+=` role="heading" aria-level="${attrs.headingLevel}"`
  if (tag==='details' && attrs.open===true) attributes+=' open'
  if (tag==='ol' && attrs.reversed===true) attributes+=' reversed'
  if (tag==='ol' && /^-?[0-9]{1,3}$/.test(attrs.start??'')) attributes+=` start="${escape(attrs.start)}"`
  if (tag==='td' || tag==='th') {
    for(const key of ['rowspan','colspan']){
      if (/^[1-9][0-9]?$/.test(attrs[key]??'')) attributes+=` ${key}="${escape(attrs[key])}"`
    }
  }
  if (tag==='th' && /^(col|row|colgroup|rowgroup)$/.test(attrs.scope??'')) attributes+=` scope="${escape(attrs.scope)}"`
  if (/^(ltr|rtl|auto)$/.test(attrs.dir??'')) attributes+=` dir="${escape(attrs.dir)}"`
  let name=tag
  if (tag==='a') {
    const dest=withLinks?publicLink(attrs.href):''
    if (dest && scrub(dest,phrases)===dest && !preview) attributes+=` href="${escape(dest)}" rel="noreferrer noopener"`
    else name='span'
  }
  if (VOID.has(name)) return `<${name}>`
  const children=containsAcrossNodes(node,phrases)?'[redacted]':(node.parts??[]).map((part,index)=>exportNode(part,options,`${path}.${index}`)).join('')
  return `<${name}${attributes}${styleText(node.style)}>${children}</${name}>`
}

export function createSnapshot(capture,{excluded=new Set(),redactions=[],withLinks=false,preview=false}={}) {
  const phrases=redactions.map(x=>x.trim()).filter(Boolean).slice(0,30)
  const title=escape(scrub(capture.title,phrases))
  const options={phrases,withLinks,preview,excluded:new Set([...excluded].map(String))}
  const body=capture.nodes.map((node,index)=>exportNode(node,options,String(index))).join('\n')
  return `<!doctype html>\n<html><head><meta charset="utf-8"><meta name="paperproof-capture-v1" content="${captureMetadata(capture)}"><meta http-equiv="Content-Security-Policy" content="${escape(POLICY)}"><title>${title}</title><style>${PAGE_STYLE}</style></head><body${styleText(capture.rootStyle)}><main>${body}</main></body></html>\n`
}

export function redactText(value,phrases) { return scrub(value,phrases) }

export function sectionsOf(capture,limit=180) {
  const options=[]
  function walk(node,path,depth) {
    if(options.length>=limit || typeof node.text==='string'&&depth>0) return
    if(depth===0 || /^(?:article|section|aside|p|li|tr|dt|dd|h[1-6]|details|blockquote|pre)$/.test(node.tag??'')) {
      const text=textOf(node).replace(/\s+/g,' ').trim()
      if(text) options.push({path,depth,tag:node.tag??'text',text:text.slice(0,115)})
    }
    if (depth>=12) return
    for(const [index,part] of (node.parts??[]).entries()) walk(part,`${path}.${index}`,depth+1)
  }
  capture.nodes.forEach((node,index)=>walk(node,String(index),0))
  return options
}
