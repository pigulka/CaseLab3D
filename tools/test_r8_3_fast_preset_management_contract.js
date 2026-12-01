'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'web', 'app.js'), 'utf8');
const html = fs.readFileSync(path.join(root, 'web', 'index.html'), 'utf8');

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

assert.match(html, /id="fastPresetPanel"/);
assert.match(html, /id="fastPresetSelect"/);
assert.match(html, /id="fastPresetPreview"/);
assert.match(html, /id="applyFastPresetBtn"/);

const load = functionSource('loadFastPresetCatalog');
assert.match(load, /operation\s*:\s*['"]fast_preset_catalog['"]/);
assert.match(load, /api\(['"]\/api\/core['"]/);

const preview = functionSource('previewFastPreset');
assert.match(preview, /recommended_walls/);
assert.match(preview, /default_snap/);

const apply = functionSource('applyFastPreset');
assert.match(apply, /sendProjectCommand\(['"]preset\.fast_apply['"]/);
assert.match(apply, /placement_intent/);
assert.doesNotMatch(apply, /\.holes\s*\.\s*push\s*\(/);
assert.doesNotMatch(apply, /loadedProject\s*(?:\[[^\]]+\]|\.[A-Za-z_$][\w$]*)\s*=/);

console.log('PASS R8.3 Node: fast preset UI is catalog-driven and command-only');
