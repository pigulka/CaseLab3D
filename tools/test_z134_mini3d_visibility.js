// Test rzeczywistych funkcji paska Mini3D, bez zależności od WebGL.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../web/desktop_viewer.html'),'utf8');
const names=['visibilityContext','visibilityScope','enableManualVisibility','updateScopeControls','scopeAllowsExact','exactPartsVisible','vis'];
const source=names.map(n=>html.split('\n').find(l=>l.startsWith(`function ${n}(`))).join('\n');
assert(!source.includes('undefined'));
const fields={};
for(const id of ['body','lid','pcb','lipo','bottomCover','panels','frames','display','posts','lightpipe','printModel','mode']){
 const label={style:{display:'none'}};fields[id]={checked:true,disabled:true,value:'assembly',closest:()=>label};
}
const context={fields,projectData:{},projectSessionId:'session1',projectKey:'project1',manualVisibilityContext:'',scope:'lid',exactModes:['body','lid','battery_cover'],
 $:id=>fields[id],projectionScope:()=>context.scope,scopeBase:s=>(s||context.scope).replace(/_inside$/,''),scopeIsInside:s=>s.endsWith('_inside'),integratedPanel:()=>false,projectExplodeGap:()=>6};
vm.createContext(context);vm.runInContext(source,context);
context.updateScopeControls();
for(const id of ['pcb','lipo','bottomCover']){assert.equal(fields[id].disabled,false);assert.equal(fields[id].closest().style.display,'flex');}
assert.equal(context.vis().pcb,false); // Zachowany filtr początkowego rzutu.
context.enableManualVisibility();
for(const key of ['pcb','lipo','bottomCover'])assert.equal(context.vis()[key],true);
assert(context.exactPartsVisible().includes('battery_cover'));
fields.bottomCover.checked=false;
assert.equal(context.vis().bottomCover,false);
assert(!context.exactPartsVisible().includes('battery_cover'));
fields.body.checked=false;assert.equal(context.vis().body,false);
context.scope='front';assert.equal(context.visibilityScope(),'front');
context.enableManualVisibility();assert.equal(context.visibilityScope(),'auto');
context.projectKey='project2';assert.equal(context.visibilityScope(),'front');
console.log('PASS Z134: dostępne kontrolki, ręczna widoczność FAST/STL, zmiana rzutu/projektu');
