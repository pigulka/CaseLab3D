const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const ctx=vm.createContext({});
vm.runInContext(fs.readFileSync(require.resolve('../web/live_viewer.js'),'utf8')+';this.V=CaseLabLiveViewer',ctx);
const v=Object.create(ctx.V.prototype),boxes=[];
v.num=(p,k,f=0)=>Number(p[k]??f);
v.box=(...a)=>boxes.push(a);
v.withGeometryCategory=(c,fn)=>fn();

const p={
  _web_display_workspace:true,wall:2,wall_front:2,
  _web_displays:[{
    id:'front-tft',name:'FRONT TFT',wall:'front',x:0,y:0,z:20,
    window_w:24,window_h:12,module_w:28,module_h:16,recess_depth:0,
    enabled:true,locked:false,_display_half:'split'
  }]
};
const view={W:74,L:92.4,H:42,roof:2,lidDy:18,lidDz:26,lidOn:true,bodyOn:true,isTwoHalves:true,split:21,vis:{display:true}};
v.drawWebDisplayModules(p,view);

// Z160: fizyczny TFT jest JEDEN. Podział BODY/LID dotyczy wyłącznie otworu/kieszeni.
assert.equal(boxes.length,1,'split TFT must be rendered as one physical module');
assert.equal(boxes[0][0],0);
assert.equal(boxes[0][2],20,'physical TFT keeps its real joined-case Z position');
assert.equal(boxes[0][3],28);
assert.equal(boxes[0][5],16);
console.log('Z160 single physical TFT across BODY/LID seam PASS');
