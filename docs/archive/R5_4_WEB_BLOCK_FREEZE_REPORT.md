# CaseLab 3D — R5.4 Web Layer Consolidation & R5 Freeze

## 1. Decyzja

**Krok:** R5.4 — Web Layer Consolidation & R5 Freeze  
**Baseline wejściowy:** `CaseLab3D_Z160_R5_3_FRONTEND_CONTRACT.zip`  
**SHA256 baseline R5.3:** `f5b784f47cebb453145eac65f9a4dd0ee373a9b4ac806bbb23c3a468f88c79bb`

**DECISION: PASS — BLOK R5 ZAMROŻONY.**

R5.4 jest krokiem Read-Only. Nie zmieniono żadnego pliku produkcyjnego. Finalny baseline R5 zachowuje granicę:

`web/app.js -> /api/command / API HTTP -> caselab_web_server.py -> SharedCoreAPI / ProjectController / AsyncExporter`.

## 2. Końcowy audyt granicy Web

Ponownie przeskanowano osiem historycznych bypassów usuniętych w R5.2:

- `Handler.do_POST -> ProjectRepository()` — 0,
- `Handler.do_POST -> generate_full_scad()` — 0,
- trzy bezpośrednie wejścia handlera do `ExportArtifactPipeline` — 0,
- `prepare_full_project -> ProjectRepository()` — 0,
- `_render_worker -> generate_full_scad()` — 0,
- callback pipeline artefaktów -> `generate_full_scad()` — 0.

**Łącznie: 0 bezpośrednich bypassów.**

Kontrakt frontendu R5.3 pozostał aktywny:

- `authoritativeProjectSnapshot()` — PASS,
- trwałe zmiany parametrów przez `project.patch_params` — PASS,
- presety przez `preset.instantiate` — PASS,
- `/api/command` — PASS,
- SSE `project.model.changed` — PASS,
- SSE `render.job.status` — PASS.

Zbiorczy R5 boundary suite: **30/30 GREEN, RC=0**.  
Dedykowany freeze contract R5.2 + R5.3: **10/10 GREEN, RC=0**.

## 3. Read-Only / produkcja

Porównano źródła produkcyjne roboczego drzewa R5.4 z dokładnie rozpakowanym baseline R5.3.

- kontrolowane pliki produkcyjne: **283**,
- changed: **0**,
- missing: **0**,
- added: **0**.

**R5.4 production differential: 0 / 0 / 0.**

Finalne archiwum zostało zbudowane z czystego, ponownie rozpakowanego baseline R5.3, a następnie uzupełnione wyłącznie o dowody akceptacyjne i dokumentację R5.4. W ten sposób artefakty wykonawcze testów nie są traktowane jako zmiany produkcyjne.

## 4. Safety-Net R5.4

Kolekcja pytest: **291 testów**.

Pełne, rozłączne i wzajemnie wykluczające się pokrycie:

| Partycja | Wynik |
|---|---|
| R1–R4 | **157/157 GREEN + 33 subtests, RC=0** |
| R5–R7.7 | **80/80 GREEN + 127 subtests, RC=0** |
| post-R7.7 / Z | **54/54 GREEN + 26 subtests, RC=0** |
| **Łącznie** | **291/291 GREEN + 186/186 subtests** |

`pytest.ini` utrzymuje `filterwarnings = error`; przebiegi akceptacyjne zakończyły się bez warningów.

### Uwaga o pojedynczym procesie pytest

Bezpośredni jednoprocowy `python -m pytest -q` z `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` ponownie wykazał znany problem cross-test lifecycle i nie zakończył procesu przed limitem wykonawczym po przejściu około 76% kolekcji. Nie jest on oznaczony jako GREEN ani jako RC=0. Ten problem był już klasyfikowany w poprzednich krokach R5 i nie powstał w R5.4.

Finalna decyzja R5.4 opiera się na zamrożonym od R5.2/R5.3 modelu trzech deterministycznych partycji, które łącznie pokrywają **100% = 291/291** w osobnych procesach, każdy z `RC=0`.

## 5. Pozostałe gate'y

- Master Architecture Guardrail: **5/5 GREEN, RC=0**,
- `py_compile`: **347/347 OK**,
- `node --check web/app.js`: **PASS, RC=0**,
- Node frontend mock contract: **PASS, RC=0**,
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**.

## 6. Integralność geometrii i SCAD

Względem zamrożonego baseline R5.3:

- `caselab_geometry/*.py` + kontrolowane statyczne `.scad`: **17/17 BIT-IDENTICAL**,
- 10 kanonicznych dynamicznie generowanych profili SCAD: **10/10 BIT-IDENTICAL**.

Kanoniczny test R3.3 potwierdza te same SHA256 generowanych wyników. Nie stwierdzono zmiany geometrii ani tekstowego wyniku OpenSCAD.

## 7. Konsolidacja Bloku R5

### R5.1 — Web API Boundary Inventory

Krok diagnostyczno-kontraktowy. Zamroził rzeczywistą strukturę warstwy Web (`caselab_web_server.py` + `web/app.js`) oraz zidentyfikował legacy bypassy do repozytorium, generatora SCAD i pipeline artefaktów. Kod produkcyjny pozostał Read-Only. Kolekcja wzrosła do **281 testów**.

### R5.2 — Web Route Decoupling

Usunięto wszystkie wykryte bypassy tras Web: **8 -> 0**. `/api/save`, `/api/scad`, render i export artifact pipeline zostały skierowane przez publiczne granice `ProjectController`, `SharedCoreAPI` i `AsyncExporter`. Frontend pozostał kompatybilny. Kolekcja: **286 testów**.

### R5.3 — Frontend State & Event Contract Alignment

Rozdzielono lokalny draft UI od kanonicznego snapshotu backendu. Trwałe mutacje korzystają z `/api/command`, `project.patch_params` i dedykowanych komend domenowych; po sukcesie stan pochodzi z `CommandResult.snapshot`. Zmieniony został wyłącznie `web/app.js`. Kolekcja: **291 testów**.

### R5.4 — Freeze

Brak zmian produkcyjnych. Ponownie potwierdzono 0 bypassów, kontrakt frontendu, pełne pokrycie 291/291 w trzech partycjach, guardrail, kompilację, Node, Z160 oraz bitową integralność geometrii i SCAD.

## 8. Zamrożony baseline R5

Archiwum: `CaseLab3D_Z160_R5_4_WEB_BLOCK_FREEZE.zip`  
Dokładna suma SHA256 i rozmiar są zapisane w zewnętrznym pliku `R5_4_SHA256.txt` wygenerowanym po utworzeniu archiwum.

**Status Bloku R5: CLOSED / PASS.**
