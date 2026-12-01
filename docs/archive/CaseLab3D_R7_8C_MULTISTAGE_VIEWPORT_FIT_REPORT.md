# CaseLab 3D R7.8c — Multistage Viewport Fit Recovery

## Cel

R7.8c naprawia przypadek, w którym Mini3D ma żywy kontekst WebGL (`gl=ready`), projekt jest zsynchronizowany (`model konstrukcyjny · rN`), canvas zajmuje prawidłową powierzchnię, ale model pozostaje niewidoczny.

## Przyczyna

R7.8b wykonywał tylko jeden automatyczny refit kamery po pierwszej zmianie viewportu. Start Edge/WebView2 może jednak przejść przez kilka kolejnych rozmiarów przejściowych, np. `1×500 → 4×500 → 640×480`.

Jeżeli pierwszy refit został wykonany dla nadal skrajnie wąskiego `4×500`, kamera wyliczała bardzo dużą odległość. Kolejna zmiana do właściwego `640×480` aktualizowała canvas i aspect ratio, lecz R7.8b nie wykonywał już następnego refitu. Model mógł więc pozostać praktycznie niewidoczny mimo poprawnego WebGL i poprawnego payloadu projektu.

## Zmiana produkcyjna

W `web/live_viewer.js` `_handleViewportResize()` porównuje aktualny rozmiar CSS z rozmiarem użytym przez ostatnie `fit()`. Każda realna zmiana większa niż 1 px wykonuje ponowny `fit()`; brak zmiany wykonuje tylko zwykły `draw()`.

Zmiana:

- nie przebudowuje geometrii,
- nie modyfikuje payloadu projektu,
- nie zmienia SCAD/STL,
- nie zmienia warstwy DPI/SetParent z R7.8a,
- działa zarówno dla Mini3D osadzonego, jak i `Osobne okno`, ponieważ oba korzystają z `live_viewer.js`.

Oba entry pointy używają cache-bustera `live_viewer.js?v=R7.8c`.

## Test regresyjny

Dodano `tools/test_r7_8c_multistage_viewport_fit.py`.

Test RED dla R7.8b:

- start: `1×500`,
- pierwszy przejściowy viewport: `4×500`,
- docelowy viewport: `640×480`,
- R7.8b wykonywał tylko 1 refit i pozostawiał rozmiar fit na `4×500`.

Po R7.8c test wymaga 2 refitów i końcowego rozmiaru fit `640×480`.

## Weryfikacja

- R1–R4: 100/100 GREEN
- R5–R6: 22/22 GREEN
- R7: 59/59 GREEN
- razem: 181/181 GREEN
- master guardrail: 5/5 GREEN
- `py_compile`: 326/326
- `node --check`: 10/10
- release smoke: PASS

Geometria `caselab_core`, `caselab_geometry` i `reference_geometry` pozostaje bez zmian względem R7.8b.
