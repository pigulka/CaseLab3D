# CaseLab 3D — R7.8f Hidden Canvas Visibility Fix

## Przyczyna

R7.8 wprowadził wspólny helper `web/viewport.js` dla HiDPI i responsywnego resize. Funkcja `applyCanvas()` poza ustawianiem rozmiaru drawing-bufferu wymuszała również:

```js
canvas.style.display='block';
```

W `web/desktop_viewer.html` istnieją dwa canvasy nałożone na ten sam `.stage`:

- `#viewer` — szybki model konstrukcyjny FAST/WebGL,
- `#exactViewer.exact-canvas` — historyczny canvas STL, który w bieżącym trybie ma pozostać ukryty przez `.exact-canvas { display:none }`.

Konstruktor `CaseLabSTLViewer` również korzysta z `CaseLabViewport` i uruchamia resize. Inline `style.display='block'` nadpisywał klasę `.exact-canvas { display:none }`. Pusty `exactViewer`, jako późniejszy absolutnie pozycjonowany sibling, był wyświetlany nad `#viewer` i zasłaniał prawidłowo wyrenderowany model FAST.

Diagnostyka R7.8e potwierdziła ten mechanizm: `mesh=13`, `tri=7260`, `draw=13/21876`, `gl=0x0000`, `ctx=OK`, `shader=OK/OK` oraz `fb=COLOR` występowały jednocześnie z białym ekranem. Oznaczało to, że model znajdował się w framebufferze ukrytego pod spodem canvasa FAST.

## Zmiana

`web/viewport.js`:

- `applyCanvas()` nadal ustawia CSS `width:100%`, `height:100%` i fizyczny `canvas.width/canvas.height`;
- helper nie steruje już `style.display`;
- widoczność canvasa pozostaje odpowiedzialnością CSS / właściciela widoku.

`web/desktop_viewer.html` i `web/index.html`:

- cache-buster `viewport.js` zmieniono na `R7.8f`, aby WebView2 nie użył wersji z błędnym `display:block`.

Nie zmieniono `live_viewer.js`, kamery, macierzy projekcji, geometrii, embed DPI ani generowania FAST/STL.

## TDD

Nowy test `tools/test_r7_8f_hidden_canvas_visibility.py` został uruchomiony przed poprawką i miał `2/2 FAIL`:

1. ukryty canvas po `applyCanvas()` zmieniał `display:none` na `display:block`;
2. strony nadal wskazywały stary cache-buster `viewport.js?v=R7.8`.

Po implementacji: `2/2 GREEN`.

## Zakres zmian względem R7.8e

Zmiany produkcyjne dotyczą wyłącznie:

- `web/viewport.js`,
- `web/desktop_viewer.html`,
- `web/index.html`.

Dodano:

- `tools/test_r7_8f_hidden_canvas_visibility.py`,
- niniejszy raport.

Katalogi `caselab_core`, `caselab_geometry` i `reference_geometry` są identyczne z R7.8e.

## Weryfikacja

- R1–R4: `100/100 GREEN`
- R5–R6: `22/22 GREEN`
- R7 Python: `61/61 GREEN`
- R7.8d JS: `2/2 GREEN`
- R7.8e JS: `3/3 GREEN`
- Razem: `188/188 GREEN`
- Master guardrail: `5/5 GREEN`
- `py_compile`: `327/327 PASS`
- `node --check`: `10/10 PASS`
- release smoke: `PASS`

R7.8d/e diagnostyka pozostaje w tej paczce celowo na czas testu użytkownika, aby po uruchomieniu było natychmiast widać `fb=COLOR` i stan renderera. Po potwierdzeniu poprawnego obrazu może zostać usunięta w kolejnym kroku porządkowym.
