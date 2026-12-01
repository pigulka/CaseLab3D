# R4.1 — Controller / State Decoupling: Inventory & Contract Report

## 1. Zakres

R4.1 wykonano na zamrożonym baseline R3:

- `CaseLab3D_Z160_R3_CONSOLIDATED_CORE_BOUNDARY.zip`
- SHA256: `28e3ad20d4fe4ee4cb1f4de8e0edfe56abe353e98d96ed674e06a13cd20327e7`
- baseline test suite: `256/256 GREEN`, `186 subtests`

Krok był **diagnostyczno-kontraktowy**. Kod produkcyjny `caselab_*`, `web/`, `CaseLab3D_Z160.pyw` i `caselab_web_server.py` pozostawał Read-Only. Zmieniono wyłącznie infrastrukturę testową oraz dodano ten raport/inwentarz.

## 2. Mapa przepływu Controller -> State -> UI

### 2.1 Jawny tor domenowy

Dla operacji obsługiwanych przez nowy rdzeń istnieje jednokierunkowy tor:

```text
UI / adapter
    -> ProjectController / CommandDispatcher
    -> ProjectCommandService / ProjectState
    -> project.model.changed (EventBus)
    -> ProjectEventBridge
    -> after_idle(flush)
    -> lekki refresh kolekcji + 1 request_preview_refresh
```

`ProjectController._publish_model_mutation()` publikuje `project.model.changed` wyłącznie dla faktycznie zmienionego `ProjectMutationResult`. `ProjectEventBridge` nie wykonuje ciężkich aktualizacji w callbacku magistrali; agreguje kolekcje i planuje jeden `flush()` przez `after_idle`.

### 2.2 Powiadomienia reaktywne

`ReactiveUiBridge` obsługuje jawne tematy:

- `ui.preview.request`,
- `project.param.changed`,
- `project.holes.changed`,
- `ui.selection.changed`.

Zmiany parametrów/otworów są tłumaczone na pojedyncze żądania schedulera preview. `PreviewScheduler` odpowiada za dalszą koalescencję.

### 2.3 Lifecycle subskrypcji

`ProjectEventBridge` i `ReactiveUiBridge` przechowują tokeny subskrypcji i mają jawne, idempotentne `close()`. Test R4.1 potwierdza, że po `close()` token jest usunięty z `EventBus` i kolejne zdarzenie nie uruchamia handlera.

`UIStateManager` przechowuje stan powiązany z instancją aplikacji w `WeakKeyDictionary`, co ogranicza ryzyko utrzymywania obiektów aplikacji wyłącznie przez cache stanu UI.

## 3. Headless Safety

`ProjectEventBridge` i `ReactiveUiBridge` można importować, tworzyć, zasilać zdarzeniami i zamykać bez uruchamiania `Tk.mainloop()` i bez tworzenia domyślnego root Tk.

Ważna obserwacja audytu: import podmodułu `caselab_ui.*` wykonuje `caselab_ui/__init__.py`, który importuje także klasyczne moduły widoku. W efekcie sam moduł `tkinter` może zostać załadowany do `sys.modules`, ale **nie jest tworzony root/Tcl loop** i kontraktowy flow działa headless. Jest to potencjalny cel dalszego odchudzenia inicjalizacji pakietu w następnych krokach R4, ale nie blokuje R4.1.

## 4. Audyt bezpośrednich mutacji legacy w `caselab_ui`

Statyczny skan AST wykrył **67 kandydatów bezpośredniej mutacji** kolekcji projektu (`holes`, `texts/text_items`, `constraints/project_constraints`, `params`) z warstwy UI.

Rozkład:

| Moduł | Kandydaci |
|---|---:|
| `caselab_ui/tabs/hardware_tabs.py` | 33 |
| `caselab_ui/wizards/new_case_wizard.py` | 14 |
| `caselab_ui/wizards/new_case_wizard_v2.py` | 10 |
| `caselab_ui/preview/interaction_controller.py` | 5 |
| `caselab_ui/preview/selected_dimension_overlay.py` | 2 |
| `caselab_ui/wizards/wizard2_bridge_drift_manager.py` | 2 |
| `caselab_ui/preset_library_editor.py` | 1 |
| **Razem** | **67** |

Pełna lista znajduje się w `R4_1_UI_DIRECT_MUTATION_INVENTORY.tsv`.

### Wniosek architektoniczny

Projekt **nie jest jeszcze globalnie czystym Unidirectional Data Flow**. Nowy tor `ProjectController -> ProjectState -> EventBus -> ProjectEventBridge` jest poprawny i testowalny headless, ale część legacy UI nadal modyfikuje współdzielone listy bezpośrednio. R4.1 celowo tego nie zmienia; inwentarz wyznacza zakres migracji dla kolejnych kroków R4.

## 5. Test kontraktowy R4.1

Dodano:

`tools/test_r4_1_controller_state_contract.py`

Pięć kontraktów:

1. **Headless instantiation** — bridge'e działają bez aktywnego Tk root / mainloop.
2. **Exactly-one model notification** — jedna skuteczna mutacja `ProjectController` daje dokładnie jedno `project.model.changed` i jedną zmianę rewizji.
3. **Burst coalescing / no feedback loop** — dwie mutacje przed idle-flush planują dokładnie jeden flush UI i jeden request preview; refresh UI nie generuje wtórnego `project.model.changed`.
4. **Leak-free close** — `ProjectEventBridge.close()` usuwa subskrypcję i jest idempotentny.
5. **Deterministic sequence** — ta sama seria add/move/reorder + reactive param/hole notifications daje identyczny snapshot stanu, identyczny event trace i identyczne powody preview.

Izolowany wynik:

```text
5 passed
```

## 6. Safety-Net R4.1

### Native pytest

```text
261 passed, 186 subtests passed in 27.39s
0 warnings
real shell return: 28.48s
RC=0
```

Liczba testów wzrosła `256 -> 261`.

### Master Architecture Guardrail

```text
5/5 GREEN
0 violations
```

### Kompilacja / frontend

```text
py_compile: 341/341 PASS
node --check web/app.js: PASS
```

### Release smoke

```text
OK - Z160 test wydania zakonczony powodzeniem.
RC=0
```

## 7. Read-Only Check względem R3

Po testach pliki runtime generowane przez smoke (`web/runtime/desktop_project.json`, `web/runtime/mini3d_exact.json`) zostały przywrócone z baseline R3 przed porównaniem i pakowaniem.

Kontrolowany zbiór produkcyjny:

```text
BASE_FILES=288
WORK_FILES=288
ADDED=0
REMOVED=0
CHANGED=0
```

Czyli **kod produkcyjny pozostał bitowo identyczny z R3**.

## 8. Zmienione/dodane pliki R4.1

Wyłącznie testy/dokumentacja:

- `tools/test_r4_1_controller_state_contract.py` — nowy,
- `tools/test_r1_2_collection_boundary.py` — licznik kolekcji `256 -> 261`,
- `tools/test_r1_3_environment_uniformity.py` — licznik `EXPECTED_NATIVE_TESTS 256 -> 261`,
- `R4_1_CONTROLLER_STATE_CONTRACT_REPORT.md` — nowy,
- `R4_1_UI_DIRECT_MUTATION_INVENTORY.tsv` — nowy.

## 9. Status

**R4.1 PASS** jako krok diagnostyczno-kontraktowy.

Najważniejszym wynikiem nie jest tylko 5 nowych testów, lecz precyzyjne rozdzielenie dwóch faktów:

- jawny event-driven controller/state path jest deterministyczny, koaleskowany i headless-testable,
- legacy UI nadal ma 67 miejsc potencjalnej bezpośredniej mutacji stanu, które powinny być migrowane małymi krokami w dalszej części R4.
