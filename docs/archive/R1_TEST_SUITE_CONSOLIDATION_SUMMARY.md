# CaseLab 3D — R1 Test Suite Consolidation Summary

**Data zamrożenia:** 2026-09-24  
**Status:** **R1 CLOSED / BASELINE FROZEN**  
**Bazowy kod produkcyjny:** `CaseLab3D_Z160_R7_8H_WEBGL_HARDWARE_FALLBACK_CONTEXT_SAFETY.zip`  
**Finalny baseline R1:** `CaseLab3D_Z160_R1_CONSOLIDATED_TEST_SUITE.zip`

## 1. Cel bloku R1

Celem R1 było zastąpienie historycznie rozproszonego systemu testów CaseLab 3D jednym kanonicznym, natywnym i deterministycznym przepływem `python -m pytest`, bez zmian w kodzie produkcyjnym aplikacji.

Punkt wejściowy bloku R1:

- historyczny custom runner: **192/192 GREEN**,
- wiele niezależnych skryptów R*/Z*,
- brak formalnej granicy kolekcji Pytesta,
- niespójny lifecycle testowych serwerów HTTP/SSE i subprocessów,
- brak globalnego kontraktu `0 warnings`,
- brak gwarantowanego odtworzenia CWD i `os.environ` po każdym teście.

Punkt końcowy R1:

- **228/228 PASSED** przez natywne `python -m pytest`,
- **177 subtests PASSED**,
- **0 warnings**,
- natychmiastowy return code **0**,
- potwierdzony determinizm na świeżych rozpakowaniach,
- kod produkcyjny bitowo niezmieniony względem R7.8h.

## 2. R1.1 — Test Suite Inventory & Baseline Measurement

R1.1 był audytem read-only i zinwentaryzował rzeczywistą kolekcję Pytesta.

Najważniejsze ustalenia:

- 64 pliki `test_*.py`,
- 219 statycznych funkcji/metod `test_*`,
- natywny `pytest --collect-only`: 220 testów,
- custom runner obejmował 192 testy,
- `release_smoke_test.py` był przypadkowo zbierany przez ogólny wzorzec `*_test.py`,
- natywna kolekcja i historyczny runner nie były równoważne.

Wniosek: potrzebna była jawna granica kolekcji i jedna kanoniczna ścieżka wykonania.

## 3. R1.2 — Pytest Collection Boundary & Deterministic Exit

R1.2 ustanowił formalny kontrakt kolekcji i przeniósł release gate do kontrolowanego przepływu Pytesta.

Wprowadzono wyłącznie zmiany infrastruktury testowej, m.in.:

- `pytest.ini` z jawnymi `testpaths`, `python_files` i listą świadomie wyłączonych testów legacy,
- `test_r1_2_release_gate.py`,
- kontrolę `APP_VERSION == "Z160"`,
- eliminację przypadkowego zbierania `release_smoke_test.py`,
- stabilizację timeoutów legacy Z135,
- usunięcie zagnieżdżonego ponownego uruchamiania R7.3 z R7.8,
- synchronizację wejścia testowych serwerów do `serve_forever()`.

Stan końcowy R1.2:

- **225/225 PASSED**,
- **0 warnings**,
- return code **0**,
- Master Architecture Guardrail **5/5 GREEN / 0 naruszeń**.

## 4. R1.3 — Environment Uniformity & Warning Policy

R1.3 ujednolicił środowisko procesu testowego i wprowadził politykę warnings-as-errors.

Wprowadzono:

- `pythonpath = .`,
- `filterwarnings = error`,
- jeden precyzyjnie ograniczony wyjątek dla historycznego `ast.Num` w zamrożonym kodzie produkcyjnym,
- autouse fixture odtwarzający po każdym teście pełne `os.environ` i CWD,
- usunięcie testu zależnego od aktualnego katalogu roboczego,
- trzy dodatkowe safety-net tests R1.3.

Stan końcowy R1.3:

- **228/228 PASSED**,
- **177 subtests PASSED**,
- **0 warnings**.

## 5. R1.3a — Cross-Test Resource Lifecycle Determinism

Pierwsza próba R1.4 ujawniła losową cross-test race condition: pełny `python -m pytest` potrafił zawieszać się w różnych miejscach (R7.7, Z137), mimo że te same testy przechodziły w izolacji.

Analiza wykazała trzy niezależne klasy problemów infrastruktury testowej.

### 5.1. Blokujący teardown HTTP/SSE

Testy R7.3–R7.7, Z136 i Z137 wykonywały bezpośredni `server.shutdown()`, który mógł blokować bez górnego limitu czasu.

Naprawa:

- wspólny helper `tools/_pytest_server_helpers.py`,
- ograniczony czasowo `stop_server_thread()`,
- `shutdown()` wykonywany przez daemon thread,
- awaryjne zamknięcie gniazda nasłuchującego,
- `server_close()`,
- `thread.join(timeout)`,
- jawny błąd testu zamiast nieskończonego zawieszenia.

### 5.2. Zagnieżdżony release runner

`test_r1_2_release_gate.py` uruchamiał pełny `release_smoke_test.py`, który ponownie odpalał regresje będące już częścią tej samej kolekcji Pytesta.

Naprawa:

- natywny gate używa `release_smoke_test.py --pytest-gate`,
- wewnątrz Pytesta wykonywane są kontrole wydaniowe/statyczne bez ponownego uruchamiania child regression runners,
- standalone `python tools/release_smoke_test.py` zachowuje pełny historyczny zakres.

### 5.3. Dziedziczenie zewnętrznego środowiska przez subprocessy

Dziecięce procesy Python mogły dziedziczyć zewnętrzne startup hooks i zmienne środowiskowe niezwiązane z CaseLab 3D.

Naprawa testowa:

- neutralizacja `CUA_DD_*`, `PYTHONSTARTUP`, `PYTHONHOME`, `PYTHONPATH`, `PYTEST_ADDOPTS`, `PYTEST_PLUGINS` na czas testu,
- dokładne odtworzenie środowiska po teście.

### 5.4. Oficjalna reguła 2x PASS

Kandydat R1.3a został zweryfikowany na dwóch niezależnych, świeżych rozpakowaniach:

| Przebieg | Wynik | Subtests | Warnings | RC | Czas |
|---|---:|---:|---:|---:|---:|
| PASS #1 | 228/228 | 177 | 0 | 0 | 34.73 s |
| PASS #2 | 228/228 | 177 | 0 | 0 | 32.62 s |

Oba przebiegi zakończyły się poniżej 60 s i wróciły do powłoki kodem 0.

## 6. Kanoniczna komenda testowa R1

Po zamrożeniu R1 jedyną kanoniczną komendą pełnej suity jest:

```bash
python -m pytest
```

Kontrakt akceptacyjny:

- dokładnie **228 testów**,
- **228/228 PASSED**,
- **0 warnings**,
- return code **0**,
- brak zawieszenia procesu po zakończeniu kolekcji.

## 7. Read-Only Policy — niezmienność produkcji

Weryfikacja SHA256 została wykonana bezpośrednio względem zamrożonego baseline R7.8h dla następującego zakresu:

- `caselab_app/`,
- `caselab_core/`,
- `caselab_geometry/`,
- `caselab_runtime/`,
- `caselab_tools/`,
- `caselab_ui/`,
- `web/`,
- `CaseLab3D_Z160.pyw`,
- `caselab_web_server.py`.

Wynik manifestu źródłowego:

```text
R1 production files:     288
R7.8h production files:  288
ADDED:                    0
REMOVED:                  0
CHANGED:                  0
```

Żaden kontrolowany plik produkcyjny nie został zmodyfikowany przez R1.

## 8. Final Acceptance Check R1.4

Ostateczna aprobata została wykonana na świeżo rozpakowanym kandydacie finalnego archiwum. Wszystkie bramki zakończyły się GREEN:

```text
python -m pytest -q
228 passed, 177 subtests passed
0 warnings
RC=0
pytest: 29.46 s
real shell return: 32.30 s

Master Architecture Guardrail
5/5 PASSED
0 naruszeń
3.70 s

py_compile
334/334 PASS
0 FAIL

node --check web/app.js
PASS

python tools/release_smoke_test.py
OK - Z160 test wydania zakonczony powodzeniem.
RC=0
real: 16.76 s
```

Po wpisaniu wyników do raportu archiwum jest budowane ponownie i przechodzi jeszcze jeden acceptance check na finalnych bajtach artefaktu; SHA256 finalnego ZIP-a jest publikowany obok raportu.

## 9. Higiena zamrożonego ZIP-a

Finalne archiwum jest budowane z osobnego stagingu. Z archiwum wykluczane są:

- `.pytest_cache/`,
- `__pycache__/`,
- `*.pyc`,
- `*.pyo`,
- generowane `*.log`.

Wykluczenie artefaktów runtime/test nie jest zmianą kodu produkcyjnego; kontrola read-only wykonywana jest wcześniej na źródłowym drzewie R1.3a względem R7.8h.

## 10. Decyzja końcowa

R1 spełnił cel konsolidacji:

- przejście z historycznego **192/192 custom runner** do **228/228 native pytest**,
- pełna kontrola kolekcji,
- deterministyczny teardown serwerów, gniazd, wątków i subprocessów,
- izolacja środowiska i CWD,
- polityka **0 warnings**,
- oficjalna reguła **2x PASS**,
- **0 zmian produkcyjnych** względem R7.8h.

Po pozytywnym Final Acceptance Check artefakt `CaseLab3D_Z160_R1_CONSOLIDATED_TEST_SUITE.zip` staje się kanonicznym, zamrożonym baseline testowym dla dalszych etapów refaktoryzacji R2–R7.
