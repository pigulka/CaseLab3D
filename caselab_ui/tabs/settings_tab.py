"""Budowanie zakładki Ustawienia CaseLab 3D.

Moduł zawiera wyłącznie konstruktor kontrolek. Logika parametrów, pomocy,
skrótów i callbacki pozostają w CaseLabApp.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox


def build_settings_tab(self):
    """FIX278F: Settings z pomocą kontekstową zakładki i zaznaczonego elementu."""
    parent = self.tab_settings

    header = self.blue_label_frame(parent, text="Settings — pomoc programu", padding=8)
    header.pack(fill="x", padx=6, pady=(6, 4))
    ttk.Label(
        header,
        text=(
            "Katalog skrótów klawiszowych, funkcji programu, przycisków interfejsu oraz instrukcji krok po kroku. "
            "Każda lista ma własne wyszukiwanie oraz opis zastosowania i kontekstu."
        ),
        wraplength=650,
        justify="left",
    ).pack(fill="x")

    # FIX278C: wspólny tryb czytania dla wszystkich opisów pomocy.
    self.settings_help_font_size_var = tk.IntVar(value=10)
    self.settings_help_text_widgets = []

    reading_bar = ttk.Frame(parent, padding=(6, 0, 6, 3))
    reading_bar.pack(fill="x")
    ttk.Label(reading_bar, text="Tryb czytania:").pack(side="left")
    self.settings_help_font_status_var = tk.StringVar(value="Tekst: 10 pt")
    ttk.Label(reading_bar, textvariable=self.settings_help_font_status_var, foreground="#1f4e79").pack(side="left", padx=(8, 8))

    def apply_help_font_size():
        size = max(8, min(18, int(self.settings_help_font_size_var.get())))
        self.settings_help_font_size_var.set(size)
        self.settings_help_font_status_var.set(f"Tekst: {size} pt")
        for widget in list(self.settings_help_text_widgets):
            try:
                widget.configure(font=("Segoe UI", size))
                widget.tag_configure("heading", font=("Segoe UI", size, "bold"))
                widget.tag_configure("body", font=("Segoe UI", size))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def change_help_font(delta):
        self.settings_help_font_size_var.set(self.settings_help_font_size_var.get() + delta)
        apply_help_font_size()

    ttk.Button(reading_bar, text="A−", width=4, command=lambda: change_help_font(-1)).pack(side="left", padx=(0, 3))
    ttk.Button(reading_bar, text="A+", width=4, command=lambda: change_help_font(1)).pack(side="left", padx=(0, 3))
    ttk.Button(reading_bar, text="100%", width=6, command=lambda: (self.settings_help_font_size_var.set(10), apply_help_font_size())).pack(side="left", padx=(0, 8))
    ttk.Label(reading_bar, text="Opisy są zawijane automatycznie; Ctrl+kółko zmienia rozmiar tekstu.", foreground="#666666").pack(side="left")

    settings_book = ttk.Notebook(parent)
    settings_book.pack(fill="both", expand=True, padx=6, pady=(2, 6))
    dashboard_tab = ttk.Frame(settings_book)
    shortcuts_tab = ttk.Frame(settings_book)
    functions_tab = ttk.Frame(settings_book)
    buttons_tab = ttk.Frame(settings_book)
    workflows_tab = ttk.Frame(settings_book)
    troubleshooting_tab = ttk.Frame(settings_book)
    changelog_tab = ttk.Frame(settings_book)
    program_map_tab = ttk.Frame(settings_book)
    appearance_tab = ttk.Frame(settings_book)
    settings_book.add(dashboard_tab, text="Centrum pomocy")
    settings_book.add(shortcuts_tab, text="Skróty klawiszowe")
    settings_book.add(functions_tab, text="Funkcje")
    settings_book.add(buttons_tab, text="Przyciski")
    settings_book.add(workflows_tab, text="Instrukcje krok po kroku")
    settings_book.add(troubleshooting_tab, text="Problemy i rozwiązania")
    settings_book.add(changelog_tab, text="Nowości / Historia zmian")
    settings_book.add(program_map_tab, text="Mapa programu")
    settings_book.add(appearance_tab, text="Wygląd")
    self._build_theme_settings_panel(appearance_tab)
    self.settings_help_notebook = settings_book

    shortcuts = [
        ("Projekt i edycja", "Ctrl+Z", "Cofnij ostatnią zmianę projektu", "Globalnie; w polach parametrów również"),
        ("Projekt i edycja", "Ctrl+Y", "Ponów cofniętą zmianę", "Globalnie"),
        ("Projekt i edycja", "Ctrl+Shift+Z", "Ponów cofniętą zmianę", "Alternatywa dla Ctrl+Y"),
        ("Elementy", "Ctrl+C", "Kopiuj zaznaczone otwory, napisy lub elementy edytora", "Poza aktywnym polem tekstowym"),
        ("Elementy", "Ctrl+V", "Wklej skopiowane elementy z przesunięciem", "Poza aktywnym polem tekstowym"),
        ("Elementy", "Ctrl+D", "Duplikuj zaznaczone elementy", "Poza aktywnym polem tekstowym"),
        ("Elementy", "Delete", "Usuń zaznaczony element lub zaznaczone elementy", "Podgląd albo lista elementów"),
        ("Elementy", "Enter", "Zatwierdź wartość lub uruchom domyślną akcję formularza", "Zależnie od aktywnego pola/okna"),
        ("Podgląd", "Tab", "Przejdź do następnej ściany lub panelu w pojedynczym widoku", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "Shift+Tab", "Przejdź do poprzedniej ściany lub panelu", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "1", "Wybierz FRONT", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "2", "Wybierz PANEL 1 / FRONT", "Po kliknięciu płótna; panel musi być włączony"),
        ("Podgląd", "3", "Wybierz BACK", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "4", "Wybierz PANEL 2 / BACK", "Po kliknięciu płótna; panel musi być włączony"),
        ("Podgląd", "5", "Wybierz LEFT", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "6", "Wybierz RIGHT", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "7", "Wybierz BOTTOM", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "8", "Wybierz LID", "Po kliknięciu płótna podglądu"),
        ("Podgląd", "Strzałki", "Przesuń zaznaczony element lub cały preset złożony", "Krok podstawowy; kierunek zgodny z powierzchnią"),
        ("Podgląd", "Shift+Strzałki", "Przesuń zaznaczenie większym krokiem", "Podgląd / edytor elementu"),
        ("Podgląd", "Ctrl+Strzałki", "Przesuń zaznaczenie precyzyjnym krokiem", "Podgląd / edytor elementu"),
        ("Podgląd", "Esc", "Anuluj operację, wyczyść zaznaczenie albo zamknij okno", "Znaczenie zależy od aktywnego widoku"),
        ("Podgląd", "Podwójne kliknięcie", "Otwórz ustawienia wskazanego elementu", "Na obiekcie w podglądzie lub na liście"),
        ("Podgląd — kamera", "Kółko myszy", "Powiększ lub pomniejsz widok wokół miejsca wskazanego kursorem", "Główne płótno podglądu"),
        ("Podgląd — kamera", "Spacja + LPM", "Chwilowo przesuń cały widok bez zmiany zaznaczenia ani położenia elementów", "Przytrzymaj Spację i przeciągnij lewym przyciskiem myszy"),
        ("Podgląd — kamera", "Środkowy przycisk myszy", "Przesuń cały widok podglądu", "Główne płótno podglądu"),
        ("Podgląd — kamera", self.get_shortcut_display("preview_fit_home"), "Dopasuj cały model do podglądu i wyzeruj przesunięcie", "To samo działanie co przycisk Dopasuj"),
        ("Podgląd — kamera", self.get_shortcut_display("preview_fit_alt"), "Dopasuj cały model do podglądu i wyzeruj przesunięcie", "Alternatywa dla klawisza Home"),
        ("Podgląd — kamera", "Ctrl++", "Powiększ widok o jeden krok", "Działa także z klawiszem + na klawiaturze numerycznej"),
        ("Podgląd — kamera", "Ctrl+-", "Pomniejsz widok o jeden krok", "Działa także z klawiszem − na klawiaturze numerycznej"),
        ("Podgląd — kamera", self.get_shortcut_display("preview_zoom_100"), "Ustaw dokładnie 100% skali bez zmiany przesunięcia widoku", "Nie centruje modelu"),
        ("Podgląd — kamera", self.get_shortcut_display("preview_focus"), "Wycentruj i dopasuj skalę do zaznaczonego elementu albo całej zaznaczonej grupy", "Wymaga widocznego zaznaczenia w podglądzie"),
        ("Podgląd — kamera", self.get_shortcut_display("preview_previous"), "Wróć do poprzedniego zapamiętanego kadru", "Cofa automatyczną zmianę widoku wykonaną przez Fokus lub Dopasuj"),
        ("Układ podglądu", self.get_shortcut_display("workspace_clean"), "Włącz czysty preset obszaru roboczego", "Ukrywa pomocnicze nakładki zgodnie z presetem Czysty"),
        ("Układ podglądu", self.get_shortcut_display("workspace_technical"), "Włącz techniczny preset obszaru roboczego", "Pokazuje techniczne informacje i nakładki"),
        ("Układ podglądu", self.get_shortcut_display("workspace_edit"), "Włącz preset obszaru roboczego do edycji", "Układ nastawiony na zaznaczanie i przesuwanie elementów"),
        ("Układ podglądu", self.get_shortcut_display("workspace_focus"), "Włącz lub wyłącz tryb skupienia obszaru roboczego", "Szybkie ograniczenie elementów interfejsu wokół podglądu"),
        ("Preset złożony", "Alt+R", "Obróć cały preset złożony o 90° w prawo", "Musi być zaznaczona grupa"),
        ("Preset złożony", "Alt+Shift+R", "Obróć cały preset złożony o 90° w lewo", "Musi być zaznaczona grupa"),
        ("Preset złożony", "Alt+X", "Odbij cały preset złożony w osi A", "Musi być zaznaczona grupa"),
        ("Preset złożony", "Alt+Y", "Odbij cały preset złożony w osi B", "Musi być zaznaczona grupa"),
        ("Pomoc i wyszukiwanie", "Ctrl+F", "Przejdź do pola wyszukiwania", "W oknie pomocy"),
        ("Pomoc i wyszukiwanie", "Enter", "Znajdź następny wynik", "W polu wyszukiwania"),
        ("Pomoc i wyszukiwanie", "Shift+Enter", "Znajdź poprzedni wynik", "W wyszukiwaniu ustawień"),
        ("OpenSCAD", "F5", "Szybki podgląd modelu", "W aktywnym oknie OpenSCAD"),
        ("OpenSCAD", "F6", "Pełne renderowanie przed eksportem STL", "W aktywnym oknie OpenSCAD"),
        ("OpenSCAD", "F11", "Przełącz widok zależności", "W aktywnym oknie OpenSCAD"),
        ("Standardowe pola", "Ctrl+C / Ctrl+V / Ctrl+X", "Kopiuj, wklej lub wytnij tekst", "Gdy aktywne jest pole tekstowe"),
        ("Standardowe pola", "Tab / Shift+Tab", "Następne lub poprzednie pole formularza", "Gdy fokus jest w formularzu"),
        ("Standardowe pola", "Spacja", "Przełącz zaznaczenie opcji", "Checkbox lub aktywny przycisk"),
    ]
    self.settings_keyboard_shortcuts = list(shortcuts)

    functions = [
        ("Projekt", "Nowy / Otwórz / Zapisz", "Tworzenie, wczytywanie i zapisywanie projektu CaseLab wraz z parametrami i elementami.", "Pliki projektu .caselab.json"),
        ("Projekt", "Auto-backup", "Tworzy kopie bezpieczeństwa projektu w katalogu backups.", "Uruchamiany po zmianach zgodnie z ustawieniami programu"),
        ("Geometria", "Obudowa prostokątna", "Definiuje szerokość, głębokość, wysokość, dno, dach i grubości ścian.", "Zakładka Obudowa"),
        ("Geometria", "Obudowa okrągła", "Tworzy korpus i pokrywkę o geometrii kołowej.", "Tryb obudowy okrągłej"),
        ("Geometria", "Dwie połówki", "Dzieli obudowę na BODY i LID z piórem, rowkiem i zatrzaskami.", "Tryb dwóch połówek"),
        ("Panele", "Panel FRONT", "Konfiguruje wsuwany panel przedni, kieszeń, szyny, belkę i luzy.", "Zakładka Panele"),
        ("Panele", "Panel BACK", "Konfiguruje wsuwany panel tylny niezależnie od panelu FRONT.", "Zakładka Panele"),
        ("Panele", "Kopiowanie FRONT ↔ BACK", "Kopiuje ustawienia panelu pomiędzy stroną przednią i tylną.", "Narzędzia paneli"),
        ("Otwory", "Biblioteka presetów", "Dodaje gotowe otwory i wycięcia dla złączy, przycisków, LED oraz elementów panelowych.", "Zakładka Otwory"),
        ("Otwory", "Preset złożony", "Tworzy grupę kilku powiązanych wycięć i otworów montażowych.", "Biblioteka presetów złożonych"),
        ("Otwory", "Generator radialny", "Rozmieszcza otwory na okręgu z opcjonalnym otworem centralnym.", "Generator otworów na okręgu"),
        ("Otwory", "Seria i siatka kopii", "Powiela pojedyncze elementy lub całe grupy liniowo albo w rzędach i kolumnach.", "Narzędzia duplikowania"),
        ("Otwory", "Transformacje grup", "Przesuwa, obraca i odbija cały preset złożony bez rozjeżdżania części.", "Edycja presetów złożonych"),
        ("Otwory", "Wyrównanie grup", "Wyrównuje wiele grup oraz ustawia równe lub dokładne odstępy.", "Wyrównanie wielu grup"),
        ("PCB", "Płytka PCB", "Definiuje rozmiar, grubość, położenie i podgląd płytki wewnątrz obudowy.", "Zakładka PCB"),
        ("PCB", "Obraz PCB", "Kalibruje, skaluje, obraca i nakłada obraz płytki na podgląd.", "Narzędzia obrazu PCB"),
        ("PCB", "Słupki i mocowania", "Dodaje słupki, klipsy i otwory montażowe dla PCB.", "Zakładka PCB / mocowania"),
        ("TFT", "Okno wyświetlacza", "Tworzy otwór, ramkę oraz niezależne słupki wyświetlacza w pokrywce.", "Zakładka TFT"),
        ("LID", "Słupki i otwory LID", "Dodaje i przesuwa niezależne elementy montażowe pokrywki.", "Zakładka Pokrywka"),
        ("LiPo", "Wnęka akumulatora", "Tworzy komorę LiPo z luzem, ściankami i otworami przewodów.", "Zakładka LiPo"),
        ("LiPo", "Klapka serwisowa", "Generuje klapkę, gniazda śrub i wycięcie dostępowe.", "Zakładka LiPo"),
        ("Napisy", "Teksty i etykiety", "Dodaje tekst wypukły lub wklęsły na wybranej powierzchni.", "Zakładka Napisy"),
        ("Podgląd", "Widok pojedynczy", "Pokazuje jedną ścianę albo panel i umożliwia przełączanie Tab oraz klawiszami 1–8.", "Płótno podglądu"),
        ("Podgląd", "Widok assembly", "Pokazuje całe złożenie z niezależnymi przełącznikami widoczności części.", "Zakładka Podgląd"),
        ("Podgląd", "Przeciąganie elementów", "Przesuwa wybrane elementy myszą bez przypadkowego przełączania zakładki.", "Płótno podglądu"),
        ("Podgląd", "Liniał A–B", "Mierzy odległość pomiędzy wskazanymi punktami podglądu.", "Narzędzia podglądu"),
        ("Eksport", "Wybór części STL", "Wybiera pojedyncze części, dwie części albo wiele osobnych brył do jednego STL.", "Podgląd → Części do OpenSCAD / STL"),
        ("Eksport", "Assembly vs wybrane", "Rozdziela widoczność złożenia od zestawu części przeznaczonych do eksportu.", "Podgląd i Eksport"),
        ("Eksport", "Generowanie SCAD", "Buduje parametryczny plik OpenSCAD dla aktualnego projektu.", "Zakładka Eksport"),
        ("Eksport", "Generowanie STL", "Renderuje wybrane części do pliku lub zestawu plików STL.", "Zakładka Eksport / OpenSCAD"),
        ("Eksport", "PNG i galeria", "Tworzy obrazy kontrolne modelu oraz galerię HTML.", "Zakładka Eksport"),
        ("Kontrola", "Cofnij / Ponów", "Przywraca poprzednie wartości pól, pozycje i operacje na elementach.", "Globalnie"),
        ("Kontrola", "Audyt kolizji", "Sprawdza wybrane zależności geometryczne i potencjalne kolizje.", "Uruchamiany ręcznie"),
    ]
    self.settings_functions_catalog = list(functions)

    buttons = [
        ("Projekt", "Nowy", "Rozpoczyna nowy projekt z ustawieniami domyślnymi.", "Główny pasek"),
        ("Projekt", "Otwórz", "Wczytuje zapisany projekt CaseLab.", "Główny pasek"),
        ("Projekt", "Zapisz", "Zapisuje bieżący projekt w aktualnym pliku.", "Główny pasek"),
        ("Projekt", "Zapisz jako", "Zapisuje projekt pod nową nazwą lub w nowej lokalizacji.", "Menu / pasek projektu"),
        ("Edycja", "Cofnij", "Cofa ostatnią operację lub zmianę parametru.", "Główny pasek"),
        ("Edycja", "Ponów", "Ponawia wcześniej cofniętą operację.", "Główny pasek"),
        ("Podgląd", "Tab ▶", "Przechodzi do następnego widoku w cyklu 0 AUTO–8 LID.", "Górny pasek podglądu"),
        ("Podgląd", "◀ Shift+Tab", "Przechodzi do poprzedniego widoku w cyklu, także AUTO.", "Górny pasek podglądu"),
        ("Podgląd", "Body / Lid / Fr / Bk / L / R", "Włącza lub wyłącza widoczność odpowiednich części w assembly.", "Pasek widoczności"),
        ("Podgląd", "Dopasuj", "Dopasowuje model do dostępnego obszaru podglądu.", "Narzędzia podglądu"),
        ("Podgląd", "Reset widoku", "Przywraca domyślny zoom i przesunięcie podglądu.", "Narzędzia podglądu"),
        ("Podgląd", "Liniał", "Włącza pomiar odległości pomiędzy punktami A i B.", "Narzędzia podglądu"),
        ("Podgląd", "Wyczyść Liniał / A-B", "Usuwa bieżące pomiary z podglądu.", "Menu kontekstowe liniału"),
        ("Otwory", "Dodaj", "Dodaje nowy otwór lub wycięcie z aktualnych pól.", "Edycja otworu"),
        ("Otwory", "Aktualizuj", "Zapisuje zmienione parametry zaznaczonego elementu.", "Edycja otworu"),
        ("Otwory", "Usuń", "Usuwa zaznaczony element lub grupę.", "Edycja otworu / lista"),
        ("Otwory", "Duplikuj", "Tworzy kopię zaznaczonego elementu z przesunięciem.", "Edycja otworu"),
        ("Otwory", "Wyczyść pola", "Czyści formularz edycji bez usuwania elementów projektu.", "Edycja otworu"),
        ("Presety", "Ulubione", "Pokazuje lub filtruje presety oznaczone jako ulubione.", "Biblioteka otworów"),
        ("Presety", "Generator otworów na okręgu", "Otwiera formularz rozmieszczenia otworów radialnych.", "Preset złożony / rozstaw śrub"),
        ("Presety", "Obrót 90°", "Obraca cały zaznaczony preset złożony.", "Transformacja całego presetu"),
        ("Presety", "Lustro A / B", "Odbija cały preset złożony względem wskazanej osi.", "Transformacja całego presetu"),
        ("Presety", "Seria kopii…", "Tworzy liniowy ciąg kopii całej grupy.", "Transformacja całego presetu"),
        ("Presety", "Siatka kopii…", "Tworzy rzędy i kolumny kopii całej grupy.", "Transformacja całego presetu"),
        ("Presety", "Wyrównaj / Rozmieść", "Wyrównuje lub równomiernie rozmieszcza kilka grup.", "Wyrównanie wielu grup"),
        ("Napisy", "Dodaj napis", "Dodaje tekst do wybranej powierzchni.", "Zakładka Napisy"),
        ("Napisy", "Aktualizuj napis", "Zapisuje zmiany zaznaczonego napisu.", "Zakładka Napisy"),
        ("Napisy", "Usuń napis", "Usuwa zaznaczony tekst.", "Zakładka Napisy"),
        ("PCB", "Wczytaj obraz PCB", "Wybiera obraz płytki używany jako warstwa referencyjna.", "Zakładka PCB"),
        ("PCB", "Kalibruj", "Ustawia skalę obrazu PCB na podstawie wskazanego wymiaru.", "Narzędzia obrazu PCB"),
        ("STL", "Wybór części STL…", "Otwiera wybór ścian, paneli i dodatków przeznaczonych do OpenSCAD/STL.", "Podgląd"),
        ("TFT", "Otwórz samą ramkę w OpenSCAD", "Generuje i otwiera wyłącznie wciskaną ramkę wyświetlacza jako osobny model.", "TFT → Ramka wyświetlacza wciskana"),
        ("TFT", "Otwórz testowy narożnik w OpenSCAD", "Pokazuje mały fragment narożnika rzeczywistej ramki do sprawdzenia luzu, tulei, rancika i wypustek bez drukowania całej części.", "TFT → Ramka wyświetlacza wciskana → Kontrola pasowania"),
        ("TFT", "Eksportuj testowy narożnik STL", "Eksportuje mały narożnik ramki jako próbny STL oszczędzający czas i filament.", "TFT → Ramka wyświetlacza wciskana → Kontrola pasowania"),
        ("TFT", "Otwórz prosty odcinek testowy w OpenSCAD", "Pokazuje regulowany prosty fragment profilu ramki z tuleją, kołnierzem, rancikiem i wypustką blokującą.", "TFT → Ramka wyświetlacza wciskana → Kontrola pasowania"),
        ("TFT", "Eksportuj prosty odcinek testowy STL", "Eksportuje regulowany prosty odcinek ramki do szybkiej próby pełnego profilu i zatrzasku.", "TFT → Ramka wyświetlacza wciskana → Kontrola pasowania"),
        ("TFT", "Eksportuj samą ramkę STL", "Tworzy osobny plik STL zawierający tylko wciskaną ramkę wyświetlacza.", "TFT → Ramka wyświetlacza wciskana"),
        ("STL", "Zapamiętaj wybór", "Zapisuje zestaw części bez przełączania widoku i eksportu.", "Okno wyboru części"),
        ("STL", "Pokaż wybrane w OpenSCAD", "Otwiera podgląd wybranych części jako osobnych brył.", "Okno wyboru części"),
        ("STL", "Ustaw do eksportu STL", "Ustawia wybrane części jako aktywny zestaw eksportowy.", "Okno wyboru części"),
        ("STL", "Eksport: Assembly", "Przełącza eksport na całe złożenie.", "Podgląd → Części do OpenSCAD / STL"),
        ("STL", "Eksport: Wybrane części", "Przełącza eksport na zapamiętany zestaw osobnych brył.", "Podgląd → Części do OpenSCAD / STL"),
        ("Eksport", "Generuj SCAD", "Tworzy plik OpenSCAD z aktualnych parametrów.", "Zakładka Eksport"),
        ("Eksport", "Otwórz OpenSCAD", "Uruchamia OpenSCAD z wygenerowanym modelem.", "Zakładka Eksport"),
        ("Eksport", "Generuj STL", "Uruchamia renderowanie i zapis pliku STL.", "Zakładka Eksport"),
        ("Eksport", "Szybki eksport", "Generuje podstawowy zestaw wyników bez pełnego pakietu.", "Zakładka Eksport"),
        ("Eksport", "Paczka do druku", "Tworzy komplet plików potrzebnych do wydruku projektu.", "Zakładka Eksport"),
        ("Settings", "Wyczyść", "Czyści filtr aktywnej listy pomocy.", "Settings"),
        ("Settings", "Kopiuj listę", "Kopiuje aktualny katalog do schowka jako tekst.", "Settings"),
        ("Pomoc", "? Pomoc dla bieżącej zakładki", "Otwiera opis, procedurę, skróty, przyciski i typowe problemy dopasowane do aktualnej zakładki.", "Główny pasek zakładek"),
        ("Pomoc", "Pomoc dla zaznaczonego elementu", "Pokazuje opis, operacje, skróty i typowe problemy dopasowane do konkretnego elementu zaznaczonego w podglądzie.", "Okno pomocy kontekstowej"),
        ("Pomoc", "Dostępne akcje…", "Otwiera panel funkcji możliwych do wykonania na aktualnie zaznaczonym elemencie, bez ręcznego szukania właściwej zakładki.", "Pomoc zaznaczonego elementu"),
        ("Zaznaczenie", "Szybkie akcje zaznaczenia", "Pokazuje w głównym menu Zaznaczenie najważniejsze operacje pasujące do aktualnie zaznaczonego elementu. Polecenia zmieniają się automatycznie po zmianie zaznaczenia.", "Zaznaczenie → Szybka akcja 1/2"),
        ("Zaznaczenie", "Właściwości zaznaczenia", "Pokazuje w głównym menu Zaznaczenie typ, powierzchnię, pozycję, numer i grupę aktualnie wybranego elementu. Polecenie Kopiuj właściwości zapisuje opis do schowka.", "Zaznaczenie → Właściwości / Kopiuj właściwości"),
        ("Zaznaczenie", "Edytuj pozycję…", "Otwiera małe okno dokładnej edycji współrzędnych zaznaczonego otworu, napisu, panelu lub PCB. Dla presetu złożonego przesuwa całą grupę bez zmiany rozstawu elementów.", "Zaznaczenie → Edytuj dokładną pozycję…"),
    ]
    self.settings_buttons_catalog = list(buttons)

    workflows = [
        ("Projekt", "Nowy projekt", "1. Kliknij Nowy. 2. Ustaw typ obudowy i wymiary. 3. Zapisz projekt. 4. Dodaj elementy.", "Gotowy plik projektu z bazową geometrią"),
        ("Obudowa", "Obudowa prostokątna", "1. Otwórz Obudowa. 2. Ustaw W/D/H. 3. Ustaw dno, dach i ściany. 4. Sprawdź podgląd.", "Korpus o zadanych wymiarach"),
        ("Obudowa", "Tryb dwóch połówek", "1. Włącz dwie połówki. 2. Ustaw podział BODY/LID. 3. Ustaw pióro, rowek i luzy. 4. Dodaj zatrzaski.", "Rozdzielone BODY i LID gotowe do eksportu"),
        ("Panele", "Panel FRONT", "1. Włącz panel FRONT. 2. Ustaw grubość i luz. 3. Ustaw kieszeń, szyny i belkę. 4. Dodaj wycięcia panelu.", "Wsuwany panel przedni dopasowany do obudowy"),
        ("Panele", "Panel BACK", "1. Włącz panel BACK. 2. Ustaw jego pozycję i luz. 3. Skonfiguruj prowadnice. 4. Dodaj otwory lub skopiuj ustawienia.", "Niezależny panel tylny"),
        ("Otwory", "Pojedynczy otwór", "1. Wybierz powierzchnię. 2. Wybierz kształt. 3. Ustaw X/Y/Z i rozmiar. 4. Kliknij Dodaj.", "Nowy otwór przypisany do wskazanej powierzchni"),
        ("Otwory", "Preset złożony", "1. Wybierz preset. 2. Ustaw punkt bazowy. 3. Dodaj grupę. 4. Przesuwaj, obracaj lub odbijaj jako całość.", "Spójna grupa wycięć i otworów montażowych"),
        ("Otwory", "Generator radialny", "1. Otwórz generator. 2. Podaj liczbę otworów. 3. Ustaw średnicę okręgu i otworu. 4. Zatwierdź.", "Otwory równomiernie rozmieszczone na okręgu"),
        ("Otwory", "Seria kopii", "1. Zaznacz element lub grupę. 2. Otwórz Seria kopii. 3. Ustaw liczbę i przesunięcie. 4. Zatwierdź.", "Liniowy ciąg niezależnych kopii"),
        ("Otwory", "Siatka kopii", "1. Zaznacz grupę. 2. Otwórz Siatka kopii. 3. Ustaw rzędy, kolumny i odstępy. 4. Zatwierdź.", "Regularna siatka osobnych grup"),
        ("PCB", "Dodanie PCB", "1. Otwórz PCB. 2. Ustaw wymiary i grubość. 3. Ustaw pozycję Z. 4. Dodaj słupki lub klipsy.", "Płytka osadzona i widoczna w obudowie"),
        ("PCB", "Kalibracja obrazu PCB", "1. Wczytaj obraz. 2. Wskaż wymiar odniesienia. 3. Ustaw skalę i obrót. 4. Dopasuj pozycję.", "Obraz referencyjny zgodny z wymiarami PCB"),
        ("LID", "Okno wyświetlacza", "1. Włącz okno. 2. Ustaw W/H i pozycję. 3. Ustaw ramkę. 4. Ustaw niezależne słupki.", "Wycięcie i mocowanie wyświetlacza w LID"),
        ("LiPo", "Wnęka i klapka", "1. Włącz LiPo. 2. Ustaw wymiary ogniwa i luz. 3. Ustaw ściany wnęki. 4. Włącz klapkę i śruby.", "Komora akumulatora z dostępem serwisowym"),
        ("Podgląd", "Praca w pojedynczym widoku", "1. Kliknij płótno. 2. Użyj Tab lub 1–8. 3. Kliknij element. 4. Dwuklik otwiera jego ustawienia.", "Szybka edycja konkretnej ściany lub panelu"),
        ("Eksport", "Pojedyncza część STL", "1. Otwórz Wybór części STL. 2. Zaznacz jedną część. 3. Ustaw do eksportu. 4. Generuj STL.", "Jeden STL zawierający wybraną część"),
        ("Eksport", "Wiele osobnych brył w jednym STL", "1. Zaznacz kilka części. 2. Ustaw odstęp. 3. Wybierz Wybrane części. 4. Generuj STL.", "Jeden STL z rozdzielnymi bryłami do funkcji Split to objects"),
        ("Eksport", "Wszystkie części osobno", "1. Otwórz Paczka do druku. 2. Wybierz komplet części. 3. Uruchom generowanie. 4. Sprawdź katalog wynikowy.", "Oddzielne pliki STL dla każdej części"),
        ("OpenSCAD", "Kontrola przed eksportem", "1. Generuj SCAD. 2. Otwórz OpenSCAD. 3. Naciśnij F5. 4. Przed STL użyj F6.", "Zweryfikowany model gotowy do renderowania"),
        ("Bezpieczeństwo", "Cofnięcie nieudanej operacji", "1. Naciśnij Ctrl+Z. 2. Sprawdź podgląd. 3. W razie potrzeby powtórz. 4. Ctrl+Y przywraca zmianę.", "Powrót do poprzedniego stanu projektu"),
    ]
    self.settings_workflows_catalog = list(workflows)

    troubleshooting = [
        ("Uruchamianie", "Program nie uruchamia się", "Sprawdź najnowszy plik CaseLab3D_*.pyw i log CaseLab3D_LOG. Uruchom także z pliku URUCHOM_CASELAB.bat.", "W logu odszukaj pierwszy Traceback i ostatnią linię błędu."),
        ("Uruchamianie", "Brak biblioteki Pythona", "Uruchom BUILD_CASELAB3D_EXE.bat albo doinstaluj wskazany moduł do używanego interpretera Pythona.", "Nie instaluj biblioteki do innej wersji Pythona niż ta, która uruchamia CaseLab."),
        ("Projekt", "Zmiany nie zostały zapisane", "Użyj Zapisz lub Zapisz jako i sprawdź nazwę bieżącego projektu na pasku programu.", "Auto-backup nie zastępuje świadomego zapisu wersji roboczej."),
        ("Projekt", "Projekt otwiera się z dawnymi ustawieniami", "Sprawdź, czy został otwarty właściwy plik .caselab.json i czy nie wybrano kopii z katalogu backups.", "Porównaj datę modyfikacji i pełną ścieżkę pliku."),
        ("Podgląd", "Kliknięcie wybiera niewłaściwy element", "Przełącz na pojedynczy widok właściwej ściany lub panelu i ponownie kliknij obiekt.", "Tab oraz klawisze 1–8 pomagają ograniczyć wybór do konkretnej powierzchni."),
        ("Podgląd", "Zakładka przeskakuje podczas pracy", "Do samego zaznaczania użyj pojedynczego kliknięcia. Dwuklik świadomie otwiera ustawienia elementu.", "Podczas przeciągania zakładka nie powinna się automatycznie zmieniać."),
        ("Podgląd", "Tab nie przełącza ścian", "Najpierw kliknij płótno podglądu, aby przenieść na nie fokus.", "W polach formularza Tab nadal służy do przechodzenia między polami."),
        ("Podgląd", "Strzałki wpisują tekst zamiast przesuwać", "Kliknij element na płótnie lub wybierz go na liście, a następnie wróć fokusem do podglądu.", "Aktywne pole tekstowe przejmuje klawisze strzałek."),
        ("Otwory", "Preset złożony rozjeżdża się", "Upewnij się, że elementy mają ten sam identyfikator grupy i przesuwaj grupę po zaznaczeniu dowolnej jej części.", "Strzałki, obrót, lustro i przeciąganie powinny obejmować całą grupę."),
        ("Otwory", "Nie można obrócić lub odbić presetu", "Zaznacz część należącą do presetu złożonego, a następnie użyj przycisków transformacji albo Alt+R / Alt+X / Alt+Y.", "Operacje nie działają dla zwykłego pojedynczego otworu bez grupy."),
        ("Panele", "Panel nie pasuje do kieszeni", "Sprawdź grubość panelu, luz, pozycję kieszeni, szyny i belkę osobno dla FRONT oraz BACK.", "Panel i kieszeń mają niezależne pozycje; nie przesuwają się automatycznie razem."),
        ("Panele", "Otwór panelu pojawia się na ścianie", "Sprawdź przypisaną powierzchnię elementu: panel_front lub panel_back zamiast front/back.", "Preset dodany do panelu powinien pozostać przypisany do panelu."),
        ("PCB", "Obraz PCB ma złą skalę", "Ponownie wykonaj kalibrację na znanym wymiarze i sprawdź jednostki, obrót oraz kadrowanie.", "Najlepiej kalibrować na możliwie długim, pewnym wymiarze płytki."),
        ("PCB", "PCB lub słupki wychodzą poza obudowę", "Sprawdź wymiary PCB, pozycję X/Y/Z oraz wysokość słupków względem wewnętrznej przestrzeni.", "Użyj pojedynczego widoku i przekroju do kontroli położenia."),
        ("LiPo", "Wnęka LiPo koliduje z PCB", "Przesuń wnękę lub PCB, zmniejsz marginesy albo zmień wysokość Z płytki.", "Kontroluj jednocześnie klapkę, słupki PCB i drogę przewodów."),
        ("OpenSCAD", "OpenSCAD otwiera stary model", "Wygeneruj SCAD ponownie i sprawdź, czy otwierany jest plik z aktualnego katalogu wynikowego.", "Zamknij wcześniejsze okno OpenSCAD, jeśli wskazuje inny plik."),
        ("OpenSCAD", "Podgląd F5 jest poprawny, ale STL błędny", "Przed eksportem wykonaj pełne renderowanie F6 i dopiero potem zapisz STL.", "F5 jest podglądem; F6 oblicza rzeczywistą geometrię CSG."),
        ("STL", "Eksportuje się inny zestaw części", "Sprawdź wskaźnik trybu: Assembly albo Wybrane części. Następnie otwórz Wybór części STL i zapamiętaj zestaw.", "Widoczność assembly jest niezależna od wyboru części do eksportu."),
        ("STL", "Wiele części zlało się w jeden obiekt", "Zwiększ odstęp między częściami w oknie wyboru STL i ponownie wygeneruj plik.", "Bryły nie mogą się dotykać, jeśli slicer ma je rozdzielić na obiekty."),
        ("STL", "Slicer nie rozdziela wspólnego STL", "Użyj funkcji Rozdziel na obiekty / Split to objects / Separate shells.", "Gdy slicer nadal nie rozdziela, wygeneruj części jako osobne pliki STL."),
        ("Eksport", "Generowanie trwa zbyt długo", "Do kontroli używaj szybkiego podglądu, a pełny render uruchamiaj dopiero przed finalnym STL.", "Duża liczba otworów, tekstów i zaokrągleń znacząco wydłuża F6."),
        ("Cofnij/Ponów", "Cofnij nie daje oczekiwanego efektu", "Naciskaj Ctrl+Z pojedynczo i obserwuj podgląd po każdym kroku.", "Historia parametrów i historia operacji elementów mogą zawierać kilka kolejnych wpisów."),
        ("Interfejs", "Nie widać dolnych przycisków", "Powiększ okno, przewiń aktywną sekcję lub zmniejsz skalowanie systemowe interfejsu.", "Niektóre sekcje mają własny pionowy pasek przewijania."),
        ("Diagnostyka", "Błąd pojawia się ponownie", "Do zgłoszenia dołącz najnowszy CaseLab3D_LOG oraz nazwę używanej wersji FIX.", "Najważniejszy jest pełny Traceback i czynność wykonana tuż przed błędem."),
    ]
    self.settings_troubleshooting_catalog = list(troubleshooting)

    # FIX278W181: zbiorcza historia najważniejszych dużych etapów rozwoju.
    changelog = [
        ("W520", "Interfejs", "Responsywny układ głównego okna", "Separator edytor/podgląd zachowuje proporcję po zmianie rozmiaru, pilnuje minimalnych szerokości obu paneli, scala zdarzenia Configure i dostosowuje padding bez drgań układu."),
        ("W270", "Projekt", "Centrum projektu", "Nowy pulpit zbiera w jednym oknie stan zapisu, Model 3D, walidację złożenia, gotowość wydania, konfiguracje, rewizje, historię wydruków, pilne komunikaty i szybkie działania."),
        ("W230", "Produkcja", "Rejestr wydruków i jakości", "Projektowa historia fizycznych wydruków: materiał, drukarka, planowane i rzeczywiste zużycie/czas, jakość, dopasowanie, notatki montażowe, wykrywanie starszej geometrii oraz raport TXT/CSV."),
        ("W250", "Montaż", "Cyfrowy prototyp montażowy", "Interaktywny widok eksplodowany 2.5D, krokowe składanie, automatyczne odtwarzanie, wybór elementów, kontrola złożenia oraz eksport SVG i raportu."),
        ("W340", "Architektura", "Preview Scheduler", "Centralne kolejkowanie odświeżeń podglądu, łączenie wielu żądań w jeden render, blokada ponownego wejścia oraz panel diagnostyki wydajności."),
        ("W360", "Architektura", "Validation Services", "Wspólny model ValidationIssue/ValidationReport, niezależne serwisy walidacji projektu, złożenia i wyników geometrii oraz Centrum walidacji W360. Istniejące reguły pozostają backendem, bez zmiany progów i geometrii."),
        ("W370", "Architektura", "UI Modules — etap 1", "Menu Narzędzia MEGA, diagnostyka podglądu i Centrum walidacji zostały przeniesione do niezależnych modułów caselab_ui bez zmiany wyglądu ani działania."),
        ("W390", "Architektura", "Event Bus", "Nowa magistrala zdarzeń publikuje operacje otworów, zapisu/odczytu, SCAD i walidacji. Dodano diagnostykę subskrypcji i historii zdarzeń bez zmiany geometrii ani zachowania dotychczasowych modułów."),
        ("W410", "Architektura", "Command Layer", "Centralny CommandDispatcher obsługuje operacje otworów, zapisu, odczytu, SCAD i walidacji: wspólny wynik, pomiar czasu, historia, zdarzenia started/completed/failed oraz Diagnostyka komend W410."),
        ("W400", "Architektura", "Shared Desktop/Web Core", "Dodano wspólne API JSON bez Tkintera dla desktopu i serwera webowego: normalizacja projektu, walidacja, katalog i instancjonowanie presetów oraz generowanie SCAD przez ten sam rdzeń."),
        ("W380", "Architektura", "ProjectController", "Nowy centralny kontroler koordynuje ProjectModel, operacje otworów, repozytorium projektu, generowanie SCAD i walidacje. Dotychczasowe atrybuty pozostają warstwą zgodności, bez zmiany geometrii i interfejsu."),
        ("W261", "Interfejs", "Narzędzia MEGA w menu statusu", "Model 3D, Złożenie, Plan druku, Produkcja, Rejestr druku, Montaż, Prototyp i Dokumentacja techniczna zostały zebrane w jednym rozwijanym menu na pasku statusu, dzięki czemu główny pasek sterowania odzyskał miejsce."),
        ("W280", "Edycja", "Centrum edycji grupowej SMART", "Nowa macierz zaznaczenia, transformacje wielu otworów i napisów, skalowanie rozmieszczenia, wyrównanie, równomierne rozmieszczanie, zbiorcze nazwy/stany oraz kopiowanie geometrii i stylu z elementu wzorcowego. Wszystko jako jeden krok Cofnij."),
        ("W300", "Presety", "Rozszerzona biblioteka presetów PRO", "Pełnoekranowa biblioteka kategorii i podkategorii z licznikami, wyszukiwaniem po tagach, filtrami źródła i typu, szczegółami, ulubionymi, historią użycia, kopiowaniem do USER, edycją metadanych oraz dużym pakietem nowych presetów wyświetlaczy, czujników, audio, zasilania, sterowania, wentylacji i mocowań."),
        ("W290", "Edycja CAD", "Inteligentne więzy i relacje", "Projektowe relacje nadrzędny–podrzędny dla otworów i napisów: podążanie z offsetem, wyrównanie osi, wspólny środek, wspólne Z, odbicie lustrzane, kotwice PCB/LiPo/paneli/wyświetlacza, wykrywanie cykli i konfliktów oraz automatyczne przeliczanie przy zmianie projektu."),
        ("W260", "Dokumentacja", "Dokumentacja techniczna projektu", "Automatyczne karty części, zestaw wymiarów, BOM mechaniczny, widoki techniczne SVG, raport serwisowy oraz eksport TXT/HTML/CSV do druku lub archiwizacji."),
        ("W240", "Montaż", "Interaktywna instrukcja montażu", "Dynamiczna kolejność składania zależna od aktywnych części, checklista z postępem zapisywanym w projekcie, automatyczne unieważnianie po zmianie konstrukcji oraz eksport TXT/HTML."),
        ("W221", "Produkcja", "Harmonogram wielu drukarek", "Automatyczny podział pojedynczych części i kopii między wiele drukarek z różnymi stołami, prędkościami i opóźnieniami startu; wyliczanie terminu zakończenia, zajętości maszyn i elementów nieprzydzielonych."),
        ("W210", "Druk", "Plan druku i materiałów", "Szacowanie filamentu, czasu, kosztów, liczby płyt roboczych i kolejności drukowania na podstawie rzeczywistych objętości STL z Model 3D."),
        ("W200", "Konfiguracje", "Ranking jakości konfiguracji", "Techniczna punktacja 0–100, klasy A+–E, porównywanie jakości walidacji i wybór najlepszego sprawdzonego wariantu bez arbitralnego premiowania rozmiaru."),
        ("W190", "Konfiguracje", "Zbiorcza walidacja konfiguracji", "Jednoczesna kontrola bieżącego projektu i wszystkich K001/K002 z zapisanym odciskiem SHA-256 i wykrywaniem nieaktualnych wyników."),
        ("W181", "Settings", "Historia zmian w programie", "Dodano osobną, przeszukiwalną listę najważniejszych aktualizacji bezpośrednio w Settings."),
        ("W180", "Konfiguracje", "Macierz i scalanie konfiguracji", "Porównywanie wielu konfiguracji w jednej macierzy oraz kopiowanie tylko wybranych obszarów, np. LiPo, PCB, paneli, otworów lub napisów."),
        ("W170", "Konfiguracje", "Wiele konstrukcji w jednym projekcie", "Zapisywanie, stosowanie, aktualizowanie i porównywanie kompletnych konfiguracji wewnątrz jednego pliku projektu."),
        ("W160", "Wydania", "Gałęzie i zatwierdzenia", "Porównywanie dwóch rewizji, oznaczanie zatwierdzonego wydania oraz tworzenie niezależnej gałęzi roboczej ze snapshotu."),
        ("W150", "Wydania", "Zarządzanie rewizjami projektu", "Numerowane wydania R001, R002 itd., snapshot projektu, zasoby PCB, dokumentacja, manifest SHA-256 i porównanie z bieżącym projektem."),
        ("W140", "Dokumentacja", "Dokumentacja wydania projektu", "Raport TXT/JSON, SHA-256 projektu, status wydania, aktywne części, zaakceptowane ostrzeżenia oraz integracja z Paczką do druku."),
        ("W133", "Walidacja złożenia", "Akceptowane ostrzeżenia po wydruku", "Projektowe potwierdzanie ostrzeżeń sprawdzonych fizycznym wydrukiem z automatycznym unieważnieniem po zmianie parametrów."),
        ("W132", "Walidacja złożenia", "Precyzyjne układy współrzędnych", "Poprawiono ocenę paneli, stref PCB, wolnego środka panelu i pionowego luzu LiPo względem rzeczywistej geometrii OpenSCAD."),
        ("W131", "Walidacja złożenia", "Aktywne wyniki i bezpieczne korekty", "Przejście do parametrów i obszarów modelu, znaczniki problemów oraz zbiorcze poprawki jako jeden krok Cofnij."),
        ("W130", "Walidacja złożenia", "Funkcjonalna kontrola montażu", "Analiza BODY/LID, pióra i rowka, zatrzasków, paneli, PCB, LiPo i wyświetlacza wraz z raportem gotowości złożenia."),
        ("W121", "Geometria", "Naprawa kieszeni zatrzasków", "Usunięto cztery klastry non-manifold w górnej połówce przez kontrolowane zachodzenie kieszeni na kanał rowka."),
        ("W120", "Geometria", "Naprawa geometrii połówek", "Wtopienie pióra w BODY usunęło 69 krawędzi wielokrotnych dolnej połówki; poprawiono również położenie geometrii zatrzasków."),
        ("W110", "Diagnostyka 3D", "Lokalizacja problemów topologii", "Grupowanie krawędzi w klastry, współrzędne XYZ, przypisanie do obszaru, Pokaż problem oraz diagnostyczny STL ze znacznikami."),
        ("W102", "Diagnostyka 3D", "Inteligentna klasyfikacja topologii", "Rozróżnianie błędu, ostrzeżenia i czystej siatki na podstawie brzegów, udziału krawędzi wielokrotnych i stabilności tolerancji."),
        ("W101", "Diagnostyka 3D", "Postęp i blokada Model 3D", "Modalne okno postępu, aktualna część, czas etapu, blokada edycji i bezpieczne anulowanie procesu OpenSCAD."),
        ("W100", "Diagnostyka 3D", "Walidacja geometrii i druku", "Generowanie kontrolnych STL, analiza siatki, wymiarów, objętości, powierzchni, masy oraz zbiorczy status gotowości do druku."),
        ("W90", "Odzyskiwanie", "Centrum odzyskiwania projektu", "Jedno miejsce dla autosave i kopii, walidacja, porównanie, przywracanie, zasoby PCB i sprzątanie uszkodzonych wpisów."),
        ("W84–W86", "Edycja", "Spójny commit formularzy", "Ochrona niezastosowanych zmian otworów i napisów przy zapisie, eksporcie, zmianie zaznaczenia i operacjach; jeden logiczny krok Cofnij."),
        ("W82–W83", "Eksport", "Bramka gotowości eksportu", "Kontrola błędów i ostrzeżeń przed STL/PNG/Paczką do druku, pełny odcisk stanu projektu i ponowna kontrola przed renderem."),
        ("W72–W75", "Paczka do druku", "Manifest i samoweryfikacja", "SHA-256 wszystkich plików, status paczki, weryfikator Python/PowerShell, kontrola ścieżek i praca na nośniku tylko do odczytu."),
        ("W62–W71", "OpenSCAD / eksport", "Transakcyjny i bezpieczny eksport", "Folder roboczy, unikalne nazwy, timeout per etap, anulowanie, kontrola procesów, ograniczone logi oraz ścisła walidacja STL/PNG/ZIP."),
        ("W48–W61", "Bezpieczeństwo danych", "Autosave, kopie i zapis atomowy", "Oddzielne pliki odzyskiwania, obsługa projektu bez nazwy, atomowy zapis projektu i konfiguracji, zasoby PCB oraz rollback po błędzie."),
        ("W32–W43", "Podgląd", "Nowoczesne sterowanie widokiem", "Zoom pod kursorem, Dopasuj, Spacja+LPM, dokładna skala, Fokus na zaznaczeniu, historia kadrów i sceny podglądu."),
    ]
    self.settings_changelog_catalog = list(changelog)

    def build_catalog(tab, rows, columns, headings, widths, title, wrapped_details=False, category_filter=False, quick_copy_column=None):
        """Buduje katalog Settings.

        FIX278B: dla opisów, instrukcji i problemów pełna treść jest
        pokazywana w osobnym polu tekstowym z zawijaniem słów. Treeview
        służy wtedy tylko jako czytelna lista pozycji do wyboru.
        """
        tools = ttk.Frame(tab, padding=(8, 7, 8, 4))
        tools.pack(fill="x")
        ttk.Label(tools, text="Filtr:").pack(side="left")
        filter_var = tk.StringVar()
        entry = ttk.Entry(tools, textvariable=filter_var, width=14)
        entry.pack(side="left", padx=(6, 6))
        category_var = None
        if category_filter:
            ttk.Label(tools, text="Kategoria:").pack(side="left", padx=(8, 0))
            category_var = tk.StringVar(value="Wszystkie")
            categories = ["Wszystkie"] + sorted({str(row[0]) for row in rows})
            category_combo = ttk.Combobox(
                tools, textvariable=category_var, values=categories,
                state="readonly", width=14
            )
            category_combo.pack(side="left", padx=(5, 6))

        status_var = tk.StringVar(value="")
        ttk.Label(tools, textvariable=status_var, foreground="#555555").pack(side="left", padx=(8, 0))

        frame = ttk.Frame(tab, padding=(8, 0, 8, 8))
        frame.pack(fill="both", expand=True)
        frame.rowconfigure(0, weight=3)
        frame.columnconfigure(0, weight=1)

        if wrapped_details:
            list_columns = columns[:2]
            list_headings = headings[:2]
            list_widths = widths[:2]
        else:
            list_columns = columns
            list_headings = headings
            list_widths = widths

        tree = ttk.Treeview(frame, columns=list_columns, show="headings", height=(10 if wrapped_details else 22), selectmode="browse")
        for name, heading in zip(list_columns, list_headings):
            tree.heading(name, text=heading)
        for name, width, stretch in list_widths:
            tree.column(name, width=width, minwidth=max(80, int(width * 0.55)), stretch=(True if wrapped_details and name == list_columns[-1] else stretch),
                        anchor=("center" if name in ("shortcut", "button") else "w"))
        ys = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=ys.set)
        tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")

        if not wrapped_details:
            xs = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
            tree.configure(xscrollcommand=xs.set)
            xs.grid(row=1, column=0, sticky="ew")

        detail_text = None
        detail_row = 1 if wrapped_details else 2
        if wrapped_details:
            details_box = self.blue_label_frame(frame, text="Pełny opis — tekst zawijany", padding=6)
            details_box.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(7, 0))
            details_box.rowconfigure(0, weight=1)
            details_box.columnconfigure(0, weight=1)
            detail_text = tk.Text(
                details_box,
                wrap="word",
                height=10,
                padx=9,
                pady=7,
                relief="flat",
                borderwidth=0,
                font=("Segoe UI", 9),
                cursor="arrow",
            )
            detail_scroll = ttk.Scrollbar(details_box, orient="vertical", command=detail_text.yview)
            detail_text.configure(yscrollcommand=detail_scroll.set)
            detail_text.grid(row=0, column=0, sticky="nsew")
            detail_scroll.grid(row=0, column=1, sticky="ns")
            detail_text.tag_configure("heading", font=("Segoe UI", 10, "bold"), spacing1=4, spacing3=2)
            detail_text.tag_configure("body", font=("Segoe UI", 10), spacing3=7, lmargin1=4, lmargin2=4)
            self.settings_help_text_widgets.append(detail_text)

            def _detail_zoom(event):
                if not (event.state & 0x0004):
                    return None
                change_help_font(1 if event.delta > 0 else -1)
                return "break"

            detail_text.bind("<Control-MouseWheel>", _detail_zoom)
            detail_text.insert("1.0", "Wybierz pozycję z listy, aby wyświetlić pełną treść.")
            detail_text.configure(state="disabled")
            frame.rowconfigure(1, weight=2)

        visible_rows = {}

        def show_details(_event=None):
            if detail_text is None:
                return
            selected = tree.selection()
            if not selected:
                return
            row = visible_rows.get(selected[0])
            if row is None:
                return
            detail_text.configure(state="normal")
            detail_text.delete("1.0", "end")
            for heading, value in zip(headings, row):
                detail_text.insert("end", f"{heading}:\n", "heading")
                detail_text.insert("end", f"{value}\n", "body")
            detail_text.configure(state="disabled")
            detail_text.see("1.0")

        def refresh(*_args):
            query = filter_var.get().strip().lower()
            selected_category = category_var.get() if category_var is not None else "Wszystkie"
            tree.delete(*tree.get_children())
            visible_rows.clear()
            visible = 0
            first_iid = None
            for row in rows:
                if selected_category != "Wszystkie" and str(row[0]) != selected_category:
                    continue
                if query and query not in " ".join(str(v) for v in row).lower():
                    continue
                values = row[:2] if wrapped_details else row
                iid = tree.insert("", "end", values=values)
                visible_rows[iid] = row
                if first_iid is None:
                    first_iid = iid
                visible += 1
            status_var.set(f"Pozycji: {visible}/{len(rows)}")
            if wrapped_details and first_iid:
                tree.selection_set(first_iid)
                tree.focus(first_iid)
                show_details()
            elif wrapped_details and detail_text is not None:
                detail_text.configure(state="normal")
                detail_text.delete("1.0", "end")
                detail_text.insert("1.0", "Brak wyników dla podanego filtra.")
                detail_text.configure(state="disabled")

        def copy_selected():
            selected = tree.selection()
            if not selected:
                status_var.set("Najpierw wybierz pozycję z listy.")
                return
            row = visible_rows.get(selected[0])
            if row is None:
                return
            lines = []
            for heading, value in zip(headings, row):
                lines.append(f"{heading}:\n{value}")
            try:
                self.clipboard_clear()
                self.clipboard_append("\n\n".join(lines))
                status_var.set("Wybrany opis został skopiowany.")
            except Exception as exc:
                self.log_exception("copy_settings_selected", exc)

        def open_reading_window():
            selected = tree.selection()
            if not selected:
                status_var.set("Najpierw wybierz pozycję z listy.")
                return
            row = visible_rows.get(selected[0])
            if row is None:
                return
            win = tk.Toplevel(self)
            win.title(f"CaseLab 3D — {title}")
            win.geometry("760x560")
            win.minsize(520, 360)
            body = ttk.Frame(win, padding=10)
            body.pack(fill="both", expand=True)
            text = tk.Text(body, wrap="word", padx=12, pady=10, font=("Segoe UI", self.settings_help_font_size_var.get()))
            sb = ttk.Scrollbar(body, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=sb.set)
            text.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            text.tag_configure("heading", font=("Segoe UI", self.settings_help_font_size_var.get(), "bold"), spacing1=6, spacing3=2)
            text.tag_configure("body", font=("Segoe UI", self.settings_help_font_size_var.get()), spacing3=10)
            for heading, value in zip(headings, row):
                text.insert("end", f"{heading}:\n", "heading")
                text.insert("end", f"{value}\n", "body")
            text.configure(state="disabled")
            ttk.Button(win, text="Zamknij", command=win.destroy).pack(pady=(0, 8))
            try:
                win.transient(self)
                win.grab_set()
                win.focus_set()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def copy_list():
            lines = [f"CaseLab 3D — {title}", ""]
            for row in rows:
                lines.append(" | ".join(str(v) for v in row))
            try:
                self.clipboard_clear()
                self.clipboard_append("\n".join(lines))
                status_var.set("Lista została skopiowana do schowka.")
            except Exception as exc:
                self.log_exception("copy_settings_catalog", exc)

        def clear_filters():
            filter_var.set("")
            if category_var is not None:
                category_var.set("Wszystkie")

        def quick_copy(_event=None):
            if quick_copy_column is None:
                return None
            selected = tree.selection()
            if not selected:
                return None
            row = visible_rows.get(selected[0])
            if row is None or quick_copy_column >= len(row):
                return None
            try:
                value = str(row[quick_copy_column])
                self.clipboard_clear()
                self.clipboard_append(value)
                status_var.set(f"Skopiowano skrót: {value}")
            except Exception as exc:
                self.log_exception("quick_copy_settings_shortcut", exc)
            return "break"

        ttk.Button(tools, text="Wyczyść", command=clear_filters).pack(side="left")
        if wrapped_details:
            ttk.Button(tools, text="Duże okno", command=open_reading_window).pack(side="right", padx=(4, 0))
        ttk.Button(tools, text="Kopiuj wybrany", command=copy_selected).pack(side="right", padx=(4, 0))
        ttk.Button(tools, text="Kopiuj listę", command=copy_list).pack(side="right")
        filter_var.trace_add("write", refresh)
        if category_var is not None:
            category_var.trace_add("write", refresh)
        entry.bind("<Escape>", lambda _e: clear_filters())
        tree.bind("<<TreeviewSelect>>", show_details)
        if quick_copy_column is not None:
            tree.bind("<Double-Button-1>", quick_copy)
        refresh()
        return filter_var, tree

    # FIX278W40: edytor skrótów z nagrywaniem kombinacji i kontrolą konfliktów.
    shortcut_editor = self.blue_label_frame(shortcuts_tab, text="Własne skróty — kamera i układ podglądu", padding=7)
    shortcut_editor.pack(fill="x", padx=4, pady=(4, 2))
    ttk.Label(
        shortcut_editor,
        text="Skróty edycji Ctrl+C, Ctrl+V, Ctrl+Z i Delete są chronione. Przypisania można zapisać globalnie oraz przenosić między komputerami jako profil JSON.",
        wraplength=900,
        justify="left",
    ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 5))
    shortcut_defs = self.get_custom_shortcut_definitions()
    shortcut_values = self.get_custom_shortcuts()
    shortcut_label_to_id = {info["label"]: sid for sid, info in shortcut_defs.items()}
    shortcut_action_var = tk.StringVar(value=next(iter(shortcut_label_to_id)))
    shortcut_key_var = tk.StringVar(value=shortcut_values[next(iter(shortcut_defs))])
    shortcut_editor_status_var = tk.StringVar(value="Wybierz funkcję i przypisz skrót.")
    ttk.Label(shortcut_editor, text="Funkcja:").grid(row=1, column=0, sticky="w")
    shortcut_action_combo = ttk.Combobox(shortcut_editor, textvariable=shortcut_action_var, values=list(shortcut_label_to_id), state="readonly", width=14)
    shortcut_action_combo.grid(row=1, column=1, sticky="ew", padx=(5, 12))
    ttk.Label(shortcut_editor, text="Skrót:").grid(row=1, column=2, sticky="w")
    shortcut_key_combo = ttk.Combobox(shortcut_editor, textvariable=shortcut_key_var, values=self.get_custom_shortcut_choices(), state="readonly", width=14)
    shortcut_key_combo.grid(row=1, column=3, sticky="w", padx=(5, 4))
    shortcut_capture_button = ttk.Button(shortcut_editor, text="Nagraj skrót")
    shortcut_capture_button.grid(row=1, column=4, sticky="w", padx=(2, 0))
    shortcut_conflict_var = tk.StringVar(value="")
    ttk.Label(shortcut_editor, textvariable=shortcut_editor_status_var, foreground="#1f4e79").grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
    shortcut_conflict_label = ttk.Label(shortcut_editor, textvariable=shortcut_conflict_var, foreground="#555555")
    shortcut_conflict_label.grid(row=3, column=0, columnspan=5, sticky="w", pady=(4, 0))
    editor_buttons = ttk.Frame(shortcut_editor)
    editor_buttons.grid(row=2, column=2, columnspan=3, sticky="e", pady=(5, 0))
    shortcut_editor.columnconfigure(1, weight=1)

    def _shortcut_editor_load_action(*_args):
        sid = shortcut_label_to_id.get(shortcut_action_var.get())
        if sid:
            shortcut_key_var.set(shortcut_values.get(sid, shortcut_defs[sid]["default"]))

    def _shortcut_editor_check_conflict(*_args):
        sid = shortcut_label_to_id.get(shortcut_action_var.get())
        candidate = shortcut_key_var.get().strip()
        if not sid or not candidate:
            shortcut_conflict_var.set("Wybierz lub nagraj kombinację klawiszy.")
            shortcut_conflict_label.configure(foreground="#8a5a00")
            return
        if candidate not in set(self.get_custom_shortcut_choices()):
            shortcut_conflict_var.set(f"Niedozwolona kombinacja: {candidate}")
            shortcut_conflict_label.configure(foreground="#b00020")
            return
        for other_sid, other_value in shortcut_values.items():
            if other_sid != sid and other_value == candidate:
                shortcut_conflict_var.set(f"Konflikt: używa jej „{shortcut_defs[other_sid]['label']}”.")
                shortcut_conflict_label.configure(foreground="#b00020")
                return
        shortcut_conflict_var.set("Kombinacja jest dostępna i może zostać zapisana.")
        shortcut_conflict_label.configure(foreground="#1b6e1b")

    def _shortcut_editor_capture():
        popup = tk.Toplevel(self)
        popup.title("Nagraj skrót klawiszowy")
        popup.transient(self)
        popup.resizable(False, False)
        popup.grab_set()
        frame = ttk.Frame(popup, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Naciśnij wybraną kombinację klawiszy", font=("Segoe UI", 11, "bold")).pack(pady=(0, 7))
        ttk.Label(frame, text="Esc anuluje. Dozwolone są kombinacje dostępne w liście edytora.", justify="center").pack(pady=(0, 12))
        captured_var = tk.StringVar(value="Oczekiwanie na klawisze…")
        captured_label = ttk.Label(frame, textvariable=captured_var, font=("Segoe UI", 14, "bold"), foreground="#1f4e79")
        captured_label.pack(pady=(0, 8))

        def _capture_event(event):
            if event.keysym == "Escape":
                popup.destroy()
                return "break"
            display = self.shortcut_event_to_display(event)
            if not display:
                return "break"
            captured_var.set(display)
            if display not in set(self.get_custom_shortcut_choices()):
                captured_label.configure(foreground="#b00020")
                popup.after(650, lambda: captured_var.set("Ta kombinacja nie jest dozwolona — spróbuj ponownie"))
                return "break"
            shortcut_key_var.set(display)
            popup.after(120, popup.destroy)
            return "break"

        popup.bind("<KeyPress>", _capture_event)
        popup.after(50, popup.focus_force)

    def _shortcut_editor_apply():
        sid = shortcut_label_to_id.get(shortcut_action_var.get())
        if not sid:
            return
        candidate = shortcut_key_var.get().strip()
        for other_sid, other_value in shortcut_values.items():
            if other_sid != sid and other_value == candidate:
                shortcut_editor_status_var.set(f"Konflikt: {candidate} jest używany przez „{shortcut_defs[other_sid]['label']}”.")
                return
        shortcut_values[sid] = candidate
        try:
            self.save_custom_shortcuts(shortcut_values)
            shortcut_editor_status_var.set(f"Zapisano: {shortcut_defs[sid]['label']} = {candidate}")
            messagebox.showinfo("Skróty klawiszowe", "Skrót zapisano i aktywowano. Lista poniżej odświeży się po ponownym otwarciu Settings.", parent=self)
        except Exception as exc:
            shortcut_editor_status_var.set(str(exc))

    def _shortcut_editor_reset():
        try:
            shortcut_values.clear()
            shortcut_values.update(self.reset_custom_shortcuts_to_defaults())
            _shortcut_editor_load_action()
            shortcut_editor_status_var.set("Przywrócono wszystkie skróty domyślne.")
        except Exception as exc:
            shortcut_editor_status_var.set(str(exc))

    def _shortcut_editor_export():
        try:
            path = self.export_custom_shortcuts_profile(parent=self)
            if path:
                shortcut_editor_status_var.set(f"Wyeksportowano profil: {Path(path).name}")
        except Exception as exc:
            shortcut_editor_status_var.set(str(exc))
            messagebox.showerror("Eksport skrótów", str(exc), parent=self)

    def _shortcut_editor_import():
        try:
            result = self.import_custom_shortcuts_profile(parent=self)
            if result:
                clean, path = result
                shortcut_values.clear()
                shortcut_values.update(clean)
                _shortcut_editor_load_action()
                shortcut_editor_status_var.set(f"Zaimportowano i aktywowano profil: {Path(path).name}")
                messagebox.showinfo("Import skrótów", "Profil został sprawdzony, zapisany i aktywowany.", parent=self)
        except Exception as exc:
            shortcut_editor_status_var.set(str(exc))
            messagebox.showerror("Import skrótów", str(exc), parent=self)

    shortcut_capture_button.configure(command=_shortcut_editor_capture)
    ttk.Button(editor_buttons, text="Zapisz przypisanie", command=_shortcut_editor_apply).pack(side="left", padx=(0, 4))
    ttk.Button(editor_buttons, text="Importuj profil", command=_shortcut_editor_import).pack(side="left", padx=(0, 4))
    ttk.Button(editor_buttons, text="Eksportuj profil", command=_shortcut_editor_export).pack(side="left", padx=(0, 4))
    ttk.Button(editor_buttons, text="Przywróć domyślne", command=_shortcut_editor_reset).pack(side="left")
    shortcut_action_combo.bind("<<ComboboxSelected>>", _shortcut_editor_load_action)
    shortcut_key_combo.bind("<<ComboboxSelected>>", _shortcut_editor_check_conflict)
    shortcut_key_var.trace_add("write", _shortcut_editor_check_conflict)
    shortcut_action_var.trace_add("write", _shortcut_editor_check_conflict)
    _shortcut_editor_check_conflict()

    self.settings_shortcut_filter_var, self.settings_shortcuts_tree = build_catalog(
        shortcuts_tab, self.settings_keyboard_shortcuts,
        ("category", "shortcut", "action", "context"),
        ("Kategoria", "Skrót", "Działanie", "Kontekst"),
        (("category", 125, False), ("shortcut", 120, False), ("action", 320, True), ("context", 260, True)),
        "skróty klawiszowe", category_filter=True, quick_copy_column=1,
    )
    self.settings_function_filter_var, self.settings_functions_tree = build_catalog(
        functions_tab, self.settings_functions_catalog,
        ("category", "function", "description", "location"),
        ("Kategoria", "Funkcja", "Do czego służy", "Gdzie / kiedy"),
        (("category", 115, False), ("function", 260, True), ("description", 400, True), ("location", 230, True)),
        "funkcje programu", wrapped_details=True,
    )
    self.settings_button_filter_var, self.settings_buttons_tree = build_catalog(
        buttons_tab, self.settings_buttons_catalog,
        ("category", "button", "description", "location"),
        ("Kategoria", "Przycisk", "Co robi", "Położenie"),
        (("category", 110, False), ("button", 260, True), ("description", 400, True), ("location", 230, True)),
        "przyciski programu", wrapped_details=True,
    )
    self.settings_workflow_filter_var, self.settings_workflows_tree = build_catalog(
        workflows_tab, self.settings_workflows_catalog,
        ("category", "workflow", "steps", "result"),
        ("Kategoria", "Instrukcja", "Kolejne kroki", "Efekt"),
        (("category", 110, False), ("workflow", 280, True), ("steps", 520, True), ("result", 260, True)),
        "instrukcje krok po kroku", wrapped_details=True,
    )
    self.settings_troubleshooting_filter_var, self.settings_troubleshooting_tree = build_catalog(
        troubleshooting_tab, self.settings_troubleshooting_catalog,
        ("category", "problem", "solution", "note"),
        ("Kategoria", "Problem / objaw", "Rozwiązanie", "Wskazówka"),
        (("category", 110, False), ("problem", 300, True), ("solution", 500, True), ("note", 300, True)),
        "problemy i rozwiązania", wrapped_details=True,
    )
    self.settings_changelog_filter_var, self.settings_changelog_tree = build_catalog(
        changelog_tab, self.settings_changelog_catalog,
        ("version", "area", "title", "description"),
        ("Wersja", "Obszar", "Najważniejsza zmiana", "Opis"),
        (("version", 95, False), ("area", 155, False), ("title", 340, True), ("description", 600, True)),
        "nowości i historia zmian", wrapped_details=True, category_filter=False,
    )

    # FIX278D: interaktywna mapa programu z przejściem do głównych zakładek.
    map_header = self.blue_label_frame(program_map_tab, text="Interaktywna mapa programu", padding=8)
    map_header.pack(fill="x", padx=8, pady=(8, 5))
    ttk.Label(
        map_header,
        text=(
            "Wybierz obszar programu. Po prawej stronie pojawi się zawijany opis najważniejszych funkcji, "
            "a przycisk Przejdź do zakładki otworzy właściwy panel roboczy."
        ),
        wraplength=760, justify="left",
    ).pack(fill="x")

    map_body = ttk.PanedWindow(program_map_tab, orient="horizontal")
    map_body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
    map_left = ttk.Frame(map_body, padding=5)
    map_right = ttk.Frame(map_body, padding=5)
    map_body.add(map_left, weight=1)
    map_body.add(map_right, weight=2)

    program_map_rows = [
        ("Obudowa", "tab_case", "Geometria korpusu", "Wymiary zewnętrzne, grubości ścian, dno, wysokość, typ obudowy i parametry podziału BODY/LID."),
        ("Pokrywka", "tab_lid", "Konstrukcja LID", "Pokrywka, dach, rant, dopasowanie do BODY, zatrzaski oraz niezależne słupki i otwory montażowe LID."),
        ("TFT", "tab_tft", "Kompletny zespół wyświetlacza", "Model i położenie TFT, okno, kieszeń, wnętrze LID, pozycja 0°, wnęka USB-C, słupki, ruchoma klapka, zawias, ramka i docisk."),
        ("Śruby", "tab_screws", "Połączenia śrubowe", "Śruby obudowy, średnice otworów, łby, pogłębienia, gniazda i rozmieszczenie punktów skręcania."),
        ("Słupki", "tab_posts", "Słupki obudowy", "Dodawanie, pozycjonowanie i edycja słupków konstrukcyjnych oraz powiązanych otworów."),
        ("PCB", "tab_pcb", "Płytka i mocowania", "Wymiary PCB, pozycja Z, obraz referencyjny, kalibracja, słupki, klipsy i strefy komponentów."),
        ("LiPo", "tab_lipo", "Akumulator i klapka", "Wnęka akumulatora, luzy, ścianki, otwory przewodów, klapka serwisowa oraz jej mocowanie."),
        ("Wnętrze", "tab_internal", "Elementy wewnętrzne", "Przegrody, prowadnice, uchwyty i inne elementy konstrukcyjne umieszczane wewnątrz obudowy."),
        ("Otwory", "tab_holes", "Otwory i presety", "Pojedyncze otwory, biblioteka presetów, presety złożone, serie, siatki, generator radialny i transformacje grup."),
        ("Napisy / tekst", "tab_text", "Etykiety", "Tekst wypukły lub wklęsły, pozycja, obrót, głębokość, czcionka i przypisanie do powierzchni."),
        ("Panele", "tab_panels", "Panele FRONT/BACK", "Panele wsuwane, kieszenie, szyny, belki, wypustki, luzy i kopiowanie ustawień między FRONT i BACK."),
        ("Szablony", "tab_templates", "Gotowe projekty", "Wczytywanie, zapisywanie i organizacja szablonów oraz projektów startowych."),
        ("SMART / FAST", "tab_smart_case", "Narzędzia automatyczne", "Szybkie tworzenie konfiguracji, kreatory oraz funkcje automatyzujące ustawienia modelu."),
        ("Podgląd", "tab_preview_settings", "Widok i interakcje", "Widok pojedynczy i assembly, widoczność części, wybór części STL, przesuwanie myszą, Tab, skróty 1–8 i liniał."),
        ("Eksport", "tab_export", "OpenSCAD, STL i PNG", "Generowanie SCAD, wybór trybu eksportu, osobne bryły, STL, PNG, galeria i kontrola renderowania."),
        ("Settings", "tab_settings", "Pomoc i dokumentacja", "Skróty, opisy funkcji, przyciski, instrukcje, problemy i rozwiązania oraz globalne wyszukiwanie."),
    ]
    self.settings_program_map_rows = list(program_map_rows)

    map_filter_var = tk.StringVar()
    filter_row = ttk.Frame(map_left)
    filter_row.pack(fill="x", pady=(0, 5))
    ttk.Label(filter_row, text="Filtr:").pack(side="left")
    map_filter_entry = ttk.Entry(filter_row, textvariable=map_filter_var, width=14)
    map_filter_entry.pack(side="left", fill="x", expand=True, padx=(5, 0))

    map_tree = ttk.Treeview(map_left, columns=("area", "group"), show="headings", height=18, selectmode="browse")
    map_tree.heading("area", text="Zakładka")
    map_tree.heading("group", text="Obszar")
    map_tree.column("area", width=130, minwidth=90, stretch=False, anchor="w")
    map_tree.column("group", width=190, minwidth=120, stretch=True, anchor="w")
    map_scroll = ttk.Scrollbar(map_left, orient="vertical", command=map_tree.yview)
    map_tree.configure(yscrollcommand=map_scroll.set)
    map_tree.pack(side="left", fill="both", expand=True)
    map_scroll.pack(side="right", fill="y")

    detail_box = self.blue_label_frame(map_right, text="Opis wybranego obszaru", padding=7)
    detail_box.pack(fill="both", expand=True)
    map_detail = tk.Text(
        detail_box, wrap="word", height=18, padx=10, pady=8, relief="flat", borderwidth=0,
        font=("Segoe UI", self.settings_help_font_size_var.get()), cursor="arrow"
    )
    map_detail_scroll = ttk.Scrollbar(detail_box, orient="vertical", command=map_detail.yview)
    map_detail.configure(yscrollcommand=map_detail_scroll.set)
    map_detail.pack(side="left", fill="both", expand=True)
    map_detail_scroll.pack(side="right", fill="y")
    map_detail.tag_configure("heading", font=("Segoe UI", self.settings_help_font_size_var.get(), "bold"), spacing1=5, spacing3=3)
    map_detail.tag_configure("body", font=("Segoe UI", self.settings_help_font_size_var.get()), spacing3=8)
    self.settings_help_text_widgets.append(map_detail)

    map_actions = ttk.Frame(map_right)
    map_actions.pack(fill="x", pady=(6, 0))
    map_status_var = tk.StringVar(value="Wybierz zakładkę z listy.")
    ttk.Label(map_actions, textvariable=map_status_var, foreground="#555555").pack(side="left", fill="x", expand=True)

    self.settings_program_map_meta = {}

    def refresh_program_map(*_args):
        query = map_filter_var.get().strip().lower()
        map_tree.delete(*map_tree.get_children())
        self.settings_program_map_meta.clear()
        for row in self.settings_program_map_rows:
            area, attr_name, group, description = row
            if query and query not in " ".join(row).lower():
                continue
            iid = map_tree.insert("", "end", values=(area, group))
            self.settings_program_map_meta[iid] = row
        children = map_tree.get_children()
        map_status_var.set(f"Pozycje: {len(children)}")
        if children:
            map_tree.selection_set(children[0])
            map_tree.focus(children[0])
            show_program_map_detail()

    def show_program_map_detail(_event=None):
        selection = map_tree.selection()
        if not selection:
            return
        row = self.settings_program_map_meta.get(selection[0])
        if not row:
            return
        area, _attr_name, group, description = row
        map_detail.configure(state="normal")
        map_detail.delete("1.0", "end")
        map_detail.insert("end", f"{area}\n", "heading")
        map_detail.insert("end", f"Obszar: {group}\n\n", "heading")
        map_detail.insert("end", description + "\n\n", "body")
        map_detail.insert("end", "Przejście do zakładki nie zmienia geometrii ani zaznaczenia elementów.", "body")
        map_detail.configure(state="disabled")
        map_detail.see("1.0")
        map_status_var.set(f"Wybrano: {area}")

    def open_program_map_target(_event=None):
        selection = map_tree.selection()
        if not selection:
            return
        row = self.settings_program_map_meta.get(selection[0])
        if not row:
            return
        area, attr_name, _group, _description = row
        target = getattr(self, attr_name, None)
        if target is not None and hasattr(self, "notebook"):
            self.notebook.select(target)
            try:
                self.update_active_tab_marker()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            map_status_var.set(f"Otwarto zakładkę: {area}")

    ttk.Button(map_actions, text="Przejdź do zakładki", command=open_program_map_target).pack(side="right", padx=(5, 0))
    ttk.Button(map_actions, text="Wyczyść filtr", command=lambda: map_filter_var.set("")).pack(side="right")
    map_filter_var.trace_add("write", refresh_program_map)
    map_filter_entry.bind("<Escape>", lambda _e: map_filter_var.set(""))
    map_tree.bind("<<TreeviewSelect>>", show_program_map_detail)
    map_tree.bind("<Double-1>", open_program_map_target)
    refresh_program_map()

    # FIX278B: centralny pulpit pomocy ze wspólnym wyszukiwaniem.
    dashboard_top = self.blue_label_frame(dashboard_tab, text="Centrum pomocy CaseLab 3D", padding=8)
    dashboard_top.pack(fill="x", padx=8, pady=(8, 5))
    ttk.Label(
        dashboard_top,
        text=(
            "Jedno wyszukiwanie obejmuje skróty, funkcje, przyciski, instrukcje oraz problemy. "
            "Dwuklik wyniku otwiera właściwy katalog i ustawia filtr na wybranej pozycji."
        ),
        wraplength=760, justify="left",
    ).pack(fill="x", pady=(0, 6))

    search_row = ttk.Frame(dashboard_top)
    search_row.pack(fill="x")
    ttk.Label(search_row, text="Szukaj wszędzie:").pack(side="left")
    self.settings_global_search_var = tk.StringVar()
    global_entry = ttk.Entry(search_row, textvariable=self.settings_global_search_var, width=14)
    global_entry.pack(side="left", fill="x", expand=True, padx=(7, 6))
    self.settings_global_status_var = tk.StringVar(value="")
    ttk.Label(search_row, textvariable=self.settings_global_status_var, foreground="#555555").pack(side="left", padx=(4, 8))
    ttk.Button(search_row, text="Wyczyść", command=lambda: self.settings_global_search_var.set("")).pack(side="left", padx=(0, 4))

    quick = ttk.Frame(dashboard_tab, padding=(8, 2, 8, 5))
    quick.pack(fill="x")
    ttk.Label(quick, text="Szybkie katalogi:").pack(side="left", padx=(0, 7))
    quick_specs = [
        ("Skróty", 1), ("Funkcje", 2), ("Przyciski", 3),
        ("Instrukcje", 4), ("Problemy", 5), ("Nowości", 6),
    ]
    for label, index in quick_specs:
        ttk.Button(quick, text=label, command=lambda i=index: settings_book.select(i)).pack(side="left", padx=(0, 4))
    ttk.Button(quick, text="Mapa programu", command=lambda: settings_book.select(7)).pack(side="left", padx=(0, 4))

    stats = ttk.Frame(dashboard_tab, padding=(8, 0, 8, 5))
    stats.pack(fill="x")
    totals = [
        ("Skróty", len(self.settings_keyboard_shortcuts)),
        ("Funkcje", len(self.settings_functions_catalog)),
        ("Przyciski", len(self.settings_buttons_catalog)),
        ("Instrukcje", len(self.settings_workflows_catalog)),
        ("Rozwiązania", len(self.settings_troubleshooting_catalog)),
        ("Nowości", len(self.settings_changelog_catalog)),
    ]
    for label, count in totals:
        box = self.blue_label_frame(stats, text=label, padding=5)
        box.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Label(box, text=str(count), font=("Segoe UI", 12, "bold"), foreground="#1f4e79").pack()

    result_frame = ttk.Frame(dashboard_tab, padding=(8, 0, 8, 5))
    result_frame.pack(fill="both", expand=True)
    global_tree = ttk.Treeview(
        result_frame, columns=("type", "category", "name", "description", "location"),
        show="headings", height=16, selectmode="browse"
    )
    for key, title, width, stretch in [
        ("type", "Rodzaj", 105, False),
        ("category", "Kategoria", 110, False),
        ("name", "Nazwa / klawisz", 190, False),
        ("description", "Opis", 430, True),
        ("location", "Gdzie / efekt", 250, True),
    ]:
        global_tree.heading(key, text=title)
        global_tree.column(key, width=width, minwidth=80, stretch=stretch, anchor="w")
    gy = ttk.Scrollbar(result_frame, orient="vertical", command=global_tree.yview)
    gx = ttk.Scrollbar(result_frame, orient="horizontal", command=global_tree.xview)
    global_tree.configure(yscrollcommand=gy.set, xscrollcommand=gx.set)
    global_tree.grid(row=0, column=0, sticky="nsew")
    gy.grid(row=0, column=1, sticky="ns")
    gx.grid(row=1, column=0, sticky="ew")
    result_frame.rowconfigure(0, weight=1)
    result_frame.columnconfigure(0, weight=1)
    self.settings_global_tree = global_tree

    details = self.blue_label_frame(dashboard_tab, text="Szczegóły wyniku — tekst zawijany", padding=7)
    details.pack(fill="both", padx=8, pady=(0, 8))
    detail_body = ttk.Frame(details)
    detail_body.pack(fill="both", expand=True)
    self.settings_global_detail_text = tk.Text(
        detail_body, wrap="word", height=7, padx=9, pady=7, relief="flat", borderwidth=0,
        font=("Segoe UI", self.settings_help_font_size_var.get()), cursor="arrow"
    )
    detail_scroll = ttk.Scrollbar(detail_body, orient="vertical", command=self.settings_global_detail_text.yview)
    self.settings_global_detail_text.configure(yscrollcommand=detail_scroll.set)
    self.settings_global_detail_text.pack(side="left", fill="both", expand=True)
    detail_scroll.pack(side="right", fill="y")
    self.settings_global_detail_text.tag_configure("heading", font=("Segoe UI", self.settings_help_font_size_var.get(), "bold"), spacing1=4, spacing3=2)
    self.settings_global_detail_text.tag_configure("body", font=("Segoe UI", self.settings_help_font_size_var.get()), spacing3=7)
    self.settings_global_detail_text.insert("1.0", "Wpisz frazę lub wybierz pozycję z tabeli.")
    self.settings_global_detail_text.configure(state="disabled")
    self.settings_help_text_widgets.append(self.settings_global_detail_text)

    global_sources = [
        ("Skrót", 1, self.settings_keyboard_shortcuts, self.settings_shortcut_filter_var),
        ("Funkcja", 2, self.settings_functions_catalog, self.settings_function_filter_var),
        ("Przycisk", 3, self.settings_buttons_catalog, self.settings_button_filter_var),
        ("Instrukcja", 4, self.settings_workflows_catalog, self.settings_workflow_filter_var),
        ("Problem", 5, self.settings_troubleshooting_catalog, self.settings_troubleshooting_filter_var),
        ("Nowość", 6, self.settings_changelog_catalog, self.settings_changelog_filter_var),
    ]
    self.settings_global_result_meta = {}

    def refresh_global(*_args):
        query = self.settings_global_search_var.get().strip().lower()
        global_tree.delete(*global_tree.get_children())
        self.settings_global_result_meta.clear()
        shown = 0
        for kind, tab_index, rows, filter_var in global_sources:
            for row in rows:
                text = " ".join(str(value) for value in row).lower()
                if query and query not in text:
                    continue
                category = str(row[0]) if len(row) > 0 else ""
                name = str(row[1]) if len(row) > 1 else ""
                description = str(row[2]) if len(row) > 2 else ""
                location = str(row[3]) if len(row) > 3 else ""
                iid = global_tree.insert("", "end", values=(kind, category, name, description, location))
                self.settings_global_result_meta[iid] = (tab_index, filter_var, name, row, kind)
                shown += 1
        self.settings_global_status_var.set(f"Wyniki: {shown}")

    def show_global_detail(_event=None):
        selected = global_tree.selection()
        if not selected:
            return
        meta = self.settings_global_result_meta.get(selected[0])
        if not meta:
            return
        _tab_index, _filter_var, _name, row, kind = meta
        labels = {
            "Skrót": ("Kategoria", "Skrót", "Działanie", "Kontekst"),
            "Funkcja": ("Kategoria", "Funkcja", "Opis", "Gdzie / kiedy"),
            "Przycisk": ("Kategoria", "Przycisk", "Co robi", "Położenie"),
            "Instrukcja": ("Kategoria", "Instrukcja", "Kolejne kroki", "Efekt"),
            "Problem": ("Kategoria", "Problem / objaw", "Rozwiązanie", "Wskazówka"),
        }.get(kind, ("Pole 1", "Pole 2", "Pole 3", "Pole 4"))
        text = self.settings_global_detail_text
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("end", f"Rodzaj: {kind}\n\n", "heading")
        for label, value in zip(labels, row):
            text.insert("end", f"{label}:\n", "heading")
            text.insert("end", f"{value}\n", "body")
        text.configure(state="disabled")
        text.see("1.0")

    def open_global_result(_event=None):
        selected = global_tree.selection()
        if not selected:
            return
        meta = self.settings_global_result_meta.get(selected[0])
        if not meta:
            return
        tab_index, filter_var, name, _row, _kind = meta
        settings_book.select(tab_index)
        filter_var.set(name)

    self.settings_global_search_var.trace_add("write", refresh_global)
    global_entry.bind("<Escape>", lambda _e: self.settings_global_search_var.set(""))
    global_entry.bind("<Return>", lambda _e: (global_tree.focus(global_tree.get_children()[0]), global_tree.selection_set(global_tree.get_children()[0]), show_global_detail()) if global_tree.get_children() else None)
    global_tree.bind("<<TreeviewSelect>>", show_global_detail)
    global_tree.bind("<Double-1>", open_global_result)
    refresh_global()
    apply_help_font_size()
    self.after_idle(global_entry.focus_set)
