# R7.3 — REST + SSE Event Gateway

## Cel

R7.3 wystawia wspólny kontrakt komend R7.2 do Web bez kopiowania logiki domenowej do JavaScriptu.

## REST

### POST `/api/command`

Wejście:

```json
{
  "project": {"...": "opcjonalny snapshot startowy"},
  "command": "project.patch_params",
  "payload": {"changes": {"case_w": 82.5}},
  "source": "web"
}
```

`project` jest opcjonalny po zainicjalizowaniu sesji. Gateway przechowuje ostatni kanoniczny snapshot i przekazuje komendę do `SharedCoreAPI.dispatch_command()`.

Sukces `200` zwraca bezpośrednio CommandResult v1.0:

```json
{
  "contract_version": "1.0",
  "command": "project.patch_params",
  "changed": true,
  "snapshot": {},
  "fingerprint": "...sha256..."
}
```

Błąd walidacji payloadu: `400`:

```json
{"ok": false, "error_type": "validation_error", "error": "..."}
```

Błąd wykonania poprawnej składniowo komendy: `500`:

```json
{"ok": false, "error_type": "execution_error", "error": "..."}
```

## SSE

### GET `/api/events`

Strumień `text/event-stream` publikuje:

- `project.model.changed` — po udanej komendzie; dane: `command`, `source`, `changed`, `fingerprint`, `contract_version`.
- `render.job.status` — przy zmianie statusu joba renderującego; dane obejmują `job_id`, `status`, `stage` i dostępne bezpieczne pola artefaktu.

SSE używa monotonicznych `id:` i obsługuje nagłówek `Last-Event-ID`. Domyślny stream jest długowieczny i wysyła komentarz keepalive. Parametry `limit` i `timeout` istnieją jako deterministyczny tryb testowy/diagnostyczny.

## Stan sesji

`ProjectCommandGateway` chroni snapshot przez `RLock`. Walidacja następuje przed zmianą sesji. Po sukcesie snapshot jest zastępowany wartością zwróconą przez headless dispatcher R7.2.

## Zależności

Gateway nie implementuje reguł domenowych. Przepływ:

`HTTP -> ProjectCommandGateway -> SharedCoreAPI.dispatch_command -> ProjectCommandDispatcher -> domena`

Import `caselab_web_server` w trybie headless nie ładuje `tkinter` ani `caselab_ui`.
