"""
FIX278W1610 — pełna stabilizacja E2E.

Moduł zawiera stałe, ścieżki, pomoc, logowanie, presety, helpery,
kompatybilne delegaty SCAD i lekki kontener zakładek.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import json
import hashlib
import copy
import math
import os
import re
import sys
from html import escape as html_escape
from datetime import datetime, timedelta
import subprocess
import shutil
import struct
import textwrap
import webbrowser
import traceback
import time
import tempfile
import signal
import zlib
import zipfile
import csv
import uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except Exception:
    Image = None
    ImageTk = None
    PIL_AVAILABLE = False

from caselab_runtime.print_package import PrintExportCancelled


from caselab_app.version import APP_NAME, APP_VERSION, APP_VERSION_LABEL
from caselab_app.resource_paths import app_data_root, bundle_root, bundled_resource_dir, bundled_resource_path

from caselab_app.reference_lid_compat import (
    prepare_z46_reference_for_params,
    procedural_usb_pocket_fallback_required,
    approved_test3_half_upper_reference_available,
    TEST3_APPROVED_REFERENCE_CENTER_X,
    TEST3_APPROVED_REFERENCE_CENTER_Y,
)
from caselab_geometry.hole_shapes import (
    BASIC_HOLE_SHAPES,
    SPECIAL_HOLE_SHAPES,
    ALL_HOLE_SHAPES,
)
from caselab_geometry.scad_context import (
    GeometryContext,
    round_post_circle_safe_diameter,
)
APP_ROOT = app_data_root()
BUNDLE_ROOT = bundle_root()

DEFAULT_OUTPUT_DIR = APP_ROOT / "output"
CONFIG_PATH = APP_ROOT / "caselab3d_config.json"
CONFIG_BACKUP_PATH = APP_ROOT / "caselab3d_config.backup.json"
TECH_LOG_PATH = APP_ROOT / "CaseLab3D_LOG.txt"
PROJECTS_DIR = APP_ROOT / "projekty"
PROJECT_BACKUPS_DIR = PROJECTS_DIR / "backups"
PROJECT_RECOVERY_DIR = PROJECTS_DIR / "autosave_recovery"
UNTITLED_RECOVERY_NAME = "BEZ_NAZWY.autosave.caselab.json"
TEMPLATES_DIR = APP_ROOT / "templates"
BUNDLED_TEMPLATES_DIR = bundled_resource_dir("templates")

def _sync_bundled_templates_to_writable_dir() -> None:
    try:
        io_fs.ensure_directory(TEMPLATES_DIR, parents=True, exist_ok=True)
        if BUNDLED_TEMPLATES_DIR.exists() and BUNDLED_TEMPLATES_DIR.resolve() != TEMPLATES_DIR.resolve():
            for src in BUNDLED_TEMPLATES_DIR.glob("*.json"):
                dst = TEMPLATES_DIR / src.name
                if not dst.exists():
                    io_fs.copy_metadata(src, dst)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

_sync_bundled_templates_to_writable_dir()
OPENSCAD_DIR = APP_ROOT / "OpenSCAD"
CUSTOM_PRESETS_PATH = APP_ROOT / "caselab3d_hole_presets.json"
PRESET_USER_PLUGIN_DIR = APP_ROOT / "presets" / "user"
PRESET_REJECTED_REPORT_PATH = APP_ROOT / "presets" / "PRESETY_ODRZUCONE.txt"
CUSTOM_TEXT_PRESETS_PATH = APP_ROOT / "caselab3d_text_presets.json"
PANEL_SETTINGS_DIR = APP_ROOT / "panel_settings"
PANEL_ELEMENTS_DIR = APP_ROOT / "panel_elements"
OPENSCAD_DOWNLOAD_URL = "https://openscad.org/downloads.html"

UI_LABEL_WIDTH = 17
UI_ENTRY_WIDTH = 7
UI_COMBO_WIDTH = 11
UI_LABEL_COL_MINSIZE = 110
UI_ENTRY_COL_MINSIZE = 56
UI_UNIT_COL_MINSIZE = 28


CASELAB_HELP_TEXT = r"""
CASELAB 3D — INSTRUKCJA UŻYTKOWNIKA
====================================

1. PODSTAWOWY SPOSÓB PRACY
--------------------------
CaseLab 3D tworzy parametryczną obudowę z osobnych części:
• BODY — dolna część obudowy,
• LID — pokrywka,
• PANEL FRONT i PANEL BACK — panele wsuwane,
• BATTERY COVER — klapka baterii LiPo,
• elementy dodatkowe: PCB, słupki, otwory, napisy, przegrody i zatrzaski.

Zalecana kolejność:
1) ustaw wymiary BODY,
2) skonfiguruj LID,
3) dodaj PCB i słupki,
4) skonfiguruj LiPo,
5) ustaw panele,
6) dodaj otwory i napisy,
7) uruchom Audyt,
8) sprawdź przekrój X/Y,
9) uruchom Test projektu,
10) eksportuj osobne STL.

2. PIERWSZY PASEK — PLIK I EDYCJA
---------------------------------
Nowy — tworzy nowy projekt.
Zapisz — zapisuje aktualny projekt JSON.
Zapisz jako — zapisuje projekt pod nową nazwą.
Otwórz — otwiera zapisany projekt.
Odśw — odświeża podgląd.
PNG — zapisuje aktualny podgląd jako obraz.
Ukł — przywraca domyślny układ okna.
Res — zeruje przesunięcia i skalę podglądu.
Cofnij / Ponów — cofa albo przywraca zmianę parametrów.
Pomoc — otwiera tę instrukcję.

Cięcie — steruje położeniem płaszczyzny przekroju.
• przekrój X: cięcie od lewej do prawej,
• przekrój Y: cięcie od FRONT do BACK,
• przycisk 0: ustawia cięcie w środku.
Przekrój nie zmienia modelu ani STL.

Profil druku — gotowy zestaw tolerancji drukarki.
Samo wybranie profilu niczego nie zmienia. Dopiero Zastosuj wpisuje wartości do projektu.

3. GÓRNY PASEK NARZĘDZI
-----------------------
Aktywna powierzchnia — określa, z którą ścianą pracujesz: front, back, left, right, bottom, lid, lid_inside, panel_front, panel_back lub all.
Z elem. — ustawia powierzchnię na podstawie zaznaczonego elementu.
Z podgl. — ustawia powierzchnię na podstawie wyboru w podglądzie.
Rzut — wybiera widok: auto, top, spód, bottom inside, lid, lid inside, front/front inside, back/back inside, left/left inside, right/right inside, panele i przekroje.
Z rzutu — ustawia aktywną powierzchnię zgodnie z aktualnym rzutem.
Audyt — pełna kontrola projektu.
Raport — podsumowanie aktualnych parametrów.
Wariant — zapisuje wariant projektu.
Projekty — pokazuje projekty w bieżącym folderze.
Bezpiecznie — ogranicza przypadkowe przesuwanie i modyfikacje.
Napraw wpust — pomaga skorygować grubość ścian przy wpuszczanych panelach.

Siatka — pokazuje siatkę.
Snap — przyciąga przesuwane elementy do zadanego kroku.
HUD — pokazuje informacje na podglądzie.
Prow. — pokazuje linie pomocnicze.
Blok — blokuje wybrany element.
Przełączniki Body/Lid/Front/Back/Left/Right/Spód/Inside/Osie/rant/mont./zatrz. sterują widocznością elementów podglądu.

4. ZAKŁADKA OBUDOWA
-------------------
Wymiary zewnętrzne — szerokość, długość i wysokość BODY.
Grubość dna — grubość dolnej płyty.
Ściany FRONT/BACK/LEFT/RIGHT — mogą mieć różne grubości.
Przyciski 2.0 / 2.4 / 3.0 ustawiają wspólną grubość ścian.
F=B kopiuje FRONT do BACK, L=P kopiuje LEFT do RIGHT.

Kształt:
• prostokątny,
• okrągły.

Narożniki:
• round — zaokrąglone,
• chamfer — fazowane,
• sharp — ostre.
Promień określa wielkość zaokrąglenia lub fazy.

Szybkie rozmiary są wartościami startowymi. Zawsze można je później zmienić.

5. ZAKŁADKA POKRYWKA
--------------------
Typ pokrywki:
• flat — płaska,
• inner_rim — rant wchodzi do wnętrza BODY,
• outer_skirt — pokrywka nachodzi na zewnątrz obudowy.

Luz pokrywki — odstęp montażowy między rantem i BODY.
Grubość pokrywki — grubość płyty LID.
Rant — centruje pokrywkę.
Zatrzaski — zamknięcie bez śrub.
Elementy montażowe — słupki, otwory i inne konstrukcje od spodu LID.

Wyświetlacz w LID może mieć:
• okno,
• kieszeń/ramkę od spodu,
• słupki montażowe,
• osobną ramkę dociskową.

6. ŚRUBY I SŁUPKI
-----------------
Profile M2, M2.5 i M3 ustawiają typowe średnice.
Słupki BODY wychodzą z dna.
Słupki LID schodzą od pokrywki.

Tryby położenia:
• automatycznie względem PCB,
• względem narożników,
• ręczne X/Y.

Auto słupki PCB rozmieszcza słupki według wymiarów płytki.
Przelicz ręczne XY zapisuje pozycje automatyczne jako zwykłe współrzędne do dalszej edycji.

7. PCB
-----
Parametry PCB:
• szerokość,
• długość,
• grubość,
• położenie X/Y,
• PCB Z.

WAŻNE: PCB Z oznacza wysokość spodu PCB nad górną powierzchnią wewnętrznego dna. Nie dodawaj drugi raz grubości dna.

Biblioteka PCB zawiera gotowe wymiary popularnych modułów. Wymiary są startowe — klony mogą się różnić.

Strefa elementów nad PCB:
• Elementy nad PCB — maksymalna wysokość komponentów,
• Margines — dodatkowy zapas bezpieczeństwa.
W OpenSCAD zielona bryła pokazuje płytkę, a pomarańczowa bryła strefę komponentów. Obie są pomocnicze i nie trafiają do STL.

Auto PCB Z nad LiPo oblicza minimalną bezpieczną wysokość PCB nad wnęką baterii i synchronizuje słupki.

8. LiPo I KLAPKA BATERII
------------------------
Wymiary baterii — rzeczywista szerokość, długość i wysokość akumulatora.
Luz wnęki — dodawany z każdej strony baterii.
Grubość ścian wnęki — grubość konstrukcji wokół baterii.
Wysokość wnęki — wysokość konstrukcji.
Otwory przewodów są dostępne po stronach LEFT i RIGHT.

Klapka ma:
• zewnętrzny kołnierz,
• środkową wypukłość/język,
• otwory i gniazda śrub.

Środkowa wypukłość jest liczona z wewnętrznego światła wnęki, bez doliczania grubości jej ścian.

9. PANELE FRONT I BACK
----------------------
Panel i kieszeń to różne elementy:
• panel — osobna część eksportowana do STL,
• kieszeń/szyny/belka — część BODY prowadząca panel.

Z kieszeni oznacza początek kieszeni od podłogi BODY.
Z kieszeni = 0 oznacza start przy podłodze z małym technicznym wtopieniem.

Opcje:
• lewa/prawa szyna,
• dolny STOP,
• wypustki/blokada,
• blokada panelem od pokrywki,
• wolny środek dla PCB i złączy.

Wolny środek może mieć wartość liczbową albo auto. Auto zwykle oznacza szerokość PCB + 4 mm.

F→B i B→F kopiują ustawienia panelu.
Geometria zapisuje sam panel i kieszeń.
Gotowy moduł zapisuje panel razem z otworami, napisami i wypustkami.

10. OTWORY
----------
Powierzchnia określa miejsce otworu: front, back, left, right, bottom, lid, lid_inside, panel_front lub panel_back.

Typowe kształty:
• prostokąt,
• zaokrąglony prostokąt,
• koło,
• owal,
• szczelina,
• USB, HDMI, DB9, RJ45 i inne presety.

X/Y/Z oznaczają położenie zależne od powierzchni.
Szerokość/średnica i wysokość/długość określają rozmiar.
Głębokość musi przejść przez materiał, gdy otwór ma być na wylot.

Biblioteka może zawierać pojedynczy otwór lub zestaw, np. DB9 z dwoma śrubami.
Duplikuj tworzy kopię.
Lustro X/Y odbija element.
Kopia X/Y tworzy lustrzaną kopię i pozostawia oryginał.

WAŻNE: otwór w panelu FRONT musi mieć powierzchnię panel_front, nie front.

11. NAPISY
----------
Tryby:
• wypukły,
• grawerowany/wklęsły,
• wycinany na wylot.

Parametry:
• treść,
• powierzchnia,
• X/Y/Z,
• rozmiar,
• głębokość/wysokość,
• obrót,
• font,
• wyrównanie.

Lock pozycji chroni napis przed przesunięciem.
Biblioteka napisów pozwala zapisywać często używane etykiety.

12. WNĘTRZE I PRZEGRODY
-----------------------
Przegrody dzielą wnętrze na komory.
Ustawiasz kierunek, liczbę, grubość, wysokość i pozycje.
Oblicz wymiary komórek pokazuje rzeczywisty rozmiar przestrzeni po uwzględnieniu ścian i przegród.

13. SZABLONY
------------
Szablony są kompletnymi projektami startowymi.
Utwórz z szablonu ładuje gotowy projekt.
Zapisz jako szablon zapisuje aktualny projekt do biblioteki.

14. EKSPORT
-----------
Tryby eksportu:
• assembly — całe złożenie do kontroli,
• body — dolna część,
• lid — pokrywka,
• panel_front,
• panel_back,
• display_clamp — ramka wyświetlacza,
• battery_cover — klapka LiPo.

Assembly zwykle służy tylko do oglądania. Do druku eksportuj części osobno.

Zapisz SCAD — tworzy plik OpenSCAD.
Eksport STL — uruchamia OpenSCAD i tworzy STL.
PNG — generuje obraz podglądu.
Galeria HTML — tworzy stronę z podglądami.
Paczka do druku — zbiera pliki projektu i wydruku.

15. AUDYT I TEST PROJEKTU
-------------------------
Audyt sprawdza m.in.:
• wymiary BODY i LID,
• wysokość PCB,
• kolizje PCB, LiPo i elementów LID,
• panele i kieszenie,
• złącza,
• klapkę i śruby,
• grubości ścian,
• gotowość eksportu.

Ostrzeżenie nie zawsze oznacza błąd. Może informować o ciasnym luzie albo świadomie wystającym złączu.

Test projektu dodatkowo:
• generuje SCAD aktywnych części,
• generuje STL,
• sprawdza liczbę trójkątów,
• sprawdza rozmiar i wymiary STL,
• zapisuje raport tekstowy.

16. PRAKTYCZNE ZASADY
---------------------
• Najpierw ustaw BODY, dopiero potem PCB, panele i otwory.
• Po zmianie wymiarów obudowy ponownie sprawdź PCB, panele i złącza.
• PCB Z jest liczone od wewnętrznego dna.
• Panel i jego kieszeń mogą mieć niezależne położenia.
• Używaj przekrojów X/Y do kontroli wysokości.
• Przed wydrukiem uruchom Audyt i Test projektu.
• Eksportuj części do STL osobno.
• Wymiary gotowych profili zawsze porównaj z fizycznym elementem suwmiarką.

17. KREATOR NOWEJ OBUDOWY — SZCZEGÓŁOWY OPIS WSZYSTKICH PÓL
============================================================
Kreator tworzy nowy punkt startowy i zastępuje aktualne parametry projektu po zatwierdzeniu. Nie jest osobnym typem modelu — po zakończeniu wszystkie wartości trafiają do zwykłych zakładek i można je dalej ręcznie poprawiać.

Przed użyciem kreatora:
• zapisz aktualny projekt, jeśli chcesz do niego wrócić,
• zmierz fizyczną płytkę, baterię i złącza suwmiarką,
• pamiętaj, że wymiary klonów ESP32, USB, DB9 i OLED mogą się różnić.

17.1. CO WKŁADASZ DO ŚRODKA
----------------------------
Typ projektu
• Elektronika / płytka PCB — kreator oblicza obudowę z wymiarów PCB, tworzy podgląd płytki i może utworzyć mocowania.
• Pudełko / organizer — nie wymusza PCB ani słupków elektronicznych; służy do zwykłego pudełka lub przegród.
Typ projektu określa logikę startową, ale nie blokuje późniejszej ręcznej edycji.

Szablon
Wybiera gotowy zestaw początkowych wartości, np. DB9 + USB-C. Szablon może zaznaczyć typowe elementy, ustawić płytkę, panele i złącza. Po wybraniu szablonu wszystkie pola nadal można zmienić przed utworzeniem projektu.

Nazwa projektu
Nazwa używana w tytule projektu i jako propozycja nazwy pliku. Gdy włączysz „Napis z nazwą”, ta treść może zostać umieszczona na obudowie.

Zamknięcie
• Śruby M2 / M2.5 / M3 — tworzy konfigurację słupków i otworów odpowiednią dla śrub.
• Na zatrzaski — tworzy elementy zatrzaskowe pokrywki.
• Na wcisk od góry — pokrywka jest centrowana i osadzana na górze BODY.
• Nasadzana na górną krawędź — pokrywka obejmuje lub opiera się na górnej części obudowy.
• Pokrywka rant — tworzy wewnętrzny rant centrujący.
• Bez śrub — prostsze zamknięcie bez automatycznych śrub i słupków.
Wybrany sposób wpływa na wysokość zajętą pod pokrywką i bezpieczny zakres paneli.

Mocowanie PCB
• Słupki z otworami — cztery słupki pod PCB z otworami pod śruby.
• Słupki z otworem + tylna podpora — przednie mocowanie śrubowe i podparcie tylnej części PCB.
• Wsuwana płytka w słupki — PCB wsuwa się w szczeliny; domyślny kierunek to FRONT → BACK.
• Uchwyty krawędziowe — płytka jest podparta za krawędzie.
• Zatrzaski/klipsy krawędziowe — płytka jest wciskana w klipsy.
• Bez mocowania — kreator tworzy obrys PCB bez automatycznych uchwytów.

Panel FRONT / Panel BACK — sposób montażu
• wpuszczany od przodu — panel wkładany od zewnętrznej strony ściany,
• wpuszczany od środka — panel osadzany od wnętrza,
• wsuwany od góry — panel wprowadzany pionowo w prowadnice.
To ustawienie dotyczy sposobu osadzenia. Sam panel musi być dodatkowo włączony w „Elementach startowych”.

17.2. WIELKOŚĆ PANELI FRONT / BACK
----------------------------------
Z panelu jako
• środek — wartość Z oznacza wysokość środka panelu,
• dół panelu — wartość Z oznacza wysokość dolnej krawędzi panelu od dołu BODY; kreator sam przelicza środek.

Panel FRONT / BACK — X
Przesunięcie środka panelu w lewo lub prawo. 0 oznacza środek obudowy. Wartość dodatnia przesuwa w prawo patrząc na daną ścianę, ujemna w lewo.

Panel FRONT / BACK — Z
Wysokość panelu. Znaczenie zależy od „Z panelu jako”. Można wpisać liczbę, „środek”, „center” lub „auto”.

Panel FRONT / BACK — W
Szerokość panelu. Liczba oznacza mm. „auto” dobiera szerokość do aktualnej obudowy i prowadnic.

Panel FRONT / BACK — H
Wysokość panelu. Liczba oznacza mm. „auto” dobiera rozsądną wysokość z uwzględnieniem dna, pokrywki i górnego luzu.

Podsumowanie pod polami
Pokazuje obliczony dół i górę panelu oraz bezpieczny zakres. Gdy góra panelu przekracza limit rantu pokrywki, zmniejsz H lub obniż Z.

17.3. PARAMETRY PCB I WYSOKOŚĆ OBUDOWY
---------------------------------------
Szerokość PCB X
Rzeczywisty wymiar płytki lewo–prawo. Wpływa na szerokość BODY, położenie słupków, wolny środek paneli i kontrolę bocznych luzów.

Długość PCB Y
Rzeczywisty wymiar w kierunku FRONT–BACK. Wpływa na długość obudowy oraz pozycję złączy przednich i tylnych.

Grubość PCB
Fizyczna grubość laminatu. Typowa płytka ma 1.6 mm, ale należy ją zmierzyć. Wartość wpływa na szczeliny uchwytów i wysokość górnej powierzchni PCB.

Wysokość elementów na PCB
Najwyższy element nad górną powierzchnią płytki: złącze, kondensator, przekaźnik, radiator itp. Kreator używa tej wartości do obliczenia potrzebnej wysokości wnętrza.

Margines boczny PCB
Wolna przestrzeń z każdej strony PCB. Mały margines daje kompaktową obudowę, ale utrudnia montaż i prowadzenie przewodów. Praktycznie zacznij od 2–4 mm, a przy przewodach lub dużych złączach zwiększ.

Zapas nad PCB/elementami
Odległość od najwyższego elementu do najniższego elementu pokrywki. Nie jest wysokością komponentów — jest dodatkowym wolnym miejscem. Dla sztywnych elementów zwykle 2–4 mm; dla przewodów więcej.

Grubość podstawy / bottom
Fizyczna grubość dna BODY. Typowo 2.0–3.0 mm. To nie jest wysokość słupków ani wolna przestrzeń pod PCB.

Elementy pod PCB
Maksymalna wysokość elementów wystających pod płytką: piny, lut, moduł, przewody. Przy mocowaniu wsuwanym kreator podnosi dolną część szczeliny ponad tę wartość z zapasem.

17.4. LiPo PŁASKI POD PCB
-------------------------
LiPo płaski pod PCB
Włącza obliczenia akumulatora umieszczonego poziomo pod PCB. Po wyłączeniu pozostałe pola LiPo nie wpływają na projekt.

LiPo X wymiar
Szerokość akumulatora w osi X. Wpisz wymiar samej baterii bez własnego zapasu.

LiPo Y wymiar
Długość akumulatora w osi Y.

LiPo grubość Z
Maksymalna rzeczywista grubość baterii. Dla LiPo warto uwzględnić tolerancję producenta i nie ściskać ogniwa.

Luz nad LiPo
Minimalna pionowa odległość pomiędzy górą baterii/wnęki a spodem PCB. W aktualnym projekcie 0.8 mm daje wyraźne rozdzielenie; dla baterii mogącej lekko puchnąć warto rozważyć większy luz.

LiPo pozycja X / Y
Położenie środka baterii względem środka wnętrza. 0/0 oznacza środek. Przesunięcie baterii wpływa na kolizje ze słupkami, śrubami, panelami i przewodami.

Auto powiększ przestrzeń pod PCB
Automatycznie podnosi PCB/słupki, jeśli bateria lub wnęka wymaga większej wysokości. Gdy wyłączone, kreator pozostawia ręcznie podane wysokości i audyt może zgłosić kolizję.

17.5. RAMKA / UCHWYT LiPo NA DNIE
----------------------------------
Ramka/uchwyt LiPo na dnie
Tworzy prostą ramkę trzymającą baterię od góry wnętrza BODY. Nie należy jej mylić z pełną wnęką od spodu. Przy włączonej pełnej wnęce część starszych elementów ramki może być celowo ignorowana.

Ramka LiPo ścianka
Grubość ścianek ramki wokół akumulatora.

Ramka LiPo wysokość
Wysokość ramki ponad wewnętrzne dno.

Ramka LiPo luz
Luz XY między baterią a wewnętrzną powierzchnią ramki. Jest stosowany z każdej strony.

Ramka LiPo stopery
Dodaje końcowe ograniczniki zapobiegające przesuwaniu baterii.

Kanał przewodów LiPo
Dodaje przerwę lub kanał wyjścia przewodów z ramki.

Kanał strona
Strona wyprowadzenia kanału. Używaj wartości FRONT, BACK, LEFT lub RIGHT zgodnie z orientacją projektu.

Kanał W
Szerokość kanału przewodów. Powinna pomieścić przewody wraz z izolacją i luzem montażowym.

17.6. PEŁNA WNĘKA/KIESZEŃ LiPo OD SPODU
---------------------------------------
Wnęka/kieszeń LiPo od spodu
Tworzy konstrukcję baterii dostępną od spodniej strony BODY i współpracującą z klapką serwisową. Przy aktywnej klapce dolna krawędź ramki wnęki kończy się na poziomie podfrezowania pod klapkę, dzięki czemu klapka może licować ze spodem BODY.

Wnęka ścianka
Grubość ścian konstrukcji wnęki. Nie jest dodawana do środkowej wypukłości klapki — wypukłość pasuje do wewnętrznego światła.

Wnęka wysokość
Całkowita wysokość konstrukcji wnęki. Musi zapewnić miejsce na baterię i cienki sufit od strony PCB.

Wnęka luz
Luz XY pomiędzy baterią a wnętrzem wnęki. Wymiar wewnętrzny wynosi bateria + 2 × luz.

Wnęka otwory przewodów
Włącza dwa otwory przewodów w ściance wnęki.

Wnęka strona przewodów
Dozwolone strony w finalnej geometrii to LEFT lub RIGHT. Określa ścianę wnęki z otworami.

Wnęka otwór przewodu D
Średnica pojedynczego otworu przewodu. Zmierz przewód z izolacją; nie ustawiaj średnicy dokładnie równej przewodowi.

Wnęka rozstaw otworów
Odległość osi dwóch otworów przewodów.

Klapka serwisowa LiPo
Dodaje osobną część BATTERY COVER zamykającą otwór od spodu.

Klapka na śruby
Dodaje mocowanie klapki śrubami. Po wyłączeniu klapka może nadal istnieć, ale wymaga innego sposobu zamocowania ręcznego.

17.7. AUTOMATYCZNE MOCOWANIE PCB
---------------------------------
Auto słupki wsuwanej PCB
Działa tylko z „Wsuwana płytka w słupki”. Ustawia wysokość słupków, położenie szczeliny i odsunięcia na podstawie PCB i elementów pod nią.

Auto słupki z otworem pod PCB
Działa z mocowaniem „Słupki z otworami”. Rozmieszcza cztery słupki względem obrysu PCB, a nie narożników całej obudowy.

Margines słupków od krawędzi PCB
Odległość środka słupka od krawędzi PCB. Musi odpowiadać rzeczywistemu rozmieszczeniu otworów lub bezpiecznemu miejscu pod laminatem. Po kreatorze każdy słupek można poprawić ręcznie.

Wysokość słupków PCB
Ręczna wysokość podstawowych słupków nad wewnętrznym dnem. Przy aktywnym auto może zostać przeliczona.

Średnica słupków PCB
Zewnętrzna średnica słupka. Za mała średnica osłabia słupek, szczególnie przy otworze i druku warstwowym.

Odsunięcie słupków
Odsunięcie od narożników obudowy w starszym/narożnym trybie pozycjonowania. Nie zawsze odpowiada marginesowi od PCB.

17.8. AUTOMATYCZNY OFFSET PCB ZE ZŁĄCZY
----------------------------------------
Auto offset PCB ze złączy
Oblicza długość obudowy i położenie PCB Y tak, aby złącze przednie i tylne znalazły się blisko swoich paneli. Po wyłączeniu używany jest ręczny „PCB Y offset”.

DB9/front wystaje poza PCB
Odległość czoła przedniego złącza poza przednią krawędź laminatu. Dla badanego DB9 około 6 mm. Nie jest to wysokość ani szerokość złącza.

USB/back wystaje poza PCB
Odległość tylnego złącza poza tylną krawędź PCB. Gdy USB-C kończy się równo z laminatem, wpisz 0.

Luz DB9 do FRONT
Docelowa odległość czoła DB9 od wewnętrznej powierzchni panelu FRONT. Typowo 1.0–1.5 mm. Zbyt duża wartość chowa złącze, zbyt mała może powodować kolizję.

Luz USB do BACK
Docelowy luz tylnego złącza/krawędzi PCB do panelu BACK.

PCB Y offset
Ręczne przesunięcie PCB i jego automatycznych mocowań w osi FRONT–BACK. Wartość dodatnia przesuwa PCB w stronę BACK. W trybie auto pole jest wynikiem obliczeń.

17.9. PANELE BLISKO PCB
------------------------
Cienki panel BACK przy PCB
Ustawia cienki panel tylny, przydatny dla USB-C znajdującego się blisko krawędzi PCB.

Grubość cienkiego panelu
Fizyczna grubość panelu. 1.2 mm jest cienkie; dla większej sztywności PETG/ABS rozważ 1.5 mm, jeśli geometria złącza na to pozwala.

FRONT blisko PCB / wolny środek
Dzieli dolny STOP/belki panelu na boczne fragmenty i pozostawia środek bez materiału dla PCB lub DB9.

Wolny środek FRONT W
Szerokość przerwy w środku. „auto” oznacza szerokość PCB + zapas. Można wpisać ręczną liczbę w mm.

BACK blisko PCB / wolny środek
Analogiczna funkcja dla panelu BACK i np. USB-C.

Wolny środek BACK W
Szerokość wolnego środka panelu BACK; przyjmuje liczbę, „auto” albo puste pole.

Luz panelu
Luz pomiędzy panelem a kieszenią/prowadnicą. Dla dobrze skalibrowanego PLA może wystarczyć 0.25–0.35 mm, dla PETG/ABS częściej 0.35–0.5 mm.

17.10. WYPUSTKI WCISKANE PANELI
--------------------------------
Wypustki liczba 0/2/4
0 wyłącza wypustki. 2 tworzy parę, 4 tworzy cztery punkty docisku. Wypustki powstają tylko tam, gdzie ramka BODY ma materiał.

Wypustka W
Szerokość pojedynczej wypustki w płaszczyźnie panelu.

Wypustka H
Wysokość wypustki.

Wypustka głębokość
Jak daleko wypustka wchodzi w gniazdo lub wystaje z panelu.

Luz gniazda wypustki
Dodatkowy luz w gnieździe. Zbyt mały uniemożliwi złożenie; zbyt duży osłabi docisk.

17.11. ŚCIANY, NAROŻNIKI I POKRYWKA
------------------------------------
Ścianka wspólna
Wartość wpisywana do FRONT, BACK, LEFT i RIGHT, gdy „Osobne ścianki” jest wyłączone.

Osobne ścianki FRONT/BACK/LEFT/RIGHT
Pozwala niezależnie dobrać każdą ścianę. Przydatne dla paneli, DB9, USB lub ściany wymagającej większej wytrzymałości.

Ścianka FRONT / BACK / LEFT / RIGHT
Używane tylko przy aktywnej opcji osobnych ścian. Zmiana grubości wpływa na wymiar wnętrza, pozycję paneli i kontrolę złączy.

Promień narożników
Promień zewnętrznych narożników obudowy. Musi być sensowny względem szerokości, długości i grubości ścian.

Wsunięcie rantu pokrywki
Odległość rantu od zewnętrznej krawędzi LID. Musi być większa od 0. Zbyt mała może nałożyć rant na krawędź, zbyt duża zmniejsza powierzchnię prowadzenia.

Materiał
• PLA — zwykle najmniejsze luzy,
• PETG — średnie luzy i większa elastyczność,
• ABS/ASA — uwzględnij skurcz i zwykle większy luz.
Materiał ustawia wartości orientacyjne; profil drukarki i realna kalibracja są ważniejsze.

17.12. ELEMENTY STARTOWE — CO DODAJE KAŻDY PRZEŁĄCZNIK
-------------------------------------------------------
USB-C na przedniej ścianie
Dodaje zaokrąglony otwór USB-C. Ostateczną ścianę wybierasz w sekcji pozycji; nazwa przełącznika jest tylko opisem historycznym.

Micro USB / serwis
Dodaje mniejszy otwór Micro USB.

Otwór zasilania DC
Dodaje okrągły otwór pod gniazdo zasilania.

RJ45 / Ethernet
Dodaje prostokątny otwór pod złącze Ethernet.

DB9 PCB 17.8 × 9.2 / śruby 25
Dodaje zestaw trzech otworów: główny kształt DB9 oraz dwa otwory śrub z rozstawem 25 mm. Liczba zestawów dotyczy całego kompletu.

Przepust przewodu
Dodaje okrągły otwór na kabel.

LED 5 mm
Dodaje otwór LED. Domyślnie na LID, ale można wybrać inną powierzchnię.

Przycisk 6 mm
Dodaje okrągły otwór przycisku.

Przełącznik prostokątny
Dodaje prostokątny/zaokrąglony otwór pod przełącznik.

Okno OLED/TFT
Na LID może utworzyć okno wyświetlacza; na innej ścianie jest traktowane jako zwykłe wycięcie.

Wentylacja w pokrywce
Dodaje zestaw szczelin na LID.

Wentylacja boczna
Dodaje szczeliny na wybranej ścianie pionowej.

Otwory czujnika / dźwięku
Dodaje grupę małych otworów, zwykle na pokrywce.

Panel FRONT / BACK jako osobny moduł
Włącza generowanie oddzielnego panelu i używa parametrów X/Z/W/H z górnej sekcji kreatora.

Przegrody wewnętrzne
Włącza startowe przegrody dla organizera. Szczegóły można potem ustawić w zakładce Wnętrze.

Otwory montażowe w dnie
Dodaje startowy zestaw otworów montażowych w BOTTOM.

Napis z nazwą
Dodaje napis. Gdy pole treści jest puste, używa nazwy projektu.

Opisy I/O przy złączach
Dodaje typowe podpisy przy zaznaczonych złączach.

Ilość ×
Pole przy elemencie określa liczbę sztuk lub zestawów. Kreator rozsuwa wiele elementów symetrycznie wokół pozycji bazowej. Wpisuj liczbę całkowitą co najmniej 1; dla DB9 jedna sztuka oznacza jeden DB9 z dwiema śrubami.

17.13. POZYCJE ELEMENTÓW STARTOWYCH
-----------------------------------
Wybór ściany
Każdy element może trafić na: front, back, left, right, lid, bottom, panel_front albo panel_back. Panel musi być włączony, jeśli otwór ma być umieszczony na panelu.

Pierwsza współrzędna X
Na większości powierzchni przesuwa element w lewo/prawo. 0 oznacza środek.

Druga współrzędna Z/Y
• dla FRONT/BACK/LEFT/RIGHT/panel_front/panel_back oznacza wysokość Z,
• dla LID i BOTTOM oznacza pozycję Y.
Można wpisać liczbę albo „środek”, „center”, „auto”.

USB-C / Micro / Przełącznik / DC / RJ45 / DB9 / Przewód
Każdy wiersz ma osobny wybór ściany i własne X oraz Z/Y. Pozycja dotyczy środka otworu lub środka całego zestawu.

LED / Przycisk / OLED
Domyślnie używają LID i współrzędnych X/Y. Po zmianie na ścianę pionową druga wartość jest interpretowana jako Z.

Napis — treść
Tekst do utworzenia. Puste pole oznacza nazwę projektu.

Napis — ściana i pozycja
Analogicznie do otworów: na LID/BOTTOM X/Y, na ścianach pionowych X/Z.

17.14. PODSUMOWANIE KREATORA
-----------------------------
Podsumowanie pokazuje wartości wynikowe przed utworzeniem projektu, m.in.:
• obliczone wymiary BODY,
• wybraną pokrywkę i mocowanie PCB,
• położenie i rozmiary paneli,
• złącza i otwory startowe,
• LiPo oraz wymaganą wysokość PCB,
• ostrzeżenia o ciasnych luzach lub kolizjach.

Przed zatwierdzeniem zwróć szczególną uwagę na:
• rzeczywisty wymiar PCB i grubość,
• elementy nad i pod PCB,
• górę paneli względem rantu LID,
• wystawanie DB9/USB poza PCB,
• luz LiPo i położenie śrub,
• grubości osobnych ścian.

17.15. PRZYCISKI KREATORA
-------------------------
Utwórz projekt
Waliduje pola, pokazuje podsumowanie/potwierdzenie, tworzy kopię bezpieczeństwa bieżącego projektu i wpisuje nowe parametry. Po utworzeniu uruchom Audyt.

Anuluj / zamknięcie okna
Zamyka kreator bez zastosowania zmian.

Aktualizacja podsumowania
Zmiana kluczowych pól automatycznie przelicza wynik. Jeśli po ręcznej edycji coś wygląda nieaktualnie, przejdź do innego pola lub użyj odświeżenia podsumowania w kreatorze.

17.16. PRAKTYCZNY PRZYKŁAD: PCB + DB9 FRONT + USB-C BACK + LiPo
---------------------------------------------------------------
1) Typ projektu: Elektronika / płytka PCB.
2) Wpisz dokładne PCB X/Y/grubość.
3) Wysokość elementów na PCB ustaw według najwyższego komponentu.
4) Włącz LiPo, wpisz jego wymiary, luz i pełną wnękę.
5) Zostaw Auto powiększ przestrzeń pod PCB włączone.
6) Włącz panel FRONT i BACK.
7) Włącz FRONT/BACK blisko PCB oraz wolny środek = auto.
8) Włącz DB9, ustaw panel_front, wystawanie około 6 mm i docelowy luz 1.2 mm.
9) Włącz USB-C, ustaw panel_back, wystawanie 0 mm i luz 1.2 mm.
10) Sprawdź podsumowanie wysokości paneli.
11) Utwórz projekt, uruchom Audyt, przekrój X/Y i Test projektu.

"""


def technical_log(message, exc=None, context=""):
    """Cichy techniczny log do pliku obok programu."""
    try:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            "=" * 80,
            f"{stamp} | {APP_NAME}",
        ]
        if context:
            lines.append(f"Kontekst: {context}")
        lines.append(str(message))
        if exc is not None:
            try:
                lines.append("Wyjątek:")
                lines.append("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
            except Exception:
                lines.append(repr(exc))
        io_fs.ensure_directory(TECH_LOG_PATH.parent, parents=True, exist_ok=True)
        with TECH_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def install_global_exception_logging():
    """Podłącza logowanie błędów Pythona i callbacków Tkinter."""
    def _sys_excepthook(exc_type, exc, tb):
        try:
            text = "".join(traceback.format_exception(exc_type, exc, tb))
            technical_log(text, context="sys.excepthook")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            sys.__excepthook__(exc_type, exc, tb)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    sys.excepthook = _sys_excepthook


install_global_exception_logging()



TEXT_PRESET_LIBRARY = {
    "POWER": {"text": "POWER", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 6, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "RESET": {"text": "RESET", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 5.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "START": {"text": "START", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 5.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "STOP": {"text": "STOP", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 5.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "USB": {"text": "USB", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "USB-C": {"text": "USB-C", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "ON": {"text": "ON", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "OFF": {"text": "OFF", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "TX": {"text": "TX", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "RX": {"text": "RX", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "GND": {"text": "GND", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "+5V": {"text": "+5V", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SDA": {"text": "SDA", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SCL": {"text": "SCL", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "GPS": {"text": "GPS", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4.5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM +": {"text": "+", "wall": "lid", "mode": "raised", "x": 0, "y": 0, "z": 10, "size": 7, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM -": {"text": "-", "wall": "lid", "mode": "raised", "x": 0, "y": 0, "z": 10, "size": 7, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM ←": {"text": "<", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 7, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM →": {"text": ">", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 7, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM I/O": {"text": "I/O", "wall": "lid", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 5, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM VIN": {"text": "VIN", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM VOUT": {"text": "VOUT", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM IN": {"text": "IN", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
    "SYM OUT": {"text": "OUT", "wall": "front", "mode": "engraved", "x": 0, "y": 0, "z": 10, "size": 4, "depth": 0.8, "rotate": 0, "font": "Liberation Sans", "align": "center", "locked": False},
}


# Biblioteka gotowych otworów.
# Wymiary są praktycznymi wartościami startowymi do FDM.
# Zwykle warto dodać własny luz zależnie od drukarki i elementu.
# FIX278W480: katalog presetów poza monolitem; indeks ładowany lekko, pełne definicje kategoriami na żądanie.
from caselab_core.lazy_preset_library import LazyPresetLibrary, CombinedPresetView
from caselab_core.mesh_diagnostics import MeshDiagnosticsAnalyzer, assess_mesh, cluster_problem_points, problem_region

from caselab_core.print_validation_certificate import build_validation_certificate
from caselab_core.stl_provenance import sha256_file, geometry_sha256, compare_package_stls
from caselab_core.project_feature_locator import annotate_problems
from caselab_core.preset_plugin_manager import PresetPluginManager
HOLE_PRESETS = LazyPresetLibrary(bundled_resource_dir("presets"))


# ----------------------------- NARZĘDZIA -----------------------------

def parse_float(text, field_name):
    """Zamienia tekst z pola GUI na liczbę float.

    FIX252E: pola liczbowe akceptują też proste wyrażenia typu:
    - 0-17.0  -> -17.0
    - 12+3    -> 15.0
    - 10/2    -> 5.0

    To zabezpiecza sytuację z edycji Entry, gdy użytkownik dopisze minus
    za istniejącym zerem i powstanie np. "0-17.0".
    """
    import math
    txt = str(text).strip().replace(",", ".")
    if not txt:
        raise ValueError(f"Pole '{field_name}' musi być liczbą.")
    try:
        direct = float(txt)
        if math.isfinite(direct):
            return direct
    except ValueError:
        pass

    import ast
    import operator
    allowed_ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def _eval_node(node):
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if hasattr(ast, "Num") and isinstance(node, ast.Num):
            return float(node.n)
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_ops:
            return allowed_ops[type(node.op)](_eval_node(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in allowed_ops:
            right = _eval_node(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ZeroDivisionError
            return allowed_ops[type(node.op)](_eval_node(node.left), right)
        raise ValueError

    try:
        tree = ast.parse(txt, mode="eval")
        value = float(_eval_node(tree))
    except Exception:
        raise ValueError(f"Pole '{field_name}' musi być liczbą albo prostym działaniem, np. -17 lub 0-17.")
    if not math.isfinite(value):
        raise ValueError(f"Pole '{field_name}' musi być skończoną liczbą.")
    return value


def positive_float_from_entry(entry, name):
    """Pobiera dodatnią liczbę z pola Entry."""
    value = parse_float(entry.get(), name)
    if value <= 0:
        raise ValueError(f"Pole '{name}' musi być większe od zera.")
    return value


def positive_number(text, name):
    """Zwraca dodatnią liczbę lub zgłasza czytelny błąd walidacji."""
    value = parse_float(text, name)
    if value <= 0:
        raise ValueError(f"Pole '{name}' musi być większe od zera.")
    return value


def safe_filename(name):
    """Usuwa znaki niedozwolone w nazwach plików Windows."""
    name = name.strip() or "obudowa"
    for ch in '\\/:*?"<>|':
        name = name.replace(ch, "_")
    return name




# ----------------------------- GENERATOR SCAD -----------------------------


def build_scad_generation_context():
    """Buduje jawny adapter zależności aplikacyjnych dla generatora SCAD."""
    return GeometryContext(
        resource_path=bundled_resource_path,
        prepare_reference_for_params=prepare_z46_reference_for_params,
        usb_pocket_fallback_required=procedural_usb_pocket_fallback_required,
        approved_half_upper_available=approved_test3_half_upper_reference_available,
        approved_reference_center_x=TEST3_APPROVED_REFERENCE_CENTER_X,
        approved_reference_center_y=TEST3_APPROVED_REFERENCE_CENTER_Y,
    )


def generate_round_scad(params, export_mode="assembly"):
    """Kompatybilny delegat do wydzielonego generatora obudowy okrągłej."""
    from caselab_geometry import scad_generation as _scad_generation
    return _scad_generation.generate_round_scad(params, export_mode)


def generate_rectangular_scad(params, export_mode="assembly"):
    """Kompatybilny delegat do wydzielonego generatora obudowy prostokątnej."""
    from caselab_geometry import scad_generation as _scad_generation
    return _scad_generation.generate_rectangular_scad(
        params,
        export_mode,
        context=build_scad_generation_context(),
    )


def scad_escape_text(text):
    """Kompatybilny delegat kodowania tekstu OpenSCAD."""
    from caselab_geometry import scad_generation as _scad_generation
    return _scad_generation.scad_escape_text(text)


def texts_to_scad(texts, params=None):
    """Kompatybilny delegat generowania napisów OpenSCAD."""
    from caselab_geometry import scad_generation as _scad_generation
    return _scad_generation.texts_to_scad(texts, params)


def holes_to_scad(holes, params=None):
    """Kompatybilny delegat generowania otworów OpenSCAD."""
    from caselab_geometry import scad_generation as _scad_generation
    return _scad_generation.holes_to_scad(holes, params)


# ----------------------------- APLIKACJA GUI -----------------------------


class SimpleTabNotebook(tk.Frame):
    """FIX238ZJ: prosty kontener stron bez natywnego paska ttk.Notebook.

    Używamy własnego niebieskiego paska przycisków zakładek 3x3, więc
    natywne zakładki Notebook nie są potrzebne. Ten kontener zachowuje
    minimalny interfejs używany w programie: add(), tabs(), tab(), select().
    Dzięki temu nie pojawia się drugi pasek zakładek zależny od motywu Windows.
    """

    def __init__(self, master=None, **kwargs):
        kwargs.pop("style", None)
        super().__init__(master, bg="#eaf2ff", **kwargs)
        self._tabs = []
        self._tab_text = {}
        self._selected = None
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def add(self, child, text=""):
        if child not in self._tabs:
            self._tabs.append(child)
        self._tab_text[str(child)] = text
        try:
            child.grid(row=0, column=0, sticky="nsew")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if self._selected is None:
            self._selected = child
            try:
                child.tkraise()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        else:
            try:
                child.grid_remove()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def tabs(self):
        return list(self._tabs)

    def tab(self, tab_id, option=None, **kwargs):
        key = str(tab_id)
        if kwargs:
            if "text" in kwargs:
                self._tab_text[key] = kwargs["text"]
        if option == "text":
            return self._tab_text.get(key, "")
        return {"text": self._tab_text.get(key, "")}

    def select(self, tab_id=None):
        if tab_id is None:
            return self._selected
        target = tab_id
        if isinstance(tab_id, str):
            for page in self._tabs:
                if str(page) == tab_id:
                    target = page
                    break
        if target not in self._tabs:
            return self._selected
        if self._selected is not None and self._selected != target:
            try:
                self._selected.grid_remove()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._selected = target
        try:
            target.grid(row=0, column=0, sticky="nsew")
            target.tkraise()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.event_generate("<<NotebookTabChanged>>")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return self._selected

from caselab_core import (
    ProjectCoreFacade, HoleController, PreviewScheduler, ScadService, ScadGenerationContext,
    ProjectValidationService, AssemblyValidationService, GeometryValidationService,
    ValidationReport, ValidationIssue, ProjectController, EventBus, SharedCoreAPI,
    CommandDispatcher, CommandResult, PreviewCache,
    AsyncExporter, AsyncExportJob, AsyncExportResult,
)

# FIX278W710: kompatybilny adapter publiczny oparty na ScadGenerationContext. Wybór backendu kształtu
# należy już do ScadService w caselab_core, a nie do warstwy GUI.
_SCAD_COMPAT_SERVICE = ScadService(
    rectangular_generator=generate_rectangular_scad,
    round_generator=generate_round_scad,
)

def generate_scad(params, export_mode="assembly"):
    context = ScadGenerationContext.from_params(params, export_mode)
    return _SCAD_COMPAT_SERVICE.generate(context)


from caselab_ui.responsive_layout import ResponsiveLayoutManager
from caselab_ui.window_geometry import normalize_geometry, parse_geometry
from caselab_ui.workspace_snapshot import normalize_workspace_snapshot
from caselab_ui import build_mega_tools_menu, show_preview_scheduler_diagnostics, show_validation_services_center, show_event_bus_diagnostics, show_command_diagnostics, show_transaction_diagnostics, LazyTabRegistry, ProjectEventBridge
from caselab_ui.theme_manager import ThemeManager, THEMES
