Z158 — naprawa generowania napisów WEB/desktop/OpenSCAD

Baza: Z157

Najważniejsze poprawki:
- `texts` i `text_items` są teraz scalane zamiast wybierania pierwszej istniejącej listy,
- puste `texts=[]` nie zasłania już poprawnych napisów w `text_items`,
- aliasy są synchronizowane przy migracji/zapisie projektu,
- edytor WEB korzysta z połączonej listy i nie gubi tekstów przy `apply()`,
- Mini3D deduplikuje aliasowe kopie napisów,
- generator SCAD i projekty okrągłe używają połączonych aliasów,
- fingerprint cache eksportu uwzględnia napisy z obu aliasów, więc nie zwraca starego STL bez tekstu,
- zachowane zmiany Z157: TFT może być podzielony między BODY i LID.
