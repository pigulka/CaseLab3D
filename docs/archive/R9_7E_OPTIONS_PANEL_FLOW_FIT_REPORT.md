# R9.7E — OPTIONS PANEL FLOW FIT

**DECISION: PASS**

Zakres zmiany został ograniczony do górnego panelu `Opcje` oraz jego testu ergonomii.

## Zmiana UI

- usunięto arbitralny limit szerokości 1080 px z R9.7D,
- szerokość panelu jest teraz wyliczana z **rzeczywistych szerokości kontrolek**,
- usunięto układ oparty na jednakowo szerokich komórkach wyznaczanych przez najdłuższy przycisk,
- kontrolki działają jak pasek przepływowy: każda zajmuje tylko potrzebną szerokość,
- odstęp poziomy został zmniejszony do **4 px**,
- przy typowym oknie 1600 px cały zestaw `Audyt / Kontrola / Dokumentacja / ... / Odśwież status` mieści się w **jednym rzędzie**,
- panel kończy się krótko za ostatnią kontrolką zamiast zostawiać duży pusty obszar,
- przy zwężaniu okna kontrolki automatycznie zawijają się do kolejnych rzędów,
- panel pozostaje wyrównany do lewej.

## Zakres bezpieczeństwa

W produkcji zmieniono wyłącznie:

- `caselab_ui/top_status_bar.py`

Nie zmieniono Mini3D, TFT, geometrii, SCAD/STL, eksportu ani zaakceptowanego położenia panelu generowania modelu.

## Walidacja

- `tools/test_r9_toolbar_ergonomics.py`: **9/9 PASS** pod Xvfb,
- R9.6E + R9.6N + R9.7A + R9.7B + toolbar regression: **31/31 PASS**,
- `tools/release_smoke_test.py`: **PASS**,
- `py_compile`: **PASS**,
- produkcyjne różnice względem R9.7D: **1 plik** (`caselab_ui/top_status_bar.py`).

Production tree SHA256: `d7aa179a9446ad8a281a5cf338896b8faa496aea6f66d4eb464245ac49d0429a`
