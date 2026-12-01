Z160 — jeden fizyczny TFT + okno dzielone między BODY/LID

Baza: Z159

Najważniejsze zmiany:
- dodatkowy TFT przecinający linię łączenia BODY/LID jest w Mini3D rysowany jako JEDEN fizyczny moduł,
- w widoku rozstrzelonym moduł nie jest rozcinany i nie jedzie osobno z BODY/LID,
- wycięcie okna TFT jest przycinane do zakresu każdej połówki: BODY pokazuje dolny fragment, LID górny fragment,
- opcjonalna logika dokładnego STL pozostaje w istniejącym generatorze; test OpenSCAD potwierdza, że to samo okno modyfikuje zarówno half_lower, jak i half_upper,
- poprawki Z158/Z159 dla napisów pozostają zachowane.
