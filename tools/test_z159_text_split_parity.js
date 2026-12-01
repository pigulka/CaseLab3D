const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');

const src=fs.readFileSync(require.resolve('../web/live_viewer.js'),'utf8');
const ctx=vm.createContext({console,Map,Set,Math,Number,String,Array,Object,JSON,structuredClone});
vm.runInContext(src+';this.Viewer=CaseLabLiveViewer',ctx);
const v=Object.create(ctx.Viewer.prototype);
v.textLayer=null;
v.textLabels=[];
v.pendingTextKeys=new Set();

const p={
  shell_construction_mode:'2 połówki poziome',
  shell_split_z:20,
  case_h:40,
  _preview_auto_part_visibility:{body:true,front:true,back:true,left:true,right:true,lid:true},
  texts:[{
    id:'seam-text',name:'SEAM',text:'SEAM',wall:'front',
    x:0,y:0,z:20,size:8,rotate:0,mode:'raised',enabled:true,
  }],
};

v.collectTextLabels(p,80,100,40,2,2,2,2,2,10,30,new Set(),{
  mode:'exploded',explode:30,activeSurface:'auto',body:true,lid:true,panels:true,
});

assert.equal(v.textLabels.length,2,'napis przecinający seam powinien mieć osobną część BODY i LID');
const body=v.textLabels.find(x=>x.half==='body');
const lid=v.textLabels.find(x=>x.half==='lid');
assert.ok(body,'brak części BODY');
assert.ok(lid,'brak części LID');
assert.equal(body.key,'seam-text:body');
assert.equal(lid.key,'seam-text:lid');
assert.equal(body.pos[1],-50.08,'część BODY zostaje na ścianie BODY');
assert.equal(body.pos[2],20,'część BODY nie dostaje przesunięcia exploded LID');
assert.equal(lid.pos[1],-40.08,'część LID dostaje lidDy');
assert.equal(lid.pos[2],50,'część LID dostaje lidDz');
assert.ok(Math.abs(body.clip.from-0.5)<1e-9 && Math.abs(body.clip.to-1)<1e-9,'BODY ma dolną połowę napisu');
assert.ok(Math.abs(lid.clip.from-0)<1e-9 && Math.abs(lid.clip.to-0.5)<1e-9,'LID ma górną połowę napisu');

console.log('Z159 text BODY/LID split parity PASS');
