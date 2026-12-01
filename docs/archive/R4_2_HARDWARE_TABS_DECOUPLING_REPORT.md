# R4.2 — Hardware Tabs Direct Mutation Refactoring (Batch 1)

## Cel
Pierwszy mały batch migracji bezpośrednich mutacji `self.holes` z `caselab_ui/tabs/hardware_tabs.py` do jawnego `ProjectController`, bez zmiany formatu projektu ani geometrii.

## RED
`tools/test_r4_2_hardware_tabs_decoupling.py` przed refaktoryzacją: **5/5 FAIL**. Powody: brak publicznego `ProjectController.apply_hole_batch()` oraz 8 bezpośrednich mutacji w pięciu edytorach Batch 1.

## Zmiana architektoniczna
Dodano atomową operację `ProjectCommandService.batch()` oraz publiczny boundary `ProjectController.apply_hole_batch()`. Batch aktualizuje wiele członów grupy, może dodać/usunąć element, zachowuje payload 1:1, tożsamość listy i zwiększa revision dokładnie raz. `ProjectController` publikuje dokładnie jedno `project.model.changed` (`operation=batch`).

Zmigrowane edytory:
- `edit_selected_fan_module`
- `edit_selected_perpendicular_pcb_mount`
- `edit_selected_parallel_usb_pcb_mount`
- `edit_selected_universal_inside_posts`
- `edit_selected_screwless_small_pcb_mount`

UI przygotowuje wyłącznie odłączone kopie słowników i przekazuje je przez `_commit_hardware_hole_batch()` do kontrolera. Usunięto z tych pięciu ścieżek 8 bezpośrednich zapisów `self.holes[...]`, `append()` i `del`.

## Kompatybilność
- istniejący `push_undo_state()` pozostaje bez zmian;
- kolejność i zawartość elementów `holes` po operacji pozostają zgodne z legacy;
- nowe batch API nie dopisuje pól do payloadu nowych elementów;
- `_core_id` istniejącego elementu jest zachowywany przy update;
- `caselab_geometry/*` i pliki `.scad` nie są modyfikowane.

## Test kontraktowy
Finalnie **5/5 PASS**. Kontrakt sprawdza publiczny boundary, zachowanie payloadu i tożsamości listy, pojedynczy event, deterministyczność oraz brak bezpośrednich mutacji w pięciu edytorach Batch 1.

## Safety-Net
Finalne wyniki są zapisane w `R4_2_FINAL_ACCEPTANCE.txt` oraz logach odbiorowych. Oczekiwany kanoniczny licznik po R4.2: **266 testów**.
