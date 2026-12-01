const assert=require('node:assert/strict'),P=require('../web/display_picking');
const identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
const triangle=(category,z=0)=>({category,type:'tri',alpha:1,rawV:[-1,-1,z,1,-1,z,0,1,z]});
assert.equal(P.hit([triangle('web_display_module:abc')],identity,0,0),'abc');
assert.equal(P.hit([triangle('tilting_tft_fast_frame')],identity,0,0),'primary');
assert.equal(P.hit([triangle('web_display_module:abc'),triangle('shell',-.5)],identity,0,0),null);
assert.equal(P.hit([triangle('shell',.5),triangle('web_display_module:abc')],identity,0,0),'abc');
assert.equal(P.hit([triangle('web_display_module:abc')],identity,.9,.9),null);
assert.equal(P.hit([],identity,0,0),null);
assert.equal(P.hit([triangle('web_display_module:abc',2)],identity,0,0),null);
// Instalacja przechowuje już przekształcone trójkąty i usuwa je z nowym projektem.
let handler,selected=null;
const v={meshes:[triangle('web_display_module:locked')],canvas:{width:100,height:100,addEventListener:(event,fn)=>handler=fn,getBoundingClientRect:()=>({left:0,top:0,width:100,height:100})},finalizeOrderedBatches(){this.meshes=[]},clear(){},mul:()=>identity,ry(){},rx(){},trans(){},persp(){}};
P.install(v,id=>selected=id);v.finalizeOrderedBatches();assert.equal(v.displayPickMeshes.length,1);
handler({button:0,clientX:50,clientY:50,preventDefault(){}});assert.equal(selected,'locked');
selected=null;handler({button:0,shiftKey:true});assert.equal(selected,null);
v.clear();assert.equal(v.displayPickMeshes.length,0);
console.log('Z150 picking: PASS');
