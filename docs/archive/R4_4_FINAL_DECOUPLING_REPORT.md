# CaseLab3D R4.4 — Final Direct Mutation Refactoring

## Status

**PASS** — faza R4 zakończona. Ostatnie bezpośrednie mutacje kolekcji modelu w zakresie Preview / Preset Library Editor zostały usunięte, a rozszerzony skaner AST raportuje **0 naruszeń**.

## 1. Baza wejściowa i integralność pochodzenia

Deklarowany, zaakceptowany artefakt R4.3:

- `CaseLab3D_Z160_R4_3_WIZARDS_HARDWARE_DECOUPLING.zip`
- deklarowany SHA256 z decyzji R4.3: `2800ce81fb522dbd14d214932adb3765a695fde8358f0cb5498b41c06135b147`

W Bibliotece wszystkie dostępne wersje tego ZIP-a (v1–v5) materializują się obecnie jako identyczne bajty o SHA256:

- `85e8dc8fc9a33c43c35d2d39296683d4ef6b120136896e25b305fad0cedde24e`

Nie ma więc możliwości ponownego uzyskania dokładnych bajtów archiwum o deklarowanym SHA `2800ce81...`. Drzewo źródłowe z materializowanego ZIP-a odpowiada jednak zaakceptowanemu stanowi R4.3: 271-testowy baseline, raport R4.3 oraz inwentarz ostatnich mutacji. R4.4 wykonano na tym drzewie, bez modyfikacji geometrii ani plików `.scad`.

## 2. RED → GREEN

Utworzono `tools/test_r4_4_preview_presets_decoupling.py` z 5 kontraktami.

Stan RED przed zmianami produkcyjnymi:

- **3/5 GREEN, 2/5 RED**,
- pierwotny zakres kontraktu wskazał dokładnie 9 znanych naruszeń R4.3:
  - `preset_library_editor.py`: 2,
  - `preview/interaction_controller.py`: 5,
  - `preview/selected_dimension_overlay.py`: 2.

Skaner R4.4 został następnie rozszerzony o śledzenie prostych aliasów kolekcji (`holes = app.holes`). Audyt bazowego R4.3 ujawnił łącznie **13** bezpośrednich mutacji:

- `preset_library_editor.py`: 2,
- `interaction_controller.py`: 5,
- `selected_dimension_overlay.py`: 6 (w tym 4 wcześniej ukryte przez alias lokalny).

Po refaktoryzacji:

- `R4_4_MUTATION_AUDIT`: **BASE_TOTAL=13 / FINAL_TOTAL=0**,
- kontrakt R4.4: **5/5 GREEN**.

## 3. Zmiany produkcyjne

Zmodyfikowano wyłącznie 3 pliki produkcyjne:

1. `caselab_ui/preset_library_editor.py`
   - bezpośrednie `self.app.holes[...]` / `insert()` zastąpiono lokalnym draftem i jednym `ProjectController.replace_model_collection(...)`.

2. `caselab_ui/preview/interaction_controller.py`
   - drag/keyboard dla otworów i tekstów przechodzi przez `ProjectController.update_model_item(...)`.

3. `caselab_ui/preview/selected_dimension_overlay.py`
   - usunięto bezpośrednie zapisy do `app.holes` / `app.text_items`,
   - helpery switcha kołowego operują na transakcyjnym/localnym drafcie,
   - końcowy commit przechodzi przez `ProjectController`, z wykorzystaniem istniejącej transakcji hardware, gdy jest aktywna.

Nie zmieniano `ProjectController`, geometrii, generatorów OpenSCAD ani formatu projektu.

## 4. Testy i safety-net

Końcowy wynik na drzewie roboczym:

- R4.4 contract: **5/5 PASS**,
- canonical `python -m pytest -q`: **276/276 PASS**,
- internal functional subtests: **186/186 PASS**,
- warnings: **0**,
- Master Architecture Guardrail: **5/5 PASS, 0 violations**,
- `py_compile`: **344/344 OK**,
- `node --check web/app.js`: **PASS**,
- `python tools/release_smoke_test.py`: **Z160 PASS / RC=0**.

Wzrost 271 → 276 wynika wyłącznie z 5 nowych testów kontraktowych R4.4. Dwa istniejące testy R1 z twardo zapisanym licznikiem kolekcji zaktualizowano z 271 na 276.

## 5. Niezmienność geometrii i SCAD

Porównanie bitowe z materializowanym baseline R4.3:

- `caselab_geometry/*`: **11/11 BIT-IDENTICAL**,
- pliki `*.scad`: **6/6 BIT-IDENTICAL**.

Geometria i warstwa OpenSCAD pozostały nienaruszone.

## 6. Differential

Po odtworzeniu plików runtime zmienianych przez smoke-test:

- produkcja: **3 CHANGED, 0 ADDED, 0 REMOVED**,
- testy: 2 zmodyfikowane testy licznikowe R1 + 1 nowy test R4.4,
- brak przypadkowych zmian runtime/caches.

## 7. Konkluzja architektoniczna

Faza **R4 — Direct Mutation Refactoring** jest zamknięta dla skanowanego kontraktu UI → Core:

- ostatni rozszerzony licznik mutacji: **0**,
- Preview i Preset Editor nie zapisują już bezpośrednio do śledzonych kolekcji modelu,
- publiczne granice `ProjectController` pozostają jedyną ścieżką commitów dla objętych operacji,
- geometria i SCAD są bitowo niezmienne.

Końcowy SHA256 ZIP-a jest obliczany dopiero po zamrożeniu archiwum i znajduje się w zewnętrznym `R4_4_SHA256.txt` oraz w końcowym raporcie akceptacyjnym.
