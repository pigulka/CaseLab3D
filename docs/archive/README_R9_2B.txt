CaseLab 3D — R9.2B POST-RESIZE RENDERER PARITY (R9.0-012)

Cel:
- po zmianie gabarytów W/L/H i zaakceptowanej naprawie Bounds Audit,
  podgląd 2D i szybki Mini3D mają dostać dokładnie ten sam naprawiony snapshot,
- nie może wygrać opóźniona synchronizacja Mini3D ze stanem sprzed naprawy,
- dokładny OpenSCAD/STL nadal pozostaje wyłącznie na jawne „Odśwież 3D”.

Zmiana produkcyjna:
- caselab_runtime/parameter_edit_history.py
- dodany helper _synchronize_bounds_repair_renderers(...), który:
  1) unieważnia cache 2D,
  2) odtwarza naprawiony snapshot jako stan autorytatywny,
  3) planuje szybki spójny redraw,
  4) wymusza publikację bieżącego payloadu FAST WebGL (force=True, request_exact=False).

R9.1B nadal zachowuje jawny wybór użytkownika: Auto-centruj / Przesuń do krawędzi /
Usuń poza obrysem / Zostaw bez zmian. R9.2B nie zmienia decyzji użytkownika — naprawia
wyłącznie spójność rendererów po zaakceptowanej naprawie.

Geometria produkcyjna R9.2B:
- caselab_geometry/scad_generation.py: bez zmian względem zaakceptowanego R9.2A3,
- caselab_core/project_bounds_audit.py: bez zmian względem R9.2A3.

Uwaga testowa:
- golden SHA testów R3 został przezakotwiczony do zaakceptowanej geometrii R9.2A3,
  która celowo zmieniła SCAD klasycznych gniazd zatrzasków BODY.
