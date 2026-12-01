# CaseLab 3D — R9.7J Rare-Path NameError Hardening

Base: **R9.7I_RUNTIME_NAMESPACE_HARDENING** — manual PASS.

## Cel
Po zaakceptowaniu R9.7I wykonano szerszy audyt statyczny rzadziej używanych ścieżek UI/runtime pod kątem nazw, które mogą ujawnić się dopiero po wejściu w konkretny dialog lub wariant podglądu. Audyt ujawnił kilka latentnych `NameError`, niewidocznych w zwykłej pracy i wcześniejszych testach.

## Zmiany produkcyjne
Zakres jest celowy i nie zmienia geometrii modelu ani kontraktów SCAD/STL.

1. **Okna eksportu i paczki do druku**
   - `caselab_runtime/print_package.py`
   - `caselab_runtime/export_execution_parts/export_presets.py`
   - `caselab_runtime/export_execution_parts/stl_selection.py`
   - usunięto literówki `tself` → `self`, które powodowały `NameError` przy otwieraniu rzadziej używanych okien postępu/wyboru części.

2. **Jawne zależności modułów eksportu**
   - `export_presets.py`, `png_generation.py`, `process_validation.py`
   - jawne importy `AsyncExportJob`, `PrintExportCancelled`, `zlib`; `PIL_AVAILABLE` wyprowadzane z realnie zaimportowanego `Image`.
   - usuwa zależność od przypadkowego/globalnego namespace.

3. **Podgląd i karta wymiarowa**
   - `caselab_ui/preview/selected_dimension_overlay.py`: opis zaznaczonego otworu korzysta z rzeczywistej `app.holes`, bez niezdefiniowanego `holes_override`.
   - `caselab_ui/preview/lid_top_view_renderer.py`: jawnie wyliczany `display_selected` przed użyciem do koloru etykiety LCD.
   - `caselab_runtime/preview_tools_overlays.py`: stały tag `preview_3d_disabled` zamiast niezdefiniowanego `tag`.

4. **Tooltipy i raport projektu**
   - `caselab_ui/tooltips.py`: identyfikacja kontrolek używa przekazanego `app`, nie niezdefiniowanego `self`.
   - `caselab_runtime/project_reports.py`: jawnie definiowane `dx/dy` środka wyświetlacza przed użyciem w raporcie docisku LID.

Łącznie zmieniono **10 plików produkcyjnych**, wszystkie wymienione w `verification/R9_7J_PRODUCTION_HOTFIX_MANIFEST.json`.

## Testy regresyjne
Dodano `tools/test_r9_7j_rare_path_nameerror_hardening.py` — 7 testów obejmujących:
- brak `tself` w produkcyjnych ścieżkach dialogów,
- poprawny kontekst tooltipów,
- dynamiczny smoke opisu zaznaczonego otworu,
- inicjalizację `display_selected`,
- bezpieczny tag podglądu legacy,
- jawne `dx/dy` raportu,
- jawne zależności modułów eksportu.

Dodatkowo usunięto odziedziczony, redundantny katalog `r97d_work/` z paczki oraz ustabilizowano test R6.3 przez oczekiwanie na zakończenie kolejki workera przed kasowaniem katalogu tymczasowego. To jest wyłącznie porządkowanie/test determinism — bez zmiany kodu produkcyjnego.

## Walidacja
- kompletna kolekcja: **628 testów**,
- R1–R5: **187/187 PASS + 33 subtesty**,
- R6 + R8: **37/37 PASS**,
- R7: **70/70 PASS + 154 subtesty**,
- R9: **307/307 PASS + 7 subtestów**,
- Z: **27/27 PASS + 11 subtestów**,
- razem: **628/628 PASS + 205 subtestów**,
- architecture guardrail: **5/5 PASS**,
- `py_compile` produkcji: **269/269 PASS**,
- `release_smoke_test.py`: **PASS**.

## Zamrożone obszary
Byte-identyczne względem R9.7I:
- `caselab_core` — tree SHA256 `504540de25b7b6d0a06e28a823c860d7066ea7370c7e0fd4f8ca11ad30da8cee`,
- `caselab_geometry` — tree SHA256 `9d0be956b2fd6db222c27f53d87454c2c4a8292fe21355addae814821da09773`,
- `reference_geometry` — tree SHA256 `8b229d539bcaf5b64ccc1702f35418849d608194aa9e0b2400523138a9265155`,
- `caselab_ui/top_status_bar.py` — bez zmian,
- `web/desktop_viewer.html` — bez zmian.

W szczególności R9.7J nie zmienia zaakceptowanej geometrii panelu **Opcje**, Mini3D, położenia panelu postępu ani geometrii wydruku.
