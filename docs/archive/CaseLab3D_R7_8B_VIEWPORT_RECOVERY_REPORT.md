# CaseLab 3D Z160 — R7.8b Viewport Recovery

## Zakres

R7.8b jest punktową poprawką po R7.8a. Nie zmienia geometrii obudowy, OpenSCAD, FAST mesh buildera, eksportu STL ani logiki projektu.

Naprawa obejmuje dwa niezależne problemy warstwy Mini3D:

1. opóźnione zmniejszenie natywnego HWND WebView2/Edge po poprawnym starcie przy skalowaniu Windows 150%,
2. możliwość pozostania kamery WebGL dopasowanej do przejściowego rozmiaru viewportu podczas startu/reparentingu, co może pozostawić model poza użytecznym kadrem również w osobnym oknie.

## Przyczyna 1 — ponowne skalowanie DPI przy watchdog re-embed

R7.8a poprawnie przechwytuje stosunek DPI przed `SetParent()`. Watchdog Mini3D może jednak później wywołać `_embed()` ponownie dla tego samego HWND. Po wcześniejszym `SetParent()` Windows może raportować childowi DPI hosta, więc ponowne obliczenie relacji DPI może zmienić zapisane `1.50` na `1.00`.

Efekt przy 150%:

- początek: host 640×480 -> child 960×720,
- watchdog re-embed: skala zostaje ponownie odczytana jako 1.00,
- child wraca do 640×480 fizycznych pikseli,
- wizualnie zajmuje około 2/3 szerokości i wysokości hosta.

### Poprawka

`caselab_ui/embedded_webview2.py` sprawdza teraz rodzica HWND przed przechwyceniem skali DPI:

- pierwszy embed / nowe HWND -> skala DPI jest pobierana,
- re-embed tego samego HWND już osadzonego w hoście Tk -> zapamiętana skala jest zachowana.

## Przyczyna 2 — kamera po zmianie realnego viewportu

`ResizeObserver` z R7.8 aktualizował canvas, `gl.viewport()` i aspect ratio, ale nie korygował kamery po pierwszym `fit()`. Jeżeli pierwszy `fit()` został wykonany dla przejściowego rozmiaru okna (np. 1×500 podczas startu Edge/reparentingu), późniejszy realny viewport mógł mieć prawidłowy rozmiar, ale kamera nadal używała odległości/pan wyliczonych z wcześniejszego układu.

### Poprawka

`web/live_viewer.js`:

- zapamiętuje CSS width/height użyte przy `fit()`,
- przy pierwszej rzeczywistej zmianie viewportu większej niż 1 px wykonuje dokładnie jeden automatyczny refit,
- kolejne resize wykonują zwykły resize + draw, bez ciągłego przestawiania kamery użytkownika.

Zmiana dotyczy wspólnego `CaseLabLiveViewer`, więc obejmuje zarówno Mini3D osadzone, jak i `Osobne okno`.

## Cache busting

Ponieważ zmienił się `live_viewer.js`, oba punkty wejścia otrzymały `live_viewer.js?v=R7.8b`:

- `web/desktop_viewer.html`,
- `web/index.html`.

Zapobiega to uruchomieniu starego JS z cache Edge.

## Pliki produkcyjne zmienione względem R7.8a

- `caselab_ui/embedded_webview2.py`
- `web/live_viewer.js`
- `web/desktop_viewer.html`
- `web/index.html`

Test regresyjny:

- `tools/test_r7_8b_viewport_recovery.py`

## TDD

Test R7.8b został uruchomiony przed poprawką i był RED dla:

- ponownego `_refresh_native_embed_scale()` przy re-embedzie istniejącego child HWND,
- braku jednorazowego refitu po pierwszej realnej zmianie viewportu,
- starego cache-bustera `R7.8` po zmianie `live_viewer.js`.

Po minimalnych zmianach test jest 4/4 GREEN.

## Weryfikacja

- R1–R4: 100/100 GREEN
- R5–R6: 22/22 GREEN
- R7: 57/57 GREEN (w tym R7.8b 4/4)
- razem R1–R7: 179/179 GREEN
- master guardrail R6: 5/5 GREEN
- Python `py_compile`: 325/325
- JavaScript `node --check`: 10/10
- `tools/release_smoke_test.py`: PASS

## Ograniczenie walidacji

Automatyczne testy potwierdzają kontrakty DPI/re-embed, lifecycle viewportu, składnię i regresje architektoniczne. Środowisko budowy nie emuluje natywnego Windows WebView2/Edge z monitorem 2560×1600 @ 150%, dlatego końcowe potwierdzenie objawu wizualnego wymaga testu na docelowym Windows: Mini3D osadzone oraz `Osobne okno`.
