/* Z138: dodatkowe wyświetlacze mają własne ID. Ich otwory są zwykłymi
   elementami CaseLab, dzięki czemu desktop i OpenSCAD widzą ten sam projekt. */
const DisplayModules=(()=>{
 const walls=['front','back','left','right','lid','bottom','panel_front','panel_back'];
 // Z155: gdy użytkownik powiększa okno ponad aktualny moduł, moduł może
 // urosnąć automatycznie. Zachowujemy dotychczasowy zapas (minimum 2 mm
 // materiału na każdą stronę = 4 mm łącznie). Funkcja nigdy nie zmniejsza modułu.
 function growModuleForWindow(windowValue,moduleValue,previousWindowValue,minTotalMargin=4){
  const w=Number(windowValue),m=Number(moduleValue),prev=Number(previousWindowValue);
  if(!Number.isFinite(w)||!Number.isFinite(m)||w<=0||m<=0)return m;
  if(w<=m)return m;
  const previousExtra=Number.isFinite(prev)?m-prev:0;
  const extra=Math.max(Number(minTotalMargin)||0,previousExtra,0);
  return Math.max(m,w+extra);
 }

 // Z157: na pionowej ścianie konstrukcji z dwóch połówek stały TFT może
 // należeć w całości do BODY, w całości do LID albo przeciąć linię łączenia.
 // W trybie przecięcia okno (i opcjonalna kieszeń) ma zostać podzielone między
 // obie połówki w rzeczywistych proporcjach wynikających z położenia modułu.
 function isTwoHalves(p){
  const raw=String(p?.shell_construction_mode||p?.construction_mode||'').trim().toLowerCase();
  return raw.includes('2 połówki')||raw.includes('2 polowki')||raw.includes('two halves');
 }
 function verticalHalfPlacement(p,d,margin=.6){
  const out=structuredClone(d),wall=String(out.wall||'');
  if(!isTwoHalves(p)||!['front','back','left','right'].includes(wall))return{display:out,host:null,adjusted:false,totalRange:null,range:null};
  const H=Number(p.case_h),split=Number(p.shell_split_z),roof=Math.max(0,Number(p.shell_upper_top_th??p.lid_th)||0),mh=Number(out.module_h),z=Number(out.z);
  if(![H,split,mh,z].every(Number.isFinite)||H<=0||mh<=0||split<=0||split>=H)return{display:out,host:null,adjusted:false,totalRange:null,range:null};
  const pad=Math.max(0,Number(margin)||0),half=mh/2;
  const totalRange={min:pad+half,max:H-roof-pad-half};
  if(totalRange.min>totalRange.max+1e-9)throw new Error(`Moduł ${out.module_w}×${out.module_h} mm nie mieści się na tej ścianie. Dostępna wysokość robocza: ${Math.max(0,Math.round((H-roof-2*pad)*10)/10)} mm.`);
  const safe=Math.max(totalRange.min,Math.min(totalRange.max,z));
  out.z=Math.round(safe*1000)/1000;
  const lower=out.z-half,upper=out.z+half;
  const bodyRange={min:pad+half,max:split-pad-half};
  const lidRange={min:split+pad+half,max:H-roof-pad-half};
  let host='split',range=totalRange;
  if(upper<=split-pad+1e-9){host='body';range=bodyRange;}
  else if(lower>=split+pad-1e-9){host='lid';range=lidRange;}
  out._display_half=host;
  return{display:out,host,adjusted:Math.abs(out.z-z)>1e-9,from:z,to:out.z,range,totalRange,splitMode:host==='split',bodyRange,lidRange};
 }
 function validate(d){
  if(!d||typeof d.id!=='string'||!d.id.trim()||!walls.includes(d.wall))throw new Error('Wybierz poprawną ścianę wyświetlacza.');
  for(const k of ['x','y','z','window_w','window_h','module_w','module_h','recess_depth'])
   if(typeof d[k]!=='number'||!Number.isFinite(d[k]))throw new Error('Nieprawidłowa liczba: '+k);
  if(d.window_w<=0||d.window_h<=0||d.module_w<=0||d.module_h<=0||d.recess_depth<0)throw new Error('Wymiary okna i modułu muszą być dodatnie, a głębokość kieszeni nie może być ujemna.');
  if(d.module_w<d.window_w||d.module_h<d.window_h)throw new Error(`Moduł ${d.module_w}×${d.module_h} mm jest za mały dla okna ${d.window_w}×${d.window_h} mm.`);
  return structuredClone(d);
 }
 function holes(d){
  d=validate(d);
  const base={name:d.name,wall:d.wall,x:d.x,y:d.y,z:d.z,type:'rect',radius:0,
   enabled:d.enabled!==false,locked:!!d.locked,_display_module_id:d.id,group_id:'display:'+d.id,group_name:d.name};
  const result=[{...base,id:d.id+':window',_core_id:d.id+':window',_display_role:'window',name:d.name+' — okno',w:d.window_w,h:d.window_h,feature_mode:'cut',feature_depth:1}];
  if(d.recess_depth>0){
   result.push({...base,id:d.id+':pocket',_core_id:d.id+':pocket',name:d.name+' — kieszeń',
    wall:d.wall.startsWith('panel_')?d.wall:d.wall+'_inside',panel_feature_side:'inside',_display_role:'module_recess',
    w:d.module_w,h:d.module_h,feature_mode:'recess',feature_depth:d.recess_depth});
  }
  return result;
 }
 function drift(p,d){
  const actual=(p.holes||[]).filter(h=>h._display_module_id===d.id),expected=holes(d);
  const keys=['wall','x','y','z','w','h','type','feature_mode','feature_depth','enabled','locked'];
  return actual.length!==expected.length||expected.some(e=>{
   const matches=actual.filter(h=>h._core_id===e._core_id),a=matches[0];
   // Z150: menedżer opisuje prostokątny ekran bez obrotu. Nie prostuj po cichu edycji zewnętrznej.
   return matches.length!==1||keys.some(k=>a[k]!==e[k])||
    ['radius','rotate','rotation'].some(k=>Number(a[k]??0)!==0)||
    (a.panel_feature_side??'outside')!==(e.panel_feature_side??'outside');
  });
 }
 // Z139: jawne przejęcie zmian z desktopu bez przebudowania otworów.
 function adopt(p,id){
  if(p._project_edit_locked)throw new Error('Projekt jest zablokowany.');
  const out=structuredClone(p),index=(out._web_displays||[]).findIndex(d=>d.id===id);
  if(index<0)throw new Error('Nie znaleziono wyświetlacza.');
  const old=out._web_displays[index],owned=(out.holes||[]).filter(h=>h._display_module_id===id);
  const window=owned.find(h=>h._core_id===id+':window'),pocket=owned.find(h=>h._core_id===id+':pocket');
  if(!window||owned.length!==(pocket?2:1)||window.type!=='rect'||window.feature_mode!=='cut')throw new Error('Układu otworów nie można przypisać do prostokątnego wyświetlacza. Zachowano geometrię.');
  const d={...old,wall:window.wall,x:window.x,y:window.y,z:window.z,window_w:window.w,window_h:window.h,
   enabled:window.enabled!==false,locked:!!window.locked,recess_depth:0};
  if(pocket){
   if(pocket.type!=='rect'||pocket.feature_mode!=='recess'||['x','y','z'].some(k=>pocket[k]!==window[k]))throw new Error('Kieszeń i okno mają różne pozycje lub kształty. Zachowano geometrię.');
   d.module_w=pocket.w;d.module_h=pocket.h;d.recess_depth=pocket.feature_depth;
  }
  out._web_displays[index]=validate(d);
  if(drift(out,d))throw new Error('Stan kieszeni i okna jest niespójny. Zachowano geometrię.');
  return out;
 }
 function update(p,d,remove=false){
  if(p._project_edit_locked)throw new Error('Projekt jest zablokowany.');
  if(!remove){
   d=verticalHalfPlacement(p,validate(d)).display;
   const thickness=d.wall.startsWith('panel_')?Number(p.panel_th||1.2):d.wall==='lid'?Number(p.lid_th||2):d.wall==='bottom'?Number(p.bottom||2):Number(p['wall_'+d.wall]||p.wall||2);
   if(d.recess_depth>=thickness)throw new Error('Głębokość kieszeni musi być mniejsza od grubości ściany.');
  }
  const out=structuredClone(p),items=out._web_displays||[];
  const old=items.find(x=>x.id===d.id);
  if(old&&drift(p,old))throw new Error('Otwory tego wyświetlacza zmieniono poza menedżerem. Użyj Wczytaj zmiany z otworów lub cofnij zmianę; obecna geometria została zachowana.');
  if(old?.locked&&(remove||Object.keys(d).some(k=>k!=='locked'&&JSON.stringify(d[k])!==JSON.stringify(old[k]))))throw new Error('Najpierw odblokuj wyświetlacz i zapisz.');
  // Z150: aktualizacja w miejscu zachowuje kolejność listy i dodatkowe dane otworów.
  const existing=out.holes||[];
  out._web_displays=remove?items.filter(x=>x.id!==d.id):items.slice();
  let generated=[];
  if(!remove){const clean=validate({...old,...d});const index=items.findIndex(x=>x.id===d.id);
   if(index<0)out._web_displays.push(clean);else out._web_displays[index]=clean;
   generated=holes(clean);
  }
  const pending=new Map(generated.map(h=>[h._core_id,h]));
  // Nie przejmuj identyfikatora należącego do niezależnego elementu.
  if(existing.some(h=>h._display_module_id!==d.id&&generated.some(g=>g._core_id===h._core_id||g.id===h.id)))throw new Error('Identyfikator otworu wyświetlacza jest już zajęty przez inny element.');
  out.holes=[];
  for(const h of existing){
   if(h._display_module_id!==d.id){out.holes.push(h);continue}
   const replacement=pending.get(h._core_id);if(!replacement)continue;
   const merged={...h,...replacement,id:h.id??replacement.id};
   // Zmiana ściany może usunąć dawną stronę obróbki panelu.
   if(!('panel_feature_side' in replacement))delete merged.panel_feature_side;
   out.holes.push(merged);pending.delete(h._core_id);
  }
  out.holes.push(...pending.values());
  return out;
 }
 return {walls,growModuleForWindow,isTwoHalves,verticalHalfPlacement,validate,holes,drift,adopt,update};
})();
if(typeof module!=='undefined')module.exports=DisplayModules;
