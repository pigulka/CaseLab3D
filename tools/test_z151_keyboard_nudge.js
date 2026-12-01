const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ui=fs.readFileSync(path.join(__dirname,'../web/display_move_ui.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../web/style.css'),'utf8');

assert.match(ui,/function beginNudge\(\)/,'osobny start gestu klawiatury');
assert.match(ui,/function finishNudge\(\)/,'osobny koniec gestu klawiatury');
assert.match(ui,/window\.addEventListener\('keyup'/,'commit po puszczeniu klawisza');
assert.match(ui,/DisplayMove\.preview\(viewer,g\.id,g\.wall,g\.u,g\.v\)/,'powtórzenia klawisza używają GPU preview');
assert.match(ui,/commit\(DisplayMove\.move\(project\(\),g\.id,g\.u,g\.v\)\)/,'pełny commit dopiero na końcu nudge');

const keydown=ui.slice(ui.indexOf("window.addEventListener('keydown'"),ui.indexOf("window.addEventListener('blur'"));
const keydownCode=keydown.replace(/\/\/.*$/gm,'');
assert.ok(keydown.length>0,'blok keydown istnieje');
assert.ok(!keydownCode.includes('commit('),'keydown nie może wykonywać pełnego commit/rebuild');
assert.ok(!keydownCode.includes('updateLive('),'keydown nie może wymuszać przebudowy geometrii');
assert.match(keydown,/e\.shiftKey\?5:\.5/,'Shift zachowuje krok 5 mm, normalnie 0,5 mm');
assert.match(keydown,/cancelAll\(\)/,'Esc/Ctrl może anulować gest bez zapisu');

assert.match(html,/id="displayMoveHud" hidden/,'HUD ruchu jest osadzony w Mini3D');
assert.match(html,/Przytrzymanie strzałki używa lekkiego podglądu GPU/,'opis UI wyjaśnia nowy tryb');
assert.match(css,/#displayMoveHud\{/,'HUD ma osobny styl overlay');

console.log('Z151 keyboard nudge: GPU-only repeats, one final commit, HUD and cancel PASS');
