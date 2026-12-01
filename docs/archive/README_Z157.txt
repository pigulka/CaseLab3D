Z157 — TFT przecięty między BODY i LID + eksport tylko okna

Baza: Z156

Poprawki Z157:
- dodatkowy stały TFT na FRONT/BACK/LEFT/RIGHT w konstrukcji „2 połówki” może teraz leżeć w BODY, w LID albo przecinać linię łączenia BODY/LID,
- gdy moduł przecina linię łączenia, okno CUT oraz opcjonalna kieszeń RECESS są zachowywane jako ten sam logiczny wyświetlacz i mają zostać podzielone między obie połówki podczas eksportu,
- WebGL w widoku rozstrzelonym rysuje taki moduł jako dwie części w rzeczywistych proporcjach wysokości,
- drag 3D ma znowu pełny zakres wysokości ściany, więc można płynnie przechodzić BODY -> SPLIT -> LID,
- nadal na wylot wycinane jest wyłącznie okno TFT; gabaryt modułu służy tylko do kieszeni od środka.
