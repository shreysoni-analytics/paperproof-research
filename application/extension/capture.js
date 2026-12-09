(() => {
  'use strict'

  const tags = new Set('article section main header footer aside nav address h1 h2 h3 h4 h5 h6 p div span blockquote pre code samp kbd q strong b em i u s sup sub small mark abbr time cite dfn bdi bdo ul ol li dl dt dd table caption thead tbody tfoot tr th td details summary figure figcaption a br hr'.split(' '))
  const controls = new Set('form input textarea select option optgroup datalist output meter progress label button'.split(' '))
  const omitted = new Set('script link style template noscript meta base iframe frame object embed svg math canvas video audio picture img source track portal fencedframe'.split(' '))
  const count = {visited:0, elements:0, characters:0, expanded:0, collapsed:0, hidden:0, controls:0, unsupported:0, skippedLinks:0, redactions:0, truncated:false}
  const LIMIT = {visited:6500,elements:2300,characters:120000,depth:32}
  const redactPatterns = [
    /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi,
    /\b(?:[0-9][ -]?){12,18}[0-9]\b/g,
    /\b(?:bearer\s+)[a-z0-9._~+\/-]{8,}={0,3}/gi,
    /\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{7,}\.[A-Za-z0-9_-]{7,}\b/g,
    /\b(?:password|passcode|authorization|api[ -]?key|access[ -]?token|refresh[ -]?token|session[ _-]?(?:id|token)?|secret|booking[ -]?(?:reference|code)|confirmation[ -]?(?:code|number)|reservation[ -]?(?:code|number))\s*[:=]\s*[^\s<>,;]{3,}/gi,
  ]
  const safeColor = /^(?:transparent|rgba?\([\d., %]+\))$/
  const protectedPath = /(?:^|\/)(?:login|log-in|signin|sign-in|logout|auth|oauth|account|profile|password|session|token|checkout|payment|manage-booking|reservation)(?:\/|$)/i

  function redact(value) {
    return redactPatterns.reduce((text, pattern) => text.replace(pattern, () => {
      count.redactions += 1
      return '[redacted]'
    }), value)
  }

  function visible(element, computed) {
    return !element.hidden && element.getAttribute('aria-hidden') !== 'true' &&
      computed.display !== 'none' && computed.visibility !== 'hidden' && computed.visibility !== 'collapse' &&
      computed.opacity !== '0' && computed.contentVisibility !== 'hidden' &&
      !/^(?:inset\(50%\)|rect\(0px, 0px, 0px, 0px\))$/.test(computed.clipPath) &&
      !(computed.clip === 'rect(0px, 0px, 0px, 0px)')
  }

  function appearance(computed) {
    const result = {}
    if (safeColor.test(computed.color)) result.color = computed.color
    if (safeColor.test(computed.backgroundColor) && computed.backgroundColor !== 'rgba(0, 0, 0, 0)') result.background = computed.backgroundColor
    if (/^(?:italic|oblique|normal)$/.test(computed.fontStyle)) result.fontStyle = computed.fontStyle
    if (/^[1-9]00$/.test(computed.fontWeight)) result.fontWeight = computed.fontWeight
    if (/^(?:start|end|left|right|center|justify)$/.test(computed.textAlign)) result.align = computed.textAlign
    const size = Number.parseFloat(computed.fontSize)
    if (Number.isFinite(size)) result.size = Math.round(Math.min(52,Math.max(9,size)))
    if (computed.textDecorationLine==='underline' || computed.textDecorationLine==='line-through') result.decoration=computed.textDecorationLine
    return result
  }

  function linkDestination(element) {
    const href = element.getAttribute('href')
    if (!href) return undefined
    try {
      const url = new URL(href,document.baseURI)
      const labels = url.hostname.split('.')
      if (url.protocol !== 'https:' || url.username || url.password || url.port || url.search || url.hash ||
          labels.length<2 || !/^[a-z]{2,24}$/.test(labels.at(-1)) ||
          /\.(?:local|localhost|internal|lan|test|invalid|home\.arpa)$/.test(url.hostname) ||
          !/^\/(?:[a-z0-9._~\/-]{0,220})$/i.test(url.pathname) || protectedPath.test(url.pathname) ||
          url.pathname.split('/').some(segment => /[a-z0-9]{24}/i.test(segment) || /^\d{7,}$/.test(segment))) {
        count.skippedLinks += 1
        return undefined
      }
      return url.origin+url.pathname
    } catch {
      count.skippedLinks += 1
      return undefined
    }
  }

  function text(node) {
    const input = node.nodeValue ?? ''
    const available = LIMIT.characters-count.characters
    if (available<=0) {count.truncated=true;return null}
    if (input.length>available) {count.truncated=true;return null}
    const value = redact(input)
    count.characters += input.length
    return value ? {text:value} : null
  }

  function interfaceKind(element) {
    if (element.matches('search,[role="search"],form:has(input[type="search"])')) return 'search'
    if (element.matches('nav,[role="navigation"],[role="banner"],[role="contentinfo"],[role="complementary"]')) return 'navigation'
    if (element.matches('button,[role="button"],a[href^="#"]')) {
      const label=(element.textContent??'').replace(/\s+/g,' ').trim()
      if (/^skip to\s+(?:main |page )?(?:content|navigation|search)\b/i.test(label)) return 'accessibility'
      if (/^(?:search|close|open menu|toggle navigation|expand all|collapse all)$/i.test(label)) return 'control'
      if (!element.hasAttribute('aria-expanded')) return 'interactive'
    }
    return undefined
  }

  function visit(node,depth) {
    if (++count.visited>LIMIT.visited || depth>LIMIT.depth || count.elements>=LIMIT.elements || count.truncated) {
      count.truncated=true
      return null
    }
    if (node.nodeType===Node.TEXT_NODE) return text(node)
    if (node.nodeType!==Node.ELEMENT_NODE) return null

    const original = node.localName.toLowerCase()
    if (node.namespaceURI!=='http://www.w3.org/1999/xhtml' || omitted.has(original)) {count.unsupported++;return null}
    const computed = getComputedStyle(node)
    if (!visible(node,computed)) {count.hidden++;return null}
    if (node.isContentEditable) {count.controls++;return null}

    const button=node.matches('button,[role="button"]')
    const expanded=node.getAttribute('aria-expanded')
    const disclosureButton=node.matches('button,a,[role="button"]') && /^(?:true|false)$/.test(expanded??'')
    // A visible label can be document content, for example the text of a to-do
    // next to a checkbox. Only its text and inert children survive; field state
    // and the link from the label to its control never enter the snapshot.
    const inertLabel=original==='label'
    if (controls.has(original) && !button && !inertLabel) {count.controls++;return null}
    if (node.shadowRoot) {count.unsupported++;return null}
    if (original.includes('-')) {count.unsupported++;return null}

    let children = node.childNodes
    if (original==='details') {
      if (node.open) count.expanded++
      else {
        count.collapsed++
        children=[...node.children].filter(child=>child.localName==='summary').slice(0,1)
      }
    } else if (disclosureButton) {
      if (expanded==='true') count.expanded++
      else count.collapsed++
    }

    const tag = disclosureButton||inertLabel?'span':button?'div':tags.has(original)?original:'div'
    const attrs = {}
    const ui=interfaceKind(node)
    if (ui) attrs.ui=ui
    if (disclosureButton) attrs.disclosure=expanded==='true'?'open':'closed'
    if (node.matches('[role="heading"]')) {
      const level=node.getAttribute('aria-level')
      if (/^[1-6]$/.test(level??'')) attrs.headingLevel=level
    }
    if (tag==='details' && node.open) attrs.open=true
    if (tag==='a') {
      const destination=linkDestination(node)
      if (destination) attrs.href=destination
    }
    if (tag==='th' || tag==='td') {
      for (const attr of ['rowspan','colspan']) {
        const val=node.getAttribute(attr)
        if (val && /^[1-9][0-9]?$/.test(val)) attrs[attr]=val
      }
      const scope=node.getAttribute('scope')
      if (tag==='th' && /^(?:col|row|colgroup|rowgroup)$/.test(scope??'')) attrs.scope=scope
    }
    if (tag==='ol') {
      const start=node.getAttribute('start')
      if (start && /^-?[0-9]{1,3}$/.test(start)) attrs.start=start
      if (node.reversed) attrs.reversed=true
    }
    const dir=node.getAttribute('dir')
    if (/^(?:ltr|rtl|auto)$/.test(dir??'')) attrs.dir=dir

    count.elements++
    const parts=[]
    for(const child of children) {
      const result=visit(child,depth+1)
      if (result) parts.push(result)
      if (count.truncated) break
    }
    if (original==='a' && !attrs.href) return {tag:'span',parts,attrs,style:appearance(computed)}
    return {tag,parts,attrs,style:appearance(computed)}
  }

  if (location.protocol!=='https:' || !document.body || window.top!==window.self) {
    return {error:'Choose an ordinary HTTPS webpage in the main tab.'}
  }
  const title=document.title.slice(0,200)
  const shown=element=>{
    for(let parent=element; parent; parent=parent.parentElement) {
      if(!visible(parent,getComputedStyle(parent))) return false
    }
    return true
  }
  const gates=document.querySelectorAll('input[type=password],iframe[src*="recaptcha" i],iframe[src*="hcaptcha" i],iframe[src*="challenges.cloudflare" i]')
  if (/^(?:just a moment|access denied|verify (?:you are|that you(?:’|')?re) human|attention required|security check|captcha|sign[ -]?in|log[ -]?in|check ?out)(?:$|\s*[-:|!.…])/i.test(title.trim()) ||
      [...gates].slice(0,40).some(shown)) {
    return {error:'This page looks like an access check, sign-in or payment screen. Complete ordinary browsing first and capture only the document you are authorized to save.'}
  }

  const primary=[...document.querySelectorAll('main,[role="main"],article')].slice(0,40).find(shown) || document.body
  if (!shown(primary)) return {error:'The main document region is not visibly available to capture.'}
  const rootStyle=appearance(getComputedStyle(primary))
  for(let ancestor=primary.parentElement; !rootStyle.background && ancestor; ancestor=ancestor.parentElement) {
    rootStyle.background=appearance(getComputedStyle(ancestor)).background
  }
  if (!rootStyle.background && /^dark\b/.test(getComputedStyle(primary).colorScheme)) rootStyle.background='rgb(28, 30, 26)'
  const nodes=[]
  for(const child of primary.childNodes) {
    const result=visit(child,0)
    if (result) nodes.push(result)
    if (count.truncated) break
  }
  return {version:1,title:redact(title)||'Captured webpage',origin:location.origin,nodes,count,rootStyle,
    scope:primary===document.body?'document body':'main document region',capturedAt:new Date().toISOString()}
})()
