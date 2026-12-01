# R7.6 — Export Parity

## Cel

Web i Desktop korzystają z jednego headless pipeline'u artefaktów. R7.6 dodaje `caselab_core.artifact_pipeline.ExportArtifactPipeline`, który nie zna Tkintera, HTTP ani DOM i korzysta wyłącznie z kanonicznego snapshotu projektu, `project_fingerprint()`, `ExportFileSystemPort` oraz `ScadEngineProcessRunner`.

## Profile

- `TEST` — SCAD assembly/body/lid + STL BODY/LID + project JSON + report.
- `PRINT` — SCAD wszystkich drukowanych części + Complete STL Set + project JSON + report.
- `PRESENTATION` — assembly SCAD + PNG viewset + project JSON + report.
- `FULL_PACKAGE` — komplet SCAD + STL + PNG + project JSON + Markdown report.

## Complete STL Set

Lista części jest wyznaczana z projektu. BODY i LID są zawsze obecne. Warunkowo dołączane są FRONT/BACK panels, TFT bezel, battery cover, display clamp i części ruchomego TFT. Każda część jest renderowana przez OpenSCAD tylko wtedy, gdy exact cache danego fingerprintu nie zawiera poprawnego STL.

## PNG Viewset

Stałe widoki:

- `isometric`
- `front`
- `side`
- `exploded`

Pierwsze trzy korzystają z dokładnego assembly SCAD i headless CLI OpenSCAD. `exploded` budowany jest z dokładnych, cache'owanych STL BODY/LID/paneli/akcesoriów i renderowany jako faktycznie rozsunięty model. Na Linuxie pipeline automatycznie używa `xvfb-run -a`, jeśli narzędzie jest dostępne, dzięki czemu OpenSCAD może generować PNG bez sesji X użytkownika.

## Exact cache

Klucz cache to `project_fingerprint(canonical_project_snapshot(project))`. Struktura:

```text
<cache_root>/<fingerprint>/
  SCAD/
  STL/
  PNG/
```

Przy trafieniu cache pipeline kopiuje istniejący artefakt do paczki wynikowej i nie wywołuje OpenSCAD ponownie.

## Web API

- `GET /api/export/profiles`
- `POST /api/export/complete-stl`
- `POST /api/export/png-viewset`
- `POST /api/export/package`

Każdy wynik zawiera fingerprint, `cache_hit`, publiczne adresy plików oraz `zip_url`.

## Web UI

Workspace Eksport zawiera wybór profilu i trzy przyciski: Complete STL Set ZIP, PNG Viewset ZIP i Print Package ZIP. Galeria PNG renderuje wyłącznie publiczne URL-e zwrócone przez backend. JavaScript nie generuje SCAD, STL, PNG, ZIP ani fingerprintu.
