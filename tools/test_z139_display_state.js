const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const M=require('../web/display_modules'),I=require('../web/project_integrity');
const d={id:'A',name:'A',wall:'front',x:0,y:0,z:25,window_w:20,window_h:10,module_w:24,module_h:14,recess_depth:.5,enabled:true,locked:false,custom:{keep:1}};
let p=M.update({wall:2,holes:[]},d);p=M.update(p,{...d,id:'B'});
const q=M.update(p,{...d,x:3});assert.deepEqual(q._web_displays.map(d=>d.id),['A','B']);assert.equal(q._web_displays[0].custom.keep,1);
const changed=structuredClone(p);changed.holes[0].w=22;const before=JSON.stringify(changed);assert.equal(M.drift(changed,d),true);assert.throws(()=>M.update(changed,{...d,x:5}));assert.equal(JSON.stringify(changed),before);
const els=new Map();function el(id){if(!els.has(id))els.set(id,{value:'',checked:false,hidden:false,textContent:'',replaceChildren(){},append(){},classList:{toggle(){}},style:{}});return els.get(id)}
let current=p;
const ctx=vm.createContext({DisplayModules:M,CaseLabIntegrity:I,DisplayPicking:require("../web/display_picking"),viewer:{canvas:{addEventListener(){}},finalizeOrderedBatches(){},clear(){}},updateLive(){},structuredClone,crypto:require('node:crypto').webcrypto,
 document:{getElementById:el,querySelectorAll:()=>[],createElement:()=>({classList:{toggle(){}},style:{}})},project:()=>current,apply:x=>{current=x},historyApplying:true,applyWorkspace(){},pushHistory(){},scheduleAutosave(){},notify(){}});
vm.runInContext(fs.readFileSync(require.resolve('../web/display_workspace.js'),'utf8'),ctx);
vm.runInContext("selectDisplayModule('A')",ctx);assert.equal(el('displayModule_x').value,0);
el('displayModule_x').value='99';ctx.next=q;vm.runInContext('apply(next)',ctx);assert.equal(el('displayModule_x').value,3);
vm.runInContext('historyApplying=false;apply(next)',ctx);assert.equal(vm.runInContext('activeDisplayModule',ctx),'primary');assert.equal(el('additionalDisplayEditor').hidden,true);
const vctx=vm.createContext({});vm.runInContext(fs.readFileSync(require.resolve('../web/live_viewer.js'),'utf8')+';this.V=CaseLabLiveViewer',vctx);
const v=Object.create(vctx.V.prototype),boxes=[];v.num=(p,k,f=0)=>Number(p[k]??f);v.box=(...a)=>boxes.push(a);v.withGeometryCategory=(c,fn)=>fn();
const geometry={_web_display_workspace:true,wall:3,_web_displays:[d]};
const view={W:80,L:100,H:40,roof:2,lidDy:10,lidDz:30,lidOn:true,bodyOn:false,isTwoHalves:true,split:20,vis:{display:true}};
v.drawWebDisplayModules(geometry,view);assert.equal(boxes.length,1);assert.equal(boxes[0][2],25);assert.equal(boxes[0][1],-46.7);
boxes.length=0;v.drawWebDisplayModules(geometry,{...view,lidOn:false,bodyOn:true});assert.equal(boxes.length,1);assert.equal(boxes[0][2],25);assert.equal(boxes[0][1],-46.7);
boxes.length=0;geometry._web_displays=[{...d,wall:'lid'}];v.drawWebDisplayModules(geometry,{...view,isTwoHalves:false});assert.equal(boxes[0][2],69.7);
console.log('PASS Z139: odświeżanie formularza po Undo/load, reset wyboru, kolejność, metadane, ochrona zmienionych otworów, pozycja modułu w LID i wnęce');

const adopted=M.adopt(changed,'A');assert.equal(adopted._web_displays[0].window_w,22);assert.deepEqual(adopted.holes,changed.holes);assert.equal(M.drift(adopted,adopted._web_displays[0]),false);
const broken=structuredClone(changed);broken.holes[1].x=5;assert.throws(()=>M.adopt(broken,'A'));
console.log('PASS Z139: przejęcie wymiarów z otworów bez zmiany geometrii; odmowa niespójnej kieszeni');
