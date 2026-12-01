CaseLab 3D — R9.1B Core Bounds Audit TEST

Baseline: R9.1A3 WALL MIN 0.8 FULL UI FIX
Cel: R9.0-011 — wykrywanie elementów pozostających poza obrysem po zmianie W/L/H.

Po zatwierdzeniu case_w/case_l/case_h Desktop uruchamia read-only audyt Core.
Jeżeli elementy wychodzą poza obrys, pokazuje okno z akcjami:
- Auto-centruj
- Przesuń do krawędzi
- Usuń poza obrysem
- Zostaw bez zmian

Audyt obejmuje obecnie:
- holes / texts / displays,
- słupki BODY,
- słupki LID,
- otwory montażowe LID,
- PCB.

Naprawa jest liczona w Core na kopii snapshotu, a Desktop stosuje gotowy snapshot
jako osobny krok Undo.
