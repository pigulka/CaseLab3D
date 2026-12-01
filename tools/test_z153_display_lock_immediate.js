const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const D=require('../web/display_modules'),I=require('../web/project_integrity');
global.DisplayModules=D;const M=require('../web/display_move');
const d={id:'A',name:'A',wall:'front',x:0,y:0,z:15,window_w:20,window_h:10,module_w:24,module_h:14,recess_depth:.5,enabled:true,locked:true};
let current=D.update({wall:2,holes:[]},d),historyTimer=0;
const elements=new Map(),messages=[];
function el(id){
 if(!elements.has(id))elements.set(id,{value:'',checked:false,hidden:false,replaceChildren(){},append(){},scrollIntoView(){},classList:{toggle(){}},style:{}});
 return elements.get(id);
}
const viewer={setCategoryHighlight(){},clearCategoryHighlight(){},drawNow(){}};
const context=vm.createContext({
 DisplayModules:D,DisplayMove:M,CaseLabIntegrity:I,structuredClone,crypto:require('node:crypto').webcrypto,
 DisplayPicking:{install(){}},viewer,updateLive(){},document:{getElementById:el,querySelectorAll:()=>[],createElement:()=>({classList:{toggle(){}},style:{}})},
 project:()=>structuredClone(current),apply:p=>current=p,historyApplying:false,applyWorkspace(){},pushHistory(){},scheduleAutosave(){},notify:msg=>messages.push(msg),
 historyTimer,clearTimeout(){}
});
vm.runInContext(fs.readFileSync(require.resolve('../web/display_workspace'),'utf8'),context);
const run=s=>vm.runInContext(s,context);
assert.equal(run("selectDisplayModule('A')"),true);
assert.equal(el('displayModule_locked').checked,true);
// Użytkownik ma inny niezapisany szkic, ale samo odblokowanie ma zapisać się natychmiast
// i nie może przy okazji zapisać ani zgubić szkicu formularza.
el('displayModule_x').value='12';
el('displayModule_locked').checked=false;el('displayModule_locked').onchange();
assert.equal(current._web_displays[0].locked,false);
assert.equal(current.holes.every(h=>h.locked===false),true);
assert.equal(current._web_displays[0].x,0);               // szkic X nie zapisany
assert.equal(el('displayModule_x').value,'12');          // szkic X zachowany
assert.equal(run('displayFormDirty()'),true);            // tylko pozostały szkic jest dirty
assert.match(messages.at(-1),/odblokowany/i);
// Po odrzuceniu szkicu formularz i projekt są zgodne, a ruch nie jest blokowany.
el('discardDisplayForm').onclick();
assert.equal(run('displayFormDirty()'),false);
assert.doesNotThrow(()=>M.move(current,'A',.5,0));
// Zablokowanie również działa natychmiast i od razu blokuje ruch.
el('displayModule_locked').checked=true;el('displayModule_locked').onchange();
assert.equal(current._web_displays[0].locked,true);
assert.equal(current.holes.every(h=>h.locked===true),true);
assert.equal(run('displayFormDirty()'),false);
assert.throws(()=>M.move(current,'A',.5,0),/zablokowany/i);
console.log('Z153 immediate display lock/unlock, preserved draft and 3D move gate PASS');
