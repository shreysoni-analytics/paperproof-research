(() => {
  if (globalThis.paperproofMonitor) return
  const MAIN='main,article,[role="main"]'
  const PRIVATE=/(?:^|[.\/_ -])(?:account|login|log-in|signin|sign-in|logout|portal|inbox|mail|banking|wallet|payments?|checkout|booking|reservation|medical-records?|patient|mychart|dashboard|profile|billing|settings|messages|private|my-account|mychart|health-records?|order-history|manage-trip|confirmation)(?=$|[.\/_ -])/i
  const CONTENT='details,section,article,p,li,table,figure,blockquote,h1,h2,h3,h4,[aria-busy],[role="progressbar"],[aria-expanded],div,iframe,canvas'
  const IGNORE='nav,header,footer,aside,dialog,form,[role="navigation"],[role="banner"],[role="contentinfo"],[role="menu"]'
  const BORDER=12
  const NODES=500
  const TIME=22
  let observer, timer, last=0, active=true, lastPrint=0
  const tell=body=>chrome.runtime.sendMessage(body).catch(()=>null)

  function blocked() {
    let pathname
    try {pathname=decodeURIComponent(location.pathname)} catch {return true}
    if (location.protocol!=='https:' || window.top!==window || location.search ||
        location.hash && !/^#[a-zA-Z][\w-]{0,64}$/.test(location.hash) ||
        PRIVATE.test(location.hostname) || PRIVATE.test(pathname) || PRIVATE.test(document.title.slice(0,240))) return true
    return Boolean(document.querySelector('input[type="password"],input[type="email"],input[autocomplete^="cc-" i],input[autocomplete="one-time-code"],[data-user-id],[data-account-id],a[href*="logout" i],a[href*="signout" i],a[href*="sign-out" i],[contenteditable="true"][role="textbox"]'))
  }

  function printRules() {
    const selectors=[]
    let visited=0
    function walk(rules, print=false, depth=0) {
      if (depth>4) return
      for (const rule of rules) {
        if (++visited>180 || selectors.length>=32) return
        if (rule.type===CSSRule.MEDIA_RULE) {
          if (/\bprint\b/i.test(rule.conditionText) && !/\bnot\s+print\b/i.test(rule.conditionText)) walk(rule.cssRules,true,depth+1)
          continue
        }
        if (rule.cssRules) walk(rule.cssRules,print,depth+1)
        if (print && rule.selectorText && rule.selectorText.length<=180 &&
            (rule.style.display==='none' || rule.style.visibility==='hidden' || rule.style.opacity==='0' ||
              rule.style.contentVisibility==='hidden')) selectors.push(rule.selectorText)
      }
    }
    for (const sheet of [...document.styleSheets].slice(0,18)) {
      if (sheet.disabled) continue
      try {walk(sheet.cssRules, /\bprint\b/i.test(sheet.media.mediaText) && !/\bnot\s+print\b/i.test(sheet.media.mediaText))} catch {}
    }
    return selectors
  }

  function inspect() {
    const start=performance.now()
    const root=document.querySelector(MAIN)||document.body
    if (!root) return {risks:[],nodes:0,ms:0,limited:false}
    const risks=new Map()
    const add=(kind,node)=> {
      const current=risks.get(kind)
      if (current) current.count=Math.min(99,current.count+1)
      else risks.set(kind,{kind,count:1,element:node.localName})
    }
    const selectors=printRules()
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT)
    let node=root, nodes=0, boxes=0
    for (;node && nodes<NODES && performance.now()-start<TIME;node=walker.nextNode()) {
      nodes++
      if (!node.matches(CONTENT) || node.closest(IGNORE)) continue
      if(node.matches('iframe,canvas')&&node.checkVisibility()) add('embedded',node)
      const disclosure=node.matches('details:not([open])') && [...node.children].slice(0,12).some(el=>el.localName!=='summary')
      const collapsed=node.getAttribute('aria-expanded')==='false' && node.getAttribute('aria-controls')
      const target=collapsed && document.getElementById(collapsed.slice(0,128))
      if (disclosure || target && root.contains(target) && target.childElementCount) add('collapsed',node)
      if (node.matches('[aria-busy="true"],[role="progressbar"]')) add('deferred',node)
      if (node.matches('div') && !node.childElementCount && !node.hasChildNodes()) continue
      if (node.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}) &&
          selectors.some(selector=>{try {return node.matches(selector)} catch {return false}})) add('print',node)
      if (++boxes>72) continue
      const style=getComputedStyle(node)
      if (node.clientHeight>=24 && node.scrollHeight-node.clientHeight>BORDER &&
          /^(?:hidden|clip|scroll|auto)$/.test(style.overflowY)) add('clipped',node)
      if (!node.matches('p,table,blockquote,figure,h1,h2,h3') || node.closest('[aria-hidden="true"]')) continue
      const r=node.getBoundingClientRect()
      const x=r.left+r.width/2,y=r.top+r.height/2
      if (r.width<30||r.height<12||x<0||y<0||x>=innerWidth||y>=innerHeight) continue
      const top=document.elementFromPoint(x,y)
      if (!top || node.contains(top) || top.contains(node)) continue
      for (let layer=top, limit=0;layer&&limit<4;layer=layer.parentElement,limit++) {
        const cover=getComputedStyle(layer)
        if (['fixed','sticky','absolute'].includes(cover.position) && cover.backgroundColor!=='rgba(0, 0, 0, 0)' &&
            Number(cover.opacity)>.8) {add('covered',node);break}
      }
    }
    return {risks:[...risks.values()],nodes,ms:Math.round((performance.now()-start)*10)/10,limited:!!node}
  }

  async function scan() {
    if (!active||document.hidden) return
    const permitted=await tell({kind:'monitor-authorize'})
    if (!permitted?.allowed) {stop();return}
    last=performance.now()
    if (blocked()) {await tell({kind:'monitor-scan',blocked:true});return}
    const result=inspect()
    await tell({kind:'monitor-scan',...result})
  }

  function schedule() {
    if (timer||!active||document.hidden) return
    timer=setTimeout(()=>{timer=null;void scan()},Math.max(500,3000-(performance.now()-last)))
  }
  function print(event) {
    if (!event.isTrusted || !active || blocked()) return
    const now=Date.now()
    if (event.type==='beforeprint' && now-lastPrint<1000) return
    if (event.type==='beforeprint') lastPrint=now
    void tell({kind:'monitor-print',phase:event.type})
  }
  function stop() {
    active=false
    observer?.disconnect()
    clearTimeout(timer)
    removeEventListener('visibilitychange',schedule)
    removeEventListener('pageshow',schedule)
    removeEventListener('popstate',schedule)
    removeEventListener('hashchange',schedule)
    removeEventListener('beforeprint',print)
    removeEventListener('afterprint',print)
    chrome.runtime.onMessage.removeListener(receive)
    delete globalThis.paperproofMonitor
  }
  function receive(message) {if(message.kind==='monitor-stop') stop()}
  globalThis.paperproofMonitor=true
  chrome.runtime.onMessage.addListener(receive)
  void tell({kind:'monitor-authorize'}).then(reply=>{
    if(!active||!reply?.allowed){stop();return}
    observer=new MutationObserver(schedule)
    observer.observe(document.documentElement,{subtree:true,childList:true,attributes:true,
      attributeFilter:['open','aria-expanded','aria-busy','hidden','class','style']})
    addEventListener('visibilitychange',schedule)
    addEventListener('pageshow',schedule)
    addEventListener('popstate',schedule)
    addEventListener('hashchange',schedule)
    addEventListener('beforeprint',print)
    addEventListener('afterprint',print)
    schedule()
  })
})()
