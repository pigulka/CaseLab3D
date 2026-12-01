# R9.7F — Options Notebook Stable Geometry

## Cel
Usunąć zmianę rozmiaru obszaru roboczego podczas przełączania zakładek `Narzędzia projektu`, `Siatka i przyciąganie` oraz `Widoczność` w panelu `Opcje`.

## Przyczyna
R9.7E stabilizował szerokość na podstawie najszerszej strony, ale wysokość `ttk.Notebook` była nadal ustawiana według aktualnie wybranej strony (`heights.get(options.select(), ...)`). Strony mają różną liczbę i wysokość kontrolek, więc przełączenie zakładki zmieniało wysokość notebooka, a Tk przeliczał geometrię całego desktopu.

## Zmiana
- szerokość nadal pochodzi z maksymalnej naturalnej szerokości wszystkich stron,
- wysokość jest teraz stała i równa maksimum wysokości wszystkich stron,
- przełączenie zakładki nie zmienia już zewnętrznego obrysu `ttk.Notebook`,
- nie zmieniono Mini3D, geometrii, eksportu ani logiki narzędzi.

## Oczekiwany efekt
Zakładki mogą mieć różną ilość zawartości, ale cały panel `Opcje` ma identyczną szerokość i wysokość dla każdej z nich. Desktop poniżej nie powinien już przeskakiwać ani zmieniać rozmiaru podczas przełączania zakładek.
