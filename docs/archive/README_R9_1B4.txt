CaseLab3D R9.1B4 — Mini3D DPR Alignment Test

Cel:
- zachowac stabilne natywne osadzenie R9.1B3/R9.1B1,
- wyrównac devicePixelRatio Chromium do efektywnej skali Tk/Windows,
- przypadek diagnostyczny użytkownika: host ~710x699, child ~1051x1035,
  native scale 1.50, ale browser dpr=1.00.

Oczekiwany wynik na Windows 150%:
- diagnostyka tytulu Mini3D: dpr ok. 1.50,
- debug_geometry: s1.50 bs1.50,
- wszystkie kontrolki Mini3D mieszczą się/zawijają,
- model po starcie jest dopasowany do widocznego viewportu.

R9.1B Bounds Audit, R9.1A3 min 0.8 mm oraz Print Guard pozostają zachowane.
