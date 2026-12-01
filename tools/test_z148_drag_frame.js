const assert=require('node:assert/strict');
const Move=require('../web/display_move');
let rebuilds=0,drawQueued=0,drawNow=0,setCalls=[],clearCalls=[];
const viewer={
 rebuild(){rebuilds++},draw(){drawQueued++},drawNow(){drawNow++},
 setCategoryPreviewOffset(category,offset,redraw){setCalls.push({category,offset,redraw})},
 clearCategoryPreviewOffset(category,redraw){clearCalls.push({category,redraw})}
};
const out=Move.preview(viewer,'screen','front',2.5,-1.5);
assert.deepEqual(out,{x:2.5,y:0,z:-1.5});
assert.equal(rebuilds,0);assert.equal(drawQueued,0);assert.equal(drawNow,1);
assert.deepEqual(setCalls,[{category:'web_display_module:screen',offset:{x:2.5,y:0,z:-1.5},redraw:false}]);
Move.clearPreview(viewer,'screen',false);assert.equal(drawNow,1);assert.deepEqual(clearCalls.at(-1),{category:'web_display_module:screen',redraw:false});
Move.clearPreview(viewer,'screen',true);assert.equal(drawNow,2);
assert.equal(rebuilds,0);
console.log('Z150: drag preview uses existing GPU buffers, immediate paint, zero rebuild PASS');
