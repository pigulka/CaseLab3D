CaseLab 3D — R9.1A3 WALL / BOTTOM / LID MINIMUM THICKNESS FIX

Bazuje na R9.1A2 / frozen R8.4.

Zmiany:
- minimalna grubość 0.8 mm dla FRONT/BACK/LEFT/RIGHT oraz round_wall,
- minimalna grubość 0.8 mm również dla BOTTOM i LID,
- Desktop automatycznie podnosi wartości poniżej 0.8 mm do 0.8 mm,
- przy automatycznej korekcie pokazuje komunikat z wartością wpisaną i ustawioną,
- Core fast-path twardo odrzuca <0.8 mm,
- geometry ParameterContract twardo odrzuca <0.8 mm.

Testy celowane: 28/28 PASS + 13/13 subtests.
