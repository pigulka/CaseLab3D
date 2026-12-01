const assert=require('node:assert/strict');
const D=require('../web/display_modules');

global.DisplayModules=D;
const Move=require('../web/display_move');

const base={
  shell_construction_mode:'2 połówki poziome',case_h:42,shell_split_z:21,
  bottom:2,shell_upper_top_th:2,wall:2,wall_front:2,wall_left:2,holes:[]
};
const make=(over={})=>({
  id:'front-screen',name:'FRONT TFT',wall:'front',x:0,y:0,z:9,
  window_w:24,window_h:12,module_w:28,module_h:16,recess_depth:0,
  enabled:true,locked:false,...over
});

// Eksportowa geometria logiczna: tylko okno jest CUT i ma wymiar OKNA, nie modułu.
let hs=D.holes(make());
assert.equal(hs.length,1);
assert.equal(hs[0]._display_role,'window');
assert.equal(hs[0].feature_mode,'cut');
assert.equal(hs[0].w,24);assert.equal(hs[0].h,12);
assert.notEqual(hs[0].w,28);assert.notEqual(hs[0].h,16);

// Kieszeń, jeżeli jest aktywna, używa gabarytu modułu, ale pozostaje RECESS.
hs=D.holes(make({recess_depth:1}));
assert.equal(hs.length,2);
const pocket=hs.find(h=>h._display_role==='module_recess');
assert.ok(pocket);assert.equal(pocket.feature_mode,'recess');assert.equal(pocket.w,28);assert.equal(pocket.h,16);
assert.equal(hs.filter(h=>h.feature_mode==='cut').length,1);

// Moduł 16 mm mieści się w BODY i pozycja zostaje przypisana do jednej połówki.
let placement=D.verticalHalfPlacement(base,make({z:9,module_h:16}));
assert.equal(placement.host,'body');assert.equal(placement.display._display_half,'body');
assert.ok(placement.display.z+8 < base.shell_split_z+1e-9);

// Pozycja przecinająca seam jest dozwolona i oznaczana jako SPLIT.
placement=D.verticalHalfPlacement(base,make({z:15,window_h:20,module_h:24}));
assert.equal(placement.host,'split');
assert.equal(placement.display._display_half,'split');
assert.ok(placement.display.z-placement.display.module_h/2 < base.shell_split_z);
assert.ok(placement.display.z+placement.display.module_h/2 > base.shell_split_z);

// Update zapisuje tryb SPLIT, a otwór nadal jest wyłącznie wymiarem okna.
let p=D.update(base,make({z:15,window_h:20,module_h:24}));
assert.equal(p._web_displays[0]._display_half,'split');
const wh=p.holes.find(h=>h._core_id==='front-screen:window');
assert.deepEqual([wh.w,wh.h,wh.feature_mode],[24,20,'cut']);

// Bezpośredni drag 3D ma ograniczenie całej wysokości ściany, więc można
// płynnie przechodzić BODY -> SPLIT -> LID.
const desc=Move.descriptor(p,'front-screen');
assert.ok(desc.bounds.z.min <= 12.6 + 1e-9);
assert.ok(desc.bounds.z.max >= 27.4 - 1e-9);
assert.ok(desc.bounds.z.max > base.shell_split_z);

console.log('Z157 display split halves + window-only cut PASS');
