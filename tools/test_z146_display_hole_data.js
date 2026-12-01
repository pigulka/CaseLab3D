const assert=require('node:assert/strict'),M=require('../web/display_modules');
const d={id:'A',name:'TFT',wall:'front',x:0,y:0,z:15,window_w:20,window_h:10,module_w:24,module_h:14,recess_depth:.5,enabled:true,locked:false};
let p=M.update({wall:2,holes:[]},d);
p.holes[0].custom={nested:[1,2,3]};p.holes[0].uuid='kept';p.holes[0].id='external-id';
p.holes.splice(1,0,{id:'other',_core_id:'other',name:'Independent'});
const before=JSON.stringify(p),q=M.update(p,{...d,window_w:21,x:4});
assert.deepEqual(q.holes.map(h=>h._core_id),['A:window','other','A:pocket']);
assert.deepEqual(q.holes[0].custom,p.holes[0].custom);assert.equal(q.holes[0].uuid,'kept');assert.equal(q.holes[0].id,'external-id');assert.equal(q.holes[0].x,4);assert.equal(q.holes[0].w,21);assert.deepEqual(q.holes[1],p.holes[1]);assert.equal(JSON.stringify(p),before);
const r=M.update(q,{...q._web_displays[0],recess_depth:0});assert.deepEqual(r.holes.map(h=>h._core_id),['A:window','other']);assert.equal(r.holes[0].uuid,'kept');
assert.deepEqual(M.update(q,q._web_displays[0],true).holes,[p.holes[1]]);
for(const changes of [{type:'circle'},{radius:2},{rotate:30},{rotation:45},{panel_feature_side:'inside'}]){
 const edit=structuredClone(p);Object.assign(edit.holes[0],changes);const snapshot=JSON.stringify(edit);
 assert.equal(M.drift(edit,d),true);assert.throws(()=>M.update(edit,{...d,x:9}));assert.throws(()=>M.adopt(edit,'A'));assert.equal(JSON.stringify(edit),snapshot);
}
const dup=structuredClone(p);dup.holes[2]._core_id='A:window';assert.equal(M.drift(dup,d),true);
const collision={wall:2,holes:[{id:'A:window',_core_id:'unrelated'}]};assert.throws(()=>M.update(collision,d),/zajęty/);assert.equal(collision.holes.length,1);
const roundtrip=JSON.parse(JSON.stringify(q));assert.equal(M.drift(roundtrip,roundtrip._web_displays[0]),false);assert.deepEqual(roundtrip.holes[0].custom,p.holes[0].custom);
console.log('Z150: metadata, IDs, order, remove, drift and JSON roundtrip PASS');
