# R3.3 — Geometry Core Interfacing & Model Parameter Decoupling

## Cel

Krok R3.3 porządkuje publiczną granicę wejściową `caselab_geometry` bez zmiany logiki modelowania. Generator ma otrzymywać prywatną, deterministyczną migawkę parametrów i odrzucać oczywiście niespójne dane wymiarowe przed wejściem do generacji OpenSCAD.

Baseline wejściowy:

- `CaseLab3D_Z160_R3_2_EXPORTER_PUBLIC_BOUNDARY.zip`
- SHA256: `92a62d301853f0203e444177b2c51bb7140e70f5e9402799e4e103c6adf8a587`
- safety-net: `251/251 GREEN`

## 1. RED -> GREEN

Dodano `tools/test_r3_3_geometry_interface_contract.py` z pięcioma kontraktami. Pierwsze wykonanie na niezmienionym R3.2 było RED: brakowało jawnego modułu `caselab_geometry.parameter_contract` i oba generatory omijały publiczną granicę parametrów.

Po minimalnej refaktoryzacji test R3.3 kończy się `5/5 PASS` (9 subtests).

## 2. Publiczny kontrakt parametrów

Nowy moduł:

- `caselab_geometry/parameter_contract.py`

Publiczna funkcja:

- `prepare_geometry_params(params, *, shape="rectangular")`

Odpowiedzialność boundary jest celowo ograniczona do trzech operacji:

1. wykonanie `deepcopy` całego wejściowego Mappingu,
2. nałożenie małego, stabilnego zestawu defaultów wymiarowych tylko dla brakujących kluczy,
3. walidacja fundamentalnych relacji wymiarowych.

Istniejące wartości poprawnego projektu nie są konwertowane ani formatowane. Dzięki temu reprezentacja liczb użyta później przy budowaniu tekstu SCAD pozostaje dokładnie taka jak przed R3.3.

## 3. Izolacja stanu

Dotychczas `generate_rectangular_scad()` wykonywał płytką kopię `dict(params)`. Chroniło to klucze najwyższego poziomu, ale zagnieżdżone listy i słowniki (`holes`, `texts`, metadata elementów) nadal zachowywały referencje do obiektów wywołującego.

R3.3 wykonuje głęboką migawkę na publicznej granicy. Test kontraktowy mutuje po utworzeniu snapshotu:

- główny wymiar obudowy,
- wymiar otworu wewnątrz listy `holes`,
- zagnieżdżoną flagę w `texts`,
- samą listę elementów.

Migawka geometrii pozostaje identyczna.

## 4. Walidacja wymiarowa

Dla geometrii prostokątnej boundary wymusza:

- `case_w`, `case_l`, `case_h` > 0 i wartości skończone,
- wszystkie cztery grubości ścian > 0,
- `bottom` i `lid_th` > 0,
- `wall_left + wall_right < case_w`,
- `wall_front + wall_back < case_l`,
- `bottom < case_h`,
- `corner_r >= 0`,
- `corner_r <= min(case_w, case_l) / 2`,
- dodatnie `pcb_board_w` i `pcb_board_l`.

Dla geometrii okrągłej sprawdzane są dodatnie i skończone `round_d`, `round_wall`, `case_h`, `bottom`, `lid_th`, relacja `2*round_wall < round_d` oraz `bottom < case_h`.

Błędy są raportowane jako jawny `ValueError` na granicy domeny zamiast późniejszych `KeyError`, `nan` w SCAD albo ujemnych wymiarów brył.

## 5. Deterministyczne defaulty graniczne

Defaulty R3.3 nie zastępują historycznych defaultów cech generatora. Boundary obejmuje wyłącznie fundamentalne wymiary wejściowe. Dla prostokąta są to m.in. 80×120×35 mm, ściany/dno/LID 2.4 mm, `corner_r=5`, PCB 50×80 oraz `fn=64`.

Default jest stosowany wyłącznie, gdy klucza brakuje (`setdefault`). Poprawny, kompletny projekt przechodzi bez zmiany wartości.

## 6. Integracja z generatorami

Oba publiczne wejścia są podłączone do tego samego kontraktu:

- `generate_rectangular_scad(...): prepare_geometry_params(..., shape="rectangular")`
- `generate_round_scad(...): prepare_geometry_params(..., shape="round")`

Po snapshot/validation dalszy kod generatora pozostaje historycznym kodem Z160. Nie przenoszono booleanów, transformacji, modułów OpenSCAD ani algorytmów geometrii.

## 7. Bitowa niezmienność SCAD

Przed zmianą zarejestrowano SHA256 tekstu SCAD dla kanonicznego zestawu 10 profili:

- 8 szablonów `templates/*.caselab.json`,
- `PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json`,
- projekt TEST3 Z160 z `projekty/backups`.

Po refaktoryzacji wszystkie 10 profili mają dokładnie te same SHA256 tekstu OpenSCAD co w R3.2 (`10/10 MATCH`). Szczegółowa macierz znajduje się w `R3_3_CANONICAL_SCAD_IDENTITY.txt` poza paczką wydaniową.

Źródłowe pliki `*.scad`: `6/6 IDENTICAL`, 0 added, 0 removed, 0 changed.

## 8. Zakres zmian produkcyjnych

Względem R3.2:

- production baseline: 287 plików,
- production R3.3: 288 plików,
- ADDED: 1,
- REMOVED: 0,
- CHANGED: 2.

Zmiany:

- `ADDED caselab_geometry/parameter_contract.py`
- `CHANGED caselab_geometry/__init__.py`
- `CHANGED caselab_geometry/scad_generation.py`

Żaden moduł UI, runtime, exporter ani serwer webowy nie został zmieniony w kodzie produkcyjnym.

## 9. Safety-Net

Weryfikacja drzewa R3.3 przed pakowaniem:

- R3.3 contract: `5/5 PASS`, 9 subtests,
- native pytest: `256/256 PASSED`, 186 subtests, 0 warnings, RC=0,
- pytest: 28.31 s; real shell return 29.50 s,
- Master Architecture Guardrail: `5/5 GREEN`,
- `py_compile`: `340/340 PASS`,
- `node --check web/app.js`: PASS,
- `python tools/release_smoke_test.py`: `OK - Z160`, RC=0.

Finalne archiwum zostało następnie odebrane po świeżym rozpakowaniu:

- native pytest: `256/256 PASSED`, 186 subtests, 0 warnings, RC=0,
- pytest: 28.40 s; real shell return 29.59 s,
- Master Architecture Guardrail: `5/5 GREEN`,
- `py_compile`: `340/340 PASS`,
- `node --check web/app.js`: PASS,
- `python tools/release_smoke_test.py`: `OK - Z160`, RC=0.

Po aktualizacji niniejszego raportu archiwum jest przebudowane i przechodzi jeszcze jeden końcowy odbiór na dokładnie finalnych bajtach ZIP-a.

## Wniosek

R3.3 ustanawia jawny, headless kontrakt wejściowy dla domeny geometrii. Parametry są odseparowane od mutowalnego stanu aplikacji, fundamentalne błędy wymiarowe są zatrzymywane na granicy, a poprawne dane zachowują bitowo identyczny wynik OpenSCAD. Refaktoryzacja nie zmienia algorytmów geometrii Z160.
