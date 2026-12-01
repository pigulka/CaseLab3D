# CaseLab 3D Z160 — R7.8a Native HiDPI Embed Fix

## Cel
R7.8 naprawił responsywny viewport WebGL wewnątrz strony, ale nie zmieniał rozmiaru natywnego HWND Edge/Chromium osadzonego w hostcie Tk. Przy Windows 150% host mógł raportować logiczne 640×480, podczas gdy Chromium wymagało 960×720. Efektem był viewer zajmujący około 2/3 szerokości i wysokości panelu.

## Zmiana produkcyjna
Zmodyfikowany został wyłącznie `caselab_ui/embedded_webview2.py`.

R7.8a:
- odczytuje DPI hosta Tk i natywnego okna Chromium przed `SetParent()`,
- wylicza relację `target_dpi / host_dpi`,
- przelicza `GetClientRect(host)` do przestrzeni pikseli oczekiwanej przez Chromium,
- zachowuje skalę `1.0`, gdy oba HWND są już w tym samym DPI (brak podwójnego skalowania),
- wykorzystuje ten sam fizyczny rozmiar dla początkowego `SetWindowPos`, późniejszego `MoveWindow` i repaintu.

Przykłady kontraktu:
- 96 → 96 DPI = 1.00
- 96 → 120 DPI = 1.25
- 96 → 144 DPI = 1.50
- 96 → 192 DPI = 2.00
- 144 → 144 DPI = 1.00

## Safety-Net
Dodano `tools/test_r7_8a_native_hidpi_embed.py`.

Test zabezpiecza:
1. mapowanie typowych poziomów skalowania Windows,
2. brak podwójnego skalowania dla procesu/per-monitor-aware,
3. konwersję 640×480 → 960×720 przy skali 1.5,
4. zachowanie 640×480 przy skali 1.0,
5. pobranie relacji DPI przed cross-process `SetParent()`.

## Zakres zmian
Nie zmieniono geometrii ani generatorów SCAD. Katalogi `caselab_core`, `caselab_geometry` i `reference_geometry` są bitowo identyczne z bazą R7.8.

## Weryfikacja
- R1–R4: 100/100 GREEN
- R5–R6: 22/22 GREEN
- R7: 53/53 GREEN
- Łącznie: 175/175 GREEN
- Master guardrail: 5/5 GREEN (zawarty w wyniku R5–R6)
- `py_compile`: 324/324
- `node --check`: 10/10
- `release_smoke_test.py`: PASS
- cache/pyc w paczce: 0
