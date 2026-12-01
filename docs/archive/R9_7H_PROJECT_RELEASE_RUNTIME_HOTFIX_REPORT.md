# R9.7H — Project Release Runtime Hotfix

## Źródło błędu
Manualny log Windows z 2026-09-29 pokazał `NameError: name 're' is not defined` w dwóch ścieżkach:
- generowanie dokumentacji wydania (`_write_project_release_documentation`),
- otwieranie Centrum wydań (`_project_release_root`).

## Audyt przyczyny
Statyczny audyt symboli całego `caselab_runtime/project_releases.py` wykazał trzy niezdefiniowane globalne nazwy używane w runtime:
- `re` — używane do sanitizacji nazw i numerów rewizji,
- `copy` — używane przez `copy.deepcopy()` przy tworzeniu numerowanego wydania,
- `APP_VERSION_LABEL` — użyte bezpośrednio przy tytule okna dokumentacji.

Oznacza to, że sam `import re` naprawiłby tylko pierwsze zgłoszone kliknięcia, ale pozostawiłby dwie kolejne pułapki runtime.

## Poprawka produkcyjna
Zmodyfikowano wyłącznie `caselab_runtime/project_releases.py`:
1. dodano `import re`,
2. dodano `import copy`,
3. bezpośrednie `APP_VERSION_LABEL` zastąpiono istniejącym bezpiecznym kontraktem `self._app_constant('APP_VERSION_LABEL', 'CaseLab 3D')`.

Nie zmieniono geometrii, Mini3D, panelu Opcje, eksportu STL/SCAD ani zaakceptowanego UI R9.7G.

## Zabezpieczenie regresji
Dodano `tools/test_r9_7h_project_release_import_regression.py`, który:
- wykrywa niezdefiniowane globalne symbole w kontrolerze wydań,
- wykonuje sanitizację ścieżki RELEASES,
- wykonuje zapis trzech plików dokumentacji z nazwą zawierającą polskie znaki.

Manifest `verification/R9_7H_PRODUCTION_HOTFIX_MANIFEST.json` dopuszcza dokładnie jeden zmieniony plik produkcyjny.

## Walidacja
- testy R9.7H + freeze R9.7B/R9.7F/R9.7G: 15/15 PASS,
- pełny blok R9 pod Xvfb: 297/297 PASS + 7 subtestów,
- `release_smoke_test.py`: PASS,
- `py_compile` zmienionego kontrolera i zamrożonego toolbaru: PASS.

Uwaga: pierwsze uruchomienie całego bloku R9 bez wirtualnego ekranu zgłosiło wyłącznie oczekiwane błędy Tk (`couldn't connect to display :0`). Ten sam blok uruchomiony poprawnie pod Xvfb przeszedł 297/297.
