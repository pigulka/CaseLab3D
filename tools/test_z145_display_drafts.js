const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const D=require('../web/display_modules'),I=require('../web/project_integrity');
const d={id:'A',name:'A',wall:'front',x:0,y:0,z:15,window_w:20,window_h:10,module_w:24,module_h:14,recess_depth:.5,enabled:true,locked:false};
let current=D.update({wall:2,holes:[]},d);current=D.update(current,{...d,id:'B'});
const elements=new Map(),messages=[];
function el(id){if(!elements.has(id))elements.set(id,{value:'',checked:false,hidden:false,replaceChildren(){},append(){},classList:{toggle(){}},style:{}});return elements.get(id)}
const context=vm.createContext({DisplayModules:D,CaseLabIntegrity:I,structuredClone,crypto:require('node:crypto').webcrypto,DisplayPicking:{install(){}},viewer:{},updateLive(){},document:{getElementById:el,querySelectorAll:()=>[],createElement:()=>({classList:{toggle(){}},style:{}})},project:()=>structuredClone(current),apply:p=>current=p,historyApplying:false,applyWorkspace(){},pushHistory(){},scheduleAutosave(){},notify:msg=>messages.push(msg)});
vm.runInContext(fs.readFileSync(require.resolve('../web/display_workspace'),'utf8'),context);
const run=s=>vm.runInContext(s,context);
assert.equal(run("selectDisplayModule('A')"),true);el('displayModule_x').value='12';
assert.equal(run('displayFormDirty()'),true);assert.equal(run("selectDisplayModule('B')"),false);
assert.equal(run('activeDisplayModule'),'A');assert.equal(el('displayModule_x').value,'12');
assert.throws(()=>run('requireSavedDisplayForm()'),/niezapisane/);
el('discardDisplayForm').onclick();assert.equal(run('displayFormDirty()'),false);assert.equal(Number(el('displayModule_x').value),0);
el('displayModule_x').value='12';el('saveDisplayModule').onclick();assert.equal(current._web_displays[0].x,12);assert.equal(run('displayFormDirty()'),false);
assert.equal(run("selectDisplayModule('B')"),true);assert.equal(Number(el('displayModule_x').value),0);
run("selectDisplayModule('new')");el('displayModule_name').value='Szkic';assert.equal(run("selectDisplayModule('A')"),false);
el('discardDisplayForm').onclick();assert.equal(run("selectDisplayModule('A')"),true);
// Rzeczywiste funkcje historii aplikacji: stan sprzed ruchu nie gubi wcześniejszej edycji.
const src=fs.readFileSync(require.resolve('../web/app'),'utf8');
const begin=src.indexOf('function pushHistory('),end=src.indexOf('function scheduleAutosave()',begin);
let state={parameter:2,x:0},timers=[];
const hc=vm.createContext({historyApplying:false,editHistory:[{json:JSON.stringify({parameter:1,x:0}),label:'Start'}],editHistoryIndex:0,HISTORY_LIMIT:100,historyTimer:0,autosaveState:null,stableProjectSnapshot:()=>JSON.stringify(state),updateHistoryUi(){},scheduleAutosave(){},clearTimeout(){},setTimeout(){},apply:p=>state=p,updateLive(){},draw(){},notify(){},historyLabel:()=>''});
vm.runInContext(src.slice(begin,end),hc);
vm.runInContext("pushHistory('Stan przed przesunięciem')",hc);state={parameter:2,x:5};vm.runInContext("pushHistory('Przesunięto wyświetlacz',true);undoEdit()",hc);
assert.deepEqual(JSON.parse(JSON.stringify(state)),{parameter:2,x:0});vm.runInContext('redoEdit()',hc);assert.deepEqual(JSON.parse(JSON.stringify(state)),{parameter:2,x:5});
console.log('Z150 drafts, explicit discard, save, new module draft, real Undo/Redo PASS');
