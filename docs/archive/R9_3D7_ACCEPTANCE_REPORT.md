# R9.3D7 — TFT Dual Key Route Fix

## Przyczyna
R9.3D6 ustawiał `_display_arrow_physical_router_installed=True`, a następnie
`move_selected_preview_element_by_arrow()` odrzucał zwykłe zdarzenia Tk dla
`kind == "display"`. Jeżeli polling `GetAsyncKeyState` nie dostarczył zdarzenia,
TFT nie reagował na strzałki również w Sketchu.

## Poprawka
- zwykła ścieżka Tk dla DISPLAY pozostaje aktywna,
- Win32 `GetAsyncKeyState` działa jako fallback, nie jako wyłączny router,
- istniejący deduplikator scala prawie jednoczesne dostarczenie Tk + Win32,
- fallback może odzyskać aktywny DISPLAY z `preview_selected_element`, gdy
  pomocniczy capture zniknie po redraw/przełączeniu zakładki,
- fallback nie reaktywuje TFT podczas realnej edycji Entry/Spinbox/Text/Combobox,
- diagnostyka startu i pierwszej fizycznej strzałki trafia także do
  technicznego `CaseLab3D_LOG.txt`.

## Walidacja
- R9.3D1/D2/D3/D6/D7 + TFT roundtrip: 23 PASS,
- Mini3D D5 keyboard-arm JS: PASS,
- R1 collection/environment contracts: 8 PASS,
- pełna kolekcja: 536 tests collected,
- py_compile zmienionych modułów: PASS.

## Pliki produkcyjne zmienione
- `caselab_ui/preview/interaction_controller.py`
- `caselab_runtime/app_bootstrap_workspace.py`

Geometria, OpenSCAD i eksport STL nie zostały zmienione.
