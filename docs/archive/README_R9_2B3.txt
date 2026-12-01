CaseLab 3D — R9.2B3 BODY POSTS ROLE / LID LINK

Cel:
- rozdzielić dwie poprawne role słupków BODY: niezależne podpory PCB oraz słupki będące mocowaniem LID,
- gdy BODY istnieje jako pierwsze, otwory LID mają trafić w jego rzeczywiste pozycje (także przy trybie auto narożniki),
- gdy otwory LID istnieją jako pierwsze, później włączone BODY ma przejąć ich X/Y i przejść na ręczne XY,
- użytkownik ma jawny wybór, czy oba układy są powiązane.

Nowe kontrolki w Obudowa -> Elementy korpusu BODY:
- Powiąż słupki BODY z otworami LID (wspólne osie X/Y),
- Przy mocowaniu LID: wysokość słupków do spodu pokrywki (auto),
- BODY -> otwory LID,
- Otwory LID -> BODY.

Powiązanie OFF:
- słupki BODY pozostają niezależne i mogą służyć wyłącznie jako podpory/mocowania PCB.

Powiązanie ON:
- BODY istnieje pierwsze -> BODY jest źródłem pozycji,
- otwory LID istnieją pierwsze -> LID jest źródłem pozycji dla nowo tworzonych słupków BODY,
- opcjonalna wysokość auto kończy słupek 0.15 mm pod spodem LID.

Stan jest zapisywany w projekcie jako:
- body_lid_mount_link
- body_lid_mount_auto_height

Walidacja:
- tools/test_r9_2b3_body_lid_mount_roles.py: 5/5 PASS
- cała rodzina tools/test_r9*.py: 91 PASS + 4 subtests
- py_compile zmienionych modułów: PASS
- tools/release_smoke_test.py: Z160 PASS
