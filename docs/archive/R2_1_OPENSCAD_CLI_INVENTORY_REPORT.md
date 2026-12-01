# R2.1 — OpenSCAD CLI Inventory & Process Contract Report

## 1. Cel i baza

Krok R2.1 wykonano jako **Read-Only Audit + Contract Test** na zamrożonym baseline R1:

- artefakt wejściowy: `CaseLab3D_Z160_R1_CONSOLIDATED_TEST_SUITE.zip`
- SHA256 baseline R1: `02347ed5f43c99fcb2dc429419e25110e911f9c1b186a44a31c33e37e22eb188`
- baseline testowy: `228 passed, 177 subtests passed`
- w R2.1 nie zmieniono żadnego pliku produkcyjnego ani logiki geometrii.

Zakres audytu statycznego obejmował:

`caselab_app/`, `caselab_core/`, `caselab_geometry/`, `caselab_runtime/`, `caselab_tools/`, `caselab_ui/`, `web/`, `CaseLab3D_Z160.pyw`, `caselab_web_server.py` oraz skrypty `.bat` w katalogu głównym.

## 2. Wynik skanu subprocess

W kodzie produkcyjnym Python znaleziono **29 bezpośrednich wywołań procesów zewnętrznych**:

- `subprocess.Popen`: **24**
- `subprocess.run`: **5**
- `os.system`: **0**
- `os.popen`: **0**
- `asyncio.create_subprocess_exec/shell`: **0**
- `shell=True`: **0**

Wszystkie polecenia procesowe są przekazywane jako listy argumentów `argv`; nie znaleziono wykonania OpenSCAD przez powłokę.

## 3. Mapa wywołań OpenSCAD / silnika procesu

### 3.1 Centralny port procesu — tor docelowy

| Lokalizacja | Interfejs | argv / flagi | stdout/stderr | Timeout / cleanup | Ocena R2.1 |
|---|---|---|---|---|---|
| `caselab_core/scad_engine_port.py:53` `ScadEngineProcessRunner.popen()` | `Popen`, synchroniczny uchwyt procesu; używany przez worker `AsyncExporter` | lista argv, `shell=False` domyślnie; Windows `CREATE_NO_WINDOW`; POSIX `start_new_session=True` | deskryptory przekazane przez caller | timeout realizuje `AsyncExporter`; tree kill przez `taskkill /T /F` na Windows albo `killpg(SIGTERM/SIGKILL)` na POSIX | **SAFE / wzorzec docelowy** |
| `caselab_core/async_exporter.py:248` `_run_command()` | worker thread, asynchroniczny względem UI | gotowe komendy OpenSCAD | **pliki tymczasowe**, nie `PIPE`; po zakończeniu odczyt max 256 KiB na strumień | polling 100 ms, cancel + timeout kończą całe drzewo przez port | **SAFE** |
| `caselab_core/scad_engine_port.py:79` `run()` | `subprocess.run` wrapper | dowolne argv | zależnie od caller | zależnie od caller | infrastruktura pomocnicza |

Najważniejszy kontrakt centralnego toru jest już poprawny z punktu widzenia deadlocków I/O: OpenSCAD zapisuje stdout/stderr do plików tymczasowych, więc nie może zablokować się na pełnym buforze `PIPE`.

### 3.2 Core artifact pipeline

| Lokalizacja | Interfejs | stdout/stderr | Timeout / cleanup | Ocena |
|---|---|---|---|---|
| `caselab_core/artifact_pipeline.py:97` `_render_cli()` | `ScadEngineProcessRunner.run(..., capture_output=True, text=True, timeout=900)` | `subprocess.run` używa `communicate()`, więc oba PIPE są drenowane | 900 s; standardowy timeout `subprocess.run` zabija proces bez jawnego tree-kill z portu | **MEDIUM** — brak wspólnego kontraktu tree-kill |

Ten tor nie ma ryzyka klasycznego deadlocku stdout/stderr, ale nie korzysta z pełnego lifecycle `AsyncExporter` i przy timeout nie gwarantuje zakończenia całego drzewa potomków.

### 3.3 Runtime eksportu STL/PNG

| Lokalizacja | Interfejs / flagi | stdout/stderr | Timeout / cleanup | Ocena |
|---|---|---|---|---|
| `caselab_runtime/export_execution_parts/process_validation.py:20` `openscad_supports_manifold_backend()` | `run([openscad,"--help"], capture_output=True, text=True, timeout=10)` | komunikacja bezpieczna przez `run()` | 10 s; brak osobnego tree-kill | **LOW** — krótki probe |
| `.../process_validation.py:369` `_run_process_quiet_safe()` | `Popen`; POSIX `start_new_session=True`; Windows `CREATE_NO_WINDOW` | **pliki tymczasowe** | polling 100 ms; timeout -> `_terminate_export_process()` | **SAFE** |
| `caselab_runtime/print_package.py:669` `_run_process_with_print_progress()` | `Popen`; osobna sesja POSIX | **pliki tymczasowe** | cancel i timeout -> `_terminate_export_process()` | **SAFE** |
| `caselab_runtime/print_package.py:564` `_terminate_export_process()` | Windows `taskkill /PID /T /F`; POSIX `killpg` | DEVNULL dla taskkill | bounded waits + SIGKILL fallback | **SAFE tree cleanup** |
| `caselab_runtime/export_execution_parts/export_presets.py:1379` `_run_exact_cache_worker()` | `Popen`; opcjonalnie `--backend=Manifold`; `-o temp.stl input.scad` | **pliki tymczasowe** | cancel/timeout -> `_terminate_export_process()` | **SAFE I/O**, ale log po zakończeniu czytany bez limitu |

### 3.4 Mini3D EXACT — wykryty legacy risk

`caselab_ui/desktop_web_viewer.py:1310` uruchamia dokładny render Mini3D przez:

```text
Popen(command, stdout=PIPE, stderr=PIPE, ...)
while process.poll() is None:
    ...
stdout, stderr = process.communicate()
```

To jest jedyne znalezione produkcyjne wywołanie OpenSCAD o **wysokim ryzyku deadlocku bufora**: proces jest odpytywany `poll()` aż do zakończenia, a `stdout` i `stderr` nie są drenowane w trakcie pracy. Jeżeli OpenSCAD zapisze wystarczająco dużo danych do jednego z pipe'ów, dziecko może zatrzymać się na zapisie, nigdy nie zakończyć, a pętla rodzica będzie czekać do timeoutu.

Dodatkowo:

- timeout 600 s wykonuje tylko `process.kill()` na procesie bez jawnego tree-kill,
- anulowanie starej rewizji wykonuje `terminate()` + `wait(1.5)` + `kill()` fallback,
- brak `start_new_session=True` / Windows `taskkill /T` dla tego toru.

**Wniosek:** to jest priorytetowy kandydat do migracji w R2.2 na wspólny `ScadEngineProcessRunner`/kontrakt procesu. W R2.1 nie dokonano żadnej poprawki produkcyjnej.

### 3.5 Diagnostyka OpenSCAD

- `caselab_runtime/openscad_runtime.py:190` — `[openscad, "--version"]`, `capture_output=True`, timeout 10 s.
- `caselab_web_server.py:347` — `[openscad, "--version"]`, `capture_output=True`, timeout 20 s.

Oba wywołania są synchroniczne i bezpiecznie drenowane przez `subprocess.run`; nie posiadają własnego tree-kill, ale są krótkimi probe'ami wersji.

### 3.6 Uruchamianie GUI OpenSCAD

Fire-and-forget, celowo bez timeoutu i bez przechwytywania strumieni:

- `caselab_runtime/export_execution_parts/scad_openscad.py:249` — uruchom sam OpenSCAD,
- `.../scad_openscad.py:283` — otwórz wygenerowany `.scad`,
- `caselab_runtime/export_execution_parts/export_presets.py:1692` — otwórz cached assembly,
- `caselab_ui/tabs/hardware_tabs.py:8683` — otwórz preview light-pipe.

Te procesy są procesami użytkownika, a nie zadaniami renderującymi; nie należy mieszać ich lifecycle z timeoutem eksportu. W przyszłej izolacji powinny pozostać osobnym kontraktem „GUI launcher”.

## 4. Inne narzędzia CLI / procesy zewnętrzne

Audyt wykrył również procesy niezwiązane bezpośrednio z generowaniem geometrii:

- `open` / `xdg-open` w `export_workspace_readiness.py`, `openscad_runtime.py`, `project_templates_history.py`, `hardware_tabs.py`,
- `explorer /select,` w `openscad_runtime.py`,
- `cmd.exe /k <output.bat>` w `openscad_runtime.py`,
- proces lokalnego `caselab_web_server.py` w `desktop_web_viewer.py:1942`, stdout/stderr -> DEVNULL,
- osobne okno Chromium/Edge w `desktop_web_viewer.py:2045`, stdout/stderr -> DEVNULL,
- osadzony Edge/WebView launcher w `embedded_webview2.py:344`, stdout/stderr -> DEVNULL,
- `taskkill` jako element cleanup procesu renderującego.

Są to procesy infrastrukturalne/UI. Nie są częścią kontraktu OpenSCAD render engine, ale pozostają na mapie R2 jako osobny boundary procesów zewnętrznych.

Skrypty `.bat` w katalogu głównym uruchamiają również Python/PyInstaller, lokalny web server i narzędzia testowe. Nie są wywoływane przez silnik geometrii podczas normalnego eksportu.

## 5. Test kontraktowy R2.1

Plik:

`tools/test_r2_scad_engine_process_contract.py`

Baseline R1 zawierał już 4 testy jednostkowe/fake-process dla bieżącego `AsyncExporter`. R2.1 rozszerzył ten plik o **3 rzeczywiste testy IPC** używające `sys.executable -c ...` jako deterministycznej atrapy CLI. Nie wymagają lokalnej instalacji OpenSCAD.

### Nowe kontrakty

1. **Large stdout/stderr / brak deadlocku**
   - proces zapisuje 1 MiB na stdout i 1 MiB na stderr,
   - oba strumienie kończą się bez zakleszczenia,
   - wynik zachowuje obecny kontrakt bounded diagnostics: 262144 B z każdego strumienia.

2. **Timeout + brak osieroconego potomka**
   - proces nadrzędny uruchamia potomka zapisującego heartbeat,
   - timeout eksportera kończy drzewo/grupę procesu,
   - po zakończeniu timeoutu plik heartbeat przestaje rosnąć.

3. **Mapowanie błędu składni `.scad` / exit code**
   - syntetyczne CLI kończy się `exit code 1`,
   - stderr zawiera komunikat parsera z nazwą `broken.scad` i numerem linii,
   - `AsyncExportResult` zachowuje returncode, stderr oraz komunikat błędu.

Zachowane 4 wcześniejsze kontrakty sprawdzają exact argv, sukces, non-zero return code, deterministyczny timeout fake-process i anulowanie aktywnego zadania.

Wynik izolowany:

```text
7 passed in 3.25s
```

## 6. Safety-Net R2.1

Po dodaniu 3 nowych przypadków zaktualizowano wyłącznie testowe liczniki kolekcji R1:

- `tools/test_r1_2_collection_boundary.py`: 228 -> 231,
- `tools/test_r1_3_environment_uniformity.py`: 228 -> 231.

Nie zmienia to żadnego kodu aplikacji.

### Pełny natywny pytest

Komenda:

```text
python -m pytest -q
```

Wynik:

```text
231 passed, 177 subtests passed in 31.85s
0 warnings
RC=0
real shell return: 33.79s
```

### Master Architecture Guardrail

```text
5 passed in 3.86s
5/5 GREEN
0 naruszeń
```

## 7. Read-Only verification

Porównano SHA256 każdego kontrolowanego pliku produkcyjnego z **finalnym ZIP-em R1** po odtworzeniu plików runtime zmienianych przejściowo przez testy.

Finalny ZIP R1 zawiera **287** plików w kontrolowanym zakresie produkcyjnym. Historyczna liczba **288** w raporcie R1 odnosiła się do źródłowego drzewa R7.8h/R1 przed stagingiem finalnego ZIP-a i obejmowała także historyczny `web/runtime/mini3d_watchdog.log`, który został celowo wykluczony z zamrożonego archiwum R1.4 jako artefakt logu.

Weryfikacja R2.1 względem rzeczywistego zamrożonego ZIP-a R1:

```text
production files: 287
ADDED:   0
REMOVED: 0
CHANGED: 0
```

Zmodyfikowane zostały wyłącznie pliki testowe/infrastrukturalne oraz niniejszy raport.

## 8. Wniosek R2.1

R2.1 potwierdza, że główny `AsyncExporter + ScadEngineProcessRunner` ma już bezpieczny kontrakt IPC: brak PIPE-deadlocku, bounded timeout, tree-kill i kontrolowane mapowanie wyników. Jednocześnie audyt ujawnił kilka legacy paths omijających ten port.

Najważniejszy problem do kolejnego kroku to:

**`caselab_ui/desktop_web_viewer.py:1310` — Mini3D EXACT używa `stdout=PIPE` + `stderr=PIPE` bez `communicate()` podczas pracy procesu i nie korzysta z tree-kill.**

To powinien być pierwszy kandydat do izolacji w **R2.2**, bez zmiany geometrii i z zachowaniem wszystkich 231 testów jako safety-net.
