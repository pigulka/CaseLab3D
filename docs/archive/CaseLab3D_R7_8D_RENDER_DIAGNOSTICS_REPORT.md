# CaseLab 3D — R7.8d Render Diagnostics

## Cel

R7.8d jest wydaniem diagnostycznym, nie kolejną próbą naprawy kamery/DPI. R7.8a–R7.8c nie przywróciły modelu na stanowisku Windows 2560×1600 / 150%, mimo że WebView/HTML działa, heartbeat rośnie, projekt synchronizuje się i pusty viewport ma poprawny rozmiar.

## Zmiana produkcyjna

Zmodyfikowano tylko warstwę WebGL/HTML:

- `web/live_viewer.js` — obserwacja bieżącej klatki renderera;
- `web/desktop_viewer.html` — widoczny panel `R7.8d DIAG`;
- `web/index.html` — zgodny cache-buster `live_viewer.js?v=R7.8d`.

Nie zmieniono geometrii CaseLab, parametrów projektu, eksportu STL, generatora SCAD ani logiki kamery z R7.8c.

## Dane pokazywane na żywo

Panel diagnostyczny pokazuje:

- `mesh`, `tri`, `line`, `src` — czy geometria naprawdę powstała;
- `css`, `px`, `db`, `asp` — viewport CSS, fizyczny canvas, drawing buffer i aspect;
- `bounds` — rozmiar modelu użyty przez kamerę;
- `cam`, `fit`, `pan`, `ndc` — stan kamery i położenie środka modelu w clip/NDC;
- `frame`, `draw` — liczba klatek, draw calli i przesłanych wierzchołków;
- `gl` — ostatni kod `gl.getError()`;
- `ctx` — stan kontekstu WebGL;
- `shader` — link status programu trójkątów i linii.

Interpretacja najważniejszych przypadków:

- `mesh=0` / `tri=0` → problem budowy modelu/payloadu;
- `mesh>0`, ale `draw=0/...` → problem ścieżki draw;
- `ndc` daleko poza `-1..1` → problem kamery/macierzowania;
- `gl != 0x0000` lub `shader=FAIL` → błąd WebGL/shadera;
- `ctx=LOST` → utrata kontekstu GPU;
- `mesh>0`, `draw>0`, `ndc` w zakresie, `gl=0x0000`, `ctx=OK`, `shader=OK/OK`, a ekran nadal biały → podejrzenie warstwy raster/compositor/ANGLE/sterownika, nie geometrii ani kamery.

## Test RED → GREEN

Nowy test: `tools/test_r7_8d_render_diagnostics.js`.

Przed implementacją: 0/2 GREEN — brak `renderDiagnostics()` i brak widocznego panelu.

Po implementacji: 2/2 GREEN.

Historyczny test R7.8c dotyczący cache-bustera uogólniono semantycznie: oba viewery muszą używać tego samego tokena R7.8c lub nowszego. Sama logika wielostopniowego fit pozostaje testowana bez zmian.

## Weryfikacja

- R1–R6: 122/122 GREEN
- R7 Python: 59/59 GREEN
- R7.8d JS: 2/2 GREEN
- razem: 183/183 GREEN
- master guardrail: 5/5 GREEN
- `py_compile`: 326/326 PASS
- `node --check`: 10/10 PASS
- release smoke: PASS
- cache/pyc w finalnym ZIP: 0

## Co sfotografować

Uruchomić program, odczekać około 5–10 s i zrobić screenshot tak, aby cały panel `R7.8d DIAG` był czytelny. Następnie otworzyć `Osobne okno` i zrobić drugi screenshot z jego panelem diagnostycznym. Te dwie wartości rozdzielą problem budowy mesha, kamery, WebGL oraz natywnego compositora bez dalszego zgadywania.
