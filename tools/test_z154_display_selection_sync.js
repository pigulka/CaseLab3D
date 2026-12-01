const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');

const handlers={canvas:{},window:{}};
const moveToggle={checked:false};
global.document={getElementById:id=>id==='displayMoveEnabled'?moveToggle:null};
global.window={addEventListener:(name,fn)=>{handlers.window[name]=fn}};
const P=require('../web/display_picking');
const identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
const triangle=(category,z=0)=>({category,type:'tri',alpha:1,rawV:new Float32Array([-1,-1,z,1,-1,z,0,1,z])});
let focusCount=0,selected=[],allow=true;
const canvas={
 width:100,height:100,
 addEventListener:(name,fn)=>{handlers.canvas[name]=fn},
 getBoundingClientRect:()=>({left:0,top:0,width:100,height:100}),
 focus:()=>focusCount++
};
const viewer={
 canvas,meshes:[],displayPickMeshes:[triangle('web_display_module:A')],
 rotX:0,rotY:0,panX:0,panY:0,distance:10,
 mul:()=>identity,ry:()=>identity,rx:()=>identity,trans:()=>identity,persp:()=>identity,
 finalizeOrderedBatches(){},clear(){},
};
P.install(viewer,(id,meta)=>{selected.push({id,source:meta?.source});return allow});

// Pojedyncze kliknięcie wybiera ekran i przekazuje źródło wyboru.
handlers.canvas.mousedown({button:0,clientX:50,clientY:50});
handlers.window.mouseup({button:0,clientX:50,clientY:50});
assert.deepEqual(selected,[{id:'A',source:'single-click'}]);
assert.equal(focusCount,1);

// Ruch >4 px to obrót/orbit, a nie zmiana aktywnego wyświetlacza.
selected=[];
handlers.canvas.mousedown({button:0,clientX:50,clientY:50});
handlers.window.mousemove({clientX:55,clientY:50});
handlers.window.mouseup({button:0,clientX:55,clientY:50});
assert.deepEqual(selected,[]);

// Dokładnie 4 px pozostaje kliknięciem (tolerancja drżenia ręki).
handlers.canvas.mousedown({button:0,clientX:50,clientY:50});
handlers.window.mousemove({clientX:54,clientY:50});
handlers.window.mouseup({button:0,clientX:54,clientY:50});
assert.equal(selected.at(-1)?.id,'A');

// W trybie bezpośredniego ruchu mousedown obsługuje display_move_ui — picking
// single-click nie może uruchamiać drugiej, konkurencyjnej ścieżki.
selected=[];moveToggle.checked=true;
handlers.canvas.mousedown({button:0,clientX:50,clientY:50});
handlers.window.mouseup({button:0,clientX:50,clientY:50});
assert.deepEqual(selected,[]);
moveToggle.checked=false;

// Odrzucony wybór (np. niezapisany formularz) nie przejmuje fokusu.
allow=false;const beforeFocus=focusCount;
handlers.canvas.mousedown({button:0,clientX:50,clientY:50});
handlers.window.mouseup({button:0,clientX:50,clientY:50});
assert.equal(selected.at(-1)?.id,'A');
assert.equal(focusCount,beforeFocus);
allow=true;

// Dwuklik pozostaje kompatybilnym fallbackiem.
selected=[];
handlers.canvas.dblclick({button:0,clientX:50,clientY:50,preventDefault(){}});
assert.deepEqual(selected,[{id:'A',source:'double-click'}]);

const workspace=fs.readFileSync(path.join(__dirname,'../web/display_workspace.js'),'utf8');
assert.match(workspace,/DisplayPicking\.install\(viewer,\(id,_meta\)=>/,'3D używa wspólnej aktywacji modułu');
assert.match(workspace,/if\(!selectDisplayModule\(id\)\)return false/,'dirty form odrzuca wybór 3D');
assert.match(workspace,/return true;/,'zaakceptowany wybór jest jawnie potwierdzany');

console.log('Z154 single-click selection, orbit threshold and list/form synchronization PASS');
