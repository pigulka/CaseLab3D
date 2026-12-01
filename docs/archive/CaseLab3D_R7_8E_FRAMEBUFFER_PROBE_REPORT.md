# CaseLab 3D — R7.8e Framebuffer Probe

## Cel

R7.8e jest wydaniem diagnostycznym. Nie zmienia geometrii, ustawienia kamery, DPI ani sposobu osadzania WebView2. Dodaje pomiar domyślnego framebufferu WebGL wykonywany bezpośrednio po draw callach.

## Dane z R7.8d

Na komputerze użytkownika zarówno widok osadzony, jak i osobne okno raportowały:

- `mesh=13`
- `tri=7260`
- `draw=13/21876`
- `gl=0x0000`
- `ctx=OK`
- `shader=OK/OK`

To oznacza, że payload, budowa geometrii, bufory, shadery i wywołania WebGL są aktywne. Wartość `ndc z=1.00` w R7.8d była prezentowana z dokładnością dwóch miejsc; dla bieżącej macierzy rzeczywista wartość jest około `0.999`, czyli pozostaje wewnątrz frustum.

## Zmiana R7.8e

`web/live_viewer.js`:

- dodaje `_classifyFramebufferPixels()`;
- dodaje `_probeFramebuffer()`;
- co najwyżej raz na 800 ms, bezpośrednio po renderze, wykonuje `gl.readPixels()`;
- klasyfikuje wynik jako `COLOR`, `CLEAR` albo `ERR`;
- zwiększa dokładność raportowanego NDC z 2 do 3 miejsc po przecinku;
- pokazuje `fb=<stan> <liczba pikseli innych niż tło>/<liczba pikseli>`.

`web/desktop_viewer.html` i `web/index.html` używają cache-bustera `live_viewer.js?v=R7.8e`.

## Interpretacja

- `fb=COLOR` przy białym ekranie: framebuffer zawiera wynik renderowania, więc problem występuje po rasteryzacji — w prezentacji/compositingu WebView2/ANGLE lub nakładaniu warstw DOM.
- `fb=CLEAR`: bufor pozostaje kolorem czyszczenia mimo prawidłowych draw calli; dalsza diagnostyka ma objąć depth range, rzeczywiste AABB/NDC i raster state.
- `fb=ERR`: błąd samego odczytu framebufferu; kod GL pokaże szczegóły w polu `gl=`.

## TDD

Nowy test `tools/test_r7_8e_framebuffer_probe.js` został uruchomiony przed zmianą kodu i miał wynik `0/3 GREEN`. Po implementacji: `3/3 GREEN`.

## Zakres zmian

Bez zmian pozostają:

- `caselab_core`
- `caselab_geometry`
- `reference_geometry`
- natywny embed WebView2 / DPI
- algorytm `fit()` i macierze kamery
- generowanie FAST/STL

## Weryfikacja

- R1–R4: `100/100 GREEN`
- R5–R6: `22/22 GREEN`
- R7 Python: `59/59 GREEN`
- R7.8d JS: `2/2 GREEN`
- R7.8e JS: `3/3 GREEN`
- Razem: `186/186 GREEN`
- Master guardrail: `5/5 GREEN`
- `py_compile`: `326/326 PASS`
- `node --check`: `10/10 PASS`
- release smoke: `PASS`
