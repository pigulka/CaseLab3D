# R7.1 — Shared Command Contract Desktop ↔ Web

## Cel

Ten dokument definiuje **kanoniczny protokół mutacji projektu** dla CaseLab3D. Od R7.1 Desktop i Web mają posługiwać się tym samym słownikiem komend, tym samym payloadem JSON oraz tym samym formatem odpowiedzi.

R7.1 **nie przenosi jeszcze realnych handlerów** do nowego API. To zadanie R7.2. W R7.1 zamrażamy kontrakt tak, aby kolejne warstwy mogły być migrowane bez ponownego definiowania semantyki po stronie JavaScript.

Źródłem prawdy jest `caselab_core/command_manifest.py`, `COMMAND_MANIFEST_VERSION = "1.0"`.

## Envelope

Transport REST, WebSocket, Desktop EventBus lub test integracyjny przekazuje logicznie:

```json
{
  "command": "hole.move",
  "payload": {
    "selector": {"id": "hole_001"},
    "coordinates": {"x": 12.0, "z": 4.5}
  },
  "source": "web"
}
```

`source` nie wpływa na wynik domenowy. Identyczny `snapshot + command + payload` ma prowadzić do identycznego projektu końcowego.

## Standardowa odpowiedź mutacji

Po wykonaniu handlera warstwa R7.2 będzie zwracała:

```json
{
  "contract_version": "1.0",
  "command": "hole.move",
  "changed": true,
  "snapshot": {"...": "canonical project snapshot"},
  "fingerprint": "64-znakowy SHA-256"
}
```

`fingerprint` jest SHA-256 z kanonicznego JSON (`sort_keys=True`, kompaktowe separatory, UTF-8). Kolejność elementów list jest znacząca. Kolejność kluczy obiektów nie jest znacząca.

Historyczne aliasy `texts/text_items` oraz `constraints/_project_constraints` są synchronizowane w canonical snapshot, aby Desktop i Web nie produkowały różnych fingerprintów wyłącznie przez nazwę aliasu.

## Selector

Komendy wskazujące istniejący element używają:

```json
{"selector": {"id": "stable-id"}}
```

lub:

```json
{"selector": {"index": 3}}
```

Preferowanym identyfikatorem transportowym jest stabilne `id`/`_core_id`. `index` pozostaje częścią kontraktu v1 dla zgodności z istniejącymi kontrolerami.

## Kanoniczne komendy v1

### Projekt

- `project.patch_params` — atomowa zmiana pól parametrów. Payload: `{"changes": {...}}`. Obejmuje również strukturalne parametry paneli, PCB, LiPo, LID/TFT i pozostałe pola, które nie są osobnymi kolekcjami.

### Otwory

- `hole.add` — `{"item": {...}}`
- `hole.update` — `{"selector": {...}, "changes": {...}}`
- `hole.delete` — `{"selector": {...}}`
- `hole.duplicate` — `{"selector": {...}, "offset": {x/y/z/dx/dy/dz...}}`
- `hole.move` — `{"selector": {...}, "coordinates": {...}}`
- `hole.mirror` — `{"selector": {...}, "axis": "x|y|z", "make_copy": true|false}`
- `hole.series` — `{"selector": {...}, "count": N>=2, "step": {...}}`
- `hole.reorder` — `{"selector": {...}, "target_index": N}`

### Smart Placement (R8.2 extension)

- `placement.apply` — UI przekazuje wyłącznie intencję pozycjonowania (`center`, krawędź lub narożnik) i selector elementu. Współrzędne są obliczane przez `ProjectController`/`PlacementEngine`; transport nie jest źródłem prawdy dla pozycji.

### Napisy

- `text.add` — `{"item": {...}}`
- `text.update` — `{"selector": {...}, "changes": {...}}`
- `text.delete` — `{"selector": {...}}`
- `text.duplicate` — `{"selector": {...}, "offset": {...}}`
- `text.move` — `{"selector": {...}, "coordinates": {...}}`
- `text.mirror` — `{"selector": {...}, "axis": "x|y|z", "make_copy": true|false}`
- `text.reorder` — `{"selector": {...}, "target_index": N}`

### Wyświetlacze

`display.*` jest wspólną abstrakcją dla stałych modułów wyświetlaczy oraz elementów, które dziś część parametrów przechowują w polach projektu. R7.2 będzie odpowiedzialny za adapter do istniejącego modelu danych.

- `display.add` — `{"item": {...}}`
- `display.update` — `{"selector": {...}, "changes": {...}}`
- `display.delete` — `{"selector": {...}}`
- `display.duplicate` — `{"selector": {...}, "offset": {...}}`
- `display.move` — `{"selector": {...}, "coordinates": {...}}`
- `display.lock` — `{"selector": {...}, "locked": true|false}`
- `display.reorder` — `{"selector": {...}, "target_index": N}`

### Constraints

- `constraint.add` — `{"item": {...}}`
- `constraint.update` — `{"selector": {...}, "changes": {...}}`
- `constraint.delete` — `{"selector": {...}}`

### Presety, naprawy i historia

- `preset.instantiate` — `{"name": "USB-C", "overrides": {...}}`
- `preset.user_save` — zapis zwalidowanej definicji użytkownika w `user_presets` projektu.
- `preset.fast_apply` — atomowe zastosowanie szybkiego presetu; pozycja jest rozwiązywana w Core przez `PresetManager` + `PlacementEngine`.
- `repair.apply` — `{"repair_id": "...", "options": {...}}`
- `history.undo` — `{"steps": N>=1}`
- `history.redo` — `{"steps": N>=1}`

## Reguły deterministyczności

1. Manifest nie może zależeć od Tkintera, DOM, HTTP ani WebSocket.
2. Payload jest kopiowany przed walidacją i nie może być później zmieniony przez transport.
3. Ta sama migawka domenowa musi dawać ten sam fingerprint niezależnie od kolejności kluczy JSON.
4. Zmiana jakiegokolwiek pola domenowego musi zmieniać fingerprint.
5. Kolejność elementów `holes`, `texts`, `displays`, `constraints` pozostaje częścią stanu projektu.
6. Handler R7.2 po mutacji musi zwracać canonical snapshot z `build_command_result()`.
7. Web nie powinien po R7.4 sam implementować mirror/series/repair/undo; ma wysyłać komendę z tego manifestu.

## Mapowanie migracyjne

Istniejące kontrolery mają już część niskopoziomowych handlerów (`ProjectCommandService`, `ProjectController`, TransactionManager). Manifest celowo nie kopiuje ich implementacji. R7.2 utworzy warstwę mapującą, np.:

- `hole.add` → istniejące `holes.add` / `model.add`
- `hole.update` → `ProjectCommandService.patch/update`
- `hole.move` → `ProjectCommandService.move`
- `hole.delete` → `ProjectCommandService.remove`
- `text.*` → analogiczne `model.*`
- `history.undo/redo` → istniejący Transaction/Undo port
- `preset.instantiate` → `PresetService`
- `preset.user_save` / `preset.fast_apply` → `PresetManager` + `ProjectController`
- `repair.apply` → istniejące bezpieczne repair actions

## Kryterium parzystości R7.8

Dla identycznej początkowej migawki i tej samej sekwencji komend Desktop oraz Web muszą uzyskać:

```text
canonical project snapshot  MATCH
project fingerprint         MATCH
SCAD SHA256                 MATCH
validation result           MATCH
lista artefaktów eksportu   MATCH
```

Każda nowa mutacyjna funkcja CaseLab3D po R7 musi najpierw otrzymać wpis w `COMMAND_MANIFEST`, zanim zostanie wystawiona w Desktop lub Web.
