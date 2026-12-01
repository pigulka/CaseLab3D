# R9.6B — UI Layout / Proportion Polish

## Cel
Ujednolicenie proporcji i gęstości produkcyjnego interfejsu po R9.6A, bez zmian geometrii, eksportu i kontraktów interakcji.

## Zmiany produkcyjne
- `web/desktop_viewer.html`
  - status dokładnego Mini3D w trybie embedded ma 9 px, jedną linię i ellipsis;
  - pełne szczegóły części pozostają w `title`/tooltipie;
  - embedded Mini3D pokazuje skrót `części: N` zamiast długiego `BODY: cache | LID: cache | ...`;
  - kontrolki wewnętrznego paska Mini3D mają 10 px, ciaśniejsze odstępy i checkboxy 12×12.
- `caselab_ui/theme_manager.py`
  - spójniejsze paddingi TButton/TMenubutton/TEntry/TCombobox/TCheckbutton/TRadiobutton;
  - dedykowane kompaktowe style `Mini3D.Tool.*`.
- `caselab_ui/mini_3d_toolbar.py`
  - kompaktowy natywny toolbar Mini3D przy zachowaniu wrapowania na wąskim panelu.
- `caselab_ui/mini_3d_preview.py`
  - zredukowane wewnętrzne marginesy panelu Mini3D.
- `caselab_ui/top_status_bar.py`
  - bardziej zwarty pionowo pasek statusu bez zmiany semantyki R9.6A.
- `caselab_ui/tab_navigation_bar.py`
  - mniejsze odstępy i spójna czcionka 9 px w nawigacji zadaniowej, więcej miejsca na formularz projektu.

## Walidacja
- nowe kontrakty R9.6B: 6/6 PASS;
- Mini3D toolbar/native footer + R9.6A/R9.6B: 19/19 PASS;
- cały blok R9: 253 PASS + 7 subtests;
- R1 collection/environment: 8/8 PASS;
- kolekcja kanoniczna: 574 tests collected;
- `tools/release_smoke_test.py --pytest-gate`: PASS;
- `py_compile`: 426/426;
- `node --check`: PASS dla inline `desktop_viewer.html` i plików `web/*.js`;
- `caselab_core`, `caselab_geometry`, `reference_geometry`: bit-identical względem R9.6A.

## Zakres ręcznego testu
1. Sprawdzić Mini3D: zielony status ma być mały i jednoliniowy.
2. Sprawdzić, czy toolbar Mini3D nie zawija niepotrzebnie przy typowej szerokości.
3. Sprawdzić proporcje lewego menu, paska statusu i pól formularza na tej samej rozdzielczości/skali Windows co poprzedni screenshot.
4. Potwierdzić brak zmian funkcjonalnych TFT, presetów, cold-startu i first-render.
