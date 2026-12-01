R9.3A — TFT DISPLAY WORKFLOW CONSOLIDATION

Baza: R9_2B4

Cel:
Uporządkowanie generowania wyświetlacza TFT bez zmiany geometrii SCAD/STL.

Zmiany UI:
1. TFT — 1. WYBÓR
   - obecność TFT
   - powierzchnia
   - model/preset
   - stały / ruchomy

2. TFT — 2. CO GENEROWAĆ
   - okno + kieszeń modułu (rdzeń TFT)
   - słupki/punkty mocowania
   - docisk od spodu (stały TFT)
   - ramka wciskana od góry (stały TFT)
   - GENERUJ / DOPASUJ Z WYBRANEGO MODELU
   - WYRÓWNAJ KIESZEŃ + SŁUPKI DO OKNA
   - WYŚRODKUJ TFT W LID

3. TFT — 3. WYMIARY I POZYCJA
   - jedno kanoniczne miejsce edycji okna, kieszeni i słupków
   - usunięto z widoku drugi, dublujący edytor tych samych parametrów

TFT ruchomy:
- sekcja parametrycznego LID INSIDE pokazuje się tylko dla ruchomego TFT
- docisk i ramka stałego TFT są wtedy zablokowane w sekcji wyboru
- osobna sekcja klapki/zawiasu pozostaje bez zmian funkcjonalnych

Generator z presetu:
- preset ustawia rozmiar okna i gabaryt modułu
- wyrównuje kieszeń, słupki i ramkę do środka okna
- przy włączonym docisku dopasowuje jego obrys do modułu
- przy włączonej ramce synchronizuje jej światło z oknem

Nie zmieniono:
- caselab_geometry
- exact SCAD/STL
- tilting_display_assembly
- kontraktu projektu / zapisanych parametrów

Walidacja:
- R9.3A workflow contract: 5/5 PASS
- R9 family: 99 PASS + 4 subtests
- Z160 release smoke: PASS
- Z157 display export contract: PASS
- Z160 split display STL: PASS
- py_compile: 382/382 PASS
