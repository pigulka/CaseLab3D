# CaseLab3D — R7 Final System Parity Report

**Etap:** R7.7 — Parity Verification & Final System Audit  
**Status:** **R7 RELEASE FREEZE — PASS**  
**Baza wejściowa:** `CaseLab3D_Z160_R7_6_EXPORT_PARITY.zip`

## 1. Cel audytu

R7.7 zamraża kontrakty wprowadzone w R7.1–R7.6 i weryfikuje, że Desktop oraz Web nie utrzymują dwóch niezależnych implementacji reguł projektu. Ścieżka Desktop jest testowana jako bezpośrednie, in-process `SharedCoreAPI`; ścieżka Web przechodzi przez prawdziwy HTTP `POST /api/command`, sesyjny `ProjectCommandGateway` oraz ten sam headless core.

## 2. Cross-platform parity

Safety-Net: `tools/test_r7_7_parity_verification.py`

Scenariusz wykonuje dziewięć kolejnych mutacji:

1. `project.patch_params` — wymiary obudowy i zaawansowane parametry paneli FRONT/BACK,
2. `hole.add`,
3. `hole.mirror`,
4. `text.add`,
5. `text.mirror`,
6. `preset.instantiate` — realny compound FAN 40,
7. `preset.instantiate` — Wallpaper `HEX MESH`,
8. `preset.instantiate` — A42 EDGE ARMOR,
9. `preset.instantiate` — A43 PANEL SEAM.

Wynik audytu:

- canonical snapshot Desktop == Web: **TAK**,
- fingerprint po każdym kroku Desktop == Web: **TAK**,
- finalny project fingerprint: `8a50afb8871492673a2b2a864ad1741a795170a4bb5977b675d8e1dc974b7b02`,
- finalny SCAD SHA256 Desktop: `458967b61a2b3bbb51e0976073109a085e34a5e9f4225ebdb1291e5b92ca5016`,
- finalny SCAD SHA256 REST/Web: `458967b61a2b3bbb51e0976073109a085e34a5e9f4225ebdb1291e5b92ca5016`,
- fingerprint ostatniego eventu `project.model.changed` == fingerprint projektu: **TAK**.

Końcowy projekt scenariusza zawiera 233 rekordy `holes` (w tym FAN/Wallpaper/A42/A43) i 2 rekordy `texts`.

## 3. Headless i I/O boundary

Audyt importów potwierdza, że import:

- `caselab_core.command_dispatcher`,
- `caselab_core.shared_api`,
- `caselab_core.artifact_pipeline`,
- `caselab_web_server`

nie ładuje `tkinter` ani `caselab_ui`.

Master guardrail R6 pozostaje autorytatywnym skanerem granic warstwowych i mutującego I/O. Wynik R7.7: **5/5 GREEN, 0 naruszeń**.

Mutujące I/O pozostaje ograniczone do wyznaczonych adapterów/repository (`ExportFileSystemPort`, `ApplicationFileSystemPort`, `ProjectRepository` i zatwierdzone adaptery runtime).

## 4. Stan kontraktów R7

### R7.1 — Shared Command Contract

30 kanonicznych komend, JSON-safe payload schema, canonical snapshot i stabilny SHA256 fingerprint.

### R7.2 — Headless Project Command API

`ProjectCommandDispatcher` wykonuje wszystkie 30 komend bez Tkinter/GUI. `SharedCoreAPI.dispatch_command()` jest wspólną granicą in-process.

### R7.3 — REST + SSE Event Gateway

`POST /api/command` wykonuje te same komendy. `/api/events` publikuje `project.model.changed` i `render.job.status`.

### R7.4 — Web Command Decoupling

Mutacyjna logika holes/texts/repair/history została usunięta z `web/app.js`. JS wysyła intencję i przyjmuje canonical snapshot z backendu.

### R7.5 — Advanced Geometry UI Parity

Web udostępnia pełny katalog presetów, FAN compound, Wallpaper, A42/A43/A46, B3 cantilever/panel controls i TFT bezel/readiness przez headless commands.

### R7.6 — Export Parity

Wspólny `ExportArtifactPipeline`: Complete STL Set, headless PNG viewset, export profiles, Print Package i exact artifact cache po `project_fingerprint()`.

### R7.7 — Verification / Freeze

Bitowa zgodność snapshot/fingerprint/SCAD jest sprawdzana bezpośrednio między in-process core i REST gateway. Headless + I/O guardrail pozostają GREEN.

## 5. Pełna regresja

Świeży przebieg R1–R7.7:

| Etap | Testy | Wynik |
|---|---:|---|
| R1–R5 | 115 | GREEN |
| R6 | 7 | GREEN |
| R7.1–R7.7 | 43 | GREEN |
| **Łącznie** | **165** | **165/165 GREEN** |

Master Guardrail: **5/5 GREEN, 0 naruszeń**.

## 6. Release Freeze — końcowe bramki

Końcowa walidacja na czysto rozpakowanym archiwum potwierdziła:

- **165/165 testów GREEN**,
- master guardrail: **5/5 GREEN, 0 naruszeń**,
- `py_compile`: **322/322**,
- `node --check`: **9/9 skryptów Web PASS**,
- release smoke: **PASS** (`OK - Z160 test wydania zakonczony powodzeniem.`),
- ZIP: **0** `__pycache__`, `.pyc`, `.pyo`,
- headless import: **Tkinter=False**, **caselab_ui=False**.

R7 spełnia wszystkie kryteria release freeze.

## 7. Decyzja architektoniczna

Po R7 jedynym źródłem reguł projektu jest headless core. Desktop korzysta z tej granicy in-process; Web dodaje wyłącznie transport REST/SSE i warstwę prezentacji. SCAD/STL/PNG/Print Package wykorzystują wspólny model i wspólny fingerprint. Utrzymywanie drugiej implementacji reguł biznesowych w JS jest objęte testami regresyjnymi i traktowane jako naruszenie kontraktu R7.


## 8. Final sign-off

**Desktop ↔ Web Project Snapshot Parity: PASS**  
**Desktop ↔ Web Fingerprint Parity: PASS**  
**Desktop ↔ Web SCAD SHA256 Parity: PASS**  
**Headless / I/O Boundary: PASS**  
**R7 RELEASE FREEZE: PASS**
