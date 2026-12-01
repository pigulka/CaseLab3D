# R2 — OpenSCAD Engine Refactoring Summary & Baseline Freeze

## 1. Status bloku

Blok **R2 (OpenSCAD Engine Refactoring)** został przeprowadzony na zamrożonym baseline R1 bez zmian w domenie geometrii. Celem było ujednolicenie procesu uruchamiania OpenSCAD CLI, usunięcie ryzyk deadlocków stdout/stderr, scentralizowanie timeout/cancel/tree-kill oraz doprowadzenie wszystkich zarządzanych render jobs do jednego kontraktu `ScadEngineProcessRunner`.

Ewolucja safety-netu:

- R1 freeze: **228/228 GREEN**, 177 subtests,
- R2.1: **231/231 GREEN**,
- R2.2: **236/236 GREEN**,
- R2.3 / R2 freeze: **241/241 GREEN**, 177 subtests, 0 warnings.

Kanoniczną komendą pozostaje:

```text
python -m pytest
```

W środowisku pomiarowym wyłączono wyłącznie autoload obcych pluginów pytest procesu nadrzędnego (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`), zgodnie z izolacją ustaloną w R1.3a. Nie zmienia to komendy ani kodu projektu.

## 2. R2.1 — Inwentaryzacja CLI i formalizacja kontraktu IPC

Pełny statyczny audyt wykazał **29 bezpośrednich wywołań subprocess** w badanym baseline:

- `subprocess.Popen`: 24,
- `subprocess.run`: 5,
- `os.system`: 0,
- `os.popen`: 0,
- `asyncio.create_subprocess_*`: 0,
- `shell=True`: 0.

Audyt sklasyfikował zarządzane rendery OpenSCAD, krótkie probe'y diagnostyczne oraz procesy interaktywne/host launchers. Najważniejszym wykrytym ryzykiem był legacy path Mini3D EXACT w `caselab_ui/desktop_web_viewer.py`: `stdout=PIPE` + `stderr=PIPE`, pętla `poll()` oraz `communicate()` dopiero po zakończeniu procesu. Taki układ mógł zablokować dziecko na pełnym buforze PIPE.

R2.1 dodał kontrakty dla:

- dużego równoległego stdout/stderr bez deadlocku,
- deterministycznego timeoutu,
- braku osieroconych procesów,
- mapowania exit code i diagnostyki błędu składni `.scad`,
- zachowania dokładnego argv OpenSCAD.

Wynik: **231/231 GREEN**.

## 3. R2.2 — Mini3D EXACT i dwufazowy tree-kill

Test naprowadzający potwierdził stan RED legacy Mini3D EXACT. Tor został przeniesiony na `ScadEngineProcessRunner.run_polled_capture()` bez zmiany flag OpenSCAD, `cwd`, timeoutu, fallbacków ani geometrii.

Usunięto wzorzec:

```text
Popen(stdout=PIPE, stderr=PIPE)
while poll() is None:
    ...
communicate()
```

Wspólny runner otrzymał bounded capture, polling cancel/timeout i centralny cleanup procesu.

Dodatkowy test z potomkiem ignorującym `SIGTERM` ujawnił subtelny przypadek: rodzic mógł zakończyć się poprawnie, gdy potomek nadal pozostawał w grupie procesu. Cleanup został wzmocniony do dwufazowego kontraktu:

### POSIX

1. proces uruchamiany jest w osobnej grupie/sesji,
2. przy timeout/cancel zapamiętywany jest PGID,
3. cała grupa otrzymuje `SIGTERM`,
4. po bounded wait sprawdzana jest **grupa**, nie tylko PID rodzica,
5. jeżeli jakikolwiek potomek pozostaje, grupa otrzymuje `SIGKILL`.

### Windows

```text
taskkill /PID <pid> /T /F
```

Wynik R2.2: **236/236 GREEN**.

## 4. R2.3 — Artifact Pipeline i pełna konsolidacja managed render lifecycle

R2.3 usunął pozostałe lokalne pętle `Popen/poll/timeout/cancel` z zarządzanych renderów. Do jednego lifecycle `ScadEngineProcessRunner` zmigrowano lub domknięto:

- `caselab_core/artifact_pipeline.py`,
- `caselab_core/async_exporter.py`,
- `caselab_ui/desktop_web_viewer.py` (Mini3D EXACT — od R2.2),
- `caselab_runtime/export_execution_parts/process_validation.py`,
- `caselab_runtime/export_execution_parts/export_presets.py`,
- `caselab_runtime/print_package.py`,
- `caselab_runtime/openscad_runtime.py`,
- probe OpenSCAD w `caselab_web_server.py`,
- współdzielony runner przez `caselab_runtime/export_context.py`.

`run_polled_capture()` obsługuje centralnie:

- stdout/stderr bez PIPE deadlocku,
- bounded diagnostics,
- `timeout`,
- `cancel_check`,
- `on_start` / `on_finish`,
- `on_poll(process, elapsed)`,
- `capture_head_only`,
- kontrolowany `terminate_callback`,
- gwarantowany tree-kill.

Pozostałe bezpośrednie wywołania subprocess są świadomie poza kontraktem managed render job: uruchamianie GUI OpenSCAD, eksploratora/systemowego hosta, WebView2, przeglądarki, lokalnego serwera lub interaktywnego BAT. Nie powinny dziedziczyć timeoutu renderowania.

Wynik R2.3: **241/241 GREEN**.

## 5. Zachowanie OpenSCAD i niezmienność artefaktów

Refaktoryzacja R2 zmieniła wyłącznie sposób uruchamiania i nadzorowania procesów. Zachowano istniejące:

- argv i kolejność flag CLI,
- Manifold -> fallback,
- `--export-format binstl`,
- ścieżki `-o` i wejściowe `.scad`,
- timeouty poszczególnych workflow,
- callbacki postępu/anulowania,
- walidację STL,
- cache i atomic replace,
- strukturę wyników artifact pipeline.

Kontrola pipeline R2.2 -> R2.3 wykazała identyczność:

```text
fingerprint       : IDENTICAL
profile           : IDENTICAL
result_keys       : IDENTICAL
zip_names         : IDENTICAL
call_kinds        : IDENTICAL
call_argv_shapes  : IDENTICAL
```

## 6. Read-Only domeny geometrii względem R1 Freeze

Bezpośrednie porównanie SHA256 finalnego R1 z R2 Freeze:

```text
caselab_geometry files: R1=10 / R2=10
ADDED=0
REMOVED=0
CHANGED=0

*.scad files: R1=6 / R2=6
ADDED=0
REMOVED=0
CHANGED=0
```

**STATUS: 100% IDENTICAL.**

Nie zmieniono generatorów geometrii, CSG, wymiarów obudowy, parametrów TFT/LID ani treści plików `.scad`.

## 7. Final Acceptance R2 Freeze

Finalny baseline podlega następującym bramkom:

```text
python -m pytest
241/241 PASSED
177/177 subtests
0 warnings
RC=0

Master Architecture Guardrail
5/5 GREEN
0 violations
RC=0

py_compile
336/336 PASS

node --check web/app.js
PASS

python tools/release_smoke_test.py
OK - Z160 test wydania zakonczony powodzeniem.
RC=0
```

## 8. Czystość archiwum

Kanoniczny artefakt:

```text
CaseLab3D_Z160_R2_CONSOLIDATED_OPENSCAD_ENGINE.zip
```

Archiwum jest budowane z defensywnym wykluczeniem:

- `.pytest_cache`,
- `__pycache__`,
- `*.pyc`,
- `*.pyo`,
- `*.log`.

Finalny SHA256 jest publikowany obok archiwum w `R2_CONSOLIDATED_OPENSCAD_ENGINE_SHA256.txt`, ponieważ checksum samego ZIP-a nie może być samoreferencyjnie zapisany wewnątrz identycznych bajtów tego ZIP-a.

## 9. Status końcowy

**R2 CLOSED / OPENSCAD ENGINE BASELINE FROZEN / SAFETY-NET 241 GREEN.**

Od tego baseline'u dalsza refaktoryzacja może zakładać jeden właścicielski kontrakt lifecycle dla zarządzanych procesów OpenSCAD: `ScadEngineProcessRunner`.
