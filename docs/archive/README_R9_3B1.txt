CaseLab 3D — R9.3B1 MINI3D STABLE VISUAL RECOVERY

Baza: R9_3B_TFT_COHERENCE

Problem:
- watchdog obrazu Mini3D reagował na pojedynczą przejściową białą klatkę
  natychmiastowym re-embedem Chromium;
- efekt użytkowy: panel 3D znikał, pojawiał się komunikat „ponowne osadzanie”,
  model wracał wycentrowany, po czym cykl mógł się powtórzyć.

Zmiana:
- etap 1 recovery = soft repaint + FIT, bez SetParent/re-embed;
- dopiero utrzymujący się blank eskaluje do re-embed;
- kolejne etapy: reload strony, następnie restart Edge;
- twarde kontrole HWND / identity / print-preview pozostają bez zmian.

Sekwencja:
1. soft repaint + FIT, obserwacja 0.9 s
2. re-embed + repaint, obserwacja 2.5 s
3. reload WebGL, obserwacja 7 s
4. restart procesu Edge

Walidacja:
- R9.3B1 targeted: 12 PASS
- R9 full under Xvfb: 169 PASS + 7 subtests
- release smoke Z160: PASS
- node --check web/live_viewer.js: PASS
- R9.3A7 centering JS: PASS

Geometria/SCAD/STL: bez zmian.
