const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
global.DisplayModules=require('../web/display_modules');
const Move=require('../web/display_move');

const primary={
 case_w:100,case_l:80,case_h:40,
 tilting_display_enabled:true,lid_mode:'tilting_tft',z47_parametric_tft_pocket_enabled:true,
 tilting_display_panel_w:50,tilting_display_panel_h:30,
 lid_display_x:3,lid_display_y:4,lid_display_frame_x:2,lid_display_frame_y:5,
 lid_inside_tft_zero_x:1,lid_inside_tft_zero_y:6,holes:[],_web_displays:[]
};
const pd=Move.descriptor(primary,'primary');
assert.deepEqual(pd.axes,['x','y']);
assert.equal(pd.base.x,2,'parametryczny TFT jest kotwiczony po pozycji ramki');
assert.equal(pd.base.y,5);
assert.deepEqual(pd.center,{x:0,y:0});
assert.equal(pd.bounds.x.min,-22.5);assert.equal(pd.bounds.x.max,22.5);
const pc=Move.constrain(primary,'primary',100,-100);
assert.equal(pc.u,20.5,'X ograniczony do LID względem bieżącego anchor');
assert.equal(pc.v,-24.5,'Y ograniczony do LID względem bieżącego anchor');
assert.ok(pc.limits.length===2);

const pMoved=Move.move(primary,'primary',100,-100);
assert.equal(pMoved.lid_display_frame_x,22.5);
assert.equal(pMoved.lid_display_frame_y,-19.5);
assert.equal(pMoved.lid_display_x,23.5,'offset okno↔ramka zachowany');
assert.equal(pMoved.lid_inside_tft_zero_x,21.5,'offset kuwety zachowany');

const d={id:'front-screen',name:'Front',wall:'front',x:.8,y:0,z:20.9,window_w:20,window_h:10,module_w:24,module_h:14,recess_depth:0,enabled:true,locked:false};
let project=DisplayModules.update({case_w:80,case_l:60,case_h:40,wall:2,holes:[]},d);
const snap=Move.snapCenter(project,d.id,-.2,-.4,1.25);
assert.equal(snap.u,-.8);assert.equal(snap.v,-.9);
assert.deepEqual(snap.snaps,['X=0','Z=20']);

const bounded=Move.constrain(project,d.id,100,100);
assert.equal(bounded.u,26.4);  // max X 27.2 minus start .8
assert.equal(bounded.v,11.3);  // max Z 32.2 minus start 20.9
assert.ok(bounded.limits.includes('X MAX'));assert.ok(bounded.limits.includes('Z MAX'));
const moved=Move.move(project,d.id,100,100);
assert.equal(moved._web_displays[0].x,27.2);
assert.equal(moved._web_displays[0].z,32.2);
assert.equal(moved.holes[0].x,27.2);assert.equal(moved.holes[0].z,32.2);

const panel={...d,id:'panel-screen',wall:'panel_front',x:10.7,z:18.4};
project=DisplayModules.update({case_w:100,case_h:50,wall:2,front_panel_x:10,front_panel_z:18,front_panel_w:60,front_panel_h:30,holes:[]},panel);
const panelSnap=Move.snapCenter(project,panel.id,0,0,1.25);
assert.equal(panelSnap.u,-.7);assert.equal(panelSnap.v,-.4);
assert.deepEqual(panelSnap.snaps,['X=10','Z=18']);

// Podświetlenie nie dotyka projektu i grupuje wszystkie elementy głównego TFT.
let set=[],cleared=[],draws=0;
const viewer={
 _displaySelectionCategories:['old:a','old:b'],
 setCategoryHighlight:(category,color,redraw)=>set.push({category,color:[...color],redraw}),
 clearCategoryHighlight:(category,redraw)=>cleared.push({category,redraw}),
 drawNow:()=>draws++
};
assert.equal(Move.selectPreview(viewer,primary,'primary'),true);
assert.deepEqual(cleared.map(x=>x.category),['old:a','old:b']);
assert.equal(set.length,5);assert.equal(draws,1);
assert.ok(set.every(x=>x.color[0]===1&&x.color[1]===.46),'odblokowany = pomarańczowy');
set=[];cleared=[];Move.selectPreview(viewer,{...primary,_project_edit_locked:true},'primary');
assert.ok(set.every(x=>x.color[0]===.95&&x.color[1]===.16),'zablokowany = czerwony');

// Kontrakt UI i renderera.
const ui=fs.readFileSync(path.join(__dirname,'../web/display_move_ui.js'),'utf8');
const workspace=fs.readFileSync(path.join(__dirname,'../web/display_workspace.js'),'utf8');
const live=fs.readFileSync(path.join(__dirname,'../web/live_viewer.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
assert.match(ui,/e\.shiftKey/,'drag obsługuje Shift');
assert.match(ui,/axisLock/,'drag ma blokadę osi');
assert.match(ui,/DisplayMove\.snapCenter/,'drag ma snap środka');
assert.match(ui,/e\.altKey\?DisplayMove\.constrain/,'Alt omija snap, ale zachowuje granice');
assert.match(workspace,/function syncDisplay3dSelection/,'lista synchronizuje zaznaczenie z Mini3D');
assert.match(workspace,/DisplayMove\.selectPreview/,'zaznaczenie używa GPU highlight');
assert.match(live,/setCategoryHighlight/);assert.match(live,/categoryHighlights/);assert.match(live,/colorFor=m=>/);
assert.match(html,/pomarańczowy = edytowalny, czerwony = zablokowany/);
assert.match(html,/Shift, aby zablokować dominującą oś/);
assert.match(html,/Alt chwilowo wyłącza przyciąganie/);

console.log('Z152 display direct edit: highlight, bounds, axis lock and center snap PASS');
