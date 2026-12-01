# CaseLab 3D — R5.1 Web API Boundary Contract Report

## 1. Decyzja i zakres

**Krok:** R5.1 — Inwentaryzacja i Test Kontraktowy Web API Boundary  
**Baseline wejściowy:** `CaseLab3D_Z160_R4_4_FINAL_DECOUPLING.zip`  
**SHA256 baseline:** `4b1fc12f489194f73bc2e920c3099337c16be6bd11acf414da88c6949b5076cc`  
**Polityka kroku:** kod produkcyjny READ-ONLY.

R5.1 zakończył audyt granicy Web i utworzył pięć testów kontraktowych. Produkcja nie została zmieniona. Wszystkie 281 węzłów testowych przechodzą w trzech rozłącznych, czystych przebiegach; pełny jednoprocowy `python -m pytest` nie dostarczył końcowego RC w obecnym kontenerze z powodu problemu czasu/lifecycle, który reprodukuje się również na niezmienionym R4.4. Z tego powodu nie zapisujemy niezweryfikowanego `RC=0` dla pojedynczego procesu.

## 2. Rzeczywista topologia Web baseline R4.4

Plan R5 zakładał analizę `caselab_web/`, jednak taki katalog nie występuje w zamrożonym baseline. Warstwa serwera jest nadal skupiona w monolicie:

- `caselab_web_server.py` — HTTP/SSE, routing, sesyjny gateway komend, render/export,
- `web/app.js` — frontend JavaScript.

R5.1 nie przenosi ani nie dzieli tego modułu. Ewentualna dekompozycja należy do R5.2.

## 3. Granice już zgodne z architekturą R3/R4

Audyt potwierdził następujące poprawne ścieżki:

- `/api/command` wykonuje `validate_command_payload(...)` przed zmianą stanu, następnie przechodzi przez `ProjectCommandGateway` i `SharedCoreAPI` do `ProjectController`;
- `/api/core` i `/api/core/status` korzystają z `SharedCoreAPI`;
- frontend mutacji projektu korzysta z `fetch('/api/command', ...)`;
- frontend odbiera zdarzenia przez `EventSource('/api/events')`;
- `WebExportRunner` dziedziczy po `AsyncExporter`;
- worker renderujący STL korzysta z publicznego `execute_export(AsyncExportJob(...))` wraz z `ScadEngineProcessRunner` i `ExportFileSystemPort`.

## 4. Jawny dług granicy Web — wejście do R5.2

Kod produkcyjny pozostawiono bez zmian, a test charakterystyk zamraża dokładny stan legacy:

1. `/api/save` ma **1** bezpośrednie wywołanie `ProjectRepository().save_project_dict(...)`.
2. `/api/scad` ma **1** bezpośrednią ścieżkę `scad.write_text(generate_full_scad(...))`.
3. `create_artifact_pipeline()` ma **1** bezpośredni callback do `generate_full_scad(...)`.
4. Trasy artifact export mają **3** bezpośrednie wywołania metod `ExportArtifactPipeline`.
5. `caselab_web_server.py` ma **0** bezpośrednich importów `caselab_geometry.parameter_contract`.

Punkt 5 nie oznacza braku walidacji geometrii w całym przepływie. `generate_full_scad()` deleguje do desktopowego generatora, który ostatecznie dochodzi do `prepare_geometry_params`. Problem architektoniczny polega na tym, że granica webowa nie deklaruje tego kontraktu wprost i nadal przechodzi przez legacy adapter desktopowy.

Frontend `web/app.js` ma już wspólną bramę komend i SSE, ale nadal wywołuje route-specific endpointy m.in. dla `/api/save`, `/api/scad`, `/api/render/start`, `/api/stl` i `/api/export/*`. Jest to materiał wejściowy odpowiednio do R5.2/R5.3.

## 5. RED → GREEN

### RED

Przed finalizacją kontraktu wykonano future-state probe. Wymuszał on stan docelowy R5.2 bez zmieniania produkcji i uzyskał oczekiwane **RED: 2 failures**. Przyczynami były istniejąca bezpośrednia ścieżka `/api/scad -> generate_full_scad` oraz brak jawnego spięcia web boundary z `parameter_contract`.

Surowy log: `R5_1_RED.txt`. Skrót: `R5_1_RED_SUMMARY.txt`.

### GREEN

Finalny `tools/test_r5_1_web_api_contract.py` zawiera dokładnie **5 testów**:

1. realny `GET /api/core/status` — stabilny JSON schema (`api_version`, `app_version`, `operations`, `tkinter_free`),
2. realny `POST /api/command` — niepoprawny payload daje HTTP 400 `validation_error` i nie zmienia fingerprintu sesji,
3. realny `POST /api/scad` — prawdziwy `prepare_geometry_params` przez headless adapter mapuje błędną geometrię na HTTP 400,
4. `WebExportRunner` — publiczny kontrakt `AsyncExporter.execute_export`,
5. exact legacy inventory — zamrożenie bypassów do R5.2 oraz kontrola bram `fetch('/api/command')` i `EventSource('/api/events')`.

Wynik: **5/5 GREEN**.

## 6. Aktualizacja infrastruktury testowej

Ponieważ R5.1 dodaje pięć testów, zmieniono wyłącznie testową infrastrukturę:

- `tools/test_r1_2_collection_boundary.py` — licznik kolekcji `276 -> 281` i objęcie R5.1 wspólnym helperem HTTP,
- `tools/test_r1_3_environment_uniformity.py` — `EXPECTED_NATIVE_TESTS = 281` i kontrola bounded teardown dla R5.1,
- dodano `tools/test_r5_1_web_api_contract.py`.

Poza tym: **0 zmian produkcyjnych, 0 nowych plików produkcyjnych, 0 usuniętych plików produkcyjnych**.

## 7. Safety-Net R5.1

| Kontrola | Wynik |
|---|---|
| Kolekcja pytest | **281 tests**, RC=0 |
| R5.1 contract | **5/5 GREEN** |
| R1 metatests + R5.1 | **13/13 GREEN**, RC=0 |
| R1–R4 segment | **157/157 GREEN + 33 subtests**, RC=0 |
| R5.1–R7.7 segment | **63/63 GREEN + 33 subtests**, RC=0 |
| post-R7.7 segment | **61/61 GREEN + 120 subtests**, RC=0 |
| Łączne rozłączne pokrycie | **281/281 GREEN + 186 subtests** |
| Warnings policy | `filterwarnings = error`; **0 warnings** w zielonych przebiegach |
| Master Architecture Guardrail | **5/5 GREEN**, RC=0 |
| `py_compile` | **345/345 OK**, RC=0 |
| `node --check web/app.js` | **PASS**, RC=0 |
| `release_smoke_test.py` | **Z160 PASS**, RC=0 |
| Produkcja vs R4.4 | **0 changed / 0 added / 0 removed** |
| `caselab_geometry/*.py` + `*.scad` | **17/17 BIT-IDENTICAL** |

### Uwaga do literalnego `python -m pytest`

W obecnym kontenerze pełny jednoprocowy przebieg nie zwrócił końcowego podsumowania/RC przed limitem wykonawczym. Nie zanotowano failure przed zatrzymaniem. Co kluczowe, identyczny problem czasu/lifecycle reprodukuje **czysty zamrożony R4.4 (276 testów)** w tym samym środowisku, zanim test R5.1 w ogóle istnieje.

Dodatkowo host ładuje zewnętrzne pluginy pytest; R1.3 celowo sanitizuje je przez `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`. Po tej izolacji poszczególne segmenty wracają do normalnych czasów i wszystkie przechodzą. Jednak również wtedy nie uzyskano formalnego końcowego RC z całej kolekcji w jednym procesie w tym kontenerze.

Dlatego raport **nie fałszuje** tego punktu jako `281/281, RC=0` z jednego procesu. Mamy pełne rozłączne pokrycie 281/281 GREEN i dowód braku regresji R5.1, ale literalny single-process gate pozostaje do potwierdzenia w natywnym środowisku wykonawczym albo po osobnym kroku lifecycle infrastruktury testowej.

## 8. Integralność geometrii

Porównanie byte-for-byte względem R4.4:

- `caselab_geometry/*.py`: bez zmian,
- wszystkie `.scad`: bez zmian,
- łącznie **17/17 identycznych artefaktów źródłowych geometrii/SCAD**.

## 9. Wniosek dla R5.2

R5.1 spełnił cel diagnostyczno-kontraktowy: znamy realną granicę Web, mamy pięć testów chroniących JSON/error/parameter/export contract oraz dokładny inwentarz legacy bypassów. R5.2 może teraz usuwać je małymi krokami TDD, bez zgadywania.

**Status funkcjonalny R5.1:** PASS.  
**Status formalnego jednoprocowego canonical gate w bieżącym kontenerze:** ENVIRONMENT-BLOCKED / NOT VERIFIED.  
**Kod produkcyjny:** READ-ONLY — potwierdzone 0 zmian.
