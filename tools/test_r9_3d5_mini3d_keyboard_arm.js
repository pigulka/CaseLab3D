const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');

const source=fs.readFileSync(path.join(__dirname,'../web/display_move_ui.js'),'utf8');

const windowHandlers={};
const documentHandlers={};
const canvasHandlers={};
const enabledHandlers={};
let previewCalls=0;
let selectedId=null;

const body={tagName:'BODY'};
const input={tagName:'INPUT'};
const canvas={
  tagName:'CANVAS', tabIndex:-1,
  addEventListener(type,fn){(canvasHandlers[type]??=[]).push(fn)},
  focus(){ document.activeElement=canvas; },
  getBoundingClientRect(){return {left:0,top:0,width:100,height:100}}
};
const enabled={checked:true,addEventListener(type,fn){(enabledHandlers[type]??=[]).push(fn)}};
const hud={hidden:true,textContent:''};
const document={
  activeElement:body,
  getElementById(id){if(id==='displayMoveEnabled')return enabled;if(id==='displayMoveHud')return hud;return null},
  addEventListener(type,fn){(documentHandlers[type]??=[]).push(fn)}
};
const window={
  addEventListener(type,fn){(windowHandlers[type]??=[]).push(fn)}
};
const projectObject={_web_displays:[],lid_display_x:0,lid_display_y:15};
const viewer={
  canvas,
  drag:true,
  displayPickMeshes:[{category:'primary',rawV:new Float32Array([0,0,0])}]
};
const DisplayMove={
  axes(){return ['x','y']},
  matrix(){return {}},
  point(){return [0,0]},
  move(p){return p},
  clearPreview(){},
  descriptor(){return {base:{x:0,y:15}}},
  constrain(_p,_id,u,v){return {u,v,limits:[]}},
  snapCenter(_p,_id,u,v){return {u,v,snaps:[],limits:[]}},
  preview(){previewCalls++},
  selectPreview(){return true}
};
const DisplayPicking={
  hit(){return 'primary'},
  moduleId(){return 'primary'}
};

const context={
  console, window, document, viewer, DisplayMove, DisplayPicking,
  activeDisplayModule:'primary',
  project:()=>projectObject,
  requireSavedDisplayForm:()=>{},
  selectDisplayModule:(id)=>{selectedId=id; document.activeElement=body; return true;},
  notify:()=>{}, clearTimeout:()=>{}, setTimeout:()=>0,
  historyTimer:0, pushHistory:()=>{}, historyApplying:false, apply:()=>{}, scheduleAutosave:()=>{},
  requestAnimationFrame:(fn)=>{fn();return 1}, cancelAnimationFrame:()=>{},
  liveTimer:0,
};
vm.createContext(context);
vm.runInContext(source,context,{filename:'display_move_ui.js'});

function fire(list,event){for(const fn of list||[])fn(event)}
const mouse={button:0,ctrlKey:false,altKey:false,shiftKey:false,clientX:50,clientY:50,preventDefault(){},stopImmediatePropagation(){}};
fire(canvasHandlers.mousedown,mouse);
assert.equal(selectedId,'primary','mousedown powinien wybrać główny TFT');
assert.equal(document.activeElement,canvas,'R9.3D5 ma ponownie uzbroić/fokusować canvas po selectDisplayModule');
fire(windowHandlers.mouseup,{button:0});

// Symuluj rzeczywisty problem: Edge/przebudowa DOM odbiera focus Canvasowi i activeElement wraca na BODY.
document.activeElement=body;
let prevented=false,stopped=false;
fire(windowHandlers.keydown,{key:'ArrowRight',ctrlKey:false,metaKey:false,altKey:false,shiftKey:false,preventDefault(){prevented=true},stopImmediatePropagation(){stopped=true}});
assert.equal(previewCalls,1,'strzałka ma przesunąć podgląd mimo activeElement=BODY');
assert.equal(prevented,true,'strzałka TFT ma zablokować domyślną akcję przeglądarki');
assert.equal(stopped,true,'strzałka TFT ma być przejęta przez moduł ruchu');

// Kliknięcie/fokus w formularzu musi rozbroić klawiaturę TFT.
fire(documentHandlers.focusin,{target:input});
document.activeElement=input;
fire(windowHandlers.keydown,{key:'ArrowRight',ctrlKey:false,metaKey:false,altKey:false,shiftKey:false,preventDefault(){},stopImmediatePropagation(){}});
assert.equal(previewCalls,1,'po wejściu do INPUT strzałki nie mogą ruszać TFT');

console.log('R9.3D5 Mini3D keyboard arm: BODY-focus survives, editor focus disarms PASS');
