CaseLab 3D — R9.3A5 WIZARD READABILITY

Baza: R9_3A4_WIZARD_FULLSCREEN

Zmiany:
- Kreator 2.0 nadal uruchamia się zmaksymalizowany.
- Układ głównego formularza ma proporcję 3:2 (lewa/prawa kolumna).
- Długie etykiety parametrów zawijają się zamiast być ucinane przez pola.
- Większe minimalne szerokości kolumn etykiet i pól.
- Większe pola combobox/entry dla czytelności.
- Po otwarciu Kreator zawsze wraca na początek sekcji 1.
- Zachowane zabezpieczenia transakcyjne Kreatora: kopia, snapshot, rollback, nan/inf.

Walidacja:
- test_r9_3a5_wizard_readability.py: 3/3 PASS
- test_r9_3a4_wizard_fullscreen.py: 2/2 PASS
- test_r9_wizard2_transaction.py: 7 PASS + 3 subtests
- test_r9_wizard2_open_order.py: 1/1 PASS
- py_compile: 401/401 PASS
