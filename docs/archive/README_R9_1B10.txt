CaseLab 3D — R9.1B10 EXPORT SAFE_FILENAME FIX

Naprawa błędu po uruchomieniu eksportu/STL:
    NameError: name 'safe_filename' is not defined

Zmiany produkcyjne:
- caselab_runtime/export_execution_parts/base.py
- caselab_runtime/export_execution_parts/stl_selection.py

Dodano test regresyjny:
- tools/test_r9_1b10_export_filename_contract.py

Walidacja:
- kontrakt R9.1B10: 3/3 PASS
- celowane testy eksportu/STL: 15/15 PASS
- py_compile: PASS
- release_smoke_test.py: Z160 PASS

Uwaga: dwa wcześniejsze naruszenia Master Guardrail obecne już w R9.1B9
(parameter_edit_history.py oraz embedded_webview2.py) pozostają bez zmian;
R9.1B10 nie dodaje nowych naruszeń.
