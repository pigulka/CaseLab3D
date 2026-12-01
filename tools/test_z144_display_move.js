const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
global.DisplayModules=require('../web/display_modules');const M=require('../web/display_move');
const d={id:'screen',name:'Screen',wall:'front',x:0,y:0,z:15,window_w:20,window_h:10,module_w:24,module_h:14,recess_depth:.5,enabled:true,locked:false};
for(const wall of DisplayModules.walls){
 const p=DisplayModules.update({wall:2,holes:[{id:'unrelated',x:20}]},{...d,wall});p.holes[1].custom={keep:true};
 const snapshot=JSON.stringify(p),out=M.move(p,d.id,2,3),a=M.axes(wall);
 assert.equal(out._web_displays[0][a[0]],d[a[0]]+2);assert.equal(out._web_displays[0][a[1]],d[a[1]]+3);
 assert.deepEqual(out.holes[0],p.holes[0]);assert.deepEqual(out.holes[1].custom,{keep:true});
 assert.equal(out.holes[1][a[0]],out.holes[2][a[0]]);assert.equal(JSON.stringify(p),snapshot);
}
let p=DisplayModules.update({wall:2,holes:[]},d);
assert.throws(()=>M.move({...p,_project_edit_locked:true},d.id,1,0),/zablokowany/);
let locked=structuredClone(p);locked._web_displays[0].locked=true;assert.throws(()=>M.move(locked,d.id,1,0),/zablokowany/);
locked=structuredClone(p);locked.holes[0].locked=true;assert.throws(()=>M.move(locked,d.id,1,0),/zablokowany/);
assert.throws(()=>M.move(p,d.id,NaN,0));assert.throws(()=>M.move(p,'missing',1,0));
let drift=structuredClone(p);drift.holes[0].w=99;assert.throws(()=>M.move(drift,d.id,1,0));
// Rzut perspektywiczny: rozwiązanie powinno odzyskać współrzędne każdej ściany.
const vctx=vm.createContext({});vm.runInContext(fs.readFileSync(require.resolve('../web/live_viewer'),'utf8')+';this.V=CaseLabLiveViewer',vctx);
const viewer=Object.create(vctx.V.prototype);Object.assign(viewer,{canvas:{width:800,height:600},distance:180,rotX:.7,rotY:-.8,panX:2,panY:4});
const mat=M.matrix(viewer),origin=[3,4,15];
const clip=[0,0,0,0];for(let r=0;r<4;r++)for(let c=0;c<4;c++)clip[r]+=mat[c*4+r]*[...origin,1][c];
for(const wall of DisplayModules.walls){const axes=M.axes(wall),point=M.point(mat,axes,origin,clip[0]/clip[3],clip[1]/clip[3]);axes.forEach((a,i)=>assert.ok(Math.abs(point[i]-origin['xyz'.indexOf(a)])<1e-8))}
// Prawdziwe callbacki UI: jeden zapis po puszczeniu, Esc i zmiana projektu anulują ruch.
const handlers={};function target(name){return {addEventListener(event,fn,capture){(handlers[name+':'+event]??=[]).push(fn)}}}
const canvas=Object.assign(target('canvas'),{width:800,height:600,getBoundingClientRect:()=>({left:0,top:0,width:800,height:600}),focus(){doc.activeElement=canvas}});
const enabled=Object.assign(target('enabled'),{checked:true}),win=target('window'),doc={activeElement:canvas,getElementById:()=>enabled};
let current=p,hist=[],previewSets=[],previewClears=[],drawNowCount=0,rebuildCount=0;const raf=new Map();let rafId=0;
const ctx=vm.createContext({DisplayMove:M,DisplayModules,DisplayPicking:{hit:()=>d.id,moduleId:category=>String(category).startsWith('web_display_module:')?String(category).slice(19):null},structuredClone,document:doc,window:win,
 viewer:{canvas,displayPickMeshes:[{category:'web_display_module:'+d.id,rawV:[0,0,15]}],rebuild(){rebuildCount++},draw(){},drawNow(){drawNowCount++},setCategoryPreviewOffset:(category,offset,redraw)=>previewSets.push({category,offset:{...offset},redraw}),clearCategoryPreviewOffset:(category,redraw)=>previewClears.push({category,redraw}),...Object.fromEntries(['mul','persp','trans','ry','rx'].map(k=>[k,viewer[k].bind(viewer)])),distance:180,rotX:.7,rotY:-.8,panX:2,panY:4},
 project:()=>structuredClone(current),apply:q=>current=q,historyApplying:false,activeDisplayModule:d.id,selectDisplayModule(){return true},requireSavedDisplayForm(){},clearTimeout(){},historyTimer:0,pushHistory:(label,force)=>{if(force)hist.push(structuredClone(current))},scheduleAutosave(){},updateLive(){},notify(){},liveVis:()=>({}),requestAnimationFrame:fn=>{raf.set(++rafId,fn);return rafId},cancelAnimationFrame:id=>raf.delete(id)});
vm.runInContext(fs.readFileSync(require.resolve('../web/display_move_ui'),'utf8'),ctx);
const fire=(name,type,extra={})=>{const e={button:0,buttons:1,clientX:400,clientY:300,preventDefault(){},stopImmediatePropagation(){},...extra};for(const fn of handlers[name+':'+type]||[])fn(e)};
const start=JSON.stringify(current);
fire('canvas','mousedown');fire('window','mousemove',{clientX:430});for(const f of raf.values())f();raf.clear();assert.equal(JSON.stringify(current),start);assert.equal(previewSets.length,1);assert.equal(rebuildCount,0);assert.equal(drawNowCount,1);
fire('window','mousemove',{clientX:430});for(const f of raf.values())f();raf.clear();assert.equal(previewSets.length,1);assert.equal(rebuildCount,0);
fire('window','mouseup');assert.equal(hist.length,1);assert.notEqual(JSON.stringify(current),start);
const saved=JSON.stringify(current);fire('canvas','mousedown');fire('window','mousemove',{clientX:450});fire('window','keydown',{key:'Escape'});fire('window','mouseup');assert.equal(hist.length,1);assert.equal(JSON.stringify(current),saved);
const beforeKeys=JSON.stringify(current),previewBefore=previewSets.length;fire('window','keydown',{key:'ArrowRight'});fire('window','keydown',{key:'ArrowRight'});fire('window','keydown',{key:'ArrowRight'});assert.equal(hist.length,1);assert.equal(JSON.stringify(current),beforeKeys);assert.ok(previewSets.length>=previewBefore+3);assert.equal(rebuildCount,0);fire('window','keyup',{key:'ArrowRight'});assert.equal(hist.length,2);assert.equal(current._web_displays[0].x,hist[0]._web_displays[0].x+1.5);
doc.activeElement={tagName:'INPUT'};fire('window','keydown',{key:'ArrowRight'});fire('window','keyup',{key:'ArrowRight'});assert.equal(hist.length,2);
fire('canvas','mousedown');fire('window','mousemove',{clientX:450});ctx.replacement=structuredClone(p);vm.runInContext('apply(replacement)',ctx);fire('window','mouseup');assert.equal(hist.length,2);assert.deepEqual(current,p);
console.log('Z151: walls, metadata, locks, perspective, GPU drag, batched keyboard commit and cancel PASS');
