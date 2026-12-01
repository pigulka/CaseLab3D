/* Z137: kontrakt projektu współdzielony przez formularze i testy bez DOM. */
const CaseLabIntegrity = (()=>{
  function number(value,label,positive=false){
    const text=String(value).trim().replace(',','.');
    const n=text===''?NaN:Number(text);
    if(!Number.isFinite(n)||(positive&&n<=0))throw new Error(label+': wpisz '+(positive?'dodatnią ':'')+'skończoną liczbę.');
    return n;
  }
  function project(source){
    if(!source||typeof source!=='object'||Array.isArray(source))throw new Error('Projekt musi być obiektem JSON.');
    const p=structuredClone(source._type==='CaseLab3D_project_wrapper'?source.params:source);
    if(!p||typeof p!=='object'||Array.isArray(p))throw new Error('Brak danych projektu.');
    const finite=(v)=>{if(typeof v==='number'&&!Number.isFinite(v))throw new Error('Projekt zawiera NaN lub nieskończoność.');if(v&&typeof v==='object')Object.values(v).forEach(finite)};
    finite(p);
    for(const key of ['holes','texts','text_items'])if(key in p&&(!Array.isArray(p[key])||p[key].some(x=>!x||typeof x!=='object'||Array.isArray(x))))throw new Error(key+': oczekiwano listy elementów.');
    return p;
  }
  function target(items,id){const indices=items.flatMap((item,i)=>item.id===id?[i]:[]);return indices.length===1?indices[0]:-1}
  function edit(old,next,p){
    if(p._project_edit_locked)throw new Error('Projekt jest zablokowany. Odblokuj go w aplikacji desktopowej.');
    if(old.locked&&Object.keys(next).some(k=>k!=='locked'&&JSON.stringify(next[k])!==JSON.stringify(old[k])))throw new Error('Element jest zablokowany. Najpierw odblokuj i zapisz, potem zmień parametry.');
    for(const key of ['w','h','size','depth','feature_depth'])if(key in next)number(next[key],key,true);
  }
  function copy(source){const result=structuredClone(source);delete result._core_id;delete result.uuid;if(result._display_module_id){delete result._display_module_id;delete result.group_id;delete result.group_name}return result}
  return {number,project,target,edit,copy};
})();
if(typeof module!=='undefined')module.exports=CaseLabIntegrity;
