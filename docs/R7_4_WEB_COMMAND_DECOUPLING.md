# R7.4 — Web Command Decoupling

## Cel

Warstwa `web/app.js` nie jest już właścicielem reguł mutacyjnych dla otworów, tekstów, procedur naprawczych ani historii undo/redo. Frontend wysyła intencję do wspólnego `POST /api/command`, a stan projektu zastępuje wyłącznie snapshotem zwróconym w `CommandResult`.

## Przepływ

```text
Web formularz / toolbar
    ↓
sendProjectCommand(command, payload)
    ↓
POST /api/command
    ↓
ProjectCommandGateway
    ↓
SharedCoreAPI.dispatch_command()
    ↓
ProjectCommandDispatcher
    ↓
CommandResult { snapshot, fingerprint }
    ↓
applyCommandSnapshot()
    ↓
UI + WebGL refresh
```

Kanał zdarzeń:

```text
GET /api/events (SSE)
    ├─ project.model.changed → refreshFromProjectEvent(fingerprint)
    └─ render.job.status     → aktualizacja statusu renderu
```

## Reguły przeniesione do core

`caselab_core/command_dispatcher.py` odpowiada teraz również za:

- normalizację nowych i aktualizowanych otworów,
- normalizację nowych i aktualizowanych tekstów,
- zachowanie metadanych istniejącego rekordu podczas update,
- czyszczenie historycznych metadanych grupy DB9 po zmianie głównego kształtu,
- wybór zestawu bezpiecznych napraw `repair.apply(all_safe)`.

Dla otworu typu `circle` core ustala kanonicznie `h = w` oraz `radius = 0`.

## Funkcje usunięte z web/app.js

Usunięto lokalne implementacje reguł:

- `normalizeHole`
- `normalizeProjectText`
- `applyRepairToProject`
- `applyHistoryAt`
- `commitHoles`
- `commitTexts`

## Funkcje będące teraz cienkimi wrapperami komend

- `saveHole`
- `deleteHole`
- `duplicateHole`
- `toggleHole`
- `copyHoleToOppositePanel`
- `mirrorSelectedHole`
- `createHoleSeries`
- `saveText`
- `deleteText`
- `duplicateText`
- `toggleText`
- `copyTextOpposite`
- `mirrorSelectedText`
- `commitRepair`
- `undoEdit`
- `redoEdit`

Żadna z tych funkcji nie wykonuje `splice()`/`push()` na kolekcjach projektu ani nie przypisuje lokalnie `holes`, `texts` lub `text_items`.

## Kompatybilność legacy

`tools/test_z137_web.js` został zaktualizowany z testu starego `commitHoles()` na kontrakt R7.4. Test formularza potwierdza, że:

- `saveHole()` wysyła `hole.update`,
- selector zachowuje stabilne `id`,
- payload zachowuje `_core_id` i niestandardowe metadane,
- wartości formularza są przekazywane bez utraty danych,
- geometryczna normalizacja okręgu należy do core.

## Safety-Net

`tools/test_r7_4_js_decoupling.py` sprawdza statycznie i integracyjnie:

1. użycie `/api/command` oraz `/api/events`,
2. brak lokalnych mutatorów wskazanych powyżej,
3. normalizację `hole.add` w core,
4. normalizację i mirror tekstu w core,
5. server-side `repair.apply` + `history.undo/redo`,
6. atomowość błędnego payloadu HTTP 400.

## Granica R7.4

R7.4 usuwa dublowanie logiki dla zakresu CRUD holes/texts, mirror/series, repair i undo/redo. Pozostałe zaawansowane workflow Web (m.in. pełne presety/theme kits/advanced geometry UI) pozostają zakresem kolejnych kroków R7.5+.
