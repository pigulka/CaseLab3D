# R4.3 — Hardware Tabs & Wizard Direct Mutation Refactoring (Batch 2)

## Cel

Krok R4.3 kontynuuje migrację legacy UI do jawnego toru `ProjectController / ProjectCommandService` bez zmian geometrii, formatu projektu i wynikowego OpenSCAD. Bazą jest zamrożony R4.2:

- `CaseLab3D_Z160_R4_2_HARDWARE_TABS_DECOUPLING.zip`
- SHA256: `ce97d1c9826ebc56d9c37991501a28dcbda030c07291beb8ae0977816db06b6a`
- 266/266 GREEN.

## RED → GREEN

Dodano `tools/test_r4_3_wizards_hardware_decoupling.py` z 5 kontraktami. Stan początkowy był rzeczywiście RED:

- 5/5 FAIL,
- brak publicznego `ProjectController.replace_model_collection()`,
- 26 bezpośrednich mutacji `self.holes` w `hardware_tabs.py`,
- 32 bezpośrednie obejścia boundary w trzech kontrolowanych ścieżkach Wizardów.

Po refaktoryzacji: 5/5 PASS.

## Publiczny boundary kolekcji projektu

### `ProjectCommandService.replace()`

Dodano atomową podmianę pełnej kolekcji `holes/texts/constraints`:

- głęboka kopia wejścia,
- zachowanie tożsamości listy przez `target[:] = replacement`,
- dokładnie jeden wzrost revision dla realnej zmiany,
- brak revision/eventu dla no-op,
- brak zależności od UI/Tkinter.

### `ProjectController.replace_model_collection()`

Publiczny controller boundary publikuje pojedynczy `project.model.changed` dla skutecznej podmiany i może jawnie związać adapter legacy `app` przed wykonaniem komendy.

## Hardware Tabs — Batch 2

Pozostałe mutujące ścieżki `hardware_tabs.py` zostały objęte transakcyjnym draftem R4.3. Callback pracuje na głębokiej kopii `holes`; dopiero po prawidłowym zakończeniu zewnętrznej operacji draft jest publikowany atomowo przez `ProjectController.replace_model_collection()`.

Zagnieżdżone helpery korzystają z tego samego draftu, więc nie generują kaskady eventów. W przypadku wyjątku zewnętrzna transakcja nie publikuje częściowo zmienionego modelu.

Objęto m.in.:

- grupowanie / rozgrupowanie compound presetów,
- shape-fit i corner-wrap,
- obrót / mirror / exact move grup,
- duplikację array/grid,
- grupowy drag i field-edit,
- light-pipe group update,
- switch module edit.

W kontrolowanym pliku pozostało 0 instrukcji typu `self.holes[i] = ...`, `self.holes.append(...)`, `del self.holes[...]`.

## Wizards

Zmigrowano jawne mutacje z:

- `caselab_ui/wizards/new_case_wizard.py`,
- `caselab_ui/wizards/new_case_wizard_v2.py`,
- `caselab_ui/wizards/wizard2_bridge_drift_manager.py`.

Kreatory budują lokalny zestaw rekordów i publikują kolekcję przez `ProjectController`. Wizard2 publikuje bazowy zestaw przed theme-kitami, a finalną kolekcję oznaczoną `WIZARD2_OWNED_FIELD` składa na kopiach — bez modyfikacji słowników modelu przez alias UI. Drift Manager używa tego samego publicznego replace boundary.

## Redukcja długu legacy UI

Oryginalny skaner R4.1:

- R4.1: 67 kandydatów bezpośredniej mutacji,
- R4.2: 60 kandydatów,
- R4.3: 8 kandydatów.

W `hardware_tabs.py` oraz trzech objętych Wizardach: **0**.

Pozostałe 8 według oryginalnego zakresu R4.1 znajduje się w preview i preset-editor. Rozszerzony skaner AST wykrywa 9, ponieważ dodatkowo widzi assignment `self.app.holes[...]` w `preset_library_editor.py`, którego pierwszy skaner R4.1 nie klasyfikował. Nie jest to regresja — to wcześniej niewidoczny rekord legacy.

## Niezmienność danych i geometrii

Reprezentatywny test boundary potwierdził:

- `PROJECT_HOLES_IDENTICAL = True`,
- SHA256 JSON holes legacy/R4.3: `e3905efb428853f634ca9324b156c17112d028e1a666c894ac79a3fbc04c2351`,
- `SCAD_IDENTICAL = True`,
- SHA256 SCAD legacy/R4.3: `8b76ce03250413578cf97f54c12abc9fe52d65eeff68eaea7d5b273f36823dcc`.

Źródła domeny względem R4.2:

- `caselab_geometry/*.py`: 11/11 identyczne,
- `*.scad`: 6/6 identyczne,
- ADDED=0, REMOVED=0, CHANGED=0.

## Zakres zmian produkcyjnych

Względem R4.2 zmieniono wyłącznie 6 plików:

- `caselab_core/project_commands.py`,
- `caselab_core/project_controller.py`,
- `caselab_ui/tabs/hardware_tabs.py`,
- `caselab_ui/wizards/new_case_wizard.py`,
- `caselab_ui/wizards/new_case_wizard_v2.py`,
- `caselab_ui/wizards/wizard2_bridge_drift_manager.py`.

0 plików dodanych i 0 usuniętych w kontrolowanym zbiorze produkcyjnym.

## Safety-Net przed zamrożeniem ZIP

- R4.3 contract: 5/5 PASS,
- pełny `python -m pytest -q`: 271/271 PASS,
- subtests: 186/186,
- warnings: 0,
- pytest: 28.60 s,
- real shell: 29.73 s,
- Master Architecture Guardrail: 5/5 GREEN,
- py_compile: 343/343 PASS,
- `node --check web/app.js`: PASS,
- `release_smoke_test.py`: Z160 PASS / RC=0.

Finalny artefakt jest ponownie sprawdzany po świeżym rozpakowaniu.
