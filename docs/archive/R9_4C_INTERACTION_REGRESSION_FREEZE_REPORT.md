# CaseLab 3D — R9.4C Interaction Regression Freeze

## Status
PASS

## Cel
Zamrozić ręcznie potwierdzone zachowanie interakcji po R9.4B bez dodawania nowych funkcji i bez zmian geometrii.

## Zamrożony kontrakt
- ruchomy TFT: mysz + klawiatura korzystają ze wspólnego kontraktu pozycji,
- strzałka podstawowa: 1.0 mm przy wyłączonym snapie,
- Shift + strzałka: krok x10,
- Ctrl + strzałka: 0.1 mm,
- blokada ruchomego TFT zatrzymuje ruch klawiaturą,
- stale multi-selection presetu nie może przejąć strzałki po kliknięciu TFT,
- `tilting_display_flap` musi mapować przez delegaty CaseLabApp do `lid_display_x/lid_display_y`,
- cały zespół ruchomego TFT zachowuje offsety elementów podczas przesuwania,
- Sketch i Mini3D kończą w jednym wykonawcy `move_selected_preview_element_by_arrow()`.

## Fixture regresyjny Future1
Do `verification/R9_4C_FUTURE1_INTERACTION_BASE.caselab.json` dodano dokładny projekt użyty do ręcznego odtworzenia problemu.
SHA256 fixture: `62e314efa113accf9f03cb39b450554e79fb5c7a08b961a2534014ddecda362a`.

Kluczowy przypadek testowy:
- `lid_display_x`: 0.0 -> 1.0 mm,
- `lid_inside_tft_zero_x`: 7.0 -> 8.0 mm,
- Y pozostaje 24.0 mm,
- aktywna wcześniej grupa presetu nie przechwytuje ruchu TFT.

## Zmiany
- dodano `tools/test_r9_4c_interaction_regression_freeze.py` — 6 nowych kontraktów,
- dodano jawne markery FREEZE przy wykonawcy ruchu i delegatach DISPLAY,
- rozszerzono `release_smoke_test.py` o kontrolę markerów, testu i fixture,
- zaktualizowano kanoniczną granicę kolekcji z 542 do 548 testów.

## Walidacja
- R9: `227 passed, 7 subtests passed`,
- kontrakt R9.4C + D10-D14: `12/12 PASS`,
- R1 collection/environment: `8/8 PASS`,
- pytest collection: `548 tests collected`,
- py_compile: `423/423 PASS`,
- release smoke Z160: PASS.

## Izolacja geometrii
Bitowo identyczne względem R9.4B:
- `caselab_core`: IDENTICAL,
- `caselab_geometry`: IDENTICAL,
- `reference_geometry`: IDENTICAL.

Brak zmian OpenSCAD/STL/geometrii.

## Reguła dalszego rozwoju
Obszar interakcji TFT/Sketch/presetów jest zamrożony. Każda przyszła zmiana routingu klawiatury, selekcji DISPLAY, delegatów DISPLAY, blokad albo ruchu grupowego musi przejść R9.4C oraz regresje D10-D14 przed akceptacją.
