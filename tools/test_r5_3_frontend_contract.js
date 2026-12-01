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
  const match = re.exec(src);
  assert.ok(match, `missing function ${name}`);
  const start = match.index;
  const brace = match.index + match[0].length - 1;
  let depth = 0;
  let quote = null;
  let isEscaped = false;
  for (let i = brace; i < src.length; i++) {
    const c = src[i];
    if (quote) {
      if (isEscaped) isEscaped = false;
      else if (c === '\\') isEscaped = true;
      else if (c === quote) quote = null;
      continue;
    }
    if (c === '"' || c === "'" || c === '`') { quote = c; continue; }
    if (c === '{') depth++;
    else if (c === '}') {
      depth--;
      if (depth === 0) return src.slice(start, i + 1);
    }
  }
  throw new Error(`unterminated function ${name}`);
}


(async () => {
  // R5.3 requires the server snapshot, not a DOM-composed draft, to be the
  // base of mutating commands. Otherwise a parameter edit can be applied
  // before the command reaches ProjectCommandDispatcher and disappear from
  // its history/change detection.
  assert.ok(src.includes('function authoritativeProjectSnapshot()'), 'authoritativeProjectSnapshot boundary missing');

  let applied = null;
  let requested = null;
  const context = vm.createContext({
    structuredClone,
    console,
    loadedProject: {name: 'SERVER', case_w: 80, holes: []},
    project: () => ({name: 'LOCAL-DRAFT', case_w: 99, holes: []}),
    apply: snapshot => { applied = structuredClone(snapshot); },
    scheduleAutosave() {}, updateHistoryUi() {}, draw() {}, updateLive() {},
    renderHolesEditor() {}, renderTextsEditor() {}, runEngineeringValidation() {},
    renderRepairProcedures() {}, renderInspector() {},
    historyApplying: false,
    fetch: async (url, options) => {
      requested = {url, options};
      return {
        ok: true,
        status: 200,
        text: async () => JSON.stringify({
          contract_version: '1.0', command: 'project.patch_params', changed: true,
          snapshot: {name: 'SERVER', case_w: 90, holes: []}, fingerprint: 'a'.repeat(64)
        })
      };
    }
  });
  vm.runInContext(functionSource('authoritativeProjectSnapshot'), context);
  vm.runInContext(functionSource('applyCommandSnapshot'), context);
  vm.runInContext(functionSource('dispatchProjectCommand'), context);
  const result = await vm.runInContext("dispatchProjectCommand('project.patch_params',{changes:{case_w:90}})", context);
  const envelope = JSON.parse(requested.options.body);
  assert.equal(requested.url, '/api/command');
  assert.equal(envelope.source, 'web-ui');
  assert.equal(envelope.command, 'project.patch_params');
  assert.deepEqual(envelope.payload, {changes:{case_w:90}});
  assert.equal(envelope.project.case_w, 80, 'command base must be authoritative backend snapshot');
  assert.equal(applied.case_w, 90, 'frontend must apply backend CommandResult.snapshot');
  assert.equal(result.fingerprint, 'a'.repeat(64));

  // Presets use the same canonical command envelope and backend snapshot path.
  applied = null;
  context.fetch = async (url, options) => {
    requested = {url, options};
    return {
      ok: true, status: 200,
      text: async () => JSON.stringify({
        contract_version: '1.0', command: 'preset.instantiate', changed: true,
        snapshot: {name:'SERVER', case_w:90, holes:[{id:'P1'}]}, fingerprint:'b'.repeat(64)
      })
    };
  };
  await vm.runInContext("dispatchProjectCommand('preset.instantiate',{name:'@advanced:wallpaper',overrides:{wall:'lid'}})", context);
  const presetEnvelope = JSON.parse(requested.options.body);
  assert.equal(presetEnvelope.command, 'preset.instantiate');
  assert.deepEqual(presetEnvelope.payload, {name:'@advanced:wallpaper',overrides:{wall:'lid'}});
  assert.deepEqual(applied.holes, [{id:'P1'}]);

  // Validation/execution errors must not apply a fabricated/local snapshot.
  applied = null;
  context.fetch = async () => ({
    ok: false, status: 400,
    text: async () => JSON.stringify({error_type:'validation_error', error:'bad parameter', details:'contract'})
  });
  await assert.rejects(
    () => vm.runInContext("dispatchProjectCommand('project.patch_params',{changes:{case_w:-1}})", context),
    error => error.message === 'bad parameter' && error.details === 'contract'
  );
  assert.equal(applied, null, 'failed command must not replace authoritative snapshot');

  // Generic HTTP helper must surface parameter_contract-style validation data.
  let validationFetch = async () => ({
    ok:false, status:400,
    text:async()=>JSON.stringify({error:'Parametr geometrii case_w musi być większy od zera.',details:'parameter_contract'})
  });
  const apiContext = vm.createContext({
    fetch:(...args)=>validationFetch(...args), console
  });
  vm.runInContext(functionSource('api'), apiContext);
  await assert.rejects(
    () => vm.runInContext("api('/api/scad',{project:{case_w:-1}})", apiContext),
    error => /case_w/.test(error.message) && error.details === 'parameter_contract'
  );

  // Polling contract: start -> status -> done, without inventing a local result.
  const generateSource = functionSource('generateStl');
  const calls = [];
  const renderContext = vm.createContext({
    console,
    activeRenderJob: null,
    project: () => ({name:'P'}),
    sleep: async () => {},
    Date: class extends Date { static now(){ return 1000; } },
    location: {href:''},
    switchView() {}, msg() {},
    document: {getElementById: () => ({disabled:true})},
    api: async (url, body) => {
      calls.push([url, body]);
      if (url === '/api/render/start') return {ok:true, job_id:'J1'};
      if (url === '/api/render/status/J1') return {status:'done', filename:'x.stl', url:'/downloads/x.stl'};
      throw new Error('unexpected '+url);
    }
  });
  vm.runInContext(generateSource, renderContext);
  const done = await vm.runInContext("generateStl('body',true,false,false)", renderContext);
  assert.equal(done.status, 'done');
  assert.equal(renderContext.location.href, '/downloads/x.stl');
  assert.equal(calls[0][0], '/api/render/start');
  assert.equal(calls[1][0], '/api/render/status/J1');
  assert.equal(vm.runInContext('activeRenderJob', renderContext), null);

  console.log('PASS R5.3 Node: authoritative command snapshot, validation errors, render polling');
})().catch(error => { console.error(error); process.exitCode = 1; });
