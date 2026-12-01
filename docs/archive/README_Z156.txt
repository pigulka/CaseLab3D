Z156 — stały TFT na jednej połówce + bezpieczny eksport okna

Baza: Z155.

Poprawki Z156:
- dla konstrukcji „2 połówki poziome” stały wyświetlacz na FRONT/BACK/LEFT/RIGHT musi należeć w całości do BODY albo LID;
- pozycja Z jest automatycznie odsuwana od linii podziału, jeśli moduł zmieści się w wybranej połówce;
- jeżeli cały moduł nie mieści się w żadnej połówce, zapis jest blokowany z konkretnym komunikatem zamiast dzielić TFT między BODY i LID;
- Mini3D respektuje przypisaną połówkę także w widoku rozstrzelonym;
- na wylot eksportowane jest wyłącznie okno TFT o wymiarach „Okno — szerokość/wysokość”;
- gabaryt modułu nie może zostać drugim CUT-em; przy głębokości kieszeni > 0 służy tylko jako RECESS od środka;
- serwer ma dodatkowy guard przed eksportem, który zatrzymuje projekt, gdy zarządzany wyświetlacz ma modułowy lub dodatkowy otwór CUT;
- eksport zatrzymuje także starszy projekt, w którym pionowy moduł przecina podział BODY/LID; po ponownym zapisaniu wyświetlacza zostanie przypisany do jednej połówki;
- zachowano auto-dopasowanie modułu z Z155.

Mechanika głównego ruchomego TFT oraz katalogi caselab_core / caselab_geometry / reference_geometry pozostają bez zmian względem Z155.
