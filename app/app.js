const ids = ['name','case_w','case_l','case_h','wall','bottom','lid_th','corner_r','pcb_enabled','pcb_w','pcb_l','pcb_x','pcb_y','pcb_z','pcb_th','shell_split_z','shell_joint_enabled','shell_joint_h','shell_joint_th','shell_joint_clearance','shell_snap_enabled','shell_snap_d','shell_snap_projection','shell_snap_clearance','front_panel_enabled','front_panel_w','front_panel_h','front_panel_x','front_panel_z','front_panel_mount','back_panel_enabled','back_panel_w','back_panel_h','back_panel_x','back_panel_z','back_panel_mount','panel_th','panel_corner_r','panel_clearance','panel_pocket_clearance','panel_recess_depth','panel_rail_w','panel_rail_d','panel_guide_top_clearance','battery_lipo_enabled','battery_lipo_w','battery_lipo_l','battery_lipo_h','battery_lipo_x','battery_lipo_y','battery_lipo_clearance','battery_lipo_pocket_enabled','battery_lipo_pocket_h','battery_lipo_pocket_wall','battery_lipo_hatch_enabled','battery_lipo_hatch_cover_th','battery_lipo_hatch_margin','lid_display_enabled','lid_display_x','lid_display_y','lid_display_window_w','lid_display_window_h','lid_display_pocket_w','lid_display_pocket_h','lid_display_pocket_depth','lid_display_posts_enabled','lid_display_post_d','lid_display_post_h'];
const extraProjectFields=["tilting_display_enabled", "tilting_display_mode", "tilting_display_angle_deg", "tilting_display_position", "tilting_display_window_w", "tilting_display_window_h", "tilting_display_panel_w", "tilting_display_panel_h", "tilting_display_panel_margin", "tilting_display_panel_thickness", "tilting_display_hinge_pin_d", "tilting_display_hinge_clearance", "tilting_display_hinge_motion_clearance", "tilting_display_lid_flush_gap", "tilting_display_lock_notch", "tilting_display_mount_mode", "tilting_display_retainer_thickness", "tilting_display_retainer_screw_d", "tilting_display_locator_enabled", "tilting_display_strain_relief_enabled", "z47_parametric_tft_pocket_enabled", "lid_inside_tft_zero_enabled", "lid_inside_tft_zero_x", "lid_inside_tft_zero_y", "lid_inside_tft_zero_outer_w", "lid_inside_tft_zero_outer_h", "lid_inside_tft_zero_depth", "lid_inside_tft_zero_wall", "lid_inside_usb_pocket_enabled", "lid_inside_usb_x", "lid_inside_usb_y", "lid_inside_usb_inner_w", "lid_inside_usb_inner_h", "lid_inside_usb_depth", "lid_inside_usb_z_from_roof", "wall_front", "wall_back", "wall_left", "wall_right"];
extraProjectFields.push('lid_display_frame_x','lid_display_frame_y');
extraProjectFields.push(
 'shell_cantilever_enabled','shell_cantilever_outward','shell_cantilever_w','shell_cantilever_t','shell_cantilever_len','shell_cantilever_hook','shell_cantilever_hook_h','shell_cantilever_clearance','shell_cantilever_anchor','shell_cantilever_keepout','shell_cantilever_pcb_clearance','shell_cantilever_left_1_enabled','shell_cantilever_left_2_enabled','shell_cantilever_right_1_enabled','shell_cantilever_right_2_enabled','shell_cantilever_left_y1','shell_cantilever_left_y2','shell_cantilever_right_y1','shell_cantilever_right_y2',
 'front_slide_pocket_w','front_slide_pocket_h','front_slide_pocket_x','front_slide_pocket_z','front_slide_left_rail','front_slide_right_rail','front_slide_rail_w','front_slide_rail_d','front_slide_left_rail_w','front_slide_left_rail_d','front_slide_right_rail_w','front_slide_right_rail_d','front_slide_bottom_stop','front_slide_stop_w','front_slide_stop_x','front_slide_stop_z_offset','front_slide_stop_h','front_slide_stop_d','front_panel_near_pcb','front_panel_center_relief_w',
 'back_slide_pocket_w','back_slide_pocket_h','back_slide_pocket_x','back_slide_pocket_z','back_slide_left_rail','back_slide_right_rail','back_slide_rail_w','back_slide_rail_d','back_slide_left_rail_w','back_slide_left_rail_d','back_slide_right_rail_w','back_slide_right_rail_d','back_slide_bottom_stop','back_slide_stop_w','back_slide_stop_x','back_slide_stop_z_offset','back_slide_stop_h','back_slide_stop_d','back_panel_near_pcb','back_panel_center_relief_w',
 'lid_display_bezel_enabled','lid_display_bezel_rim_enabled','lid_display_bezel_lock_enabled','lid_display_bezel_outer_w','lid_display_bezel_outer_h','lid_display_bezel_window_w','lid_display_bezel_window_h','lid_display_bezel_th','lid_display_bezel_corner_r','lid_display_bezel_fit_clearance','lid_display_bezel_insert_depth','lid_display_bezel_insert_wall','lid_display_bezel_lock_size','lid_display_bezel_lock_h','lid_display_bezel_lock_inside_shift','lid_display_bezel_rim_w','lid_display_bezel_rim_h','lid_display_bezel_fit_test_length'
);
ids.push(...extraProjectFields);
const fieldDefaults=Object.fromEntries(ids.map(id=>{const e=document.getElementById(id);return [id,e.type==='checkbox'?e.checked:e.value]}));
const changedFields=new Set();
const DIMENSION_EDIT_FIELD_IDS=['case_w','case_l','case_h','wall','wall_front','wall_back','wall_left','wall_right','bottom','lid_th','corner_r'];
const DIMENSION_EDIT_FIELD_SET=new Set(DIMENSION_EDIT_FIELD_IDS);
const DIMENSION_WALL_FIELDS=['wall_front','wall_back','wall_left','wall_right'];
// R8.1: DOM jest tylko draftem. Trwały zapis pól wymiarowych zawsze idzie
// przez project.patch_params i po sukcesie jest zastępowany snapshotem Core.
ids.forEach(id=>{
  const e=document.getElementById(id);
  e.addEventListener('input',()=>changedFields.add(id));
  if(DIMENSION_EDIT_FIELD_SET.has(id)){
    e.setAttribute('inputmode','decimal');
    e.addEventListener('keydown',ev=>dimensionInputKeydown(ev).catch(error=>notify(error.message,true)));
    e.addEventListener('focus',()=>updateDimensionStepHint(id));
    e.addEventListener('change',()=>{changedFields.add(id);commitDimensionField(id).catch(error=>notify(error.message,true))});
  }else{
    e.addEventListener('change',()=>{changedFields.add(id);commitProjectField(id).catch(error=>notify(error.message,true))});
  }
});

const canvas=document.getElementById('preview'),ctx=canvas.getContext('2d');
let scale=1,panX=0,panY=0,drag=false,lastX=0,lastY=0;
let loadedProject={};
let placementGuideState=null;
function authoritativeProjectSnapshot(){return structuredClone(loadedProject||{})}
function project(){
  const p=structuredClone(loadedProject||{});
  if(p._project_edit_locked)return p;
  p._type=p._type||'CaseLab3D_project'; p._app_version='Z160';
  for(const id of ids){if(extraProjectFields.includes(id)&&!(id in p)&&!changedFields.has(id))continue;const el=document.getElementById(id);p[id]=el.type==='checkbox'?el.checked:(el.hasAttribute('data-num')?CaseLabIntegrity.number(el.value,id):el.value)}
  p.pcb_board_enabled=p.pcb_enabled; p.pcb_board_w=p.pcb_w; p.pcb_board_l=p.pcb_l; p.pcb_board_x=p.pcb_x; p.pcb_board_y=p.pcb_y; p.pcb_board_z=p.pcb_z; p.pcb_board_th=p.pcb_th;
  if('tilting_display_enabled' in p)p.lid_mode=p.tilting_display_enabled?'tilting_tft':'classic';
  return p
}
const PROJECT_PARAM_RESERVED=new Set(['holes','texts','text_items','constraints','_project_constraints','displays']);
function projectParamChanges(before,after){
  const a=before||{},b=after||{},changes={};
  for(const key of new Set([...Object.keys(a),...Object.keys(b)])){
    if(PROJECT_PARAM_RESERVED.has(key)||!(key in b))continue;
    if(JSON.stringify(a[key])!==JSON.stringify(b[key]))changes[key]=structuredClone(b[key]);
  }
  return changes;
}
function projectFieldChanges(id){
  const draft=project(),changes={};
  if(id in draft)changes[id]=structuredClone(draft[id]);
  const aliases={pcb_enabled:'pcb_board_enabled',pcb_w:'pcb_board_w',pcb_l:'pcb_board_l',pcb_x:'pcb_board_x',pcb_y:'pcb_board_y',pcb_z:'pcb_board_z',pcb_th:'pcb_board_th'};
  const alias=aliases[id];if(alias&&alias in draft)changes[alias]=structuredClone(draft[alias]);
  if(id==='tilting_display_enabled'&&'lid_mode' in draft)changes.lid_mode=draft.lid_mode;
  return changes;
}
async function commitProjectField(id){
  if(!ids.includes(id))return null;
  if(loadedProject?._project_edit_locked){apply(authoritativeProjectSnapshot());return null}
  const changes=projectFieldChanges(id);
  if(!Object.keys(changes).length)return null;
  try{return await sendProjectCommand('project.patch_params',{changes})}
  catch(error){apply(authoritativeProjectSnapshot());throw error}
}

function dimensionStepFor(id,ev={}){
  const base=['case_w','case_l','case_h'].includes(id)?1.0:0.1;
  if(ev.shiftKey)return base*5;
  if(ev.altKey)return base/10;
  return base;
}
function normalizeDimensionValue(value,id){
  const n=CaseLabIntegrity.number(value,id);
  return Math.round(n*1000)/1000;
}
function updateDimensionStepHint(id){
  const hint=document.getElementById('dimensionStepHint');if(!hint)return;
  const step=dimensionStepFor(id);
  hint.textContent=`${id}: krok ${step} mm · Shift: ${step*5} mm · Alt: ${Math.round(step*100)/1000} mm · Enter zapisuje · Esc przywraca`;
}
function clearDimensionValidation(idsToClear=DIMENSION_EDIT_FIELD_IDS){
  for(const id of idsToClear){const el=document.getElementById(id);if(!el)continue;el.classList.remove('input-error');el.removeAttribute('aria-invalid');el.removeAttribute('title')}
}
function markDimensionValidationError(idsToMark,error){
  const message=String(error?.message||error||'Nieprawidłowy wymiar');
  for(const id of idsToMark){const el=document.getElementById(id);if(!el)continue;el.classList.add('input-error');el.setAttribute('aria-invalid','true');el.setAttribute('title',message)}
}
function restoreDimensionField(id){
  if(!DIMENSION_EDIT_FIELD_SET.has(id))return false;
  const snapshot=authoritativeProjectSnapshot(),el=document.getElementById(id);if(!el)return false;
  let value=snapshot[id];
  if(value===undefined&&id==='wall'){const sides=DIMENSION_WALL_FIELDS.map(k=>Number(snapshot[k])).filter(Number.isFinite);if(sides.length)value=Math.min(...sides)}
  if(value!==undefined)el.value=String(value);
  changedFields.delete(id);clearDimensionValidation([id]);draw();updateLive();return true;
}
function dimensionChangesForField(id){
  const el=document.getElementById(id);if(!el)return {};
  const value=normalizeDimensionValue(el.value,id);
  if(id==='wall')return {wall:value,wall_front:value,wall_back:value,wall_left:value,wall_right:value};
  const changes={[id]:value};
  if(DIMENSION_WALL_FIELDS.includes(id)){
    const snapshot=authoritativeProjectSnapshot();
    const sides=DIMENSION_WALL_FIELDS.map(k=>k===id?value:Number(snapshot[k])).filter(Number.isFinite);
    if(sides.length===DIMENSION_WALL_FIELDS.length)changes.wall=Math.min(...sides);
  }
  return changes;
}
async function commitDimensionChanges(changes,fieldIds){
  fieldIds=fieldIds||Object.keys(changes||{});
  if(loadedProject?._project_edit_locked){apply(authoritativeProjectSnapshot());return null}
  const normalized={};for(const [key,value] of Object.entries(changes||{}))normalized[key]=normalizeDimensionValue(value,key);
  if(!Object.keys(normalized).length)return null;
  clearDimensionValidation(fieldIds);
  try{return await sendProjectCommand('project.patch_params',{changes:normalized})}
  catch(error){apply(authoritativeProjectSnapshot());markDimensionValidationError(fieldIds,error);throw error}
}
async function commitDimensionField(id){
  if(!DIMENSION_EDIT_FIELD_SET.has(id))return commitProjectField(id);
  return commitDimensionChanges(dimensionChangesForField(id),[id]);
}
async function applyWallThicknessPreset(value){
  const thickness=normalizeDimensionValue(value,'wall');
  const changes={wall:thickness,wall_front:thickness,wall_back:thickness,wall_left:thickness,wall_right:thickness};
  const result=await commitDimensionChanges(changes,['wall',...DIMENSION_WALL_FIELDS]);
  notify(`Ustawiono ściany ${String(thickness).replace('.',',')} mm.`);
  return result;
}
async function dimensionInputKeydown(ev){
  const id=ev?.target?.id;if(!DIMENSION_EDIT_FIELD_SET.has(id))return null;
  if(ev.key==='Escape'){ev.preventDefault();restoreDimensionField(id);return null}
  if(ev.key==='Enter'){ev.preventDefault();return commitDimensionField(id)}
  if(ev.key!=='ArrowUp'&&ev.key!=='ArrowDown')return null;
  ev.preventDefault();
  const el=ev.target,snapshot=authoritativeProjectSnapshot();
  let current;try{current=normalizeDimensionValue(el.value,id)}catch(_){current=Number(snapshot[id]??0)}
  const direction=ev.key==='ArrowUp'?1:-1;
  const next=Math.round((current+direction*dimensionStepFor(id,ev))*1000)/1000;
  el.value=String(next);changedFields.add(id);draw();updateLive();
  return commitDimensionField(id);
}
document.querySelectorAll('[data-wall-preset]').forEach(button=>button.addEventListener('click',()=>applyWallThicknessPreset(button.dataset.wallPreset).catch(error=>notify(error.message,true))));

function apply(source){
  const p=CaseLabIntegrity.project(source);
  const aliases={pcb_enabled:'pcb_board_enabled',pcb_w:'pcb_board_w',pcb_l:'pcb_board_l',pcb_x:'pcb_board_x',pcb_y:'pcb_board_y',pcb_z:'pcb_board_z',pcb_th:'pcb_board_th'};
  if(!('wall' in p)){const ws=['wall_front','wall_back','wall_left','wall_right'].map(k=>Number(p[k])).filter(Number.isFinite);if(ws.length)p.wall=Math.min(...ws)}
  for(const [a,b] of Object.entries(aliases)){if(!(a in p)&&b in p)p[a]=p[b]}
  for(const id of ids){const el=document.getElementById(id);const value=p[id]??(id.startsWith('wall_')?p.wall:id==='lid_display_frame_x'?p.lid_display_x:id==='lid_display_frame_y'?p.lid_display_y:undefined)??fieldDefaults[id];if(el.tagName==='SELECT'&&![...el.options].some(o=>o.value===String(value))){el.add(new Option(String(value),String(value)))}if(el.type==='checkbox')el.checked=!!value;else el.value=value}
  loadedProject=structuredClone(p);changedFields.clear();
  const full=(p._type==='CaseLab3D_project'||Array.isArray(p.holes)||('front_panel_enabled' in p));
  document.getElementById('projectMode').textContent=full?'Tryb: pełny projekt CaseLab — zachowano panele, otwory, LiPo, słupki i LID':'Tryb: uproszczony projekt WWW';
  fit();draw();updateLive(true)
}
function resize(){const r=canvas.getBoundingClientRect(),d=devicePixelRatio||1;canvas.width=Math.max(1,Math.floor(r.width*d));canvas.height=Math.max(1,Math.floor(r.height*d));ctx.setTransform(d,0,0,d,0,0);draw()}
function fit(){const p=project(),r=canvas.getBoundingClientRect();scale=Math.max(.1,Math.min((r.width-100)/p.case_w,(r.height-100)/p.case_l));panX=0;panY=0}
function world(x,y,p){const r=canvas.getBoundingClientRect();return [r.width/2+panX+x*scale,r.height/2+panY-y*scale]}
function rect(cx,cy,w,h,p,stroke,fill,dash=[]){const [x1,y1]=world(cx-w/2,cy+h/2,p),[x2,y2]=world(cx+w/2,cy-h/2,p);ctx.setLineDash(dash);ctx.strokeStyle=stroke;ctx.lineWidth=1.5;ctx.fillStyle=fill||'transparent';ctx.beginPath();ctx.rect(x1,y1,x2-x1,y2-y1);if(fill)ctx.fill();ctx.stroke();ctx.setLineDash([])}
function drawGrid(p){if(!document.getElementById('gridToggle').checked)return;const r=canvas.getBoundingClientRect(),step=scale>=15?5:10;ctx.strokeStyle='#e7edf3';ctx.lineWidth=1;ctx.beginPath();for(let x=-200;x<=200;x+=step){let [sx]=world(x,0,p);ctx.moveTo(sx,0);ctx.lineTo(sx,r.height)}for(let y=-200;y<=200;y+=step){let [,sy]=world(0,y,p);ctx.moveTo(0,sy);ctx.lineTo(r.width,sy)}ctx.stroke()}
function circle(cx,cy,d,p,stroke,fill){const [x,y]=world(cx,cy,p);ctx.beginPath();ctx.arc(x,y,Math.max(1,d*scale/2),0,Math.PI*2);ctx.fillStyle=fill||'transparent';if(fill)ctx.fill();ctx.strokeStyle=stroke;ctx.lineWidth=1.4;ctx.stroke()}
function drawTop(p){
  rect(0,0,p.case_w,p.case_l,p,'#125eb2','rgba(18,94,178,.06)');
  const iw=Math.max(0,p.case_w-2*p.wall),il=Math.max(0,p.case_l-2*p.wall);rect(0,0,iw,il,p,'#a57a00',null,[6,4]);
  if(p.pcb_enabled)rect(p.pcb_x,p.pcb_y,p.pcb_w,p.pcb_l,p,'#13903c','rgba(19,144,60,.14)');
  if(p.front_panel_enabled){const w=Number(p.front_panel_w||p.case_w-10),th=Number(p.panel_th||1.2);rect(Number(p.front_panel_x||0),-p.case_l/2+Number(p.wall_front||p.wall)/2,w,Math.max(th,1),p,'#a33c89','rgba(163,60,137,.15)')}
  if(p.back_panel_enabled){const w=Number(p.back_panel_w||p.case_w-10),th=Number(p.panel_th||1.2);rect(Number(p.back_panel_x||0),p.case_l/2-Number(p.wall_back||p.wall)/2,w,Math.max(th,1),p,'#a33c89','rgba(163,60,137,.15)')}
  if(p.battery_lipo_enabled||p.lipo_enabled||p.battery_enabled||p.lipo_pocket_enabled){const w=Number(p.battery_lipo_w||p.lipo_w||p.battery_w||35),l=Number(p.battery_lipo_l||p.lipo_l||p.battery_l||45),x=Number(p.battery_lipo_x||p.lipo_x||0),y=Number(p.battery_lipo_y||p.lipo_y||0);rect(x,y,w,l,p,'#d17c00','rgba(209,124,0,.12)')}
  if(p.lid_display_enabled){const w=Number(p.lid_display_pocket_w||47.4),h=Number(p.lid_display_pocket_h||71.4),x=Number(p.lid_display_x||0),y=Number(p.lid_display_y||0);rect(x,y,w,h,p,'#6b45c6','rgba(107,69,198,.08)',[4,3]);const ww=Number(p.lid_display_window_w||38),hh=Number(p.lid_display_window_h||50);rect(x,y,ww,hh,p,'#6b45c6',null)}
  for(const h of (p.holes||[])){if(!isHoleEnabled(h))continue;const wall=normalizedWallName(h.wall);if(wall==='lid'){const x=Number(h.x||0),y=Number(h.y||0),w=Number(h.w||h.radius*2||3),hh=Number(h.h||w);if(h.type==='circle')circle(x,y,w,p,'#c02626','rgba(192,38,38,.08)');else rect(x,y,w,hh,p,'#c02626','rgba(192,38,38,.08)')}}
  drawTextsForWall(p,['lid'],'xy');
}
function drawHole2D(h,p,axis='xz'){
  if(!h||h.enabled===false)return;
  const r=Number(h.radius||0),w=Number(h.w||r*2||3),hh=Number(h.h||w),type=String(h.type||'').toLowerCase();
  let a=0,b=0;
  if(axis==='xz'){a=Number(h.x||0);b=Number(h.z||0)}
  else if(axis==='yz'){a=Number(h.y||0);b=Number(h.z||0)}
  else {a=Number(h.x||0);b=Number(h.y||0)}
  if(type==='circle'||type==='round'||type==='okrąg'||type==='okrag'||type==='okrągły'||type==='okragly')circle(a,b,Math.max(w,r*2),p,'#c02626','rgba(192,38,38,.10)');
  else rect(a,b,w,hh,p,'#c02626','rgba(192,38,38,.10)');
}
function drawFrontBack(p,which){
  const wallName=which==='front'?'panel_front':'panel_back', wallPlain=which;
  const W=p.case_w,H=p.case_h; rect(0,H/2,W,H,p,'#125eb2','rgba(18,94,178,.06)');
  const split=Number(p.shell_split_z||p.split_z||0);if(split>0&&split<H){const [x1,y]=world(-W/2,split,p),[x2]=world(W/2,split,p);ctx.save();ctx.setLineDash([7,4]);ctx.strokeStyle='#e06a00';ctx.beginPath();ctx.moveTo(x1,y);ctx.lineTo(x2,y);ctx.stroke();ctx.restore()}
  const panelEnabled=which==='front'?p.front_panel_enabled:p.back_panel_enabled;
  if(panelEnabled){const pw=Number(which==='front'?p.front_panel_w:p.back_panel_w)||W-10;const ph=Number(which==='front'?p.front_panel_h:p.back_panel_h)||H-8;const px=Number(which==='front'?p.front_panel_x:p.back_panel_x)||0;const pz=Number(which==='front'?p.front_panel_z:p.back_panel_z)||H/2;rect(px,pz,pw,ph,p,'#a33c89','rgba(163,60,137,.12)')}
  for(const h of (p.holes||[])){const wall=String(h.wall||'');if(wall===wallName||wall===wallPlain)drawHole2D(h,p,'xz')}
  drawTextsForWall(p,[wallName,wallPlain],'xz');
}
function drawSide(p,which){
  const L=p.case_l,H=p.case_h;rect(0,H/2,L,H,p,'#125eb2','rgba(18,94,178,.06)');
  const split=Number(p.shell_split_z||p.split_z||0);if(split>0&&split<H){const [x1,y]=world(-L/2,split,p),[x2]=world(L/2,split,p);ctx.save();ctx.setLineDash([7,4]);ctx.strokeStyle='#e06a00';ctx.beginPath();ctx.moveTo(x1,y);ctx.lineTo(x2,y);ctx.stroke();ctx.restore()}
  for(const h of (p.holes||[])){if(String(h.wall||'')===which)drawHole2D(h,p,'yz')}
  if(p.pcb_enabled){const x=Number(p.pcb_y||0),z=Number(p.pcb_z||0),l=Number(p.pcb_l||80),th=Number(p.pcb_th||1.6);rect(x,z+th/2,l,th,p,'#13903c','rgba(19,144,60,.16)')}
  drawTextsForWall(p,[which],'yz');
}
function isHoleEnabled(h){return !!h && h.enabled!==false && h.enabled!==0 && String(h.enabled).toLowerCase()!=='false'}
function normalizedWallName(v){const w=String(v||'').trim().toLowerCase();const a={top:'lid',pokrywka:'lid',cover:'lid',upper:'lid',shell_upper:'lid',lid_top:'lid',dach:'lid',spod:'bottom','spód':'bottom',body_bottom:'bottom',floor:'bottom'};return a[w]||w}
function drawSurface(p,which){
  rect(0,0,p.case_w,p.case_l,p,'#125eb2','rgba(18,94,178,.06)');
  if(which==='lid'&&p.lid_display_enabled){const x=Number(p.lid_display_x||0),y=Number(p.lid_display_y||0),ww=Number(p.lid_display_window_w||38),hh=Number(p.lid_display_window_h||50),pw=Number(p.lid_display_pocket_w||47.4),ph=Number(p.lid_display_pocket_h||71.4);rect(x,y,pw,ph,p,'#6b45c6','rgba(107,69,198,.08)',[4,3]);rect(x,y,ww,hh,p,'#6b45c6',null)}
  if(which==='bottom'){
    const enabled=!!(p.battery_lipo_hatch_enabled||p.lipo_hatch_enabled||p.battery_hatch_enabled);
    if(enabled){const x=Number(p.battery_lipo_x||p.battery_lipo_x||p.lipo_x||0),y=Number(p.battery_lipo_y||p.battery_lipo_y||p.lipo_y||0),w=Number(p.battery_lipo_hatch_cover_w||p.lipo_cover_w||47),l=Number(p.battery_lipo_hatch_cover_l||p.lipo_cover_l||63);rect(x,y,w,l,p,'#7b4b9e','rgba(123,75,158,.12)')}
  }
  const target=which==='lid'?'lid':'bottom';
  for(const h of (p.holes||[])){if(!isHoleEnabled(h))continue;if(normalizedWallName(h.wall)===target)drawHole2D(h,p,'xy');}
  drawTextsForWall(p,[target],'xy');
}
function drawProjectText2D(t,p,axis='xy'){
  if(!t||t.enabled===false||!String(t.text||'').trim())return;
  let a=0,b=0;
  if(axis==='xz'){a=Number(t.x||0);b=Number(t.z||0)}
  else if(axis==='yz'){a=Number(t.y||0);b=Number(t.z||0)}
  else {a=Number(t.x||0);b=Number(t.y||0)}
  const [sx,sy]=world(a,b,p),size=Math.max(8,Number(t.size||5)*scale*.72),rot=Number(t.rotate||0)*Math.PI/180;
  ctx.save();ctx.translate(sx,sy);ctx.rotate(-rot);ctx.font=`600 ${size}px "Segoe UI",Arial,sans-serif`;ctx.textAlign=String(t.align||'center');ctx.textBaseline='middle';
  ctx.lineWidth=Math.max(2,size*.09);ctx.strokeStyle='rgba(255,255,255,.92)';ctx.strokeText(String(t.text),0,0);ctx.fillStyle=t.mode==='raised'?'#176a34':'#7047a0';ctx.fillText(String(t.text),0,0);ctx.restore();
}
function drawTextsForWall(p,walls,axis){const allowed=new Set(walls.map(normalizedWallName));for(const t of projectTexts(p)){if(allowed.has(normalizedWallName(t.wall)))drawProjectText2D(t,p,axis)}}
function placementWallForView(mode){return({top:'lid',lid:'lid',bottom:'bottom',front:'front',back:'back',left:'left',right:'right'})[mode]||mode}
function normalizePlacementWall(value){const w=String(value||'').toLowerCase();return({panel_front:'front',front_inside:'front',panel_back:'back',back_inside:'back',left_inside:'left',right_inside:'right',lid_inside:'lid',bottom_inside:'bottom'})[w]||normalizedWallName(w)}
function drawSnapGuides(p){
  const state=placementGuideState;if(!state||!Array.isArray(state.guides)||!state.guides.length)return;
  const mode=document.getElementById('view2dMode')?.value||'top',viewWall=placementWallForView(mode);
  if(normalizePlacementWall(state.wall)!==viewWall)return;
  const axes=(viewWall==='front'||viewWall==='back')?['x','z']:(viewWall==='left'||viewWall==='right')?['y','z']:['x','y'];
  const r=canvas.getBoundingClientRect();ctx.save();ctx.setLineDash([6,4]);ctx.lineWidth=1.5;ctx.strokeStyle=state.collisions?.length?'#b45309':'#1677b8';
  for(const guide of state.guides||[]){const value=Number(guide.value);if(!Number.isFinite(value))continue;ctx.beginPath();if(guide.axis===axes[0]){const [sx]=world(value,0,p);ctx.moveTo(sx,0);ctx.lineTo(sx,r.height)}else if(guide.axis===axes[1]){const [,sy]=world(0,value,p);ctx.moveTo(0,sy);ctx.lineTo(r.width,sy)}else continue;ctx.stroke()}
  ctx.restore();
}
function draw(){
  const p=project(),r=canvas.getBoundingClientRect();ctx.clearRect(0,0,r.width,r.height);drawGrid(p);
  const mode=document.getElementById('view2dMode')?.value||'top';
  if(mode==='top') drawTop(p);
  else if(mode==='front'||mode==='back') drawFrontBack(p,mode);
  else if(mode==='left'||mode==='right') drawSide(p,mode);
  else drawSurface(p,mode);
  drawSnapGuides(p);
  const [ox,oy]=world(0,0,p);ctx.strokeStyle='#8ea0b3';ctx.beginPath();ctx.moveTo(ox-8,oy);ctx.lineTo(ox+8,oy);ctx.moveTo(ox,oy-8);ctx.lineTo(ox,oy+8);ctx.stroke();
  document.getElementById('dims').textContent=`${({top:'Z góry / wnętrze',lid:'LID / góra',bottom:'BOTTOM / spód',front:'FRONT',back:'BACK',left:'LEFT',right:'RIGHT'})[mode]||mode.toUpperCase()} | Obudowa ${p.case_w} × ${p.case_l} × ${p.case_h} mm | zoom ${scale.toFixed(2)} px/mm`;
}
async function api(url,body){
  let res;
  try{
    const payload=body?JSON.stringify(body):undefined;
    res=await fetch(url,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:payload});
  }catch(err){
    throw new Error('Brak odpowiedzi serwera. Sprawdź, czy okno CaseLab Web nadal działa. Szczegóły: '+err.message);
  }
  const text=await res.text();
  let data={};
  try{data=text?JSON.parse(text):{}}catch(err){
    throw new Error('Serwer zwrócił nieprawidłową odpowiedź HTTP '+res.status+': '+text.slice(0,500));
  }
  if(!res.ok){const e=new Error(data.error||('Błąd HTTP '+res.status));e.details=data.details||'';throw e}
  return data
}

// R7.4 — Web jest klientem wspólnego Headless Project Command API.
let commandQueue=Promise.resolve();
let lastCommandFingerprint='';
let lastEventFingerprint='';
let projectEventSource=null;

function applyCommandSnapshot(result){
  if(!result||!result.snapshot)throw new Error('CommandResult nie zawiera snapshotu projektu.');
  lastCommandFingerprint=String(result.fingerprint||'');
  historyApplying=true;
  try{apply(result.snapshot)}finally{historyApplying=false}
  scheduleAutosave();
  updateHistoryUi();
  draw();
  updateLive(true);
  if(typeof renderHolesEditor==='function')renderHolesEditor();
  if(typeof renderTextsEditor==='function')renderTextsEditor();
  if(typeof runEngineeringValidation==='function')runEngineeringValidation();
  if(typeof renderRepairProcedures==='function')renderRepairProcedures();
  if(typeof renderInspector==='function')renderInspector();
  return result;
}

async function dispatchProjectCommand(command,payload={}){
  let response;
  try{
    response=await fetch('/api/command',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({project:authoritativeProjectSnapshot(),command,payload,source:'web-ui'})
    });
  }catch(error){
    throw new Error('Brak odpowiedzi Command Gateway: '+error.message);
  }
  const text=await response.text();
  let result={};
  try{result=text?JSON.parse(text):{}}catch{throw new Error('Command Gateway zwrócił nieprawidłowy JSON (HTTP '+response.status+').')}
  if(!response.ok){
    const error=new Error(result.message||result.error||('Błąd komendy HTTP '+response.status));
    error.details=result.details||'';
    throw error;
  }
  return applyCommandSnapshot(result);
}

function sendProjectCommand(command,payload={}){
  const execute=()=>dispatchProjectCommand(command,payload);
  const pending=commandQueue.then(execute,execute);
  commandQueue=pending.catch(()=>{});
  return pending;
}

function refreshFromProjectEvent(fingerprint){
  lastEventFingerprint=String(fingerprint||'');
  draw();
  updateLive(true);
  if(typeof renderHolesEditor==='function')renderHolesEditor();
  if(typeof renderTextsEditor==='function')renderTextsEditor();
  if(typeof renderInspector==='function')renderInspector();
}

function connectProjectEventStream(){
  if(projectEventSource||typeof EventSource!=='function')return;
  projectEventSource=new EventSource('/api/events');
  projectEventSource.addEventListener('project.model.changed',event=>{
    try{
      const data=JSON.parse(event.data||'{}');
      refreshFromProjectEvent(data.fingerprint||'');
    }catch(error){console.warn('Nieprawidłowe project.model.changed',error)}
  });
  projectEventSource.addEventListener('render.job.status',event=>{
    try{
      const data=JSON.parse(event.data||'{}');
      if(data.job_id===activeRenderJob&&data.stage)msg(`Render: ${data.stage}${data.part?' · '+data.part:''}`);
    }catch(error){console.warn('Nieprawidłowe render.job.status',error)}
  });
  projectEventSource.onerror=()=>console.warn('SSE /api/events oczekuje na ponowne połączenie.');
}
window.addEventListener('load',connectProjectEventStream);

function msg(t,err=false){const e=document.getElementById('message');e.textContent=t;e.style.color=err?'#a32121':'#274b6d'}
const viewer=new CaseLabLiveViewer(document.getElementById('viewer3d'),document.getElementById('viewerOverlay'),document.getElementById('stlInfo'));
function liveVis(){return{frames:document.getElementById('showTftFrame').checked,body:showBody.checked,lid:showLid.checked,pcb:showPcb.checked,panels:showPanels.checked,lipo:showLipo.checked,display:showDisplay.checked,posts:showPosts.checked,join:showJoin.checked,snaps:showSnaps.checked,covers:showCovers.checked,mode:liveMode.value,explode:Number(explodeDistance.value||0),autoCenter:liveAutoCenter.checked}}
let liveTimer=null;
function updateLive(force=false){
  if(!force&&!liveAuto.checked)return;
  clearTimeout(liveTimer);
  // Checkboxy i presety reagują natychmiast, natomiast wpisywanie liczb jest
  // scalane, aby nie przebudowywać całej geometrii po każdym znaku.
  liveTimer=setTimeout(()=>viewer.rebuild({...project(),_web_display_workspace:true},liveVis()),force?0:95);
}
function switchView(name){document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('active',b.dataset.view===name));document.querySelectorAll('.view-panel').forEach(v=>v.classList.toggle('active',v.id==='view'+name));if(name==='3d')setTimeout(()=>viewer.resize(),0);else setTimeout(()=>{resize();fit();draw()},0)}
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>switchView(b.dataset.view));
let activeRenderJob=null;
function sleep(ms){return new Promise(r=>setTimeout(r,ms))}
async function generateStl(part,download=false,show=true,fastPreview=false){
  const cancelBtn=document.getElementById('cancelRenderBtn');
  if(activeRenderJob){msg('Eksport już trwa — zaczekaj albo go anuluj.',true);return null}
  activeRenderJob='starting';
  try{
    if(part==='assembly') msg('Eksport STL złożenia uruchamia OpenSCAD i może trwać długo.');
    const started=Date.now();
    const startData=await api('/api/render/start',{project:project(),part,fast_preview:fastPreview});
    activeRenderJob=startData.job_id; cancelBtn.disabled=false;
    while(true){
      await sleep(1000);
      const j=await api('/api/render/status/'+activeRenderJob);
      const sec=Math.floor((Date.now()-started)/1000);
      if(j.status==='done'){
        msg(`Gotowe po ${sec}s: ${j.filename}`); cancelBtn.disabled=true; activeRenderJob=null;
        if(show){switchView('3d'); msg('Dokładny STL gotowy. Pobieranie do podglądu STL wyłączono w trybie szybkim; plik jest dostępny do pobrania.')}
        if(download)caselabDownload(j.url,j.filename);
        return j;
      }
      if(j.status==='error') throw new Error(j.error||'Błąd renderowania OpenSCAD');
      if(j.status==='cancelled'){msg('Renderowanie anulowane.');cancelBtn.disabled=true;activeRenderJob=null;return null}
      msg(`${j.stage||'OpenSCAD pracuje'} — ${sec}s${part==='assembly'?' (złożenie może trwać długo)':''}`);
    }
  }catch(e){cancelBtn.disabled=true;activeRenderJob=null;msg(e.message,true);throw e}
}
async function downloadApi(endpoint,part){try{if(endpoint==='/api/stl'){await generateStl(part,true,false,false)}else{msg('Przetwarzanie…');const d=await api(endpoint,{project:project(),part});msg('Gotowe: '+d.filename);caselabDownload(d.url,d.filename)}}catch(e){if(!document.getElementById('message').textContent)msg(e.message,true)}}
document.querySelectorAll('input').forEach(e=>e.addEventListener('input',()=>{draw();updateLive()}));document.querySelectorAll('select').forEach(e=>e.addEventListener('change',()=>{draw();updateLive(true)}));document.getElementById('fitBtn').onclick=()=>{fit();draw()};document.getElementById('gridToggle').onchange=draw;document.getElementById('view2dMode').onchange=()=>{fit();draw()};
document.querySelectorAll('[data-view2d]').forEach(btn=>btn.onclick=()=>{const mode=btn.dataset.view2d;document.getElementById('view2dMode').value=mode;fit();draw();switchView('2d');});
document.getElementById('newBtn').onclick=async()=>apply(await api('/api/default-project'));
document.getElementById('saveBtn').onclick=async()=>{try{const d=await api('/api/save',{project:project()});msg('Zapisano: '+d.filename)}catch(e){msg(e.message,true)}};
document.getElementById('scadBtn').onclick=()=>downloadApi('/api/scad',document.getElementById('previewPart').value);document.getElementById('bodyStlBtn').onclick=()=>downloadApi('/api/stl','body');document.getElementById('lidStlBtn').onclick=()=>downloadApi('/api/stl','lid');
document.getElementById('downloadJsonBtn').onclick=()=>{const b=new Blob([JSON.stringify(project(),null,2)],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=(project().name||'projekt')+'.caselab.json';a.click();URL.revokeObjectURL(a.href)};
document.getElementById('jsonFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{apply(JSON.parse(await f.text()));applyViewPreset('clean');msg('Wczytano: '+f.name+' — pokazuję czysty model bez dodatków technicznych')}catch(err){msg('Nieprawidłowy JSON',true)}};
canvas.addEventListener('wheel',e=>{e.preventDefault();const k=e.deltaY<0?1.12:1/1.12;scale=Math.max(.2,Math.min(80,scale*k));draw()},{passive:false});canvas.addEventListener('mousedown',e=>{drag=true;lastX=e.clientX;lastY=e.clientY});window.addEventListener('mouseup',()=>drag=false);window.addEventListener('mousemove',e=>{if(!drag)return;panX-=e.clientX-lastX;panY+=e.clientY-lastY;lastX=e.clientX;lastY=e.clientY;draw()});
function showOpenScadStatus(s){
  const pm=document.getElementById('projectMode'); if(s.engine_ok===false){pm.textContent='BŁĄD pełnego silnika: '+(s.engine_error||'nieznany');pm.style.color='#a32121';}
  const status=document.getElementById('status'), path=document.getElementById('openscadPath');
  if(s.openscad && s.openscad_ok!==false){status.textContent='Podgląd WebGL: gotowy';status.title=(s.openscad_version||'')+'\n'+s.openscad;path.textContent=s.openscad;path.title=s.openscad;}
  else {status.textContent='Podgląd WebGL: gotowy';status.title='';path.textContent=s.openscad||'Nie wykryto — wskaż plik openscad.exe';path.title=s.openscad||'';}
}
async function refreshStatus(){try{const s=await api('/api/status');showOpenScadStatus(s);const b=document.getElementById('buildVersion');if(b)b.textContent='Web — '+(s.version||'nieznana wersja');}catch(e){document.getElementById('status').textContent='Serwer: błąd'}}
document.getElementById('selectOpenScadBtn').onclick=async()=>{try{msg('Otwieram okno wyboru openscad.exe…');const d=await api('/api/openscad/select',{});msg('Zapisano OpenSCAD: '+d.version);await refreshStatus()}catch(e){msg(e.message,true)}};
document.getElementById('testOpenScadBtn').onclick=async()=>{try{const d=await api('/api/openscad/test',{});msg('OpenSCAD działa: '+d.version);await refreshStatus()}catch(e){msg(e.message,true)}};
document.getElementById('show2dBtn').onclick=()=>{switchView('2d');fit();draw();msg('Rzut 2D odświeżony — OpenSCAD nie został uruchomiony.')} ;
document.getElementById('livePreviewBtn').onclick=()=>{switchView('3d');updateLive(true);msg('Szybki podgląd WebGL odświeżony — OpenSCAD nie został uruchomiony.')} ;
for(const id of ['showBody','showLid','showPcb','showPanels','showLipo','showDisplay','showPosts','showJoin','showSnaps','showCovers','liveMode','liveAutoCenter'])document.getElementById(id).onchange=()=>updateLive(true);
document.getElementById('explodeDistance').oninput=()=>{document.getElementById('explodeValue').textContent=explodeDistance.value+' mm';updateLive(true)};
document.getElementById('selectedStlBtn').onclick=()=>generateStl(document.getElementById('previewPart').value,true,false,false);
document.getElementById('cancelRenderBtn').onclick=async()=>{if(!activeRenderJob)return;try{await api('/api/render/cancel',{job_id:activeRenderJob});msg('Wysyłam anulowanie…')}catch(e){msg(e.message,true)}};

function setLayer(id,value){const e=document.getElementById(id);if(e)e.checked=value}
function clearPresetActive(){document.querySelectorAll('.view-presets button').forEach(b=>b.classList.remove('active'))}
function applyViewPreset(kind){
  clearPresetActive();
  const map={clean:'presetCleanBtn',body:'presetBodyBtn',bodyOpen:'presetBodyOpenBtn',lid:'presetLidBtn',assembly:'presetAssemblyBtn',fit:'presetFitBtn',exploded:'presetExplodedBtn',cutaway:'presetCutawayBtn',stack:'presetStackBtn'};
  const active=document.getElementById(map[kind]);if(active)active.classList.add('active');
  if(kind==='clean'){
    // Czysty model = spokojny wygląd obudowy do oceny kształtu.
    // Bez elektroniki, prowadnic, zatrzasków, pióra/rowka i docisków.
    liveMode.value='clean';
    setLayer('showBody',true);setLayer('showLid',true);setLayer('showPcb',false);setLayer('showPanels',true);
    setLayer('showLipo',false);setLayer('showDisplay',false);setLayer('showPosts',false);setLayer('showJoin',false);
    setLayer('showSnaps',false);setLayer('showCovers',false);
  }else if(kind==='body'){
    // Czysty BODY = sam korpus, bez wewnętrznych dodatków.
    // Zachowujemy tylko klapkę LiPo osadzoną w dnie, aby użytkownik widział
    // zamknięty korpus, a nie wnętrze pomocnicze projektu.
    liveMode.value='body';
    setLayer('showBody',true);setLayer('showLid',false);setLayer('showPcb',false);setLayer('showPanels',false);
    setLayer('showLipo',false);setLayer('showDisplay',false);setLayer('showPosts',false);setLayer('showJoin',false);
    setLayer('showSnaps',false);setLayer('showCovers',true);
  }else if(kind==='bodyOpen'){
    // BODY bez klapki = tylko korpus z otworem serwisowym.
    liveMode.value='body';
    setLayer('showBody',true);setLayer('showLid',false);setLayer('showPcb',false);setLayer('showPanels',false);
    setLayer('showLipo',false);setLayer('showDisplay',false);setLayer('showPosts',false);setLayer('showJoin',false);
    setLayer('showSnaps',false);setLayer('showCovers',false);
  }else if(kind==='lid'){
    // Czysty LID = sama pokrywa z kieszenią/oknem wyświetlacza, bez pozostałych dodatków.
    liveMode.value='lid';
    setLayer('showBody',false);setLayer('showLid',true);setLayer('showPcb',false);setLayer('showPanels',false);
    setLayer('showLipo',false);setLayer('showDisplay',true);setLayer('showPosts',false);setLayer('showJoin',false);
    setLayer('showSnaps',false);setLayer('showCovers',false);
  }else if(kind==='assembly'){
    // Czytelne złożenie = zewnętrzny wygląd obudowy bez pomocniczego chaosu wewnątrz.
    liveMode.value='assembly';
    setLayer('showBody',true);setLayer('showLid',true);setLayer('showPcb',false);setLayer('showPanels',true);
    setLayer('showLipo',false);setLayer('showDisplay',false);setLayer('showPosts',false);setLayer('showJoin',false);
    setLayer('showSnaps',false);setLayer('showCovers',false);
  }else if(kind==='fit'){
    // Kontrola spasowania = zlozona obudowa z przezroczystym LID,
    // widocznym PCB, panelami i elementami laczenia.
    liveMode.value='fitcheck';
    setLayer('showBody',true);setLayer('showLid',true);setLayer('showPcb',true);setLayer('showPanels',true);
    setLayer('showLipo',true);setLayer('showDisplay',true);setLayer('showPosts',true);setLayer('showJoin',true);
    setLayer('showSnaps',true);setLayer('showCovers',true);
  }else if(kind==='cutaway'){
    liveMode.value='cutaway';
    setLayer('showBody',true);setLayer('showLid',true);setLayer('showPcb',true);setLayer('showPanels',true);
    setLayer('showLipo',true);setLayer('showDisplay',true);setLayer('showPosts',true);setLayer('showJoin',true);
    setLayer('showSnaps',true);setLayer('showCovers',true);
  }else if(kind==='stack'){
    liveMode.value='cutaway';
    setLayer('showBody',true);setLayer('showLid',false);setLayer('showPcb',true);setLayer('showPanels',false);
    setLayer('showLipo',true);setLayer('showDisplay',false);setLayer('showPosts',true);setLayer('showJoin',false);
    setLayer('showSnaps',false);setLayer('showCovers',true);
  }else{
    liveMode.value='exploded'; setLayer('showBody',true);setLayer('showLid',true);setLayer('showPcb',true);setLayer('showPanels',true);setLayer('showLipo',true);setLayer('showDisplay',true);setLayer('showPosts',true);setLayer('showJoin',true);setLayer('showSnaps',true);setLayer('showCovers',true);
    explodeDistance.value='35';document.getElementById('explodeValue').textContent='35 mm';
  }
  switchView('3d'); updateLive(true); setTimeout(()=>viewer.fit(),50);
}
document.getElementById('presetBodyBtn').onclick=()=>applyViewPreset('body');
document.getElementById('presetBodyOpenBtn').onclick=()=>applyViewPreset('bodyOpen');
document.getElementById('presetLidBtn').onclick=()=>applyViewPreset('lid');
document.getElementById('presetCleanBtn').onclick=()=>applyViewPreset('clean');
document.getElementById('presetAssemblyBtn').onclick=()=>applyViewPreset('assembly');
document.getElementById('presetFitBtn').onclick=()=>applyViewPreset('fit');
document.getElementById('presetExplodedBtn').onclick=()=>applyViewPreset('exploded');
document.getElementById('presetCutawayBtn').onclick=()=>applyViewPreset('cutaway');
document.getElementById('presetStackBtn').onclick=()=>applyViewPreset('stack');

document.getElementById('fit3dBtn').onclick=()=>viewer.fit();
document.getElementById('reset3dBtn').onclick=()=>viewer.reset();
const quick3dViews={viewFrontBtn:'front',viewBackBtn:'back',viewLeftBtn:'left',viewRightBtn:'right',viewTopBtn:'top',viewBottomBtn:'bottom'};
for(const [id,viewName] of Object.entries(quick3dViews)){
  const btn=document.getElementById(id);
  if(btn)btn.onclick=(ev)=>{viewer.setView(viewName);if(ev.shiftKey){const map={front:'front',back:'back',left:'left',right:'right',top:'lid',bottom:'bottom'};document.getElementById('view2dMode').value=map[viewName]||'top';switchView('2d');fit();draw();}};
}
// Pasek szybkich poleceń ma bezpośrednie akcje. Nie przekazuje już kliknięcia
// do innych przycisków, dzięki czemu działa niezależnie od stanu DOM i przeglądarki.
const quickCommands={
  new: async()=>{try{apply(await api('/api/default-project'));msg('Utworzono nowy projekt.')}catch(e){msg(e.message,true)}},
  save: async()=>{try{const d=await api('/api/save',{project:project()});msg('Zapisano: '+d.filename)}catch(e){msg(e.message,true)}},
  json: ()=>document.getElementById('downloadJsonBtn').click(),
  clean: ()=>applyViewPreset('clean'),
  fit: ()=>applyViewPreset('fit'),
  exploded: ()=>applyViewPreset('exploded'),
  stl: ()=>document.getElementById('selectedStlBtn').click()
};
document.querySelectorAll('[data-command]').forEach(btn=>{
  btn.type='button';
  btn.addEventListener('click',async ev=>{
    ev.preventDefault();ev.stopPropagation();
    const fn=quickCommands[btn.dataset.command];
    if(fn) await fn();
  });
});

// Górne menu nie jest już atrapą. Każda pozycja wykonuje konkretną akcję.
const firstSection=document.querySelector('aside section');
const exportSection=[...document.querySelectorAll('aside section')].find(sec=>sec.querySelector('h2')?.textContent.trim()==='Eksport');
document.querySelectorAll('[data-menu-action]').forEach(btn=>btn.addEventListener('click',ev=>{
  ev.preventDefault();
  const action=btn.dataset.menuAction;
  if(action==='file'){firstSection?.scrollIntoView({behavior:'smooth',block:'start'});document.getElementById('name')?.focus();}
  else if(action==='project'){applyViewPreset('clean');}
  else if(action==='view'){switchView('3d');updateLive(true);}
  else if(action==='tools'){document.getElementById('selectOpenScadBtn')?.scrollIntoView({behavior:'smooth',block:'center'});}
  else if(action==='export'){exportSection?.scrollIntoView({behavior:'smooth',block:'start'});}
  else if(action==='help'){alert('CaseLab 3D Web Local — FIX278W70\n\nLPM: obrót modelu\nPPM lub Shift+LPM: przesuwanie\nKółko myszy: zoom\nShift + szybki widok 3D: odpowiadający rzut 2D');}
}));

// Wszystkie przyciski interfejsu są jawnie typu button — zabezpiecza to przed
// przypadkowym zachowaniem submit po dalszej rozbudowie formularzy.
document.querySelectorAll('button').forEach(btn=>{if(!btn.hasAttribute('type'))btn.type='button'});

window.addEventListener('resize',resize);
// Edge/Chrome potrafi po odświeżeniu przywrócić poprzednie stany checkboxów
// już po wykonaniu skryptu. Dlatego preset jest zapamiętywany i ponownie
// stosowany w zdarzeniu pageshow, po przywróceniu formularza przez przeglądarkę.
let currentPreset='clean';
const originalApplyViewPreset=applyViewPreset;
applyViewPreset=function(kind){currentPreset=kind;return originalApplyViewPreset(kind)};
window.addEventListener('pageshow',()=>{
  setTimeout(()=>originalApplyViewPreset(currentPreset||'clean'),0);
  setTimeout(()=>originalApplyViewPreset(currentPreset||'clean'),120);
});
refreshStatus();resize();fit();draw();applyViewPreset('clean');


// ===== PROTOTYPE 58: pulpit roboczy w stylu aplikacji Python/Windows =====
const sidebar=document.getElementById('leftSidebar');
const splitter=document.getElementById('sidebarSplitter');
const parameterSearch=document.getElementById('parameterSearch');
const clearParameterSearch=document.getElementById('clearParameterSearch');
const menuPopup=document.getElementById('menuPopup');
const toast=document.getElementById('toast');
const statusProject=document.getElementById('statusProject');
const statusSelection=document.getElementById('statusSelection');
let toastTimer=null;
function notify(text,error=false){
  if(!toast)return;toast.textContent=text;toast.hidden=false;toast.style.background=error?'#8b2e2e':'#193f63';
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>toast.hidden=true,2600);
}
function updateDesktopStatus(){
  const p=project();
  if(statusProject)statusProject.textContent=`Projekt: ${p.name||'bez nazwy'} · ${p.case_w}×${p.case_l}×${p.case_h} mm`;
  if(statusSelection)statusSelection.textContent=`Widok: ${liveMode.options[liveMode.selectedIndex]?.text||liveMode.value}`;
}

// Zwijanie sekcji jednym kliknięciem, jak w panelach desktopowego CaseLab.
document.querySelectorAll('aside section').forEach(sec=>{
  const toggle=sec.querySelector('.section-toggle');
  const h=sec.querySelector(':scope > h2');
  const setCollapsed=value=>{sec.classList.toggle('collapsed',value);if(toggle)toggle.textContent=value?'▸':'▾'};
  toggle?.addEventListener('click',ev=>{ev.stopPropagation();setCollapsed(!sec.classList.contains('collapsed'))});
  h?.addEventListener('dblclick',()=>setCollapsed(!sec.classList.contains('collapsed')));
});

// Obszary robocze: pokazują tylko potrzebne grupy ustawień.
let activeWorkspace='all';
function applyWorkspace(name){
  const allowed=new Set(['all','case','construction','panels','electronics','lidparts','tft','preview','export']);
  if(!allowed.has(name))name='all';
  activeWorkspace=name;

  // Filtr tekstowy nie może pozostawić pustej zakładki po zmianie obszaru.
  if(parameterSearch&&parameterSearch.value){parameterSearch.value=''}

  document.querySelectorAll('.workspace-tab').forEach(b=>{
    const active=b.dataset.workspace===name;
    b.classList.toggle('active',active);
    b.setAttribute('aria-selected',active?'true':'false');
  });

  const visibleSections=[];
  document.querySelectorAll('aside section').forEach(sec=>{
    const group=sec.dataset.group||'project';
    const visible=name==='all'||group===name||(group==='project'&&name!=='export');
    sec.classList.toggle('workspace-hidden',!visible);
    sec.classList.remove('search-hidden','search-hit');
    if(visible){
      // Po wejściu w konkretną zakładkę jej zawartość zawsze jest rozwinięta.
      if(group===name||name==='all'){
        sec.classList.remove('collapsed');
        const toggle=sec.querySelector('.section-toggle');
        if(toggle)toggle.textContent='▾';
      }
      visibleSections.push(sec);
    }
  });

  if(sidebar)sidebar.scrollTop=0;
  if(name==='preview'){switchView('3d');updateLive(true)}
  requestAnimationFrame(()=>{
    const target=document.querySelector(`aside section[data-group="${name}"]`);
    target?.scrollIntoView({block:'start'});
  });
  updateDesktopStatus();
}
document.querySelectorAll('.workspace-tab').forEach(btn=>btn.addEventListener('click',ev=>{
  ev.preventDefault();
  applyWorkspace(btn.dataset.workspace);
}));

// Wyszukiwarka ustawień po nazwie sekcji, etykiecie i identyfikatorze pola.
function normalizeText(v){return String(v||'').toLocaleLowerCase('pl').normalize('NFD').replace(/[\u0300-\u036f]/g,'')}
function applyParameterFilter(){
  const q=normalizeText(parameterSearch?.value.trim());
  document.querySelectorAll('aside section').forEach(sec=>{
    sec.classList.remove('search-hit');
    if(sec.classList.contains('workspace-hidden')){sec.classList.add('search-hidden');return}
    if(!q){sec.classList.remove('search-hidden');return}
    const text=normalizeText(sec.textContent+' '+[...sec.querySelectorAll('[id]')].map(e=>e.id).join(' '));
    const hit=text.includes(q);sec.classList.toggle('search-hidden',!hit);sec.classList.toggle('search-hit',hit);
    if(hit)sec.classList.remove('collapsed');
  });
}
parameterSearch?.addEventListener('input',applyParameterFilter);
clearParameterSearch?.addEventListener('click',()=>{parameterSearch.value='';applyParameterFilter();parameterSearch.focus()});

// Regulowana szerokość lewego panelu z zapamiętaniem lokalnym.
let resizingSidebar=false;
const savedSidebar=Number(localStorage.getItem('caselab_sidebar_width'));
if(Number.isFinite(savedSidebar)&&savedSidebar>=300&&savedSidebar<=720)document.documentElement.style.setProperty('--sidebar-w',savedSidebar+'px');
splitter?.addEventListener('mousedown',ev=>{resizingSidebar=true;splitter.classList.add('dragging');document.body.style.userSelect='none';ev.preventDefault()});
window.addEventListener('mousemove',ev=>{if(!resizingSidebar)return;const w=Math.max(300,Math.min(720,ev.clientX));document.documentElement.style.setProperty('--sidebar-w',w+'px');localStorage.setItem('caselab_sidebar_width',String(w));viewer.resize();resize()});
window.addEventListener('mouseup',()=>{if(!resizingSidebar)return;resizingSidebar=false;splitter?.classList.remove('dragging');document.body.style.userSelect=''});

// Prawdziwe rozwijane menu aplikacji.
const menuDefinitions={
  file:[['Nowy projekt','Ctrl+N',()=>quickCommands.new()],['Otwórz JSON…','Ctrl+O',()=>document.getElementById('jsonFile').click()],['Zapisz projekt','Ctrl+S',()=>quickCommands.save()],['Pobierz JSON','',()=>quickCommands.json()]],
  project:[['Czysty model','1',()=>applyViewPreset('clean')],['Kontrola spasowania','2',()=>applyViewPreset('fit')],['Widok rozstrzelony','3',()=>applyViewPreset('exploded')],['Przekrój konstrukcyjny','4',()=>applyViewPreset('cutaway')]],
  view:[['Rzut 2D','F2',()=>switchView('2d')],['Podgląd 3D','F3',()=>switchView('3d')],['Dopasuj model','F',()=>viewer.fit()],['Izometria','I',()=>viewer.reset()]],
  tools:[['Znajdź ustawienie','Ctrl+F',()=>parameterSearch?.focus()],['Wskaż OpenSCAD…','',()=>document.getElementById('selectOpenScadBtn').click()],['Test OpenSCAD','',()=>document.getElementById('testOpenScadBtn').click()]],
  export:[['Eksport wybranej części STL','Ctrl+E',()=>document.getElementById('selectedStlBtn').click()],['Eksport BODY STL','',()=>document.getElementById('bodyStlBtn').click()],['Eksport LID STL','',()=>document.getElementById('lidStlBtn').click()],['Pobierz SCAD','',()=>document.getElementById('scadBtn').click()]],
  help:[['Skróty klawiaturowe','F1',()=>alert('CaseLab 3D Web Local — Prototype 60F\n\nCtrl+N  Nowy projekt\nCtrl+O  Otwórz JSON\nCtrl+S  Zapisz\nCtrl+F  Znajdź ustawienie\nCtrl+E  Eksport STL\n1/2/3/4  Presety widoku\nF2/F3  Widok 2D/3D\nF  Dopasuj model\nI  Izometria')],['Informacje o wersji','',()=>notify('CaseLab 3D Web Local — Prototype 60F Desktop Workspace')]]
};
function closeMenu(){if(menuPopup)menuPopup.hidden=true;document.querySelectorAll('.menubar button').forEach(b=>b.classList.remove('active'))}
function openMenu(button,name){
  const items=menuDefinitions[name]||[];menuPopup.innerHTML='';
  items.forEach(([label,shortcut,fn])=>{const b=document.createElement('button');b.type='button';b.innerHTML=`<span>${label}</span><kbd>${shortcut||''}</kbd>`;b.onclick=()=>{closeMenu();fn()};menuPopup.appendChild(b)});
  const r=button.getBoundingClientRect();menuPopup.style.left=r.left+'px';menuPopup.style.top=r.bottom+'px';menuPopup.hidden=false;
  document.querySelectorAll('.menubar button').forEach(b=>b.classList.toggle('active',b===button));
}
document.querySelectorAll('[data-menu-action]').forEach(btn=>{
  btn.onclick=ev=>{ev.preventDefault();ev.stopPropagation();const same=!menuPopup.hidden&&btn.classList.contains('active');closeMenu();if(!same)openMenu(btn,btn.dataset.menuAction)};
});
document.addEventListener('click',ev=>{if(!menuPopup?.contains(ev.target)&&!ev.target.closest('[data-menu-action]'))closeMenu()});
window.addEventListener('blur',closeMenu);

// Skróty klawiaturowe bez przechwytywania wpisywania w polach.
document.addEventListener('keydown',ev=>{
  const editing=/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
  const key=ev.key.toLowerCase();
  if(ev.ctrlKey&&key==='n'){ev.preventDefault();quickCommands.new()}
  else if(ev.ctrlKey&&key==='o'){ev.preventDefault();document.getElementById('jsonFile').click()}
  else if(ev.ctrlKey&&key==='s'){ev.preventDefault();quickCommands.save()}
  else if(ev.ctrlKey&&key==='f'){ev.preventDefault();parameterSearch?.focus();parameterSearch?.select()}
  else if(ev.ctrlKey&&key==='e'){ev.preventDefault();document.getElementById('selectedStlBtn').click()}
  else if(!editing&&ev.key==='1')applyViewPreset('clean');
  else if(!editing&&ev.key==='2')applyViewPreset('fit');
  else if(!editing&&ev.key==='3')applyViewPreset('exploded');
  else if(!editing&&ev.key==='4')applyViewPreset('cutaway');
  else if(!editing&&key==='f'){ev.preventDefault();viewer.fit()}
  else if(!editing&&key==='i'){ev.preventDefault();viewer.reset()}
  else if(ev.key==='F2'){ev.preventDefault();switchView('2d')}
  else if(ev.key==='F3'){ev.preventDefault();switchView('3d')}
  else if(ev.key==='Escape'){closeMenu();if(parameterSearch===document.activeElement){parameterSearch.value='';applyParameterFilter();parameterSearch.blur()}}
});

// Status i komunikaty są zsynchronizowane z projektem oraz presetem.
const oldMsg=msg;msg=function(t,err=false){oldMsg(t,err);notify(t,err)};
const oldApply=apply;apply=function(source){oldApply(source);updateDesktopStatus();notify('Projekt został wczytany do obszaru roboczego.')};
const presetWithStatus=applyViewPreset;applyViewPreset=function(kind){const result=presetWithStatus(kind);updateDesktopStatus();return result};
document.querySelectorAll('input,select').forEach(el=>el.addEventListener('change',updateDesktopStatus));
updateDesktopStatus();applyWorkspace('all');


// ===== PROTOTYPE 59: pełny obieg edycji — Cofnij/Ponów + autosave =====
const undoBtn=document.getElementById('undoBtn');
const redoBtn=document.getElementById('redoBtn');
const restoreAutosaveBtn=document.getElementById('restoreAutosaveBtn');
const historyState=document.getElementById('historyState');
const autosaveState=document.getElementById('autosaveState');
const desktopState=document.getElementById('desktopState');
const AUTOSAVE_KEY='caselab_web_prototype60_autosave';
const AUTOSAVE_META_KEY='caselab_web_prototype60_autosave_meta';
const HISTORY_LIMIT=80;
let editHistory=[];
let editHistoryIndex=-1;
let historyApplying=false;
let historyTimer=null;
let autosaveTimer=null;
let savedFingerprint='';

function stableProjectSnapshot(){
  const p=project();
  delete p._runtime; delete p._preview;
  return JSON.stringify(p);
}
function historyLabel(){return editHistoryIndex>=0?`${editHistoryIndex+1}/${editHistory.length}`:'0/0'}
function updateHistoryUi(){
  if(undoBtn)undoBtn.disabled=editHistoryIndex<=0;
  if(redoBtn)redoBtn.disabled=editHistoryIndex<0||editHistoryIndex>=editHistory.length-1;
  if(historyState)historyState.textContent=`Historia: ${historyLabel()}`;
  const fp=stableProjectSnapshot();
  const dirty=!!savedFingerprint&&fp!==savedFingerprint;
  if(desktopState){desktopState.textContent=dirty?'Niezapisane zmiany':'Gotowy';desktopState.classList.toggle('dirty',dirty)}
}
function pushHistory(label='Zmiana parametrów',force=false){
  if(historyApplying)return;
  const json=stableProjectSnapshot();
  if(!force&&editHistoryIndex>=0&&editHistory[editHistoryIndex]?.json===json)return;
  if(editHistoryIndex<editHistory.length-1)editHistory=editHistory.slice(0,editHistoryIndex+1);
  editHistory.push({json,label,time:Date.now()});
  if(editHistory.length>HISTORY_LIMIT)editHistory.shift();
  editHistoryIndex=editHistory.length-1;
  updateHistoryUi();
  scheduleAutosave();
}
function scheduleHistory(label='Zmiana parametrów'){
  if(historyApplying)return;
  clearTimeout(historyTimer);
  historyTimer=setTimeout(()=>pushHistory(label),260);
  if(autosaveState){autosaveState.textContent='Autosave: zmiany…';autosaveState.className='pending'}
}

async function undoEdit(){
  try{const result=await sendProjectCommand('history.undo',{steps:1});notify('Cofnięto zmianę.');return result}
  catch(error){notify(error.message,true);throw error}
}
async function redoEdit(){
  try{const result=await sendProjectCommand('history.redo',{steps:1});notify('Ponowiono zmianę.');return result}
  catch(error){notify(error.message,true);throw error}
}

function scheduleAutosave(){
  clearTimeout(autosaveTimer);
  autosaveTimer=setTimeout(saveAutosave,650);
}
function saveAutosave(){
  try{
    const json=stableProjectSnapshot();
    localStorage.setItem(AUTOSAVE_KEY,json);
    localStorage.setItem(AUTOSAVE_META_KEY,JSON.stringify({time:Date.now(),name:project().name||'bez nazwy'}));
    if(autosaveState){autosaveState.textContent='Autosave: zapisano';autosaveState.className='saved'}
    restoreAutosaveBtn?.classList.add('autosave-ready');
  }catch(err){
    if(autosaveState){autosaveState.textContent='Autosave: błąd';autosaveState.className='pending'}
  }
}
function restoreAutosave(){
  const json=localStorage.getItem(AUTOSAVE_KEY);
  if(!json){notify('Brak automatycznej kopii projektu.',true);return}
  try{
    const meta=JSON.parse(localStorage.getItem(AUTOSAVE_META_KEY)||'{}');
    historyApplying=true;
    apply(JSON.parse(json));
    historyApplying=false;
    pushHistory('Przywrócono autosave',true);
    updateLive(true);draw();
    const when=meta.time?new Date(meta.time).toLocaleString('pl-PL'):'';
    notify(`Przywrócono autosave${when?' z '+when:''}.`);
  }catch(err){historyApplying=false;notify('Automatyczna kopia jest uszkodzona.',true)}
}

undoBtn?.addEventListener('click',undoEdit);
redoBtn?.addEventListener('click',redoEdit);
restoreAutosaveBtn?.addEventListener('click',restoreAutosave);

// Historia obejmuje wszystkie realne pola projektu. Suwaki i wpisy są scalane,
// dzięki czemu pojedyncze przeciągnięcie nie tworzy dziesiątek kroków.
document.querySelectorAll('input,select').forEach(el=>{
  if(['parameterSearch','jsonFile'].includes(el.id))return;
  el.addEventListener('input',()=>scheduleHistory(`Zmieniono: ${el.closest('label')?.childNodes[0]?.textContent?.trim()||el.id}`));
  el.addEventListener('change',()=>{clearTimeout(historyTimer);pushHistory(`Zmieniono: ${el.closest('label')?.childNodes[0]?.textContent?.trim()||el.id}`)});
});

// Skróty działają także zgodnie ze standardem Windows.
document.addEventListener('keydown',ev=>{
  const editing=/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
  const key=ev.key.toLowerCase();
  if(ev.ctrlKey&&!ev.shiftKey&&key==='z'){ev.preventDefault();undoEdit()}
  else if((ev.ctrlKey&&key==='y')||(ev.ctrlKey&&ev.shiftKey&&key==='z')){ev.preventDefault();redoEdit()}
  else if(!editing&&key==='r'&&ev.altKey){ev.preventDefault();restoreAutosave()}
},true);

// Rozszerzenie menu bez przebudowy działających komend Prototype 58.
menuDefinitions.file.splice(3,0,['Przywróć autosave','Alt+R',restoreAutosave]);
menuDefinitions.project.unshift(['Cofnij','Ctrl+Z',undoEdit],['Ponów','Ctrl+Y',redoEdit]);
menuDefinitions.help[0]=['Skróty klawiaturowe','F1',()=>alert('CaseLab 3D Web Local — Prototype 60F\n\nCtrl+N  Nowy projekt\nCtrl+O  Otwórz JSON\nCtrl+S  Zapisz\nCtrl+Z  Cofnij\nCtrl+Y  Ponów\nAlt+R   Przywróć autosave\nCtrl+F  Znajdź ustawienie\nCtrl+E  Eksport STL\n1/2/3/4  Presety widoku\nF2/F3  Widok 2D/3D\nF  Dopasuj model\nI  Izometria')];

// Zapis ręczny ustala nowy punkt „bez zmian”.
const saveButton=document.getElementById('saveBtn');
saveButton?.addEventListener('click',()=>setTimeout(()=>{savedFingerprint=stableProjectSnapshot();updateHistoryUi()},150));
document.querySelector('[data-command="save"]')?.addEventListener('click',()=>setTimeout(()=>{savedFingerprint=stableProjectSnapshot();updateHistoryUi()},150));

// Po wczytaniu projektu rozpoczynamy nową, czystą historię.
const originalJsonChange=document.getElementById('jsonFile')?.onchange;
if(document.getElementById('jsonFile'))document.getElementById('jsonFile').onchange=async function(ev){
  if(originalJsonChange)await originalJsonChange.call(this,ev);
  setTimeout(()=>{
    editHistory=[];editHistoryIndex=-1;pushHistory('Wczytano projekt',true);
    savedFingerprint=stableProjectSnapshot();updateHistoryUi();
  },0);
};

// Stan początkowy i wykrywanie dostępnej kopii.
pushHistory('Stan początkowy',true);
savedFingerprint=stableProjectSnapshot();
if(localStorage.getItem(AUTOSAVE_KEY))restoreAutosaveBtn?.classList.add('autosave-ready');
scheduleAutosave();updateHistoryUi();


// ===== PROTOTYPE 61: centrum projektów, ostatnie pliki i biblioteka szablonów =====
const projectCenter=document.getElementById('projectCenter'),projectCenterBtn=document.getElementById('projectCenterBtn'),projectCenterSearch=document.getElementById('projectCenterSearch'),recentProjects=document.getElementById('recentProjects'),templateProjects=document.getElementById('templateProjects'),projectCenterInfo=document.getElementById('projectCenterInfo');
let centerItems={projects:[],templates:[]};
function centerEscape(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function centerDims(d){return !Array.isArray(d)||d.some(v=>v===undefined||v===null||v==='')?'Wymiary: brak danych':`Wymiary: ${d[0]} × ${d[1]} × ${d[2]} mm`}
function centerDate(ts){try{return ts?new Date(ts*1000).toLocaleString('pl-PL'):''}catch{return ''}}
function centerCard(item,type){const subtitle=type==='project'?centerDate(item.modified):(item.description||'Szablon konstrukcyjny CaseLab');return `<article class="project-card" data-center-kind="${type}" data-center-file="${centerEscape(item.file)}"><div class="project-card-icon">${type==='project'?'CL':'TPL'}</div><div class="project-card-main"><h4>${centerEscape(item.name||item.file)}</h4><p>${centerEscape(subtitle)}</p><small>${centerEscape(centerDims(item.dimensions))}</small></div><button type="button" class="project-card-open">${type==='project'?'Otwórz':'Użyj'}</button></article>`}
function renderProjectCenter(){const q=(projectCenterSearch?.value||'').trim().toLowerCase(),pf=x=>`${x.name||''} ${x.file||''} ${x.description||''}`.toLowerCase().includes(q),ps=centerItems.projects.filter(pf),ts=centerItems.templates.filter(pf);recentProjects.innerHTML=ps.length?ps.map(x=>centerCard(x,'project')).join(''):'<div class="center-empty">Brak zapisanych projektów.</div>';templateProjects.innerHTML=ts.length?ts.map(x=>centerCard(x,'template')).join(''):'<div class="center-empty">Brak pasujących szablonów.</div>'}
async function refreshProjectCenter(){projectCenterInfo.textContent='Odświeżanie…';try{const [p,t]=await Promise.all([api('/api/projects'),api('/api/templates')]);centerItems.projects=Array.isArray(p.projects)?p.projects:[];centerItems.templates=Array.isArray(t.templates)?t.templates:[];renderProjectCenter();projectCenterInfo.textContent=`${centerItems.projects.length} projektów · ${centerItems.templates.length} szablonów`}catch(err){projectCenterInfo.textContent='Błąd: '+err.message;notify(err.message,true)}}
function openProjectCenter(){projectCenter.hidden=false;projectCenter.setAttribute('aria-hidden','false');document.body.classList.add('modal-open');refreshProjectCenter();setTimeout(()=>projectCenterSearch?.focus(),0)}
function closeProjectCenter(){projectCenter.hidden=true;projectCenter.setAttribute('aria-hidden','true');document.body.classList.remove('modal-open')}
async function loadCenterItem(kind,file){try{const endpoint=kind==='project'?'/api/project/':'/api/template/';projectCenterInfo.textContent='Wczytywanie…';const data=await api(endpoint+encodeURIComponent(file));historyApplying=true;apply(data);historyApplying=false;pushHistory(kind==='project'?'Otwarto projekt':'Utworzono z szablonu',true);scheduleAutosave();closeProjectCenter();notify(kind==='project'?`Otwarto projekt: ${data.name||file}`:`Utworzono z szablonu: ${data.name||file}`)}catch(err){historyApplying=false;projectCenterInfo.textContent='Błąd: '+err.message;notify(err.message,true)}}
projectCenterBtn?.addEventListener('click',openProjectCenter);document.getElementById('closeProjectCenter')?.addEventListener('click',closeProjectCenter);document.getElementById('closeProjectCenterBottom')?.addEventListener('click',closeProjectCenter);document.getElementById('refreshProjectCenter')?.addEventListener('click',refreshProjectCenter);document.getElementById('newFromCenter')?.addEventListener('click',()=>{closeProjectCenter();document.getElementById('newBtn')?.click()});projectCenterSearch?.addEventListener('input',renderProjectCenter);
projectCenter?.addEventListener('click',e=>{if(e.target===projectCenter)closeProjectCenter();const card=e.target.closest('.project-card');if(card&&e.target.closest('.project-card-open'))loadCenterItem(card.dataset.centerKind,card.dataset.centerFile)});
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!projectCenter?.hidden){e.preventDefault();closeProjectCenter()}if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='o'){e.preventDefault();openProjectCenter()}},true);
menuDefinitions.file.splice(2,0,['Centrum projektów','Ctrl+Shift+O',openProjectCenter]);menuDefinitions.project.unshift(['Nowy z szablonu','Ctrl+Shift+O',openProjectCenter]);


// ===== PROTOTYPE 61: centrum inżynierskie =====
const engineeringCenter=document.getElementById('engineeringCenter');
const engineeringInfo=document.getElementById('engineeringInfo');
const sceneTree=document.getElementById('sceneTree');
const engineeringSummary=document.getElementById('engineeringSummary');
const validationList=document.getElementById('validationList');
const validationHeadline=document.getElementById('validationHeadline');
const snapshotList=document.getElementById('snapshotList');
const SNAPSHOT_KEY='caselab3d_web_snapshots_v61';
let latestValidation=[];
const sceneItems=[
  ['showBody','B','BODY','Dolna część obudowy','body'],['showLid','L','LID','Górna część obudowy','lid'],
  ['showPanels','P','Panele FRONT/BACK','Panele wraz z otworami','panels'],['showPcb','PCB','PCB','Płytka i strefy elementów','pcb'],
  ['showLipo','Li','LiPo','Akumulator i wnęka','lipo'],['showDisplay','D','Wyświetlacz','Kieszeń, okno i moduł','display'],
  ['showPosts','S','Słupki','Słupki PCB i wyświetlacza','posts'],['showJoin','J','Pióro / rowek','Połączenie BODY–LID','join'],
  ['showSnaps','Z','Zatrzaski','Zatrzaski połów obudowy','snaps'],['showCovers','K','Klapki / dociski','Klapka LiPo i docisk wyświetlacza','covers']
];
function engEsc(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function currentStats(){const p=project(),holes=Array.isArray(p.holes)?p.holes.filter(h=>h&&h.enabled!==false):[];return{p,holes,volume:Math.max(0,Number(p.case_w)||0)*Math.max(0,Number(p.case_l)||0)*Math.max(0,Number(p.case_h)||0),layers:sceneItems.filter(([id])=>document.getElementById(id)?.checked).length,panels:Number(!!p.front_panel_enabled)+Number(!!p.back_panel_enabled)}}
function renderEngineeringSummary(){const s=currentStats(),p=s.p;engineeringSummary.innerHTML=[['Wymiary',`${Number(p.case_w)||0} × ${Number(p.case_l)||0} × ${Number(p.case_h)||0} mm`],['Otwory',s.holes.length],['Panele',s.panels],['Warstwy widoczne',`${s.layers}/10`],['Objętość obrysu',`${Math.round(s.volume/1000)} cm³`]].map(([a,b])=>`<div class="metric-card"><strong>${engEsc(b)}</strong><span>${engEsc(a)}</span></div>`).join('')}
function renderSceneTree(){sceneTree.innerHTML=sceneItems.map(([id,icon,name,desc,key])=>{const checked=!!document.getElementById(id)?.checked;return `<div class="scene-row" data-scene-id="${id}"><span class="scene-icon">${icon}</span><div><strong>${engEsc(name)}</strong><br><small>${engEsc(desc)}</small></div><label class="check"><input type="checkbox" ${checked?'checked':''}> widoczny</label><button type="button" data-scene-focus="${key}">Pokaż</button></div>`}).join('')}
function openEngineering(tab='scene'){engineeringCenter.hidden=false;engineeringCenter.setAttribute('aria-hidden','false');document.body.classList.add('modal-open');selectEngineeringTab(tab);renderEngineeringSummary();renderSceneTree();runEngineeringValidation();renderSnapshots()}
function closeEngineering(){engineeringCenter.hidden=true;engineeringCenter.setAttribute('aria-hidden','true');document.body.classList.remove('modal-open')}
function selectEngineeringTab(tab){document.querySelectorAll('[data-engineering-tab]').forEach(b=>b.classList.toggle('active',b.dataset.engineeringTab===tab));document.querySelectorAll('.engineering-panel').forEach(p=>p.classList.toggle('active',p.id==='engineering'+tab[0].toUpperCase()+tab.slice(1)))}
function addCheck(out,level,title,detail,fix){out.push({level,title,detail,fix})}
function runEngineeringValidation(){const p=project(),out=[],n=(k,d=0)=>{const v=Number(p[k]);return Number.isFinite(v)?v:d},W=n('case_w'),L=n('case_l'),H=n('case_h'),wall=n('wall',2),bottom=n('bottom',2),roof=n('lid_th',2),R=n('corner_r',4),split=n('split_z',H*.55);
  addCheck(out,W>0&&L>0&&H>0?'ok':'error','Wymiary obudowy',W>0&&L>0&&H>0?`Obudowa ${W} × ${L} × ${H} mm.`:'Szerokość, długość i wysokość muszą być większe od zera.','case');
  addCheck(out,wall>=1.2?'ok':wall>=0.8?'warn':'error','Grubość ścian',`Ścianka: ${wall.toFixed(2)} mm. Zalecane minimum dla FDM: około 1,2 mm.`,'case');
  addCheck(out,bottom>=1.2&&roof>=1.2?'ok':'warn','Dno i dach',`Dno ${bottom.toFixed(2)} mm, dach ${roof.toFixed(2)} mm.`,'case');
  addCheck(out,R<=Math.min(W,L)/2?'ok':'error','Promień narożników',`R = ${R.toFixed(2)} mm; maksymalnie ${(Math.min(W,L)/2).toFixed(2)} mm.`,'case');
  addCheck(out,split>bottom&&split<H-roof?'ok':'error','Linia podziału',`Z podziału ${split.toFixed(2)} mm, zakres roboczy ${bottom.toFixed(2)}–${(H-roof).toFixed(2)} mm.`,'case');
  const pcbOn=!!(p.pcb_board_enabled||p.pcb_enabled),pw=n('pcb_board_w',n('pcb_w')),pl=n('pcb_board_l',n('pcb_l')),px=n('pcb_board_x',n('pcb_x')),py=n('pcb_board_y',n('pcb_y')),pz=n('pcb_board_z',n('pcb_z'));
  if(pcbOn){const fitsX=Math.abs(px)+pw/2<=W/2-wall, fitsY=Math.abs(py)+pl/2<=L/2-wall;addCheck(out,fitsX&&fitsY?'ok':'error','PCB w obrysie obudowy',fitsX&&fitsY?`PCB ${pw} × ${pl} mm mieści się wewnątrz.`:'PCB wychodzi poza wewnętrzny obrys BODY.','electronics');addCheck(out,pz>=bottom?'ok':'warn','Poziom PCB',`PCB Z = ${pz.toFixed(2)} mm, dno = ${bottom.toFixed(2)} mm.`,'electronics')}
  const holes=(p.holes||[]).filter(h=>h&&h.enabled!==false);addCheck(out,'info','Otwory projektu',`Aktywne otwory: ${holes.length}. Okrągłe: ${holes.filter(h=>['circle','round','okrąg','okrągły'].includes(String(h.type||'').toLowerCase())).length}.`,'preview');
  for(const side of ['front','back']){if(!p[side+'_panel_enabled'])continue;const pw=n(side+'_panel_w'),ph=n(side+'_panel_h'),px=n(side+'_panel_x'),pz=n(side+'_panel_z'),clear=n(side+'_panel_clearance',n('panel_clearance',.3));const fits=pw>0&&ph>0&&Math.abs(px)+pw/2<=W/2+.01&&pz-ph/2>=-.01&&pz+ph/2<=H+.01;addCheck(out,fits?'ok':'error',`Panel ${side.toUpperCase()}`,fits?`Panel ${pw} × ${ph} mm, luz ${clear.toFixed(2)} mm.`:'Panel wychodzi poza obrys obudowy albo ma nieprawidłowe wymiary.','panels')}
  const lipoOn=!!(p.lipo_enabled||p.battery_enabled||p.lipo_pocket_enabled||p.battery_lipo_enabled);if(lipoOn){const lw=n('battery_lipo_w',n('lipo_w',35)),ll=n('battery_lipo_l',n('lipo_l',45)),lx=n('battery_lipo_x',n('lipo_x')),ly=n('battery_lipo_y',n('lipo_y'));const fits=Math.abs(lx)+lw/2<=W/2-wall&&Math.abs(ly)+ll/2<=L/2-wall;addCheck(out,fits?'ok':'error','LiPo w obrysie',fits?`LiPo ${lw} × ${ll} mm mieści się w BODY.`:'LiPo lub jego wnęka wychodzi poza wewnętrzny obrys.','electronics')}
  const errors=out.filter(x=>x.level==='error').length,warns=out.filter(x=>x.level==='warn').length;latestValidation=out;validationHeadline.textContent=errors?`${errors} błędów · ${warns} ostrzeżeń`:warns?`Brak błędów · ${warns} ostrzeżeń`:'Projekt bez wykrytych problemów';validationHeadline.style.color=errors?'#a52c28':warns?'#9b6500':'#26713c';validationList.innerHTML=out.map((x,i)=>`<div class="validation-item ${x.level}"><div class="validation-badge">${x.level}</div><div><h4>${engEsc(x.title)}</h4><p>${engEsc(x.detail)}</p></div><button type="button" data-validation-fix="${x.fix||''}">Pokaż</button></div>`).join('');engineeringInfo.textContent=`Kontrola: ${errors} błędów, ${warns} ostrzeżeń`}
function snapshotData(){try{return JSON.parse(localStorage.getItem(SNAPSHOT_KEY)||'[]')}catch{return []}}
function saveSnapshotData(v){localStorage.setItem(SNAPSHOT_KEY,JSON.stringify(v.slice(0,30)))}
function createSnapshot(){const name=document.getElementById('snapshotName').value.trim()||`Migawka ${new Date().toLocaleString('pl-PL')}`,items=snapshotData();items.unshift({id:Date.now(),name,time:new Date().toISOString(),project:project()});saveSnapshotData(items);document.getElementById('snapshotName').value='';renderSnapshots();notify('Utworzono migawkę projektu.')}
function renderSnapshots(){const items=snapshotData();snapshotList.innerHTML=items.length?items.map(x=>`<div class="snapshot-card" data-snapshot-id="${engEsc(x.id)}"><div><h4>${engEsc(x.name)}</h4><p>${new Date(x.time).toLocaleString('pl-PL')}</p><p>${engEsc(x.project?.name||'Projekt')} · ${Number(x.project?.case_w)||0} × ${Number(x.project?.case_l)||0} × ${Number(x.project?.case_h)||0} mm</p></div><div class="snapshot-actions"><button type="button" data-snapshot-action="restore">Przywróć</button><button type="button" data-snapshot-action="delete">Usuń</button></div></div>`).join(''):'<div class="empty-panel">Brak migawek. Utwórz punkt kontrolny przed większą zmianą geometrii.</div>'}
function scenePreset(kind){if(kind==='all')sceneItems.forEach(([id])=>setLayer(id,true));else if(kind==='clean')applyViewPreset('clean');else applyViewPreset('exploded');renderSceneTree();renderEngineeringSummary();updateLive(true)}
document.getElementById('engineeringCenterBtn')?.addEventListener('click',()=>openEngineering('scene'));document.getElementById('closeEngineeringCenter')?.addEventListener('click',closeEngineering);document.getElementById('closeEngineeringBottom')?.addEventListener('click',closeEngineering);engineeringCenter?.addEventListener('click',e=>{if(e.target===engineeringCenter)closeEngineering()});document.querySelectorAll('[data-engineering-tab]').forEach(b=>b.addEventListener('click',()=>selectEngineeringTab(b.dataset.engineeringTab)));document.getElementById('runValidationBtn')?.addEventListener('click',runEngineeringValidation);document.getElementById('copyValidationBtn')?.addEventListener('click',async()=>{const text=latestValidation.map(x=>`[${x.level.toUpperCase()}] ${x.title}: ${x.detail}`).join('\n');try{await navigator.clipboard.writeText(text);notify('Raport skopiowany.')}catch{notify('Nie udało się skopiować raportu.',true)}});document.getElementById('createSnapshotBtn')?.addEventListener('click',createSnapshot);document.getElementById('sceneShowAll')?.addEventListener('click',()=>scenePreset('all'));document.getElementById('sceneClean')?.addEventListener('click',()=>scenePreset('clean'));document.getElementById('sceneTechnical')?.addEventListener('click',()=>scenePreset('technical'));
sceneTree?.addEventListener('change',e=>{const row=e.target.closest('.scene-row');if(!row)return;const el=document.getElementById(row.dataset.sceneId);if(el){el.checked=e.target.checked;updateLive(true);renderEngineeringSummary()}});sceneTree?.addEventListener('click',e=>{const key=e.target.dataset.sceneFocus;if(!key)return;sceneItems.forEach(([id,,, ,k])=>setLayer(id,k===key||['body','lid'].includes(k)));switchView('3d');updateLive(true);setTimeout(()=>viewer.fit(),60);renderSceneTree();renderEngineeringSummary()});validationList?.addEventListener('click',e=>{const g=e.target.dataset.validationFix;if(!g)return;closeEngineering();const tab=document.querySelector(`.workspace-tab[data-workspace="${g==='electronics'?'electronics':g==='preview'?'preview':'case'}"]`);tab?.click();document.getElementById('parameterSearch').value=g==='panels'?'panel':g==='electronics'?'PCB':'';document.getElementById('parameterSearch').dispatchEvent(new Event('input'));notify('Pokazano ustawienia związane z kontrolą.')});snapshotList?.addEventListener('click',e=>{const card=e.target.closest('.snapshot-card');if(!card)return;const items=snapshotData(),i=items.findIndex(x=>String(x.id)===card.dataset.snapshotId);if(i<0)return;if(e.target.dataset.snapshotAction==='restore'){historyApplying=true;apply(items[i].project);historyApplying=false;pushHistory('Przywrócono migawkę',true);scheduleAutosave();closeEngineering();notify(`Przywrócono: ${items[i].name}`)}else if(e.target.dataset.snapshotAction==='delete'){items.splice(i,1);saveSnapshotData(items);renderSnapshots()}});
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!engineeringCenter?.hidden){e.preventDefault();closeEngineering()}if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='i'){e.preventDefault();openEngineering('scene')}},true);
menuDefinitions.project.unshift(['Centrum inżynierskie','Ctrl+Shift+I',()=>openEngineering('scene')]);menuDefinitions.tools.unshift(['Kontrola projektu','',()=>openEngineering('validation')],['Migawki projektu','',()=>openEngineering('snapshots')]);

// -----------------------------------------------------------------------------
// PROTOTYPE 63 — INTERAKTYWNY INSPEKTOR WŁAŚCIWOŚCI
// -----------------------------------------------------------------------------
const inspectorDefinitions={
  body:{label:'BODY / obudowa',fields:[['case_w','Szerokość W','mm'],['case_l','Długość L','mm'],['case_h','Wysokość H','mm'],['wall','Ścianki','mm'],['bottom','Dno','mm'],['corner_r','Promień narożników','mm'],['split_z','Linia podziału Z','mm']]},
  lid:{label:'LID / pokrywka',fields:[['case_w','Szerokość W','mm'],['case_l','Długość L','mm'],['case_h','Wysokość całkowita','mm'],['lid_th','Grubość dachu','mm'],['corner_r','Promień narożników','mm'],['split_z','Początek LID Z','mm']]},
  pcb:{label:'PCB',fields:[['pcb_board_w','Szerokość','mm'],['pcb_board_l','Długość','mm'],['pcb_board_th','Grubość','mm'],['pcb_board_x','Pozycja X','mm'],['pcb_board_y','Pozycja Y','mm'],['pcb_board_z','Pozycja Z','mm']]},
  front:{label:'Panel FRONT',fields:[['front_panel_w','Szerokość','mm'],['front_panel_h','Wysokość','mm'],['panel_th','Grubość','mm'],['front_panel_x','Pozycja X','mm'],['front_panel_z','Pozycja Z','mm'],['front_pocket_x','Kieszeń X','mm'],['front_pocket_z','Kieszeń Z','mm'],['front_panel_clearance','Luz','mm']]},
  back:{label:'Panel BACK',fields:[['back_panel_w','Szerokość','mm'],['back_panel_h','Wysokość','mm'],['panel_th','Grubość','mm'],['back_panel_x','Pozycja X','mm'],['back_panel_z','Pozycja Z','mm'],['back_pocket_x','Kieszeń X','mm'],['back_pocket_z','Kieszeń Z','mm'],['back_panel_clearance','Luz','mm']]},
  lipo:{label:'LiPo / wnęka',fields:[['battery_lipo_w','Szerokość','mm'],['battery_lipo_l','Długość','mm'],['battery_lipo_h','Wysokość','mm'],['battery_lipo_x','Pozycja X','mm'],['battery_lipo_y','Pozycja Y','mm'],['battery_lipo_z','Pozycja Z','mm'],['battery_lipo_pocket_wall','Ścianka wnęki','mm']]},
  display:{label:'Wyświetlacz LID',fields:[['lid_display_pocket_w','Kieszeń W','mm'],['lid_display_pocket_h','Kieszeń H','mm'],['lid_display_window_w','Okno W','mm'],['lid_display_window_h','Okno H','mm'],['lid_display_x','Pozycja X','mm'],['lid_display_y','Pozycja Y','mm'],['lid_display_pocket_depth','Głębokość','mm']]}
};
const inspectorAliases={pcb_board_w:'pcb_w',pcb_board_l:'pcb_l',pcb_board_th:'pcb_th',pcb_board_x:'pcb_x',pcb_board_y:'pcb_y',pcb_board_z:'pcb_z',battery_lipo_w:'lipo_w',battery_lipo_l:'lipo_l',battery_lipo_h:'lipo_h',battery_lipo_x:'lipo_x',battery_lipo_y:'lipo_y',battery_lipo_z:'lipo_z'};
let inspectorSelected='body',inspectorClipboard=null;
const inspectorObject=document.getElementById('inspectorObject'),inspectorFields=document.getElementById('inspectorFields'),inspectorReadout=document.getElementById('inspectorReadout'),inspectorAlignButtons=document.getElementById('inspectorAlignButtons'),inspectorNudge=document.getElementById('inspectorNudge');
function inspectorValue(p,key){let v=p[key];if((v===undefined||v===null||v==='')&&inspectorAliases[key])v=p[inspectorAliases[key]];const n=Number(v);return Number.isFinite(n)?n:0}
function inspectorSetValue(p,key,value){p[key]=Number(value);const alias=inspectorAliases[key];if(alias)p[alias]=Number(value)}
async function inspectorCommit(mutator,label='Zmiana w inspektorze'){
  try{
    const before=authoritativeProjectSnapshot(),candidate=structuredClone(before);mutator(candidate);
    const changes=projectParamChanges(before,candidate);if(!Object.keys(changes).length)return null;
    const result=await sendProjectCommand('project.patch_params',{changes});
    pushHistory(label,true);renderInspector();runEngineeringValidation();renderRepairProcedures();notify(label);return result
  }catch(error){
    historyApplying=false;apply(authoritativeProjectSnapshot());console.error('Inspector commit error',error);
    const err=document.getElementById('inspectorError');if(err){err.hidden=false;err.textContent='Nie udało się zastosować zmiany: '+(error?.message||error)}
    notify('Nie udało się zastosować zmiany inspektora.',true);return null
  }
}
function inspectorGeometry(key,p=project()){
  const W=inspectorValue(p,'case_w'),L=inspectorValue(p,'case_l'),H=inspectorValue(p,'case_h');
  if(key==='body'||key==='lid')return{x:0,y:0,z:key==='body'?inspectorValue(p,'split_z')/2:(inspectorValue(p,'split_z')+H)/2,w:W,l:L,h:key==='body'?inspectorValue(p,'split_z'):H-inspectorValue(p,'split_z')};
  if(key==='pcb')return{x:inspectorValue(p,'pcb_board_x'),y:inspectorValue(p,'pcb_board_y'),z:inspectorValue(p,'pcb_board_z'),w:inspectorValue(p,'pcb_board_w'),l:inspectorValue(p,'pcb_board_l'),h:inspectorValue(p,'pcb_board_th')};
  if(key==='front'||key==='back'){const pre=key==='front'?'front':'back';return{x:inspectorValue(p,pre+'_panel_x'),y:key==='front'?-L/2:L/2,z:inspectorValue(p,pre+'_panel_z'),w:inspectorValue(p,pre+'_panel_w'),l:inspectorValue(p,'panel_th'),h:inspectorValue(p,pre+'_panel_h')}}
  if(key==='lipo')return{x:inspectorValue(p,'battery_lipo_x'),y:inspectorValue(p,'battery_lipo_y'),z:inspectorValue(p,'battery_lipo_z'),w:inspectorValue(p,'battery_lipo_w'),l:inspectorValue(p,'battery_lipo_l'),h:inspectorValue(p,'battery_lipo_h')};
  return{x:inspectorValue(p,'lid_display_x'),y:inspectorValue(p,'lid_display_y'),z:H-inspectorValue(p,'lid_th'),w:inspectorValue(p,'lid_display_pocket_w'),l:inspectorValue(p,'lid_display_pocket_h'),h:inspectorValue(p,'lid_display_pocket_depth')}
}
function inspectorFieldsFor(key){return inspectorDefinitions[key]?.fields||[]}
function renderInspector(){
  try{
  const p=project(),def=inspectorDefinitions[inspectorSelected]||inspectorDefinitions.body; if(inspectorObject)inspectorObject.value=inspectorSelected;
  if(!inspectorFields||!inspectorReadout||!inspectorAlignButtons)throw new Error('Brak elementów interfejsu inspektora');
  inspectorFields.innerHTML=def.fields.map(([key,label,unit])=>`<label class="inspector-field"><span>${engEsc(label)} [${unit}]</span><input type="number" step="0.1" data-inspector-key="${key}" value="${inspectorValue(p,key)}"></label>`).join('');
  const g=inspectorGeometry(inspectorSelected,p),innerW=Math.max(0,inspectorValue(p,'case_w')-2*inspectorValue(p,'wall')),innerL=Math.max(0,inspectorValue(p,'case_l')-2*inspectorValue(p,'wall'));
  inspectorReadout.innerHTML=`<dl><dt>Element</dt><dd>${engEsc(def.label)}</dd><dt>Środek X/Y/Z</dt><dd>${g.x.toFixed(2)} / ${g.y.toFixed(2)} / ${g.z.toFixed(2)}</dd><dt>Gabaryt W/L/H</dt><dd>${g.w.toFixed(2)} / ${g.l.toFixed(2)} / ${g.h.toFixed(2)}</dd><dt>Wnętrze obudowy</dt><dd>${innerW.toFixed(2)} × ${innerL.toFixed(2)} mm</dd><dt>Odległość od środka</dt><dd>${Math.hypot(g.x,g.y).toFixed(2)} mm</dd></dl>`;
  // Kontrolki precyzyjne istnieją statycznie w HTML. Nie tworzymy ich ponownie,
  // dzięki czemu nie powstają zduplikowane identyfikatory inspectorStep/inspectorNudge.
  renderInspectorActions();
  const err=document.getElementById('inspectorError');if(err){err.hidden=true;err.textContent=''}
  }catch(error){
    console.error('Inspector render error',error);
    const err=document.getElementById('inspectorError');if(err){err.hidden=false;err.textContent='Błąd inspektora: '+(error?.message||error)}
    notify('Inspektor zgłosił błąd. Otwórz Procedury naprawcze.',true);
  }
}
function positionKeys(key){if(key==='pcb')return['pcb_board_x','pcb_board_y','pcb_board_z'];if(key==='front')return['front_panel_x',null,'front_panel_z'];if(key==='back')return['back_panel_x',null,'back_panel_z'];if(key==='lipo')return['battery_lipo_x','battery_lipo_y','battery_lipo_z'];if(key==='display')return['lid_display_x','lid_display_y',null];return[null,null,null]}
function renderInspectorActions(){
  const movable=!['body','lid'].includes(inspectorSelected), buttons=[];
  if(movable)buttons.push(['centerX','Wyśrodkuj X'],['centerY','Wyśrodkuj Y'],['centerXY','Wyśrodkuj X/Y']);
  if(['pcb','lipo'].includes(inspectorSelected))buttons.push(['fitInside','Dopasuj do wnętrza']);
  if(['front','back'].includes(inspectorSelected))buttons.push(['seatPanel','Panel = kieszeń'],['centerZ','Wyśrodkuj Z']);
  if(inspectorSelected==='display')buttons.push(['centerLid','Wyśrodkuj na LID']);
  inspectorAlignButtons.innerHTML=buttons.map(([a,b])=>`<button type="button" data-inspector-align="${a}">${b}</button>`).join('')||'<span class="hint">Dla BODY/LID edytuj bezpośrednio parametry gabarytowe.</span>';
  const nud=document.getElementById('inspectorNudge');if(!nud)return; const [kx,ky,kz]=positionKeys(inspectorSelected);
  nud.innerHTML=[[kx,-1,'X−'],[kx,1,'X+'],[ky,-1,'Y−'],[ky,1,'Y+'],[kz,-1,'Z−'],[kz,1,'Z+']].filter(x=>x[0]).map(([k,d,t])=>`<button type="button" data-inspector-nudge="${k}" data-inspector-dir="${d}">${t}</button>`).join('')||'<span class="hint">Ten element nie ma niezależnej pozycji.</span>';
}
function openInspector(key=inspectorSelected){inspectorSelected=key;openEngineering('inspector');renderInspector()}
inspectorObject?.addEventListener('change',()=>{inspectorSelected=inspectorObject.value;renderInspector()});
inspectorFields?.addEventListener('change',e=>{const key=e.target.dataset.inspectorKey;if(!key)return;inspectorCommit(p=>inspectorSetValue(p,key,e.target.value),`Zmieniono ${key}`)});
inspectorAlignButtons?.addEventListener('click',e=>{const a=e.target.dataset.inspectorAlign;if(!a)return;inspectorCommit(p=>{const [kx,ky,kz]=positionKeys(inspectorSelected);if(a==='centerX'&&kx)inspectorSetValue(p,kx,0);if(a==='centerY'&&ky)inspectorSetValue(p,ky,0);if(a==='centerXY'){if(kx)inspectorSetValue(p,kx,0);if(ky)inspectorSetValue(p,ky,0)}if(a==='centerZ'&&kz)inspectorSetValue(p,kz,inspectorValue(p,'case_h')/2);if(a==='centerLid'){inspectorSetValue(p,'lid_display_x',0);inspectorSetValue(p,'lid_display_y',0)}if(a==='seatPanel'){const pre=inspectorSelected==='front'?'front':'back';inspectorSetValue(p,pre+'_panel_x',inspectorValue(p,pre+'_pocket_x'));inspectorSetValue(p,pre+'_panel_z',inspectorValue(p,pre+'_pocket_z'))}if(a==='fitInside'){const margin=2,wall=inspectorValue(p,'wall'),maxW=Math.max(1,inspectorValue(p,'case_w')-2*wall-2*margin),maxL=Math.max(1,inspectorValue(p,'case_l')-2*wall-2*margin);if(inspectorSelected==='pcb'){inspectorSetValue(p,'pcb_board_w',Math.min(inspectorValue(p,'pcb_board_w'),maxW));inspectorSetValue(p,'pcb_board_l',Math.min(inspectorValue(p,'pcb_board_l'),maxL));inspectorSetValue(p,'pcb_board_x',0);inspectorSetValue(p,'pcb_board_y',0)}else{inspectorSetValue(p,'battery_lipo_w',Math.min(inspectorValue(p,'battery_lipo_w'),maxW));inspectorSetValue(p,'battery_lipo_l',Math.min(inspectorValue(p,'battery_lipo_l'),maxL));inspectorSetValue(p,'battery_lipo_x',0);inspectorSetValue(p,'battery_lipo_y',0)}}},`Wyrównano: ${a}`)});
document.addEventListener('click',e=>{const k=e.target.dataset.inspectorNudge;if(!k)return;const step=Math.max(.01,Number(document.getElementById('inspectorStep')?.value)||.5),dir=Number(e.target.dataset.inspectorDir)||1;inspectorCommit(p=>inspectorSetValue(p,k,inspectorValue(p,k)+step*dir),`Przesunięto ${k} o ${(step*dir).toFixed(2)} mm`)});
document.getElementById('inspectorFocusBtn')?.addEventListener('click',()=>{const map={body:'body',lid:'lid',pcb:'pcb',front:'panels',back:'panels',lipo:'lipo',display:'display'},target=map[inspectorSelected];sceneItems.forEach(([id,,, ,k])=>setLayer(id,k===target||(['front','back'].includes(inspectorSelected)&&k==='panels')));switchView('3d');updateLive(true);closeEngineering();setTimeout(()=>viewer.fit(),80);notify(`Wyizolowano: ${inspectorDefinitions[inspectorSelected].label}`)});
document.getElementById('inspectorFitBtn')?.addEventListener('click',()=>{closeEngineering();switchView('3d');setTimeout(()=>viewer.fit(),80)});
document.getElementById('inspectorCopyBtn')?.addEventListener('click',()=>{const p=project();inspectorClipboard={type:inspectorSelected,values:Object.fromEntries(inspectorFieldsFor(inspectorSelected).map(([k])=>[k,inspectorValue(p,k)]))};notify(`Skopiowano parametry: ${inspectorDefinitions[inspectorSelected].label}`)});
document.getElementById('inspectorPasteBtn')?.addEventListener('click',()=>{if(!inspectorClipboard){notify('Schowek inspektora jest pusty.',true);return}inspectorCommit(p=>{for(const [k,v] of Object.entries(inspectorClipboard.values))if(inspectorFieldsFor(inspectorSelected).some(([x])=>x===k))inspectorSetValue(p,k,v)},'Wklejono parametry elementu')});
document.getElementById('inspectorBtn')?.addEventListener('click',()=>openInspector());
window.addEventListener('keydown',e=>{if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='p'){e.preventDefault();openInspector()}},true);
menuDefinitions.project.unshift(['Inspektor właściwości','Ctrl+Shift+P',()=>openInspector()]);
// Rozszerzenie drzewa modelu: przycisk Fokus otwiera inspektor konkretnego elementu po Alt+klik.
sceneTree?.addEventListener('dblclick',e=>{const row=e.target.closest('.scene-row');if(!row)return;const found=sceneItems.find(([id])=>id===row.dataset.sceneId);if(!found)return;const key=found[4],map={body:'body',lid:'lid',pcb:'pcb',panels:'front',lipo:'lipo',display:'display'};openInspector(map[key]||'body')});


// -----------------------------------------------------------------------------
// PROTOTYPE 63 — PROCEDURY NAPRAWCZE I ODPORNY INSPEKTOR
// -----------------------------------------------------------------------------
const repairList=document.getElementById('repairList');
const repairSummary=document.getElementById('repairSummary');
const repairLog=document.getElementById('repairLog');
const inspectorError=document.getElementById('inspectorError');
function repairNum(p,k,d=0){const n=Number(p[k]);return Number.isFinite(n)?n:d}


const repairProcedureCatalog=[
  {id:'all_safe',level:'ok',title:'Wszystkie bezpieczne naprawy',detail:'Core wybiera i wykonuje wszystkie bezpieczne procedury bez modyfikowania PCB.'},
  {id:'dimensions',level:'info',title:'Wymiary obudowy',detail:'Ustaw bezpieczne minimalne gabaryty.'},
  {id:'wall',level:'info',title:'Grubość ścian',detail:'Ustaw minimum konstrukcyjne ścian.'},
  {id:'plates',level:'info',title:'Dno i dach',detail:'Ustaw minimum konstrukcyjne płyt.'},
  {id:'radius',level:'info',title:'Promień narożników',detail:'Ogranicz promień do prawidłowego zakresu.'},
  {id:'split',level:'info',title:'Linia podziału',detail:'Przenieś split pomiędzy dno i dach.'},
  {id:'lipo',level:'info',title:'LiPo',detail:'Dopasuj wnękę LiPo do wnętrza.'},
  {id:'normalize',level:'info',title:'Normalizacja projektu',detail:'Synchronizuj aliasy i wartości przez headless core.'}
];
function renderRepairProcedures(){
  if(!repairList)return;
  repairSummary.textContent='Procedury wykonuje wspólny Headless Project Command API';
  repairList.innerHTML=repairProcedureCatalog.map(x=>`<div class="repair-card ${x.level}"><div><h4>${engEsc(x.title)}</h4><p>${engEsc(x.detail)}</p></div><button type="button" data-repair-id="${x.id}">${x.id==='all_safe'?'Napraw wszystko':'Uruchom'}</button></div>`).join('');
}


async function commitRepair(ids,label){
  const requested=Array.isArray(ids)&&ids.length===1?ids[0]:'all_safe';
  const repairId=requested==='all_safe'?requested:(requested||'normalize');
  try{
    const result=await sendProjectCommand('repair.apply',{repair_id:repairId,options:{source:'web-ui'}});
    if(repairLog)repairLog.textContent=`${new Date().toLocaleTimeString('pl-PL')} — ${label}`;
    notify(label);
    return result;
  }catch(error){notify(error.message,true);throw error}
}
repairList?.addEventListener('click',e=>{const id=e.target.dataset.repairId;if(id)commitRepair([id],`Procedura naprawcza: ${id}`)});
document.getElementById('repairAllBtn')?.addEventListener('click',()=>commitRepair(['all_safe'],'Wykonano wszystkie bezpieczne naprawy'));
document.getElementById('repairInspectorBtn')?.addEventListener('click',()=>{const ids=[];if(inspectorSelected==='pcb'){if(repairLog)repairLog.textContent=`${new Date().toLocaleTimeString('pl-PL')} — PCB jest chronione. Procedura nie została uruchomiona.`;notify('PCB jest chronione — procedury naprawcze go nie zmieniają.',true);return}if(['front','back'].includes(inspectorSelected))ids.push('panel_'+inspectorSelected);else if(inspectorSelected==='lipo')ids.push('lipo');else if(inspectorSelected==='body'||inspectorSelected==='lid')ids.push('dimensions','wall','plates','radius','split');else ids.push('normalize');commitRepair(ids,`Naprawiono element: ${inspectorDefinitions[inspectorSelected]?.label||inspectorSelected}`)});
document.getElementById('repairUndoBtn')?.addEventListener('click',()=>undoEdit());
document.getElementById('repairResetInspectorBtn')?.addEventListener('click',()=>{inspectorSelected='body';if(inspectorObject)inspectorObject.value='body';renderInspector();if(inspectorError){inspectorError.hidden=true;inspectorError.textContent=''}notify('Inspektor został zresetowany')});
const oldOpenEngineering=openEngineering;openEngineering=function(tab='scene'){oldOpenEngineering(tab);if(tab==='repairs')renderRepairProcedures()};
menuDefinitions.tools.unshift(['Procedury naprawcze','Ctrl+Shift+R',()=>openEngineering('repairs')]);
window.addEventListener('keydown',e=>{if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='r'){e.preventDefault();openEngineering('repairs')}},true);
window.addEventListener('error',e=>{if(inspectorError&&!engineeringCenter.hidden){inspectorError.hidden=false;inspectorError.textContent='Błąd interfejsu: '+(e.message||'nieznany')}});
renderRepairProcedures();


// ===== PROTOTYPE 64: naprawa pustych zakładek Obudowa/Eksport =====
// Górne pozycje menu przełączają właściwy obszar roboczy zamiast przewijać ukrytą sekcję.
document.querySelectorAll('[data-menu-action]').forEach(btn=>btn.addEventListener('click',()=>{
  const a=btn.dataset.menuAction;
  if(a==='project')applyWorkspace('case');
  else if(a==='view')applyWorkspace('preview');
  else if(a==='export')applyWorkspace('export');
},true));
// Po odtworzeniu strony przez przeglądarkę wymuszamy spójny, widoczny obszar.
window.addEventListener('pageshow',()=>setTimeout(()=>applyWorkspace(activeWorkspace||'all'),160));
applyWorkspace('all');


// ===== PROTOTYPE 67A/67B: centralny model danych, CRUD i operacje zbiorcze otworów =====
const holesEditor=document.getElementById('holesEditor'),holeDialog=document.getElementById('holeDialog');
const holeSearch=document.getElementById('holeSearch'),holesCount=document.getElementById('holesCount');
let editingHoleIndex=-1,selectedHoleId='',editingHoleId='',pendingHolePresetExtras={};
function createHoleId(){return 'hole_'+Date.now().toString(36)+'_'+Math.random().toString(36).slice(2,8)}

function projectHoles(source){return Array.isArray(source)?structuredClone(source):[]}
function holeLabel(h,i){
  const wall=String(h.wall||'brak'),type=String(h.type||'rect'),active=isHoleEnabled(h);
  const a=(wall==='lid'||wall==='bottom')?`X ${Number(h.x||0)} / Y ${Number(h.y||0)}`:`X ${Number(h.x||h.y||0)} / Z ${Number(h.z||0)}`;
  const w=Number(h.w||Number(h.radius||0)*2||0),hh=Number(h.h||w),sel=h.id===selectedHoleId;
  return `<div class="hole-row ${sel?'selected':''} ${active?'':'disabled'}" data-hole-index="${i}" data-hole-id="${engEsc(h.id)}"><span class="hole-shape ${engEsc(type)}"></span><div><strong>${engEsc(h.name)}</strong><div class="hole-id">${engEsc(h.id)}</div></div><span>${engEsc(wall)}</span><span>${engEsc(type)}</span><span>${engEsc(a)}</span><span>${w} × ${hh} mm</span><div class="hole-row-actions"><button type="button" data-hole-action="toggle" title="Włącz/wyłącz">${active?'Wyłącz':'Włącz'}</button><button type="button" data-hole-action="duplicate" title="Duplikuj">Kopia</button><button type="button" data-hole-action="edit" title="Edytuj">Edytuj</button></div></div>`;
}
function renderHolesEditor(){
  if(!holesEditor)return;
  const hs=projectHoles(loadedProject?.holes),q=(holeSearch?.value||'').trim().toLowerCase();
  const visible=hs.map((h,i)=>({h,i})).filter(({h})=>!q||`${h.name||''} ${h.wall||''} ${h.type||''} ${h.id||''}`.toLowerCase().includes(q));
  holesEditor.innerHTML=visible.length?visible.map(({h,i})=>holeLabel(h,i)).join(''):'<div class="center-empty">Brak pasujących otworów.</div>';
  if(holesCount)holesCount.textContent=`${hs.length} otworów · ${hs.filter(isHoleEnabled).length} aktywnych`;
}

function openHoleDialog(index=-1){
  placementGuideState=null;showPlacementStatus(null);editingHoleIndex=index;pendingHolePresetExtras={};const hs=projectHoles(loadedProject?.holes);
  const h=index>=0?structuredClone(hs[index]||{}):{id:createHoleId(),enabled:true,locked:false,wall:'panel_front',type:'circle',feature_mode:'cut',feature_depth:1,x:0,y:0,z:10,w:8,h:8,radius:0,name:`Otwór ${hs.length+1}`};
  selectedHoleId=String(h.id||'');editingHoleId=index>=0?String(h.id||''):'';
  document.getElementById('holeFeatureMode').value=h.feature_mode||'cut';document.getElementById('holeFeatureDepth').value=h.feature_depth??h.depth??1;document.getElementById('holeLocked').checked=!!h.locked;const presetSelect=document.getElementById('holePreset');if(presetSelect)presetSelect.value='';document.getElementById('holeDialogTitle').textContent=index>=0?'Edytuj otwór':'Dodaj otwór';document.getElementById('holeName').value=h.name||`Otwór ${hs.length+1}`;document.getElementById('holeEnabled').checked=isHoleEnabled(h);document.getElementById('holeWall').value=h.wall||'panel_front';const typeSelect=document.getElementById('holeType');if(h.type&&![...typeSelect.options].some(o=>o.value===h.type))typeSelect.add(new Option(h.type,h.type));typeSelect.value=h.type||'circle';document.getElementById('holeX').value=Number(h.x||0);document.getElementById('holeY').value=Number(h.y||0);document.getElementById('holeZ').value=Number(h.z||0);document.getElementById('holeW').value=Number(h.w||8);document.getElementById('holeH').value=Number(h.h||h.w||8);document.getElementById('holeRadius').value=Number(h.radius||0);document.getElementById('deleteHoleBtn').hidden=index<0;holeDialog.hidden=false;holeDialog.setAttribute('aria-hidden','false');document.body.classList.add('modal-open');renderHolesEditor();if(!fastPresetItems.length)loadFastPresetCatalog().catch(()=>{});else previewFastPreset();
}
let fastPresetItems=[];
async function loadFastPresetCatalog(){
  const select=document.getElementById('fastPresetSelect');if(!select)return [];
  try{
    const data=await api('/api/core',{operation:'fast_preset_catalog',project:authoritativeProjectSnapshot()});
    fastPresetItems=Array.isArray(data?.catalog?.items)?data.catalog.items:[];
    const current=select.value;select.innerHTML='';
    for(const row of fastPresetItems){const prefix=row.user?'★ ':row.compound?'◆ ':'○ ';const option=new Option(`${prefix}${row.name}`,row.key);select.add(option)}
    if([...select.options].some(o=>o.value===current))select.value=current;
    previewFastPreset();return fastPresetItems;
  }catch(error){const preview=document.getElementById('fastPresetPreview');if(preview)preview.textContent='Błąd katalogu: '+error.message;throw error}
}
function previewFastPreset(){
  const select=document.getElementById('fastPresetSelect'),preview=document.getElementById('fastPresetPreview'),snap=document.getElementById('fastPresetSnap');
  const row=fastPresetItems.find(item=>item.key===select?.value)||fastPresetItems[0]||null;if(!row){if(preview)preview.textContent='Brak dostępnych presetów.';return null}
  if(select&&select.value!==row.key)select.value=row.key;if(snap&&row.default_snap)snap.value=row.default_snap;
  const walls=(row.recommended_walls||[]).map(String).join(', ')||'dowolna';
  if(preview)preview.textContent=`${row.w} × ${row.h} mm · ${row.category||'Preset'}${row.compound?' · compound':''} · ściany: ${walls} · snap: ${row.default_snap||'center'}`;
  return row;
}
async function applyFastPreset(){
  const row=previewFastPreset();if(!row)return notify('Wybierz szybki preset.',true);
  const wall=document.getElementById('holeWall').value,placement_intent=document.getElementById('fastPresetSnap').value||row.default_snap||'center';
  if(Array.isArray(row.recommended_walls)&&row.recommended_walls.length&&!row.recommended_walls.includes(wall))notify(`Uwaga: ${row.name} zwykle używa ścian ${row.recommended_walls.join(', ')}.`);
  try{
    const result=await sendProjectCommand('preset.fast_apply',{key:row.key,wall,placement_intent,margin:1.2});
    closeHoleDialog();notify(`Dodano preset: ${row.name}`);return result;
  }catch(error){notify(error.message,true);throw error}
}

function holePlacementDraft(){
  return {
    id:editingHoleId||selectedHoleId||'draft',
    wall:document.getElementById('holeWall').value,
    type:document.getElementById('holeType').value,
    x:CaseLabIntegrity.number(document.getElementById('holeX').value,'holeX'),
    y:CaseLabIntegrity.number(document.getElementById('holeY').value,'holeY'),
    z:CaseLabIntegrity.number(document.getElementById('holeZ').value,'holeZ'),
    w:CaseLabIntegrity.number(document.getElementById('holeW').value,'holeW'),
    h:CaseLabIntegrity.number(document.getElementById('holeH').value,'holeH'),
    radius:CaseLabIntegrity.number(document.getElementById('holeRadius').value,'holeRadius')
  };
}
function showPlacementStatus(suggestion){
  const bar=document.getElementById('smartPlacementBar'),status=document.getElementById('smartPlacementStatus');if(!bar||!status)return;
  const collisions=suggestion?.collisions||[];bar.classList.toggle('collision',collisions.length>0);bar.classList.toggle('ok',!!suggestion&&!collisions.length);
  status.textContent=collisions.length?collisions.map(row=>row.message||row.kind).join(' · '):(suggestion?`Snap ${suggestion.intent}: pozycja bez kolizji.`:'Core wylicza pozycję; UI wysyła tylko intencję.');
}
async function requestPlacementSuggestions(intent='center'){
  const draft=holePlacementDraft(),snapshot=authoritativeProjectSnapshot();
  const result=await api('/api/core',{operation:'placement_suggest',project:snapshot,target:{collection:'holes',item:draft},intents:[intent],margin:1.2});
  const suggestion=(result.suggestions||[])[0]||null;placementGuideState=suggestion;showPlacementStatus(suggestion);draw();return suggestion;
}
function applyPlacementDraftChanges(changes){
  for(const axis of ['x','y','z']){if(!(axis in (changes||{})))continue;const el=document.getElementById(`hole${axis.toUpperCase()}`);if(el)el.value=String(Math.round(Number(changes[axis])*1000)/1000)}
}
async function applyPlacementIntent(intent){
  if(editingHoleIndex<0||!editingHoleId){const suggestion=await requestPlacementSuggestions(intent);if(suggestion)applyPlacementDraftChanges(suggestion.changes);return suggestion}
  try{
    const result=await sendProjectCommand('placement.apply',{collection:'holes',selector:{id:editingHoleId},intent,margin:1.2});
    const item=(result.snapshot.holes||[]).find(h=>String(h.id||'')===String(editingHoleId));if(item)applyPlacementDraftChanges(item);
    const suggestion=await requestPlacementSuggestions(intent);notify('Smart Placement: pozycja zapisana przez Core.');return result
  }catch(error){showPlacementStatus({intent,collisions:[{message:error.message}]});throw error}
}
function closeHoleDialog(){placementGuideState=null;showPlacementStatus(null);draw();holeDialog.hidden=true;holeDialog.setAttribute('aria-hidden','true');document.body.classList.remove('modal-open')}
async function saveHole(){
  const hs=projectHoles(project().holes);
  if(editingHoleIndex>=0){editingHoleIndex=CaseLabIntegrity.target(hs,editingHoleId);if(editingHoleIndex<0)return notify('Edytowany otwór został usunięty. Otwórz formularz ponownie.',true)}
  const base=editingHoleIndex>=0?hs[editingHoleIndex]:{},type=document.getElementById('holeType').value;
  const item=Object.assign({},base,pendingHolePresetExtras,{locked:document.getElementById('holeLocked').checked,feature_mode:document.getElementById('holeFeatureMode').value,feature_depth:CaseLabIntegrity.number(document.getElementById('holeFeatureDepth').value,'Głębokość otworu',true),id:base.id||selectedHoleId||createHoleId(),name:document.getElementById('holeName').value.trim()||`Otwór ${hs.length+1}`,enabled:document.getElementById('holeEnabled').checked,wall:document.getElementById('holeWall').value,type,x:CaseLabIntegrity.number(document.getElementById('holeX').value,'holeX'),y:CaseLabIntegrity.number(document.getElementById('holeY').value,'holeY'),z:CaseLabIntegrity.number(document.getElementById('holeZ').value,'holeZ'),w:CaseLabIntegrity.number(document.getElementById('holeW').value,'holeW'),h:CaseLabIntegrity.number(document.getElementById('holeH').value,'holeH'),radius:CaseLabIntegrity.number(document.getElementById('holeRadius').value,'holeRadius')});
  const command=editingHoleIndex>=0?'hole.update':'hole.add';
  const payload=editingHoleIndex>=0?{selector:{id:base.id},changes:item}:{item};
  try{await sendProjectCommand(command,payload);selectedHoleId=item.id;closeHoleDialog();notify(editingHoleIndex>=0?'Otwór zaktualizowany':'Otwór dodany')}
  catch(error){notify(error.message,true);throw error}
}
async function deleteHole(){
  const hs=projectHoles(project().holes);if(editingHoleIndex<0)return;editingHoleIndex=CaseLabIntegrity.target(hs,editingHoleId);if(editingHoleIndex<0)return notify('Brak edytowanego otworu.',true);const removed=hs[editingHoleIndex];
  try{await sendProjectCommand('hole.delete',{selector:{id:removed.id}});selectedHoleId='';closeHoleDialog();notify(`Usunięto: ${removed?.name||'otwór'}`)}catch(error){notify(error.message,true);throw error}
}
async function duplicateHole(index){
  const hs=projectHoles(project().holes),src=hs[index];if(!src)return;const oldIds=new Set(hs.map(h=>h.id));
  try{const result=await sendProjectCommand('hole.duplicate',{selector:{id:src.id},offset:{x:2,y:2,z:0}});const added=(result.snapshot.holes||[]).find(h=>!oldIds.has(h.id));selectedHoleId=added?.id||src.id;notify('Utworzono kopię otworu');return result}catch(error){notify(error.message,true);throw error}
}
async function toggleHole(index){
  const hs=projectHoles(project().holes),src=hs[index];if(!src)return;selectedHoleId=src.id;
  try{const result=await sendProjectCommand('hole.update',{selector:{id:src.id},changes:{enabled:!isHoleEnabled(src)}});notify(!isHoleEnabled(src)?'Włączono otwór':'Wyłączono otwór');return result}catch(error){notify(error.message,true);throw error}
}
function selectedHoleIndex(){const hs=projectHoles(project().holes);return hs.findIndex(h=>h.id===selectedHoleId)}
function requireSelectedHole(){const i=selectedHoleIndex();if(i<0){notify('Najpierw zaznacz otwór.',true);return -1}return i}
function oppositePanelWall(wall){const map={panel_front:'panel_back',front:'back',panel_back:'panel_front',back:'front'};return map[String(wall||'')]||''}
async function copyHoleToOppositePanel(){
  const i=requireSelectedHole();if(i<0)return;const hs=projectHoles(project().holes),src=hs[i],target=oppositePanelWall(src.wall);if(!target)return notify('Kopiowanie FRONT ↔ BACK jest dostępne tylko dla otworów panelowych.',true);const oldIds=new Set(hs.map(h=>h.id));
  try{const duplicated=await sendProjectCommand('hole.duplicate',{selector:{id:src.id},offset:{}});const copy=(duplicated.snapshot.holes||[]).find(h=>!oldIds.has(h.id));if(!copy)throw new Error('Nie znaleziono skopiowanego otworu.');const result=await sendProjectCommand('hole.update',{selector:{id:copy.id},changes:{wall:target,name:`${src.name||'Otwór'} — ${target.includes('back')?'BACK':'FRONT'}`}});selectedHoleId=copy.id;notify(`Skopiowano otwór na ${target.includes('back')?'BACK':'FRONT'}`);return result}catch(error){notify(error.message,true);throw error}
}
async function mirrorSelectedHole(axis){
  const i=requireSelectedHole();if(i<0)return;const hs=projectHoles(project().holes),src=hs[i],oldIds=new Set(hs.map(h=>h.id));const actualAxis=axis==='x'?'x':(['lid','bottom'].includes(normalizedWallName(src.wall))?'y':'z');
  try{const result=await sendProjectCommand('hole.mirror',{selector:{id:src.id},axis:actualAxis,make_copy:true});const copy=(result.snapshot.holes||[]).find(h=>!oldIds.has(h.id));selectedHoleId=copy?.id||src.id;notify(`Utworzono lustrzaną kopię ${axis.toUpperCase()}`);return result}catch(error){notify(error.message,true);throw error}
}
const holePresets={
  m3:{name:'Śruba M3',type:'circle',w:3.4,h:3.4,radius:1.7},
  m3_mount:{name:'M3 montażowy',type:'circle',w:3.4,h:3.4,radius:1.7,countersink_enabled:true,countersink_d:6.5,countersink_depth:1.8},
  m4:{name:'Śruba M4',type:'circle',w:4.5,h:4.5,radius:2.25},
  led3:{name:'LED 3 mm',type:'circle',w:3.2,h:3.2,radius:1.6},
  led5:{name:'LED 5 mm',type:'circle',w:5.2,h:5.2,radius:2.6},
  button12:{name:'Przycisk 12 mm',type:'circle',w:12.2,h:12.2,radius:6.1},
  usb_c:{name:'USB-C',type:'rounded_rect',w:10,h:4,radius:2},
  usb_a:{name:'USB-A',type:'rounded_rect',w:14,h:7,radius:1.2},
  dc5521:{name:'Gniazdo DC 5.5/2.1',type:'circle',w:8.2,h:8.2,radius:4.1},
  db9:{name:'DB9',type:'db9',w:31,h:13,radius:1.5},
  vent_slot:{name:'Szczelina wentylacyjna',type:'rounded_rect',w:20,h:2,radius:1},
  keyhole_small:{name:'Keyhole pionowy mały',type:'keyhole',w:5,h:10,radius:2.5},
  keyhole_large:{name:'Keyhole pionowy duży',type:'keyhole',w:7,h:14,radius:3.5},
  mount_ears_40_m3:{name:'Uszy montażowe poziome 40 mm M3',compound:'ears',spacing:40,earW:14,earH:20,holeD:3.4,depth:3,vertical:false},
  mount_ears_60_m4:{name:'Uszy montażowe poziome 60 mm M4',compound:'ears',spacing:60,earW:16,earH:24,holeD:4.5,depth:3.5,vertical:false},
  mount_ears_vertical_40_m3:{name:'Uszy montażowe pionowe 40 mm M3',compound:'ears',spacing:40,earW:20,earH:14,holeD:3.4,depth:3,vertical:true},
  mount_pads_40x30_m3:{name:'4 narożne podkładki 40 x 30 M3',compound:'pads',spanX:40,spanY:30,padD:10,holeD:3.4,depth:3},
  mount_pads_60x40_m4:{name:'4 narożne podkładki 60 x 40 M4',compound:'pads',spanX:60,spanY:40,padD:12,holeD:4.5,depth:3.5}
};
function compoundHoleChildren(preset,cx,cy,cz,wall){
  const out=[],group=`compound_${Date.now()}_${Math.random().toString(16).slice(2)}`,base={wall,enabled:true,locked:false,group_id:group,group_name:preset.name};
  const add=(name,role,type,x,y,z,w,h,radius,feature_mode,depth)=>out.push({...base,id:createHoleId(),name,group_role:role,type,x:cx+x,y:cy+y,z:cz+z,w,h,radius,feature_mode,feature_depth:depth});
  if(preset.compound==='ears')for(const [tag,sgn] of [['A',-1],['B',1]]){const dx=preset.vertical?0:sgn*preset.spacing/2,dy=preset.vertical?sgn*preset.spacing/2:0,dz=preset.vertical?sgn*preset.spacing/2:0;add(`${preset.name} — ucho ${tag}`,`mount_ear_${tag.toLowerCase()}`,'rounded_rect',dx,dy,dz,preset.earW,preset.earH,Math.min(preset.earW,preset.earH)*.28,'raised',preset.depth);add(`${preset.name} — otwór ${tag}`,`mount_hole_${tag.toLowerCase()}`,'circle',dx,dy,dz,preset.holeD,preset.holeD,0,'cut',preset.depth+3)}
  else if(preset.compound==='pads')for(const [tag,sx,sy] of [['TL',-1,1],['TR',1,1],['BL',-1,-1],['BR',1,-1]]){const dx=sx*preset.spanX/2,dy=sy*preset.spanY/2,dz=sy*preset.spanY/2;add(`${preset.name} — podkładka ${tag}`,`mount_pad_${tag.toLowerCase()}`,'circle',dx,dy,dz,preset.padD,preset.padD,0,'raised',preset.depth);add(`${preset.name} — otwór ${tag}`,`mount_pad_hole_${tag.toLowerCase()}`,'circle',dx,dy,dz,preset.holeD,preset.holeD,0,'cut',preset.depth+3)}
  return out;
}
async function applySelectedHolePreset(){
  const key=document.getElementById('holePreset')?.value,preset=holePresets[key];if(!preset)return notify('Wybierz preset otworu.',true);
  if(preset.compound){const wall=document.getElementById('holeWall').value,cx=CaseLabIntegrity.number(document.getElementById('holeX').value,'holeX'),cy=CaseLabIntegrity.number(document.getElementById('holeY').value,'holeY'),cz=CaseLabIntegrity.number(document.getElementById('holeZ').value,'holeZ'),children=compoundHoleChildren(preset,cx,cy,cz,wall);try{let result=null;for(const child of children)result=await sendProjectCommand('hole.add',{item:child});selectedHoleId=children.find(h=>String(h.feature_mode).toLowerCase()==='cut')?.id||children[0]?.id||'';closeHoleDialog();notify(`Dodano ${children.length} elementów: ${preset.name}`);return result}catch(error){notify(error.message,true);throw error}}
  document.getElementById('holeName').value=preset.name;document.getElementById('holeType').value=preset.type;document.getElementById('holeW').value=preset.w;document.getElementById('holeH').value=preset.h;document.getElementById('holeRadius').value=preset.radius;pendingHolePresetExtras={};if(preset.countersink_enabled)pendingHolePresetExtras={countersink_enabled:true,countersink_d:preset.countersink_d,countersink_depth:preset.countersink_depth};notify(`Zastosowano preset: ${preset.name}`);
}
const holeSeriesDialog=document.getElementById('holeSeriesDialog');
function openHoleSeriesDialog(){if(requireSelectedHole()<0)return;holeSeriesDialog.hidden=false;holeSeriesDialog.setAttribute('aria-hidden','false');document.body.classList.add('modal-open')}
function closeHoleSeriesDialog(){holeSeriesDialog.hidden=true;holeSeriesDialog.setAttribute('aria-hidden','true');if(holeDialog?.hidden)document.body.classList.remove('modal-open')}
async function createHoleSeries(){
  const i=requireSelectedHole();if(i<0)return;const count=Math.max(1,Math.min(100,Math.trunc(Number(document.getElementById('holeSeriesCount').value||0)))),dx=Number(document.getElementById('holeSeriesDX').value||0),dy=Number(document.getElementById('holeSeriesDY').value||0),dz=Number(document.getElementById('holeSeriesDZ').value||0),numbered=document.getElementById('holeSeriesIncludeNumber').checked;const hs=projectHoles(project().holes),src=hs[i],oldIds=new Set(hs.map(h=>h.id));
  try{let result;if(count===1)result=await sendProjectCommand('hole.duplicate',{selector:{id:src.id},offset:{x:dx,y:dy,z:dz}});else result=await sendProjectCommand('hole.series',{selector:{id:src.id},count,step:{x:dx,y:dy,z:dz}});let added=(result.snapshot.holes||[]).filter(h=>!oldIds.has(h.id));if(numbered){for(let n=0;n<added.length;n++)result=await sendProjectCommand('hole.update',{selector:{id:added[n].id},changes:{name:`${src.name||'Otwór'} ${n+2}`}});added=(result.snapshot.holes||[]).filter(h=>!oldIds.has(h.id))}selectedHoleId=added[added.length-1]?.id||src.id;closeHoleSeriesDialog();notify(`Dodano ${added.length} otworów serii`);return result}catch(error){notify(error.message,true);throw error}
}
document.getElementById('addHoleBtn')?.addEventListener('click',()=>openHoleDialog(-1));document.getElementById('refreshHolesBtn')?.addEventListener('click',renderHolesEditor);document.getElementById('duplicateSelectedHoleBtn')?.addEventListener('click',()=>{const hs=projectHoles(project().holes),i=hs.findIndex(h=>h.id===selectedHoleId);if(i<0)return notify('Najpierw zaznacz otwór.',true);duplicateHole(i)});holeSearch?.addEventListener('input',renderHolesEditor);document.getElementById('copyOppositeHoleBtn')?.addEventListener('click',copyHoleToOppositePanel);document.getElementById('mirrorHoleXBtn')?.addEventListener('click',()=>mirrorSelectedHole('x'));document.getElementById('mirrorHoleYBtn')?.addEventListener('click',()=>mirrorSelectedHole('y'));document.getElementById('holeSeriesBtn')?.addEventListener('click',openHoleSeriesDialog);document.getElementById('applyHolePresetBtn')?.addEventListener('click',applySelectedHolePreset);document.querySelectorAll('[data-snap-intent]').forEach(button=>button.addEventListener('click',()=>applyPlacementIntent(button.dataset.snapIntent).catch(error=>notify(error.message,true))));
document.getElementById('fastPresetSelect')?.addEventListener('change',previewFastPreset);
document.getElementById('applyFastPresetBtn')?.addEventListener('click',()=>applyFastPreset().catch(()=>{}));document.getElementById('closeHoleSeriesDialog')?.addEventListener('click',closeHoleSeriesDialog);document.getElementById('cancelHoleSeriesBtn')?.addEventListener('click',closeHoleSeriesDialog);document.getElementById('createHoleSeriesBtn')?.addEventListener('click',createHoleSeries);holeSeriesDialog?.addEventListener('click',e=>{if(e.target===holeSeriesDialog)closeHoleSeriesDialog()});
holesEditor?.addEventListener('click',e=>{const row=e.target.closest('[data-hole-index]');if(!row)return;const i=Number(row.dataset.holeIndex),action=e.target.closest('[data-hole-action]')?.dataset.holeAction;selectedHoleId=row.dataset.holeId||'';if(action==='duplicate')duplicateHole(i);else if(action==='toggle')toggleHole(i);else if(action==='edit')openHoleDialog(i);else renderHolesEditor()});holesEditor?.addEventListener('dblclick',e=>{const row=e.target.closest('[data-hole-index]');if(row)openHoleDialog(Number(row.dataset.holeIndex))});document.getElementById('closeHoleDialog')?.addEventListener('click',closeHoleDialog);document.getElementById('cancelHoleBtn')?.addEventListener('click',closeHoleDialog);document.getElementById('saveHoleBtn')?.addEventListener('click',saveHole);document.getElementById('deleteHoleBtn')?.addEventListener('click',deleteHole);holeDialog?.addEventListener('click',e=>{if(e.target===holeDialog)closeHoleDialog()});
const applyP67A=apply;apply=function(source){const p=CaseLabIntegrity.project(source);applyP67A(p);const hs=projectHoles(p.holes);if(selectedHoleId&&!hs.some(h=>h.id===selectedHoleId))selectedHoleId='';renderHolesEditor()};
menuDefinitions.project.splice(1,0,['Edytor paneli','',()=>applyWorkspace('panels')],['Konstrukcja BODY/LID','',()=>applyWorkspace('construction')],['LID i LiPo','',()=>applyWorkspace('lidparts')]);menuDefinitions.tools.splice(1,0,['Dodaj otwór','Ctrl+Shift+H',()=>{applyWorkspace('panels');openHoleDialog(-1)}]);window.addEventListener('keydown',e=>{if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='h'){e.preventDefault();applyWorkspace('panels');openHoleDialog(-1)}if(e.key==='Escape'&&!holeSeriesDialog?.hidden)closeHoleSeriesDialog();else if(e.key==='Escape'&&!holeDialog?.hidden)closeHoleDialog()},true);renderHolesEditor();


// ===== PROTOTYPE 67C: centralny model danych napisów i biblioteka etykiet =====
const textsEditor=document.getElementById('textsEditor'),textDialog=document.getElementById('textDialog'),textSearch=document.getElementById('textSearch');
let selectedTextId='',editingTextIndex=-1,editingTextId='';
function createTextId(){return 'txt_'+Date.now().toString(36)+'_'+Math.random().toString(36).slice(2,8)}

function projectTextItems(source){return Array.isArray(source)?structuredClone(source):[]}
function textAliasKey(t){
  const item=t&&typeof t==='object'?t:{};const explicit=String(item.id||item._core_id||'').trim();if(explicit)return 'id:'+explicit;
  return 'legacy:'+JSON.stringify([item.text??item.label??item.value??'',item.name??'',item.wall??item.side??item.target??item.surface??'',item.mode??item.text_mode??item.type??'',item.x??item.pos_x??0,item.y??item.pos_y??0,item.z??item.pos_z??0,item.size??item.font_size??item.height??0,item.depth??0,item.rotate??item.rotation??item.angle??0,item.font??'',item.align??'']);
}
function mergedTextSources(p){
  const out=[],positions=new Map();
  for(const key of ['texts','text_items'])for(const raw of (Array.isArray(p?.[key])?p[key]:[])){
    if(!raw||typeof raw!=='object'||Array.isArray(raw))continue;const item=structuredClone(raw),identity=textAliasKey(item);
    if(positions.has(identity)){const i=positions.get(identity);out[i]={...out[i],...item}}else{positions.set(identity,out.length);out.push(item)}
  }
  return out;
}
function projectTexts(p=project()){return projectTextItems(mergedTextSources(p))}
function textWallLabel(w){return ({panel_front:'FRONT',front:'FRONT',panel_back:'BACK',back:'BACK',lid:'LID',bottom:'BOTTOM',left:'LEFT',right:'RIGHT'})[w]||engEsc(String(w||'—').toUpperCase())}
function renderTextsEditor(){
  if(!textsEditor)return;const ts=projectTexts(),q=normalizeText(textSearch?.value.trim());let visible=0;
  textsEditor.innerHTML=ts.map((t,i)=>{const hay=normalizeText(`${t.name} ${t.text} ${t.wall} ${t.mode} ${t.font} ${t.id}`);if(q&&!hay.includes(q))return '';visible++;const selected=t.id===selectedTextId;
    return `<div class="text-row ${selected?'selected':''} ${t.enabled?'':'disabled'}" data-text-index="${i}" data-text-id="${engEsc(t.id)}"><span class="text-glyph">T</span><div><strong>${engEsc(t.name)}</strong><br><span class="text-preview">${engEsc(t.text)}</span><br><small class="text-id">${engEsc(t.id)}</small></div><span>${textWallLabel(t.wall)}</span><span>${t.mode==='raised'?'wypukły':'wklęsły'}</span><span>X ${Number(t.x).toFixed(1)} · ${['panel_front','panel_back','front','back','left','right'].includes(t.wall)?'Z '+Number(t.z).toFixed(1):'Y '+Number(t.y).toFixed(1)}</span><span>${Number(t.size).toFixed(1)} mm</span><div class="text-row-actions"><button data-text-action="toggle">${t.enabled?'Wyłącz':'Włącz'}</button><button data-text-action="duplicate">Kopia</button><button data-text-action="edit">Edytuj</button></div></div>`}).join('')||'<div class="text-empty">Brak napisów spełniających kryteria.</div>';
  const c=document.getElementById('textsCount');if(c)c.textContent=q?`${visible} z ${ts.length} napisów`:`${ts.length} napisów`;
}

function openTextDialog(index=-1){
  editingTextIndex=index;const ts=projectTexts(),t=index>=0?structuredClone(ts[index]||{}):{id:createTextId(),text:'NOWY NAPIS',name:`Napis ${ts.length+1}`,wall:'lid',mode:'engraved',x:0,y:0,z:10,size:5,depth:.5,rotate:0,spacing:1,font:'Liberation Sans',align:'center',enabled:true,locked:false};selectedTextId=t.id;editingTextId=index>=0?t.id:'';
  document.getElementById('textDialogTitle').textContent=index>=0?'Edytuj napis':'Dodaj napis';document.getElementById('textName').value=t.name||t.text||'';document.getElementById('textValue').value=t.text||'';document.getElementById('textEnabled').checked=isHoleEnabled(t);document.getElementById('textLocked').checked=!!t.locked;document.getElementById('textWall').value=t.wall||'lid';document.getElementById('textMode').value=t.mode||'engraved';document.getElementById('textX').value=Number(t.x||0);document.getElementById('textY').value=Number(t.y||0);document.getElementById('textZ').value=Number(t.z||0);document.getElementById('textSize').value=Number(t.size||5);document.getElementById('textDepth').value=Number(t.depth??.5);document.getElementById('textRotate').value=Number(t.rotate||0);document.getElementById('textFont').value=t.font||'Liberation Sans';document.getElementById('textAlign').value=t.align||'center';document.getElementById('deleteTextBtn').hidden=index<0;textDialog.hidden=false;textDialog.setAttribute('aria-hidden','false');document.body.classList.add('modal-open');renderTextsEditor();
}
function closeTextDialog(){textDialog.hidden=true;textDialog.setAttribute('aria-hidden','true');document.body.classList.remove('modal-open')}
async function saveText(){
  const ts=projectTexts();if(editingTextIndex>=0){editingTextIndex=CaseLabIntegrity.target(ts,editingTextId);if(editingTextIndex<0)return notify('Edytowany napis został usunięty. Otwórz formularz ponownie.',true)}const base=editingTextIndex>=0?ts[editingTextIndex]:{};const item={...base,id:base.id||selectedTextId||createTextId(),name:document.getElementById('textName').value.trim()||document.getElementById('textValue').value.trim()||`Napis ${ts.length+1}`,text:document.getElementById('textValue').value,enabled:document.getElementById('textEnabled').checked,locked:document.getElementById('textLocked').checked,wall:document.getElementById('textWall').value,mode:document.getElementById('textMode').value,x:CaseLabIntegrity.number(document.getElementById('textX').value,'textX'),y:CaseLabIntegrity.number(document.getElementById('textY').value,'textY'),z:CaseLabIntegrity.number(document.getElementById('textZ').value,'textZ'),size:CaseLabIntegrity.number(document.getElementById('textSize').value,'textSize'),depth:CaseLabIntegrity.number(document.getElementById('textDepth').value,'textDepth'),rotate:CaseLabIntegrity.number(document.getElementById('textRotate').value,'textRotate'),font:document.getElementById('textFont').value.trim()||'Liberation Sans',align:document.getElementById('textAlign').value};if(!item.text.trim())return notify('Treść napisu nie może być pusta.',true);const command=editingTextIndex>=0?'text.update':'text.add',payload=editingTextIndex>=0?{selector:{id:base.id},changes:item}:{item};
  try{await sendProjectCommand(command,payload);selectedTextId=item.id;closeTextDialog();notify(editingTextIndex>=0?'Napis zaktualizowany.':'Napis dodany.')}catch(error){notify(error.message,true);throw error}
}
async function deleteText(){
  const ts=projectTexts();if(editingTextIndex<0)return;editingTextIndex=CaseLabIntegrity.target(ts,editingTextId);if(editingTextIndex<0)return notify('Brak edytowanego napisu.',true);const src=ts[editingTextIndex];try{await sendProjectCommand('text.delete',{selector:{id:src.id}});selectedTextId='';closeTextDialog();notify(`Usunięto: ${src?.name||'napis'}`)}catch(error){notify(error.message,true);throw error}
}
async function duplicateText(index){
  const ts=projectTexts(),src=ts[index];if(!src)return;const oldIds=new Set(ts.map(t=>t.id));try{let result=await sendProjectCommand('text.duplicate',{selector:{id:src.id},offset:{x:2,y:2,z:0}});const copy=(result.snapshot.texts||[]).find(t=>!oldIds.has(t.id));if(copy){result=await sendProjectCommand('text.update',{selector:{id:copy.id},changes:{name:`${src.name||src.text||'Napis'} — kopia`}});selectedTextId=copy.id}notify('Utworzono kopię napisu.');return result}catch(error){notify(error.message,true);throw error}
}
async function toggleText(index){
  const ts=projectTexts(),src=ts[index];if(!src)return;selectedTextId=src.id;try{const result=await sendProjectCommand('text.update',{selector:{id:src.id},changes:{enabled:!isHoleEnabled(src)}});notify(!isHoleEnabled(src)?'Włączono napis':'Wyłączono napis');return result}catch(error){notify(error.message,true);throw error}
}
const textLibrary={power:{text:'POWER',name:'POWER',size:4},on:{text:'ON',name:'ON',size:4},off:{text:'OFF',name:'OFF',size:4},usb:{text:'USB',name:'USB',size:4},usb_c:{text:'USB-C',name:'USB-C',size:4},reset:{text:'RESET',name:'RESET',size:4},input:{text:'INPUT',name:'INPUT',size:4},output:{text:'OUTPUT',name:'OUTPUT',size:4},plusminus:{text:'+  −',name:'Polaryzacja',size:5},warning:{text:'⚠',name:'Ostrzeżenie',size:7},custom:{}};
function applyTextLibrary(){const key=document.getElementById('textLibraryPreset').value,p=textLibrary[key];if(!p)return;if(p.text!==undefined)document.getElementById('textValue').value=p.text;if(p.name)document.getElementById('textName').value=p.name;if(p.size)document.getElementById('textSize').value=p.size;notify('Zastosowano etykietę z biblioteki.')}
async function copyTextOpposite(){
  const ts=projectTexts(),i=ts.findIndex(t=>t.id===selectedTextId);if(i<0)return notify('Najpierw zaznacz napis.',true);const src=ts[i],w=normalizedWallName(src.wall),target=(w==='panel_front'||w==='front')?'panel_back':(w==='panel_back'||w==='back')?'panel_front':null;if(!target)return notify('Kopiowanie FRONT ↔ BACK dotyczy napisów panelowych.',true);const oldIds=new Set(ts.map(t=>t.id));try{const duplicated=await sendProjectCommand('text.duplicate',{selector:{id:src.id},offset:{}});const copy=(duplicated.snapshot.texts||[]).find(t=>!oldIds.has(t.id));if(!copy)throw new Error('Nie znaleziono skopiowanego napisu.');const result=await sendProjectCommand('text.update',{selector:{id:copy.id},changes:{wall:target,name:`${src.name||src.text||'Napis'} — ${target==='panel_back'?'BACK':'FRONT'}`}});selectedTextId=copy.id;return result}catch(error){notify(error.message,true);throw error}
}
async function mirrorSelectedText(axis){
  const ts=projectTexts(),i=ts.findIndex(t=>t.id===selectedTextId);if(i<0)return notify('Najpierw zaznacz napis.',true);const src=ts[i],oldIds=new Set(ts.map(t=>t.id)),actualAxis=axis==='x'?'x':(['panel_front','panel_back','front','back','left','right'].includes(normalizedWallName(src.wall))?'z':'y');try{let result=await sendProjectCommand('text.mirror',{selector:{id:src.id},axis:actualAxis,make_copy:true});const copy=(result.snapshot.texts||[]).find(t=>!oldIds.has(t.id));if(copy){result=await sendProjectCommand('text.update',{selector:{id:copy.id},changes:{name:`${src.name||src.text||'Napis'} — lustro ${axis.toUpperCase()}`}});selectedTextId=copy.id}return result}catch(error){notify(error.message,true);throw error}
}
document.getElementById('addTextBtn')?.addEventListener('click',()=>openTextDialog(-1));document.getElementById('refreshTextsBtn')?.addEventListener('click',renderTextsEditor);document.getElementById('duplicateSelectedTextBtn')?.addEventListener('click',()=>{const ts=projectTexts(),i=ts.findIndex(t=>t.id===selectedTextId);if(i<0)return notify('Najpierw zaznacz napis.',true);duplicateText(i)});document.getElementById('copyOppositeTextBtn')?.addEventListener('click',copyTextOpposite);document.getElementById('mirrorTextXBtn')?.addEventListener('click',()=>mirrorSelectedText('x'));document.getElementById('mirrorTextYBtn')?.addEventListener('click',()=>mirrorSelectedText('y'));document.getElementById('applyTextLibraryBtn')?.addEventListener('click',applyTextLibrary);textSearch?.addEventListener('input',renderTextsEditor);
textsEditor?.addEventListener('click',e=>{const row=e.target.closest('[data-text-index]');if(!row)return;const i=Number(row.dataset.textIndex),action=e.target.closest('[data-text-action]')?.dataset.textAction;selectedTextId=row.dataset.textId||'';if(action==='duplicate')duplicateText(i);else if(action==='toggle')toggleText(i);else if(action==='edit')openTextDialog(i);else renderTextsEditor()});textsEditor?.addEventListener('dblclick',e=>{const row=e.target.closest('[data-text-index]');if(row)openTextDialog(Number(row.dataset.textIndex))});document.getElementById('closeTextDialog')?.addEventListener('click',closeTextDialog);document.getElementById('cancelTextBtn')?.addEventListener('click',closeTextDialog);document.getElementById('saveTextBtn')?.addEventListener('click',saveText);document.getElementById('deleteTextBtn')?.addEventListener('click',deleteText);textDialog?.addEventListener('click',e=>{if(e.target===textDialog)closeTextDialog()});
const applyP67C=apply;apply=function(source){const p=CaseLabIntegrity.project(source);applyP67C(p);const ts=projectTexts(p);if(selectedTextId&&!ts.some(t=>t.id===selectedTextId))selectedTextId='';renderTextsEditor()};
menuDefinitions.tools.splice(2,0,['Dodaj napis','Ctrl+Shift+T',()=>{applyWorkspace('panels');openTextDialog(-1)}]);window.addEventListener('keydown',e=>{if(e.ctrlKey&&e.shiftKey&&e.key.toLowerCase()==='t'){e.preventDefault();applyWorkspace('panels');openTextDialog(-1)}if(e.key==='Escape'&&!textDialog?.hidden)closeTextDialog()},true);renderTextsEditor();

// ===== PROTOTYPE 66: PCB chronione przed procedurami naprawczymi =====





// Z137: kontrolowane błędy formularzy; podgląd nie może zapisać NaN jako null.
for(const [button,action,prefix] of [['saveHoleBtn',saveHole,'hole'],['saveTextBtn',saveText,'text']]){
 const e=document.getElementById(button);e.removeEventListener('click',action);
 e.addEventListener('click',()=>{try{
  const dialog=document.getElementById(prefix+'Dialog');
  for(const field of dialog.querySelectorAll('input[data-num]'))CaseLabIntegrity.number(field.value,field.closest('label').textContent);
  Promise.resolve(action()).catch(error=>notify(error.message,true));
 }catch(error){notify(error.message,true)}});
}
document.querySelectorAll('[data-tft-angle]').forEach(button=>button.addEventListener('click',()=>{
 const angle=Number(button.dataset.tftAngle);
 document.getElementById('tilting_display_mode').value=angle===0?'closed':'raised';
 document.getElementById('tilting_display_angle_deg').value=angle;
 changedFields.add('tilting_display_mode');changedFields.add('tilting_display_angle_deg');
 draw();updateLive(true);pushHistory('Kąt klapki TFT',true);scheduleAutosave();
}));
document.getElementById('tftShow3d').onclick=()=>{showDisplay.checked=true;showLid.checked=true;switchView('3d');updateLive(true)};
document.querySelectorAll('[data-tft-export]').forEach(button=>button.addEventListener('click',()=>downloadApi('/api/stl',button.dataset.tftExport)));

document.getElementById('tilting_display_enabled').addEventListener('change',()=>{
 if(document.getElementById('tilting_display_enabled').checked){
  const mode=document.getElementById('tilting_display_mode');
  if(!['closed','raised'].includes(mode.value)){mode.value='raised';changedFields.add('tilting_display_mode')}
 }
 updateLive(true);
});

// Ustawienia kieszeni działają tylko w trybie edytowalnego wnętrza LID.
function syncTftFields(){
 const locked=!!loadedProject._project_edit_locked;
 const editable=document.getElementById('z47_parametric_tft_pocket_enabled').checked;
 for(const id of ids){
  const pocket=id.startsWith('lid_inside_')||id.startsWith('lid_display_frame_');
  document.getElementById(id).disabled=locked||(pocket&&!editable);
 }
}
const applyZ137=apply;apply=function(source){applyZ137(source);syncTftFields()};
document.getElementById('z47_parametric_tft_pocket_enabled').addEventListener('change',syncTftFields);
document.getElementById('showTftFrame').addEventListener('change',()=>updateLive(true));


// ===== R7.5: Advanced Geometry UI Parity =====
let advancedPresetItems=[];
const advancedNum=id=>CaseLabIntegrity.number(document.getElementById(id).value,id);
async function loadAdvancedPresetCatalog(){
  try{
    const data=await api('/api/core',{operation:'preset_catalog'}),catalog=data.catalog||{},select=document.getElementById('advancedPresetCatalog');
    advancedPresetItems=Array.isArray(catalog.items)?catalog.items.filter(row=>!row.system):[];
    renderAdvancedPresetCatalog();
    document.getElementById('advancedPresetInfo').textContent=`${advancedPresetItems.length} presetów · compound i FAN używają wspólnego PresetService.`;
  }catch(error){document.getElementById('advancedPresetInfo').textContent='Błąd katalogu: '+error.message}
}
function renderAdvancedPresetCatalog(){
  const select=document.getElementById('advancedPresetCatalog'),query=String(document.getElementById('advancedPresetSearch').value||'').trim().toLowerCase();if(!select)return;
  const current=select.value;select.innerHTML='';
  for(const row of advancedPresetItems.filter(row=>!query||`${row.name} ${row.category||''} ${row.subcategory||''}`.toLowerCase().includes(query)).slice(0,600)){
    const option=new Option(`${row.compound?'◆ ':'○ '}${row.name}`,row.name);option.dataset.compound=row.compound?'1':'0';select.add(option);
  }
  if([...select.options].some(o=>o.value===current))select.value=current;
}
async function applyAdvancedCatalogPreset(nameOverride=''){
  const name=nameOverride||document.getElementById('advancedPresetCatalog').value;if(!name)return notify('Wybierz preset.',true);
  const translate={x:advancedNum('advancedPresetX'),y:advancedNum('advancedPresetY'),z:advancedNum('advancedPresetZ')};
  try{const result=await sendProjectCommand('preset.instantiate',{name,overrides:{wall:document.getElementById('advancedPresetWall').value,translate}});notify(`Dodano preset: ${name}`);return result}catch(error){notify(error.message,true);throw error}
}
async function applyWallpaperAdvanced(){
  const overrides={wall:document.getElementById('wallpaperWall').value,pattern:document.getElementById('wallpaperPattern').value,mode:document.getElementById('wallpaperMode').value,depth:advancedNum('wallpaperDepth'),margin:advancedNum('wallpaperMargin'),clearance:advancedNum('wallpaperClearance'),density:document.getElementById('wallpaperDensity').value,angle:advancedNum('wallpaperAngle'),rivet_diameter:advancedNum('wallpaperRivetDiameter'),rivet_pitch:advancedNum('wallpaperRivetPitch'),rivet_profile:document.getElementById('wallpaperRivetProfile').value,rivet_head_height:advancedNum('wallpaperRivetHeadHeight'),seam_width:advancedNum('wallpaperSeamWidth'),seam_depth:advancedNum('wallpaperSeamDepth'),smart_rivet_spacing:document.getElementById('wallpaperSmartSpacing').checked};
  try{const result=await sendProjectCommand('preset.instantiate',{name:'@advanced:wallpaper',overrides});document.getElementById('advancedThemeStatus').textContent=`Wallpaper ${overrides.pattern} → ${overrides.wall}`;return result}catch(error){notify(error.message,true);throw error}
}
async function applyRivetedTheme(){
  const components=[];if(document.getElementById('rivetedSkin').checked)components.push('skin');if(document.getElementById('rivetedEdge').checked)components.push('edge');if(document.getElementById('rivetedSeam').checked)components.push('seam');
  const overrides={profile:document.getElementById('rivetedThemeProfile').value,components,walls:['lid','front','back','left','right','bottom']};
  try{const result=await sendProjectCommand('preset.instantiate',{name:'@advanced:riveted_crate',overrides});document.getElementById('advancedThemeStatus').textContent=`RIVETED CRATE ${overrides.profile}: ${components.join('+')}`;return result}catch(error){notify(error.message,true);throw error}
}
async function applyEdgeArmor(){const scopes=[];if(document.getElementById('edgeArmorBody').checked)scopes.push('body');if(document.getElementById('edgeArmorLid').checked)scopes.push('lid');return sendProjectCommand('preset.instantiate',{name:'@advanced:edge_armor',overrides:{style:document.getElementById('edgeArmorStyle').value,scopes}})}
async function applyPanelSeams(){return sendProjectCommand('preset.instantiate',{name:'@advanced:panel_seam',overrides:{style:document.getElementById('panelSeamStyle').value,center_z:advancedNum('panelSeamCenterZ'),clearance:advancedNum('panelSeamClearance')}})}
async function applyCantileverB3(){try{const result=await sendProjectCommand('preset.instantiate',{name:'@advanced:cantilever_b3',overrides:{}});notify('Zastosowano SMART cantilever B3 + auto pozycje.');return result}catch(error){notify(error.message,true);throw error}}
async function applyAdvancedCantilever(){
  const keys=['shell_cantilever_enabled','shell_cantilever_outward','shell_cantilever_w','shell_cantilever_t','shell_cantilever_len','shell_cantilever_hook','shell_cantilever_hook_h','shell_cantilever_clearance','shell_cantilever_anchor','shell_cantilever_keepout','shell_cantilever_pcb_clearance','shell_cantilever_left_1_enabled','shell_cantilever_left_2_enabled','shell_cantilever_right_1_enabled','shell_cantilever_right_2_enabled','shell_cantilever_left_y1','shell_cantilever_left_y2','shell_cantilever_right_y1','shell_cantilever_right_y2'];
  const changes={};for(const key of keys){const el=document.getElementById(key);changes[key]=el.type==='checkbox'?el.checked:CaseLabIntegrity.number(el.value,key)}
  return sendProjectCommand('project.patch_params',{changes});
}
async function applyAdvancedPanels(){
  const keys=['front_slide_pocket_w','front_slide_pocket_h','front_slide_pocket_x','front_slide_pocket_z','front_slide_left_rail','front_slide_right_rail','front_slide_rail_w','front_slide_rail_d','front_slide_left_rail_w','front_slide_left_rail_d','front_slide_right_rail_w','front_slide_right_rail_d','front_slide_bottom_stop','front_slide_stop_w','front_slide_stop_x','front_slide_stop_z_offset','front_slide_stop_h','front_slide_stop_d','front_panel_near_pcb','front_panel_center_relief_w','back_slide_pocket_w','back_slide_pocket_h','back_slide_pocket_x','back_slide_pocket_z','back_slide_left_rail','back_slide_right_rail','back_slide_rail_w','back_slide_rail_d','back_slide_left_rail_w','back_slide_left_rail_d','back_slide_right_rail_w','back_slide_right_rail_d','back_slide_bottom_stop','back_slide_stop_w','back_slide_stop_x','back_slide_stop_z_offset','back_slide_stop_h','back_slide_stop_d','back_panel_near_pcb','back_panel_center_relief_w'];
  const changes={};for(const key of keys){const el=document.getElementById(key);changes[key]=el.type==='checkbox'?el.checked:CaseLabIntegrity.number(el.value,key)}
  return sendProjectCommand('project.patch_params',{changes});
}
async function applyTftBezel(){
  const keys=['lid_display_bezel_enabled','lid_display_bezel_rim_enabled','lid_display_bezel_lock_enabled','lid_display_bezel_outer_w','lid_display_bezel_outer_h','lid_display_bezel_window_w','lid_display_bezel_window_h','lid_display_bezel_th','lid_display_bezel_corner_r','lid_display_bezel_fit_clearance','lid_display_bezel_insert_depth','lid_display_bezel_insert_wall','lid_display_bezel_lock_size','lid_display_bezel_lock_h','lid_display_bezel_lock_inside_shift','lid_display_bezel_rim_w','lid_display_bezel_rim_h','lid_display_bezel_fit_test_length'];
  const changes={lid_display_bezel_x:Number(project().lid_display_x||0),lid_display_bezel_y:Number(project().lid_display_y||0)};
  for(const key of keys){const el=document.getElementById(key);changes[key]=el.type==='checkbox'?el.checked:CaseLabIntegrity.number(el.value,key)}
  return sendProjectCommand('project.patch_params',{changes});
}
async function refreshAdvancedGeometryStatus(){
  try{const data=await api('/api/core',{operation:'advanced_geometry_status',project:project()}),status=data.status||{};const c=status.cantilever||{},blocked=(c.snaps||[]).filter(row=>row.enabled&&!row.active);document.getElementById('cantileverCollisionStatus').textContent=blocked.length?`Kolizje: ${blocked.map(row=>`${row.side.toUpperCase()}${row.index}: ${row.reasons.join(', ')}`).join(' | ')}`:'SMART cantilever: brak kolizji.';document.getElementById('tftBezelFitStatus').textContent=status.bezel_fit?.message||'Brak danych.';return status}catch(error){notify(error.message,true);throw error}
}
document.getElementById('advancedPresetSearch')?.addEventListener('input',renderAdvancedPresetCatalog);
document.getElementById('advancedPresetApply')?.addEventListener('click',()=>applyAdvancedCatalogPreset());
document.getElementById('advancedPresetFan40')?.addEventListener('click',()=>{const row=advancedPresetItems.find(x=>x.compound&&/FAN 40/i.test(x.name));if(row){document.getElementById('advancedPresetCatalog').value=row.name;applyAdvancedCatalogPreset(row.name)}else notify('Brak compound FAN 40 w katalogu.',true)});
document.getElementById('wallpaperApply')?.addEventListener('click',applyWallpaperAdvanced);
document.getElementById('rivetedThemeApply')?.addEventListener('click',applyRivetedTheme);
document.getElementById('edgeArmorApply')?.addEventListener('click',()=>applyEdgeArmor().catch(e=>notify(e.message,true)));
document.getElementById('panelSeamApply')?.addEventListener('click',()=>applyPanelSeams().catch(e=>notify(e.message,true)));
document.getElementById('applyCantileverB3')?.addEventListener('click',applyCantileverB3);
document.getElementById('cantileverApply')?.addEventListener('click',async()=>{try{await applyAdvancedCantilever();await refreshAdvancedGeometryStatus()}catch(e){notify(e.message,true)}});
document.getElementById('cantileverCollisionCheck')?.addEventListener('click',refreshAdvancedGeometryStatus);
document.getElementById('panelAdvancedApply')?.addEventListener('click',()=>applyAdvancedPanels().catch(e=>notify(e.message,true)));
document.getElementById('tftBezelApply')?.addEventListener('click',async()=>{try{await applyTftBezel();await refreshAdvancedGeometryStatus()}catch(e){notify(e.message,true)}});
document.getElementById('tftBezelCheck')?.addEventListener('click',refreshAdvancedGeometryStatus);
document.getElementById('tftBezelFitTest')?.addEventListener('click',()=>downloadApi('/api/stl','lid_display_bezel_fit_test'));
window.addEventListener('load',()=>{loadAdvancedPresetCatalog();loadFastPresetCatalog().catch(()=>{});refreshAdvancedGeometryStatus().catch(()=>{})});

// R7.6 — Export Parity. Frontend tylko zleca headless pipeline i renderuje wynik.
async function runParityExport(endpoint, profile=''){
  msg('Eksport produkcyjny…');
  const body={project:project()}; if(profile)body.profile=profile;
  const result=await api(endpoint,body);
  const cache=document.getElementById('exportCacheStatus');
  if(cache)cache.textContent=`Fingerprint ${String(result.fingerprint||'').slice(0,16)}… · cache ${result.cache_hit?'HIT':'MISS'}`;
  const gallery=document.getElementById('exportGallery');
  if(gallery){
    gallery.innerHTML='';
    for(const item of (result.files||[]).filter(x=>/\.png$/i.test(x.name||''))){
      const a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';
      const img=document.createElement('img');img.src=item.url;img.alt=item.name;img.loading='lazy';a.appendChild(img);gallery.appendChild(a);
    }
  }
  if(result.zip_url){msg(`Gotowe: ${result.filename}${result.cache_hit?' (cache)':''}`);location.href=result.zip_url}
  return result;
}
document.getElementById('completeStlSetBtn')?.addEventListener('click',()=>runParityExport('/api/export/complete-stl').catch(e=>msg(e.message,true)));
document.getElementById('pngViewsetBtn')?.addEventListener('click',()=>runParityExport('/api/export/png-viewset').catch(e=>msg(e.message,true)));
document.getElementById('printPackageBtn')?.addEventListener('click',()=>runParityExport('/api/export/package',document.getElementById('exportProfile')?.value||'FULL_PACKAGE').catch(e=>msg(e.message,true)));
