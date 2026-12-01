"""CaseLab 3D UI tooltip providers extracted from CaseLabApp.

This module contains presentation-only help text and delegates specialised
lookups back to the application without owning project or geometry state.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

def get_field_tooltip_text(app, key, label=""):
    """FIX238ZU: krótka pomoc dla opisów pól. Nie dodaje ikon, więc nie rozpycha UI."""
    k = str(key or "").lower()
    l = str(label or "").lower()

    exact = {
        "case_w": "Szerokość zewnętrzna obudowy w osi X. Zmienia realny wymiar STL.",
        "case_l": "Długość zewnętrzna obudowy w osi Y. Zmienia realny wymiar STL.",
        "case_h": "Wysokość dolnej części BODY. Pokrywka ma własne parametry.",
        "wall_front": "Grubość przedniej ściany BODY. Zbyt mała wartość osłabia druk.",
        "wall_back": "Grubość tylnej ściany BODY. Najczęściej warto trzymać taką samą jak front.",
        "wall_left": "Grubość lewej ściany BODY.",
        "wall_right": "Grubość prawej ściany BODY.",
        "bottom": "Grubość dna obudowy. Wpływa na pozycję elementów liczonych od podłogi body.",
        "lid_th": "Grubość materiału pokrywki. Dotyczy górnej części LID, także wycięć w pokrywce.",
        "corner_r": "Promień albo skos narożników. Dla sharp najlepiej 0; dla round ustaw promień w mm.",
        "clearance": "Dodatkowy luz wymiarowy stosowany do wybranych otworów. Nie jest tym samym co luz panelu, pióra/rowka ani zatrzasków.",
        "shell_split_z": "Wysokość linii podziału liczona od spodu obudowy. Jest jednocześnie wysokością dolnej połówki BODY.",
        "shell_upper_h": "Wysokość górnej połówki LID. Suma wysokości dolnej i górnej połówki musi odpowiadać wysokości całkowitej obudowy.",
        "shell_upper_top_th": "Grubość pełnego dachu górnej połówki. Nie obejmuje elementów wystających od wewnątrz LID.",
        "shell_joint_enabled": "Wartość 1 włącza ciągłe pióro na BODY i dopasowany rowek w LID. Wartość 0 wyłącza to połączenie.",
        "shell_joint_h": "Wysokość prowadzenia pióra i rowka w osi Z. Większa wartość stabilniej ustala połówki, ale zwiększa opór montażu.",
        "shell_joint_th": "Grubość ciągłego pióra. Program może ją bezpiecznie ograniczyć, jeśli ściana jest zbyt cienka na pióro i rowek.",
        "shell_joint_clearance": "Łączny luz pióro–rowek w X/Y. CaseLab dzieli tę wartość po połowie na obie strony (np. 0,30 = 0,15 mm/stronę). Mniejsza wartość daje ciaśniejsze prowadzenie.",
        "panel_fake_lid_clearance": "Dodatkowy luz górnej połówki wokół pseudo-panelu scalonego, liczony na jedną stronę. Zalecane 0,08–0,12 mm dla dobrze skalibrowanego FDM.",
        "shell_snap_enabled": "Wartość 1 włącza punktowe wypustki na obwodowym piórze i nieprzelotowe kieszenie w rowku LID. To zamknięcie nie wymaga cienkich sprężystych ramion. Profil B3V „ROBOCZY ABS — SZTYWNE PIÓRO” używa czterech punktów LEFT/RIGHT.",
        "shell_snap_d": "Klasycznie: średnica punktowej wypustki. W profilu B3W RIDGE: długość masywnego progu liniowego. Gniazdo jest powiększane automatycznie o ustawiony luz.",
        "shell_snap_projection": "Jak daleko wypustka wystaje poza powierzchnię pióra. Większa wartość daje mocniejszy klik, ale zwiększa ryzyko pękania.",
        "shell_snap_clearance": "Luz X/Y gniazda zatrzasku. Dla szerokiego progu RIDGE można zejść poniżej 0.10 mm; profil ABS używa 0.08 mm.",
        "shell_snap_socket_inset": "Korekta położenia gniazd RIDGE do środka: 0.00–0.20 mm na stronę. 0.10 mm to wartość domyślna, nie minimum.",
        "shell_snap_lr": "Wartość 1 pozwala rozmieścić zatrzaski na ścianach lewej i prawej; 0 je wyłącza.",
        "shell_snap_fb": "Wartość 1 pozwala rozmieścić zatrzaski na ścianach przedniej i tylnej. Program automatycznie pomija je tam, gdzie kolidowałyby z panelem.",
        "shell_cantilever_enabled": "Włącza serwisowe zatrzaski wspornikowe. W B3 domyślnie języczek jest częścią LID, ugina się na zewnątrz i zatrzaskuje w płytkiej kieszeni BODY.",
        "shell_cantilever_outward": "1 = nowy tryb B3: języczek LID ugina się na zewnątrz i nie zajmuje przestrzeni PCB. 0 = zgodnościowy tryb B2: języczek BODY ugina się do wnętrza.",
        "shell_cantilever_old_body_compat": "1 = zachowaj geometrię odbiornika BODY z B3G, aby nowy wzmocniony LID pasował do już wydrukowanego starego dołu. 0 = aktualna geometria B3N/B3O dla nowego kompletu.",
        "shell_cantilever_w": "Szerokość elastycznego języczka wzdłuż ściany. 6 mm jest dobrym punktem startowym dla dyszy 0,4 mm.",
        "shell_cantilever_t": "Grubość sprężystej zewnętrznej skóry języczka. B3G dobiera rzeczywistą grubość do ściany i miejsca potrzebnego na hak; dla ściany 2.2 mm typowo wychodzi ok. 0.88 mm zamiast wcześniejszych ~0.79 mm.",
        "shell_cantilever_len": "Całkowita długość języczka w osi Z wraz z odcinkiem zakotwienia w BODY. Większa długość zmniejsza wymagane ugięcie materiału.",
        "shell_cantilever_hook": "Rzeczywista głębokość zaczepienia haka w kieszeni BODY. B3G rezerwuje osobno skórę wewnętrzną i mały luz osi X, dzięki czemu 0.7–0.8 mm nie jest już automatycznie obcinane do ~0.35 mm przy ścianie 2.2 mm. Większa wartość daje mocniejsze kliknięcie, ale zwiększa ugięcie przy zamykaniu.",
        "shell_cantilever_hook_h": "Wysokość rampy/haka zatrzasku. Górna powierzchnia jest najazdem, dolna powierzchnia tworzy próg blokujący.",
        "shell_cantilever_clearance": "Luz kieszeni haka w LID. Dla typowego FDM zacznij od 0,20–0,30 mm.",
        "shell_cantilever_anchor": "W trybie B3: ile końcówka języczka LID zachodzi poniżej linii podziału na BODY. W trybie B2: zakotwienie języczka BODY.",
        "shell_cantilever_keepout": "Dodatkowy margines bezpieczeństwa dla otworów, słupków i elementów ścian. PCB ma osobny, dokładny luz 3D.",
        "shell_cantilever_pcb_clearance": "Dotyczy tylko zgodnościowego trybu B2. Tryb B3 ugina się na zewnątrz i nie używa przestrzeni PCB.",
        "shell_cantilever_left_y1": "Pozycja pierwszego zatrzasku na LEFT w osi Y, liczona od środka obudowy.",
        "shell_cantilever_left_y2": "Pozycja drugiego zatrzasku na LEFT w osi Y, liczona od środka obudowy.",
        "shell_cantilever_right_y1": "Pozycja pierwszego zatrzasku na RIGHT w osi Y, liczona od środka obudowy.",
        "shell_cantilever_right_y2": "Pozycja drugiego zatrzasku na RIGHT w osi Y, liczona od środka obudowy.",
        "round_thread_enabled": "Wartość 1 włącza gwint obwodowy dla okrągłych dwóch połówek. Gwint zastępuje wtedy pióro/rowek i zatrzaski.",
        "round_thread_pitch": "Odległość osiowa jednego pełnego obrotu gwintu.",
        "round_thread_depth": "Promieniowa głębokość profilu gwintu. Zbyt duża może osłabić ścianę lub utrudnić skręcanie.",
        "round_thread_h": "Wysokość odcinka gwintowanego w osi Z.",
        "round_thread_clearance": "Luz między gwintem zewnętrznym i wewnętrznym. Dobierz do materiału, skurczu i dokładności drukarki.",
        "round_thread_starts": "Liczba początków gwintu. Wartość 1 jest najprostsza i najbezpieczniejsza do druku FDM.",
        "body_snap_clearance": "Dodatkowy luz gniazd klasycznej pokrywki. Dotyczy tylko starego systemu BODY + LID, nie zatrzasków dwóch poziomych połówek.",
        "round_d": "Średnica zewnętrzna okrągłej obudowy. Działa tylko w trybie okrągłym.",
        "round_wall": "Grubość ścianki okrągłej obudowy.",
        "round_post_circle_d": "Średnica okręgu, po którym rozmieszczone są słupki w okrągłej obudowie.",
        "round_post_count": "Liczba słupków w okrągłej obudowie: zwykle 3, 4 albo 6.",
        "lid_gap": "Luz montażowy między pokrywką a BODY. Jest odejmowany od wymiaru pokrywki lub dodawany do pasowania rantu, zależnie od wybranego stylu. Dla FDM zacznij zwykle od 0,25–0,35 mm.",
        "lid_rim_h": "Wysokość rantu mierzona od spodu pokrywki w stronę wnętrza BODY. Wyższy rant lepiej centruje pokrywkę, ale może kolidować z elektroniką.",
        "lid_rim_wall": "Grubość ścianki rantu. Zbyt mała może być słaba, a zbyt duża ogranicza miejsce wewnątrz obudowy.",
        "lid_rim_inset": "Odsunięcie rantu od zewnętrznej krawędzi pokrywki. Większa wartość przesuwa rant bardziej do środka.",
        "lid_snap_w": "Szerokość klasycznego zatrzasku bocznego wzdłuż ściany pokrywki.",
        "lid_snap_d": "Wysunięcie klasycznego zatrzasku w kierunku BODY. Większa wartość zwiększa siłę trzymania, ale może utrudnić rozpinanie.",
        "lid_snap_h": "Wysokość klasycznego zatrzasku w osi Z.",
        "lid_top_edge": "Wielkość uproszczonej fazy na górnej krawędzi pokrywki. Wartość 0 wyłącza fazę.",
        "lid_display_window_w": "Szerokość rzeczywistego otworu na ekran w pokrywce.",
        "lid_display_window_h": "Wysokość rzeczywistego otworu na ekran w pokrywce.",
        "lid_display_pocket_w": "Szerokość kieszeni od spodu pod cały moduł wyświetlacza; powinna być większa od otworu ekranu.",
        "lid_display_pocket_h": "Wysokość kieszeni od spodu pod cały moduł wyświetlacza; powinna być większa od otworu ekranu.",
        "lid_display_pocket_depth": "Głębokość kieszeni wycinanej od spodu pokrywki. Nie może pozostawić zbyt cienkiej warstwy materiału.",
        "lid_display_post_d": "Średnica słupków mocujących wyświetlacz lub osłonę.",
        "lid_display_screw_d": "Średnica otworów w słupkach wyświetlacza.",
        "lid_display_post_h": "Wysokość słupków liczona od spodniej powierzchni pokrywki.",
        "lid_display_screw_spacing_x": "Odległość między osiami lewych i prawych śrub wyświetlacza.",
        "lid_display_screw_spacing_y": "Odległość między osiami przednich i tylnych śrub wyświetlacza.",
        "lid_display_bezel_follow_window": "Po włączeniu ramka automatycznie podąża za położeniem i rozmiarem otworu wyświetlacza, zachowując szerokość kołnierza.",
        "lid_display_bezel_outer_w": "Całkowita szerokość widocznego kołnierza ramki wciskanej w otwór LID.",
        "lid_display_bezel_outer_h": "Całkowita wysokość widocznego kołnierza ramki wciskanej w otwór LID.",
        "lid_display_bezel_window_w": "Szerokość widocznego światła w ozdobnej ramce. Nie zmienia zewnętrznego wymiaru tulei wciskanej do LID.",
        "lid_display_bezel_window_h": "Wysokość widocznego światła w ozdobnej ramce. Nie zmienia zewnętrznego wymiaru tulei wciskanej do LID.",
        "lid_display_bezel_th": "Grubość płaskiej podstawy ozdobnej ramki.",
        "lid_display_bezel_corner_r": "Promień zaokrąglenia zewnętrznych narożników ramki.",
        "lid_display_bezel_face_width": "Rzeczywista łączna szerokość ramki względem światła. Przykład: światło 38 mm i ramka 2 mm dają wymiar zewnętrzny 40 mm, czyli po 1 mm obrzeża z każdej strony.",
        "lid_display_bezel_fit_clearance": "Luz tulei względem głównego otworu wyświetlacza w LID, liczony na każdą stronę. Większa wartość zmniejsza zewnętrzny wymiar tulei.",
        "lid_display_bezel_insert_depth": "Rzeczywista długość tulei wchodzącej w otwór LID. Zwiększenie wartości wydłuża część ramki wystającą po stronie INSIDE.",
        "lid_display_bezel_insert_wall": "Grubość ścianki tulei osadczej.",
        "lid_display_bezel_lock_size": "Wysunięcie opcjonalnych wypustek blokujących.",
        "lid_display_bezel_lock_h": "Wysokość wypustek blokujących na tulei.",
        "lid_display_bezel_lock_inside_shift": "Przesuwa wypustki wzdłuż tulei w stronę jej końca po stronie INSIDE. 0 mm zachowuje dotychczasowe położenie; większa wartość przesuwa wypustki głębiej pod pokrywę.",
        "lid_display_bezel_fit_test_length": "Długość prostego odcinka próbnego ramki do testu tulei, kołnierza, rancika i wypustki.",
        "lid_display_bezel_rim_w": "Szerokość dekoracyjnego rancika na górze ramki.",
        "lid_display_bezel_rim_h": "Wysokość dekoracyjnego rancika na górze ramki.",
        "lid_display_clamp_w": "Całkowita szerokość osłony lub ramki dociskowej.",
        "lid_display_clamp_h": "Całkowita wysokość osłony lub ramki dociskowej.",
        "lid_display_clamp_th": "Grubość osobnej osłony lub ramki dociskowej.",
        "lid_display_clamp_offset_z": "Odstęp pionowy między osłoną a końcem słupków. Dodatnia wartość zwiększa luz montażowy.",
        "lid_display_clamp_window_w": "Szerokość otworu w ramce dociskowej. Dotyczy trybu „ramka z oknem”.",
        "lid_display_clamp_window_h": "Wysokość otworu w ramce dociskowej. Dotyczy trybu „ramka z oknem”.",
        "lid_display_clamp_corner_r": "Promień zaokrąglenia narożników osłony lub ramki.",
        "lid_display_clamp_hole_d": "Średnica otworów mocujących w osłonie lub ramce dociskowej.",
        "lid_display_x": "Pozycja środka TFT w osi X. Dla ruchomego TFT można przeciągać bezpośrednio klapkę/ekran; cały zespół, kieszeń 0° i mocowania przesuwają się razem.",
        "lid_display_frame_x": "Pozycja środka ramki/kieszeni TFT w osi X względem LID. Ręczna wartość może zachować offset modułu względem okna; drag przesuwa cały zespół.",
        "lid_display_frame_y": "Pozycja środka ramki/kieszeni TFT w osi Y względem LID. Ręczna wartość może zachować offset modułu względem okna; drag przesuwa cały zespół.",
        "lid_display_posts_x": "Pozycja środka grupy słupków TFT w osi X. Drag TFT przesuwa słupki razem z oknem i kieszenią.",
        "lid_display_posts_y": "Pozycja środka grupy słupków TFT w osi Y. Drag TFT przesuwa słupki razem z oknem i kieszenią.",
        "lid_display_y": "Pozycja środka okna TFT w osi Y. Przeciąganie TFT w podglądzie przesuwa cały zespół.",
        "lid_display_w": "Szerokość okna lub obszaru wyświetlacza w pokrywce.",
        "lid_display_h": "Wysokość okna lub obszaru wyświetlacza w pokrywce.",
        "lid_display_frame_wall": "Szerokość ramki wokół okna wyświetlacza.",
        "post_h": "Wysokość słupka pod śrubę. Dobierz do wysokości wnętrza i pokrywki.",
        "post_d": "Średnica zewnętrzna słupka śruby.",
        "post_hole_d": "Średnica otworu w słupku. Dla wkrętów zwykle mniejsza od średnicy wkrętu.",
        "pcb_board_x": "Pozycja pomocniczego obrysu PCB w osi X. Tylko podgląd/rozmieszczenie, jeśli nie używasz uchwytów.",
        "pcb_board_y": "Pozycja pomocniczego obrysu PCB w osi Y. Tylko podgląd/rozmieszczenie, jeśli nie używasz uchwytów.",
        "pcb_board_w": "Szerokość pomocniczego obrysu PCB.",
        "pcb_board_h": "Długość pomocniczego obrysu PCB.",
        "panel_th": "Grubość samego panelu wsuwanego. Wpływa na geometrię panelu STL.",
        "panel_corner_r": "Promień rogów panelu wsuwanego.",
        "panel_recess_sink_extra": "Dodatkowe pogłębienie wpustu panelu wpuszczanego od przodu. Użyj 0.10–0.15 mm, jeśli panel po wydruku minimalnie wystaje.",
                    "panel_press_tab_count": "Liczba wypustek panelu: 0, 2 lub 4. 0 wyłącza wypustki; 4 trafiają w narożniki ramki, 2 w boczne paski ramki.",
        "panel_press_tab_w": "Szerokość wypustki w osi X. Program ogranicza ją do szerokości ramki, żeby nie weszła w wycięcie.",
        "panel_press_tab_h": "Wysokość wypustki w osi Z. Program ogranicza ją do szerokości ramki, żeby nie weszła w wycięcie.",
        "panel_press_tab_depth": "Głębokość wypustki wciskanej w ścianę body.",
        "panel_press_tab_clearance": "Luz gniazda wypustki w body. Dla PETG/ABS zwykle 0.20–0.30 mm.",
        "panel_lid_clearance": "Luz/blokada panelu względem pokrywki. Użyj, gdy panel ma nie kolidować z LID.",

        # FIX241D: pola tworzone ręcznie — Otwory
        "hole_name": "Nazwa robocza otworu. Pomaga odnaleźć element na liście i w logu.",
        "hole_wall": "Ściana/powierzchnia, na której powstanie otwór: front, back, left, right, bottom, lid, lid_inside albo panel.",
        "hole_type": "Kształt otworu: prostokąt, zaokrąglony, koło, owal, slot, sześciokąt, romb, krzyż albo dziurka kluczowa.",
        "hole_feature_mode": "Tryb geometrii: otwór na wylot, wgłębienie/kieszeń albo element wypukły.",
        "hole_feature_depth": "Głębokość wgłębienia albo wysokość wypukłości. Dla otworu na wylot ma znaczenie pomocnicze.",
        "hole_x": "Pozycja otworu w osi X. Dla front/back/paneli oznacza przesunięcie lewo-prawo.",
        "hole_y": "Pozycja otworu w osi Y. Dla top/bottom/lid oznacza przesunięcie przód-tył; dla front/back bywa techniczna.",
        "hole_z": "Wysokość otworu od dna BODY albo pozycja Z na ścianie/panelu.",
        "hole_w": "Szerokość otworu. Dla koła jest traktowana jako średnica.",
        "hole_h": "Wysokość albo długość otworu. Dla koła zwykle równa średnicy.",
        "hole_radius": "Promień narożników dla otworu zaokrąglonego. Nie może być większy niż połowa mniejszego wymiaru.",
        "circle_mode": "Sposób wpisywania koła: średnica albo promień.",
        "circle_value": "Wartość koła zgodna z wybranym trybem: średnica albo promień.",
        "compound_screw_spacing": "Rozstaw śrub w presetach złożonych, np. otwór z dwoma śrubami.",
        "compound_screw_d": "Średnica otworów pod śruby w presetach złożonych.",
        "hole_preset": "Biblioteka gotowych kształtów otworów. Po wybraniu możesz wczytać albo dodać preset.",
        "holes_surface_filter": "Filtr listy otworów. Gdy wybierzesz konkretną ścianę, nowe otwory trafiają domyślnie na tę ścianę.",

        # FIX241D: pola tworzone ręcznie — Napisy
        "text_content": "Treść napisu generowanego w OpenSCAD. Font musi być dostępny w systemie/OpenSCAD.",
        "text_wall": "Powierzchnia napisu: zewnętrzne front/back/left/right/bottom/lid, wewnętrzne front_inside/back_inside/left_inside/right_inside/bottom_inside/lid_inside albo panel_front/panel_back.",
        "text_mode": "Tryb napisu: wypukły, wklęsły/grawerowany albo wycinany na wylot.",
        "text_x": "Pozycja napisu w osi X. Dla front/back/paneli oznacza przesunięcie lewo-prawo.",
        "text_y": "Pozycja napisu w osi Y. Dla lid/bottom oznacza przesunięcie przód-tył.",
        "text_z": "Pozycja napisu w osi Z, czyli wysokość na ścianie albo panelu.",
        "text_size": "Rozmiar fontu w mm. Wpływa na wielkość napisu w STL.",
        "text_depth": "Wysokość napisu wypukłego albo głębokość grawerowania/wycięcia.",
        "text_rotate": "Obrót napisu w stopniach.",
        "text_font": "Nazwa fontu dla OpenSCAD, np. Liberation Sans. Brak fontu może zmienić wygląd napisu.",
        "text_align": "Wyrównanie tekstu względem punktu pozycji: left, center albo right.",
        "text_locked": "Blokada przesuwania pozycji napisu z podglądu.",
        "text_preset": "Biblioteka gotowych napisów/presetów tekstu.",
        "texts_surface_filter": "Filtr listy napisów. Gdy wybierzesz konkretną ścianę, nowe napisy trafiają domyślnie na tę ścianę.",
        "active_surface_context": "Ręczna aktywna ściana. Ustawia jednocześnie filtry Otwory i Napisy oraz cel dodawania nowych elementów.",
        "active_surface_from_selection": "Ustawia aktywną ścianę na podstawie zaznaczonego otworu albo napisu. Działa ręcznie, bez automatycznego przełączania po kliknięciu elementu.",
        "active_surface_from_projection": "Ustawia aktywną ścianę na podstawie aktualnego rzutu podglądu. Działa tylko dla jednoznacznych rzutów, np. front/back/lid/panel.",
        "project_audit": "Wypisuje do logu szybki audyt projektu: elementy po ścianach, aktywna ściana, rzut, zakresy wymiarów i gotowość eksportu.",
        "active_surface_from_preview": "Ustawia aktywną ścianę na podstawie aktualnie zaznaczonego elementu w podglądzie. Działa ręcznie, bez automatycznego przełączania list.",

        # FIX242B: Eksport
        "export_file_name": "Nazwa bazowa plików eksportu bez rozszerzenia. Program sam doda .scad, .stl, .png itd.",
        "export_mode": "Tryb eksportu: assembly = całość, body = dół, lid = pokrywka, panel_front/back = panel do wydruku osobno.",
        "output_dir": "Folder, do którego trafią pliki SCAD, STL, PNG, BAT, HTML i paczki ZIP.",
        "openscad_path": "Ścieżka do OpenSCAD.exe. Wymagana do automatycznego generowania STL i PNG.",
        "openscad_img_w": "Szerokość renderu PNG w pikselach. Większa wartość = większy obraz i dłuższy render.",
        "openscad_img_h": "Wysokość renderu PNG w pikselach. Większa wartość = większy obraz i dłuższy render.",
        "openscad_camera_distance": "Odległość kamery w renderze PNG. Większa wartość oddala model.",
        "png_preview_mode": "Wybiera, co ma pokazać PNG: zgodnie z trybem eksportu albo konkretną część modelu.",
        "png_preview_quality": "Gotowy preset rozdzielczości PNG. Wyższa jakość trwa dłużej.",
        "png_preview_viewall": "Dopasowuje cały model do kadru PNG, aby nic nie było ucięte.",
        "png_preview_open": "Po wygenerowaniu automatycznie otwiera wynikowy PNG.",
        "png_html_auto": "Po wygenerowaniu kompletu PNG automatycznie tworzy HTML z galerią.",
        "export_diagnostics": "Raport diagnostyczny eksportu: ścieżki, znalezione pliki, logi i status generowania.",
        "export_png_combo": "Lista dostępnych PNG w katalogu wyjściowym. Wybierz plik do podglądu.",
        "export_png_canvas": "Podgląd PNG. Kółko myszy zmienia zoom, przeciąganie przesuwa obraz.",
        "recent_project_combo": "Lista ostatnio otwieranych projektów JSON.",
    }
    # FIX243I: drukarskie/wytrzymałościowe podpowiedzi dla grubości i tolerancji.
    try:
        print_strength_tip = app.get_smart_print_strength_tooltip(k, label)
        if print_strength_tip:
            return print_strength_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX243H: dla typowych wycięć elektroniki używamy dokładniejszego opisu.
    try:
        electronics_cutout_tip = app.get_smart_electronics_cutout_tooltip(k, label)
        if electronics_cutout_tip:
            return electronics_cutout_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX243G: dla eksportu/OpenSCAD/PNG/projektów używamy dokładniejszego opisu.
    try:
        export_project_tip = app.get_smart_export_project_tooltip(k, label)
        if export_project_tip:
            return export_project_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX243F: dla przegród/podglądu/narożników/luzów używamy dokładniejszego opisu.
    try:
        divider_preview_tip = app.get_smart_divider_preview_tooltip(k, label)
        if divider_preview_tip:
            return divider_preview_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX243E: dla LID/LCD/display używamy dokładniejszego opisu niż ogólny słownik.
    try:
        lid_display_tip = app.get_smart_lid_display_tooltip(k, label)
        if lid_display_tip:
            return lid_display_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX243D: dla PCB/słupków/śrub używamy dokładniejszego opisu niż ogólny słownik.
    try:
        pcb_post_tip = app.get_smart_pcb_post_tooltip(k, label)
        if pcb_post_tip:
            return pcb_post_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # FIX243C: dla paneli/kieszeni/prowadnic używamy dokładniejszego opisu niż ogólny słownik.
    try:
        panel_tip = app.get_smart_panel_pocket_tooltip(k, label)
        if panel_tip:
            return panel_tip
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if k in exact:
        return exact[k]

    if k.endswith("_slide_pocket_z"):
        return "Z kieszeni: wysokość startu kieszeni/szyn od podłogi BODY. 0 mm = start przy dnie; większa wartość podnosi kieszeń."
    if k.endswith("_slide_pocket_w"):
        return "Szerokość kieszeni wsuwanego panelu na tej ścianie."
    if k.endswith("_slide_pocket_h"):
        return "Wysokość kieszeni wsuwanego panelu na tej ścianie."
    if k.endswith("_slide_pocket_d"):
        return "Głębokość kieszeni panelu, czyli ile materiału/gniazda powstaje w ścianie."
    if k.endswith("_slide_rail_w"):
        return "Szerokość szyn/ramki prowadzącej panel wsuwany."
    if k.endswith("_slide_rail_d"):
        return "Grubość/głębokość szyn prowadzących panel."
    if k.endswith("_panel_w"):
        return "Szerokość panelu na tej ścianie. Footprint w podglądzie pokazuje jego położenie."
    if k.endswith("_panel_h"):
        return "Wysokość panelu na tej ścianie."
    if k.endswith("_panel_x"):
        return "Przesunięcie panelu w poziomie względem środka ściany. Możesz też przesuwać panel w podglądzie."
    if k.endswith("_panel_z"):
        return "Wysokość/pozycja panelu na ścianie w osi Z."
    if "stop" in k:
        return "Element stop ogranicza wsuwanie panelu w prowadnice. Dobierz po testowym wydruku."
    if "snap" in k:
        return "Parametr zatrzasku pokrywki. Zmieniaj ostrożnie — zbyt ciasny zatrzask może pękać po wydruku."
    if "clearance" in k or "luz" in l:
        return "Luz montażowy/drukarski. Dodatnia wartość ułatwia spasowanie po wydruku FDM."
    if "corner" in k or "promień" in l or "naroż" in l or "rog" in l:
        return "Promień zaokrąglenia narożników. Za duża wartość może wejść w otwory lub krawędzie."
    if "wall" in k or "grubość" in l:
        return "Grubość elementu w mm. Zbyt mała wartość osłabia wydruk, zbyt duża zmniejsza miejsce wewnątrz."
    if "width" in k or k.endswith("_w") or "szeroko" in l:
        return "Szerokość danego elementu w mm. Wpływa na podgląd i geometrię STL, jeśli to element modelu."
    if "height" in k or k.endswith("_h") or "wysoko" in l:
        return "Wysokość/długość danego elementu w mm. Sprawdź pozycję w podglądzie po zmianie."
    if k.endswith("_x") or " x" in l:
        return "Pozycja/przesunięcie w osi X. W wielu elementach możesz też przesuwać obiekt myszą w podglądzie."
    if k.endswith("_y") or " y" in l:
        return "Pozycja/przesunięcie w osi Y. W wielu elementach możesz też przesuwać obiekt myszą w podglądzie."
    if k.endswith("_z") or " z" in l:
        return "Pozycja/przesunięcie w osi Z, czyli wysokość elementu na ścianie lub w obudowie."
    if "diam" in k or "_d" in k or "średnic" in l:
        return "Średnica albo głębokość elementu w mm — zależnie od kontekstu pola."
    return "Kliknij lub najedź na opis pola, aby zobaczyć krótką podpowiedź. Zmiana wartości zwykle odświeża podgląd."

def get_generic_widget_tooltip(app, widget):
    """FIX242I: uniwersalna podpowiedź, ale bez przycisków zakładek."""
    try:
        if app.widget_is_tab_button(widget):
            return ""
        txt = ""
        cls = ""
        try:
            txt = str(widget.cget("text") or "").strip()
        except Exception:
            txt = ""
        try:
            cls = str(widget.winfo_class() or "")
        except Exception:
            cls = ""

        low = txt.lower()

        # FINAL TOOLTIP: szczegółowe dymki dla pulpitu i stałych pasków.
        desktop_known = {
            "pomoc": "Otwiera pełną instrukcję CaseLab 3D. W oknie pomocy użyj Ctrl+F, aby wyszukać nazwę opcji lub parametr kreatora.",
            "nowy": "Tworzy nowy projekt i uruchamia kreator. Niezapisane zmiany bieżącego projektu mogą zostać utracone, dlatego przed użyciem zapisz projekt.",
            "zapisz": "Zapisuje bieżący projekt do aktualnego pliku JSON. Zachowuje parametry, otwory, napisy, panele i ustawienia eksportu; nie tworzy STL.",
            "zapisz jako": "Zapisuje kopię projektu pod nową nazwą. Używaj do tworzenia wariantów przed większymi zmianami geometrii.",
            "otwórz": "Wczytuje projekt CaseLab z pliku JSON i zastępuje nim bieżące ustawienia programu.",
            "odśw": "Wymusza ponowne narysowanie podglądu na podstawie aktualnych parametrów. Nie zmienia geometrii ani plików projektu.",
            "png": "Zapisuje aktualny widok pulpitu jako obraz PNG. To zrzut podglądu 2D, a nie render OpenSCAD ani STL.",
            "ukł": "Przywraca domyślny układ okna, szerokość panelu ustawień i obszaru podglądu. Nie zmienia projektu.",
            "res": "Resetuje przesunięcie i ustawienie widoku podglądu. Przydatne, gdy model został przesunięty poza środek ekranu.",
            "cofnij": "Cofa ostatnią zmianę parametrów lub operację na elementach. Liczba i nazwa dostępnych zmian są pokazane obok.",
            "ponów": "Ponownie wykonuje zmianę cofniętą przyciskiem Cofnij.",
            "0": "Ustawia płaszczyznę przekroju dokładnie w środku obudowy. Działa w rzutach „przekrój X” i „przekrój Y”.",
            "zastosuj": "Wpisuje wartości wybranego profilu tolerancji do pól projektu jako jedną operację, którą można cofnąć.",
            "ukryj": "Ukrywa dany pasek albo zaznaczony element tylko w podglądzie. Dane elementu pozostają w projekcie.",
            "pokaż": "Ponownie pokazuje zwinięty pasek lub element w podglądzie.",
            "audyt": "Uruchamia szczegółową kontrolę mechaniczną i eksportową: PCB, LiPo, panele, LID, złącza, ściany oraz gotowość STL.",
            "raport": "Otwiera czytelne podsumowanie bieżącego projektu i jego najważniejszych parametrów.",
            "wariant": "Zapisuje nową wersję projektu jako wariant, bez nadpisywania bieżącego pliku.",
            "projekty": "Pokazuje projekty znajdujące się w aktualnym folderze roboczym i pozwala szybko je otworzyć.",
            "napraw wpust": "Dostosowuje grubość ścian przy wpuszczanych panelach, aby zachować materiał i poprawną kieszeń. Po użyciu sprawdź audyt i przekrój.",
            "napraw panel": "Dopasowuje wymiary panelu do aktualnej wysokości BODY i ograniczeń wpuszczanej pokrywki.",
            "auto": "Przełącza podgląd na automatyczny rzut dobrany do aktywnego elementu lub powierzchni.",
            "odśwież status": "Ponownie oblicza pola statusu projektu, eksportu, OpenSCAD, paneli i pokrywki bez zmiany geometrii.",
            "siatka": "Pokazuje siatkę roboczą w podglądzie. Siatka nie jest częścią modelu i nie trafia do SCAD/STL.",
            "drobna": "Dodaje drobniejsze linie pomocnicze pomiędzy głównymi liniami siatki.",
            "snap": "Przyciąga przesuwane elementy do ustawionego kroku. Na pasku zaznaczenia przycisk Snap zaokrągla pozycję wybranego elementu od razu.",
            "=s": "Ustawia krok Snap równy aktualnemu krokowi siatki.",
            "hud": "Pokazuje na pulpicie bieżącą pozycję, wymiary i informacje o zaznaczonym elemencie.",
            "prow.": "Pokazuje linie prowadzące oraz odległości zaznaczonego elementu od osi i krawędzi.",
            "blok": "Blokuje przesuwanie paneli lub zaznaczonego elementu myszą. Parametry nadal można zmieniać w polach.",
            "body": "Pokazuje lub ukrywa korpus BODY w podglądzie. Nie wyłącza BODY w eksporcie.",
            "lid": "Pokazuje lub ukrywa pokrywkę LID w podglądzie.",
            "sp": "Pokazuje spód BODY w podglądzie.",
            "in": "Pokazuje wewnętrzną stronę pokrywki LID.",
            "fr": "Pokazuje lub ukrywa przednią ścianę FRONT.",
            "bk": "Pokazuje lub ukrywa tylną ścianę BACK.",
            "l": "Pokazuje lub ukrywa lewą ścianę LEFT.",
            "r": "Pokazuje lub ukrywa prawą ścianę RIGHT.",
            "osie": "Pokazuje osie i linie odniesienia pokrywki w podglądzie.",
            "rant": "Pokazuje rant centrujący pokrywki, który wchodzi do BODY lub obejmuje obudowę zależnie od stylu LID.",
            "mont.": "Pokazuje elementy montażowe znajdujące się od spodu pokrywki, np. słupki wyświetlacza.",
            "zatrz.": "Pokazuje zatrzaski pokrywki i ich położenie względem BODY.",
            "górna": "Pokazuje zewnętrzną, górną warstwę pokrywki.",
            "środek": "Pokazuje elementy znajdujące się po wewnętrznej stronie pokrywki.",
            "spód": "Pokazuje dolną płytę BODY i elementy związane ze spodem obudowy.",
            "z elem.": "Ustawia aktywną powierzchnię na podstawie zaznaczonego otworu lub napisu.",
            "z podgl.": "Ustawia aktywną powierzchnię na podstawie elementu zaznaczonego bezpośrednio na pulpicie.",
            "z rzutu": "Ustawia aktywną powierzchnię zgodnie z aktualnym rzutem, o ile rzut jednoznacznie wskazuje ścianę.",
            "max podgląd": "Maksymalizuje obszar podglądu, czasowo chowając panele sterowania. Ponowne kliknięcie przywraca układ.",
            "centr": "Ustawia cały model na środku obszaru podglądu bez zmiany jego parametrów.",
            "kop": "Tworzy kopię zaznaczonego elementu podglądu.",
            "śr.x": "Ustawia zaznaczony element centralnie w osi X.",
            "śr.yz": "Ustawia zaznaczony element centralnie w osiach używanych pionowo na jego powierzchni.",
            "cof": "Skrót przycisku Cofnij na pasku zaznaczenia.",
            "pon": "Skrót przycisku Ponów na pasku zaznaczenia.",
            "kopiuj": "Kopiuje zaznaczony element wraz z jego parametrami.",
            "usuń del": "Usuwa zaznaczony element. Tę operację można cofnąć przyciskiem Cofnij lub Ctrl+Z.",
            "środek": "Ustawia zaznaczony element na środku jego powierzchni w obu dostępnych osiach.",
            "liniał": "Włącza pomiar pojedynczego odcinka lub krawędzi na podglądzie. Wynik jest tylko informacyjny.",
            "ml": "Tryb wielu linii pomiarowych. Pozwala pozostawić kilka pomiarów jednocześnie.",
            "a-b": "Mierzy odległość pomiędzy dwoma wskazanymi punktami A i B.",
            "-": "Zmniejsza powiększenie podglądu.",
            "+": "Zwiększa powiększenie podglądu.",
            "100%": "Przywraca podstawowy poziom powiększenia podglądu.",
        }
        if low in desktop_known:
            return desktop_known[low]

        # Kontrolki rozpoznawane po tożsamości, nie tylko po krótkim napisie.
        if widget is getattr(app, "section_position_scale", None):
            return "Przesuwa pionową płaszczyznę przekroju w osi X lub Y. Zakres dopasowuje się do wymiarów obudowy; nie wpływa na STL."
        if widget is getattr(app, "printer_tolerance_profile_combo", None):
            return "Wybiera gotowy profil luzów dla drukarki i materiału. Sam wybór niczego nie zmienia — użyj przycisku Zastosuj."
        if widget is getattr(app, "active_surface_context_combo", None):
            return "Wspólna aktywna powierzchnia dla dodawania i filtrowania otworów oraz napisów. `all` nie wskazuje jednej ściany."
        if widget is getattr(app, "top_projection_combo", None):
            return "Wybiera rzut pulpitu: automatyczny, ściany, panele, spód, LID albo przekrój X/Y. To tylko sposób oglądania modelu."
        if widget is getattr(app, "top_grid_step_combo", None):
            return "Ustawia odstęp głównych linii siatki w milimetrach."
        if widget is getattr(app, "top_snap_step_combo", None):
            return "Ustawia krok przyciągania przesuwanych elementów w milimetrach."
        if widget is getattr(app, "preview_pan_mode_combo", None):
            return "Wybiera sposób przesuwania całego widoku: rolką, Alt+LPM, Ctrl+LPM albo przeciąganiem pustego tła."

        # FIX242G: opisów eksportu używamy tylko w zakładce Eksport.
        # Wcześniej przycisk "Auto" na górnym pasku błędnie dostawał opis szukania OpenSCAD.
        try:
            if txt and app.widget_is_inside_attr(widget, "tab_export"):
                tip = app.get_export_button_tooltip(txt)
                if tip and not tip.startswith("Akcja eksportu/projektu"):
                    return tip
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX243J: dokładniejsze ogólne opisy przycisków akcji.
        try:
            action_tip = app.get_smart_action_button_tooltip(txt, widget)
            if action_tip:
                return action_tip
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # FIX243K: fallback dla comboboxów/checkboxów/list/kontrolek bez ręcznej pomocy.
        try:
            control_tip = app.get_smart_control_tooltip(widget, txt)
            if control_tip:
                return control_tip
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        known = {
            # FIX242E: pełne opisy skrótów przycisków.
            "sp": "Spód / bottom. W górnym pasku pokazuje spód body w podglądzie; w skrótach dodawania oznacza powierzchnię bottom.",
            "+sp": "Dodaje nowy element na spodzie obudowy / bottom.",
            "in": "LID od środka / lid_inside. W górnym pasku pokazuje wnętrze pokrywki; w dodawaniu oznacza powierzchnię lid_inside.",
            "+in": "Dodaje nowy element na wewnętrznej stronie pokrywki / lid_inside.",
            "fr": "Front / przednia ściana. W podglądzie pokazuje/ukrywa front; w filtrach/dodawaniu oznacza ścianę front.",
            "+fr": "Dodaje nowy element na przedniej ścianie / front.",
            "bk": "Back / tylna ściana. W podglądzie pokazuje/ukrywa tył; w filtrach/dodawaniu oznacza ścianę back.",
            "+bk": "Dodaje nowy element na tylnej ścianie / back.",
            "l": "Left / lewa ściana. W podglądzie pokazuje/ukrywa lewą ścianę; w dodawaniu oznacza left.",
            "+l": "Dodaje nowy element na lewej ścianie / left.",
            "r": "Right / prawa ściana. W podglądzie pokazuje/ukrywa prawą ścianę; w dodawaniu oznacza right.",
            "+r": "Dodaje nowy element na prawej ścianie / right.",
            "lid": "LID / pokrywka. Pokazuje albo wybiera zewnętrzną stronę pokrywki.",
            "+lid": "Dodaje nowy element na zewnętrznej stronie pokrywki / lid.",
            "pf": "Panel front / przedni panel wsuwany. Ustawia albo wybiera elementy panel_front.",
            "+pf": "Dodaje nowy element bezpośrednio na przednim panelu wsuwanym / panel_front.",
            "pb": "Panel back / tylny panel wsuwany. Ustawia albo wybiera elementy panel_back.",
            "+pb": "Dodaje nowy element bezpośrednio na tylnym panelu wsuwanym / panel_back.",
            "akt": "Aktywny rzut. Ustawia element na powierzchnię wynikającą z aktualnie wybranego rzutu podglądu.",
            "+akt": "Dodaje nowy element na powierzchni wynikającej z aktywnego rzutu podglądu.",
            "f → b": "Kopiuje ustawienia albo elementy z frontu na tył / back.",
            "b → f": "Kopiuje ustawienia albo elementy z tyłu / back na front.",
            "z f→b": "Kopiuje pozycję Z z panelu/ściany front na back.",
            "rozm. f→b": "Kopiuje rozmiar z frontu na back.",
            "=s": "Kopiuje aktualny krok siatki do kroku Snap. Po kliknięciu przesuwanie elementów będzie przyciągane do takiej samej wartości jak siatka.",
            "pokaż log": "Pokazuje albo ukrywa dolny panel logu programu.",
            "diag.": "Pokazuje diagnostykę aktualnego projektu lub sekcji.",
            "cofnij": "Cofa ostatnią zapisaną zmianę parametrów/projektu. Przywraca poprzednie wartości pól i odświeża podgląd.",
            "ponów": "Ponownie wykonuje zmianę cofniętą przez Cofnij. Przywraca nowszy stan pól/projektu.",
            "zapisz": "Zapisuje bieżące dane tej sekcji. W projekcie zapisuje JSON; w ustawieniach zapisuje konfigurację programu.",
            "otwórz": "Otwiera wybrany projekt, plik albo folder wskazany w tej sekcji. Nie zmienia geometrii bez wczytania projektu.",
            "usuń": "Usuwa aktualnie zaznaczony element z listy tej sekcji, np. otwór, napis, preset lub plik.",
            "duplikuj": "Tworzy kopię zaznaczonego elementu z tymi samymi parametrami, zwykle do dalszej edycji.",
            "aktualizuj": "Przepisuje wartości z pól edycji do aktualnie zaznaczonego elementu i odświeża podgląd.",
            "anuluj": "Kończy tryb edycji zaznaczonego elementu i zostawia aktualne pola bez dalszego zapisu.",
            "odśwież": "Ponownie przelicza widok/listę/status tej sekcji. Nie tworzy nowych plików i nie zmienia wymiarów modelu.",
            "auto": "Automatyczny rzut podglądu. Program sam dobiera widok modelu do aktualnej części/ściany; to NIE szuka OpenSCAD.",
            "wszystkie": "Ustawia filtr na all i pokazuje wszystkie elementy z tej listy.",
            "dodaj tekst": "Dodaje nowy napis z aktualnych pól. Przy aktywnej ścianie trafi na wybraną powierzchnię.",
            "dodaj otwór": "Dodaje nowy otwór z aktualnych pól. Przy aktywnej ścianie trafi na wybraną powierzchnię.",
            "lock pozycji": "Blokuje przesuwanie pozycji elementu z podglądu, aby przypadkiem go nie przestawić.",
            "siatka": "Pokazuje albo ukrywa siatkę pomocniczą na podglądzie.",
            "drobna": "Włącza drobniejsze linie siatki pomocniczej.",
            "snap": "Przyciąga przesuwane elementy do kroku ustawionego w polu Snap.",
            "body": "Pokazuje albo ukrywa dolną część obudowy BODY na podglądzie.",
            "lid": "Pokazuje albo ukrywa pokrywkę LID na podglądzie.",
            "hud": "Pokazuje pomocnicze informacje pozycji i wymiarów na podglądzie.",
            "prow.": "Pokazuje prowadnice/pomocnicze linie zaznaczonego elementu.",
            "blok": "Blokuje wybrane elementy/panele przed przypadkowym przesunięciem z podglądu.",
            "fr": "Pokazuje albo ukrywa przednią ścianę na podglądzie.",
            "bk": "Pokazuje albo ukrywa tylną ścianę na podglądzie.",
            "l": "Pokazuje albo ukrywa lewą ścianę na podglądzie.",
            "r": "Pokazuje albo ukrywa prawą ścianę na podglądzie.",
            "sp": "Pokazuje widok spodu/body bottom albo ustawia element na spód — zależnie od sekcji.",
            "in": "Pokazuje LID od środka albo ustawia element na lid_inside — zależnie od sekcji.",
        }
        if low in known:
            return known[low]

        if low.startswith("dodaj front"):
            return "Dodaje nowy element na przedniej ścianie / front."
        if low.startswith("dodaj back"):
            return "Dodaje nowy element na tylnej ścianie / back."
        if low.startswith("dodaj"):
            return "Dodaje nowy element na podstawie aktualnych pól tej sekcji. Przy aktywnej ścianie użyje wybranej powierzchni."
        if low.startswith("+"):
            return "Skrót dodawania elementu. Plus oznacza: utwórz nowy element, a tekst po plusie wskazuje powierzchnię."
        if low.startswith("-"):
            return "Zmniejsza wartość albo usuwa/oddala element — zależnie od sekcji."
        if "→" in low or "->" in low:
            return "Przycisk kopiowania między stronami/sekcjami. Kierunek strzałki pokazuje skąd dokąd kopiujesz."
        if "kopiuj" in low:
            return "Kopiuje zaznaczone dane albo ustawienia do schowka lub drugiej sekcji."
        if "panel" in low:
            return "Akcja związana z panelem wsuwanym, jego otworami, pozycją albo wymiarami."
        if "preset" in low or "szablon" in low:
            return "Wczytuje, zapisuje albo zarządza gotowym ustawieniem/presetem."
        if "stl" in low:
            return "Akcja związana z generowaniem albo otwieraniem plików STL do druku 3D."
        if "scad" in low or "openscad" in low:
            return "Akcja związana z plikiem OpenSCAD albo konfiguracją OpenSCAD.exe."
        if "png" in low:
            return "Akcja związana z renderem PNG albo podglądem wygenerowanego obrazu."
        if "html" in low:
            return "Akcja związana z galerią HTML dla wygenerowanych obrazów PNG."
        if "zip" in low or "paczka" in low:
            return "Tworzy paczkę ZIP z wybranymi plikami projektu lub eksportu."
        if "folder" in low or "katalog" in low:
            return "Otwiera albo wybiera folder związany z tą sekcją."
        if "diag" in low or "status" in low:
            return "Pokazuje diagnostykę, status albo raport pomocniczy."
        if "log" in low:
            return "Pokazuje log operacji, eksportu albo OpenSCAD/BAT."

        if "TCheckbutton" in cls or "Checkbutton" in cls:
            return "Zaznaczenie przełącza konkretną opcję tej sekcji. Po zmianie program zwykle odświeża podgląd lub listę."
        if "TCombobox" in cls or "Combobox" in cls:
            try:
                values = [str(v) for v in widget.cget("values")]
                joined = "|".join(values).lower()
                if all(v in joined for v in ["front", "back"]) and "lid_inside" in joined:
                    return (
                        "Filtr / wybór powierzchni. "
                        "all pokazuje wszystkie elementy. "
                        "front/back/left/right/bottom/lid/lid_inside pokazują lub ustawiają konkretną ścianę. "
                        "panel_front/panel_back dotyczą paneli wsuwanych."
                    )
                if "assembly" in joined and "body" in joined and "lid" in joined:
                    return (
                        "Tryb części modelu. assembly = całość, body = dolna część, lid = pokrywka, "
                        "panel_front/panel_back = osobne panele, display_clamp = uchwyt/obejma wyświetlacza."
                    )
                if "top" in joined and "panel front" in joined:
                    return (
                        "Rzut podglądu. Wybiera, z której strony oglądasz model. "
                        "Auto dobiera widok automatycznie; panel front/back pokazuje panele."
                    )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return "Pole wyboru. Wybór z listy zmienia tryb, filtr albo powierzchnię używaną przez tę sekcję."
        if "TButton" in cls or "Button" in cls:
            return "Przycisk funkcji. Kliknięcie uruchamia operację tej sekcji; szczegóły zależą od opisu na przycisku i miejsca w programie."
        if "Treeview" in cls:
            return "Lista elementów tej sekcji. Kliknięcie wiersza wybiera element do edycji i pokazuje jego parametry w polach."
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return ""
