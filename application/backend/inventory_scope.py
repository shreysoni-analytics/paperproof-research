"""Application-only source scope, independent of export policy and PDF verdicts."""

SOURCE_SCOPE = r"""() => {
  const collapsed = new Set();
  for (const control of document.querySelectorAll('[aria-expanded="false"][aria-controls]')) {
    if (!control.matches('button, summary, a, [role="button"]')) continue;
    for (const id of control.getAttribute('aria-controls').trim().split(/\s+/)) {
      const target = document.getElementById(id);
      if (target && !target.contains(control)) collapsed.add(target);
    }
  }
  const result = {};
  const navigation = 'nav,footer,aside,[role="navigation"],[role="contentinfo"],[role="banner"],[role="complementary"]';
  const headingSelector = 'h1,h2,h3,h4,h5,h6,[role="heading"]';
  const marker = '[data-paperproof-disclosure],summary,[aria-expanded]';
  const savedCapture = document.querySelector('meta[name="paperproof-capture-v1"]');
  const uiKinds = new Set(['search','navigation','accessibility','control','interactive']);
  const text = element => (element?.textContent || '').replace(/\s+/g,' ').trim();
  const headingOf = element => element.matches(headingSelector) ? element :
    [...element.children].find(child => child.matches(headingSelector));
  const level = element => Number(element.getAttribute('aria-level') || element.localName[1]) || 2;
  function bulkControls(element) {
    const anchors = [...element.children].filter(child => child.matches('a[href]'));
    return anchors.length===2 && anchors[0].getAttribute('href')===anchors[1].getAttribute('href') &&
      anchors.map(anchor=>text(anchor).toLowerCase()).sort().join('|')==='collapse all|expand all' &&
      /^(?:expand all\W+collapse all|collapse all\W+expand all)$/i.test(text(element));
  }
  function uiOf(element) {
    const hint = element.getAttribute('data-paperproof-ui');
    if (uiKinds.has(hint)) return hint;
    if (element.matches('search,[role="search"],form:has(input[type="search"])')) return 'search';
    if (element.matches('[role="button"],button,a') && element.closest(headingSelector) &&
        element.matches(marker)) return null;
    if (element.matches('button,[role="button"],a')) {
      const label = text(element);
      if (element.matches('a[href^="#"]') && /^skip to\s+(?:main |page )?(?:content|navigation|search)\b/i.test(label)) return 'accessibility';
      if (element.matches('button,[role="button"]') &&
          /^(?:search|close|open menu|toggle navigation|expand all|collapse all)$/i.test(label)) return 'control';
      if (element.matches('button,[role="button"]') && !element.matches(marker)) return 'interactive';
    }
    if (element.children.length>=2 && element.children.length<=5 && bulkControls(element)) return 'control';
    // Old saved snapshots lost ARIA and search inputs. Only recognize these narrow
    // patterns when the surrounding structure corroborates the label.
    if (savedCapture && element.matches('div,span') && element.childElementCount===0 &&
        /^(?:(?:use|press) (?:the )?(?:tab|shift\+tab)(?: key)? (?:to |until )).{0,65}(?:focusable|focus|(?:next|previous) (?:element|control|field))\b/i.test(text(element).slice(0,130)) &&
        text(element).length<=130) return 'accessibility';
    const heading = headingOf(element);
    if (savedCapture && heading && /\bsearch$/i.test(text(heading)) && element!==heading &&
        level(heading)>=2 && element.children.length>1 && text(heading)===text(element) &&
        !element.querySelector('p,li,table,article,a')) return 'search';
    return null;
  }
  function visit(parent, prefix, ancestry) {
    const counts = new Map();
    let current = ancestry.section;
    const startingHeading = headingOf(parent);
    const peers = new Map();
    for (const child of parent.children) {
      const heading = headingOf(child);
      if (heading && heading!==child) peers.set(level(heading), (peers.get(level(heading)) || 0)+1);
    }
    const summary = parent.localName === 'details' && !parent.open
      ? [...parent.children].find(child=>child.localName==='summary') : null;
    for (const element of parent.children) {
      const name = element.localName, count = (counts.get(name) || 0) + 1;
      counts.set(name, count);
      const path = prefix ? prefix+'/'+name+':'+count : name+':'+count;
      const outsideArticle = !element.closest('main,article,[role="main"]');
      const isNav = ancestry.nav || element.matches(navigation) || (outsideArticle && element.matches('header'));
      const isCollapsed = ancestry.closed || (parent.localName==='details' && !parent.open && element !== summary) || collapsed.has(element);
      const isDecorative = ancestry.decorative || element.matches('[aria-hidden="true"], [role="presentation"], [role="none"]');
      const visible = element.checkVisibility({checkOpacity:true,checkVisibilityCSS:true});
      const ui = ancestry.ui || uiOf(element) || (isNav || isDecorative ? 'navigation' : null);
      const heading = headingOf(element);
      const namedBlock = heading && heading!==element && (element.matches('article,section,[role="region"]') ||
        heading.querySelector(marker) || peers.get(level(heading))>1);
      const disclosure = element.matches('details') && [...element.children].find(child=>child.matches('summary'));
      let section = current;
      if ((!ui || ui==='interactive') && visible && (disclosure || namedBlock || heading===element)) {
        const label = disclosure || heading;
        const rank = disclosure ? 2 : level(heading);
        const owner = namedBlock || disclosure;
        const sameTitle = startingHeading===element && ancestry.section?.title===text(label);
        if (!sameTitle && !(ancestry.owner && rank>ancestry.owner.rank)) {
          section = {id:path,title:text(label).slice(0,240) || 'Untitled section',rank};
        }
        if (!owner) current = section;
      }
      const row = name==='tr' ? path : ancestry.row;
      result[path] = {visible, collapsed:isCollapsed && !visible, navigation:isNav || isDecorative, ui,section,row};
      visit(element,path,{nav:isNav,closed:isCollapsed,decorative:isDecorative,ui:ui==='interactive'?null:ui,
        section,row,owner:namedBlock||disclosure ? section : ancestry.owner});
    }
  }
  visit(document.documentElement,'',{nav:false,closed:false,decorative:false,
    section:{id:'document',title:document.title.trim().slice(0,240) || 'Document',rank:0}});
  return result;
}"""


def inspect_scope(page):
    """Use screen media before frozen inventory visits alternate disclosure states."""
    page.emulate_media(media='screen')
    return page.evaluate(SOURCE_SCOPE)


def describe_scope(unit, signals, inspected):
    source = inspected.get(unit['path'])
    printed = signals.get(unit['path'], {}).get('print')
    print_visible = not printed['hidden'] if printed and 'hidden' in printed else None
    if source is None:
        return {'group':'uncertain','screen_visible':None,'print_visible':print_visible,
                'reason':'The item did not map to the initial rendered source.'}
    if source['navigation']:
        group, reason = 'navigation', 'The item belongs to navigation, page chrome or presentational structure.'
    elif source['collapsed']:
        group, reason = 'collapsed', 'The item was inside a closed disclosure in the initial source.'
    elif source['visible']:
        group, reason = 'visible', 'The item had a visible CSS state in the initial source.'
    else:
        group, reason = 'hidden', 'The item had a hidden CSS state outside an identified disclosure.'
    return {'group':group,'screen_visible':source['visible'],'print_visible':print_visible,'reason':reason,
            'interface':source['ui'],'section':source['section'],'row':source['row']}
