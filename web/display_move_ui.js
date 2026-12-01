// Z152: drag i klawiatura używają lekkiego podglądu GPU.
 // Pełny projekt, historia i geometria są aktualizowane dokładnie raz po zakończeniu gestu.
 // Drag ma bezpieczne granice powierzchni, snap do osi środka oraz blokadę osi po Shift.
(()=>{
 const canvas=viewer.canvas,enabled=document.getElementById('displayMoveEnabled'),hud=document.getElementById('displayMoveHud');
 canvas.tabIndex=0;
 let gesture=null,nudge=null,frame=0,keyboardArmed=false;
 const ARROWS=new Set(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown']);
 const coords=e=>{const r=canvas.getBoundingClientRect();return [2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height]};
 const wallFor=(p,id)=>id==='primary'?'lid':p._web_displays.find(d=>d.id===id)?.wall;
 const round6=value=>Math.round(value*1e6)/1e6;
 const fmt=value=>{const n=Math.abs(value)<1e-9?0:value;return Number(n.toFixed(1)).toString()};
 const signed=value=>(value>0?'+':'')+fmt(value);
 function hideHud(){if(hud)hud.hidden=true}
 function isEditorTarget(el){
  if(!el||el===canvas)return false;
  const tag=String(el.tagName||'').toUpperCase();
  return ['INPUT','SELECT','TEXTAREA','BUTTON'].includes(tag)||!!el.isContentEditable;
 }
 function armKeyboard(){
  keyboardArmed=true;
  // R9.3D5: selectDisplayModule()/render panelu może natychmiast zmienić
  // document.activeElement. Stan uzbrojenia jest więc źródłem prawdy; focus
  // Canvasu jest tylko wygodnym dodatkiem, a nie warunkiem działania strzałek.
  try{canvas.focus({preventScroll:true})}catch(_e){try{canvas.focus()}catch(_e2){}}
 }
 function disarmKeyboard(){keyboardArmed=false}
 function showHud(g,source){
  if(!hud||!g)return;
  const axes=g.axes||DisplayMove.axes(g.wall),item=g.id==='primary'?null:g.p._web_displays.find(d=>d.id===g.id);
  const label=g.id==='primary'?'Główny TFT':(item?.name||'Wyświetlacz');
  const base=DisplayMove.descriptor(g.p,g.id)?.base||(item||{});
  const a=axes[0],b=axes[1],av=Number(base[a]||0)+g.u,bv=Number(base[b]||0)+g.v;
  const flags=[];
  if(g.axisLock)flags.push('SHIFT: '+String(axes[g.axisLock==='u'?0:1]).toUpperCase());
  if(g.snaps?.length)flags.push('SNAP '+g.snaps.join(' / '));
  if(g.limits?.length)flags.push('GRANICA '+g.limits.join(' / '));
  hud.textContent=`${source} • ${label} • ${g.wall.toUpperCase()}   Δ${a.toUpperCase()} ${signed(g.u)} mm   Δ${b.toUpperCase()} ${signed(g.v)} mm   |   ${a.toUpperCase()} ${fmt(av)}   ${b.toUpperCase()} ${fmt(bv)} mm${flags.length?'   |   '+flags.join('   '):''}`;
  hud.hidden=false;
 }
 function commit(p){
  requireSavedDisplayForm();clearTimeout(historyTimer);pushHistory('Stan przed przesunięciem');
  historyApplying=true;try{apply(p)}finally{historyApplying=false}
  pushHistory('Przesunięto wyświetlacz',true);scheduleAutosave();
 }
 function clearFrame(){if(frame){cancelAnimationFrame(frame);frame=0}}
 function cancelDrag(){
  if(!gesture)return;
  const g=gesture;gesture=null;clearFrame();DisplayMove.clearPreview(viewer,g.id,true);hideHud();
 }
 function cancelNudge(){
  if(!nudge)return;
  const g=nudge;nudge=null;clearFrame();DisplayMove.clearPreview(viewer,g.id,true);hideHud();
 }
 function cancelAll(){cancelDrag();cancelNudge();hideHud()}
 function finishDrag(){
  if(!gesture)return;const g=gesture;gesture=null;clearFrame();
  try{
   if(JSON.stringify(project())!==g.snapshot)throw Error('Projekt zmienił się podczas ruchu. Przesunięcie anulowano.');
   if(g.u||g.v){
    // Ostatnia klatka zostaje na ekranie. Offset czyścimy bez paint,
    // a apply() wykonuje jeden końcowy rebuild z nową geometrią.
    DisplayMove.clearPreview(viewer,g.id,false);hideHud();commit(DisplayMove.move(project(),g.id,g.u,g.v));
   }else{DisplayMove.clearPreview(viewer,g.id,true);hideHud()}
  }catch(e){DisplayMove.clearPreview(viewer,g.id,true);hideHud();notify(e.message,true);updateLive(true)}
 }
 function beginNudge(){
  requireSavedDisplayForm();
  const p=project(),id=activeDisplayModule;
  if(id==='new')throw Error('Najpierw zapisz nowy wyświetlacz.');
  DisplayMove.move(p,id,0,0); // walidacja blokad, driftu i stanu TFT bez zmiany projektu
  const wall=wallFor(p,id);if(!wall)throw Error('Nie znaleziono wyświetlacza.');
  if(typeof liveTimer!=='undefined')clearTimeout(liveTimer);
  DisplayMove.clearPreview(viewer,id,false);
  nudge={id,wall,axes:DisplayMove.axes(wall),p,snapshot:JSON.stringify(p),u:0,v:0,held:new Set(),axisLock:null,snaps:[],limits:[]};
  showHud(nudge,'KLAWISZE');
  return nudge;
 }
 function finishNudge(){
  if(!nudge)return;const g=nudge;nudge=null;clearFrame();
  try{
   if(JSON.stringify(project())!==g.snapshot)throw Error('Projekt zmienił się podczas przesuwania klawiszami. Przesunięcie anulowano.');
   if(g.u||g.v){
    // Z152: niezależnie od liczby powtórzeń klawisza mamy jeden commit, jeden wpis
    // historii oraz jeden rebuild pełnej geometrii dopiero po puszczeniu strzałek.
    DisplayMove.clearPreview(viewer,g.id,false);hideHud();commit(DisplayMove.move(project(),g.id,g.u,g.v));
   }else{DisplayMove.clearPreview(viewer,g.id,true);hideHud()}
  }catch(e){DisplayMove.clearPreview(viewer,g.id,true);hideHud();notify(e.message,true);updateLive(true)}
 }
 canvas.addEventListener('mousedown',e=>{
  if(!enabled.checked||e.button!==0||e.ctrlKey||e.altKey||e.shiftKey)return;
  if(nudge)finishNudge();
  const m=DisplayMove.matrix(viewer),xy=coords(e),id=DisplayPicking.hit(viewer.displayPickMeshes||[],m,...xy);
  if(!id)return;
  e.preventDefault();e.stopImmediatePropagation();viewer.drag=false;canvas.focus();
  try{
   requireSavedDisplayForm();const p=project();DisplayMove.move(p,id,0,0);if(!selectDisplayModule(id))return;
   // R9.3D5: selekcja przebudowuje sidebar i na części konfiguracji Edge
   // odbiera fokus Canvasowi. Uzbrajamy klawiaturę PO zakończeniu selekcji.
   armKeyboard();
   const wall=wallFor(p,id),axes=DisplayMove.axes(wall);
   const mesh=(viewer.displayPickMeshes||[]).find(mesh=>DisplayPicking.moduleId(String(mesh.category||''))===id);
   if(!mesh)throw Error('Wyświetlacz nie jest widoczny.');
   const origin=Array.from(mesh.rawV.slice(0,3));
   if(typeof liveTimer!=='undefined')clearTimeout(liveTimer);
   DisplayMove.clearPreview(viewer,id,false);
   gesture={lastU:0,lastV:0,id,wall,p,snapshot:JSON.stringify(p),m,axes,origin,start:DisplayMove.point(m,axes,origin,...xy),u:0,v:0,axisLock:null,snaps:[],limits:[]};
   showHud(gesture,'MYSZ');
  }catch(err){hideHud();notify(err.message,true)}
 },true);
 window.addEventListener('mousemove',e=>{
  if(!gesture)return;
  if(!(e.buttons&1)){cancelDrag();return}
  const g=gesture;
  try{
   const pos=DisplayMove.point(g.m,g.axes,g.origin,...coords(e));
   let u=Math.round((pos[0]-g.start[0])*2)/2,v=Math.round((pos[1]-g.start[1])*2)/2;
   // Shift w trakcie rozpoczętego drag blokuje dominującą oś. Puszczenie Shift
   // natychmiast wraca do ruchu 2D, więc nie tworzymy ukrytego trwałego trybu.
   if(e.shiftKey){
    if(!g.axisLock&&Math.max(Math.abs(u),Math.abs(v))>=.5)g.axisLock=Math.abs(u)>=Math.abs(v)?'u':'v';
    if(g.axisLock==='u')v=0;else if(g.axisLock==='v')u=0;
   }else g.axisLock=null;
   const safe=e.altKey?DisplayMove.constrain(g.p,g.id,u,v):DisplayMove.snapCenter(g.p,g.id,u,v,1.25);
   g.u=safe.u;g.v=safe.v;g.snaps=safe.snaps||[];g.limits=safe.limits||[];
   clearFrame();frame=requestAnimationFrame(()=>{
    frame=0;if(gesture!==g||(g.u===g.lastU&&g.v===g.lastV))return;
    try{DisplayMove.preview(viewer,g.id,g.wall,g.u,g.v);g.lastU=g.u;g.lastV=g.v;showHud(g,'MYSZ')}catch(err){cancelDrag();notify(err.message,true)}
   });
  }catch(err){cancelDrag();notify(err.message,true)}
 });
 window.addEventListener('mouseup',e=>{if(e.button===0)finishDrag()});
 window.addEventListener('keyup',e=>{
  if(!nudge||!ARROWS.has(e.key))return;
  nudge.held.delete(e.key);
  if(!nudge.held.size)finishNudge();
 },true);
 window.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
   if(gesture||nudge){e.preventDefault();e.stopImmediatePropagation();cancelAll();return}
  }
  if((e.ctrlKey||e.metaKey)&&(gesture||nudge)){cancelAll();return}
  if(gesture)return;
  // R9.3D5: nie wymagamy document.activeElement===canvas. W osadzonym Edge
  // przebudowa panelu po wyborze TFT może ustawić activeElement na BODY mimo
  // że użytkownik właśnie wybrał model w 3D. Klawisze działają, gdy TFT został
  // jawnie uzbrojony kliknięciem w 3D; realna edycja formularza rozbraja stan.
  if(!enabled.checked||!keyboardArmed||e.ctrlKey||e.metaKey||e.altKey||!ARROWS.has(e.key))return;
  if(isEditorTarget(document.activeElement)){disarmKeyboard();return}
  e.preventDefault();e.stopImmediatePropagation();
  try{
   const g=nudge||beginNudge();g.held.add(e.key);
   const step=e.shiftKey?5:.5;
   if(e.key==='ArrowLeft')g.u=round6(g.u-step);
   else if(e.key==='ArrowRight')g.u=round6(g.u+step);
   else if(e.key==='ArrowDown')g.v=round6(g.v-step);
   else if(e.key==='ArrowUp')g.v=round6(g.v+step);
   const safe=DisplayMove.constrain(g.p,g.id,g.u,g.v);g.u=safe.u;g.v=safe.v;g.limits=safe.limits||[];g.snaps=[];
   // Z152: każde powtórzenie klawisza nadal przesuwa tylko istniejące bufory WebGL.
   // Granica powierzchni jest liczona bez apply(), updateLive() i rebuild().
   DisplayMove.preview(viewer,g.id,g.wall,g.u,g.v);showHud(g,'KLAWISZE');
  }catch(err){cancelNudge();notify(err.message,true)}
 },true);
 // R9.3D5: kliknięcie poza Canvasem kończy tryb sterowania strzałkami.
 // Listener capture uruchamia się przed canvas.mousedown; trafienie TFT zaraz
 // potem ponownie wywoła armKeyboard(), więc nie ma wyścigu.
 if(document.addEventListener){
  document.addEventListener('mousedown',e=>{if(e.target!==canvas)disarmKeyboard()},true);
  document.addEventListener('focusin',e=>{if(isEditorTarget(e.target))disarmKeyboard()},true);
 }
 window.addEventListener('blur',()=>{cancelAll();disarmKeyboard()});window.addEventListener('resize',cancelAll);canvas.addEventListener('wheel',cancelAll,true);enabled.addEventListener('change',()=>{cancelAll();if(!enabled.checked)disarmKeyboard()});
 // Zmiana projektu albo Cofnij/Ponów kończy ewentualny lekki podgląd drag/nudge.
 const previousApply=apply;apply=function(p){cancelAll();return previousApply(p)};
 // Z152: po załadowaniu skryptu zaznaczenie listy od razu jest widoczne w Mini3D.
 if(typeof syncDisplay3dSelection==='function')syncDisplay3dSelection();
})();
