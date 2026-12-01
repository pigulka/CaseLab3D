# CaseLab 3D — R7.8h WebGL Hardware Fallback & Context Safety

## Cel

R7.8h utwardza inicjalizację i odzyskiwanie WebGL pod kątem słabszych / zintegrowanych GPU oraz starszych sterowników w WebView2, bez zmian geometrii CaseLab 3D.

## Ważna obserwacja z diagnostyki użytkownika

Na słabszym laptopie diagnostyka wcześniejszej wersji pokazała jednocześnie:

- `fb=COLOR`,
- `gl=0x0000`,
- `ctx=OK`,
- `shader=OK/OK`.

To oznacza, że w tej konkretnej klatce kontekst WebGL istniał, shadery działały, draw calle wykonywały się i framebuffer zawierał kolorowe piksele modelu. R7.8h nie zakłada więc, że potwierdzoną przyczyną był `context loss`; wprowadza kompatybilnościowe zabezpieczenia, które są bezpieczne także wtedy, gdy problem leży w prezentacji statycznej klatki przez WebView2/compositor.

## Zmiany R7.8h

### 1. Wspólna fabryka kontekstu WebGL

Dodano `web/webgl_context.js`.

Profil podstawowy:

- `antialias: true`,
- `alpha: false`,
- `depth: true`,
- `stencil: false`,
- `preserveDrawingBuffer: true`,
- `failIfMajorPerformanceCaveat: false`,
- `powerPreference: "default"`.

`alpha:false` pozostaje celowo: Mini3D jest nieprzezroczystym viewerem i nie potrzebuje dodatkowej ścieżki alpha-compositing.

Jeżeli profil podstawowy nie utworzy kontekstu, wykonywany jest fallback:

- WebGL1,
- `antialias: false`,
- bez `powerPreference`,
- pozostałe bezpieczne atrybuty zachowane.

Ostatnia próba używa `experimental-webgl` z profilem kompatybilnym.

### 2. Zachowanie statycznej klatki po compositingu

`preserveDrawingBuffer:true` jest ustawione jawnie dla FAST i STL. Viewer CaseLab nie wymaga ciągłej animacji; ma zachowywać ostatnią narysowaną klatkę także po reparentingu HWND, zmianie widoczności i ponownym pokazaniu okna WebView2.

### 3. Context loss / restore

FAST (`live_viewer.js`):

- `webglcontextlost` zatrzymuje nowe operacje GPU i daje przeglądarce czas na odzyskanie kontekstu,
- ostatni payload projektu i widoczności pozostaje w pamięci CPU,
- `webglcontextrestored` tworzy od nowa shadery i bufory oraz wykonuje pełny rebuild ostatniego projektu,
- jeżeli odzyskanie zasobów się nie powiedzie, pozostaje awaryjny reload strony.

STL (`stl_viewer.js`):

- po odzyskaniu kontekstu program i bufory są tworzone ponownie,
- zachowane CPU-owe `vertices` i `normals` są reuploadowane bez ponownego pobierania STL,
- awaryjny reload pozostaje jako ostatnia bramka.

### 4. Niezależne konteksty viewerów

Audyt potwierdził, że architektura już wcześniej była poprawna w tym zakresie:

- FAST korzysta z `<canvas id="viewer">`,
- STL/Exact korzysta z `<canvas id="exactViewer">`,
- każdy `CaseLabLiveViewer` / `CaseLabSTLViewer` tworzy własny kontekst dla własnego canvasa,
- osobne okno Mini3D jest osobną stroną DOM, więc również ma własne instancje i canvasy.

R7.8h nie wprowadza współdzielenia kontekstu między oknami.

### 5. Czyszczenie framebufferu

FAST i STL już przed R7.8h wykonywały jawne `gl.clear(COLOR_BUFFER_BIT | DEPTH_BUFFER_BIT)` przed rysowaniem. Nie dodano redundantnej warstwy czyszczenia ani stencila, ponieważ profil kontekstu ma `stencil:false`.

### 6. Cache busting

- `webgl_context.js?v=R7.8h`,
- `live_viewer.js?v=R7.8h`,
- `stl_viewer.js?v=R7.8h` w desktop viewerze.

`viewport.js` pozostaje `R7.8g`, ponieważ R7.8h nie zmienia logiki viewportu/HiDPI.

## TDD / Safety-Net

Dodano `tools/test_r7_8h_webgl_compatibility.py`.

Cykl RED → GREEN:

1. test fabryki bezpiecznego kontekstu i fallbacku MSAA,
2. test użycia wspólnej fabryki przez FAST/STL oraz odbudowy zasobów,
3. test osobnych canvasów/kontekstów FAST i Exact,
4. test kolejności cache-bustera w web app,
5. test odroczenia uploadów GPU, gdy kontekst jest utracony.

Pierwsza wersja testu poprawnie była RED na bazie R7.8g. Po wdrożeniu R7.8h wszystkie 5 testów są GREEN.

## Zakres zmian względem R7.8g

Zmodyfikowano tylko:

- `web/live_viewer.js`,
- `web/stl_viewer.js`,
- `web/desktop_viewer.html`,
- `web/index.html`,
- `tools/test_r7_8g_production_cleanup.py` — kontrakt cache-bustera dopuszcza nowszy release,
- dodano `web/webgl_context.js`,
- dodano `tools/test_r7_8h_webgl_compatibility.py`.

Runtime JSON przywrócono do stanu bazowego przed pakowaniem.

## Geometria

Drzewa geometrii są bitowo identyczne z R7.8g:

- `caselab_core`: `c63e84a50aa93c0f825be6aa20d79f1f140cfcfd12a833dbefb0a4d9133397d9`,
- `caselab_geometry`: `478b291bf5a794939bfc30a7aa05a77700fd98dba10237a7f964e39ee90b4068`,
- `reference_geometry`: `a1ffcfe6f1c009bf037e62b56ebfc46b4c7e7a42691f5a0a297d95a22c535095`.

## Weryfikacja katalogu roboczego

- pełny pakiet `test_r*.py`: **192/192 GREEN**,
- R7.8h Safety-Net: **5/5 GREEN**,
- Master Architecture Guardrail: **5/5 GREEN / 0 naruszeń**,
- `py_compile`: **329/329 PASS**,
- `node --check web/*.js`: **11/11 PASS**,
- `tools/release_smoke_test.py`: **PASS**.

Finalne archiwum jest dodatkowo weryfikowane po ponownym rozpakowaniu.
