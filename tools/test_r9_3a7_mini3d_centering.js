const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'web', 'live_viewer.js'), 'utf8') + '\n;globalThis.CaseLabLiveViewer=CaseLabLiveViewer;';
const ctx = {console, globalThis:{}};
ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(src, ctx, {filename:'live_viewer.js'});
const C = ctx.CaseLabLiveViewer;
assert(C, 'CaseLabLiveViewer not exposed');

function viewer(sceneBounds, aspect=0.44){
  const v=Object.create(C.prototype);
  v.sceneBounds=sceneBounds;
  v.bounds={W:80,L:120,H:35};
  v.rotX=0.68;v.rotY=-0.72;v.viewportAspect=aspect;
  v.canvas={width:586,height:1005};
  v.viewportMetrics={cssWidth:586,cssHeight:1005};
  v.resize=()=>false;v.updateInfo=()=>{};v.draw=()=>{};
  return v;
}
function projectedExtrema(v){
  const pts=v.cameraSpaceCorners();
  const tanV=Math.tan(Math.PI/8);
  const hf=2*Math.atan(tanV*v.viewportAspect),tanH=Math.tan(hf/2);
  let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;
  for(const p of pts){
    const den=v.distance-p.z;
    const x=(p.x+v.panX)/den/tanH;
    const y=(p.y+v.panY)/den/tanV;
    minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);
  }
  return {minX,maxX,minY,maxY};
}

// Asymetryczna scena celowo imituje elementy wystające/overlay dokładnego modelu.
const v=viewer({minX:-28,maxX:57,minY:-71,maxY:49,minZ:-8,maxZ:46,count:8});
v.fit();
const e=projectedExtrema(v);
assert(Math.abs(e.minX+e.maxX)<1e-5, `X not centered: ${JSON.stringify(e)}`);
assert(Math.abs(e.minY+e.maxY)<1e-5, `Y not centered: ${JSON.stringify(e)}`);
assert(Math.max(Math.abs(e.minX),Math.abs(e.maxX),Math.abs(e.minY),Math.abs(e.maxY))<=1/1.10+1e-3, `not fitted: ${JSON.stringify(e)}`);

// Granice sceny muszą pochodzić z realnych wierzchołków, także Z<0.
const b=v.computeSceneBounds([{rawV:[-5,-7,-2, 9,11,17, 1,3,4]},{rawV:[-8,2,6, 4,-13,8]}]);
assert.deepStrictEqual(JSON.parse(JSON.stringify(b)), {minX:-8,maxX:9,minY:-13,maxY:11,minZ:-2,maxZ:17,count:5});
console.log('R9.3A7 Mini3D centering: PASS');
