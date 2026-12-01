# R9.7D — OPTIONS PANEL BALANCED STRETCH

**DECISION: PASS**

Zakres zmiany został ograniczony do górnego panelu `Opcje` w `caselab_ui/top_status_bar.py`.

## Zmiana UI

- maksymalna szerokość panelu: **1080 px** (R9.7C: 840 px),
- minimalna szerokość adaptacyjna: **640 px** (R9.7C: 520 px),
- panel pozostaje wyrównany do lewej,
- na typowym pulpicie 1600 px narzędzia projektowe układają się w **2 czytelne rzędy**,
- panel nadal nie rozciąga się na całą szerokość aplikacji,
- automatyczne zawijanie przy zwężaniu okna pozostaje aktywne.

## Zakres bezpieczeństwa

Nie zmieniono Mini3D, TFT, geometrii, SCAD/STL, eksportu ani zaakceptowanego położenia panelu generowania modelu.

## Walidacja

- `tools/test_r9_toolbar_ergonomics.py`: **9/9 PASS** pod Xvfb,
- release/UI regression set: **25/25 PASS** pod Xvfb,
- `tools/release_smoke_test.py`: **PASS**,
- `py_compile caselab_ui/top_status_bar.py`: **PASS**.

Production tree SHA256: `e16f512c3d20112dd9174d9531c82f9cab4cd354e256152a4295325f77719c0c`
