CaseLab 3D R9.1C — BLANK BOX FIRST (R9.0-009)

Cel:
- „Nowy projekt” startuje jako czysta, dwuczęściowa obudowa BODY + LID,
- brak otworów, napisów i wyświetlaczy,
- PCB, LiPo, USB pocket, TFT (stały i ruchomy), słupki oraz inne opcjonalne
  moduły są wyłączone,
- wymiary i podstawowe parametry konstrukcyjne pozostają bez zmian,
- kompatybilność istniejących projektów SAFE Z46 / USB pozostaje w ścieżce
  apply_params() i nie jest zastępowana przez nowe defaulty.

Architektura:
- caselab_core/default_project.py — kanoniczny, UI-free kontrakt Blank Box,
- caselab_ui/default_values.py — adapter Desktop do kontraktu Core,
- caselab_runtime/project_templates_history.py — „Nowy projekt” czyści kolekcje
  przez ten sam kontrakt,
- caselab_web_server.py — DEFAULT_PROJECT korzysta z tego samego źródła.

R9.1C nie zmienia geometrii generatora ani SCAD istniejących projektów.
