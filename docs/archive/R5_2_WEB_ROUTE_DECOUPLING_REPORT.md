# CaseLab 3D — R5.2 Web Route Decoupling & Bypass Elimination Report

## 1. Decyzja

**Krok:** R5.2 — Web Route Decoupling & Bypass Elimination  
**Baseline wejściowy:** `CaseLab3D_Z160_R5_1_WEB_API_CONTRACT.zip`  
**SHA256 baseline:** `3982f1fa9aaf6423c699689814f932a1efa9a53743355966a56ec70ebad6af5f`

**DECISION: PASS.** Wszystkie legacy-bypassy z warstwy routingu Web zostały usunięte. Frontend `web/app.js` nie został zmieniony, struktury odpowiedzi HTTP zachowano, a wygenerowany SCAD pozostał bajtowo zgodny z R5.1.

## 2. RED → GREEN

Dodano `tools/test_r5_2_web_route_decoupling.py` z pięcioma testami naprowadzającymi.

Stan początkowy przed zmianą produkcji:

- **0/5 GREEN, 5/5 RED**,
- zapis: `R5_2_RED.txt`.

RED wykrywał pięć kategorii naruszeń: bezpośredni zapis przez `ProjectRepository`, bezpośredni generator SCAD w trasie HTTP, generator legacy w workerze renderu, bezpośrednie wejścia tras do `ExportArtifactPipeline` oraz brak rzeczywistej delegacji HTTP do publicznego Core.

Po refaktoryzacji:

- **5/5 GREEN, RC=0**,
- zapis: `R5_2_CONTRACT_GREEN.txt`.

## 3. Usunięte bypassy

Rozszerzony inwentarz R5.2 porównujący baseline R5.1 z wynikiem końcowym:

| Bypass | R5.1 | R5.2 |
|---|---:|---:|
| `Handler /api/save -> ProjectRepository().save_project_dict()` | 1 | 0 |
| `Handler /api/scad -> generate_full_scad()` | 1 | 0 |
| `Handler -> ExportArtifactPipeline.export_*()` | 3 | 0 |
| `prepare_full_project -> ProjectRepository().migrate_project_dict()` | 1 | 0 |
| `_render_worker -> generate_full_scad()` | 1 | 0 |
| `create_artifact_pipeline -> generate_full_scad()` callback | 1 | 0 |
| **Razem** | **8** | **0** |

Surowy wynik: `R5_2_WEB_BYPASS_AUDIT.txt`.

## 4. Nowy przepływ Web → Core

### `/api/save`

Trasa nie tworzy już `ProjectRepository` bezpośrednio. Zapis przechodzi przez:

`Handler.do_POST -> get_project_controller() -> ProjectController.save_project_dict() -> command layer -> repository adapter`

Dla migracji/walidacji projektu dodano publiczną metodę `ProjectController.migrate_project_dict()`. Dzięki temu również `prepare_full_project()` nie zna już implementacji repozytorium.

### `/api/scad` i render STL

Dodano `generate_scad_via_core()`. Trasa HTTP, `_render_worker` oraz artifact pipeline korzystają teraz z publicznej granicy Core zamiast wywoływać `generate_full_scad()` bezpośrednio.

Legacy `generate_full_scad()` pozostaje wyłącznie adapterem niskiego poziomu używanym wewnątrz `ScadService`; nie jest już wywoływany przez endpointy ani pipeline Web.

### `/api/export/*`

Bezpośrednie wywołania `ExportArtifactPipeline.export_*()` zostały usunięte z `Handler.do_POST`. Trasy przechodzą przez `WebArtifactExportRunner`, który dziedziczy po publicznym `AsyncExporter`, a szczegóły `ExportArtifactPipeline` są ukryte za adapterem eksportowym.

Callback generujący SCAD w pipeline korzysta z `generate_scad_via_core()`.

## 5. Kompatybilność HTTP / frontend

`web/app.js` jest bitowo niezmieniony względem R5.1.

Test R5.2 wykonuje realne żądania HTTP i potwierdza zachowanie kontraktów:

- `/api/save` — HTTP 200, pola `ok` i `filename` bez zmian,
- `/api/scad` — HTTP 200, pola `ok`, `filename`, `url` bez zmian,
- dane trafiają przez publiczny `ProjectController` / Core zamiast legacy bypassu.

Dodatkowo regresje Web/Export zweryfikowano istniejącymi testami R7.6, R7.7 i Z137; wszystkie są GREEN.

## 6. Integralność SCAD i geometrii

Źródła geometrii względem R5.1:

- `caselab_geometry/*.py` + `*.scad`: **17/17 BIT-IDENTICAL**,
- zapis: `R5_2_GEOMETRY_SCAD_SOURCE_IDENTITY.txt`.

Wygenerowany SCAD porównano dla 10 kanonicznych projektów przy identycznej ścieżce pakietu, aby wyeliminować wpływ absolutnego `import()` referencyjnego STL:

- **10/10 BIT-IDENTICAL** R5.1 legacy route vs R5.2 public-core route,
- w tym `TEST3_Z160`,
- zapis: `R5_2_GENERATED_SCAD_IDENTITY.txt`.

Kanoniczny test R3.3 dodatkowo zachował wszystkie zamrożone SHA256 profili SCAD.

## 7. Safety-Net R5.2

Kolekcja kanoniczna: **286 testów**.

Zgodnie z dopuszczoną strategią rozłącznych przebiegów wykonano pełne, niepokrywające się segmenty:

| Segment | Wynik |
|---|---|
| R1–R4 | **157/157 GREEN + 33 subtests, RC=0** |
| R5–R7.7 | **75/75 GREEN + 127 subtests, RC=0** |
| post-R7.7 | **54/54 GREEN + 26 subtests, RC=0** |
| **Łącznie** | **286/286 GREEN + 186 subtests** |

`pytest.ini` utrzymuje `filterwarnings = error`; zielone przebiegi nie zgłosiły ostrzeżeń.

Pozostałe gate'y:

- R5.2 contract: **5/5 GREEN, RC=0**,
- Master Architecture Guardrail: **5/5 GREEN, 0 violations, RC=0**,
- `py_compile`: **346/346 OK**,
- `node --check web/app.js`: **PASS, RC=0**,
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**,
- źródła geometrii/SCAD: **17/17 BIT-IDENTICAL**,
- wygenerowany SCAD: **10/10 BIT-IDENTICAL**.

## 8. Zakres zmian produkcyjnych

Względem R5.1 zmieniono dokładnie dwa pliki produkcyjne:

1. `caselab_web_server.py`,
2. `caselab_core/project_controller.py`.

**0 nowych plików produkcyjnych, 0 usuniętych plików produkcyjnych.**

Zmiany testowe/infrastrukturalne:

- nowy `tools/test_r5_2_web_route_decoupling.py`,
- aktualizacja historycznej charakterystyki R5.1 po eliminacji bypassów,
- aktualizacja liczby kolekcji `281 -> 286` oraz wspólnego helpera lifecycle w testach R1.

Pliki runtime zmodyfikowane podczas testów zostały przywrócone z baseline R5.1 przed pakowaniem.

## 9. Wniosek

R5.2 usuwa bezpośrednie zależności tras Web od repozytorium, legacy generatora SCAD i metod artifact pipeline. Warstwa HTTP korzysta teraz z kontrolowanych publicznych granic `ProjectController`, `SharedCoreAPI/Core` i adaptera opartego o `AsyncExporter`, bez zmiany interfejsu używanego przez `web/app.js`.

**Status R5.2: PASS.**
