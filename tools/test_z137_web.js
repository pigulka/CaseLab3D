const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'..'), I=require('../web/project_integrity.js');
assert.throws(()=>I.project({holes:[42]}));assert.throws(()=>I.project({x:Infinity}));
assert.equal(I.project({_type:'CaseLab3D_project_wrapper',params:{name:'wrapped'}}).name,'wrapped');
assert.equal(I.number('2,5','X'),2.5);assert.throws(()=>I.number('nan','X'));assert.throws(()=>I.number('','X'));
assert.equal(I.target([{id:'B'},{id:'A'}],'A'),1);assert.equal(I.target([{id:'B'}],'A'),-1);
assert.equal(I.target([{id:'A'},{id:'A'}],'A'),-1);
assert.equal(I.copy({_core_id:'A',custom:123}).custom,123);assert.equal(I.copy({_core_id:'A'})._core_id,undefined);
assert.throws(()=>I.edit({locked:true,x:2},{locked:true,x:3},{}));I.edit({locked:true,x:2},{locked:false,x:2},{});
const src=fs.readFileSync(path.join(root,'web/app.js'),'utf8'), html=fs.readFileSync(path.join(root,'web/index.html'),'utf8');
const elements=new Map();
for(const m of html.matchAll(/<(input|select|span|div|p)[^>]*\bid="([^"]+)"[^>]*>/g)){
 const tag=m[0],id=m[2],initial=tag.match(/\bvalue="([^"]*)"/)?.[1]||'';
 elements.set(id,{value:initial,checked:/\bchecked\b/.test(tag),type:/type="checkbox"/.test(tag)?'checkbox':'text',tagName:m[1].toUpperCase(),options:[],
 hasAttribute:k=>k==='data-num'&&/data-num/.test(tag),addEventListener(){},add(o){this.options.push(o)},
 setAttribute(){},removeAttribute(){},classList:{add(){},remove(){},toggle(){}}});
}
const context=vm.createContext({document:{getElementById:id=>elements.get(id),querySelectorAll:()=>[]},CaseLabIntegrity:I,structuredClone,Option:function(t,v){return {text:t,value:v}},fit(){},draw(){},updateLive(){}});
vm.runInContext(src.slice(0,src.indexOf('const canvas'))+'\nlet loadedProject={};\n'+src.slice(src.indexOf('function project(){'),src.indexOf('function resize(){')),context);
vm.runInContext("apply({name:'A',case_w:80,case_l:100,case_h:30,wall:2,wall_front:2,wall_back:4,wall_left:3,wall_right:5,tilting_display_enabled:true,tilting_display_angle_deg:45,custom:{keep:99}})",context);
let p=vm.runInContext('project()',context);
assert.equal(p.wall_back,4);assert.equal(p.wall_right,5);assert.equal(p.custom.keep,99);assert.equal(p.tilting_display_angle_deg,45);assert.equal(p.lid_mode,'tilting_tft');
vm.runInContext("apply({name:'B',case_w:70,case_l:90,case_h:30,wall:2})",context);
p=vm.runInContext('project()',context);assert.equal(p.tilting_display_enabled,undefined);assert.equal(elements.get('tilting_display_enabled').checked,false);assert.equal(elements.get('wall_back').value,2);
elements.get('tilting_display_enabled').checked=true;elements.get('tilting_display_angle_deg').value='15';
vm.runInContext("changedFields.add('tilting_display_enabled');changedFields.add('tilting_display_angle_deg')",context);
p=vm.runInContext('project()',context);assert.equal(p.tilting_display_angle_deg,15);assert.equal(p.lid_mode,'tilting_tft');
for(const field of ['tilting_display_mode','tilting_display_angle_deg','z47_parametric_tft_pocket_enabled','lid_inside_usb_pocket_enabled','holeFeatureMode','holeFeatureDepth'])assert.ok(elements.has(field),field);
assert.ok(src.includes("'lidparts','tft','preview'"));
console.log('PASS Z137: izolacja projektów, ściany, TFT roundtrip, walidacja, blokady, stabilne ID, kopie');
// R7.4: formularz otworu jest wyłącznie klientem Shared Command API.
(async()=>{
vm.runInContext(`
function createHoleId(){return 'new-id'}
function isHoleEnabled(h){return !!h&&h.enabled!==false&&h.enabled!==0&&String(h.enabled).toLowerCase()!=='false'}
function projectHoles(source){return Array.isArray(source)?structuredClone(source):[]}
let editingHoleIndex=1,editingHoleId='A',selectedHoleId='A',pendingHolePresetExtras={};
let sentCommand=null;
async function sendProjectCommand(command,payload){sentCommand={command,payload};return {contract_version:'1.0',command,changed:true,snapshot:project(),fingerprint:'test'}}
function closeHoleDialog(){}
function notify(){}
`,context);
const saveStart=src.indexOf('async function saveHole(){');
const saveEnd=src.indexOf('async function deleteHole(){');
assert.ok(saveStart>=0&&saveEnd>saveStart,'R7.4 saveHole command wrapper');
vm.runInContext(src.slice(saveStart,saveEnd),context);
vm.runInContext("apply({name:'test',case_w:70,case_l:90,case_h:30,wall:2,holes:[{id:'A',_core_id:'core-A',name:'A',wall:'back',type:'circle',w:4,h:4,radius:0,x:0,y:0,z:10,enabled:false,locked:false,feature_mode:'cut',feature_depth:1,custom:99},{id:'B',name:'B',w:3,h:3}]})",context);
for(const [id,value] of Object.entries({holeName:'A',holeWall:'back',holeType:'circle',holeW:'6',holeH:'4',holeRadius:'0',holeX:'0',holeY:'0',holeZ:'10',holeFeatureMode:'recess',holeFeatureDepth:'1,5'}))elements.get(id).value=value;
elements.get('holeEnabled').checked=false;elements.get('holeLocked').checked=false;
await vm.runInContext('saveHole()',context);
const sent=vm.runInContext('sentCommand',context);
assert.equal(sent.command,'hole.update');assert.equal(sent.payload.selector.id,'A');
assert.equal(sent.payload.changes._core_id,'core-A');assert.equal(sent.payload.changes.custom,99);assert.equal(sent.payload.changes.w,6);assert.equal(sent.payload.changes.h,4);assert.equal(sent.payload.changes.radius,0);assert.equal(sent.payload.changes.feature_depth,1.5);assert.equal(sent.payload.changes.enabled,false);
assert.ok(!src.includes('function normalizeHole('),'normalizacja otworu należy do core');
assert.ok(src.includes("fetch('/api/command'"),'frontend używa Command Gateway');
console.log('PASS Z137/R7.4: formularz otworu wysyła hole.update; normalizacja średnicy i metadanych należy do core');
})().catch(error=>{console.error(error);process.exitCode=1});
