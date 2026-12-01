R9.3D3 — MOVABLE TFT KEYBOARD ROUTE FIX
=======================================

Cel:
Naprawa sytuacji, w której ruchomy TFT po R9.3D2 przesuwał się myszą i poprawnie respektował blokadę,
ale nie reagował na klawisze strzałek.

Zmiany produkcyjne:
1. caselab_ui/preview_panel.py
   - bezpośrednie bindy Left/Right/Up/Down na głównym preview_canvas,
   - warianty Shift oraz Ctrl,
   - handler korzysta z istniejącego move_selected_preview_element_by_arrow(),
   - zwracane "break" zapobiega podwójnemu wykonaniu przez globalny bind_all.

2. caselab_ui/preview/interaction_controller.py
   - po aktywacji display targetu utrzymywany jest istniejący capture klawiatury,
   - po 180 ms wykonywana jest warunkowa próba przywrócenia fokusu Canvasowi,
     aby odświeżenie Mini3D/WebView2 nie odebrało sterowania strzałkami,
   - opóźniony fokus działa tylko, jeśli nadal aktywny jest ten sam display target;
     kliknięcie pola/formularza anuluje capture i fokus nie jest kradziony.

Test regresyjny:
- tools/test_r9_3d3_movable_tft_keyboard_route.py
- D1 + D2 + D3 oraz testy infrastruktury kolekcji/izolacji: 17/17 PASS
- pytest collection: 528 tests collected
- py_compile zmienionych plików: PASS
- Z151 keyboard nudge: PASS
- Z154 display selection sync: PASS
- Z144 display move: PASS
- Z147 clean display pick: PASS

Uwaga środowiskowa:
Pełna suita zawiera testy Tk wymagające aktywnego Windows/display. W środowisku headless takie testy nie mogą się uruchomić.
Nie jest to regresja R9.3D3.

Zakres:
Brak zmian geometrii, OpenSCAD, eksportu STL i logiki blokady R9.3D2.
