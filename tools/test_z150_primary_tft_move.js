const assert=require('node:assert/strict');
const Move=require('../web/display_move');

const base={
 _web_display_workspace:true,
 tilting_display_enabled:true,lid_mode:'tilting_tft',z47_parametric_tft_pocket_enabled:true,
 lid_display_x:2,lid_display_y:10,
 lid_display_frame_x:-1,lid_display_frame_y:11,
 lid_inside_tft_zero_x:0,lid_inside_tft_zero_y:9,
 lid_display_posts_x:3,lid_display_posts_y:8,
 lid_display_bezel_x:1,lid_display_bezel_y:12,
 lid_inside_usb_x:-14,lid_inside_usb_y:40.7,
 holes:[],_web_displays:[]
};
const snapshot=JSON.stringify(base),out=Move.move(base,'primary',2.5,-1.5);
assert.equal(JSON.stringify(base),snapshot,'ruch nie mutuje projektu źródłowego');
for(const [key,value] of Object.entries({
 lid_display_x:4.5,lid_display_y:8.5,
 lid_display_frame_x:1.5,lid_display_frame_y:9.5,
 lid_inside_tft_zero_x:2.5,lid_inside_tft_zero_y:7.5,
 lid_display_posts_x:5.5,lid_display_posts_y:6.5,
 lid_display_bezel_x:3.5,lid_display_bezel_y:10.5
}))assert.equal(out[key],value,key);
assert.equal(out.lid_inside_usb_x,base.lid_inside_usb_x,'USB-C nie jest częścią zespołu TFT');
assert.equal(out.lid_inside_usb_y,base.lid_inside_usb_y,'USB-C nie jest częścią zespołu TFT');

// Brak jawnych pól frame/receiver: pierwszy ruch materializuje je z pozycji okna,
// aby od tej chwili cały zespół zachował wspólne przesunięcie.
const minimal={tilting_display_enabled:true,lid_mode:'tilting_tft',lid_display_x:5,lid_display_y:7};
const minimalOut=Move.move(minimal,'primary',1,2);
assert.deepEqual(
 [minimalOut.lid_display_x,minimalOut.lid_display_y,minimalOut.lid_display_frame_x,minimalOut.lid_display_frame_y,minimalOut.lid_inside_tft_zero_x,minimalOut.lid_inside_tft_zero_y],
 [6,9,6,9,6,9]
);

assert.throws(()=>Move.move({...base,_project_edit_locked:true},'primary',1,0),/zablokowany/i);
assert.throws(()=>Move.move({...base,_preview_element_locks:{display_targets:['lid_display_frame']}},'primary',1,0),/zablokowany/i);
assert.throws(()=>Move.move({...base,tilting_display_enabled:false},'primary',1,0),/wyłączony/i);

let sets=[],clears=[],draws=0,rebuilds=0;
const viewer={
 rebuild(){rebuilds++},drawNow(){draws++},
 setCategoryPreviewOffset(category,offset,redraw){sets.push({category,offset:{...offset},redraw})},
 clearCategoryPreviewOffset(category,redraw){clears.push({category,redraw})}
};
Move.preview(viewer,'primary','lid',3,-2);
assert.equal(rebuilds,0);assert.equal(draws,1);
assert.deepEqual(sets.map(x=>x.category),[
 'tilting_tft_fast_frame','tilting_tft_fast_display','tilting_tft_fast_hinge','tilting_tft_zero_outline','web_tft_receiver'
]);
for(const call of sets){assert.deepEqual(call.offset,{x:3,y:-2,z:0});assert.equal(call.redraw,false)}
Move.clearPreview(viewer,'primary',false);assert.equal(draws,1);assert.equal(clears.length,5);
Move.clearPreview(viewer,'primary',true);assert.equal(draws,2);assert.equal(clears.length,10);
assert.equal(rebuilds,0);
console.log('Z150 primary TFT: group move, locks and zero-rebuild GPU preview PASS');
