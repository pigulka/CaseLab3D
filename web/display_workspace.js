// Z138: jeden zespół główny LID oraz niezależne moduły stałe na innych ścianach.
let activeDisplayModule='primary';
// Z150: porównujemy zawartość formularza z ostatnio wczytanym stanem.
let displayFormBaseline=null;
function displayFormSnapshot(){
 return JSON.stringify([...displayInputKeys.map(k=>String(document.getElementById('displayModule_'+k).value)),document.getElementById('displayModule_enabled').checked,document.getElementById('displayModule_locked').checked]);
}
function displayFormDraft(){
 return {values:Object.fromEntries(displayInputKeys.map(k=>[k,String(document.getElementById('displayModule_'+k).value)])),enabled:document.getElementById('displayModule_enabled').checked,locked:document.getElementById('displayModule_locked').checked};
}
function restoreDisplayFormDraft(draft){
 if(!draft)return;for(const key of displayInputKeys)document.getElementById('displayModule_'+key).value=draft.values[key];
 document.getElementById('displayModule_enabled').checked=!!draft.enabled;document.getElementById('displayModule_locked').checked=!!draft.locked;
}
function displayFormDirty(){return activeDisplayModule!=='primary'&&displayFormBaseline!==null&&displayFormSnapshot()!==displayFormBaseline}
function requireSavedDisplayForm(){
 if(displayFormDirty())throw Error('Masz niezapisane zmiany wyświetlacza. Zapisz moduł albo kliknij „Odrzuć zmiany formularza”.');
}
const displayInputKeys=['name','wall','x','y','z','window_w','window_h','module_w','module_h','recess_depth'];
function displayList(){return project()._web_displays||[]}
function syncDisplay3dSelection(){
 if(typeof DisplayMove==='undefined'||typeof viewer==='undefined'||!viewer)return false;
 const id=activeDisplayModule==='new'?null:activeDisplayModule;
 try{return DisplayMove.selectPreview(viewer,project(),id,true)}catch(_e){return false}
}
function renderDisplayWorkspace(){
 const list=document.getElementById('displayModuleList'),p=project();
 if(activeDisplayModule!=='new'&&activeDisplayModule!=='primary'&&!displayList().some(d=>d.id===activeDisplayModule))activeDisplayModule='primary';
 list.replaceChildren();
 const rows=[{id:'primary',name:'Główny TFT — LID',description:p.tilting_display_enabled?'Ruchomy · ekran + klapka + wnęka':(p.lid_display_enabled?'Stały':'Wyłączony')},
  ...displayList().map(d=>({...d,description:`${DisplayModules.drift(p,d)?'Zmienione otwory · ':''}Stały · ${d.wall.toUpperCase()} · ${d.enabled?'włączony':'wyłączony'}`}))];
 for(const row of rows){const b=document.createElement('button');b.type='button';b.textContent=row.name+' — '+row.description;b.style.cssText='width:100%;text-align:left;margin:3px 0;';b.classList.toggle('primary',activeDisplayModule===row.id);b.onclick=()=>selectDisplayModule(row.id);list.append(b)}
 for(const section of document.querySelectorAll('[data-display-primary]'))section.hidden=activeDisplayModule!=='primary';
 document.getElementById('additionalDisplayEditor').hidden=activeDisplayModule==='primary';
 document.getElementById('primaryDisplayInfo').textContent='To jeden wyświetlacz. Ustawienia modułu, ruchu, ramki i wnęki dotyczą głównego TFT w LID. Kolejny ekran dodaj przyciskiem poniżej.';
 syncDisplay3dSelection();
}
function selectDisplayModule(id){
 try{requireSavedDisplayForm()}catch(e){notify(e.message,true);return false}
 activeDisplayModule=id;applyWorkspace('tft');renderDisplayWorkspace();
 fillDisplayModuleForm();return true;
}
function fillDisplayModuleForm(){
 const id=activeDisplayModule;if(id==='primary'){displayFormBaseline=null;return}
 const d=displayList().find(d=>d.id===id)||{name:'Nowy wyświetlacz',wall:'front',x:0,y:0,z:15,window_w:24,window_h:12,module_w:28,module_h:16,recess_depth:0,enabled:true,locked:false};
 for(const key of displayInputKeys)document.getElementById('displayModule_'+key).value=d[key];
 document.getElementById('displayModule_enabled').checked=d.enabled;
 document.getElementById('displayModule_locked').checked=!!d.locked;
 document.getElementById('removeDisplayModule').hidden=id==='new';
 document.getElementById('adoptDisplayModule').hidden=id==='new';
 displayFormBaseline=displayFormSnapshot();
}
function commitDisplayModule(remove=false){
 try{
  const old=displayList().find(d=>d.id===activeDisplayModule);
  if(!old&&activeDisplayModule!=='new')throw new Error('Edytowany wyświetlacz już nie istnieje. Wybierz go ponownie.');
  const d=remove?old:{...old,id:old?.id||'display_'+crypto.randomUUID()};
  if(!d)throw new Error('Nie znaleziono wyświetlacza.');
  if(!remove){for(const key of displayInputKeys){const v=document.getElementById('displayModule_'+key).value;d[key]=['name','wall'].includes(key)?v:CaseLabIntegrity.number(v,key)}d.enabled=document.getElementById('displayModule_enabled').checked;d.locked=document.getElementById('displayModule_locked').checked}
  const requestedZ=remove?null:Number(d.z),p=DisplayModules.update(project(),d,remove);
  const savedDisplay=remove?null:(p._web_displays||[]).find(x=>x.id===d.id),savedZ=savedDisplay?Number(savedDisplay.z):null;
  activeDisplayModule=remove?'primary':d.id;
  historyApplying=true;try{apply(p)}finally{historyApplying=false}
  pushHistory(remove?'Usunięto wyświetlacz':'Zapisano wyświetlacz',true);scheduleAutosave();renderDisplayWorkspace();
  if(!remove&&Number.isFinite(requestedZ)&&Number.isFinite(savedZ)&&Math.abs(requestedZ-savedZ)>1e-9){
   const host=String(savedDisplay._display_half||'').toUpperCase();
   notify(host==='SPLIT'
    ?`Wyświetlacz przesunięto w Z: ${formatDisplayDimension(requestedZ)} → ${formatDisplayDimension(savedZ)} mm, aby cały moduł pozostał na ścianie. W tej pozycji okno i kieszeń będą podzielone między BODY i LID.`
    :`Wyświetlacz przesunięto w Z: ${formatDisplayDimension(requestedZ)} → ${formatDisplayDimension(savedZ)} mm, aby cały moduł pozostał w jednej połówce ${host}.`);
  }else notify(remove?'Usunięto wyświetlacz i jego otwory.':(String(savedDisplay?._display_half||'').toLowerCase()==='split'
   ?'Zapisano moduł. W tej pozycji okno i opcjonalna kieszeń zostaną podzielone między BODY i LID.'
   :'Zapisano moduł. STL wycina tylko okno; gabaryt modułu jest referencją/miejscem na kieszeń.'));
 }catch(e){notify(e.message,true)}
}
document.getElementById('discardDisplayForm').onclick=()=>{fillDisplayModuleForm();notify('Przywrócono formularz. Projekt bez zmian.')};
document.getElementById('addDisplayModule').onclick=()=>selectDisplayModule('new');
document.getElementById('saveDisplayModule').onclick=()=>commitDisplayModule();
document.getElementById('removeDisplayModule').onclick=()=>commitDisplayModule(true);

// Z155: okno jest wymiarem, który użytkownik najczęściej dopasowuje do widocznej
// części ekranu. Jeżeli nowe okno przestaje mieścić się w module, powiększamy
// moduł automatycznie, zachowując jego wcześniejszy zapas (minimum 2 mm/stronę).
// Zmniejszenie okna NIE zmniejsza modułu.
const displayWindowFitState={};
function formatDisplayDimension(value){
 const n=Math.round(Number(value)*1000)/1000;return Number.isInteger(n)?String(n):String(n);
}
function installDisplayWindowAutoFit(windowKey,moduleKey,label){
 const windowInput=document.getElementById('displayModule_'+windowKey),moduleInput=document.getElementById('displayModule_'+moduleKey);
 const remember=()=>{displayWindowFitState[windowKey]={windowValue:Number(windowInput.value),moduleValue:Number(moduleInput.value)}};
 windowInput.onfocus=remember;
 windowInput.onchange=()=>{
  const before=displayWindowFitState[windowKey]||{windowValue:Number(windowInput.value),moduleValue:Number(moduleInput.value)};
  const nextWindow=Number(windowInput.value),currentModule=Number(moduleInput.value);
  const grown=DisplayModules.growModuleForWindow(nextWindow,currentModule,before.windowValue,4);
  if(Number.isFinite(grown)&&grown>currentModule+1e-9){
   moduleInput.value=formatDisplayDimension(grown);
   notify(`Auto-dopasowanie: ${label} modułu ${formatDisplayDimension(currentModule)} → ${formatDisplayDimension(grown)} mm (okno ${formatDisplayDimension(nextWindow)} mm).`);
  }
  displayWindowFitState[windowKey]={windowValue:nextWindow,moduleValue:Number(moduleInput.value)};
 };
}
installDisplayWindowAutoFit('window_w','module_w','szerokość');
installDisplayWindowAutoFit('window_h','module_h','wysokość');

// Z153: blokada jest sterowaniem natychmiastowym. Checkbox nie może wyglądać na
// odblokowany, gdy projekt nadal ma zapisane locked=true. Pozostałe niezapisane
// pola formularza zachowujemy jako szkic i NIE zapisujemy ich przy zmianie blokady.
document.getElementById('displayModule_locked').onchange=()=>{
 const id=activeDisplayModule;if(id==='primary'||id==='new')return;
 const old=displayList().find(d=>d.id===id);if(!old)return;
 const input=document.getElementById('displayModule_locked'),wanted=!!input.checked,draft=displayFormDraft();
 try{
  const next=DisplayModules.update(project(),{...old,locked:wanted});
  clearTimeout(historyTimer);pushHistory('Stan przed zmianą blokady wyświetlacza');
  historyApplying=true;try{apply(next)}finally{historyApplying=false}
  // apply() wczytał nową bazę formularza z projektu. Przywracamy szkic pól
  // liczbowych/nazwy, ale blokada ma już odpowiadać faktycznemu stanowi projektu.
  draft.locked=wanted;restoreDisplayFormDraft(draft);
  pushHistory(wanted?'Zablokowano wyświetlacz':'Odblokowano wyświetlacz',true);scheduleAutosave();
  syncDisplay3dSelection();
  notify(wanted?'Wyświetlacz zablokowany.':'Wyświetlacz odblokowany. Możesz go przesuwać w 3D.');
 }catch(e){
  input.checked=!!old.locked;notify(e.message,true);syncDisplay3dSelection();
 }
};
const applyDisplaysZ138=apply;apply=function(source){
 const p=CaseLabIntegrity.project(source);
 if(p._web_displays!==undefined){
  if(!Array.isArray(p._web_displays))throw new Error('Lista wyświetlaczy jest uszkodzona.');
  const ids=new Set();for(const d of p._web_displays){DisplayModules.validate(d);if(ids.has(d.id))throw new Error('Powtórzone ID wyświetlacza.');ids.add(d.id)}
 }
 // Z139: nowy projekt resetuje wybór; Cofnij/Ponów odświeża formularz.
 if(!historyApplying||activeDisplayModule==='new')activeDisplayModule='primary';
 applyDisplaysZ138(p);renderDisplayWorkspace();fillDisplayModuleForm()
};
renderDisplayWorkspace();

document.getElementById('adoptDisplayModule').onclick=()=>{
 try{
  requireSavedDisplayForm();
  const p=DisplayModules.adopt(project(),activeDisplayModule);
  historyApplying=true;try{apply(p)}finally{historyApplying=false}
  pushHistory('Wczytano zmiany wyświetlacza z otworów',true);scheduleAutosave();notify('Ustawienia dopasowano do otworów. Geometria bez zmian.');
 }catch(e){notify(e.message,true)}
};

// Z150: dwuklik wybiera moduł, także zablokowany; nie zapisuje projektu.
// Z154: picking 3D i lista korzystają z dokładnie tej samej ścieżki aktywacji.
// Callback zwraca false, gdy wybór nie może zostać przejęty (np. dirty form),
// dzięki czemu renderer nie udaje, że inny moduł stał się aktywny.
DisplayPicking.install(viewer,(id,_meta)=>{
 if(id!=='primary'&&!displayList().some(d=>d.id===id))return false;
 if(!selectDisplayModule(id))return false;
 document.getElementById('displayModuleList').scrollIntoView({block:'nearest'});
 notify('Wybrano '+(id==='primary'?'główny TFT':displayList().find(d=>d.id===id).name)+'. Ustawienia są w zakładce Wyświetlacze.');
 return true;
});
updateLive(true);
