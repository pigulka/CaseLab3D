# R9.6A — Status & Action Feedback Polish

## Cel
Uporządkowanie semantyki górnego paska statusu bez zmiany geometrii, eksportera ani zamrożonego routingu interakcji.

## Zmiany produkcyjne
- Nowy projekt (`Zapis: nowy`) jest stanem informacyjnym, a nie ostrzeżeniem.
- `PNG: niewygenerowane` jest neutralne; częściowy komplet PNG jest ostrzeżeniem; `PNG: 6/6` jest stanem OK.
- `Preview` ujednolicono językowo do `Podgląd`.
- STL rozróżnia:
  - `STL: niewygenerowany` — neutralnie,
  - `STL: brak` — oczekiwany artefakt nie powstał,
  - `STL: błąd` / `błąd statusu` — rzeczywisty błąd,
  - `STL: OK` — poprawny plik.
- OpenSCAD rozróżnia:
  - `OpenSCAD: niewskazany` — ostrzeżenie funkcjonalne, projektowanie nadal działa,
  - `OpenSCAD: ścieżka błędna` — błąd zapisanej konfiguracji,
  - `OpenSCAD: OK` — poprawna instalacja.
- Komunikaty robocze opisują następny krok bez przedstawiania niewykonanej opcjonalnej operacji jako awarii.
- Tooltipy STL/OpenSCAD wyjaśniają znaczenie statusów.

## Walidacja
- Nowe kontrakty R9.6A: 6/6 PASS.
- Toolbar + R9.4/R9.5 + R9.6A: 34/34 PASS pod Xvfb.
- Cały blok R9: 247 PASS + 7 subtests PASS.
- R1 collection/environment: 8/8 PASS.
- Kolekcja: 568 testów.
- release_smoke_test.py: PASS.
- py_compile: 426/426 PASS.
- `caselab_core`: bit-identical z R9.5B.
- `caselab_geometry`: bit-identical z R9.5B.
- `reference_geometry`: bit-identical z R9.5B.

## Zakres zmian
Brak zmian w geometrii, OpenSCAD/SCAD, STL, Mini3D lifecycle, routingu klawiatury TFT i logice presetów.
