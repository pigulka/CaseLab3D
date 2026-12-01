CaseLab 3D — R9.2A MINI3D AUTO-REFRESH (R9.0-002)

Cel:
- Mini3D automatycznie reaguje na zwykłą zmianę pola, parametru lub pozycji,
- odświeżenie lekkiego WebGL nie zależy już od tego, czy techniczny Canvas 2D
  rzeczywiście wykona pełny redraw po debounce/cache,
- dokładny OpenSCAD nadal uruchamia się wyłącznie na jawne „Odśwież 3D”,
- podczas przeciągania pozostaje lekki kanał LIVE bez pełnych rebuildów.

Zmiana produkcyjna:
- caselab_runtime/preview_state_refresh.py
- schedule_preview_update() oprócz żądania 2D planuje teraz bezpośrednio:
  * lekki Mini3D canvas refresh,
  * lekki desktop WebGL sync z force=False.
- opóźnienia są krótkie i koaleskowane; kolejne zmiany zastępują poprzednie.

TDD:
- RED: 2/3 testy kontraktowe fail przed zmianą (brak bezpośredniego Mini3D sync),
- GREEN: 3/3 PASS po poprawce.

Bez zmian geometrii/SCAD/STL.
