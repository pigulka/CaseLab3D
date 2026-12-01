# R1.3a — Cross-Test Resource Lifecycle Determinism

## Cel

Usunąć losowe zawieszanie pełnego `python -m pytest` bez zmian w kodzie produkcyjnym CaseLab 3D. Zakres zmian ograniczono do `tools/` i infrastruktury testowej.

## Baseline wejściowy

- `CaseLab3D_Z160_R1_3_ENVIRONMENT_UNIFORMITY.zip`
- kanoniczna kolekcja: 228 testów
- objaw: pełny przebieg potrafił zatrzymać się losowo przy R7.7/Z137 mimo poprawnego wykonania tych samych testów w izolacji.

## Ustalone przyczyny

### 1. Blokujący teardown serwerów HTTP

`start_server_thread()` synchronizował wejście do `serve_forever()`, ale teardown w R7.3–R7.7, Z136 i Z137 nadal wykonywał bezpośrednie `server.shutdown()`. `BaseServer.shutdown()` jest wywołaniem blokującym i w nietypowym stanie pętli/handlera mógł zatrzymać całą sesję pytest bez górnego limitu czasu.

Naprawa testowa:

- dodano wspólny `stop_server_thread()` w `tools/_pytest_server_helpers.py`,
- `shutdown()` wykonuje się w pomocniczym daemon thread,
- oczekiwanie jest ograniczone czasowo,
- awaryjnie zamykane jest gniazdo nasłuchujące,
- wykonywane są `server_close()` i `thread.join(timeout)`,
- test kończy się błędem zamiast wisieć, jeżeli wątek serwera nie zakończył się.

Wszystkie siedem testów serwerowych używa teraz wspólnego start/stop helpera.

### 2. Zagnieżdżony release runner wewnątrz kanonicznego pytest

`test_r1_2_release_gate.py` uruchamiał pełny `release_smoke_test.py`, a smoke ponownie uruchamiał m.in. Z135, Z136 i Z137 oraz testy JavaScript. Powodowało to podwójny lifecycle tych samych zasobów i znacząco wydłużało pełny przebieg.

Naprawa testowa:

- release gate wywołuje teraz `release_smoke_test.py --pytest-gate`,
- w trybie `--pytest-gate` wykonywane są pełne kontrole wydaniowe/statyczne smoke,
- nested regression runners są pomijane, ponieważ należą już do tej samej kanonicznej kolekcji pytest,
- standalone `python tools/release_smoke_test.py` zachowuje dotychczasowy pełny zakres i nadal uruchamia regresje potomne.

Liczba testów pytest pozostaje dokładnie 228.

### 3. Dziedziczenie zewnętrznego środowiska przez dziecięce procesy Python

W środowisku pomiarowym interpreter miał zewnętrzny startup hook (`CUA_DD_*`) inicjalizujący `artifact_tool` przed kodem projektu. Dziecięce procesy Python dziedziczyły te zmienne i ich czas startu oraz zachowanie stawały się zależne od harnessu.

Naprawa testowa:

- autouse fixture w `tools/conftest.py` na czas każdego testu usuwa `CUA_DD_*` oraz `PYTHONSTARTUP`, `PYTHONHOME`, `PYTHONPATH`, `PYTEST_ADDOPTS`, `PYTEST_PLUGINS`,
- po teście dokładnie odtwarza pierwotne `os.environ` i CWD,
- dzięki temu subprocessy tworzone przez testy dziedziczą środowisko testowe wolne od obcych hooków.

Uwaga: zewnętrzny hook uruchamiany **przed startem pytest** nie może być usunięty przez projektowy `conftest.py`. Dlatego pomiary finalne w tym środowisku uruchomiono z neutralnym środowiskiem procesu nadrzędnego. Sama komenda testowa pozostała `python -m pytest -q`.

## TDD / Safety-Net

Nie zwiększano liczby przypadków testowych. Istniejące testy R1.2/R1.3 zostały rozszerzone o kontrakty:

- obecność bounded `stop_server_thread()`,
- obowiązek użycia helpera w R7.3–R7.7, Z136, Z137,
- neutralizację zewnętrznych zmiennych środowiskowych,
- brak nested full-release regression runnera w natywnym pytest.

Każdy nowy kontrakt został najpierw uruchomiony jako RED, a następnie doprowadzony do GREEN.

## Reguła 2× PASS — finalny kandydat

Dwa niezależne rozpakowania tego samego kandydackiego ZIP-a:

### PASS #1

- `228 passed`
- `177 subtests passed`
- `0 warnings`
- return code: `0`
- pytest: `30.82 s`
- real shell return: `32.23 s`

### PASS #2

- `228 passed`
- `177 subtests passed`
- `0 warnings`
- return code: `0`
- pytest: `30.11 s`
- real shell return: `31.56 s`

Oba przebiegi spełniają wymaganie `< 60 s`.

## Pozostałe bramki

- Master Architecture Guardrail: `5/5 GREEN`, `0 naruszeń`
- `py_compile`: `334/334 PASS`
- `node --check web/app.js`: `PASS`
- standalone `release_smoke_test.py`: `PASS`, return code `0`, około `19.06 s`

Standalone smoke nadal może wypisać znany `DeprecationWarning` dotyczący `ast.Num` z zamrożonego kodu produkcyjnego. Natywny pytest pozostaje `0 warnings` dzięki wcześniej udokumentowanej, wąskiej polityce R1.3.

## Niezmienność kodu produkcyjnego

Porównanie SHA256 każdego pliku produkcyjnego z baseline R1.3:

- sprawdzone pliki produkcyjne: `288`
- `ADDED = 0`
- `REMOVED = 0`
- `CHANGED = 0`

Zakres obejmuje `caselab_app/`, `caselab_core/`, `caselab_geometry/`, `caselab_runtime/`, `caselab_tools/`, `caselab_ui/`, `web/`, `CaseLab3D_Z160.pyw` oraz `caselab_web_server.py`.

## Zmienione pliki infrastruktury testowej

- `tools/_pytest_server_helpers.py`
- `tools/conftest.py`
- `tools/release_smoke_test.py`
- `tools/test_r1_2_collection_boundary.py`
- `tools/test_r1_2_release_gate.py`
- `tools/test_r1_3_environment_uniformity.py`
- `tools/test_r7_3_event_gateway.py`
- `tools/test_r7_4_js_decoupling.py`
- `tools/test_r7_5_advanced_geometry_ui.py`
- `tools/test_r7_6_export_parity.py`
- `tools/test_r7_7_parity_verification.py`
- `tools/test_z136_web_ports.py`
- `tools/test_z137_web_server.py`

## Wniosek

R1.3a usuwa cross-test resource race bez naruszania aplikacji. Kanoniczny pytest pozostaje 228-testowy, a dwa pełne świeże przebiegi kończą się deterministycznie kodem 0 w około 32 s. Baseline jest gotowy do ponownego wejścia w R1.4 Final Consolidation & Baseline Artifact Freeze.
