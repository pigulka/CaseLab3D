"""Kontroler pomocy kontekstowej CaseLab 3D.

FIX278W1250: wydziela pomoc aktywnej zakładki i zaznaczonego elementu.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import sys
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import ttk as ttk


class ContextHelpController:
    """Obsługuje okna pomocy kontekstowej bez zmiany logiki UI."""

    def __init__(self, app):
        object.__setattr__(self, "app", app)
        module = sys.modules.get(app.__class__.__module__)
        object.__setattr__(self, "_app_module", module)
        init_method = getattr(app.__class__, "__init__", None)
        object.__setattr__(self, "_app_globals", getattr(init_method, "__globals__", {}))

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name in {"app", "_app_module", "_app_globals"}:
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _app_global(self, name, default=None):
        if self._app_module is not None and hasattr(self._app_module, name):
            return getattr(self._app_module, name)
        return self._app_globals.get(name, default)

    def _get_active_main_tab_title(self):
        """FIX278E: zwraca czystą nazwę aktualnej głównej zakładki."""
        try:
            nb = getattr(self, "notebook", None)
            if nb is None:
                return "Podgląd"
            tab_id = nb.select()
            base = getattr(self, "_notebook_tab_base_titles", {})
            title = base.get(str(tab_id))
            if title:
                return str(title)
            return self._clean_tab_title(nb.tab(tab_id, "text"))
        except Exception:
            return "Podgląd"


    def open_context_help_for_active_tab(self):
        """FIX278E: pokazuje pomoc dopasowaną do aktualnie otwartej zakładki."""
        title = self._get_active_main_tab_title()
        help_data = {
            "Obudowa": (
                "Obudowa",
                "Ustawia zewnętrzne i wewnętrzne wymiary BODY, grubości ścian, dno, kształt oraz podstawową geometrię korpusu.",
                ["Wprowadź wymiary obudowy.", "Ustaw grubości ścian i dna.", "Sprawdź wynik w Podglądzie.", "Przed eksportem uruchom OpenSCAD."],
                ["Ctrl+Z — Cofnij", "Ctrl+Y — Ponów", "F5 — odśwież podgląd OpenSCAD"],
                ["Kreator obudowy", "Zastosuj / odśwież", "Podgląd"],
                ["Bryła ma zły wymiar: sprawdź, czy zmieniasz wymiar zewnętrzny czy wewnętrzny.", "Element wychodzi poza obudowę: sprawdź pozycję i grubość ściany."]
            ),
            "Pokrywka": (
                "Pokrywka",
                "Konfiguruje LID, dach, dopasowanie do BODY, pióro/rowek, zatrzaski i elementy mocujące pokrywki.",
                ["Ustaw grubość dachu.", "Dobierz luz połączenia BODY/LID.", "Włącz pióro/rowek lub zatrzaski.", "Sprawdź przekrój i OpenSCAD."],
                ["Ctrl+Z — Cofnij", "7/8 — BOTTOM/LID w podglądzie", "Tab — następna powierzchnia"],
                ["Tryb dwóch połówek", "Pióro / rowek", "Zatrzaski"],
                ["Pokrywka nie pasuje: zwiększ luz połączenia.", "Zatrzaski kolidują: zmniejsz wysunięcie albo zmień położenie."]
            ),
            "TFT": (
                "TFT / wyświetlacz",
                "Skupia wszystkie ustawienia wyświetlacza: model, położenie, okno, kieszeń, wnętrze LID, ramkę, słupki, docisk, zawias i opcjonalną wnękę USB-C.",
                ["Włącz TFT i wybierz miejsce montażu.", "Ustaw okno oraz kieszeń.", "Dla ruchomego TFT ustaw pozycję 0°, zawias i przewody.", "Sprawdź LID od środka oraz Mini 3D."],
                ["Ctrl+Z — Cofnij", "Strzałki — przesuwanie zaznaczonego elementu", "F5 — dokładny podgląd 3D"],
                ["Okno i kieszeń TFT", "Wnętrze LID", "Ruchomy TFT", "Ramka i docisk"],
                ["Okno nie zgadza się z kieszenią: sprawdź ich niezależne X/Y.", "Klapka koliduje z LID: sprawdź pozycję 0°, luz ruchu i wymiary kieszeni."]
            ),
            "Śruby": (
                "Śruby",
                "Ustawia otwory, gniazda i elementy połączenia śrubowego obudowy oraz pokrywki.",
                ["Wybierz typ mocowania.", "Ustaw średnice i głębokości.", "Sprawdź położenie narożników.", "Zweryfikuj przekrój."],
                ["Ctrl+Z — Cofnij", "Strzałki — przesuwanie zaznaczonego elementu"],
                ["Dodaj śruby", "Rozstaw narożny", "Podgląd przekroju"],
                ["Śruba nie trafia w słupek: sprawdź wspólne X/Y.", "Gniazdo przebija ścianę: zmniejsz głębokość lub średnicę."]
            ),
            "Słupki": (
                "Słupki",
                "Tworzy i ustawia słupki obudowy, PCB, LID i wyświetlacza.",
                ["Wybierz typ słupka.", "Ustaw pozycję i wysokość.", "Dobierz otwór lub wkładkę.", "Sprawdź kolizje w podglądzie."],
                ["Strzałki — przesuwanie", "Ctrl+Z — Cofnij"],
                ["Dodaj słupek", "Duplikuj", "Rozstaw"],
                ["Słupek wychodzi poza bryłę: sprawdź układ współrzędnych powierzchni.", "PCB nie leży na słupkach: wyrównaj wysokość Z."]
            ),
            "PCB": (
                "PCB",
                "Ustawia płytkę PCB, jej obraz referencyjny, strefy komponentów, otwory i mocowania.",
                ["Podaj rozmiar PCB.", "Ustaw X/Y/Z.", "Skalibruj obraz PCB.", "Dodaj mocowania i sprawdź kolizje."],
                ["Strzałki — przesuwanie PCB lub mocowania", "Ctrl+Z — Cofnij"],
                ["Dodaj PCB", "Kalibracja obrazu", "Dodaj słupki PCB"],
                ["Obraz ma złą skalę: wykonaj kalibrację na znanym wymiarze.", "PCB koliduje z panelem: zmień Z lub odsunięcie od ściany."]
            ),
            "LiPo": (
                "LiPo",
                "Konfiguruje wnękę akumulatora, klapkę, luz, otwory przewodów i mocowanie.",
                ["Podaj wymiar ogniwa.", "Ustaw luz i grubość ścian wnęki.", "Wybierz stronę otworów przewodów.", "Sprawdź klapkę i kolizję z PCB."],
                ["Ctrl+Z — Cofnij", "Strzałki — przesuwanie zaznaczonego elementu"],
                ["Dodaj wnękę LiPo", "Klapka", "Otwory przewodów"],
                ["Ogniwo nie mieści się: zwiększ luz wnęki.", "Klapka koliduje ze słupkami: zmień jej margines lub pozycję."]
            ),
            "Wnętrze": (
                "Wnętrze",
                "Dodaje przegrody, prowadnice, uchwyty, podpory i inne elementy wewnętrzne.",
                ["Wybierz typ elementu.", "Ustaw powierzchnię i pozycję.", "Dobierz wymiary.", "Sprawdź przekrój i kolizje."],
                ["Ctrl+C / Ctrl+V — kopiowanie", "Strzałki — przesuwanie", "Delete — usuń"],
                ["Dodaj przegrodę", "Duplikuj", "Lustro"],
                ["Element nie łączy się z obudową: sprawdź Z i grubość dna.", "Przegroda blokuje panel: skróć ją lub przesuń."]
            ),
            "Otwory": (
                "Otwory",
                "Tworzy pojedyncze otwory, presety, grupy złożone, serie, siatki i układy radialne.",
                ["Wybierz powierzchnię.", "Wybierz preset lub kształt.", "Ustaw pozycję i wymiary.", "Dla presetu złożonego używaj operacji grupowych."],
                ["Strzałki — przesuwanie", "Alt+R — obrót grupy", "Alt+X / Alt+Y — lustro", "Delete — usuń"],
                ["Dodaj otwór", "Generator radialny", "Seria kopii", "Siatka kopii"],
                ["Preset rozjeżdża się: upewnij się, że elementy mają wspólne ID grupy.", "Otwór jest na złej ścianie: sprawdź pole Powierzchnia."]
            ),
            "Napisy / tekst": (
                "Napisy / tekst",
                "Dodaje napisy wypukłe, wklęsłe i etykiety na ścianach, panelach oraz pokrywce.",
                ["Wpisz tekst.", "Wybierz powierzchnię.", "Ustaw wysokość, głębokość i rozmiar.", "Sprawdź orientację w podglądzie."],
                ["Strzałki — przesuwanie", "Ctrl+C / Ctrl+V — kopiowanie", "Delete — usuń"],
                ["Dodaj napis", "Wklęsły / wypukły", "Obrót"],
                ["Napis jest odwrócony: zmień obrót lub stronę powierzchni.", "Tekst nie pojawia się w STL: sprawdź głębokość i aktywność elementu."]
            ),
            "Panele": (
                "Panele",
                "Konfiguruje PANEL 1 FRONT i PANEL 2 BACK, ich kieszenie, prowadnice, belki, wypustki i otwory.",
                ["Włącz panel.", "Ustaw wymiar i grubość.", "Dobierz kieszeń oraz luz.", "Dodaj otwory i sprawdź osadzenie."],
                ["2 / 4 — szybki widok panelu", "Tab / Shift+Tab — zmiana powierzchni", "Strzałki — przesuwanie"],
                ["Panel FRONT", "Panel BACK", "Kopiuj FRONT↔BACK", "Wybór części STL"],
                ["Panel nie wchodzi w kieszeń: zwiększ luz.", "Otwór trafia na ścianę: upewnij się, że powierzchnią jest panel_front lub panel_back."]
            ),
            "Szablony": (
                "Szablony",
                "Zapisuje i wczytuje gotowe konfiguracje obudów oraz modułów.",
                ["Wybierz szablon.", "Wczytaj go do projektu.", "Dostosuj wymiary.", "Zapisz jako nowy projekt lub własny szablon."],
                ["Ctrl+S — zapisz projekt"],
                ["Wczytaj szablon", "Zapisz szablon", "Biblioteka"],
                ["Szablon nadpisuje ustawienia: najpierw zapisz bieżący projekt.", "Brak szablonu: sprawdź katalog templates."]
            ),
            "SMART / FAST": (
                "SMART / FAST",
                "Udostępnia szybsze operacje, uproszczony podgląd OpenSCAD i automatyczne narzędzia projektu.",
                ["Wybierz tryb pracy.", "Ustaw zakres szybkiego podglądu.", "Uruchom generowanie.", "Przed finalnym STL wykonaj pełny render F6."],
                ["F5 — szybki podgląd", "F6 — pełny render"],
                ["FAST Preview", "SMART", "Test projektu"],
                ["Podgląd różni się od STL: finalny wynik oceniaj po F6.", "Generowanie trwa długo: ogranicz widoczne części."]
            ),
            "Podgląd": (
                "Podgląd",
                "Służy do wybierania, przesuwania i kontrolowania elementów oraz do przełączania pojedynczych widoków ścian i paneli.",
                ["Kliknij element, aby go zaznaczyć.", "Przeciągnij lub użyj strzałek.", "Dwuklik otwiera jego ustawienia.", "Tab przełącza ściany i panele."],
                ["Tab / Shift+Tab — następny/poprzedni, także AUTO widok, także AUTO", "1–8 — szybki wybór powierzchni", "Dwuklik — ustawienia elementu", "Esc — anulowanie zaznaczenia"],
                ["Elementy widoczne w assembly", "Wybór części STL", "Otwórz OpenSCAD"],
                ["Kliknięcie wybiera zły element: powiększ widok i kliknij środek obiektu.", "Widok nie odpowiada eksportowi: sprawdź niezależnie tryb Assembly i tryb STL."]
            ),
            "Eksport": (
                "Eksport",
                "Generuje SCAD, STL, PNG i zestawy wielu części jako osobne bryły lub oddzielne pliki.",
                ["Wybierz tryb eksportu.", "Wskaż części.", "Wygeneruj SCAD i sprawdź F6.", "Wyeksportuj STL lub paczkę plików."],
                ["F5 — podgląd", "F6 — render", "Ctrl+S — zapis projektu"],
                ["Generuj SCAD", "Eksport STL", "Paczka do druku", "Wybór części STL"],
                ["Eksportuje zły zestaw: sprawdź wskaźnik Assembly/Wybrane części.", "Slicer widzi jedną część: użyj Rozdziel na obiekty / Separate shells."]
            ),
            "Settings": (
                "Settings",
                "Zawiera skróty, opisy funkcji i przycisków, instrukcje, rozwiązania problemów, Centrum pomocy oraz Mapę programu.",
                ["Użyj globalnego wyszukiwania.", "Wybierz wynik.", "Otwórz opis w dużym oknie albo przejdź do właściwej zakładki."],
                ["Ctrl+kółko — rozmiar tekstu", "Enter — wybór wyniku"],
                ["Centrum pomocy", "Mapa programu", "Duże okno", "Kopiuj wybrany"],
                ["Nie widać pełnego opisu: użyj Duże okno.", "Za mały tekst: użyj A+ lub Ctrl+kółko."]
            ),
        }
        data = help_data.get(title, help_data["Podgląd"])
        section, description, workflow, shortcuts, buttons, problems = data

        win = tk.Toplevel(self)
        win.title(f"Pomoc kontekstowa — {section}")
        win.geometry("720x650")
        win.minsize(580, 460)
        try:
            win.transient(self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        top = ttk.Frame(win, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text=f"Pomoc dla zakładki: {section}", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(top, text=description, wraplength=680, justify="left").pack(fill="x", pady=(5, 3))

        body = ttk.Frame(win, padding=(10, 0, 10, 8))
        body.pack(fill="both", expand=True)
        text = tk.Text(body, wrap="word", font=("Segoe UI", 10), padx=10, pady=8, undo=False)
        scroll = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        text.tag_configure("h", font=("Segoe UI", 10, "bold"), spacing1=8, spacing3=3)
        text.tag_configure("b", lmargin1=10, lmargin2=24, spacing1=2, spacing3=2)
        for heading, items in (
            ("Sposób użycia", workflow),
            ("Najważniejsze skróty", shortcuts),
            ("Najważniejsze przyciski", buttons),
            ("Typowe problemy", problems),
        ):
            text.insert("end", heading + "\n", "h")
            for item in items:
                text.insert("end", "• " + item + "\n", "b")
        text.configure(state="disabled")

        actions = ttk.Frame(win, padding=(10, 0, 10, 10))
        actions.pack(fill="x")
        ttk.Button(actions, text="Przejdź do Settings", command=lambda: (self.select_tab_by_title("Settings"), win.destroy())).pack(side="left")
        ttk.Button(actions, text="Pomoc dla zaznaczonego elementu", command=self.open_context_help_for_selected_element).pack(side="left", padx=5)
        ttk.Button(actions, text="Kopiuj opis", command=lambda: self._copy_context_help_text(section, description, workflow, shortcuts, buttons, problems)).pack(side="left", padx=5)
        ttk.Button(actions, text="Zamknij", command=win.destroy).pack(side="right")
        try:
            win.bind("<Escape>", lambda _e: win.destroy())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


    def _selected_preview_help_kind(self):
        """FIX278F: normalizuje typ aktualnie zaznaczonego elementu podglądu."""
        selected = getattr(self, "preview_selected_element", None)
        if not isinstance(selected, dict):
            return "", {}
        return str(selected.get("kind", "") or ""), dict(selected.get("data", {}) or {})


    def open_context_help_for_selected_element(self):
        """FIX278F: pokazuje pomoc dopasowaną do konkretnego zaznaczonego elementu."""
        kind, data = self._selected_preview_help_kind()
        help_data = {
            "hole": (
                "Otwór / element presetu",
                "Zaznaczony otwór można przesuwać, edytować, kopiować i usuwać. Gdy należy do presetu złożonego, operacje grupowe zachowują wzajemne położenie wszystkich części.",
                ["Dwukliknij otwór, aby przejść do jego ustawień.", "Użyj strzałek lub przeciągania myszą do ustawienia pozycji.", "Dla presetu złożonego użyj obrotu, lustra, serii lub siatki grup."],
                ["Strzałki — przesuwanie", "Alt+R — obrót grupy", "Alt+X / Alt+Y — lustro", "Delete — usunięcie"],
                ["Przejdź do ustawień", "Duplikuj", "Seria kopii", "Siatka kopii"],
                ["Rozjechanie grupy: sprawdź wspólne ID presetu złożonego.", "Zła ściana: sprawdź pole Powierzchnia."]
            ),
            "panel": (
                "Panel FRONT / BACK",
                "Panel jest osobną częścią wsuwaną w kieszeń obudowy. Jego pozycja, grubość, luz, prowadnice i otwory są niezależne od ściany korpusu.",
                ["Sprawdź, czy panel jest włączony.", "Ustaw wymiary i położenie panelu.", "Dobierz luz kieszeni.", "Zweryfikuj osadzenie w widoku pojedynczym i OpenSCAD."],
                ["2 — PANEL 1", "4 — PANEL 2", "Tab / Shift+Tab — zmiana widoku", "Strzałki — przesuwanie"],
                ["Panel FRONT", "Panel BACK", "Kopiuj FRONT↔BACK", "Wybór części STL"],
                ["Panel nie wchodzi: zwiększ luz kieszeni.", "Otwór trafia w ścianę: przypisz go do panel_front lub panel_back."]
            ),
            "pcb_board": (
                "Płytka PCB",
                "Zaznaczenie PCB umożliwia zmianę jej położenia, wysokości Z, wymiarów, obrazu referencyjnego oraz rozmieszczenia mocowań.",
                ["Ustaw rozmiar PCB.", "Skoryguj X/Y/Z.", "Sprawdź obraz i strefy komponentów.", "Zweryfikuj słupki oraz kolizje."],
                ["Strzałki — przesuwanie PCB", "Ctrl+Z — Cofnij"],
                ["Ustawienia PCB", "Kalibracja obrazu", "Mocowania PCB"],
                ["PCB koliduje z panelem: zmień Z lub odległość od ściany.", "Obraz ma złą skalę: wykonaj ponowną kalibrację."]
            ),
            "pcb_clip": (
                "Mocowanie PCB",
                "Mocowanie PCB może być przesuwane niezależnie. Powinno znajdować się pod otworem płytki i mieścić się wewnątrz obudowy.",
                ["Otwórz ustawienia mocowania.", "Ustaw X/Y i wysokość.", "Dopasuj średnicę słupka i otworu.", "Sprawdź zgodność z PCB."],
                ["Strzałki — przesuwanie", "Delete — usuń", "Ctrl+D — duplikuj"],
                ["Dodaj mocowanie", "Duplikuj", "Rozstaw mocowań"],
                ["Mocowanie nie trafia w PCB: wyrównaj X/Y.", "Wychodzi poza korpus: zmniejsz pozycję lub średnicę."]
            ),
            "display": (
                "Element wyświetlacza LID",
                "Okno, ramka i słupki wyświetlacza są niezależnymi elementami pokrywki i mogą być ustawiane osobno.",
                ["Rozpoznaj zaznaczony typ: okno, ramka albo słupek.", "Ustaw jego pozycję.", "Dopasuj wystawanie i wysokość.", "Sprawdź kolizję z PCB i dachem LID."],
                ["Strzałki — przesuwanie", "Dwuklik — ustawienia", "8 — widok LID"],
                ["Okno wyświetlacza", "Ramka", "Słupki wyświetlacza"],
                ["Słupek wychodzi poza LID: zmniejsz pozycję.", "Ramka zasłania okno: sprawdź wspólny środek i margines."]
            ),
            "text": (
                "Napis / etykieta",
                "Napis może być wypukły lub wklęsły i jest przypisany do konkretnej ściany, panelu albo pokrywki.",
                ["Dwukliknij napis.", "Ustaw treść, rozmiar i głębokość.", "Sprawdź powierzchnię i obrót.", "Zweryfikuj wynik w OpenSCAD."],
                ["Strzałki — przesuwanie", "Ctrl+C / Ctrl+V — kopiowanie", "Delete — usuń"],
                ["Dodaj napis", "Wklęsły / wypukły", "Obrót"],
                ["Napis odwrócony: zmień obrót lub stronę.", "Brak w STL: zwiększ głębokość i sprawdź aktywność."]
            ),
            "preview_view": (
                "Ściana / widok pojedynczy",
                "Widok pojedynczy pozwala pracować na jednej ścianie lub panelu bez zmiany geometrii pozostałych części.",
                ["Użyj Tab lub klawiszy 1–8.", "Dopasuj widok do powierzchni.", "Zaznacz element i otwórz jego ustawienia."],
                ["Tab / Shift+Tab — następny/poprzedni, także AUTO", "1–8 — wybór powierzchni"],
                ["Tab ▶", "◀ Shift+Tab", "Elementy widoczne w assembly"],
                ["Tab nie działa: kliknij najpierw płótno podglądu.", "Widok różni się od STL: sprawdź tryb eksportu."]
            ),
            "edge_label": (
                "Etykieta ściany",
                "Etykieta wskazuje powierzchnię obudowy i pozwala szybko przejść do jej pojedynczego widoku oraz ustawień.",
                ["Kliknij etykietę.", "Sprawdź aktywną powierzchnię.", "Dodawaj elementy dopiero po potwierdzeniu właściwej ściany."],
                ["1–8 — szybki wybór", "Tab — następna powierzchnia"],
                ["Aktywna ściana", "Z podglądu"],
                ["Element dodaje się na złej ścianie: ustaw ręcznie aktywną powierzchnię."]
            ),
        }
        aliases = {
            "lid_post": "display", "lid_hole": "display", "display_post": "display",
            "label": "text", "text_label": "text", "panel_front": "panel", "panel_back": "panel",
            "post": "pcb_clip", "pcb_mount": "pcb_clip", "body": "preview_view", "lid": "preview_view",
        }
        normalized = aliases.get(kind, kind)
        record = help_data.get(normalized)
        if record is None:
            record = (
                "Zaznaczony element",
                "Dla tego typu elementu nie ma jeszcze szczegółowej karty. Użyj dwukliku, aby przejść do jego ustawień, albo otwórz pomoc bieżącej zakładki.",
                ["Dwukliknij zaznaczony element.", "Sprawdź właściwą zakładkę ustawień.", "W razie potrzeby użyj Cofnij po zmianie."],
                ["Ctrl+Z — Cofnij", "Esc — anulowanie zaznaczenia"],
                ["? Pomoc dla bieżącej zakładki", "Przejdź do ustawień"],
                ["Brak reakcji: upewnij się, że element jest rzeczywiście zaznaczony w podglądzie."]
            )
        section, description, workflow, shortcuts, buttons, problems = record
        detail = ""
        if data:
            useful = []
            for key in ("side", "target", "view", "edge", "index", "clip_id"):
                if key in data:
                    useful.append(f"{key}: {data.get(key)}")
            if useful:
                detail = "\nWybrane dane: " + ", ".join(useful)
        description += detail
        self._show_selected_element_help_window(section, description, workflow, shortcuts, buttons, problems)


    def _show_selected_element_help_window(self, section, description, workflow, shortcuts, buttons, problems):
        """FIX278F: wspólne okno pomocy dla zaznaczonego elementu."""
        win = tk.Toplevel(self)
        win.title(f"Pomoc dla elementu — {section}")
        win.geometry("760x650")
        win.minsize(620, 480)
        try:
            win.transient(self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        top = ttk.Frame(win, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text=f"Zaznaczony element: {section}", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(top, text=description, wraplength=700, justify="left").pack(fill="x", pady=(5, 3))
        body = ttk.Frame(win, padding=(10, 0, 10, 8))
        body.pack(fill="both", expand=True)
        text = tk.Text(body, wrap="word", font=("Segoe UI", 10), padx=10, pady=8, undo=False)
        scroll = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        text.tag_configure("h", font=("Segoe UI", 10, "bold"), spacing1=8, spacing3=3)
        text.tag_configure("b", lmargin1=10, lmargin2=24, spacing1=2, spacing3=2)
        for heading, items in (("Sposób użycia", workflow), ("Dostępne skróty", shortcuts), ("Powiązane przyciski", buttons), ("Typowe problemy", problems)):
            text.insert("end", heading + "\n", "h")
            for item in items:
                text.insert("end", "• " + str(item) + "\n", "b")
        text.configure(state="disabled")
        actions = ttk.Frame(win, padding=(10, 0, 10, 10))
        actions.pack(fill="x")
        ttk.Button(actions, text="Przejdź do ustawień elementu", command=lambda: self._jump_selected_help_to_settings(win)).pack(side="left")
        ttk.Button(actions, text="Dostępne akcje…", command=lambda: self.open_selected_element_action_center(win)).pack(side="left", padx=5)
        ttk.Button(actions, text="Pomoc bieżącej zakładki", command=lambda: (win.destroy(), self.open_context_help_for_active_tab())).pack(side="left", padx=5)
        ttk.Button(actions, text="Kopiuj opis", command=lambda: self._copy_context_help_text(section, description, workflow, shortcuts, buttons, problems)).pack(side="left", padx=5)
        ttk.Button(actions, text="Zamknij", command=win.destroy).pack(side="right")
        win.bind("<Escape>", lambda _e: win.destroy())


    def _jump_selected_help_to_settings(self, win=None):
        """FIX278F: przechodzi do ustawień aktualnie zaznaczonego elementu."""
        try:
            kind, data = self._selected_preview_help_kind()
            if kind:
                self.jump_to_selected_element_settings(kind, data)
            if win is not None:
                win.destroy()
        except Exception as exc:
            try:
                self.log_exception("_jump_selected_help_to_settings", exc)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


    def _copy_context_help_text(self, section, description, workflow, shortcuts, buttons, problems):
        """FIX278E: kopiuje kompletną pomoc kontekstową do schowka."""
        try:
            lines = [f"POMOC — {section}", "", description, ""]
            for heading, items in (("Sposób użycia", workflow), ("Najważniejsze skróty", shortcuts), ("Najważniejsze przyciski", buttons), ("Typowe problemy", problems)):
                lines.append(heading + ":")
                lines.extend("- " + str(item) for item in items)
                lines.append("")
            self.clipboard_clear()
            self.clipboard_append("\n".join(lines))
            self.update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

