CaseLab 3D — R9.10 AUDIT FIXES (etapy 0–2 planu naprawczego)
Baza: CaseLab3D_R9_9_3B_BALANCED_300_FULL.zip
Data: 2026-11-13

Geometria SCAD/STL NIE została zmieniona: SCAD wygenerowany dla
verification/TEST3_Z115_VARIANT_BASE (body, lid, assembly) oraz szablonów
07 i 08 jest identyczny bajt w bajt z R9.9.3B (poza bezwzględną ścieżką
importu STL, która zależy od katalogu instalacji).

------------------------------------------------------------------
R9.10A — bezpieczeństwo lokalnego serwera WWW (caselab_web_server.py)
------------------------------------------------------------------
S1  Path traversal: pliki statyczne, /runtime/ i /downloads/ są serwowane
    tylko z własnych katalogów (dekodowanie %XX, odrzucanie "..", liter
    dysku C:, ścieżek "\"). Wcześniej /../../plik zwracał dowolny plik z dysku.
S2  CSRF: POST musi mieć Content-Type application/json i — jeśli przeglądarka
    wysyła Origin — Origin http://127.0.0.1:<port> lub http://localhost:<port>.
    Inaczej 403/415.
S3  DNS rebinding: nagłówek Host musi być 127.0.0.1, localhost lub [::1]
    (z portem serwera). Inaczej 403.
F3  Nazwy z polskimi znakami i spacjami: serwer dekoduje adresy, a
    Content-Disposition zawiera filename*=UTF-8''. Projekty i pliki
    „Obudowa łódź” można teraz otworzyć i pobrać.

------------------------------------------------------------------
R9.10B — funkcje, które wcześniej po cichu nie działały
------------------------------------------------------------------
F1  Most strzałek Mini3D -> TFT: brakujący import SimpleNamespace
    (caselab_runtime/app_bootstrap_workspace.py).
F2  Pakiet kalibracyjny / płytka nakrętek HEX: cos(30) -> math.cos(math.radians(30))
    (wcześniej NameError, a po samym imporcie byłby błąd radianów).
M2  Raport korekt kalibracyjnych: brakujący import html.
M1  Odtwarzanie projektu TFT: wymuszenie trybu „ZLICOWANY Z LID — H8” dla
    projektów naprawionych migracją Z80 (wspólna funkcja
    project_needs_legacy_tft_flush_mode w project_parameters.py).
M3  Kreator 2.0: podsumowanie odświeża się po zmianie zamknięcia RIDGE i
    opcji silnika (refresh_summary -> update_summary).
F5  Stałe aplikacji (wersja, katalogi) czytane z caselab_app.application
    przez importlib.import_module zamiast z pakietu caselab_app
    (project_releases, project_center_constraints, technical_documentation,
    validation_parts/base, export_workspace_readiness).
F4  Zgodność z Pythonem 3.11: f-stringi w project_audit, project_center_constraints,
    project_releases. Launcher i serwer WWW sprawdzają wersję (min. 3.11)
    i pokazują czytelny komunikat.
L4  Usunięty martwy kod png_modes w print_package.py.

------------------------------------------------------------------
R9.10C — zielona bramka testów
------------------------------------------------------------------
- Nowe testy: tools/test_r9_10a_web_security.py (10),
  tools/test_r9_10b_runtime_fixes.py (10), tools/test_r9_10c_production_baseline.py (3).
  Każdy test R9.10A/B był czerwony na R9.9.3B.
- Nowy manifest produkcji: verification/R9_10_PRODUCTION_BASELINE.json
  (SHA-256 327 plików). Zastępuje nieaktualny łańcuch manifestów R9.7x,
  w którym 43 pliki zmieniły się w R9.8/R9.9 bez aktualizacji.
  Dane użytkownika (caselab3d_config.json, presets/user, projekty) nie są zamrażane.
  Po zaakceptowanej zmianie kodu:  python -m caselab_tools.production_baseline --write
  Kontrola:                        python -m caselab_tools.production_baseline --check
- Testy R1.2/R1.3 pilnują dolnej granicy liczby testów (>= 646) zamiast
  stałej liczby.
- Test paska Opcje uwzględnia szerokość czcionki systemu (Xvfb/Linux
  układa przyciski w 2 rzędach, Windows/Segoe UI w 1).
- Fixture make_app (test_z132) ma project_controller wymagany od R9.8C.

Wynik (Python 3.12, Xvfb):
  pytest:                 669 passed, 0 failed (R9.9.3B: 640 passed, 6 failed)
  release_smoke_test.py:  PASS
  skrypty Z131–Z160:      PASS (Z160 exact render: SKIP, brak OpenSCAD)
  compileall Python 3.11: PASS

Nie testowano na Windows (WebView2, pythonw, taskkill) ani renderu STL
przez OpenSCAD — proszę o ręczny test: start desktopu, Mini3D + strzałki,
eksport STL, Centrum projektu, Kreator 2.0, pakiet kalibracyjny.

------------------------------------------------------------------
Pozostaje (etap 3 planu)
------------------------------------------------------------------
- wstrzykiwanie globali z caselab_app.application do modułów runtime
  (346 nazw rozwiązywanych w czasie działania) -> jawne importy,
- except Exception: pass na ścieżkach użytkownika -> logowanie,
- M4: szablony i /api/default-project bez shell_split_z dają KeyError w
  POST /api/scad (UI WWW działa, bo dokłada pola formularza),
- M5: /api/export/* poza blokadą „jeden render naraz”,
- L1: walidacja zatrzasków wspornikowych (shell_cantilever_*),
- testy zapisujące do web/runtime, porządek raportów w katalogu głównym.
