# CaseLab 3D — R9.7I Runtime Namespace Hardening

Base: **R9.7H_PROJECT_RELEASE_RUNTIME_HOTFIX** (manual PASS).

## Cel
Po błędzie runtime ujawnionym w R9.7G/R9.7H wykonano prewencyjny audyt podobnych zależności od modułów standardowych, które mogły ujawnić `NameError` dopiero po wejściu w rzadziej używaną ścieżkę UI.

## Zmiany produkcyjne
Wyłącznie jawne importy — bez zmian geometrii, SCAD/STL, Mini3D, układu panelu Opcje ani logiki domenowej:

- `caselab_runtime/app_workflow_actions.py`
  - `import json`
  - `from pathlib import Path`
- `caselab_runtime/calibration_control_center.py`
  - `import sys`
- `caselab_runtime/project_center_constraints.py`
  - `import copy`
- `caselab_ui/wizards/new_case_wizard.py`
  - `import sys`

Eliminuje to ukryte zależności od globalnego namespace aplikacji lub ścieżek wykonywanych dopiero po otwarciu konkretnego narzędzia.

## Zabezpieczenia regresyjne
Dodano:
- `tools/test_r9_7i_runtime_namespace_hardening.py`
- `verification/R9_7I_PRODUCTION_HOTFIX_MANIFEST.json`

Zaktualizowano test freeze R9.7B tak, aby świadomie dopuszczał wyłącznie cztery pliki produkcyjne R9.7I.

## Walidacja
- testy celowane R9.7B/R9.7H/R9.7I: **12/12 PASS**
- pełny blok `tools/test_r9_*.py` pod Xvfb: **300/300 PASS + 7 subtestów**
- `release_smoke_test.py`: **PASS**
- `py_compile` zmienionych modułów: **PASS**

## Zakres zamrożony
R9.7I nie zmienia zaakceptowanego wyglądu R9.7F/R9.7G ani poprawki `project_releases.py` z R9.7H.
