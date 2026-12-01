CaseLab 3D — R9.2B1 — LID MOUNT PAIR SYNC AFTER RESIZE

Baza: R9_2B

Poprawka regresji ujawnionej po zmianie rozmiaru obudowy:
1. Otwory montażowe LID mogą zostać przesunięte przez Bounds Audit do nowych,
   bezpiecznych współrzędnych.
2. Jeżeli następnie użytkownik dopiero włączy słupki montażowe LID, nowe słupki
   startują osiowo na aktualnych pozycjach otworów zamiast wracać do starych
   domyślnych X/Y sprzed zmiany wymiarów.
3. Działa także kierunek odwrotny: jeżeli słupki są aktywne wcześniej, dopiero
   włączane otwory startują osiowo na słupkach.
4. Po włączeniu oba zestawy współrzędnych pozostają niezależnie edytowalne.

Walidacja:
- tools/test_r9_2b1_lid_mount_pair_sync.py: 4/4 PASS
- wszystkie tools/test_r9*.py: 83 PASS + 4 subtests
- py_compile: 378/378 PASS
- tools/release_smoke_test.py: PASS (Z160)

Kod produkcyjny zmieniony tylko w:
- caselab_ui/tabs/case_lid_tabs.py

Geometria SCAD nie została zmieniona.
