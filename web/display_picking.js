// Z154: wybór widocznej powierzchni bez zmiany parametrów projektu.
// Pojedyncze kliknięcie wybiera TFT, ale faktyczne przeciągnięcie pozostaje
// sterowaniem kamerą. Tryb bezpośredniego przesuwania 3D ma własny handler.
const DisplayPicking={
 moduleId(category){
  if(category.startsWith('web_display_module:'))return category.slice(19);
  if(['tilting_tft_fast_frame','tilting_tft_fast_display','tilting_tft_fast_hinge','web_tft_receiver'].includes(category))return 'primary';
  return null;
 },
 hit(meshes,mvp,x,y){
  let depth=Infinity,id=null;
  const project=(v,i)=>{
   const q=[v[i],v[i+1],v[i+2],1],r=[0,0,0,0];
   for(let row=0;row<4;row++)for(let col=0;col<4;col++)r[row]+=mvp[col*4+row]*q[col];
   return r[3]>0?r.slice(0,3).map(n=>n/r[3]):null;
  };
  // Testujemy także obudowę: najbliższy nieprzezroczysty trójkąt zasłania ekran.
  for(const mesh of meshes){
   if(mesh.type!=='tri'||(mesh.alpha<.99&&!String(mesh.category||'').startsWith('web_display_module:')))continue;
   const v=mesh.rawV||[];
   for(let i=0;i<v.length;i+=9){
    const a=project(v,i),b=project(v,i+3),c=project(v,i+6);if(!a||!b||!c)continue;
    const det=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);if(Math.abs(det)<1e-12)continue;
    const u=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/det;
    const w=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/det,t=1-u-w;
    if(u<0||w<0||t<0)continue;
    const z=u*a[2]+w*b[2]+t*c[2];
    if(z>=-1&&z<=1&&z<depth){depth=z;id=this.moduleId(mesh.category||'')}
   }
  }
  return id;
 },
 matrix(viewer){
  const model=viewer.mul(viewer.ry(viewer.rotY),viewer.rx(viewer.rotX));
  const view=viewer.trans(viewer.panX,viewer.panY,-viewer.distance);
  const proj=viewer.persp(Math.PI/4,viewer.canvas.width/viewer.canvas.height,.1,viewer.distance+1000);
  return viewer.mul(proj,viewer.mul(view,model));
 },
 point(viewer,clientX,clientY,mvp=null){
  const rect=viewer.canvas.getBoundingClientRect();if(!rect.width||!rect.height)return null;
  return{mvp:mvp||this.matrix(viewer),x:2*(clientX-rect.left)/rect.width-1,y:1-2*(clientY-rect.top)/rect.height};
 },
 pickClient(viewer,clientX,clientY,mvp=null){
  const p=this.point(viewer,clientX,clientY,mvp);if(!p)return null;
  return this.hit(viewer.displayPickMeshes||[],p.mvp,p.x,p.y);
 },
 moveModeEnabled(){
  if(typeof document==='undefined'||!document.getElementById)return false;
  return !!document.getElementById('displayMoveEnabled')?.checked;
 },
 install(viewer,select){
  // Z150: okno ekranu jest uchwytem również w czystym modelu bez elektroniki.
  for(const name of ['simplePanelHoleMarksXZ','panelHoleMarkersXZ','surfaceHoleMarkers','frontBackHoleMarkers','sideHoleMarkers']){
   const draw=viewer[name];if(typeof draw!=='function')continue;
   viewer[name]=function(holes,...args){
    for(const h of holes||[]){
     if(h._display_module_id&&(!h.feature_mode||h.feature_mode==='cut'))
      this.withGeometryCategory('web_display_module:'+h._display_module_id,()=>draw.call(this,[h],...args));
     else draw.call(this,[h],...args);
    }
   };
  }
  // Zachowujemy geometrię po transformacjach, przed wysłaniem do WebGL.
  const finalize=viewer.finalizeOrderedBatches,clear=viewer.clear;
  viewer.finalizeOrderedBatches=function(){this.displayPickMeshes=this.meshes.filter(m=>m.type==='tri'&&m.rawV).map(m=>({rawV:new Float32Array(m.rawV),type:m.type,alpha:m.alpha,category:m.category}));return finalize.call(this)};
  viewer.clear=function(){this.displayPickMeshes=[];return clear.call(this)};

  const choose=(id,source)=>{
   if(id===null)return false;
   const ok=select(id,{source});
   if(ok!==false&&typeof viewer.canvas.focus==='function')viewer.canvas.focus({preventScroll:true});
   return ok!==false;
  };

  // Z154: prawdziwy single-click. Rejestrujemy macierz i punkt przy mousedown,
  // zanim obrót kamery może zmienić projekcję. Ruch >4 px oznacza orbit/pan,
  // więc wtedy NIE zmieniamy aktywnego TFT.
  let click=null;
  const CLICK_TOL=4;
  viewer.canvas.addEventListener('mousedown',e=>{
   click=null;
   if(e.button!==0||e.shiftKey||e.ctrlKey||e.altKey||e.metaKey||this.moveModeEnabled())return;
   const p=this.point(viewer,e.clientX,e.clientY);if(!p)return;
   click={clientX:e.clientX,clientY:e.clientY,x:p.x,y:p.y,mvp:p.mvp,moved:false};
  });
  const eventTarget=typeof window!=='undefined'&&window.addEventListener?window:viewer.canvas;
  eventTarget.addEventListener('mousemove',e=>{
   if(!click||click.moved)return;
   if(Math.hypot(e.clientX-click.clientX,e.clientY-click.clientY)>CLICK_TOL)click.moved=true;
  });
  eventTarget.addEventListener('mouseup',e=>{
   const c=click;click=null;
   if(!c||e.button!==0||c.moved)return;
   const id=this.hit(viewer.displayPickMeshes||[],c.mvp,c.x,c.y);
   choose(id,'single-click');
  });

  // Dwuklik zachowujemy jako alternatywę; jest bezpieczny także dla osób,
  // które mają ustawiony bardzo szybki ruch myszy.
  viewer.canvas.addEventListener('dblclick',e=>{
   if(e.button!==0||e.shiftKey||e.ctrlKey||e.altKey||e.metaKey)return;
   const id=this.pickClient(viewer,e.clientX,e.clientY);
   if(id!==null){e.preventDefault();choose(id,'double-click')}
  });
  viewer.lastBuildSignature='';
 }
};
if(typeof module!=='undefined')module.exports=DisplayPicking;
