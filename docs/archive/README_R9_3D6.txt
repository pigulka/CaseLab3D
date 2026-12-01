CaseLab 3D — R9.3D6 TFT PHYSICAL ARROW BRIDGE
==============================================

Cel
---
Naprawa sterowania ruchomym TFT strzałkami w Desktop CaseLab 3D zarówno wtedy,
gdy fokus ma Sketch/Tkinter, jak i wtedy, gdy fokus znajduje się w osadzonym
Mini3D (Edge/WebView2).

Przyczyna
---------
Mini3D jest natywnym oknem Chromium/Edge osadzonym w aplikacji. WM_KEYDOWN może
pozostać po stronie tego HWND i nie wejść do kolejki Tkintera. Poprzednie próby
przerzucania fokusu nie gwarantowały dostarczenia klawisza.

Zmiana D6
---------
- Windows-only fallback używa GetAsyncKeyState dla Left/Right/Up/Down.
- Stan aktywnego CaseLab jest sprawdzany po GA_ROOT, nie po surowym winfo_id().
- Ruch trafia do istniejącego move_selected_preview_element_by_arrow(), więc
  zachowuje blokady, undo/redo, snap i granice ruchu.
- Dla aktywnego DISPLAY fizyczny router jest jedynym źródłem ruchu na Windows,
  co zapobiega podwójnemu krokowi, gdy Tk również odbierze WM_KEYDOWN.
- Jeśli fokus jest w Mini3D i nie ma jeszcze aktywnego celu, pierwsza strzałka
  uzbraja główny ruchomy TFT (tilting_display_flap).
- Nie wymuszamy już focus_force()/SetFocus między Tk i Edge.
- Polling: 20 ms; autorepeat po 0.34 s, dalej co 0.085 s.
- Modyfikatory przekazywane do istniejącego kontrolera:
    Ctrl + strzałka  = 0.1 mm
    Shift + strzałka = 10x bieżący krok
    strzałka         = krok snapu albo 1 mm

Diagnostyka
-----------
Po uruchomieniu na Windows log powinien zawierać:
  R9.3D6: fizyczny router strzałek TFT aktywny (Win32).
Po pierwszym skutecznie obsłużonym klawiszu:
  R9.3D6: fizyczna strzałka TFT wykryta: <kierunek>.

Zakres
------
Nie zmieniono geometrii, OpenSCAD, STL ani logiki blokady TFT.
