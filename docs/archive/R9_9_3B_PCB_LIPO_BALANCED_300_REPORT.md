# CaseLab 3D — R9.9.3B PCB/LiPo BALANCED 300

Bazowy projekt: `CaseLab3D_R9_9_3_BALANCED_300.zip` dostarczony przez użytkownika.

## Zakres
Zmiana dotyczy wyłącznie układu zakładek `PCB` i `LiPo` w `caselab_ui/tabs/hardware_tabs.py`.
Nie zmieniano ogólnej szerokości lewego panelu, modelu projektu, geometrii, callbacków ani stanów kontrolek.

## PCB
- usunięto dawny układ 8–10 kolumn,
- usunięto kolizję logiczną `row=15`, gdzie nakładały się parametry, przyciski i auto-offset,
- wszystkie kontrolki głównej sekcji mieszczą się w maksymalnie 4 kolumnach,
- opcje obrazu PCB ułożono pionowo w stałym układzie,
- przyciski i długie akcje przeniesiono do osobnych wierszy,
- status i teksty pomocnicze mają `wraplength=245`,
- skrócono tytuły LabelFrame, aby sam nagłówek nie wymuszał szerokości,
- uchwyt krawędziowy PCB zachowuje wszystkie pola i mieści się w panelu.

## LiPo
- zachowano wszystkie 39 parametrów,
- pola pogrupowano wizualnie: Położenie i wymiary / PCB i ramka / Kanał przewodów / Łapki / Klapka / Wnęka,
- brak dynamicznego reflow,
- notatka końcowa została przeniesiona pod przycisk i ograniczona do `wraplength=245`,
- pionowy scroll obsługuje zwiększoną wysokość zakładki.

## Pomiar Tk/Xvfb
- `tab_pcb.winfo_reqwidth()` = 271 px,
- główna sekcja PCB = 271 px,
- sekcja uchwytu krawędziowego PCB = 268 px,
- `tab_lipo.winfo_reqwidth()` = 271 px,
- sekcja LiPo = 271 px.

Przy viewportcie lewego panelu 300 px Canvas ma ok. 283 px użytecznej szerokości i obie zakładki mieszczą się bez poziomego przewijania.

## Testy
- dedicated PCB/LiPo layout contract: 3/3 PASS,
- targeted UI/hardware/PCB regression: 34/34 PASS,
- compileall `caselab_ui`, `caselab_runtime`, `caselab_app`: PASS,
- pytest collection bazowego ZIP: 646 testów,
- pytest collection po zmianie: 646 testów.
