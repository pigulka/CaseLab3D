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

assert.match(html, /id="smartPlacementBar"/);
for (const intent of ['center','edge_left','edge_right','edge_top','edge_bottom','corner_top_left','corner_top_right','corner_bottom_left','corner_bottom_right']) {
  assert.match(html, new RegExp(`data-snap-intent="${intent}"`));
}
const suggest = functionSource('requestPlacementSuggestions');
assert.match(suggest, /operation\s*:\s*['"]placement_suggest['"]/);
assert.match(suggest, /api\(['"]\/api\/core['"]/);
const apply = functionSource('applyPlacementIntent');
assert.match(apply, /sendProjectCommand\(['"]placement\.apply['"]/);
assert.doesNotMatch(apply, /loadedProject\s*(?:\[[^\]]+\]|\.[A-Za-z_$][\w$]*)\s*=/);
const guides = functionSource('drawSnapGuides');
assert.match(guides, /placementGuideState/);
assert.match(guides, /setLineDash/);
assert.match(src, /requestPlacementSuggestions/);
console.log('PASS R8.2 Node: intent-only commands, read-only suggestions, snap guide rendering');
