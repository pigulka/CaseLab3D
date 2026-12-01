R9.3D5 — MINI3D TFT KEYBOARD ARM FIX

Zakres:
- naprawa sterowania strzałkami dla TFT przesuwanego bezpośrednio w Web/Mini3D,
- usunięcie błędnego wymagania document.activeElement === canvas,
- jawny stan keyboardArmed po kliknięciu TFT w 3D,
- rozbrojenie klawiatury po kliknięciu/fokusie w formularzu,
- ponowne focus() Canvasu po selectDisplayModule(),
- cache-bust display_move_ui.js?v=R9_3D5.

Sterowanie:
- strzałki: 0.5 mm,
- Shift + strzałki: 5 mm,
- blokada TFT nadal zatrzymuje ruch,
- mysz działa bez zmian.

Walidacja:
- node --check web/display_move_ui.js: PASS
- Z138/Z139/Z141/Z144/Z146/Z147/Z150/Z151/Z152/Z153/Z154/Z155/Z156/Z160: PASS
- R9.3D5 behavioral Mini3D keyboard arm test: PASS
- Python R9.3D1/D2/D3 + roundtrip: 15/15 PASS

Uwaga bazowa:
- tools/test_z145_display_drafts.js jest czerwony także w niezmienionym R9.3D4;
  nie jest regresją R9.3D5 i nie był modyfikowany w tym kroku.
