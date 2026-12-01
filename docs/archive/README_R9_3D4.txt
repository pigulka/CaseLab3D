R9.3D4 — MOVABLE TFT NATIVE KEYBOARD FOCUS FIX
===============================================

Objaw:
- ruchomy TFT przesuwa się myszą,
- blokada działa,
- strzałki pozostają martwe po drag.

Przyczyna:
- po zakończeniu drag aplikacja synchronizuje Mini3D po ok. 40 ms i desktop WebView po ok. 120 ms,
- osadzony Edge/WebView2 może po tej synchronizacji zachować natywny fokus HWND,
- focus_set() z D3 ustawiało tylko fokus Tk i pojedynczy callback po 180 ms nie gwarantował odbioru WM_KEYDOWN.

Naprawa:
- nowa _restore_display_arrow_focus() sprawdza aktywny capture i ten sam target,
- używa focus_set() + focus_force(), a na Windows dodatkowo user32.SetFocus(canvas.winfo_id()),
- odzyskanie fokusu wykonywane jest po idle oraz po 90/280/620 ms, czyli obejmuje cały cykl Mini3D/WebView,
- po zakończeniu drag display capture/focus jest odnawiany od nowa,
- po ruchu strzałką capture jest ponawiany, aby kolejna strzałka nie została zgubiona przez redraw.

Bez zmian geometrii, OpenSCAD i logiki blokady R9.3D2.
