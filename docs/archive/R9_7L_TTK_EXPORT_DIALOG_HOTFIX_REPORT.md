# CaseLab 3D — R9.7L TTK Export Dialog Hotfix

Base: **R9.7K_TK_PARENT_PROXY_HOTFIX**.

## Źródło błędu
Log z Windows/Python 3.14 ujawnił błąd w ścieżce `generate_print_package_basic` → `_open_print_package_progress`: klasyczny `tk.Frame` został utworzony z opcją `padding=18`. `tk.Frame` nie obsługuje opcji `padding`, dlatego Tcl zakończył tworzenie widżetu komunikatem `unknown option "-padding"`.

Audyt całej warstwy eksportu wykazał łącznie pięć analogicznych użyć namespace `tk` dla widżetów/opcji należących do `ttk`:
- `tk.Frame(..., padding=...)` — 2 miejsca,
- `tk.LabelFrame(..., padding=...)` — 1 miejsce,
- `tk.Progressbar(...)` — 2 miejsca.

## Poprawka
Zmiany produkcyjne są ograniczone do 3 plików:

1. `caselab_runtime/print_package.py`
   - `self.ui.tk.Frame(..., padding=18)` → `self.ui.ttk.Frame(...)`,
   - `self.ui.tk.Progressbar(...)` → `self.ui.ttk.Progressbar(...)`.

2. `caselab_runtime/export_execution_parts/export_presets.py`
   - `self.ui.tk.Progressbar(...)` → `self.ui.ttk.Progressbar(...)`.

3. `caselab_runtime/export_execution_parts/stl_selection.py`
   - zewnętrzny `Frame` z `padding=12` → `ttk.Frame`,
   - `LabelFrame` z `padding=8` → `ttk.LabelFrame`.

Pozostałe klasyczne widżety `tk.Label`, `tk.Button`, `tk.Checkbutton`, `tk.Entry` i zwykłe `tk.Frame` bez opcji ttk pozostają bez zmian.

## Test regresyjny
Dodano `tools/test_r9_7l_ttk_export_dialog_widgets.py` — 5 kontraktów:
- skan AST całego `caselab_runtime` blokujący `tk.Progressbar`,
- skan blokujący `tk.Frame/LabelFrame(..., padding=...)`,
- kontrakt okna postępu paczki do druku,
- kontrakt async export progress,
- kontrakt selektora części STL,
- rzeczywisty test Tk pod Xvfb otwierający `_open_print_package_progress()` przez `_TkControllerParentProxy` i sprawdzający `TProgressbar`.

Zaktualizowano także liczniki kolekcji w testach R1.2/R1.3 do aktualnych **638 testów**.

## Walidacja
- kompletna kolekcja: **638 testów**,
- R1–R5: **187/187 PASS + 33 subtesty**,
- R6 + R8: **37/37 PASS**,
- R7: **70/70 PASS + 154 subtesty**,
- R9: **317/317 PASS + 7 subtestów**,
- Z: **27/27 PASS + 11 subtestów**,
- razem segmentami: **638/638 PASS + 205 subtestów**,
- architecture guardrails: **17/17 PASS**,
- `py_compile` produkcji: **269/269 PASS**,
- `release_smoke_test.py`: **PASS**.

Pełny jednorazowy przebieg całej suity w jednym procesie nie został użyty jako kryterium, ponieważ w środowisku kontenera przekroczył limit czasu; zgodnie z wcześniejszym stabilnym trybem projektu pełna kolekcja została zweryfikowana w deterministycznych segmentach.

## Zamrożone obszary
Po usunięciu plików cache katalogi produkcyjne pozostają byte-identyczne względem R9.7K dla:
- `caselab_core`,
- `caselab_geometry`,
- `reference_geometry`,
- `caselab_ui/top_status_bar.py`,
- `web/desktop_viewer.html`.

R9.7L nie zmienia geometrii, SCAD/STL, Mini3D, TFT ani zaakceptowanego układu panelu Opcje.
