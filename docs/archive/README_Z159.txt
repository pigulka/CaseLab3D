Z159 — TEXT SPLIT BODY/LID PARITY

Baza: Z158.

Zmiany:
- szybki Mini3D rozpoznaje napisy na FRONT/BACK/LEFT/RIGHT należące do BODY, LID albo przecinające shell_split_z,
- napisy całkowicie w górnej połówce dostają ten sam offset exploded co LID,
- napis przecinający seam jest dzielony logicznie na część BODY i LID; obie części poruszają się ze swoją połówką,
- lekka etykieta DOM używa clip-path, aby w widoku rozstrzelonym nie dublować pełnej treści,
- geometria OpenSCAD/STL napisów nie została zmieniona; Z159 wyrównuje wyłącznie szybki podgląd z wynikiem exact.

Test regresji: tools/test_z159_text_split_parity.js
