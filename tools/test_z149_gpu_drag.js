const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const Move=require('../web/display_move');
const ctx=vm.createContext({console,TextDecoder,Float32Array,Map,Set,Math,Number,Array,Object,String,Error,performance:{now:()=>0}});
vm.runInContext(fs.readFileSync(require.resolve('../web/live_viewer'),'utf8')+';this.V=CaseLabLiveViewer',ctx);
const V=ctx.V,v=Object.create(V.prototype);
v.categoryPreviewOffsets=new Map();let queued=0;v.draw=()=>queued++;
assert.deepEqual({...v.setCategoryPreviewOffset('web_display_module:screen',{x:2,y:3,z:4},false)},{x:2,y:3,z:4});
assert.equal(queued,0);assert.deepEqual({...v.categoryPreviewOffsets.get('web_display_module:screen')},{x:2,y:3,z:4});
v.clearCategoryPreviewOffset('web_display_module:screen',false);assert.equal(v.categoryPreviewOffsets.size,0);
assert.throws(()=>v.setCategoryPreviewOffset('x',{x:Infinity},false));

// Renderer: shell uses base MVP, selected display gets baseModel * translation.
const mvpCalls=[];
const g={ARRAY_BUFFER:1,FLOAT:2,TRIANGLES:3,LINES:4,COLOR_BUFFER_BIT:1,DEPTH_BUFFER_BIT:2,BLEND:5,DEPTH_TEST:6,SRC_ALPHA:7,ONE_MINUS_SRC_ALPHA:8,
 viewport(){},colorMask(){},depthMask(){},clearDepth(){},clear(){},useProgram(){},bindBuffer(){},enableVertexAttribArray(){},vertexAttribPointer(){},uniform3fv(){},uniform1f(){},drawArrays(){},disable(){},enable(){},blendFunc(){},
 uniformMatrix4fv(loc,_transpose,value){if(loc==='mvp')mvpCalls.push(Array.from(value))}};
Object.assign(v,{gl:g,canvas:{width:800,height:600},rotX:0,rotY:0,panX:0,panY:0,distance:100,pr:'tri',linePr:'line',umodel:'model',umvp:'mvp',ucolor:'color',ualpha:'alpha',ap:0,an:1,lineAp:2,lineUmvp:'line_mvp',lineUcolor:'line_color',lineUalpha:'line_alpha',projectTextLabels(){},
 meshes:[
  {type:'tri',alpha:1,layer:0,category:'shell',bp:{},bn:{},count:3,color:[1,1,1]},
  {type:'tri',alpha:1,layer:0,category:'web_display_module:screen',bp:{},bn:{},count:3,color:[0,1,0]}
 ]});
v.setCategoryPreviewOffset('web_display_module:screen',{x:5,y:0,z:0},false);v.drawNow();
assert.equal(mvpCalls.length,2);
const model=v.mul(v.ry(0),v.rx(0)),view=v.trans(0,0,-100),proj=v.persp(Math.PI/4,800/600,.1,1100);
const base=Array.from(v.mul(proj,v.mul(view,model)));
const moved=Array.from(v.mul(proj,v.mul(view,v.mul(model,v.trans(5,0,0)))));
const close=(a,b)=>a.length===b.length&&a.every((x,i)=>Math.abs(x-b[i])<1e-6);
assert.ok(close(mvpCalls[0],base),'shell matrix must stay unchanged');
assert.ok(close(mvpCalls[1],moved),'display matrix must include preview translation');

// DisplayMove itself must never invoke rebuild for the transient frame.
let rebuilds=0,paints=0,last=null;
const fake={rebuild(){rebuilds++},setCategoryPreviewOffset(category,offset,redraw){last={category,offset,redraw}},clearCategoryPreviewOffset(){},drawNow(){paints++}};
Move.preview(fake,'screen','left',1.5,-2);assert.equal(rebuilds,0);assert.equal(paints,1);assert.deepEqual(last,{category:'web_display_module:screen',offset:{x:0,y:1.5,z:-2},redraw:false});
console.log('Z150 GPU category transform, isolated MVP and zero-rebuild preview PASS');
