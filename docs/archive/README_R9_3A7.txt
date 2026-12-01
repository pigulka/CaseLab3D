R9.3A7 — MINI3D CENTERED VIEW

Zmiana:
- dopasowanie/centrowanie Mini3D korzysta z rzeczywistych granic narysowanej geometrii,
  a nie tylko z nominalnych W/L/H obudowy;
- centrowanie uwzględnia perspektywę, dzięki czemu wizualny środek modelu trafia
  w środek viewportu również dla widoku izometrycznego;
- uwzględniane są elementy wystające, części FAST SCAD, tryb rozstrzelony i geometria poniżej Z=0;
- zachowany jest dotychczasowy margines dopasowania.

Walidacja:
- node tools/test_r9_3a7_mini3d_centering.js: PASS
- node --check web/live_viewer.js: PASS
- viewport/Mini3D regression: 53 passed + 15 subtests
- dodatkowy zestaw R9 Mini3D: 18 passed

Uwaga:
release_smoke_test.py zatrzymuje się na istniejącym lokalnym ustawieniu katalogu output
w caselab3d_config.json; nie jest to zmiana wprowadzona przez R9.3A7.
