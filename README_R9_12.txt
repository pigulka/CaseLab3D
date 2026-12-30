CaseLab 3D — R9.12 (poprawki z logu diagnostycznego Windows)
Baza: R9.11 STAGE3
Źródło: CaseLab3D_POMINIETE_WYJATKI.log z Windows (Python 3.14), 13.11.2026

Geometria SCAD/STL bez zmian (zmiany dotyczą wyłącznie UI i statusu).

1. OpenSCAD -> pasek statusu (openscad_runtime.py, export_context.py)
   Po wykryciu OpenSCAD program wołał nieistniejącą metodę update_top_status()
   zamiast update_top_status_bar(). Górny pasek nie pokazywał nowego stanu
   OpenSCAD (3 wystąpienia w logu).

2. Skrót projektu przed zbudowaniem formularza (app_status_search.py)
   Pasek statusu powstaje przed polami formularza i liczył skrót projektu
   przez read_params() -> KeyError 'round_d'. Teraz, dopóki formularz nie
   istnieje, skrót nie jest liczony (wynik był i tak pusty).

3. Ramka TFT (preview_state_refresh.py)
   .get() na nieistniejącej zmiennej lid_display_bezel_follow_window_var.

4. Dymki (smart_tooltips.py)
   Dymek „Krok snap” był podpinany pod StringVar, a „Folder wyjściowy” pod
   obiekt Path zamiast pod pola formularza — obu nie było widać. Teraz:
   top_snap_step_combo i output_dir_entry; podpinanie przyjmuje tylko widżety Tk.

5. Grupa otworu bez zaznaczenia (hardware_tabs.py)
   get_hole_group_id_for_index(None) zwraca "" bez wyjątku (5 wystąpień w logu).

Test: tools/test_r9_12_windows_diagnostic_log.py (3), w tym start aplikacji
z przechwyceniem loggera caselab.swallowed.

Wynik (Python 3.12, Xvfb): pytest 705 passed, 0 failed; release smoke PASS;
start w trybie diagnostycznym: 0 pominiętych wyjątków.

Do sprawdzenia u Ciebie: uruchom URUCHOM_CASELAB_DIAGNOSTYKA.bat, popracuj
chwilę (OpenSCAD, eksport, Mini3D) i przyślij nowy CaseLab3D_POMINIETE_WYJATKI.log
(stary można usunąć, plik jest dopisywany).

------------------------------------------------------------------
R9.12B — drugi log z Windows (18:30 / 18:37)
------------------------------------------------------------------
6. Tryb „2 połówki poziome” (shell_dimensions_sync.py)
   Po przełączeniu trybu kontroler wołał self.set_entry_value (metodę
   aplikacji) na sobie -> AttributeError połknięty po cichu. Wysokości dolnej
   i górnej połówki nie były ustawiane (suma ≠ wysokość obudowy).
   Także is_two_halves_mode() bez argumentu czytał tryb z kontrolera
   zamiast z aplikacji i zawsze zwracał False.

7. Opis podglądu (preview_state_refresh.py)
   Szerokość zawijania etykiety pod podglądem nigdy się nie dopasowywała
   (ten sam błąd: self zamiast self.app).

8. Dwa ostatnie moduły kopiujące całą przestrzeń nazw aplikacji
   (shell_dimensions_sync.py, app_ui_infrastructure.py) używają teraz
   app_port. To one nadpisywały logger modułu — dlatego w logu błąd był
   podpisany „caselab_app.application:170”.

Nowe strażniki (pytest):
- ControllerSelfAttributeTests — metoda kontrolera nie może czytać self.X,
  którego kontroler nie ma (wykrył 3 przypadki z punktów 6–7),
- test_r9_11c rozpoznaje też wariant globals()[name] = getattr(...).

Wynik: pytest 707 passed, 0 failed; release smoke PASS; start
diagnostyczny: 0 pominiętych wyjątków.

R9.12C - twardy crash Mini3D (Fatal Python error: PyEval_RestoreThread)
-----------------------------------------------------------------------
Objaw: konsola konczyla sie "Fatal Python error: PyEval_RestoreThread" w
embedded_webview2._embed, wywolanym z _health_check -> _recover_visual_surface.
Przyczyna: synchroniczne wywolania Win32 na oknie innego procesu (msedgewebview2)
- MoveWindow/SetWindowPos/ShowWindow/UpdateWindow/RedrawWindow(RDW_UPDATENOW) -
zwalniaja GIL i pompuja komunikaty; Tk odbiera komunikat, wola callback Pythona
i interpreter przerywa proces.
Naprawa: caselab_ui/embedded_webview2.py uzywa SetWindowPos z SWP_ASYNCWINDOWPOS
(_set_window_pos_async/_move_window_async) i ShowWindowAsync (_show_window_async);
RedrawWindow bez RDW_UPDATENOW, UpdateWindow usuniete.
Straznik: tools/test_r9_12_windows_diagnostic_log.py
(WebView2NoSynchronousCrossProcessCallsTests).
Dodatkowo URUCHOM_CASELAB_DIAGNOSTYKA.bat: EnableDelayedExpansion + !ERRORLEVEL!
(wczesniej zawsze raportowal kod 0).

R9.12D - petla restartow Mini3D (falszywy "pusty compositor")
-------------------------------------------------------------
Test na Windows po R9.12C: brak crasha, ale mini3d_watchdog.log pokazywal co ~22 s
visual_blank -> soft_repaint -> reembed -> reload -> restart przy poprawnie
narysowanej scenie (white=0.915 q=9 span=94). Heurystyka uznawala >=90% bieli
za pusta powierzchnie, a oddalony model na bialym tle zajmuje <10% siatki probek.
Naprawa: classify_visual_samples() - przewaga bieli/czerni oznacza pusty obraz
tylko gdy probki NIE maja tresci (q<=3 albo rozpietosc luminancji <40);
jednolita plama (q<=2, span<=10) nadal jest pusta.
Straznik: Mini3DBlankClassifierTests w tools/test_r9_12_windows_diagnostic_log.py.

R9.12D (cd.) - log pominietych wyjatkow z testu 19:26-19:27
-----------------------------------------------------------
- app_status_search.py: wolano nieistniejace self.log_message -> self.write_log
  (komunikaty wyszukiwarki ustawien nie trafialy do logu).
- app_ui_infrastructure._impl__widget_search_text: cget("text"/"textvariable")
  tylko dla widgetow majacych te opcje (bylo ~700 wpisow TclError na sesje).
- new_case_wizard_v2.py: pogrubienie karty startowej przez styl
  CaseLabWizardCard[Active].TRadiobutton (ttk.Radiobutton nie ma -font).
Straznik: SwallowedNoiseRegressionTests.
Test na Windows (R9.12C+D): brak crasha Mini3D, brak falszywych restartow,
2 polowki poziome 22.8+9.2=32 i synchronizacja 20->12, eksport STL (2.4 MB, 83 s) OK.

R9.12E - pasek tytulu Chromium nad Mini3D po ponownym osadzeniu
---------------------------------------------------------------
Regresja R9.12C: ruchy okna sa asynchroniczne, wiec resize() wolany zaraz po
_embed() mierzyl marginesy Chromium na starej geometrii (pomiar pusty -> 0,0,0,0)
i zapamietywal je jako ustalone. Pasek "Mini3D sw=... dpr=..." zostawal widoczny
do najblizszej zmiany rozmiaru panelu.
Naprawa: _schedule_inset_settle() ponawia pomiar (resize(force=True)) po
150 i 600 ms po kazdym osadzeniu
(_adopt_or_embed i etap reembed watchdoga).
Straznik: tools/test_r9_mini3d_content_bounds.py.

PACZKA R9.12 (CaseLab3D_R9_12.zip)
----------------------------------
- 380 raportow etapow (R1_* ... R9_9_*, CaseLab3D_R7_8*, README_R9_0..9, README_Z15x,
  caselab3d_config.R1_3_BACKUP.json) przeniesione do docs/archive/.
  W katalogu glownym zostaja: program, skrypty .bat, konfiguracja, README_R9_10/11/12.
- TEST_R1_*_FINAL.bat zostaja w katalogu glownym (sa w zamrozonym manifescie produkcji).
- Testy odwoluja sie do archiwum: test_r6_4_performance_freeze, test_r9_7b_final_release_audit.
- Dane uzytkownika przeniesione z CaseLab3D_R9_11_STAGE3: caselab3d_config*.json
  (sciezki przestawione na CaseLab3D_R9_12), OpenSCAD/openscad_config*.json, projekty/,
  presets/PRESETY_ODRZUCONE.txt, output/ (STL/SCAD/raporty).
- Bez __pycache__, web/runtime i logow (powstaja przy starcie).
- presets/PRESETY_ODRZUCONE.txt wylaczony z manifestu produkcji (program nadpisuje go
  przy kazdym starcie, wiec --check na Windows zawsze zglaszal zmiane).
Bramka: pytest 720/0, release_smoke_test Z160 OK, production_baseline --check ZGODNE.

R9.12F - przycisk "Wykonaj obudowe" w Kreatorze 2.0
---------------------------------------------------
Nowy przycisk obok "Utworz projekt": tworzy projekt z ustawien kreatora (ta sama
walidacja, transakcja i odswiezenie Mini3D) i zaraz potem uruchamia eksport STL
przez OpenSCAD - te sama komende co Eksport -> Generuj STL. Gdy utworzenie
projektu sie nie uda albo zostanie przerwane, eksport nie startuje.
Test: tools/test_r9_12f_wizard_build_button.py.

R9.12G - dolne przyciski Kreatora 2.0 pod paskiem zadan
-------------------------------------------------------
Po maksymalizacji (state zoomed) okno kreatora zajmowalo cala wysokosc ekranu,
a pasek przyciskow (Przelicz / Utworz projekt / Wykonaj obudowe / Anuluj)
lezal pod paskiem zadan Windows. Teraz 150 ms po maksymalizacji kreator
sprawdza obszar roboczy (SPI_GETWORKAREA) i jesli wystaje, ustawia sie
dokladnie w nim; minsize nie wymusza okna wyzszego niz obszar roboczy.
Pomocnicze funkcje: caselab_ui/window_geometry.py (windows_work_area,
window_overflows_work_area, fit_geometry_to_work_area).

R9.12H - cichy zimny start Mini3D
---------------------------------
Pierwszy health-check po uruchomieniu (okno Mini3D jeszcze nie istnieje, pid=0)
zapisywal "hwnd_lost | old_hwnd=0 process_alive=0" do web/runtime/mini3d_watchdog.log
i pokazywal "utracono okno WebGL", a 2 s pozniej "reattach old_hwnd=0".
Teraz zimny start (zadne okno nie bylo jeszcze osadzone w tej sesji) nie trafia
do logu ani paska statusu. Realna utrata okna po osadzeniu i restart po czasie
oczekiwania nadal sa logowane.
Test: Mini3DColdStartQuietTests (tools/test_r9_12_windows_diagnostic_log.py).
Dodatkowo: tools/_pytest_server_helpers.start_server_thread robi gc.collect()
w watku glownym (niestabilny test_z137 - Variable.__del__ w watku serwera).

R9.12I - podzial hardware_tabs.py (10 002 -> 2 744 linii)
---------------------------------------------------------
Funkcje przeniesione bez zmian logiki do caselab_ui/tabs/hardware/:
  pcb_image.py        obraz PCB jako podklad (kalibracja, cache, mozaika Tk)
  surface_themes.py   zestawy tematyczne, tapety, nity, pancerz, panele, motywy, uchylny TFT
  child_windows.py    geometria okien podrzednych i edytora presetow
  compound_groups.py  grupy, zawijanie na narozniku, dopasowanie do obrysu, transformacje
  module_editors.py   wentylator, mocowania PCB, przelaczniki, swiatlowody
  _common.py          wspolne importy i symbole domenowe (kopia naglowka)
W hardware_tabs.py zostaly: budowa zakladek, biblioteka presetow, dodawanie presetow.
Zgodnosc: hardware_tabs re-eksportuje przeniesione funkcje (stare importy dzialaja);
install_hardware_tab_methods instaluje metody z czesci (196, tyle co przed podzialem);
configure_hardware_tab_dependencies ustawia zaleznosci takze w modulach czesci.
Testy straznicze r4_2/r4_3 skanuja teraz caly pakiet; nowy test
tools/test_r9_12i_hardware_split.py (brak duplikatow, komplet metod, konfiguracja).

R9.12J - wnioski z testu na Windows po podziale (21.11, 13:16-13:19)
--------------------------------------------------------------------
Sprawdzone na zywo: motyw AUDIO TOWER zastosuj/usun (surface_themes), Kreator ->
"Wykonaj obudowe" -> STL w CaseLab3D_R9_12\output (908 kB, 13 s).
- surface_themes: po zmianie motywu / pancerza / paneli kod wolal nieistniejace
  schedule_desktop_web_refresh / refresh_desktop_web_viewer (4 wpisy w logu
  pominietych wyjatkow na kazde zastosowanie). Teraz schedule_desktop_web_sync(120).
- embedded_webview2: watchdog w trakcie startu (serwer jeszcze nie gotowy, brak
  procesu Chromium) po 0,8 s restartowal viewer i przerywal wlasny start
  (2x "restart | utracono natywne okno" + "timeout odzyskiwania"). Teraz czeka
  do STARTUP_LAUNCH_GRACE_S = 30 s; reczny "Uruchom" dziala zawsze.
Testy: Mini3DStartupLaunchGraceTests, test_theme_changes_refresh_mini3d_through_existing_sync.

R9.13 - poprawki z audytu 30.12.2026 (C, A, D)
   C: web/app.js textWallLabel() escapuje nieznana nazwe sciany tekstu;
      spreparowany text_items[].wall nie wykona juz kodu JS w edytorze
      tekstow (web lokalny i wersja online). Dodatkowo escapowany
      identyfikator migawki w liscie migawek.
   A: metoda enclosure_selector_from_theme wolala sama siebie
      (RecursionError polykany w holes_tab). Szybki wybor PRESET / MOTYW /
      STYL pokazuje teraz motyw projektu zamiast pierwszego presetu.
   D: tooltips.py bez zdublowanych kluczy; "srodek" opisuje oba przyciski
      (widok LID od srodka i centrowanie elementu), pozostaja pelne opisy
      FIX242E dla sp/in/fr/bk/l/r/lid.
   Test: tools/test_r9_13_audit_fixes.py (5). Geometria SCAD bez zmian.

R9.14 - walidacja parametrow liczbowych i CSP (audyt B, I)
   B: caselab_geometry/parameter_contract.py sprawdza wszystkie pola liczbowe
      (klucze z domyslnych desktop + WWW) przed generatorem SCAD: tekst, ktory
      nie jest liczba, konczy sie bledem z nazwa pola zamiast trafic do SCAD
      (wczesniej 203 z 316 pol wstawialo tekst doslownie). Przecinek dziesietny
      "12,5" jest zamieniany na 12.5. Poprawne projekty daja SCAD bajt w bajt
      taki sam jak w R9.13 (sprawdzone na 8 szablonach + przykladzie).
   I: wersja online ma Content-Security-Policy (bez skryptow inline i obcych
      hostow); blad Pythona w silniku online pokazuje sie jednym zdaniem.
   Test: tools/test_r9_14_numeric_parameters.py (10).

R9.15 - spojnosc bryl BODY (audyt G1-G3)
   Render STL pokazal osobne bryly w BODY. Teraz kazda czesc BODY jest jedna
   bryla (sprawdzone renderem OpenSCAD: 8 szablonow, przyklad, domyslny):
   G1: slupki (prostokatne i okragle) maja stopke 0.1 mm wtopiona w dno;
       wczesniej staly na dnie tylko plaszczyzna. Wymiary slupkow bez zmian.
   G2: uchwyt krawedzi PCB (pcb_edge_holder) nad dnem dostaje scianke-podpore
       do dna; wczesniej wisial w powietrzu (szablon 01).
   G3: membrana technologiczna klapki LiPo zachodzi 0.05 mm na scianki gniazda;
       wczesniej lezala w gniezdzie z luzem 0.125 mm jako osobna bryla.
   Swiadomie zmieniona geometria: zaktualizowane sumy SHA256 w testach R3
   (archiwalne raporty w docs/archive bez zmian).
   H (Manifold w wersji online) - nie zrobione: wymaga innego buildu
   OpenSCAD-WASM; zostaje CGAL.
   Test: tools/test_r9_15_solid_connectivity.py (4 + render przy OpenSCAD w PATH).

R9.16 - porzadki w kodzie (audyt E, F)
   E: usunieto martwe wczesniejsze wersje lid_inside_edge_note
      i draw_lid_inside_dimensions (single_projection_renderer.py).
   F: ruff: usunieto 444 nieuzywane importy (F401) poza modulami uzywanymi
      jako przestrzenie nazw (caselab_app/*, __init__.py, _common.py, base.py,
      zrodla "import *", moduly z globals()[...] i reeksportami), 8 f-stringow
      bez pol (F541), 2 zdublowane importy, lokalny "import math",
      zdublowane klucze w default_values.py (7) i tilting_display_assembly.py (1).
      Zostaje 247 F401 w modulach-przestrzeniach nazw (celowe) i 62 F841
      (nieuzywane zmienne) - do recznego przegladu, czesc moze oznaczac
      niedokonczone kontrole (np. project_audit.py: pcb_bottom_above_floor).
   SCAD wszystkich szablonow i przykladu bajt w bajt bez zmian.
