# R9.7K — Tk Parent Proxy Hotfix

## Źródło błędu
Log z Windows/Python 3.14 ujawnił, że `messagebox.askokcancel(..., parent=self)` otrzymywał kontroler runtime eksportu jako rodzica. Dynamiczny `_TkControllerParentProxy` przekazywał `tk`, `_w` i `_root`, ale nie pełny minimalny protokół `tkinter.Misc` wymagany przez `commondialog`: `_options`. W efekcie lookup spadał do `ExportRuntimeFacade.__getattr__`, a następnie do allowlisty `ExportExecutionContext`, która prawidłowo odrzucała prywatne `_options`.

## Poprawka
Rozszerzono wyłącznie `_TkControllerParentProxy` o jawne delegacje do rzeczywistego `CaseLabApp`:
- `_options(...)` — wymagane przez messagebox/simpledialog/commondialog,
- `_register(...)` — callbacki przetwarzane przez `_options`,
- `children` i `_last_child_ids` — minimalny kontrakt mastera wymagany przez `Toplevel`,
- kontrolowane przekazanie zapisu `_last_child_ids` do hosta Tk.

Nie dodano ogólnego `__getattr__` do hosta, więc nie obchodzimy architektonicznej allowlisty `ExportExecutionContext`.

## Zakres
Zmiana produkcyjna: tylko `caselab_app/runtime_controller_registry.py`.
Brak zmian w geometrii, SCAD/STL, Mini3D, TFT i panelu Opcje.

## Walidacja
- test kontraktowy R9.7K + freeze/audyt R9.7B/J: **18/18 PASS**,
- cały blok `tools/test_r9_*.py` pod Xvfb: **312/312 PASS + 7 subtestów**,
- guardraile architektury R1/R3/R4/R5/R6: **17/17 PASS**,
- `release_smoke_test.py`: **PASS**,
- `py_compile` produkcji: **269/269 PASS**,
- `caselab_core`, `caselab_geometry`, `reference_geometry`: **byte-identical** względem R9.7J.

## Zakres ryzyka
Hotfix nie zmienia zachowania eksportu ani geometrii. Naprawia wyłącznie adapter rodzica Tk używany przez kontrolery runtime. Dzięki temu istniejące wywołania `parent=self` i `Toplevel(self)` trafiają do rzeczywistego hosta Tk bez otwierania ogólnego dostępu kontrolerów do pól aplikacji.
