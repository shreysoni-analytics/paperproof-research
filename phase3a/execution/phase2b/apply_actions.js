(actions) => {
  const elements = new Map();
  function walk(parent,prefix) {
    const counts=new Map();
    for (const element of parent.children) {
      const tag=element.localName, index=(counts.get(tag)||0)+1;
      counts.set(tag,index);
      const key=prefix ? prefix+'/'+tag+':'+index : tag+':'+index;
      elements.set(key,element); walk(element,key);
    }
  }
  walk(document.documentElement,'');
  return actions.map(({op,path,value}) => {
    const e=elements.get(path);
    if (!e) return {op,path,value,applied:false,reason:'element path unavailable'};
    const set=(property,v)=>e.style.setProperty(property,v,'important');
    const before={display:getComputedStyle(e).display, open:e.localName==='details'?e.open:null};
    if (op==='expand' && e.localName==='details') e.open=true;
    else if (op==='unclip') {
      set('overflow','visible'); set('height','auto'); set('max-height','none');
    } else if (op==='print_display' && /^(block|inline|inline-block|contents|list-item|flex|inline-flex|grid|inline-grid|table|table-row|table-cell|table-row-group|flow-root)$/.test(value)) set('display',value);
    else if (op==='print_visibility') set('visibility','visible');
    else if (op==='print_opacity') set('opacity','1');
    else if (op==='contrast' && /^#(?:151515|fff)$/.test(value)) set('color',value);
    else if (op==='keep_together') set('break-inside','avoid');
    else if (op==='scroll') e.scrollIntoView({block:'center',behavior:'instant'});
    else return {op,path,value,applied:false,reason:'unsupported operation for element'};
    return {op,path,value,applied:true,before,after:{display:getComputedStyle(e).display,
      open:e.localName==='details'?e.open:null}};
  });
}
