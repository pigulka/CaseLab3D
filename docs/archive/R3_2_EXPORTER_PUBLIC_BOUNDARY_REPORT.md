# R3.2 — Exporter Public Boundary & WebExportRunner Refactoring

## Cel

Uszczelnić granicę `AsyncExporter` bez zmiany logiki eksportu, geometrii ani kontraktów REST. Punkt wejściowy R3.2 to zamrożony R3.1:

- `CaseLab3D_Z160_R3_1_ASYNC_EXPORTER_BOUNDARY.zip`
- SHA256 `b1f9b65ddf9953becadbb2cb2980567404c674244d67970326ce2d3dee2da3d2`
- 246/246 GREEN.

## Stan wejściowy / RED

Audyt R3.1 wykazał, że `WebExportRunner` w `caselab_web_server.py` dziedziczy z `AsyncExporter`, ale wykonywał pojedynczy render przez prywatną metodę:

```python
runner._execute(AsyncExportJob(...))
```

Nowy `tools/test_r3_2_exporter_public_boundary.py` został uruchomiony przed modyfikacją produkcji. Wynik: **5/5 RED**. Kontrakty wykazały brak publicznego API, prywatne wywołanie w serwerze web oraz routing workera przez `_execute()`.

## Zmiana produkcyjna

### `caselab_core/async_exporter.py`

Dodano jawny synchroniczny boundary:

```python
def execute_export(self, job: AsyncExportJob) -> AsyncExportResult:
    return self._execute(job)
```

Metoda jest celowo cienka. Nie implementuje ponownie żadnej logiki. Zachowuje dokładnie istniejące:

- staging i atomic publish,
- timeout,
- walidację pliku,
- anulowanie,
- `ScadEngineProcessRunner`,
- stdout/stderr,
- strukturę `AsyncExportResult`,
- metadata i command index.

Worker kolejki `AsyncExporter._worker()` również kieruje zadanie przez `execute_export()`. Prywatne `_execute()` pozostaje detalem implementacji klasy.

### `caselab_web_server.py`

Jedyna zmiana funkcjonalnie neutralna:

```text
runner._execute(...) -> runner.execute_export(...)
```

Nie zmieniono argv OpenSCAD, timeoutów 600/900 s, validatora STL, statusów `RENDER_JOBS`, endpointów HTTP, nazw plików ani mapowania wyniku.

## Kontrakt R3.2

Dodano 5 testów:

1. `AsyncExporter` publikuje callable `execute_export()`.
2. Publiczny boundary jest cienki i zwraca dokładnie ten sam obiekt `AsyncExportResult` z implementacji wewnętrznej.
3. `caselab_web_server.py` nie wywołuje prywatnego `_execute()` i używa `execute_export()`.
4. Worker kolejki również przechodzi przez publiczny boundary.
5. Żaden produkcyjny konsument poza samym `async_exporter.py` nie używa `AsyncExporter._execute()`.

Po refaktoryzacji: **5/5 GREEN**.

## Niezmienność geometrii i artefaktów

Porównanie SHA256 z R3.1:

- kontrolowany zakres produkcyjny: 287 plików,
- ADDED = 0,
- REMOVED = 0,
- CHANGED = 2:
  - `caselab_core/async_exporter.py`,
  - `caselab_web_server.py`.

Domena geometrii:

- `caselab_geometry/*`: 10/10 identyczne,
- wszystkie `*.scad`: 6/6 identyczne.

Zmiana w `caselab_web_server.py` obejmuje wyłącznie nazwę wywoływanej metody. Argumenty `AsyncExportJob`, komendy OpenSCAD, timeout, validator i obsługa wyniku są bitowo tym samym kodem otaczającym wywołanie. Istniejące kontrakty stagingu i R3.1 pozostają GREEN.

## Safety-Net

Przebieg przed finalnym pakowaniem:

- `tools/test_r3_2_exporter_public_boundary.py`: **5/5 PASS**,
- testy celowane R2 staging + R3.1 + R3.2: **14/14 PASS**,
- `python -m pytest -q`: **251/251 PASS**, 177 subtests, 0 warnings, RC=0,
- pytest: 27.92 s, real shell: 29.11 s,
- Master Architecture Guardrail: **5/5 GREEN**,
- `py_compile` (`*.py` + `*.pyw`): **338/338 PASS**,
- `node --check web/app.js`: **PASS**,
- `python tools/release_smoke_test.py`: **Z160 PASS**, RC=0.

Kanoniczny licznik został zaktualizowany z 246 do 251 wyłącznie w testach kolekcji R1.2/R1.3.

## Wniosek

R3.2 usuwa zależność `WebExportRunner` od prywatnego detalu `AsyncExporter._execute()` i ustanawia jawny publiczny boundary dla synchronicznego wykonania pojedynczego zadania eksportu. Refaktoryzacja nie duplikuje logiki oraz nie zmienia geometrii, SCAD, argv OpenSCAD ani kontraktu REST.
