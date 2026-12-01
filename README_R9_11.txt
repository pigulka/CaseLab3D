CaseLab 3D — R9.11 (etap 3 planu naprawczego)
Baza: R9.10 AUDIT FIXES (R9.9.3B + etapy 0–2)
Data: 2026-11-13

Geometria NIE została zmieniona: SCAD dla 9 przypadków, które generowały
się w R9.9.3B (szablony 07, 08 i TEST3 × body/lid/assembly), jest identyczny
bajt w bajt (po normalizacji bezwzględnej ścieżki instalacji).

------------------------------------------------------------------
R9.11A — M4: niepełne projekty w API WWW
------------------------------------------------------------------
Problem: generator prostokątny indeksuje parametry bez wartości domyślnych.
Szablony 01–06 nie mają m.in. shell_split_z i shell_upper_top_th, więc
eksport SCAD/STL tych szablonów w wersji WWW (i /api/default-project przez
API) kończył się KeyError — 18 z 27 sprawdzonych przypadków.

Naprawa: serwer uzupełnia WYŁĄCZNIE klucz, którego brak przerwał generację
(pętla w generate_full_scad), w kolejności:
  1. flagi modułów opcjonalnych = wyłączone (PCB, LiPo, TFT nigdy nie są
     włączane przez uzupełnianie),
  2. wartość pola formularza WWW (to samo, co dostałby projekt z przeglądarki),
  3. wartość świeżego projektu desktopu
     (caselab_core/data/desktop_construction_defaults.json, 432 parametry).
Pełne projekty z UI/desktopu nigdy nie wchodzą do tej pętli, a generator
okrągły (szablony 07, 08) zachowuje własną wysokość podziału.
Wynik: 27/27 przypadków generuje SCAD.
Po zmianie domyślnych wartości desktopu:
  python -m caselab_tools.export_desktop_defaults            (zapis; wymaga Tk)
  python -m caselab_tools.export_desktop_defaults --check

------------------------------------------------------------------
R9.11B — M5: eksport pakietu pod blokadą „jeden render naraz”
------------------------------------------------------------------
/api/export/complete-stl, /png-viewset i /package zajmują ten sam slot co
render STL. Drugi eksport lub render w trakcie pakietu dostaje 409; błąd
eksportu zwalnia slot. Postęp nie miesza się z renderem w UI.
Przy okazji: testy nie zmieniają już dostarczanych plików web/runtime/*.json
(CASELAB_WEB_RUNTIME_DIR jest honorowany także przez runtime_paths i
desktop_web_viewer, a tools/conftest.py ustawia katalog tymczasowy).

------------------------------------------------------------------
R9.11C — koniec ukrytego wstrzykiwania globali
------------------------------------------------------------------
Przyczyna większości błędów z audytu: 15 modułów caselab_runtime kopiowało
całą przestrzeń nazw caselab_app.application do własnych globals() w chwili
tworzenia kontrolera (część z cichymi wartościami zastępczymi, np. etykieta
„FIX278W1400” albo technical_log, który nic nie robił).

Teraz (caselab_runtime/app_port.py):
  - moduł jawnie deklaruje potrzebne symbole aplikacji:
        parse_float, PROJECTS_DIR = app_symbols(__name__, "parse_float", "PROJECTS_DIR")
  - aplikacja rejestruje swoją przestrzeń nazw raz przy starcie; brakujący
    symbol zatrzymuje start z komunikatem (AppPortError), zamiast ujawnić się
    później jako NameError połknięty przez except,
  - klasy z caselab_core / caselab_geometry są zwykłymi importami,
    Tk i caselab_ui idą przez istniejący ui_bridge (granice warstw R6 zachowane).
Ruff F821 (niezdefiniowana nazwa): 345 -> 0.
Strażnik tools/test_r9_11c_app_port.py sprawdza to bez ruffa (symtable).

------------------------------------------------------------------
R9.11D — L1 + widoczność pomijanych wyjątków
------------------------------------------------------------------
L1: Kontrola złożenia sprawdza zatrzaski wspornikowe tymi samymi wzorami co
generator (caselab_geometry.cantilever_snap_planner):
  - luz kieszeni haka (zalecany start 0,20–0,30 mm),
  - hak przycięty przez zbyt cienką ścianę (zadane vs możliwe zaczepienie),
  - szacowane odkształcenie języczka eps = 1,5·t·y/L² (UWAGA powyżej ~3 %),
  - pozycje LEFT/RIGHT pominięte przez kolizję z otworem/elementem,
  - brak pióra/rowka (zatrzaski nie zostaną wygenerowane) i brak aktywnych pozycji.
Wcześniej przy włączonym wsporniku walidator oceniał zatrzaski kulkowe,
których generator wtedy nie tworzy.

1878 bloków „except Exception: pass” w 127 plikach zapisuje teraz wyjątek
(z tracebackiem) na poziomie DEBUG do loggera caselab.swallowed.<moduł>.
Zwykły start: bez zmian i bez zapisu. URUCHOM_CASELAB_DIAGNOSTYKA.bat
(CASELAB_DIAGNOSTIC=1) zapisuje je do:
  CaseLab3D_POMINIETE_WYJATKI.log       (desktop)
  CaseLab3D_WEB_POMINIETE_WYJATKI.log   (serwer WWW)

Pierwszy przebieg diagnostyczny (start + 6 s pracy, Linux/Xvfb) pokazał
7 pominiętych wyjątków. Do sprawdzenia w kolejnym etapie:
  - project_templates_history.py:319 — read_params() przy starcie rzuca
    KeyError 'round_d' (pole okrągłej obudowy jeszcze nie istnieje), więc
    wczesne rozwiązanie więzów projektu jest pomijane,
  - smart_tooltips.py:1125/1256 — attach_field_tooltip dostaje StringVar
    i Path zamiast widżetu; dwie podpowiedzi się nie wyświetlają.
Pozostałe (hardware_tabs:7817 indeks None, preview_state_refresh:493 brak
zmiennej ramki) to nieszkodliwe przypadki brzegowe.

------------------------------------------------------------------
Testy i bramka
------------------------------------------------------------------
Nowe testy: test_r9_11a_api_defaults (9), test_r9_11b_export_lock (4),
test_r9_11c_app_port (7), test_r9_11d_cantilever_validation (8),
test_r9_11d_swallowed_exceptions (5).
Testy zamrożenia R9.7G (pasek Opcje) korzysta z manifestu R9.10, jak R9.7A/B.
Manifest produkcji: verification/R9_10_PRODUCTION_BASELINE.json (331 plików).

Wynik (Python 3.12, Xvfb):
  pytest:                     702 passed, 0 failed  (R9.10: 669)
  release_smoke_test.py:      PASS
  skrypty Z131–Z160:          PASS (Z160 exact render: SKIP, brak OpenSCAD)
  compileall Python 3.11:     PASS
  parytet SCAD z R9.9.3B:     9/9 identyczne, 18 wcześniej padających działa
  testy nie modyfikują plików programu (porównanie katalogu przed/po)

Nie testowano na Windows ani renderu STL — proszę o ręczny test:
start desktopu, start przez URUCHOM_CASELAB_DIAGNOSTYKA.bat (sprawdź plik
CaseLab3D_POMINIETE_WYJATKI.log), Mini3D + strzałki, eksport STL i pakietu
w WWW, szablony 01–06 w WWW, Kontrola złożenia z włączonym wspornikiem.
