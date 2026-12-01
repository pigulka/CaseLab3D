# CaseLab 3D — R9.7M Audit Report Version Namespace Hotfix

## Źródło
Manualny test Windows R9.7L podczas przygotowania paczki do druku zatrzymał się w oknie „Raport audytu” z komunikatem:

`name 'APP_VERSION_LABEL' is not defined`

Ścieżka prowadziła przez `print_package.py` do `ProjectAuditController.write_audit_report_files()`.

## Przyczyna
`caselab_runtime/project_audit.py` używał gołego symbolu `APP_VERSION_LABEL` podczas budowania nagłówka raportu audytu, ale moduł nie importował tej stałej ani nie wiązał jej do własnego namespace.

## Poprawka produkcyjna
Jedyna zmiana produkcyjna względem R9.7L:

- `caselab_runtime/project_audit.py`
  - dodano jawny import `APP_VERSION_LABEL` z autorytatywnego `caselab_core.version_info`.

Nie zmieniono geometrii, SCAD/STL, Mini3D, TFT, panelu Opcje ani mechanizmu eksportu.

## Zabezpieczenie regresji
Dodano `tools/test_r9_7m_audit_report_version_namespace.py`:

1. faktycznie wykonuje `write_audit_report_files()` i wymaga utworzenia TXT + HTML bez `NameError`,
2. pilnuje jawnego importu wersji w `project_audit.py`.

Zaktualizowano licznik kolekcji testów z 638 do 640.

## Walidacja
- R9.7M + final release audit: 8/8 PASS
- kolekcja / environment / R9.7M: 10/10 PASS
- cały blok R9: 319/319 PASS + 7 subtestów
- blok Z: 27/27 PASS + 11 subtestów
- architecture guardrails: 17/17 PASS
- `py_compile`: 269/269 PASS
- `release_smoke_test.py`: PASS
- porównanie produkcji R9.7L → R9.7M: zmieniony wyłącznie `caselab_runtime/project_audit.py`

## Status
R9.7M jest minimalnym hotfixem dla błędu wykrytego w rzeczywistym przebiegu „Paczka do druku”.
