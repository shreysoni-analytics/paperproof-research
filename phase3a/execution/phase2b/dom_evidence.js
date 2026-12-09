(paths) => {
  const result = {}, all = new Map(), owner = new Map();
  function walk(parent, prefix) {
    const counts = new Map();
    for (const element of parent.children) {
      const tag=element.localName, index=(counts.get(tag)||0)+1;
      counts.set(tag,index);
      const key=prefix ? prefix+'/'+tag+':'+index : tag+':'+index;
      all.set(key,element); owner.set(element,key);
      walk(element,key);
    }
  }
  walk(document.documentElement,'');
  const rect = (r) => [r.left,r.top+scrollY,r.right,r.bottom+scrollY];
  const semantic = {nav:'navigation',main:'main',article:'article',aside:'complementary',footer:'contentinfo'};
  for (const key of paths || [...all.keys()]) {
    const element=all.get(key);
    if (!element) continue;
    const own=getComputedStyle(element), box=element.getBoundingClientRect();
    const blockers=[], clipping=[], landmarks=[], disclosures=[];
    let background='rgb(255, 255, 255)', pickedBackground=false;
    for (let e=element;e && e!==document.documentElement;e=e.parentElement) {
      const css=getComputedStyle(e), identity=owner.get(e);
      const role=e.getAttribute('role')||semantic[e.localName];
      if (role) landmarks.push(role);
      if (css.display==='none' || css.visibility!=='visible' || Number(css.opacity)===0)
        blockers.push({path:identity,display:css.display,visibility:css.visibility,opacity:css.opacity});
      if (e.localName==='details' && !e.open && ![...e.children].find(c=>c.localName==='summary')?.contains(element))
        disclosures.push(identity);
      if (e!==element) {
        const b=e.getBoundingClientRect();
        const axes=[[/hidden|clip|auto|scroll/.test(css.overflowX),box.left<b.left-2 || box.right>b.right+2],
                    [/hidden|clip|auto|scroll/.test(css.overflowY),box.top<b.top-2 || box.bottom>b.bottom+2]];
        if (axes.some(([clipping,protrudes])=>clipping&&protrudes))
          clipping.push({path:identity,overflowX:css.overflowX,overflowY:css.overflowY,bounds:rect(b)});
      }
      if (!pickedBackground && !['transparent','rgba(0, 0, 0, 0)'].includes(css.backgroundColor)) {
        background=css.backgroundColor; pickedBackground=true;
      }
    }
    const x=(box.left+box.right)/2, y=(box.top+box.bottom)/2;
    const painter = box.width && box.height && x>=0 && x<innerWidth && y>=0 && y<innerHeight
      ? document.elementFromPoint(x,y):null;
    const crossing = painter && !element.contains(painter) && !painter.contains(element) ? owner.get(painter):null;
    result[key]={hidden:!!blockers.length || !box.width || !box.height, blockers, clipping, disclosures,
      landmarks, crossing, bounds:rect(box), display:own.display, color:own.color,
      background, breakInside:own.breakInside, breakBefore:own.breakBefore,
      interactive:element.matches('button,input,select,textarea,form,[role=button]'),
      renderedText:paths ? ((element.innerText || '').trim().slice(0,3000)) : '',
      inert:element.closest('[inert]')!==null};
  }
  return result;
}
