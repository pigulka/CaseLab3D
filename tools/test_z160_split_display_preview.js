const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../web/live_viewer.js'),'utf8');
const ctx=vm.createContext({console,Float32Array,performance:{now:()=>0}});
vm.runInContext(source+';this.Viewer=CaseLabLiveViewer',ctx);
const v=Object.create(ctx.Viewer.prototype);
v.num=(p,k,f=0)=>Number(p?.[k]??f);
v.withGeometryCategory=(c,fn)=>fn();

const boxes=[];
v.box=(...a)=>boxes.push(a);
const p={
  _web_display_workspace:true,wall:2,wall_front:2,
  _web_displays:[{
    id:'front-screen',name:'FRONT TFT',wall:'front',x:0,y:0,z:20,
    module_w:28,module_h:16,recess_depth:0,enabled:true,_display_half:'split'
  }]
};
const view={W:74,L:92.4,H:42,roof:2,lidDy:10,lidDz:24,lidOn:true,bodyOn:true,isTwoHalves:true,split:21,vis:{display:true}};
v.drawWebDisplayModules(p,view);
assert.equal(boxes.length,1,'SPLIT TFT must stay one physical module');
assert.equal(boxes[0][2],20,'physical TFT must stay at its real global Z in exploded view');
assert.equal(boxes[0][1],-92.4/2+2+.8,'physical TFT must stay on real FRONT plane, not follow LID/BODY explode offsets');
assert.equal(boxes[0][5],16,'physical TFT keeps full module height');

assert.equal(typeof v.clipDisplayHoleToZRange,'function','viewer must expose split-hole clipping helper');
const hole={_display_module_id:'front-screen',x:0,y:0,z:20,w:24,h:12,type:'rect',rotate:0};
const body=v.clipDisplayHoleToZRange(hole,2,21,0,0);
const lid=v.clipDisplayHoleToZRange(hole,21,40,10,24);
assert.ok(body&&lid,'crossing window must create a piece in BODY and LID');
assert.deepEqual([body.h,body.z],[7,17.5]);
assert.deepEqual([lid.h,lid.z],[5,47.5]);
assert.equal(body.y,0);
assert.equal(lid.y,10);

console.log('Z160 split display preview: one physical TFT + clipped BODY/LID window PASS');
