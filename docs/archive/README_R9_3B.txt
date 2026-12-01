R9.3B — TFT PARAMETRIC COHERENCE

Baza: R9_3A7_MINI3D_CENTERED

Cel:
Domknięcie zasady „TFT = jeden zespół mechaniczny” również dla ręcznej edycji
pól formularza i zmiany presetu, nie tylko dla drag/nudge w podglądzie 2D.

Zmiany:
1. Ręczna zmiana głównego X/Y TFT:
   - przesuwa ramkę/kieszeń modułu,
   - przesuwa słupki/punkty mocowania,
   - przesuwa opcjonalną ramkę górną,
   - dla ruchomego TFT przesuwa także kieszeń odbiorczą pozycji 0°,
   - zachowuje dotychczasowe wzajemne offsety elementów.

2. Ręczna zmiana W/H okna lub kieszeni oraz wybór presetu:
   - dla ruchomego TFT automatycznie dopasowuje W/H kieszeni pozycji 0°,
   - zachowuje istniejący zapas mechaniczny receiver - module,
   - wymusza minimum 0.4 mm luzu na stronę + dwie ścianki kuwety,
   - respektuje bezpieczny obszar LID.

3. WYŚRODKUJ TFT W LID:
   - centruje teraz również ruchomą kieszeń pozycji 0°,
   - nie pozostawia odbiornika w poprzednim miejscu.

4. UI:
   - opis sekcji TFT informuje, że X/Y przesuwa cały zespół,
   - dla ruchomego TFT zmiana W/H dopasowuje także kieszeń 0°.

5. Paczka:
   - output_dir w caselab3d_config.json jest przenośny: "output".

Nie zmieniono:
- caselab_geometry,
- reference_geometry,
- generatorów exact SCAD/STL,
- formatu projektu.

Walidacja:
- test_r9_3b_tft_parametric_coherence.py: 5/5 PASS
- pełny zestaw Python R9 pod Xvfb: 166 PASS + 7 subtestów
- py_compile: 403/403 PASS
- release_smoke_test.py: PASS
- R9.3A7 Mini3D centering JS: PASS
- node --check web/live_viewer.js: PASS
- Z150 primary TFT move: PASS
- Z160 single TFT split cutouts: PASS
- Z160 split preview: PASS
- Z160 exact split STL: PASS
- caselab_geometry i reference_geometry: źródła identyczne z R9_3A7
