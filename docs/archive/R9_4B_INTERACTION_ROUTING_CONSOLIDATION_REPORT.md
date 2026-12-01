# CaseLab 3D — R9.4B Interaction Routing Consolidation

## Status
PASS

## Cel
Utrwalić działającą naprawę R9.3D14/R9.4A i usunąć eksperymentalne, równoległe drogi obsługi strzałek bez zmiany zachowania użytkowego.

## Zmiany produkcyjne
1. Usunięto martwy eksperymentalny router D6/D7 oparty o Win32 `GetAsyncKeyState`.
2. Usunięto nieużywany helper wymuszania fokusu `focus_force()/SetFocus` dla TFT.
3. Usunięto deduplikator zdarzeń wymagany wyłącznie przez równoległy polling D6/D7.
4. Usunięto redundantne bezpośrednie bindy strzałek na `preview_canvas`.
5. Sketch używa priority-routera Tk; globalny `bind_all` pozostaje kompatybilnym fallbackiem dla późno tworzonych kontrolek.
6. Osadzony Mini3D używa bezpiecznego lokalnego bridge `desktop_arrow_command.json` i przekazuje cztery strzałki do tej samej funkcji `move_selected_preview_element_by_arrow()`.
7. Capture DISPLAY pozostaje wyłącznie stanem celu edycji; nie manipuluje natywnym fokusem Windows.

## Kontrakt architektoniczny
- jeden wykonawca ruchu: `move_selected_preview_element_by_arrow()`;
- Sketch: `install_priority_arrow_key_router()` -> wykonawca ruchu;
- Mini3D: `install_mini3d_arrow_key_bridge()` -> wykonawca ruchu;
- brak globalnych hooków Windows;
- brak `GetAsyncKeyState`;
- brak `SetFocus`/`focus_force` w kontrolerze interakcji TFT;
- delegaty DISPLAY z D14 pozostają obowiązkowym kontraktem `CaseLabApp -> PreviewSelectionEditController`.

## Walidacja
- R9: `221 passed, 7 subtests passed` pod Xvfb.
- Target routing/D14: `12/12 PASS`.
- R1 collection/environment: `8/8 PASS`.
- Kolekcja pytest: `542 tests collected`.
- `release_smoke_test.py`: PASS.
- `py_compile`: PASS dla 422 plików Python/PYW przed końcowym cleanupem cache.

## Izolacja geometrii
Źródła (bez `__pycache__`/`.pyc`) bitowo identyczne względem R9.4A:
- `caselab_geometry`: IDENTICAL
- `reference_geometry`: IDENTICAL
- `caselab_core`: IDENTICAL

Brak zmian w OpenSCAD/STL/kontrakcie geometrii.
