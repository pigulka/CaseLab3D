# R9.5B — Cold Start Native Attach Barrier

## Cel
Usunąć błąd pierwszego uruchomienia po rozpakowaniu, w którym gotowe Mini3D (`gl=ready`, `scene=ready`, `frame>=1`) pozostawało jako osobne okno Chromium, a panel CaseLab przechodził w „odzyskiwanie WebGL”.

## Przyczyna
R9.5A prawidłowo czekało na gotową scenę, ale pierwszy błąd `SetParent` / `SetWindowPos` kończył startup natychmiast. Na zimnym starcie Windows/Chromium może udostępnić gotowy HWND chwilę wcześniej niż reparenting i `FRAMECHANGED` są stabilne.

## Zmiany produkcyjne
Zmodyfikowano tylko:
- `caselab_ui/embedded_webview2.py`
- `caselab_app/application.py`

### Native attach barrier
- `ATTACH_RETRY_MS = 90 ms`.
- Techniczne top-level okno Mini3D jest przed pełnym handshake parkowane poza ekranem (`-32000,-32000`) zamiast ukrywania przez `SW_HIDE`; WebGL/rAF pozostają aktywne.
- Po `scene=ready` gotowy HWND jest quarantined i zachowany jako `_pending_embed_hwnd`.
- Pierwszy transient błąd `SetParent` / `SetWindowPos` nie kończy startu.
- Kolejne próby używają tego samego HWND do istniejącego deadline'u.
- Po sukcesie stan retry/pending jest zerowany.
- Po finalnym timeoutcie ukryty/pending HWND i dedykowany proces są zamykane.

### Reveal barrier
- Główne UI nie jest ujawniane po sztywnych 7 s, jeżeli native viewer nadal legalnie próbuje się osadzić.
- Reveal czeka do `START_TIMEOUT_S + 0.75 s` albo kończy się wcześniej po jawnym `ready` / `failed`.
- Dzięki temu użytkownik nie powinien zobaczyć pośredniego stanu „odzyskiwanie WebGL” podczas poprawnego retry cold-startu.

## Testy R9.5B
Dodano 8 kontraktów obejmujących retry interval, parkowanie okna poza ekranem, quarantine przed SetParent, reuse tego samego HWND, brak immediate fail, diagnostykę prób, czyszczenie stanu oraz reveal barrier.

## Walidacja
- R9: **241 passed + 7 subtests passed**
- R9.5A + R9.5B target: **14/14 PASS**
- R1 collection/environment: **8/8 PASS**
- pytest collection: **562 tests collected**
- `release_smoke_test.py --pytest-gate`: **PASS**
- Python compile: **425/425 PASS**
- Node syntax (`live_viewer.js`, `viewport.js`, `webgl_context.js`): **PASS**
- `caselab_core`: **bit-identical** z R9.5A
- `caselab_geometry`: **bit-identical** z R9.5A
- `reference_geometry`: **bit-identical** z R9.5A
- Pełna suita 562 testów została uruchomiona; środowisko przerwało ją limitem czasu przy ~32% bez zgłoszonego błędu. Nie jest liczona jako pełny PASS.

## Ręczny test akceptacyjny Windows
Najważniejszy jest prawdziwy cold start:
1. zamknąć CaseLab i wszystkie jego okna Mini3D,
2. uruchomić R9.5B po raz pierwszy z nowego katalogu,
3. oczekiwane: brak osobnego technicznego okna Mini3D, splash pozostaje do gotowego embed, główne UI pojawia się już z Mini3D osadzonym,
4. `Złożenie -> Rozstrzelony -> BODY -> LID -> Wnętrze` ma działać od pierwszej zmiany.
