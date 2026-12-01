# R9.7G — Options UI Freeze

## Cel
Zamrozić ręcznie zaakceptowany przez użytkownika stan R9.7F panelu `Opcje` bez dalszych zmian produkcyjnych.

## Zakres
- brak zmian funkcjonalnych,
- brak zmian w `caselab_ui/top_status_bar.py` względem R9.7F,
- dodany manifest SHA-256 zaakceptowanego pliku,
- dodany kontrakt regresyjny pilnujący wspólnej szerokości i wysokości trzech zakładek oraz przepływowego układu kontrolek.

## Kontrakt
1. `Narzędzia projektu`, `Siatka i przyciąganie` i `Widoczność` korzystają z tego samego obrysu `ttk.Notebook`.
2. Zmiana zakładki nie może powodować zmiany geometrii desktopu.
3. Przyciski korzystają z naturalnych szerokości i zawijają się dopiero przy realnym braku miejsca.
4. Mini3D i zaakceptowany panel generowania pozostają nietknięte.
