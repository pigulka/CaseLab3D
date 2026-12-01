# R3 — Core Geometry & Async Exporter Boundary Refactoring — Final Summary

## 1. Cel bloku R3

Blok R3 porządkuje granice pomiędzy warstwą UI, asynchronicznym eksportem oraz domeną geometrii CaseLab 3D. Punktem wejściowym był zamrożony baseline R2:

- `CaseLab3D_Z160_R2_CONSOLIDATED_OPENSCAD_ENGINE.zip`
- SHA256: `ca98dc1a82f11dae6704f7ba16ab00241c1c28eddac83ad076f4c2af593652cd`
- safety-net wejściowy: `241/241 GREEN`

R3 nie zmienia algorytmów modelowania brył. Refaktoryzacja dotyczy granic modułowych, hermetyzacji stanu i jawnych kontraktów danych.

## 2. R3.1 — Async Exporter Boundary & Headless Audit

R3.1 wykazał i formalnie zamroził, że `caselab_core/async_exporter.py` jest headless:

- brak importów `caselab_ui`, `tkinter`, `customtkinter`, `caselab_app` i `caselab_runtime`,
- brak własnej pętli `asyncio`,
- jeden daemon worker `Thread + Queue`,
- callbacki worker -> UI/event-loop przechodzą przez neutralny `AsyncExportEventLoop.call_later()`,
- proces OpenSCAD jest delegowany do `ScadEngineProcessRunner`,
- pliki tymczasowe są izolowane per job przez unikalny staging i atomową publikację.

Dodano 5 kontraktów R3.1 obejmujących czysty import, callback marshalling, cancel/shutdown, izolację stagingu oraz stabilność reprezentatywnego SCAD.

Wynik kroku:

- `246/246 PASSED`,
- `177/177 subtests`,
- 0 warnings,
- produkcja względem R2: `0 CHANGED`.

Artefakt R3.1:

- SHA256: `b1f9b65ddf9953becadbb2cb2980567404c674244d67970326ce2d3dee2da3d2`

## 3. R3.2 — Exporter Public Boundary & WebExportRunner

R3.2 usunął zależność zewnętrznego konsumenta od prywatnej metody `AsyncExporter._execute()`.

W `AsyncExporter` opublikowano jawny synchroniczny boundary:

```python
execute_export(job) -> AsyncExportResult
```

Publiczna metoda jest cienkim wrapperem istniejącej implementacji i nie duplikuje logiki. Przez ten sam boundary przechodzą:

- worker kolejki `AsyncExporter`,
- `WebExportRunner` w `caselab_web_server.py`.

Zachowano bez zmian staging, timeout, anulowanie, validator, metadata, stdout/stderr, argv OpenSCAD i strukturę `AsyncExportResult`.

Cykl TDD:

- przed zmianą: `5/5 RED`,
- po zmianie: `5/5 GREEN`.

Wynik kroku:

- `251/251 PASSED`,
- `177/177 subtests`,
- 0 warnings,
- zmienione produkcyjnie wyłącznie `caselab_core/async_exporter.py` i `caselab_web_server.py`,
- `caselab_geometry/*`: 100% identyczne względem R3.1,
- wszystkie `*.scad`: 100% identyczne.

Artefakt R3.2:

- SHA256: `92a62d301853f0203e444177b2c51bb7140e70f5e9402799e4e103c6adf8a587`

## 4. R3.3 — Geometry Core Interfacing & Model Parameter Decoupling

R3.3 ustanowił publiczną granicę danych wejściowych geometrii:

- `caselab_geometry/parameter_contract.py`
- `prepare_geometry_params(params, *, shape=...)`

Boundary wykonuje wyłącznie:

1. głęboki snapshot (`deepcopy`) przekazanego Mappingu,
2. deterministyczne zastosowanie defaultów tylko dla brakujących fundamentalnych wymiarów,
3. walidację podstawowych relacji fizycznych przed wejściem do generatora.

Walidowane są m.in.:

- gabaryty obudowy,
- grubości ścian, dna i LID,
- wymiary PCB,
- `corner_r`,
- relacje ścian do dostępnego wnętrza,
- odpowiednie parametry geometrii okrągłej.

Publiczne generatory prostokątny i okrągły przechodzą przez ten sam kontrakt. Dalsza historyczna logika modelowania Z160 pozostaje bez zmian.

Cykl TDD:

- kontrakt R3.3: `5/5 GREEN`, 9 subtests,
- kanoniczne profile SCAD: `10/10` bitowo identyczne względem R3.2,
- źródłowe `*.scad`: `6/6` identyczne.

Wynik kroku:

- `256/256 PASSED`,
- `186/186 subtests`,
- 0 warnings,
- `py_compile 340/340`,
- Master Guardrail `5/5 GREEN`,
- release smoke `Z160 PASS`.

Artefakt R3.3:

- SHA256: `1377f53248174d2b84435357ead1bff8a7dc4b0a5eed752d795783c2cdbf2d99`

## 5. Architektura po R3

Po zamknięciu R3 obowiązują trzy jawne granice:

### UI / event loop

UI nie jest zależnością Core. Tkinter jest podłączany wyłącznie adapterem `TkAsyncExportEventLoopAdapter` w composition root.

### Export execution

Zewnętrzni konsumenci uruchamiają pojedynczy eksport przez publiczne `AsyncExporter.execute_export()`. Prywatne `_execute()` jest wyłącznie detalem implementacji klasy.

### Geometry parameter boundary

Generator geometrii nie pracuje bezpośrednio na mutowalnym słowniku aplikacji. Otrzymuje przygotowaną prywatną migawkę po deterministycznym defaultingu i walidacji.

W rezultacie kierunek zależności jest jednoznaczny:

```text
UI / Web adapters
      |
      v
Public Core Export Boundary
      |
      v
Geometry Parameter Boundary
      |
      v
Historical Z160 Geometry / OpenSCAD generation
```

## 6. Niezmienność wyników domenowych

Najważniejszym kryterium R3 była niezmienność poprawnych wyników geometrii.

Potwierdzone kontrakty:

- poprawne profile CaseLab zachowują ten sam tekst OpenSCAD,
- kanoniczny zestaw R3.3: `10/10 BIT-IDENTICAL`,
- źródłowe `*.scad`: `6/6 IDENTICAL`,
- refaktoryzacja nie przenosi ani nie modyfikuje booleanów, transformacji, modułów OpenSCAD ani algorytmów brył.

Nowa walidacja wpływa wyłącznie na dane niekompletne lub fizycznie niespójne: zamiast późnego `KeyError`, `nan` lub ujemnej geometrii boundary zgłasza jawny błąd wejścia.

## 7. Ewolucja safety-net w R3

```text
R2 frozen baseline : 241/241 GREEN
R3.1               : 246/246 GREEN
R3.2               : 251/251 GREEN
R3.3               : 256/256 GREEN
```

Liczba scenariuszy subtestowych wzrosła z 177 do 186. Cały blok działa przy polityce `filterwarnings = error` i kończy się bez warningów.

## 8. R3.4 — Final Consolidation & Baseline Freeze

R3.4 nie wprowadza nowych zmian funkcjonalnych. Do finalnego drzewa dodawany jest wyłącznie niniejszy raport zbiorczy.

Kanoniczny artefakt bloku:

`CaseLab3D_Z160_R3_CONSOLIDATED_CORE_BOUNDARY.zip`

Wymagania artefaktu:

- pełna skonsolidowana aplikacja i test suite,
- brak `.pytest_cache`, `__pycache__`, `*.pyc`, `*.pyo`, `*.log`,
- ZIP integrity PASS,
- finalna weryfikacja wykonywana po świeżym rozpakowaniu dokładnie zamrożonych bajtów archiwum.

Final Acceptance dla zamrożonego artefaktu R3:

- `python -m pytest -q`: **256/256 PASSED**, **186/186 subtests**, **0 warnings**, **RC=0**,
- Master Architecture Guardrail: **5/5 GREEN**, 0 violations,
- `py_compile`: **340/340 PASS**,
- `node --check web/app.js`: **PASS**,
- `python tools/release_smoke_test.py`: **Z160 PASS**, RC=0.

## 9. Status

**R3 CLOSED / CORE GEOMETRY & ASYNC EXPORTER BOUNDARY BASELINE FROZEN**

R3 ustanawia stabilny fundament do dalszej refaktoryzacji: UI, async export i geometria komunikują się przez jawne, testowane kontrakty, a poprawne wyniki OpenSCAD pozostają bitowo niezmienione.
