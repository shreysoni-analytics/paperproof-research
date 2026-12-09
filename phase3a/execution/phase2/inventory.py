"""Source observations. The runner never loads annotation or evaluation files."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DOM_INVENTORY = r"""
() => {
  const units = [], headings = [];
  const bounds = r => [r.left, r.top + scrollY, r.right, r.bottom + scrollY];
  function path(e) {
    const parts = [];
    for (; e && e !== document.documentElement; e = e.parentElement) {
      let n = 1;
      for (let s = e.previousElementSibling; s; s = s.previousElementSibling)
        if (s.localName === e.localName) n++;
      parts.unshift(e.localName + ':' + n);
    }
    return parts.join('/');
  }
  const textOf = e => (e?.textContent || '').replace(/\s+/g, ' ').trim();
  const ancestors = e => {const a=[]; for (;e;e=e.parentElement) a.push(e); return a;};
  const controls = 'button,input,select,textarea,[role=button]';
  const semantic = 'h1,h2,h3,h4,h5,h6,p,li,td,th,dt,dd,pre,blockquote,figcaption,summary,a,caption,label,' + controls +
    ',[role=heading],[role=link],[role=cell],[role=columnheader],[role=rowheader]';
  const blocks = new Set(['DIV','SECTION','ARTICLE','ASIDE','MAIN','HEADER','FOOTER','ADDRESS']);
  const nodes = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
  for (let e = nodes.currentNode; e && units.length < 600; e = nodes.nextNode()) {
    if (e.closest('script,style,template,noscript,svg')) continue;
    const tag = e.localName, role = e.getAttribute('role') || '';
    const level = /^h[1-6]$/.test(tag) ? Number(tag[1]) :
      role === 'heading' ? Number(e.getAttribute('aria-level') || 2) : 0;
    const link = e.matches('a[href],[role=link]');
    const cell = e.matches('td,th,[role=cell],[role=columnheader],[role=rowheader]');
    if (!e.matches(semantic) && !blocks.has(e.tagName)) continue;
    if (!link && !cell && !level && e.parentElement?.closest('a,td,th,p,summary,pre,button,[role=heading]')) continue;
    if (!link && !cell && !level && e.querySelector('p,li,td,th,div,section,article,ul,ol,pre') &&
        !e.matches(controls)) continue;
    const text = textOf(e) || e.getAttribute('aria-label') || (e.matches(controls) ? (e.value || '') : '');
    if (!text || text.length > 3000) continue;
    const containedLinks = !link && !cell && !level && e.querySelectorAll('a[href],[role=link]');
    if (containedLinks.length === 1 && text === textOf(containedLinks[0])) continue;
    const parents = ancestors(e), cs = getComputedStyle(e), rect = e.getBoundingClientRect();
    const hidden = parents.some(a => {
      const s = getComputedStyle(a);
      return s.display === 'none' || s.visibility === 'hidden' || s.visibility === 'collapse' ||
        Number(s.opacity) === 0 || s.contentVisibility === 'hidden';
    });
    const collapsed = parents.some(a => a.tagName === 'DETAILS' && !a.open &&
      !Array.from(a.children).find(c => c.tagName === 'SUMMARY')?.contains(e));
    const clips = parents.slice(1).flatMap(a => {
      const s = getComputedStyle(a);
      if (!/hidden|clip|scroll|auto/.test(s.overflowX + ' ' + s.overflowY)) return [];
      return [{path:path(a), bounds:bounds(a.getBoundingClientRect()), x:s.overflowX,y:s.overflowY}];
    });
    const clipped = clips.some(c => {
      const [l,t,r,b]=bounds(rect), [x,y,z,w]=c.bounds;
      return (/hidden|clip|scroll|auto/.test(c.x) && (l<x-1 || r>z+1)) ||
        (/hidden|clip|scroll|auto/.test(c.y) && (t<y-1 || b>w+1));
    });
    if (level && !hidden) {headings.length = Math.min(headings.length, level-1); headings[level-1] = text;}
    const table = cell && e.closest('table'), row = table && e.closest('tr');
    let relation = null;
    if (table && row) {
      const index=e.cellIndex, first=table.rows[0], header=first?.cells[index], stub=row.cells[0];
      relation={table:path(table), row:row.rowIndex, column:index, rowSpan:e.rowSpan, colSpan:e.colSpan,
        complex:[...table.querySelectorAll('th,td')].some(c => c.colSpan!==1 || c.rowSpan!==1),
        headerIds:(e.getAttribute('headers') || '').split(/\s+/).filter(Boolean),
        columnHeader:header?.tagName==='TH' ? textOf(header) : '',
        rowHeader:stub?.tagName==='TH' ? textOf(stub) : ''};
    }
    const landmark=e.closest('main,article,nav,header,footer,aside,[role=navigation],[role=main]');
    units.push({path:path(e), text, tag, role, level, headings:headings.filter(Boolean), landmark:landmark?.localName || '',
      ariaLabel:e.getAttribute('aria-label'), ariaHidden:e.closest('[aria-hidden=true]')!==null,
      expandControl:e.getAttribute('aria-expanded'), details:e.tagName==='SUMMARY' ? e.parentElement?.open : null,
      style:{display:cs.display, visibility:cs.visibility, opacity:cs.opacity, color:cs.color,
        background:cs.backgroundColor, fontSize:cs.fontSize, position:cs.position},
      bounds:bounds(rect), clips, hidden:hidden || !rect.width || !rect.height, clipped, collapsed, relation,
      target:link && e.hasAttribute('href') ? e.href : null,
      kind:link ? 'link' : cell ? 'cell' : 'text',
      intent:e.closest('nav,[role=navigation]') || e.matches(controls) ? 'likely_excluded' :
        e.closest('main,article,[role=main]') ? 'likely_content' : 'uncertain'});
  }
  return units;
}
"""


def inventory(page, source_id):
    """Observe default, print media, bounded scroll, and native disclosure states."""
    found = {}

    def observe(state):
        for unit in page.evaluate(DOM_INVENTORY):
            key = unit['path']
            if key not in found:
                identity = hashlib.sha256(f'{source_id}\0{key}'.encode()).hexdigest()[:24]
                found[key] = unit | {'id': identity, 'observations': []}
            found[key]['observations'].append({
                'state': state, **{name: unit[name] for name in
                                    ('text', 'hidden', 'clipped', 'collapsed', 'bounds', 'style')},
            })

    observe('screen')
    page.emulate_media(media='print')
    observe('print')
    page.emulate_media(media='screen')
    for fraction in (.33, .67, 1.0):
        page.evaluate('(f) => window.scrollTo(0, f * document.documentElement.scrollHeight)', fraction)
        page.wait_for_timeout(140)
        observe(f'scroll_{fraction}')
    page.evaluate("""() => {
      for (const e of [...document.querySelectorAll('details')].slice(0, 32)) e.open = true;
      window.scrollTo(0, 0);
    }""")
    observe('native_disclosures')
    return list(found.values())
