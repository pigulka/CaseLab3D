R9.3A1 — TFT UNIFIED ANCHOR SYNC

Baza: R9_3A

Cel:
Naprawa rozjazdu po ręcznym przesunięciu TFT w podglądzie 2D. Okno,
kieszeń/ramka modułu, słupki mocujące i opcjonalna ramka górna są jednym
zespołem mechanicznym i podczas drag/nudge muszą przemieszczać się razem.

Najważniejsze zasady:
- przeciągnięcie okna TFT przesuwa cały zespół;
- przeciągnięcie kieszeni, słupków albo ramki również przesuwa cały zespół;
- zachowywane są wzajemne offsety X/Y elementów (ważne dla modułów, w których
  ekran nie jest idealnie wycentrowany względem PCB);
- aktywne elementy wspólnie ograniczają zakres ruchu do obszaru LID;
- blokada któregokolwiek powiązanego elementu blokuje ruch całego zespołu,
  zamiast dopuścić do ponownego rozjechania;
- dla ruchomego TFT razem z zespołem przesuwa się także kieszeń pozycji 0°;
- wnęka USB-C pozostaje niezależna;
- ruch strzałkami używa tego samego kontraktu co drag myszą.

UI:
Opis pól został poprawiony: osobne X/Y oznaczają offsety geometryczne, ale
przeciąganie TFT w podglądzie jest ruchem całego zespołu.

Nie zmieniono:
- caselab_geometry
- reference_geometry
- generatorów SCAD/STL
- parametrów wymiarowych TFT
- formatu projektu

Walidacja:
- R9.3A1 unified-anchor contract: 5/5 PASS
- R9 family: 104 PASS + 4 subtests
- R9.3A workflow + R9.3A1: 10 PASS
- Z160 release smoke: PASS
- Z157 display export contract: PASS
- Z160 split display STL: PASS
- Z150 primary TFT WEB move: PASS
- Z155 display window autofit: PASS
- py_compile: 383/383 PASS
- caselab_geometry + reference_geometry: bit-identical vs R9_3A
