# CaseLab 3D — R7.8g Production Cleanup

## Cel

R7.8g zamyka diagnostykę problemu pustego Mini3D po potwierdzeniu poprawnego działania R7.8f na stanowisku użytkownika. Model jest widoczny zarówno w panelu osadzonym, jak i w osobnym oknie.

## Potwierdzona przyczyna R7.8f

`CaseLabViewport.applyCanvas()` z R7.8 wymuszał `canvas.style.display = 'block'` na każdym canvasie. W `desktop_viewer.html` drugi canvas `exactViewer` jest celowo ukryty przez `.exact-canvas{display:none}` i leży nad szybkim canvasem FAST. Inline `display:block` miał wyższy priorytet niż CSS i pusty `exactViewer` zasłaniał poprawnie wyrenderowany model FAST.

R7.8f usunął sterowanie `display` z helpera viewportu. R7.8g zachowuje tę naprawę bez zmian.

## Zmiany R7.8g

- usunięto tymczasowy overlay `R7.8d DIAG` z `web/desktop_viewer.html`;
- usunięto timer odświeżania diagnostyki renderera;
- usunięto tymczasową sondę framebufferu R7.8e (`gl.finish()` + `gl.readPixels()`), aby nie powodowała synchronizującego stall GPU w wersji produkcyjnej;
- usunięto liczniki i pola używane wyłącznie przez R7.8d/e;
- pozostawiono produkcyjne liczniki budowy modelu używane przez standardowy pasek informacji (`lastTriangleCount`, `lastLineCount`, `lastSourceMeshCount`);
- cache-bustery `viewport.js` i `live_viewer.js` podniesiono do `R7.8g` w obu stronach viewer'a;
- tymczasowe testy diagnostyczne R7.8d/e wycofano i zastąpiono testem `tools/test_r7_8g_production_cleanup.py`;
- test R7.8f dopuszcza nowszy token cache przy zachowaniu tego samego kontraktu ukrytego `exactViewer`.

## TDD

Nowy test R7.8g został uruchomiony najpierw na R7.8f i poprawnie zgłosił 3 niezgodności: obecny overlay diagnostyczny, obecna sonda framebufferu oraz stare cache-bustery. Po zmianie produkcyjnej przechodzi 4/4.

## Zakres produkcyjny

Zmodyfikowano tylko warstwę Mini3D WEB i testy kontraktowe:

- `web/desktop_viewer.html`
- `web/index.html`
- `web/live_viewer.js`
- `tools/test_r7_8f_hidden_canvas_visibility.py`
- `tools/test_r7_8g_production_cleanup.py`

Usunięto tymczasowe:

- `tools/test_r7_8d_render_diagnostics.js`
- `tools/test_r7_8e_framebuffer_probe.js`

## Geometria

Drzewa `caselab_core`, `caselab_geometry` i `reference_geometry` są bitowo identyczne z R7.8f.

SHA256 drzew:

- `caselab_core`: `c63e84a50aa93c0f825be6aa20d79f1f140cfcfd12a833dbefb0a4d9133397d9`
- `caselab_geometry`: `478b291bf5a794939bfc30a7aa05a77700fd98dba10237a7f964e39ee90b4068`
- `reference_geometry`: `a1ffcfe6f1c009bf037e62b56ebfc46b4c7e7a42691f5a0a297d95a22c535095`

## Weryfikacja katalogu roboczego

- R1–R4: 100/100 GREEN
- R5–R6: 22/22 GREEN
- R7 Python: 65/65 GREEN
- razem: 187/187 GREEN
- master guardrail R6: 5/5 GREEN
- `py_compile`: 328/328 PASS
- `node --check` dla `web/*.js`: 10/10 PASS
- `tools/release_smoke_test.py`: PASS

Liczba testów jest o 1 mniejsza niż w R7.8f, ponieważ pięć tymczasowych testów diagnostycznych R7.8d/e zostało usuniętych, a w ich miejsce dodano cztery docelowe testy cleanup R7.8g.
