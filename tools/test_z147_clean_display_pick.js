const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const Modules=require('../web/display_modules'),Pick=require('../web/display_picking'),Move=require('../web/display_move');
global.DisplayModules=Modules;
const ctx=vm.createContext({performance,console});vm.runInContext(fs.readFileSync(require.resolve('../web/live_viewer'),'utf8')+';this.V=CaseLabLiveViewer',ctx);
function makeViewer(){
 const v=Object.create(ctx.V.prototype);
 Object.assign(v,{meshes:[],rebuildId:0,textLabels:[],pendingTextKeys:new Set(),exactOverlays:[],geometryCategory:'shell',canvas:{width:800,height:600,addEventListener(){}},overlay:{style:{}},rotX:-Math.PI/2,rotY:0,panX:0,panY:0,distance:180,fitDistance:180,boundsInitialized:true});
 v.gl=new Proxy({},{get:()=>()=>{}});v.draw=()=>{};v.fit=()=>{};
 Pick.install(v,()=>{});return v;
}
function projected(m,point){const r=[0,0,0,0];for(let a=0;a<4;a++)for(let b=0;b<4;b++)r[a]+=m[b*4+a]*[...point,1][b];return [r[0]/r[3],r[1]/r[3]]}
for(const wall of ['front','left','back','right','lid','bottom','panel_front','panel_back']){
 const d={id:'screen-'+wall,name:'TFT',wall,x:0,y:0,z:15,window_w:20,window_h:12,module_w:24,module_h:16,recess_depth:0,enabled:true,locked:false};
 const p=Modules.update({_web_display_workspace:true,case_w:74,case_l:92,case_h:32,wall:2,lid_th:2,front_panel_enabled:true,back_panel_enabled:true},d);
 const v=makeViewer();v.rebuild(p,{mode:'clean',display:false,body:true,lid:true,panels:true});
 const target=v.displayPickMeshes.filter(m=>m.category==='web_display_module:'+d.id);
 assert.ok(target.length,wall+': missing actual generated pick surface');
 // Kamera skierowana na zewnętrzną powierzchnię wybranej ściany.
 if(wall.includes('front')){v.rotX=-Math.PI/2;v.rotY=0}
 else if(wall.includes('back')){v.rotX=Math.PI/2;v.rotY=0}
 else if(wall==='left'){v.rotX=0;v.rotY=Math.PI/2}
 else if(wall==='right'){v.rotX=0;v.rotY=-Math.PI/2}
 else {v.rotX=wall==='bottom'?Math.PI:0;v.rotY=0}
 const matrix=Move.matrix(v);
 let hit=false,click;
 for(const mesh of target){const a=mesh.rawV;for(let i=0;i<a.length;i+=9){const pt=[0,1,2].map(k=>(a[i+k]+a[i+k+3]+a[i+k+6])/3);if(Pick.hit(v.displayPickMeshes,matrix,...projected(matrix,pt))===d.id){hit=true;click=projected(matrix,pt);break}}if(hit)break}
 assert.ok(hit,wall+': generated surface cannot be selected through actual scene');
 // Callback ruchu korzysta z prawdziwego trafienia w wygenerowane trójkąty.
 const events={},c=v.canvas;let current=p,saves=0;
 c.addEventListener=(name,fn)=>{(events['canvas:'+name]??=[]).push(fn)};
 c.getBoundingClientRect=()=>({left:0,top:0,width:800,height:600});c.focus=()=>{};
 const ui=vm.createContext({viewer:v,DisplayMove:Move,DisplayPicking:Pick,project:()=>structuredClone(current),activeDisplayModule:d.id,
  document:{activeElement:c,getElementById:()=>({checked:true,addEventListener(){}})},window:{addEventListener:(name,fn)=>{(events['window:'+name]??=[]).push(fn)}},
  historyApplying:false,historyTimer:0,clearTimeout(){},requireSavedDisplayForm(){},selectDisplayModule:()=>true,apply:q=>current=q,pushHistory:(label,force)=>{if(force)saves++},scheduleAutosave(){},updateLive(){},notify:msg=>{throw Error(msg)},liveVis:()=>({mode:'clean',display:false}),requestAnimationFrame:()=>1,cancelAnimationFrame(){}});
 vm.runInContext(fs.readFileSync(require.resolve('../web/display_move_ui'),'utf8'),ui);
 const e={button:0,buttons:1,clientX:(click[0]+1)*400,clientY:(1-click[1])*300,preventDefault(){},stopImmediatePropagation(){}};
 events['canvas:mousedown'][0](e);events['window:mousemove'][0]({...e,clientX:e.clientX+20});events['window:mouseup'][0](e);
 assert.equal(saves,1,wall+': actual drag not committed');assert.notDeepEqual(current._web_displays[0],p._web_displays[0]);
 const normalized=v.holesFor(p,[wall]);assert.equal(normalized[0]._display_module_id,d.id);
 assert.equal(v.holesFor({...p,_web_display_workspace:false},[wall])[0]._display_module_id,undefined);
}
console.log('Z150 actual full renderer: clean model without electronics, 8 walls selectable PASS');
