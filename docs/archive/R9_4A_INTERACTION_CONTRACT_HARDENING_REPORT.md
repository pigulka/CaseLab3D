# R9.4A — Interaction Contract Hardening

Status: **PASS**

## Zakres
- Utrwalenie naprawy R9.3D14 jako jawnego kontraktu `CaseLabApp -> PreviewSelectionEditController`.
- Usunięcie tymczasowej diagnostyki R9.3D13/D14 z kodu produkcyjnego.
- Rozszerzenie istniejącego testu D14 o: zwykły krok 1 mm, Shift x10, Ctrl 0.1 mm i blokadę TFT.
- Rozszerzenie `release_smoke_test.py` o obowiązkowe delegaty DISPLAY:
  - `normalize_preview_display_target()`
  - `get_preview_display_position_fields()`
  - `get_preview_display_target_label()`

## Walidacja
- Pakiet interakcji TFT: **21/21 PASS**.
- Cały blok `tools/test_r9*.py` pod Xvfb: **221 PASS + 7 subtests PASS**.
- `tools/release_smoke_test.py`: **PASS**.
- `py_compile` kluczowych zmienionych modułów: **PASS**.
- Brak zmian geometrii / OpenSCAD / STL.

## Wniosek
Granica DISPLAY naprawiona w D14 jest teraz chroniona kontraktowo przed regresją podczas dalszego refaktoru. Tymczasowy tracing nie pozostaje w ścieżce produkcyjnej.
