/* Z152: bezpośrednia edycja wyświetlaczy w Mini3D.
   - drag/nudge nadal używa lekkiej translacji GPU,
   - aktywny moduł ma trwałe podświetlenie bez rebuild(),
   - ruch jest ograniczony do powierzchni montażowej,
   - drag może przyciągać środek modułu do osi środka powierzchni. */
const DisplayMove={
 axes(wall){return ['lid','bottom'].includes(wall)?['x','y']:['left','right'].includes(wall)?['y','z']:['x','z']},
 offset(wall,u,v){
  if(!Number.isFinite(u)||!Number.isFinite(v))throw Error('Nieprawidłowe przesunięcie.');
  const axes=this.axes(wall),out={x:0,y:0,z:0};out[axes[0]]=u;out[axes[1]]=v;return out;
 },
 categories(id){
  if(id==='primary')return ['tilting_tft_fast_frame','tilting_tft_fast_display','tilting_tft_fast_hinge','tilting_tft_zero_outline','web_tft_receiver'];
  return ['web_display_module:'+id];
 },
 primaryLocked(p){
  const targets=new Set(p?._preview_element_locks?.display_targets||[]);
  return !!p?._project_edit_locked||['lid_display_window','lid_display_frame','lid_display_posts','lid_display_bezel','lid_inside_tft_zero_pocket'].some(k=>targets.has(k));
 },
 locked(p,id){
  if(id==='primary')return this.primaryLocked(p);
  const d=(p?._web_displays||[]).find(d=>d.id===id);
  return !!p?._project_edit_locked||!!d?.locked||(p?.holes||[]).some(h=>h._display_module_id===id&&h.locked);
 },
 descriptor(p,id){
  if(!p)return null;
  const num=(key,fallback=0)=>{const v=Number(p[key]);return Number.isFinite(v)?v:fallback};
  const makeBounds=(center,size,span,margin=.8)=>{
   if(!Number.isFinite(center)||!Number.isFinite(size)||!Number.isFinite(span)||size<=0||span<=0)return null;
   let min=center-size/2+span/2+margin,max=center+size/2-span/2-margin;
   if(min>max)min=max=center;
   return{min,max};
  };
  if(id==='primary'){
   const enabled=p.tilting_display_enabled!==false&&p.tilting_display_enabled!==0&&String(p.tilting_display_enabled).toLowerCase()!=='false';
   if(!enabled||String(p.lid_mode||'').toLowerCase()!=='tilting_tft')return{wall:'lid',axes:['x','y'],base:{x:num('lid_display_x'),y:num('lid_display_y')},center:{x:0,y:0},bounds:{}};
   const parametric=!!p.z47_parametric_tft_pocket_enabled;
   const bx=num(parametric?'lid_display_frame_x':'lid_display_x',num('lid_display_x'));
   const by=num(parametric?'lid_display_frame_y':'lid_display_y',num('lid_display_y'));
   const W=num('case_w'),L=num('case_l'),pw=num('tilting_display_panel_w',num('lid_display_pocket_w',47)+8),ph=num('tilting_display_panel_h',num('lid_display_pocket_h',35)+8);
   const bounds={};
   if(W>0&&pw>0)bounds.x=makeBounds(0,W,pw,2.5);
   if(L>0&&ph>0){
    // Tak samo jak FAST TFT: przy zawiasie zostawiamy dodatkowe 3 mm z przodu.
    let min=-L/2+ph/2+5.5,max=L/2-ph/2-2.5;if(min>max)min=max=0;
    bounds.y={min,max};
   }
   return{wall:'lid',axes:['x','y'],base:{x:bx,y:by,z:0},center:{x:0,y:0},bounds,size:{x:pw,y:ph}};
  }
  const d=(p._web_displays||[]).find(d=>d.id===id);if(!d)return null;
  const wall=String(d.wall||''),axes=this.axes(wall),base={x:Number(d.x)||0,y:Number(d.y)||0,z:Number(d.z)||0},center={},bounds={};
  const W=num('case_w'),L=num('case_l'),H=num('case_h'),mw=Number(d.module_w)||0,mh=Number(d.module_h)||0;
  if(wall==='lid'||wall==='bottom'){
   center.x=0;center.y=0;
   if(W>0)bounds.x=makeBounds(0,W,mw);if(L>0)bounds.y=makeBounds(0,L,mh);
  }else if(wall==='front'||wall==='back'){
   center.x=0;center.z=H>0?H/2:0;
   if(W>0)bounds.x=makeBounds(0,W,mw);
   if(H>0){
    bounds.z=makeBounds(H/2,H,mh);
    try{const placement=DisplayModules.verticalHalfPlacement(p,d);if(placement.totalRange)bounds.z={min:placement.totalRange.min,max:placement.totalRange.max}}catch(_e){}
   }
  }else if(wall==='left'||wall==='right'){
   center.y=0;center.z=H>0?H/2:0;
   if(L>0)bounds.y=makeBounds(0,L,mw);
   if(H>0){
    bounds.z=makeBounds(H/2,H,mh);
    try{const placement=DisplayModules.verticalHalfPlacement(p,d);if(placement.totalRange)bounds.z={min:placement.totalRange.min,max:placement.totalRange.max}}catch(_e){}
   }
  }else if(wall==='panel_front'||wall==='panel_back'){
   const side=wall==='panel_front'?'front':'back',cx=num(side+'_panel_x',0),cz=num(side+'_panel_z',H>0?H/2:0),pw=num(side+'_panel_w',W),ph=num(side+'_panel_h',H);
   center.x=cx;center.z=cz;
   if(pw>0)bounds.x=makeBounds(cx,pw,mw);if(ph>0)bounds.z=makeBounds(cz,ph,mh);
  }
  return{wall,axes,base,center,bounds,size:{[axes[0]]:mw,[axes[1]]:mh},item:d};
 },
 constrain(p,id,u,v){
  if(!Number.isFinite(u)||!Number.isFinite(v))throw Error('Nieprawidłowe przesunięcie.');
  const d=this.descriptor(p,id);if(!d)return{u,v,limits:[],wall:null,axes:[]};
  let out=[u,v],limits=[];
  d.axes.forEach((axis,i)=>{
   const b=d.bounds?.[axis];if(!b)return;
   const base=Number(d.base?.[axis]||0),raw=base+out[i],safe=Math.max(b.min,Math.min(b.max,raw));
   if(Math.abs(safe-raw)>1e-9)limits.push(axis.toUpperCase()+(raw<b.min?' MIN':' MAX'));
   out[i]=Math.round((safe-base)*1e6)/1e6;
  });
  return{u:out[0],v:out[1],limits,wall:d.wall,axes:d.axes,descriptor:d};
 },
 snapCenter(p,id,u,v,threshold=1.25){
  let c=this.constrain(p,id,u,v),snaps=[];
  if(!c.descriptor)return{...c,snaps};
  let out=[c.u,c.v];
  c.axes.forEach((axis,i)=>{
   const target=c.descriptor.center?.[axis];if(!Number.isFinite(target))return;
   const base=Number(c.descriptor.base?.[axis]||0),current=base+out[i];
   if(Math.abs(current-target)<=threshold){out[i]=Math.round((target-base)*1e6)/1e6;snaps.push(axis.toUpperCase()+'='+Number(target.toFixed(2)))}
  });
  c=this.constrain(p,id,out[0],out[1]);
  return{...c,snaps};
 },
 // Z152: podświetlenie jest tylko stanem renderera. Nie dotyka projektu ani historii.
 selectPreview(viewer,p,id,redraw=true){
  if(!viewer||typeof viewer.setCategoryHighlight!=='function'||typeof viewer.clearCategoryHighlight!=='function')return false;
  for(const category of (viewer._displaySelectionCategories||[]))viewer.clearCategoryHighlight(category,false);
  const categories=id&&id!=='new'?this.categories(id):[];
  const color=this.locked(p,id)?[.95,.16,.10]:[1,.46,.02];
  for(const category of categories)viewer.setCategoryHighlight(category,color,false);
  viewer._displaySelectionCategories=categories;
  if(redraw&&typeof viewer.drawNow==='function')viewer.drawNow();
  return true;
 },
 // Przesuwamy istniejące bufory WebGL. Nie ma rebuild() ani klonowania projektu
 // podczas kolejnych klatek drag; pełna geometria powstaje dopiero po puszczeniu myszy.
 preview(viewer,id,wall,u,v){
  if(!viewer||typeof viewer.setCategoryPreviewOffset!=='function'||typeof viewer.drawNow!=='function')throw Error('Podgląd WebGL nie obsługuje szybkiego przesuwania.');
  const offset=this.offset(wall,u,v);
  for(const category of this.categories(id))viewer.setCategoryPreviewOffset(category,offset,false);
  viewer.drawNow();
  return offset;
 },
 clearPreview(viewer,id,redraw=true){
  if(!viewer||typeof viewer.clearCategoryPreviewOffset!=='function')return;
  for(const category of this.categories(id))viewer.clearCategoryPreviewOffset(category,false);
  if(redraw&&typeof viewer.drawNow==='function')viewer.drawNow();
 },
 movePrimary(p,u,v){
  if(p._project_edit_locked)throw Error('Projekt jest zablokowany.');
  if(this.primaryLocked(p))throw Error('Główny TFT lub jeden z jego elementów jest zablokowany.');
  const enabled=p.tilting_display_enabled!==false&&p.tilting_display_enabled!==0&&String(p.tilting_display_enabled).toLowerCase()!=='false';
  if(!enabled||String(p.lid_mode||'').toLowerCase()!=='tilting_tft')throw Error('Główny ruchomy TFT jest wyłączony.');
  const safe=this.constrain(p,'primary',u,v);u=safe.u;v=safe.v;
  const out=structuredClone(p),dx=u,dy=v;
  const n=(key,fallback=0)=>{const value=Number(out[key]);return Number.isFinite(value)?value:fallback};
  const add=(key,delta,fallback=0)=>{out[key]=Math.round((n(key,fallback)+delta)*1e6)/1e6};
  const wx=n('lid_display_x',0),wy=n('lid_display_y',0);
  // Trzy fizyczne warstwy ruchomego TFT zachowują wzajemne offsety:
  // okno/moduł, klapka/ramka oraz kuweta pozycji 0°.
  add('lid_display_x',dx,wx); add('lid_display_y',dy,wy);
  add('lid_display_frame_x',dx,wx); add('lid_display_frame_y',dy,wy);
  add('lid_inside_tft_zero_x',dx,wx); add('lid_inside_tft_zero_y',dy,wy);
  // Te elementy istnieją w pełnym projekcie desktopowym, choć nie wszystkie mają
  // osobne pola w uproszczonym formularzu WEB. Jeżeli są zapisane, jadą z zespołem.
  for(const [xk,yk] of [['lid_display_posts_x','lid_display_posts_y'],['lid_display_bezel_x','lid_display_bezel_y']]){
   if(Object.prototype.hasOwnProperty.call(out,xk)||Object.prototype.hasOwnProperty.call(out,yk)){
    add(xk,dx,0);add(yk,dy,0);
   }
  }
  return out;
 },
 move(p,id,u,v){
  if(!Number.isFinite(u)||!Number.isFinite(v))throw Error('Nieprawidłowe przesunięcie.');
  if(id==='primary')return this.movePrimary(p,u,v);
  const d=(p._web_displays||[]).find(d=>d.id===id);
  if(!d)throw Error('Wybierz wyświetlacz.');
  if(p._project_edit_locked||d.locked||(p.holes||[]).some(h=>h._display_module_id===id&&h.locked))throw Error('Wyświetlacz lub projekt jest zablokowany.');
  if(DisplayModules.drift(p,d))throw Error('Najpierw wczytaj zmiany z otworów w ustawieniach wyświetlacza.');
  const safe=this.constrain(p,id,u,v);u=safe.u;v=safe.v;
  const out=structuredClone(p),delta=this.offset(d.wall,u,v);
  for(const item of [...out._web_displays.filter(x=>x.id===id),...out.holes.filter(h=>h._display_module_id===id)])
   for(const [key,value] of Object.entries(delta))item[key]=Math.round((item[key]+value)*1e6)/1e6;
  DisplayModules.validate(out._web_displays.find(x=>x.id===id));return out;
 },
 matrix(viewer){return viewer.mul(viewer.persp(Math.PI/4,viewer.canvas.width/viewer.canvas.height,.1,viewer.distance+1000),viewer.mul(viewer.trans(viewer.panX,viewer.panY,-viewer.distance),viewer.mul(viewer.ry(viewer.rotY),viewer.rx(viewer.rotX))))},
 // Rozwiązanie rzutu perspektywicznego dla dwóch swobodnych osi ściany.
 point(m,axes,origin,x,y){
  const a='xyz'.indexOf(axes[0]),b='xyz'.indexOf(axes[1]),c=3-a-b;
  const A=m[a*4]-x*m[a*4+3],B=m[b*4]-x*m[b*4+3];
  const C=m[a*4+1]-y*m[a*4+3],D=m[b*4+1]-y*m[b*4+3];
  const E=x*(m[c*4+3]*origin[c]+m[15])-m[c*4]*origin[c]-m[12];
  const F=y*(m[c*4+3]*origin[c]+m[15])-m[c*4+1]*origin[c]-m[13];
  const det=A*D-B*C;if(Math.abs(det)<1e-7)throw Error('Ściana jest widoczna z boku. Obróć model bardziej na wprost.');
  const result=[(E*D-B*F)/det,(A*F-E*C)/det];
  if(!result.every(Number.isFinite))throw Error('Nie można ustalić pozycji.');return result;
 }
};
if(typeof module!=='undefined')module.exports=DisplayMove;
