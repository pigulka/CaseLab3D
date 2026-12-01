# CaseLab 3D — R6.1 Performance & Memory Benchmark Report

## 1. Decyzja

**R6.1 READ-ONLY BENCHMARK — PASS.** Kod produkcyjny względem zamrożonego R5.4 pozostał bitowo niezmieniony: **289/289 kontrolowanych plików produkcyjnych, 0 changed / 0 added / 0 removed**. Zmiany dotyczą wyłącznie testu benchmarkowego, testowych liczników kolekcji i dokumentacji.

Baseline wejściowy: `CaseLab3D_Z160_R5_4_WEB_BLOCK_FREEZE.zip`, SHA256 `cc143cd0a7873f33085950d362be4cdb03c55971fe85ec9f0fff8ab3f09182a9`.

## 2. Środowisko pomiarowe

- Python: **CPython 3.13.5**
- Platforma: `Linux-6.18.44-x86_64-with-glibc2.41`
- CPU widziany przez kontener: **AMD EPYC 7763 64-Core Processor**, dostępne CPU: **5**
- Projekt obciążeniowy: `verification/TEST3_Z115_VARIANT_BASE.caselab.json` (**61951 B**)
- Snapshot odpowiedzi: ok. **46405 B JSON**
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`; `pytest.ini`: warningi jako errors.

Czasy są baseline'em dla tego środowiska i mają służyć do porównań R6.2/R6.3. Nie są przenośnym SLA dla innych komputerów.

## 3. Taryfikator R6 Baseline

| Obciążenie | Mean | Median | P95 | P99 | Uwagi |
|---|---:|---:|---:|---:|---|
| `project.patch_params` — dispatcher, 1000× | 11.556 ms | 11.185 ms | 14.065 ms | 17.073 ms | total 11.556 s |
| `project.patch_params` — **SharedCoreAPI**, 1000× | **18.487 ms** | 18.046 ms | 21.448 ms | 23.922 ms | **oficjalny response baseline**, total 18.487 s |
| `deepcopy(project)` 1000× | 0.847 ms | 0.810 ms | 0.994 ms | 1.224 ms | izolacja danych |
| `prepare_geometry_params()` 1000× | 0.851 ms | 0.812 ms | 1.003 ms | 1.312 ms | deepcopy + walidacja |
| canonical snapshot 1000× | 1.039 ms | 0.949 ms | 1.401 ms | 2.119 ms | |
| JSON serialize 1000× | 0.731 ms | 0.648 ms | 1.139 ms | 1.977 ms | 46390 B |
| JSON deserialize 1000× | 0.466 ms | 0.442 ms | 0.555 ms | 0.747 ms | |
| Snapshot+JSON round-trip | **2.236 ms** | — | — | — | suma średnich 3 etapów |
| pełny SCAD, warm, 5× | **25.987 ms** | 26.093 ms | 27.170 ms | 27.170 ms | 324609 B kodu |

Oficjalny baseline wymagany dla 1000 `patch_params`: **18.487 ms/op**, czyli **18.487 s / 1000 operacji** na publicznej granicy `SharedCoreAPI`. Sam dispatcher kosztuje 11.556 ms/op; narzut warstwy publicznej to ok. **6.931 ms/op**.

## 4. Baseline pamięci — złożona geometria

Pomiar wykonano w świeżym procesie; importy i warm-up odbyły się przed rozpoczęciem monitoringu. RSS był próbkowany co 1 ms, równolegle użyto `tracemalloc`.

- RSS przed generacją: **104.77 MiB**
- peak RSS podczas generacji: **105.76 MiB**
- przyrost peak RSS dla operacji: **0.99 MiB**
- peak alokacji Python (`tracemalloc`): **2.64 MiB**
- pozostające alokacje Python po operacji: **0.62 MiB**
- czas z aktywnym `tracemalloc`/monitoringiem: **84.936 ms** — tej wartości nie należy porównywać bezpośrednio z warm SCAD 25.987 ms.
- wynik SCAD pamięciowego probe: SHA256 `99dc79afa8f093a1cc632c112ca29a0b0da8c3a8495478545300277d7e59bdc9`.

## 5. Zidentyfikowane wąskie gardła

### 5.1. Priorytet 1 — wielokrotne pełne kopie snapshotu

Profil 100 komend dispatcher wykazał **601 wywołań `canonical_project_snapshot()` (~6.01/komendę)** i **300 `project_fingerprint()` (3/komendę)**. `copy.deepcopy()` zajmował ok. **4.31 s z 4.73 s** czasu kumulacyjnego profilu.

Profil publicznej granicy `SharedCoreAPI` dla 50 komend wykazał **448 `canonical_project_snapshot()` (~8.96/komendę)** i **248 `project_fingerprint()` (~4.96/komendę)**; `copy.deepcopy()` miał **3.42 s z 3.74 s** czasu kumulacyjnego. To jest główny kandydat R6.2.

### 5.2. ParameterContract — walidacja jest tania, kopia droga

Mediana `deepcopy` = **0.810 ms**, mediana całego `prepare_geometry_params()` = **0.812 ms**. Różnica median to tylko **0.002 ms**; w tym przebiegu sam klon stanowi ok. **99.79%** czasu kontraktu. Optymalizowanie arytmetyki walidacji nie da istotnego zysku bez redukcji kopiowania.

### 5.3. Transport snapshotu

Dla ~45.3 KiB snapshotu średni round-trip clone + serialize + deserialize wynosi **2.236 ms**: snapshot 1.039 ms, serialize 0.731 ms, deserialize 0.466 ms. Kandydat R6.3: ograniczenie liczby pełnych snapshotów i/lub delta payload, bez zmiany kontraktu zewnętrznego.

### 5.4. Generowanie SCAD

Warm generation kompletnego ciągu 317.0 KiB wynosi średnio **25.987 ms**. Profil SCAD również wskazuje `deepcopy` jako dominujący koszt; właściwe składanie tekstu geometrii jest mniejszą częścią całkowitej ścieżki.

## 6. Safety-Net R6.1

Kolekcja po dodaniu pięciu benchmarków: **296 testów**. Z powodu znanego problemu cross-test lifecycle ciężkie benchmarki wykonano izolowanie; każdy proces zakończył się `RC=0`.

- R1–R4: **157/157 GREEN + 33 subtests, RC=0**
- R5 + dotychczasowe R6 + R7.2–R7.7: **80/80 GREEN + 127 subtests, RC=0**
- post-R7.7 / Z: **54/54 GREEN + 26 subtests, RC=0**
- R6.1 benchmark contract: **5/5 GREEN, każdy w osobnym procesie RC=0**
- **TOTAL: 296/296 GREEN + 186/186 subtests**
- Master Architecture Guardrail: **5/5 GREEN**
- `py_compile`: **348/348 OK**
- `node --check web/app.js`: **PASS**
- `release_smoke_test.py`: **Z160 PASS, RC=0**
- warning policy: `filterwarnings = error`, brak warningów w przebiegach akceptacyjnych.

## 7. Integralność Read-Only

Po przywróceniu dwóch plików runtime modyfikowanych przez same testy (`web/runtime/desktop_project.json`, `web/runtime/mini3d_exact.json`) porównanie z czystym R5.4 daje **289/289 plików produkcyjnych bit-identical**. Testowe artefakty runtime nie są częścią zmiany R6.1.

Kontrolowany zestaw R5.4 geometrii/SCAD pozostaje bez zmian; ponieważ kod produkcyjny i generator są bitowo identyczne, R6.1 nie wprowadza zmiany geometrii. Benchmark TEST3 generuje stabilny kod SHA256 `99dc79afa8f093a1cc632c112ca29a0b0da8c3a8495478545300277d7e59bdc9`.

## 8. Rekomendowany zakres R6.2/R6.3

R6.2 powinien rozpocząć się od redukcji **redundantnych canonical snapshots / deepcopy / fingerprint** przy zachowaniu atomowości, undo/redo i niezmienionego `CommandResult`. Dopiero po tym warto optymalizować transport JSON w R6.3. Nie ma danych uzasadniających optymalizację samej walidacji liczbowej ani generatora tekstu SCAD jako pierwszego kroku.
