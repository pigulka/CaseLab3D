# R7.2 — Headless Project Command API

## Cel

`ProjectCommandDispatcher` jest wspólnym wykonawcą komend R7.1 dla Desktop i Web.
Nie importuje Tkintera, `caselab_ui` ani `caselab_app`. Operuje wyłącznie na
snapshotcie projektu i usługach `caselab_core`.

## Konstrukcja

```python
from caselab_core.command_dispatcher import ProjectCommandDispatcher
from caselab_core.command_manifest import CommandEnvelope

session = ProjectCommandDispatcher(project, preset_service=presets)
result = session.execute(CommandEnvelope(
    command="hole.move",
    payload={"selector": {"id": "h1"}, "coordinates": {"x": 12.0}},
    source="web",
))
```

`ProjectCommandDispatcher` przejmuje deep-copy wejściowego projektu. Caller nie
jest mutowany. Po sukcesie wynik jest zgodny z kontraktem R7.1:

```json
{
  "contract_version": "1.0",
  "command": "hole.move",
  "changed": true,
  "snapshot": {},
  "fingerprint": "<sha256>"
}
```

## Atomowość

Payload jest walidowany przed mutacją. Handler pracuje na roboczej kopii
snapshotu. Jeżeli walidacja albo handler rzuci wyjątek, bieżący projekt i jego
fingerprint pozostają bez zmian.

## Selektory

Komendy elementów akceptują:

```json
{"selector": {"id": "h1"}}
```

lub:

```json
{"selector": {"index": 0}}
```

Pole `id` dopasowuje zarówno publiczne `id`, jak i legacy `_core_id`.

## Obsługiwane komendy

Dispatcher realizuje wszystkie 30 nazw z `command_manifest.py`:

- `project.patch_params`
- `hole.add/update/delete/duplicate/move/mirror/series/reorder`
- `text.add/update/delete/duplicate/move/mirror/reorder`
- `display.add/update/delete/duplicate/move/lock/reorder`
- `constraint.add/update/delete`
- `preset.instantiate`
- `repair.apply`
- `history.undo`
- `history.redo`

Mutacje `holes`, `texts` i `constraints` korzystają z istniejącego
`ProjectCommandService`. Instancjonowanie presetów korzysta z `PresetService`.

## Undo / Redo

Historia należy do jednej instancji `ProjectCommandDispatcher`. Nie jest stanem
UI ani globalnym stanem procesu. Snapshoty historii są pełnymi canonical project
snapshots, dlatego `undo` i `redo` przywracają dokładny fingerprint.

## SharedCoreAPI

Nowe wejście transportowe:

```python
SharedCoreAPI.dispatch_command({
    "project": project,
    "command": "text.update",
    "payload": {
        "selector": {"id": "t1"},
        "changes": {"text": "USB-C"}
    },
    "source": "web"
})
```

Odpowiedź:

```json
{
  "ok": true,
  "result": {
    "contract_version": "1.0",
    "command": "text.update",
    "changed": true,
    "snapshot": {},
    "fingerprint": "<sha256>"
  }
}
```

`dispatch()` akceptuje również `operation="dispatch_command"`.

`SharedCoreAPI` zachowuje bieżącą sesję dispatchera tylko dla `history.undo` /
`history.redo`. Jeśli caller przysyła snapshot o innym fingerprintcie, sesja jest
jawnie resetowana do tego snapshotu. Nie ma zależności od Desktop/Web.

## Repair API v1

`repair.apply` centralizuje bezpieczne operacje, które wcześniej istniały po
stronie Web. Obsługiwane identyfikatory v1:

- `normalize_text_aliases`
- `normalize`
- `dimensions`
- `wall`
- `plates`
- `radius`
- `split`
- `lipo`
- `panel_front`
- `panel_back`

PCB pozostaje poza automatycznymi naprawami.

## Granica R7.2

R7.2 nie usuwa jeszcze mutatorów z `web/app.js` i nie przepina Desktop EventBus.
Dostarcza wspólnego headless wykonawcę. Migracja transportów i usunięcie
podwójnej logiki należy do R7.3–R7.4.
