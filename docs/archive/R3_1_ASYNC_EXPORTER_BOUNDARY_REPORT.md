# R3.1 — Async Exporter Boundary: Inventory & Contract Report

## 1. Cel i baseline

Krok R3.1 jest krokiem diagnostyczno-kontraktowym rozpoczynającym Blok R3. Kod produkcyjny `caselab_*` oraz `web/` pozostaje **Read-Only**.

Baseline wejściowy:

- `CaseLab3D_Z160_R2_CONSOLIDATED_OPENSCAD_ENGINE.zip`
- SHA256: `ca98dc1a82f11dae6704f7ba16ab00241c1c28eddac83ad076f4c2af593652cd`
- kanoniczna kolekcja wejściowa: `241/241 GREEN`

SHA256 baseline'u został ponownie sprawdzony przed rozpoczęciem prac i jest zgodny.

## 2. Statyczny audyt `caselab_core/async_exporter.py`

### 2.1 Granica importów

`caselab_core/async_exporter.py` importuje wyłącznie:

- standard library: `dataclasses`, `pathlib`, `queue`, `threading`, `typing`, `logging`, `time`, `uuid`,
- `caselab_core.export_port.ExportFileSystemPort`,
- `caselab_core.scad_engine_port` (`ScadEngineProcessRunner` i typy kontraktowe procesu).

Nie znaleziono bezpośrednich ani pośrednio inicjalizowanych przez czysty import zależności do:

- `caselab_ui`,
- `tkinter`,
- `customtkinter`,
- `caselab_app`,
- `caselab_runtime`.

Nowy test wykonuje import w świeżym interpreterze (`python -S`) i sprawdza `sys.modules`; wynik: **0 modułów UI/Tk załadowanych**.

### 2.2 Composition root i adapter UI

Granica UI jest jawna:

- `AsyncExportEventLoop` (`async_exporter.py:22-26`) definiuje neutralny protokół `call_later(delay_ms, callback)`,
- `caselab_ui/async_export_event_loop_adapter.py` implementuje `TkAsyncExportEventLoopAdapter`, który dopiero na brzegu systemu mapuje `call_later()` na `widget.after()`,
- `caselab_runtime/app_bootstrap_workspace.py:163-176` tworzy `AsyncExporter(TkAsyncExportEventLoopAdapter(self), storage=...)`.

Wniosek: **zależność biegnie UI -> adapter -> Core; Core nie zna Tkintera**.

### 2.3 Callbacki postępu i wyniku

`AsyncExportJob` przenosi dwa callbacki:

- `callback(AsyncExportResult)` — zakończenie zadania,
- opcjonalny `progress_callback(stage, payload)` — postęp.

Worker nie wywołuje ich bezpośrednio. Ścieżka jest następująca:

1. worker wywołuje `_emit()` / `_after()`,
2. callable trafia do thread-safe `Queue` (`_ui_callbacks`),
3. `_drain_ui_callbacks()` wykonuje maksymalnie 100 callbacków w jednym przebiegu,
4. kolejne drenowanie jest planowane przez neutralny `event_loop.call_later(25, ...)`.

Test R3.1 potwierdza, że zarówno progress, jak i callback wyniku są wykonywane dopiero przez wątek event-loop, a nie przez `CaseLabAsyncExporter`.

### 2.4 Model współbieżności i event loop

`AsyncExporter` **nie zarządza pętlą `asyncio`** i nie importuje `asyncio`.

Aktualny kontrakt to:

- jedna `Queue[AsyncExportJob | None]`,
- jeden daemon worker `Thread(name="CaseLabAsyncExporter")`,
- `Event` dla anulowania i zamknięcia,
- osobne `Lock` dla stanu bieżącego zadania oraz historii,
- jeden kontrolowany lane wykonawczy na instancję eksportera.

`cancel_current()` jedynie ustawia `Event` i kolejkuje status — nie czeka na zakończenie procesu. Faktyczne przerwanie procesu odbywa się w workerze przez `ScadEngineProcessRunner`, czyli nie blokuje event-loop/UI.

`shutdown(cancel=True)` jest celowo nieblokujący: ustawia `_closing`, wyłącza polling callbacków, ustawia cancel i dodaje sentinel `None`. Desktopowy owner w `workspace_lifecycle_shortcuts.py:567-576` czeka na worker przez powtarzane `after(50, ...)`, bez blokowania Tk.

Nowy test R3.1 potwierdza:

- responsywność event-loop podczas aktywnego zadania,
- `cancel_current()` < 100 ms w syntetycznym scenariuszu,
- przejście wyniku do `cancelled=True`,
- deterministyczne zakończenie workera po `shutdown()`.

### 2.5 Proces OpenSCAD

Po zamrożonym Bloku R2 `AsyncExporter` nie zna `subprocess` bezpośrednio. `_run_command()` deleguje do:

`ScadEngineProcessRunner.run_polled_capture()`

z kontraktem:

- timeout,
- `cancel_requested`,
- polling 100 ms,
- bounded capture 256 KiB,
- wspólny tree-kill,
- `on_start` / `on_finish` do atomowego śledzenia bieżącego procesu.

R3.1 nie zmienia żadnego elementu tej ścieżki.

## 3. Izolacja plików tymczasowych

`AsyncExporter._execute()` nie renderuje bezpośrednio do pliku docelowego. `ExportFileSystemPort.create_staging_path()` używa:

`tempfile.mkstemp(prefix=f".{target.stem}.", suffix=target.suffix, dir=target.parent)`

Każde zadanie otrzymuje unikalny plik stagingowy w katalogu targetu. Publikacja jest atomowa (`os.replace`), a `finally` zawsze wykonuje cleanup stagingu.

Test R3.1 uruchamia dwie niezależne instancje eksportera równolegle i potwierdza:

- dwa różne staging paths,
- zachowanie właściwego katalogu i rozszerzenia,
- brak kolizji danych,
- poprawne opublikowanie obu targetów,
- usunięcie obu stagingów po zakończeniu.

W pojedynczej instancji eksportera zadania są celowo wykonywane sekwencyjnie. Równoległość jest możliwa między niezależnymi instancjami/kontekstami i jest izolowana przez `mkstemp`.

## 4. Bitowa stabilność parametrów i struktur SCAD

Dodano kontrakt reprezentatywnego profilu okrągłego, całkowicie headless, oparty na `ScadGenerationContext` + `ScadService` + istniejącym backendzie `generate_round_scad`.

Zamrożone wartości R2:

- SHA256 kanonicznego JSON parametrów: `a0b586bd42b6defd1b49aa5d469a6b9158ca3203b916e870afa6979e11f8c192`,
- project fingerprint: `98844c49e5c2c73f0880bb45e3082dc2510ea20e87b2f28d381f6e0312551ce1`,
- generation-context fingerprint: `650dadd253f9801c22c391f73550c875ccb5000cd16af992357a1ccca4f5e624`,
- SHA256 wygenerowanego SCAD: `bc7839f9d00d6516c8957802a051be7c75194990b13fdc33901623f5baf793d4`,
- długość UTF-8 SCAD: `12604` bajtów,
- builder: `round`,
- mode: `assembly`,
- struktura `ScadGenerationResult`: `code, mode, project_fingerprint, code_sha256, duration_ms, builder_name, build_stages`.

Wynik R3.1: **bitowa zgodność zachowana**.

## 5. Otaczające moduły i zależności

### `caselab_core/export_port.py`

Jawny adapter filesystemu. Odpowiada za unikalny staging, atomic publish, cleanup i temporary resources. Nie zna UI.

### `caselab_core/scad_engine_port.py`

Jawny adapter procesu. Odpowiada za subprocess, stdout/stderr, timeout/cancel i tree-kill. Nie zna UI.

### `caselab_ui/async_export_event_loop_adapter.py`

Jedyny bezpośredni most z kontraktu event-loop eksportera do `widget.after()`.

### `caselab_runtime/app_bootstrap_workspace.py`

Composition root: wstrzykuje Tk adapter i wspólny `ExportFileSystemPort` z `ExportExecutionContext`.

### `caselab_web_server.py`

`WebExportRunner` dziedziczy z `AsyncExporter`, ale jako headless HTTP runner nie inicjalizuje wątku UI/worker queue; korzysta synchronicznie z `_execute()` i tych samych portów procesu/filesystemu. Nie narusza czystości importowej Core. Jest jednak zależny od prywatnego `_execute()` — to **obserwacja architektoniczna**, nie regresja R3.1 i nie była zmieniana w tym kroku.

## 6. Test kontraktowy R3.1

Nowy plik:

`tools/test_r3_1_async_exporter_boundary.py`

Dodano 5 testów:

1. headless import — brak `caselab_ui` / Tk / customtkinter,
2. callback marshalling worker -> event-loop,
3. nieblokujący cancel + responsywność event-loop + brak żywego workera po shutdown,
4. unikalność i cleanup stagingu przy dwóch równoległych exporterach,
5. bitowo stabilny profil SCAD i struktura wyniku.

Izolowany wynik:

`5 passed`

## 7. Dostosowanie infrastruktury testowej

Kanoniczny licznik kolekcji został zaktualizowany z 241 do 246 w testach R1.2/R1.3.

W czasie pełnego przebiegu środowisko pomiarowe ponownie ujawniło znany problem hostowego startup hooka dla **syntetycznych dzieci Python** w starym teście Z135. Produkcyjny kod nie był zaangażowany. Zgodnie z wcześniej przyjętą praktyką R2.2, wyłącznie testowy helper Z135 został zmieniony z `python -c` na `python -S -c`, aby syntetyczne dziecko nie inicjalizowało zewnętrznego `sitecustomize`/harnessu.

Zmiana dotyczy wyłącznie `tools/test_z135_integrity.py` i nie zmienia testowanego kontraktu AsyncExporter/OpenSCAD.

## 8. Safety-Net R3.1

Pełny przebieg w neutralnym środowisku procesu nadrzędnego:

- `python -m pytest -q`: **246 passed**,
- subtests: **177 passed**,
- warnings: **0**,
- RC: **0**,
- pytest: **28.51 s**,
- real shell return: **29.76 s**.

Pozostałe bramki:

- Master Architecture Guardrail: **5/5 GREEN**, 0 violations,
- `py_compile`: **337/337 PASS**,
- `node --check web/app.js`: **PASS**,
- `python tools/release_smoke_test.py`: **Z160 PASS**, RC=0.

## 9. Read-Only production check

Porównanie SHA256 kontrolowanego zakresu produkcyjnego bezpośrednio z finalnym ZIP-em R2:

- BASE_FILES = `287`,
- WORK_FILES = `287`,
- ADDED = `0`,
- REMOVED = `0`,
- CHANGED = `0`.

Podczas testów dwa runtime JSON-y w `web/runtime` zostały chwilowo nadpisane przez scenariusze testowe; przed utworzeniem artefaktu R3.1 zostały odtworzone bitowo z baseline'u R2. Finalny Read-Only check jest **PASS / IDENTICAL**.

## 10. Pliki zmienione w R3.1

Wyłącznie infrastruktura testowa/dokumentacja:

- `tools/test_r3_1_async_exporter_boundary.py` — nowy kontrakt R3.1,
- `tools/test_r1_2_collection_boundary.py` — licznik 246,
- `tools/test_r1_3_environment_uniformity.py` — licznik 246,
- `tools/test_z135_integrity.py` — syntetyczny child Python uruchamiany z `-S`,
- `R3_1_ASYNC_EXPORTER_BOUNDARY_REPORT.md` — niniejszy raport.

Kod produkcyjny: **0 zmian**.

## 11. Wniosek

R3.1 potwierdza, że `caselab_core.async_exporter` ma już prawidłową granicę architektoniczną:

- Core jest headless,
- UI/Tkinter znajduje się wyłącznie za adapterem event-loop,
- callbacki są marshallowane przez thread-safe queue,
- długi render nie blokuje pętli UI,
- cancel/shutdown mają kontrolowany lifecycle,
- staging jest izolowany,
- parametry i wynik SCAD zachowują bitową zgodność z R2.

Krok R3.1 może zostać zamknięty jako **READ-ONLY PRODUCTION / CONTRACT GREEN**. Naturalnym następnym krokiem R3 jest dalsze uszczelnienie publicznego boundary eksportu i usunięcie zależności konsumentów od prywatnych metod eksportera, bez naruszania geometrii.
