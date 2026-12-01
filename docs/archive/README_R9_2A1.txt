CaseLab 3D — R9.2A1 LID HARDWARE VISIBILITY HOTFIX

Objaw zgłoszony z R9.2A:
- po zaznaczeniu w zakładce Pokrywka:
  * Otwory montażowe pod śruby w pokrywce,
  * Słupki montażowe od spodu pokrywki,
  * Klasyczne zatrzaski boczne pokrywki,
  elementy nie pojawiały się na podglądzie 2D ani w szybkim Mini3D.

Przyczyna:
1. R9.1C Blank Box wyłączał także cztery selektory narożników post_enabled_*.
   Master lid_mount_holes/lid_posts mógł być zaznaczony, ale wszystkie cztery
   narożniki pozostawały OFF, więc geometria była pusta.
2. szybki WebGL wymagał body_posts=true do pokazania otworów LID, mimo że
   dokładny SCAD traktuje lid_mount_holes niezależnie od body_posts.
3. szybki WebGL nie rysował zwykłych lid_posts ani klasycznych lid_snaps.
4. warstwa 2D zatrzasków była domyślnie ukryta, a pojedynczy rzut czytał
   historyczny klucz lid_snap_enabled zamiast aktualnego lid_snaps.

Poprawka:
- Blank Box nadal ma BODY posts / LID holes / LID posts / LID snaps = OFF,
  ale cztery selektory narożników pozostają gotowe = ON (nie tworzą geometrii
  bez master-switcha).
- przy włączeniu LID holes/posts w starszym projekcie, jeżeli wszystkie cztery
  narożniki są OFF, program automatycznie uzbraja komplet czterech narożników.
- klasyczne zatrzaski po włączeniu są od razu widoczne w 2D.
- szybki Mini3D:
  * otwory LID nie zależą od body_posts,
  * rysuje zwykłe słupki LID,
  * rysuje cztery klasyczne zatrzaski LID.
- dokładny generator SCAD/STL nie został zmieniony.

Walidacja:
- TDD R9.2A1: RED 4/4 -> GREEN 4/4.
- R9 Python regression: 69 PASS + 4 subtests.
- Node syntax web/live_viewer.js: PASS.
- py_compile zmienionych modułów: PASS.
- release_smoke_test.py Z160: PASS.
