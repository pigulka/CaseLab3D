'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'web', 'app.js'), 'utf8');

function functionSource(name) {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp(`(?:async\\s+)?function\\s+${escaped}\\s*\\([^)]*\\)\\s*\\{`);
  const match = re.exec(src); assert.ok(match, `missing function ${name}`);
  const start = match.index, brace = match.index + match[0].length - 1;
  let depth=0, quote=null, escapedChar=false;
  for(let i=brace;i<src.length;i++){
    const c=src[i];
    if(quote){ if(escapedChar)escapedChar=false; else if(c==='\\\\')escapedChar=true; else if(c===quote)quote=null; continue; }
    if(c==='"'||c==="'"||c==='`'){quote=c;continue;}
    if(c==='{')depth++; else if(c==='}'&&--depth===0)return src.slice(start,i+1);
  }
  throw new Error(`unterminated ${name}`);
}

(async()=>{
  const elements = new Map();
  function field(id, value){
    const el={id, value:String(value), type:'text', dataset:{}, classList:{add(){},remove(){},toggle(){}},
      setAttribute(){}, removeAttribute(){}, focus(){}, select(){}, dispatchEvent(){}};
    elements.set(id,el); return el;
  }
  field('case_w',80); field('case_l',100); field('case_h',30); field('wall',2);
  field('wall_front',2); field('wall_back',2); field('wall_left',2); field('wall_right',2);
  field('bottom',2); field('lid_th',2); field('corner_r',4);
  const notices=[]; let applied=null; const commands=[];
  const context=vm.createContext({
    console, structuredClone,
    loadedProject:{case_w:80,case_l:100,case_h:30,wall:2,wall_front:2,wall_back:2,wall_left:2,wall_right:2,bottom:2,lid_th:2,corner_r:4},
    changedFields:new Set(),
    DIMENSION_EDIT_FIELD_IDS:['case_w','case_l','case_h','wall','wall_front','wall_back','wall_left','wall_right','bottom','lid_th','corner_r'],
    DIMENSION_EDIT_FIELD_SET:new Set(['case_w','case_l','case_h','wall','wall_front','wall_back','wall_left','wall_right','bottom','lid_th','corner_r']),
    DIMENSION_WALL_FIELDS:['wall_front','wall_back','wall_left','wall_right'],
    CaseLabIntegrity:{number:(value,label)=>{const n=Number(String(value).replace(',','.'));if(!Number.isFinite(n))throw new Error(label+': wpisz skończoną liczbę.');return n;}},
    draw(){}, updateLive(){},
    document:{getElementById:id=>elements.get(id)||null},
    notify:(m,e)=>notices.push([m,!!e]),
    apply:s=>{applied=structuredClone(s); context.loadedProject=structuredClone(s); for(const [k,v] of Object.entries(s)){if(elements.has(k))elements.get(k).value=String(v)}},
    sendProjectCommand:async(command,payload)=>{
      commands.push({command,payload:structuredClone(payload)});
      if(payload?.changes?.case_w === -1){ const err=new Error('Parametr geometrii case_w musi być większy od zera.'); err.details='parameter_contract'; throw err; }
      if(command==='history.undo'){
        const snapshot={...context.loadedProject,case_w:80}; context.apply(snapshot); return {snapshot};
      }
      if(command==='history.redo'){
        const snapshot={...context.loadedProject,case_w:89}; context.apply(snapshot); return {snapshot};
      }
      const snapshot={...context.loadedProject,...(payload.changes||{})}; context.apply(snapshot); return {snapshot};
    }
  });
  vm.runInContext('function authoritativeProjectSnapshot(){return structuredClone(loadedProject||{})}',context);
  for(const name of ['dimensionStepFor','normalizeDimensionValue','clearDimensionValidation','markDimensionValidationError','restoreDimensionField','dimensionChangesForField','commitDimensionChanges','commitDimensionField','applyWallThicknessPreset','dimensionInputKeydown','undoEdit','redoEdit']){
    vm.runInContext(functionSource(name),context);
  }

  // Enter commits exactly one patch_params and backend snapshot wins.
  elements.get('case_w').value='88'; context.changedFields.add('case_w');
  await vm.runInContext("commitDimensionField('case_w')",context);
  assert.equal(commands.at(-1).command,'project.patch_params');
  assert.deepEqual(commands.at(-1).payload,{changes:{case_w:88}});
  assert.equal(elements.get('case_w').value,'88');

  // Escape restores authoritative value without a command.
  const count=commands.length; elements.get('case_w').value='99'; context.changedFields.add('case_w');
  const evEsc={key:'Escape',preventDefault(){this.prevented=true},shiftKey:false,altKey:false,target:elements.get('case_w')};
  await vm.runInContext('dimensionInputKeydown',context)(evEsc);
  assert.equal(elements.get('case_w').value,'88'); assert.equal(commands.length,count);

  // ArrowUp changes by the dimension step and commits through backend.
  const evUp={key:'ArrowUp',preventDefault(){this.prevented=true},shiftKey:false,altKey:false,target:elements.get('case_w')};
  await vm.runInContext('dimensionInputKeydown',context)(evUp);
  assert.equal(commands.at(-1).payload.changes.case_w,89);

  // Standard wall preset is one atomic patch, not five independent mutations.
  await vm.runInContext('applyWallThicknessPreset(1.6)',context);
  const p=commands.at(-1); assert.equal(p.command,'project.patch_params');
  assert.deepEqual(p.payload.changes,{wall:1.6,wall_front:1.6,wall_back:1.6,wall_left:1.6,wall_right:1.6});

  // Undo/Redo must refresh dimension inputs from backend CommandResult.snapshot.
  await vm.runInContext('undoEdit()',context);
  assert.equal(elements.get('case_w').value,'80');
  await vm.runInContext('redoEdit()',context);
  assert.equal(elements.get('case_w').value,'89');

  // Validation error rolls the draft back to authoritative backend state.
  elements.get('case_w').value='-1'; context.changedFields.add('case_w');
  await assert.rejects(()=>vm.runInContext("commitDimensionField('case_w')",context),/większy od zera/);
  assert.equal(elements.get('case_w').value,'89');

  console.log('PASS R8.1 Node: dimension commit, keyboard, preset, validation rollback');
})().catch(e=>{console.error(e);process.exitCode=1});
