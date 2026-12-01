# CaseLab 3D — R5.3 Frontend State & Event Contract Alignment Report

## 1. Decyzja

**Krok:** R5.3 — Frontend State & Event Contract Alignment  
**Baseline wejściowy:** `CaseLab3D_Z160_R5_2_WEB_ROUTE_DECOUPLING.zip`  
**SHA256 baseline:** `7e7689cabab5dbdb199dcd6753265ebc96cdc5c3188a77260f19f3f87ab98791`

**DECISION: PASS.** Frontend `web/app.js` został przełączony na jednoznaczny model: DOM może przechowywać chwilowy draft potrzebny do płynnego podglądu, ale trwałe mutacje projektu przechodzą przez `/api/command`, a stan kanoniczny jest przyjmowany wyłącznie z `CommandResult.snapshot` zwróconego przez backend.

## 2. RED → GREEN

Dodano:

- `tools/test_r5_3_frontend_contract.py` — pięć kontraktów pytest,
- `tools/test_r5_3_frontend_contract.js` — test Node.js z mockowanym `fetch` i stanem render job.

Po korekcie helpera parsera testowego, jeszcze przed zmianą produkcji, stan naprowadzający był:

- **1/5 GREEN, 4/5 RED**, RC=1,
- zapis: `R5_3_RED.txt`.

RED wykrywał cztery brakujące gwarancje: brak jawnego authoritative snapshot boundary, komendy oparte na `project()` składającym lokalny draft, lokalny `inspectorCommit -> apply(p)` oraz brak wspólnego commitu zwykłych pól projektu przez `project.patch_params`.

Po refaktoryzacji:

- **5/5 GREEN, RC=0**,
- Node mock contract: **PASS, RC=0**,
- zapis: `R5_3_CONTRACT_GREEN.txt` oraz `R5_3_NODE_CONTRACT.txt`.

## 3. Nowy model stanu Frontend → Core

### 3.1. Rozdzielenie draftu i stanu kanonicznego

`project()` pozostaje funkcją składającą chwilowy stan formularza. Jest używana do szybkiego 2D/3D preview i do odczytu wartości aktualnie wpisywanych przez użytkownika.

Dodano `authoritativeProjectSnapshot()`, które zwraca kopię `loadedProject` — ostatniego snapshotu zaakceptowanego przez backend.

Każda komenda mutacyjna `/api/command` używa teraz:

`authoritativeProjectSnapshot() -> Command Gateway -> ProjectCommandDispatcher -> CommandResult.snapshot -> apply()`

Dzięki temu zmiana nie może zostać „przemycona” do bazowego snapshotu przed wykonaniem komendy. Jest to szczególnie ważne dla poprawnego `changed`, fingerprintu oraz historii undo/redo po stronie Shared Command API.

### 3.2. Zwykłe pola projektu

Pola należące do `ids` zachowują płynny podgląd na zdarzeniu `input`, ale trwały commit wykonywany jest dopiero na `change` przez:

`commitProjectField() -> sendProjectCommand('project.patch_params', {changes})`

Dla aliasów PCB utrzymywane są dotychczasowe pola `pcb_*` i `pcb_board_*`. Dla `tilting_display_enabled` utrzymywany jest również dotychczasowy `lid_mode`.

Jeżeli komenda zakończy się błędem, formularz jest przywracany z `authoritativeProjectSnapshot()` zamiast pozostawiać niezaakceptowany stan jako kanoniczny.

### 3.3. Inspector

`inspectorCommit()` nie wykonuje już lokalnego `apply(p)`.

Nowy przepływ:

1. pobranie kanonicznego snapshotu,
2. przygotowanie prywatnego `candidate`,
3. obliczenie `projectParamChanges(before, candidate)`,
4. wysłanie `project.patch_params`,
5. zastosowanie snapshotu zwróconego przez backend.

Kolekcje domenowe (`holes`, `texts`, `displays`, constraints) są wyłączone z `projectParamChanges`, ponieważ mają własne dedykowane komendy kontraktowe.

## 4. Kontrakt komend, presetów i błędów

Test Node z mockowanym `fetch` potwierdza:

- envelope `/api/command` zawiera `project`, `command`, `payload`, `source: 'web-ui'`,
- bazowy `project` jest snapshotem backendu, a nie lokalnym draftem DOM,
- odpowiedź jest stosowana przez `applyCommandSnapshot(result.snapshot)`,
- `preset.instantiate` przechodzi tym samym kontraktem i również przyjmuje snapshot backendu,
- HTTP 400 / validation error nie stosuje lokalnego ani wymyślonego snapshotu,
- funkcja `api()` zachowuje komunikat i `details` błędu typu zwracanego przez walidację `parameter_contract.py`.

Istniejący realny test HTTP R5.1 nadal potwierdza mapowanie błędu prawdziwego `caselab_geometry.parameter_contract.prepare_geometry_params()` na HTTP 400.

## 5. Eventy i eksport/render

Zachowano istniejące SSE:

- `project.model.changed`,
- `render.job.status`.

Test R5.3 potwierdza ich obecność w kontrakcie klienta. Polling dokładnego renderu pozostaje zgodny z backendem:

`POST /api/render/start -> GET /api/render/status/<job_id>`

Obsługiwane stany terminalne:

- `done` — frontend używa `filename/url` zwróconych przez backend,
- `error` — zgłaszany jest błąd backendu,
- `cancelled` — zadanie jest zamykane bez lokalnego wyniku.

Node mock potwierdza ścieżkę start → status → done oraz reset `activeRenderJob`.

## 6. Kompatybilność API

Backend R5.2 nie został zmieniony. `caselab_web_server.py`, `ProjectController`, `SharedCoreAPI` i struktury JSON HTTP są bitowo identyczne z baseline R5.2.

Zmiana produkcyjna R5.3 obejmuje dokładnie:

1. `web/app.js`.

**Production differential:** **1 changed / 0 added / 0 removed**.

Nie zmieniono endpointów, nazw komend, payloadów ani formatów odpowiedzi używanych przez frontend.

## 7. Safety-Net R5.3

Kolekcja kanoniczna po dodaniu pięciu testów R5.3: **291 testów**.

Pełne, rozłączne pokrycie:

| Segment | Wynik |
|---|---|
| R1–R4 | **157/157 GREEN + 33 subtests, RC=0** |
| R5–R7.7 | **80/80 GREEN + 127 subtests, RC=0** |
| post-R7.7 / Z | **54/54 GREEN + 26 subtests, RC=0** |
| **Łącznie** | **291/291 GREEN + 186 subtests** |

`pytest.ini` utrzymuje politykę `filterwarnings = error`; przebiegi zakończyły się bez warningów.

Pozostałe gate'y:

- R5.3 contract: **5/5 GREEN, RC=0**,
- R1 metatests + R5.3: **13/13 GREEN, RC=0**,
- targeted R5.3/R7/Z137 compatibility: **34/34 GREEN**,
- Master Architecture Guardrail: **5/5 GREEN, 0 violations, RC=0**,
- `py_compile`: **347/347 OK**,
- `node --check web/app.js`: **PASS, RC=0**,
- Node frontend mock contract: **PASS, RC=0**,
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**.

## 8. Integralność geometrii i SCAD

Względem R5.2:

- `caselab_geometry/*.py` + wszystkie sześć kontrolowanych `.scad`: **17/17 BIT-IDENTICAL**,
- dynamiczny SCAD dla 10 kanonicznych projektów: **10/10 BIT-IDENTICAL**.

Dla TEST3 porównanie wykonano w tej samej ścieżce pakietu, aby tekst absolutnego `import()` referencyjnego STL nie powodował fałszywej różnicy hashy.

Zapisy:

- `R5_3_GEOMETRY_SCAD_SOURCE_IDENTITY.txt`,
- `R5_3_GENERATED_SCAD_IDENTITY.txt`.

## 9. Zakres zmian testowych/infrastrukturalnych

Dodano:

- `tools/test_r5_3_frontend_contract.py`,
- `tools/test_r5_3_frontend_contract.js`.

Zaktualizowano wyłącznie liczniki/charakterystykę kolekcji:

- `tools/test_r1_2_collection_boundary.py`: 286 → 291,
- `tools/test_r1_3_environment_uniformity.py`: 286 → 291.

Pliki runtime zmieniane podczas testów zostały przywrócone z baseline R5.2 przed pakowaniem.

## 10. Wniosek

R5.3 usuwa ostatnią istotną niejednoznaczność po stronie klienta Web: rozróżnia lokalny draft potrzebny do interaktywnego preview od kanonicznego stanu projektu kontrolowanego przez backend. Trwałe zmiany parametrów, inspektora i presetów korzystają ze Shared Command API, a po sukcesie frontend przyjmuje stan zwrócony przez backend.

**Status R5.3: PASS.**
