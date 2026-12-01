"""FIX278W1270: inteligentne podpowiedzi UI wydzielone z CaseLabApp."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_runtime.ui_bridge import tk

class SmartTooltipsController:
    """Obsługuje podpowiedzi pól, przycisków i kontrolek pulpitu."""
    def __init__(self, app):
        object.__setattr__(self, "app", app)

    def __getattr__(self, name):
        return getattr(self.app, name)

    def __setattr__(self, name, value):
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def get_smart_panel_pocket_tooltip(self, key, label=''):
        """FIX243C: dokładniejsze podpowiedzi dla paneli, kieszeni, prowadnic i stopu."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            side = ''
            if k.startswith('front_') or 'front' in k:
                side = 'front'
                side_label = 'FRONT / przednia ściana'
            elif k.startswith('back_') or 'back' in k:
                side = 'back'
                side_label = 'BACK / tylna ściana'
            else:
                side_label = 'front/back'
            if k in ['panel_th']:
                return 'Grubość fizycznego panelu wsuwanego. Wpływa na osobny STL panelu i dopasowanie do kieszeni/prowadnic.'
            if k in ['panel_recess_depth']:
                return 'Głębokość wpuszczenia panelu w ścianę. Używane przy panelach wpuszczanych; większa wartość bardziej chowa panel w materiale.'
            if k in ['panel_clearance']:
                return 'Główny luz montażowy między panelem a wpustem, wycięciem lub prowadnicami. To tę wartość Audyt porównuje z zaleceniem dla wybranego materiału.'
            if k in ['panel_pocket_clearance']:
                return 'Dodatkowy luz wyłącznie dla kieszeni panelu wsuwanego i jego szyn. Nie zastępuje głównego luzu montażowego panelu.'
            if k in ['panel_corner_r']:
                return 'Promień narożników panelu. Zbyt duży promień może wejść w otwory albo osłabić narożniki panelu.'
            if k in ['panel_body_cut_margin']:
                return 'Dodatkowy margines wycięcia panelu w BODY. Powiększa otwór w ścianie, ale nie jest luzem montażowym panelu.'
            if k in ['panel_recess_keep_wall']:
                return 'Minimalna grubość materiału zostawiana za wpustem panelu FRONT/BACK. Większa wartość wzmacnia ścianę, ale spłyca wpust.'
            if k in ['panel_recess_frame_min']:
                return 'Minimalna szerokość ramki wokół środkowego okna przelotowego panelu wpuszczanego. Większa wartość zostawia szerszy pierścień materiału.'
            if k in ['panel_rail_w']:
                return 'Domyślna szerokość prowadnicy/szyny panelu. Może być nadpisana osobno dla lewej i prawej szyny front/back.'
            if k in ['panel_rail_d']:
                return 'Domyślna głębokość prowadnicy w materiale. Większa wartość mocniej trzyma panel, ale zwiększa kolizje i opory.'
            if k in ['panel_guide_top_clearance']:
                return 'Górny luz prowadnic względem pokrywki/LID. Ważne, żeby panel wsuwany nie kolidował z rantem pokrywki.'
            if k in ['panel_lid_clearance']:
                return 'Luz panelu względem pokrywki. Użyj, gdy LID albo rant pokrywki zahacza o panel.'
            if k in ['panel_slide_lock_w']:
                return 'Szerokość blokady panelu przez LID. Ustawia, jak szeroki fragment blokuje wysunięcie panelu.'
            if k in ['panel_slide_lock_d']:
                return 'Głębokość blokady panelu przez LID. Większa wartość mocniej blokuje, ale może kolidować przy zamykaniu.'
            if k in ['panel_slide_lock_h']:
                return 'Wysokość blokady panelu przez LID. Dobierz tak, żeby blokowała panel, ale nie przeszkadzała w montażu.'
            if k.endswith('_panel_w'):
                return f'Szerokość panelu na {side_label}. To realny wymiar panelu w poziomie; wpływa na panel STL i wycięcie/gniazdo.'
            if k.endswith('_panel_h'):
                return f'Wysokość panelu na {side_label}. To realny wymiar panelu w osi Z; sprawdź, czy mieści się między dnem body a pokrywką.'
            if k.endswith('_panel_x'):
                return f'Pozycja X panelu na {side_label}. X=0 oznacza środek ściany; wartość dodatnia przesuwa panel w prawo w rzucie ściany.'
            if k.endswith('_panel_z'):
                return f'Pozycja Z środka panelu na {side_label}. Z=połowa wysokości body daje panel na środku ściany; Z liczone jest od dna.'
            if k.endswith('_panel_mount'):
                return f'Sposób montażu panelu na {side_label}: wpuszczany, od środka albo wsuwany od góry. Zmienia logikę wycięcia i prowadnic.'
            if k.endswith('_panel_enabled'):
                return f'Włącza panel na {side_label}. Po wyłączeniu panel i jego zależne elementy nie powinny być generowane.'
            if k.endswith('_panel_copy_holes'):
                return f'Kopiowanie otworów panelu na {side_label}. Użyj, gdy otwory mają być związane z panelem i przesuwać się razem z nim.'
            if k.endswith('_slide_pocket_x'):
                return f'X kieszeni/prowadnic panelu wsuwanego na {side_label}. Niezależne od X samego panelu; użyj dopasowania, gdy ma być równo z panelem.'
            if k.endswith('_slide_pocket_z'):
                return f'Z kieszeni panelu wsuwanego na {side_label}. 0 mm oznacza start kieszeni/szyn od podłogi BODY z technicznym wtopieniem. Wartość większa od 0 podnosi rzeczywistą kieszeń i prowadnice.'
            if k.endswith('_slide_pocket_w'):
                return f'Szerokość kieszeni panelu wsuwanego na {side_label}. Zwykle powinna być równa lub minimalnie większa od szerokości panelu.'
            if k.endswith('_slide_pocket_h'):
                return f'Wysokość kieszeni/prowadnic na {side_label}. Określa, jak wysoko panel może wejść w prowadnice od startu Z kieszeni.'
            if k.endswith('_slide_pocket_d'):
                return f'Głębokość kieszeni panelu na {side_label}. Większa wartość mocniej chowa panel/prowadnicę w ścianie.'
            if k.endswith('_slide_rail_w'):
                return f'Szerokość domyślnej szyny panelu wsuwanego na {side_label}. To wartość bazowa dla prowadnic, gdy nie używasz osobnych szerokości L/R.'
            if k.endswith('_slide_rail_d'):
                return f'Głębokość domyślnej szyny panelu wsuwanego na {side_label}. Zwiększa trzymanie panelu, ale może pogorszyć wsuwanie.'
            if k.endswith('_slide_left_rail') or k.endswith('_slide_right_rail'):
                return f'Włącza lewą/prawą prowadnicę panelu wsuwanego na {side_label}. Możesz zostawić jedną prowadnicę, jeśli konstrukcja tego wymaga.'
            if k.endswith('_slide_left_rail_w'):
                return f'Szerokość lewej prowadnicy na {side_label}. Większa prowadnica jest mocniejsza, ale zabiera więcej miejsca w kieszeni.'
            if k.endswith('_slide_right_rail_w'):
                return f'Szerokość prawej prowadnicy na {side_label}. Większa prowadnica jest mocniejsza, ale zwiększa opór wsuwania.'
            if k.endswith('_slide_left_rail_d'):
                return f'Głębokość lewej prowadnicy na {side_label}. Zwiększ ostrożnie, żeby panel nie klinował się po wydruku.'
            if k.endswith('_slide_right_rail_d'):
                return f'Głębokość prawej prowadnicy na {side_label}. Zwiększ ostrożnie, żeby panel nie klinował się po wydruku.'
            if k.endswith('_slide_bottom_stop'):
                return f'Włącza dolny stop panelu wsuwanego na {side_label}. Stop zatrzymuje panel, żeby nie wpadł zbyt głęboko w prowadnice.'
            if k.endswith('_slide_stop_w'):
                return f'Szerokość dolnego stopu panelu na {side_label}. Zwykle zbliżona do szerokości kieszeni albo panelu.'
            if k.endswith('_slide_stop_x'):
                return f'Pozycja X dolnego stopu panelu na {side_label}. Ustaw na środek kieszeni, jeśli stop ma podpierać panel symetrycznie.'
            if k.endswith('_slide_stop_z_offset'):
                return f'Przesunięcie Z dolnego stopu względem startu kieszeni na {side_label}. Pozwala podnieść/opuścić ogranicznik panelu.'
            if k.endswith('_slide_stop_h'):
                return f'Wysokość dolnego stopu panelu na {side_label}. Większy stop mocniej blokuje panel, ale może przeszkadzać przy wsuwaniu.'
            if k.endswith('_slide_stop_d'):
                return f'Głębokość dolnego stopu panelu na {side_label}. Większa wartość daje mocniejszy ogranicznik, ale zwiększa ryzyko kolizji.'
            if 'panel' in k or 'kiesze' in l or 'prowad' in l:
                return 'Parametr panelu/kieszeni/prowadnic. Zmienia dopasowanie panelu wsuwanego lub wpuszczanego; po zmianie sprawdź podgląd.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_smart_pcb_post_tooltip(self, key, label=''):
        """FIX243D: dokładniejsze podpowiedzi dla słupków, śrub, PCB i uchwytów PCB."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            if k == 'post_h':
                return 'Wysokość słupka pod PCB od dna wewnętrznego. Gdy Auto PCB Z nad LiPo=1, możesz wpisać wartość większą od minimum — program podniesie do niej także PCB Z. Wartości za niskie zostaną podniesione do bezpiecznego minimum.'
            if k == 'post_d':
                return 'Średnica zewnętrzna słupka. Większa wartość daje mocniejszy słupek, ale zabiera miejsce wewnątrz.'
            if k in ['post_hole_d', 'screw_hole_d']:
                return 'Średnica otworu pod wkręt/śrubę. Dla wkrętów FDM zwykle ustaw trochę mniej niż średnica wkrętu.'
            if k == 'screw_head_d':
                return 'Średnica miejsca pod łeb śruby. Musi być większa od realnego łba, jeśli pokrywka ma się dobrze dokręcić.'
            if k == 'screw_head_h':
                return 'Wysokość/głębokość miejsca pod łeb śruby. Ustaw tak, żeby łeb nie wystawał albo nie kolidował z pokrywką.'
            if k == 'post_offset':
                return 'Odsunięcie automatycznych słupków od narożników. Większa wartość przesuwa słupki bliżej środka obudowy.'
            if k.startswith('post_') and k.endswith('_x'):
                return 'Ręczna pozycja X słupka. X=0 to środek obudowy; wartości dodatnie przesuwają w prawo.'
            if k.startswith('post_') and k.endswith('_y'):
                return 'Ręczna pozycja Y słupka. Y=0 to środek obudowy; wartości dodatnie przesuwają w stronę tyłu/back.'
            if k.startswith('post_enabled_'):
                return 'Włącza lub wyłącza pojedynczy słupek. Przydatne, gdy słupek koliduje z elektroniką albo otworem.'
            if 'post' in k and ('circle' in k or 'count' in k):
                return 'Parametr rozmieszczenia słupków w obudowie okrągłej. Kontroluje liczbę lub średnicę okręgu słupków.'
            if k == 'pcb_board_x':
                return 'Pozycja X pomocniczego obrysu PCB. X=0 to środek obudowy. Obrys pomaga rozmieścić uchwyty i kolizje.'
            if k == 'pcb_board_y':
                return 'Pozycja Y pomocniczego obrysu PCB. Y=0 to środek obudowy. Dodatnie Y przesuwa PCB w stronę back.'
            if k == 'pcb_board_w':
                return 'Szerokość pomocniczego obrysu PCB w osi X. Nie jest samą płytką STL, ale pomaga ustawić mocowania.'
            if k == 'pcb_board_h':
                return 'Długość pomocniczego obrysu PCB w osi Y. Ustaw zgodnie z realną płytką, żeby widzieć kolizje.'
            if k == 'pcb_board_z':
                return 'Wysokość spodu PCB nad dnem wewnętrznym. Gdy Auto PCB Z nad LiPo=1, program pilnuje tylko bezpiecznego minimum; możesz wpisać większą wartość, a wysokość słupków zostanie do niej zsynchronizowana.'
            if k == 'pcb_board_th':
                return 'Grubość samego laminatu PCB, zwykle 1.6 mm. PCB Z oznacza dolną powierzchnię tego laminatu.'
            if k == 'pcb_components_bottom_h':
                return 'Maksymalne wystawanie elementów poniżej laminatu. Zmniejsza rzeczywisty luz nad LiPo; nie zmienia wysokości słupków.'
            if k == 'pcb_components_top_h':
                return 'Maksymalne wystawanie elementów powyżej laminatu. Jest uwzględniane w kontroli kolizji z LID.'
            if k.startswith('pcb_edge_holder') or 'edge_holder' in k:
                if k.endswith('_enabled'):
                    return 'Włącza uchwyty krawędziowe PCB. Dobre, gdy nie chcesz wiercić płytki albo używać słupków.'
                if k.endswith('_h'):
                    return 'Wysokość uchwytu krawędziowego PCB. Powinna odpowiadać wysokości płytki nad dnem.'
                if k.endswith('_slot_h'):
                    return 'Wysokość szczeliny uchwytu PCB. Dobierz do grubości płytki, zwykle z lekkim luzem.'
                if k.endswith('_wall'):
                    return 'Grubość ścianki uchwytu PCB. Większa wartość jest mocniejsza, ale zabiera miejsce.'
                if k.endswith('_lip'):
                    return 'Warga/zatrzask uchwytu PCB. Trzyma krawędź płytki, ale zbyt duża może utrudnić montaż.'
                if k.endswith('_count'):
                    return 'Liczba uchwytów krawędziowych PCB. Więcej uchwytów lepiej trzyma płytkę, ale zwiększa kolizje.'
                if k.endswith('_margin'):
                    return 'Margines uchwytów PCB od krawędzi płytki. Zwiększ, jeśli uchwyt wchodzi w elementy na PCB.'
                return 'Parametr uchwytu krawędziowego PCB. Kontroluje trzymanie płytki bez śrub.'
            if 'pcb_clip' in k or ('clip' in k and 'pcb' in k):
                if k.endswith('_enabled'):
                    return 'Włącza klipsy PCB. Klips dociska płytkę zamiast mocowania śrubą.'
                if k.endswith('_h'):
                    return 'Wysokość klipsa PCB. Ustaw zgodnie z poziomem płytki nad dnem.'
                if k.endswith('_w'):
                    return 'Szerokość klipsa PCB. Większa wartość daje większą powierzchnię trzymania.'
                if k.endswith('_d'):
                    return 'Głębokość klipsa PCB. Zbyt duża może kolidować z elementami na płytce.'
                if k.endswith('_lip'):
                    return 'Warga klipsa PCB. Musi trzymać płytkę, ale nie może być zbyt agresywna po wydruku FDM.'
                return 'Parametr klipsa PCB. Kontroluje docisk i trzymanie płytki.'
            if 'pcb' in k or 'płyt' in l or 'plyt' in l:
                return 'Parametr pomocniczy PCB. Używany do pozycjonowania płytki, uchwytów i kontroli kolizji w obudowie.'
            if 'screw' in k or 'śrub' in l or 'srub' in l:
                return 'Parametr śruby/mocowania. Dobierz do realnych śrub i tolerancji druku FDM.'
            if 'post' in k or 'słupek' in l or 'slupek' in l:
                return 'Parametr słupka mocującego. Wpływa na mocowanie śrub/płytki i miejsce wewnątrz obudowy.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_smart_lid_display_tooltip(self, key, label=''):
        """FIX243E: dokładniejsze podpowiedzi dla pokrywki, rantu, LCD/wyświetlacza i clampu."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            if k == 'lid_th':
                return 'Grubość górnej płyty pokrywki. Wpływa na sztywność LID oraz głębokość wycięć/otworów w pokrywce.'
            if k == 'lid_gap':
                return 'Luz między BODY a LID. Zwiększ, gdy pokrywka po wydruku wchodzi za ciasno; zmniejsz, gdy ma zbyt duży luz.'
            if k == 'lid_style':
                return 'Styl pokrywki: płaska, z rantem wewnętrznym albo zewnętrzną obejmą. Zmienia sposób osadzenia LID na BODY.'
            if k == 'lid_rim_h':
                return 'Wysokość rantu pokrywki wchodzącego w BODY. Większy rant lepiej centruje, ale może kolidować z elektroniką.'
            if k == 'lid_rim_wall':
                return 'Grubość ścianki rantu LID. Zbyt cienka może pękać, zbyt gruba zmniejsza miejsce wewnątrz obudowy.'
            if k == 'lid_top_edge':
                return 'Dodatkowa krawędź/obrzeże pokrywki. Użyj do wzmocnienia albo lepszego wizualnego domknięcia.'
            if k == 'lid_mount_holes':
                return 'Włącza otwory montażowe w pokrywce zgodne ze słupkami/śrubami. Sprawdź zgodność ze słupkami BODY.'
            if k == 'lid_posts':
                return 'Włącza słupki po stronie pokrywki. Przydatne dla mocowania od góry albo dodatkowego dystansu.'
            if k == 'lid_snaps':
                return 'Włącza zatrzaski pokrywki. Zatrzaski są wygodne, ale wymagają testu tolerancji i materiału.'
            if k.startswith('lid_snap'):
                return 'Parametr zatrzasku LID. Zmieniaj małymi krokami, bo zbyt ciasny zatrzask może pękać albo blokować montaż.'
            if k == 'lid_display_enabled':
                return 'Włącza moduł wyświetlacza/okna w pokrywce. Po włączeniu sprawdź pozycję i wymiary w podglądzie LID.'
            if k == 'lid_display_x':
                return 'Pozycja X środka wyświetlacza na pokrywce. X=0 to środek LID; dodatnie wartości przesuwają w prawo.'
            if k == 'lid_display_y':
                return 'Pozycja Y środka wyświetlacza na pokrywce. Y=0 to środek LID; dodatnie wartości przesuwają w stronę back.'
            if k == 'lid_display_w':
                return 'Szerokość okna/obszaru wyświetlacza w pokrywce. Ustaw większą od aktywnego ekranu o wymagany luz.'
            if k == 'lid_display_h':
                return 'Wysokość okna/obszaru wyświetlacza w pokrywce. Ustaw większą od aktywnego ekranu o wymagany luz.'
            if k == 'lid_display_corner_r':
                return 'Promień narożników okna wyświetlacza. Zbyt duży promień może wejść w pole widoczne ekranu.'
            if k == 'lid_display_clearance':
                return 'Luz wokół wyświetlacza lub okna. Zwiększ, gdy ekran/ramka po wydruku nie mieści się w otworze.'
            if k == 'lid_display_frame_enabled':
                return 'Włącza ramkę wokół wyświetlacza. Ramka wzmacnia okno i poprawia wygląd frontu LID.'
            if k == 'lid_display_frame_wall':
                return 'Szerokość ramki wokół okna wyświetlacza. Większa ramka jest mocniejsza, ale zmniejsza pole widoczne.'
            if k == 'lid_display_frame_h':
                return 'Wysokość/grubość ramki wyświetlacza nad powierzchnią LID. Dodatnia wartość tworzy wystającą ramkę.'
            if k == 'lid_display_recess_depth':
                return 'Głębokość wpuszczenia wyświetlacza w pokrywkę. Użyj, gdy ekran/plexi ma być schowany równo z powierzchnią.'
            if k == 'lid_display_screw_holes_enabled':
                return 'Włącza otwory śrubowe przy wyświetlaczu. Ustaw rozstaw zgodnie z realnym modułem LCD/OLED.'
            if k == 'lid_display_screw_spacing_x':
                return 'Rozstaw śrub wyświetlacza w osi X. Zmierz realny moduł od środka do środka otworów.'
            if k == 'lid_display_screw_spacing_y':
                return 'Rozstaw śrub wyświetlacza w osi Y. Zmierz realny moduł od środka do środka otworów.'
            if k == 'lid_display_screw_d':
                return 'Średnica otworów pod śruby wyświetlacza. Dodaj tolerancję FDM, jeśli śruby mają przechodzić luźno.'
            if k == 'lid_display_posts_enabled':
                return 'Włącza słupki/dystanse pod wyświetlacz od strony pokrywki. Pomaga przykręcić lub podeprzeć moduł.'
            if k == 'lid_display_post_d':
                return 'Średnica słupków pod wyświetlacz. Większa średnica jest mocniejsza, ale może kolidować z modułem.'
            if k == 'lid_display_post_h':
                return 'Wysokość słupków pod wyświetlacz. Dobierz do dystansu między pokrywką a płytką wyświetlacza.'
            if k == 'lid_display_post_hole_d':
                return 'Średnica otworu w słupku pod śrubę wyświetlacza. Dla wkrętów zwykle trochę mniejsza niż nominalna średnica.'
            if k == 'lid_display_clamp_enabled':
                return 'Włącza docisk/obejmę wyświetlacza jako element mocujący. Przydatne, gdy wyświetlacz ma być trzymany od środka.'
            if 'display_clamp' in k or ('clamp' in k and 'display' in k):
                if k.endswith('_w'):
                    return 'Szerokość obejmy/docisku wyświetlacza. Powinna pasować do modułu i nie zasłaniać aktywnego ekranu.'
                if k.endswith('_h'):
                    return 'Wysokość obejmy/docisku wyświetlacza. Sprawdź kolizję z modułem i śrubami.'
                if k.endswith('_th') or k.endswith('_d'):
                    return 'Grubość/głębokość obejmy wyświetlacza. Większa wartość wzmacnia docisk, ale zabiera miejsce.'
                return 'Parametr obejmy/docisku wyświetlacza. Kontroluje mocowanie LCD/OLED od wewnętrznej strony pokrywki.'
            if k.startswith('lid_display') or 'display' in k or 'lcd' in k or ('wyświetl' in l) or ('wyswietl' in l):
                return 'Parametr wyświetlacza w pokrywce. Kontroluje okno, ramkę, śruby albo mocowanie modułu LCD/OLED.'
            if k.startswith('lid_') or 'pokryw' in l or 'lid' in l:
                return 'Parametr pokrywki LID. Wpływa na dopasowanie, rant, zatrzaski albo elementy montowane na pokrywce.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_smart_divider_preview_tooltip(self, key, label=''):
        """FIX243F: dokładniejsze podpowiedzi dla przegród, narożników, luzów i narzędzi podglądu."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            if k == 'internal_dividers_enabled':
                return 'Włącza przegrody wewnętrzne w BODY. Przegrody dzielą wnętrze obudowy, ale mogą kolidować z PCB, słupkami i otworami.'
            if k == 'internal_dividers_x':
                return 'Liczba przegród w kierunku X. Dzielą szerokość obudowy na komory; 0 oznacza brak przegród w tej osi.'
            if k == 'internal_dividers_y':
                return 'Liczba przegród w kierunku Y. Dzielą długość obudowy na komory; 0 oznacza brak przegród w tej osi.'
            if k == 'internal_divider_th':
                return 'Grubość przegród wewnętrznych. Większa grubość jest mocniejsza, ale zabiera miejsce w komorach.'
            if k == 'internal_divider_h':
                return 'Wysokość przegród od dna BODY. Ustaw niżej niż case_h, jeśli pokrywka lub PCB mają przechodzić nad przegrodą.'
            if k == 'internal_divider_floor':
                return 'Start/przesunięcie przegród od dna. Zwykle 0; większa wartość podnosi przegrody nad podłogę body.'
            if k == 'internal_divider_margin':
                return 'Margines przegród od ścian obudowy. Zwiększ, gdy przegrody są zbyt blisko ścian, narożników lub słupków.'
            if k == 'internal_divider_show_cell_labels':
                return 'Pokazuje opisy komór w podglądzie. To pomoc wizualna, nie zmienia geometrii STL.'
            if k.startswith('internal_divider') or 'przegrod' in l:
                return 'Parametr przegród wewnętrznych. Po zmianie sprawdź kolizje z PCB, słupkami, przewodami i otworami.'
            if k == 'corner_style':
                return 'Styl narożników obudowy: ostre, zaokrąglone albo fazowane. Wpływa na obrys BODY i LID.'
            if k == 'corner_r':
                return 'Promień albo wielkość skosu narożników. Zbyt duży może wejść w otwory, słupki lub panele.'
            if k == 'round_d':
                return 'Średnica zewnętrzna okrągłej obudowy. W trybie okrągłym zastępuje szerokość/długość prostokąta.'
            if k == 'round_wall':
                return 'Grubość ścianki obudowy okrągłej. Zbyt cienka osłabia wydruk, zbyt gruba zmniejsza wnętrze.'
            if k == 'round_post_circle_d':
                return 'Średnica okręgu rozmieszczenia słupków w obudowie okrągłej. Program ogranicza ją do bezpiecznego zakresu.'
            if k == 'round_post_count':
                return 'Liczba słupków w okrągłej obudowie. Typowe wartości to 3, 4 albo 6.'
            if k == 'clearance':
                return 'Ogólny luz drukarski. Pomaga dopasować otwory, panele i elementy po wydruku FDM. Zmieniaj małymi krokami.'
            if 'clearance' in k or 'luz' in l:
                return 'Luz montażowy/drukarski konkretnego elementu. Większy luz ułatwia montaż, ale może powodować luźne spasowanie.'
            if 'tolerance' in k or 'toleranc' in l:
                return 'Tolerancja dopasowania. Używaj do kompensacji niedokładności druku i materiału.'
            if 'grid' in k or 'siat' in l:
                if 'minor' in k or 'drob' in l:
                    return 'Drobna siatka pomocnicza podglądu. Ułatwia precyzyjne ustawianie, nie zmienia STL.'
                if 'step' in k or 'krok' in l:
                    return 'Krok siatki podglądu w mm. Większy krok porządkuje widok, mniejszy pomaga przy precyzyjnej edycji.'
                return 'Siatka podglądu. To tylko pomoc wizualna do ustawiania elementów, nie zmienia geometrii modelu.'
            if 'snap' in k or 'snap' in l:
                return 'Snap/przyciąganie w podglądzie. Po włączeniu przesuwane elementy wskakują na ustalony krok w mm.'
            if 'ruler' in k or 'linij' in l or 'pomiar' in l:
                return 'Narzędzie pomiaru na podglądzie. Pozwala mierzyć odległości w mm; nie zmienia projektu ani geometrii.'
            if 'hud' in k:
                return 'HUD pozycji na podglądzie. Pokazuje współrzędne zaznaczonego elementu; to tylko informacja pomocnicza.'
            if 'preview' in k and ('zoom' in k or 'pan' in k):
                return 'Ustawienie podglądu. Zmienia tylko widok na ekranie, nie model STL/SCAD.'
            if 'preview' in k or 'podgl' in l:
                return 'Parametr podglądu. Pomaga oglądać i edytować projekt, ale nie zmienia eksportowanej geometrii, chyba że dotyczy elementu modelu.'
            if 'margin' in k or 'margines' in l:
                return 'Margines danego elementu. Zwiększa odstęp od krawędzi lub sąsiednich elementów.'
            if 'offset' in k or 'przesuni' in l:
                return 'Przesunięcie względem pozycji bazowej. Dodatnie i ujemne wartości przesuwają element w zależności od jego osi.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_smart_export_project_tooltip(self, key, label=''):
        """FIX243G: dokładniejsze podpowiedzi dla eksportu, OpenSCAD, PNG, projektów i szablonów."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            if k == 'export_file_name':
                return 'Nazwa bazowa eksportu bez rozszerzenia. Program sam doda .scad, .stl, .png, .html albo .zip zależnie od operacji.'
            if k == 'export_mode':
                return 'Tryb eksportu: assembly = podgląd całości, body = dół, lid = pokrywka, panel_front/back = osobny panel, display_clamp = docisk wyświetlacza.'
            if k == 'output_dir':
                return 'Folder wyjściowy dla SCAD/STL/PNG/HTML/ZIP. Ustaw katalog, do którego program ma zapisywać wygenerowane pliki.'
            if k == 'recent_project_combo':
                return 'Lista ostatnio otwieranych projektów JSON. Wybór z listy nie zmienia modelu, dopóki projekt nie zostanie wczytany.'
            if k == 'openscad_path':
                return 'Ścieżka do OpenSCAD.exe. Jest wymagana do automatycznego generowania STL/PNG; sam zapis SCAD może działać bez niej.'
            if k == 'openscad_timeout':
                return 'Limit czasu procesu OpenSCAD. Większy model lub wysoka jakość PNG/STL może wymagać dłuższego czasu.'
            if k == 'openscad_fn':
                return 'Parametr $fn dla OpenSCAD. Większa wartość wygładza okręgi, ale wydłuża render i zwiększa pliki.'
            if 'openscad' in k and 'camera' in k:
                if k.endswith('_distance'):
                    return 'Odległość kamery w renderze PNG OpenSCAD. Większa wartość oddala model.'
                if k.endswith('_x') or k.endswith('_y') or k.endswith('_z'):
                    return 'Składnik kamery OpenSCAD. Zmienia kierunek patrzenia w renderze PNG, nie zmienia modelu.'
                return 'Parametr kamery OpenSCAD do PNG. Zmienia tylko ujęcie/render, nie geometrię.'
            if 'openscad' in k and ('img' in k or 'png' in k):
                if k.endswith('_w'):
                    return 'Szerokość renderu PNG w pikselach. Większa wartość daje większy obraz i dłuższy czas generowania.'
                if k.endswith('_h'):
                    return 'Wysokość renderu PNG w pikselach. Większa wartość daje większy obraz i dłuższy czas generowania.'
                return 'Parametr renderu PNG z OpenSCAD. Dotyczy obrazu, nie geometrii STL.'
            if k.startswith('openscad'):
                return 'Parametr współpracy z OpenSCAD. Dotyczy generowania STL/PNG albo sposobu uruchamiania OpenSCAD.'
            if k == 'png_preview_mode':
                return 'Co ma pokazać PNG: automatycznie według eksportu albo konkretna część modelu. Nie zmienia projektu.'
            if k == 'png_preview_quality':
                return 'Preset jakości PNG. Wyższa jakość daje lepszy obraz, ale trwa dłużej.'
            if k == 'png_preview_viewall':
                return 'Dopasowuje cały model do kadru PNG. Pomaga uniknąć uciętych krawędzi na renderze.'
            if k == 'png_preview_open':
                return 'Po wygenerowaniu automatycznie otwiera PNG. Nie wpływa na sam eksport modelu.'
            if k == 'png_html_auto':
                return 'Automatycznie tworzy galerię HTML po wygenerowaniu PNG. Przydatne do przeglądania wielu widoków.'
            if k == 'export_png_combo':
                return 'Lista wygenerowanych PNG w folderze wyjściowym. Wybór zmienia tylko oglądany obraz w podglądzie PNG.'
            if k == 'export_png_canvas':
                return 'Podgląd wygenerowanego PNG. Kółko myszy zmienia zoom, przeciąganie przesuwa obraz.'
            if k.startswith('png_') or 'png' in k:
                return 'Parametr PNG. Dotyczy renderów obrazów i galerii, nie zmienia geometrii STL.'
            if k == 'export_diagnostics':
                return 'Raport diagnostyczny eksportu. Pokazuje ścieżki, status OpenSCAD, logi i znalezione pliki — pomaga znaleźć problem z eksportem.'
            if 'diagnostic' in k or 'diagnost' in l:
                return 'Diagnostyka programu. Służy do sprawdzenia ścieżek, błędów i konfiguracji; nie zmienia modelu.'
            if 'template' in k or 'szablon' in l:
                return 'Szablon projektu lub elementu. Ułatwia szybkie odtworzenie ustawień, ale przed zapisem sprawdź nazwę i aktualny projekt.'
            if 'project' in k or 'projekt' in l:
                return 'Parametr projektu. Dotyczy zapisu/wczytywania konfiguracji JSON, nie bezpośredniej geometrii pojedynczego elementu.'
            if 'backup' in k or 'kopia' in l:
                return 'Kopia zapasowa projektu. Pomaga wrócić do poprzednich ustawień po błędzie lub eksperymencie.'
            if 'json' in k:
                return 'Plik JSON projektu. Zawiera parametry modelu i elementów, ale nie jest gotowym STL.'
            if 'zip' in k:
                return 'Paczka ZIP z plikami wynikowymi lub projektem. Ułatwia przenoszenie i archiwizację.'
            if 'folder' in k or 'dir' in k or 'katalog' in l:
                return 'Folder/katalog roboczy. Upewnij się, że masz prawo zapisu i że ścieżka nie zawiera problematycznych znaków.'
            if 'batch' in k or 'wsad' in l:
                return 'Operacja wsadowa. Może wygenerować wiele plików po kolei, więc sprawdź tryb i folder wyjściowy przed startem.'
            if 'auto' in k and ('export' in k or 'png' in k or 'stl' in k):
                return 'Automatyczna operacja eksportu. Program wykona kilka kroków samodzielnie; w razie problemu sprawdź diagnostykę.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_smart_electronics_cutout_tooltip(self, key, label=''):
        """FIX243H: podpowiedzi dla typowych wycięć elektroniki: USB, SMA, przewody, wentylacja, bateria."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            both = f'{k} {l}'
            if 'usb' in both:
                if k.endswith('_x'):
                    return 'Pozycja X złącza USB. Ustaw względem środka wybranej ściany/panelu i sprawdź z realną płytką.'
                if k.endswith('_y'):
                    return 'Pozycja Y złącza USB. Dla front/back zwykle techniczne; dla lid/bottom może przesuwać port przód/tył.'
                if k.endswith('_z'):
                    return 'Pozycja Z złącza USB, czyli wysokość od dna BODY. Zmierz od spodu płytki/obudowy do środka portu.'
                if k.endswith('_w'):
                    return 'Szerokość otworu USB. Dodaj luz FDM, szczególnie dla USB-C, żeby wtyk wchodził bez tarcia.'
                if k.endswith('_h'):
                    return 'Wysokość otworu USB. Dla USB-C zwykle mała, ale wymaga luzu na niedokładność druku.'
                if 'c' in both:
                    return 'Parametr USB-C. USB-C wymaga precyzyjnego otworu z lekkim luzem oraz kontroli położenia płytki.'
                return 'Parametr złącza USB. Najważniejsze są pozycja środka portu oraz luz na wtyczkę po wydruku.'
            if 'rj45' in both or 'ethernet' in both or 'lan' in both:
                return 'Parametr otworu RJ45/Ethernet. Zostaw zapas na zatrzask wtyczki i sprawdź wysokość portu względem płytki.'
            if 'jack' in both or 'audio' in both:
                return 'Parametr otworu JACK/audio. Dla okrągłego gniazda użyj średnicy z lekkim luzem na wtyk.'
            if 'switch' in both or 'przełącz' in both or 'przelacz' in both:
                return 'Parametr przełącznika. Sprawdź nie tylko otwór, ale też miejsce na korpus przełącznika od środka.'
            if 'button' in both or 'przycisk' in both:
                return 'Parametr przycisku. Ustaw luz tak, żeby przycisk nie klinował się po wydruku i miał miejsce na skok.'
            if 'led' in both or 'diod' in both:
                return 'Parametr diody LED/otworu LED. Dla diody 3/5 mm dodaj mały luz albo zaplanuj wcisk/klejenie.'
            if 'sma' in both or 'anten' in both:
                if k.endswith('_d') or 'śred' in l or 'sred' in l:
                    return 'Średnica otworu pod SMA/antenę. Zmierz gwint/złącze i dodaj luz na druk oraz podkładkę/nakrętkę.'
                return 'Parametr złącza antenowego/SMA. Pamiętaj o miejscu na nakrętkę, podkładkę i promień zgięcia przewodu.'
            if 'cable' in both or 'wire' in both or 'przew' in both or ('kabel' in both):
                return 'Parametr przepustu przewodu/kabla. Zostaw luz na izolację, promień zgięcia i ewentualną odgiętkę.'
            if 'grommet' in both or 'przepust' in both:
                return 'Przepust kablowy. Otwór powinien pasować do gumowego przepustu lub dławika z lekkim luzem montażowym.'
            if 'vent' in both or 'wentyl' in both or 'grill' in both or ('kratk' in both):
                if 'count' in k or 'licz' in l:
                    return 'Liczba otworów wentylacyjnych. Więcej otworów poprawia przepływ, ale osłabia ściankę.'
                if 'spacing' in k or 'rozstaw' in l:
                    return 'Rozstaw otworów wentylacyjnych. Zostaw mostki materiału, żeby kratka nie była zbyt delikatna.'
                if k.endswith('_w'):
                    return 'Szerokość otworu/kratki wentylacyjnej. Większe otwory lepiej wentylują, ale łatwiej wpuszczają kurz.'
                if k.endswith('_h'):
                    return 'Wysokość otworu/kratki wentylacyjnej. Przy długich szczelinach sprawdź wytrzymałość mostków.'
                return 'Parametr wentylacji. Balansuj przepływ powietrza z wytrzymałością ściany i ochroną elektroniki.'
            if '18650' in both or '14500' in both or 'battery' in both or ('bateria' in both) or ('aku' in both):
                if 'door' in both or 'klapk' in both:
                    return 'Klapka baterii. Zostaw luz na wsuwanie, zatrzask i tolerancję materiału po wydruku.'
                if 'holder' in both or 'koszyk' in both:
                    return 'Koszyk/uchwyt baterii. Sprawdź średnicę ogniwa, długość ze stykami i miejsce na przewody.'
                if k.endswith('_w'):
                    return 'Szerokość komory baterii. Dodaj luz na koszyk, izolację i tolerancję druku.'
                if k.endswith('_h') or k.endswith('_l'):
                    return 'Długość/wysokość komory baterii. Uwzględnij sprężynę, styki i przewody.'
                if k.endswith('_d'):
                    return 'Głębokość komory baterii. Sprawdź średnicę ogniwa i grubość materiału pod spodem.'
                return 'Parametr baterii/akumulatora. Zawsze sprawdź realne wymiary ogniwa, koszyka, styków i przewodów.'
            if 'sensor' in both or 'czuj' in both:
                return 'Parametr czujnika/modułu. Sprawdź pole widzenia, dostęp powietrza/światła i miejsce na płytkę od środka.'
            if 'gps' in both:
                return 'Parametr modułu GPS/anteny GPS. Unikaj metalowych przesłon i zostaw miejsce na antenę oraz przewód.'
            if 'oled' in both or 'display' in both:
                return 'Parametr wyświetlacza/modułu OLED. Sprawdź aktywne pole ekranu, płytkę modułu i złącze przewodów.'
            if 'slot' in both or 'szczelin' in both:
                return 'Szczelina/slot. Dla druku FDM zostaw zaokrąglone końce albo promień, żeby zmniejszyć ryzyko pękania.'
            if 'mount' in both or 'mocow' in both:
                return 'Parametr mocowania. Sprawdź dostęp narzędzia, miejsce na śrubę/nakrętkę i kolizje z elektroniką.'
            if 'cutout' in both or 'wyci' in both:
                return 'Wycięcie w obudowie. Dodaj luz na realny element i sprawdź pozycję w podglądzie przed eksportem STL.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_smart_print_strength_tooltip(self, key, label=''):
        """FIX243I: podpowiedzi drukarskie dla grubości, tolerancji, wzmocnień i wytrzymałości."""
        try:
            k = str(key or '').strip().lower()
            l = str(label or '').strip().lower()
            both = f'{k} {l}'
            if k == 'case_w':
                return 'Szerokość zewnętrzna obudowy w osi X. Po zmianie sprawdź, czy otwory, panele, PCB i słupki nadal mieszczą się w środku.'
            if k == 'case_l':
                return 'Długość zewnętrzna obudowy w osi Y. Po zmianie sprawdź pozycję PCB, słupków, przegród i elementów na bokach.'
            if k == 'case_h':
                return 'Wysokość BODY od dna do góry dolnej części. Wpływa na pozycję Z otworów, paneli, przegród i przestrzeń na elektronikę.'
            if k in ['wall_front', 'wall_back', 'wall_left', 'wall_right']:
                side = {'wall_front': 'przedniej', 'wall_back': 'tylnej', 'wall_left': 'lewej', 'wall_right': 'prawej'}.get(k, 'wybranej')
                return f'Grubość {side} ściany BODY. Dla FDM zwykle bezpiecznie trzymać co najmniej kilka linii dyszy; zbyt cienka ściana pęka przy otworach.'
            if k == 'wall':
                return 'Wspólna grubość ścian dla starszych projektów. W nowszej konfiguracji lepiej kontrolować front/back/left/right osobno.'
            if k == 'bottom':
                return 'Grubość dna BODY. Wpływa na sztywność, miejsce na śruby/słupki oraz na elementy liczone od podłogi obudowy.'
            if k == 'lid_th':
                return 'Grubość pokrywki. Dla dużych pokrywek zwiększ, jeśli LID się wygina; dla małych obudów pilnuj miejsca na śruby i rant.'
            if 'wall' in k and ('th' in k or 'thick' in k or 'grubo' in l):
                return 'Grubość ścianki elementu. Dla FDM unikaj wartości mniejszych niż kilka szerokości linii dyszy.'
            if 'thickness' in k or k.endswith('_th') or 'grubo' in l:
                return 'Grubość elementu w mm. Większa wartość zwiększa wytrzymałość, ale zabiera miejsce i wydłuża druk.'
            if 'rib' in both or 'żebr' in l or 'zebr' in l:
                return 'Żebro wzmacniające. Zwiększa sztywność bez mocnego pogrubiania całej ściany; sprawdź kolizje z PCB i przewodami.'
            if 'reinforce' in both or 'wzmoc' in both:
                return 'Wzmocnienie elementu. Poprawia wytrzymałość, ale może kolidować z wnętrzem albo utrudnić montaż.'
            if 'support' in both or 'podpor' in both:
                return 'Podpora lub element wspierający w modelu. Nie mylić z podporami slicera; sprawdź, czy nie blokuje elektroniki.'
            if 'brace' in both:
                return 'Stężenie/wzmocnienie. Pomaga przy większych płaskich powierzchniach lub długich ściankach.'
            if 'min' in k and ('wall' in k or 'th' in k or 'grubo' in l):
                return 'Minimalna grubość. Dla FDM ustaw zgodnie z dyszą, liczbą obrysów i materiałem; zbyt mała wartość może nie wydrukować się poprawnie.'
            if 'nozzle' in both or 'dysza' in both:
                return 'Dysza drukarki. Typowo 0.4 mm; projektowane grubości najlepiej ustawiać jako wielokrotność szerokości linii.'
            if 'line_width' in k or 'line width' in both or 'szerokość linii' in both or ('szerokosc linii' in both):
                return 'Szerokość linii druku. Grubości ścian i małych detali najlepiej dobierać jako wielokrotność tej wartości.'
            if 'layer' in both or 'warstwa' in both:
                return 'Wysokość warstwy. Niższa daje lepszy detal, wyższa szybszy druk; wpływa na wygląd skosów i napisów.'
            if 'bridge' in both or 'most' in both:
                return 'Most/bridging. Długie poziome odcinki bez podparcia mogą zwisać; rozważ zaokrąglenie, fazę albo zmianę orientacji druku.'
            if 'overhang' in both or 'zwis' in both:
                return 'Zwis. Zbyt duży kąt może wymagać podpór w slicerze albo zmiany konstrukcji.'
            if 'support' in k and ('slicer' in both or 'druk' in both):
                return 'Podpory slicera. Program ich nie generuje; ustawisz je w slicerze przed drukiem STL.'
            if 'fit' in both or 'pasow' in both or 'spas' in both:
                return 'Pasowanie elementów. Dla FDM lepiej dodać luz próbny i wydrukować mały test przed finalną obudową.'
            if 'press' in both or 'wcisk' in both:
                return 'Pasowanie na wcisk. Wymaga dokładnego testu materiału i drukarki; zbyt mały luz może rozwarstwić element.'
            if 'friction' in both or 'tarcie' in both:
                return 'Tarcie przy ruchu/wsuwaniu. Zwiększ luz albo wygładź prowadnice, jeśli element klinuje się po wydruku.'
            if 'clearance' in k or 'luz' in l:
                return 'Luz drukarski. Dla typowego FDM zwiększa szansę montażu po wydruku; za duży luz powoduje chybotanie elementów.'
            if 'clip' in both or 'zatrzask' in both:
                return 'Zatrzask/klips. To mały element narażony na pękanie; drukuj w korzystnej orientacji i testuj luz na próbce.'
            if 'tab' in both or 'wypust' in both:
                return 'Wypustka/zaczep. Największą wytrzymałość daje orientacja druku, w której warstwy nie odrywają się w kierunku pracy zaczepu.'
            if 'hinge' in both or 'zawias' in both:
                return 'Zawias. Wymaga luzu i dobrej orientacji warstw; po wydruku sprawdź, czy nie zespawał się z osią.'
            if 'thin' in both or 'cienk' in both:
                return 'Cienki detal. Może być kruchy albo niewydrukowany, jeśli jest mniejszy niż możliwości dyszy i materiału.'
            if 'pla' in both:
                return 'PLA jest łatwe w druku, ale mniej odporne na temperaturę. Do auta lub słońca lepiej rozważyć PETG/ABS/ASA.'
            if 'petg' in both:
                return 'PETG daje dobrą odporność i lekką elastyczność, ale wymaga kontroli nitek i tolerancji.'
            if 'abs' in both or 'asa' in both:
                return 'ABS/ASA są mocniejsze termicznie, ale wymagają kontroli skurczu, komory i przyczepności stołu.'
            if 'material' in both or 'materiał' in both or 'material' in both:
                return 'Materiał druku wpływa na luz, skurcz, wytrzymałość i odporność cieplną. Testuj spasowanie na krótkiej próbce.'
            if 'stl' in both and ('quality' in both or 'jako' in both):
                return 'Jakość STL wpływa na gładkość łuków i rozmiar pliku. Bardzo wysoka jakość wydłuża obliczenia i slicing.'
            if 'orientation' in both or 'orientac' in both:
                return 'Orientacja druku wpływa na wytrzymałość. Małe zaczepy i prowadnice ustaw tak, żeby warstwy nie rozrywały się pod obciążeniem.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return None

    def get_field_tooltip_text(self, key, label=''):
        """Delegat podpowiedzi pól do modułu caselab_ui."""
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        get_field_tooltip_text = _runtime_ui_symbol("caselab_ui.tooltips", "get_field_tooltip_text")
        return get_field_tooltip_text(self, key, label)

    def get_smart_control_tooltip(self, widget, text=''):
        """FIX243K: podpowiedzi dla comboboxów, checkboxów, treeview i kontrolek bez ręcznego opisu."""
        try:
            txt = str(text or '').strip()
            low = txt.lower()
            cls = ''
            try:
                cls = str(widget.winfo_class() or '').lower()
            except Exception:
                cls = ''
            if 'treeview' in cls:
                try:
                    if widget == getattr(self, 'holes_tree', None):
                        return 'Lista otworów. Kliknięcie wybiera otwór do edycji; filtr ściany ogranicza widoczne elementy.'
                    if widget == getattr(self, 'texts_tree', None):
                        return 'Lista napisów. Kliknięcie wybiera napis do edycji; filtr ściany ogranicza widoczne elementy.'
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                return 'Lista elementów. Wybierz wpis, aby podejrzeć lub edytować jego parametry.'
            values = []
            try:
                values = [str(v).strip().lower() for v in widget.cget('values')]
            except Exception:
                values = []
            if 'combobox' in cls or values:
                joined = ' '.join(values)
                if {'all', 'front', 'back'}.issubset(set(values)) or 'panel_front' in joined:
                    return 'Wybór powierzchni/filtra. `all` pokazuje wszystko, konkretna ściana ogranicza widok i cel dodawania elementów.'
                if 'assembly' in values and 'body' in values and ('lid' in values):
                    return 'Wybór części modelu: assembly = całość, body = dół, lid = pokrywka, panel_front/back = osobny panel.'
                if 'rect' in values or 'rectangle' in values or 'circle' in values or ('slot' in values):
                    return 'Wybór typu otworu. Zmienia interpretację pól W/H/promień i sposób generowania wycięcia.'
                if 'raised' in values or 'engraved' in values or 'cut' in values:
                    return 'Wybór trybu napisu/elementu: wypukły, wklęsły/grawerowany albo wycinany.'
                if 'round' in values or 'chamfer' in values or 'sharp' in values:
                    return 'Wybór stylu narożników: zaokrąglone, fazowane albo ostre. Wpływa na obrys obudowy.'
                if 'inner_rim' in values or 'outer_skirt' in values or 'flat' in values:
                    return 'Wybór stylu pokrywki. Rant wewnętrzny centruje LID w BODY, obejma zewnętrzna nachodzi na obudowę.'
                if 'mm' in joined or 'px' in joined:
                    return 'Lista wartości/presetów. Wybierz gotową wartość albo wpisz własną, jeśli pole na to pozwala.'
                return 'Pole wyboru. Zmiana wartości może zmienić ustawienie modelu, widoku albo eksportu zależnie od kontekstu.'
            if 'check' in cls:
                if 'enabled' in low or 'włącz' in low or 'wlacz' in low:
                    return 'Włącza lub wyłącza daną funkcję/element. Jeśli element jest geometryczny, zmiana wpłynie na STL.'
                if 'show' in low or 'pokaż' in low or 'pokaz' in low:
                    return 'Pokazuje lub ukrywa informację w podglądzie/interfejsie. Zwykle nie usuwa danych z projektu.'
                if 'lock' in low or 'blok' in low:
                    return 'Blokuje edycję albo przesuwanie elementu. Przydatne, gdy element jest już dobrze ustawiony.'
                if 'auto' in low:
                    return 'Tryb automatyczny dla tej opcji. Program sam dobiera zachowanie na podstawie kontekstu.'
                return 'Przełącznik opcji. Zaznaczenie włącza funkcję; odznaczenie ją wyłącza.'
            if 'entry' in cls or 'spinbox' in cls:
                if 'x' == low:
                    return 'Wartość X. Znaczenie osi zależy od aktywnej ściany albo typu elementu.'
                if 'y' == low:
                    return 'Wartość Y. Dla niektórych ścian jest techniczna i zwykle zostaje 0.'
                if 'z' == low:
                    return 'Wartość Z. Najczęściej wysokość od dna BODY albo pozycja na ścianie.'
                return 'Pole wartości. Wpisz liczbę w mm, jeśli dotyczy wymiaru lub pozycji.'
            if 'canvas' in cls:
                return 'Obszar podglądu. Klikanie i przeciąganie może wybierać lub przesuwać elementy zależnie od aktywnego narzędzia.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return ''

    def get_smart_action_button_tooltip(self, text, widget=None):
        """FIX243J: dokładniejsze podpowiedzi dla przycisków akcji i przełączników."""
        try:
            raw = str(text or '').strip()
            low = raw.lower()
            if not low:
                return ''
            surface_shortcuts = {'sp', '+sp', 'in', '+in', 'fr', '+fr', 'bk', '+bk', 'l', '+l', 'r', '+r', 'lid', '+lid', 'pf', '+pf', 'pb', '+pb', 'akt', '+akt'}
            if low in surface_shortcuts:
                return ''
            if low in ['z elem.', 'z elem', 'z elementu']:
                return 'Ustawia aktywną ścianę na podstawie zaznaczonego otworu albo napisu. To ręczne działanie, bez automatycznego przełączania list.'
            if low in ['z rzutu', 'z rzut']:
                return 'Ustawia aktywną ścianę na podstawie aktualnego rzutu podglądu. AUTO/TOP są niejednoznaczne, więc wtedy nic nie zmienia.'
            if low in ['z podgl.', 'z podgl', 'z podglądu', 'z podgladu']:
                return 'Ustawia aktywną ścianę z aktualnego zaznaczenia w podglądzie, np. otworu, napisu, panelu albo LID.'
            if low in ['audyt', 'audit']:
                return 'Wypisuje do logu audyt projektu: elementy po ścianach, kontekst, rzut, zakresy wymiarów i gotowość eksportu. Nie zmienia modelu.'
            if low in ['zapisz', 'save', 'zapisz projekt']:
                return 'Zapisuje aktualny projekt do pliku JSON. To zapisuje parametry i listy elementów, nie generuje STL.'
            if low in ['wczytaj', 'load', 'otwórz', 'otworz', 'otwórz projekt', 'otworz projekt']:
                return 'Wczytuje projekt JSON. Zmieni aktualne parametry programu na zapisane w pliku.'
            if 'zapisz jako' in low:
                return 'Zapisuje projekt pod nową nazwą. Przydatne przed większymi zmianami albo testem nowej wersji.'
            if 'kopia' in low or 'backup' in low:
                return 'Tworzy albo otwiera kopię zapasową projektu. Użyj przed ryzykownymi zmianami.'
            if 'folder' == low or low.endswith(' folder') or 'otwórz folder' in low or ('otworz folder' in low):
                return 'Otwiera folder z plikami projektu lub eksportu. Nie zmienia modelu.'
            if low.startswith('dodaj') or low.startswith('+ '):
                return 'Dodaje nowy element z aktualnych pól formularza. Sprawdź aktywną ścianę/filtr oraz X/Y/Z przed dodaniem.'
            if low in ['+', 'add']:
                return 'Dodaje nowy element z aktualnych ustawień pól. Cel zależy od aktywnej ściany albo aktualnego formularza.'
            if 'aktualizuj' in low or low == 'akt':
                return 'Aktualizuje zaznaczony element wartościami z pól edycji. Przed kliknięciem upewnij się, że zaznaczony jest właściwy element.'
            if 'usuń' in low or 'usun' in low or low == '-' or ('delete' in low):
                return 'Usuwa zaznaczony element lub wpis. Operacja zmienia projekt; w razie pomyłki użyj Cofnij.'
            if 'duplikuj' in low or 'duplicate' in low:
                return 'Tworzy kopię zaznaczonego elementu. Po duplikacji przesuń kopię, żeby nie leżała dokładnie na oryginale.'
            if 'kopiuj' in low or 'copy' in low:
                return 'Kopiuje ustawienia lub elementy. Sprawdź kierunek kopiowania, szczególnie front/back.'
            if 'wklej' in low or 'paste' in low:
                return 'Wkleja wcześniej skopiowane dane/elementy do aktualnego kontekstu.'
            if 'wyczyść' in low or 'wyczysc' in low or 'clear' in low:
                return 'Czyści wskazane pola, log albo listę. Sprawdź zakres czyszczenia przed kliknięciem.'
            if 'reset' in low or 'domyśl' in low or 'domysl' in low:
                return 'Przywraca wartości domyślne dla danego zakresu. Może nadpisać ręczne ustawienia.'
            if 'cofnij' in low or 'undo' in low:
                return 'Cofa ostatnią zmianę parametrów lub elementów, jeśli jest dostępna w historii.'
            if 'ponów' in low or 'ponow' in low or 'redo' in low:
                return 'Ponawia ostatnio cofniętą zmianę, jeśli historia ponawiania jest dostępna.'
            if low == 'all' or low == 'wszystkie':
                return 'Pokazuje wszystkie elementy/ściany w danym kontekście. W filtrach oznacza brak ograniczenia do jednej ściany.'
            if low == 'auto':
                return 'Tryb automatyczny. Program sam dobiera widok albo ustawienie zależnie od aktualnego kontekstu; nie zmienia geometrii sam z siebie.'
            if 'pokaż' in low or 'pokaz' in low or 'show' in low:
                return 'Pokazuje wskazany element, widok, log albo pomoc. Zwykle zmienia tylko widoczność/podgląd.'
            if 'ukryj' in low or 'hide' in low:
                return 'Ukrywa wskazany element albo panel w interfejsie/podglądzie. Zwykle nie usuwa danych z projektu.'
            if 'odśwież' in low or 'odswiez' in low or 'refresh' in low:
                return 'Odświeża podgląd/listę/dane bez ręcznej zmiany geometrii. Użyj po zmianach, gdy widok się nie zaktualizował.'
            if 'dopasuj' in low or 'fit' in low:
                return 'Dopasowuje widok do okna lub elementu. To zmienia tylko sposób oglądania, nie model.'
            if 'zoom' in low or (low in ['+', '-'] and widget is not None):
                return 'Zmienia powiększenie widoku. Nie wpływa na wymiary STL.'
            if 'scad' in low and ('zapisz' in low or 'generuj' in low or 'export' in low or ('eksport' in low)):
                return 'Generuje lub zapisuje plik SCAD. To kod dla OpenSCAD, jeszcze nie gotowy STL.'
            if 'stl' in low:
                return 'Generuje STL przez OpenSCAD. Wymaga poprawnej ścieżki do OpenSCAD.exe i może potrwać przy dużych modelach.'
            if 'png' in low:
                return 'Generuje lub otwiera render PNG. To obraz podglądowy, nie model do druku.'
            if 'html' in low or 'galeria' in low:
                return 'Tworzy albo otwiera galerię HTML z podglądami PNG. Nie zmienia modelu.'
            if 'zip' in low:
                return 'Tworzy paczkę ZIP z wynikami/projektem. Przydatne do archiwizacji albo przenoszenia.'
            if 'eksport' in low or 'export' in low or 'generuj' in low:
                return 'Uruchamia eksport/generowanie plików. Sprawdź tryb eksportu, folder wyjściowy i OpenSCAD przed startem.'
            if 'log' in low:
                return 'Pokazuje lub czyści log programu. Log pomaga ustalić, co program zrobił i gdzie wystąpił problem.'
            if 'diag' in low or 'test' in low:
                return 'Uruchamia diagnostykę/test konfiguracji. Pomaga znaleźć problem bez ręcznego przeglądania plików.'
            if 'pomoc' in low or 'help' in low:
                return 'Otwiera pomoc lub opis funkcji. Nie zmienia projektu.'
            try:
                cls = str(widget.winfo_class() or '').lower() if widget is not None else ''
            except Exception:
                cls = ''
            if 'check' in cls:
                return 'Przełącznik opcji. Włącza albo wyłącza daną funkcję; niektóre przełączniki wpływają na geometrię modelu.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return ''

    def widget_is_inside_attr(self, widget, attr_name):
        """FIX242G: sprawdza, czy kontrolka jest wewnątrz wskazanej części UI, np. tab_export."""
        try:
            root = getattr(self, attr_name, None)
            if root is None or widget is None:
                return False
            cur = widget
            while cur is not None:
                if cur == root:
                    return True
                try:
                    cur = cur.master
                except Exception:
                    return False
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def widget_is_tab_button(self, widget):
        """FIX242I: rozpoznaje przyciski zakładek — na nich nie pokazujemy dymków."""
        try:
            txt = ''
            try:
                txt = str(widget.cget('text') or '').strip().lower()
            except Exception:
                txt = ''
            tab_names = {'obudowa', 'pokrywka', 'lcd', 'panele', 'otwory', 'napisy', 'słupki', 'slupki', 'pcb', 'eksport', 'szablony', 'pomoc', 'ustawienia', 'diagnostyka', 'preview', 'podgląd', 'podglad'}
            if txt in tab_names:
                return True
            cur = widget
            while cur is not None:
                try:
                    if cur == getattr(self, 'tab_button_bar', None):
                        return True
                    cur = cur.master
                except Exception:
                    break
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False

    def get_generic_widget_tooltip(self, widget):
        """Delegat uniwersalnych podpowiedzi do modułu caselab_ui."""
        from caselab_runtime.ui_bridge import ui_symbol as _runtime_ui_symbol
        get_generic_widget_tooltip = _runtime_ui_symbol("caselab_ui.tooltips", "get_generic_widget_tooltip")
        return get_generic_widget_tooltip(self, widget)

    def attach_global_desktop_help(self):
        """FIX242D: dopina pomoc do przycisków, checkboxów, comboboxów i list bez ręcznej przebudowy UI."""
        try:
            visited = set()

            def walk(widget):
                try:
                    if widget in visited:
                        return
                    visited.add(widget)
                    cls = ''
                    try:
                        cls = str(widget.winfo_class() or '')
                    except Exception:
                        cls = ''
                    should_tip = any((name in cls for name in ['Button', 'Checkbutton', 'Combobox', 'Treeview', 'Scale']))
                    if should_tip and (not self.widget_is_tab_button(widget)):
                        tip = self.get_generic_widget_tooltip(widget)
                        if tip:
                            self.attach_field_tooltip(widget, tip)
                    for child in widget.winfo_children():
                        walk(child)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            walk(self)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def attach_tooltip_to_widget_attr(self, attr_name, key, label=''):
        """FIX241D: podpina tooltip do widgetu tworzonego ręcznie."""
        try:
            widget = getattr(self, attr_name, None)
            # R9.12: tylko widżety Tk (wcześniej trafiały tu StringVar i Path).
            if widget is not None and callable(getattr(widget, "bind", None)) and hasattr(widget, "winfo_exists"):
                self.attach_field_tooltip(widget, self.get_field_tooltip_text(key, label or key))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_wall_for_smart_hint(self, kind):
        """FIX243A: odczyt aktualnej ściany dla inteligentnych podpowiedzi X/Y/Z."""
        try:
            if kind == 'hole' and hasattr(self, 'hole_wall'):
                return self.normalize_text_wall_name(self.hole_wall.get() or 'front')
            if kind == 'text' and hasattr(self, 'text_wall'):
                return self.normalize_text_wall_name(self.text_wall.get() or 'lid')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 'front' if kind == 'hole' else 'lid'

    def get_smart_xyz_tooltip(self, kind, axis):
        """FIX243A: dynamiczny opis X/Y/Z zależny od ściany i typu elementu."""
        try:
            kind = str(kind or '').strip().lower()
            axis = str(axis or '').strip().lower()
            wall = self.get_wall_for_smart_hint(kind)
            element = 'otworu' if kind == 'hole' else 'napisu'
            prefix = 'Otwór' if kind == 'hole' else 'Napis'
            wall_names = {'front': 'FRONT / przednia ściana', 'back': 'BACK / tylna ściana', 'left': 'LEFT / lewa ściana', 'right': 'RIGHT / prawa ściana', 'bottom': 'BOTTOM / spód body', 'lid': 'LID / zewnętrzna strona pokrywki', 'lid_inside': 'LID_INSIDE / wewnętrzna strona pokrywki', 'panel_front': 'PANEL_FRONT / przedni panel wsuwany', 'panel_back': 'PANEL_BACK / tylny panel wsuwany'}
            wall_label = wall_names.get(wall, wall)
            if wall in ['front', 'front_inside', 'back', 'back_inside', 'panel_front', 'panel_back']:
                if axis == 'x':
                    return f'{prefix} na {wall_label}: X przesuwa {element} lewo/prawo po szerokości ściany. X=0 oznacza środek ściany.'
                if axis == 'y':
                    return f'{prefix} na {wall_label}: Y jest wartością techniczną dla tej ściany. Zwykle zostaw 0; położenie na ścianie ustawiaj przez X i Z.'
                if axis == 'z':
                    return f'{prefix} na {wall_label}: Z to wysokość od dna obudowy. Z=0 przy dnie, połowa wysokości daje środek ściany.'
            if wall in ['panel_front', 'panel_back']:
                if axis == 'x':
                    return f'{prefix} na {wall_label}: X przesuwa {element} lewo/prawo względem środka obudowy/panelu. X=0 to oś środka.'
                if axis == 'y':
                    return f'{prefix} na {wall_label}: Y jest techniczne dla panelu. Zwykle zostaw 0; panel używa osi X i Z.'
                if axis == 'z':
                    return f'{prefix} na {wall_label}: Z ustawia wysokość na panelu. Domyślnie program wstawia środek panelu.'
            if wall in ['left', 'right']:
                if axis == 'x':
                    return f'{prefix} na {wall_label}: X jest techniczne dla bocznej ściany. Zwykle zostaw 0; położenie ustawiaj przez Y i Z.'
                if axis == 'y':
                    return f'{prefix} na {wall_label}: Y przesuwa {element} przód/tył po długości bocznej ściany. Y=0 oznacza środek długości.'
                if axis == 'z':
                    return f'{prefix} na {wall_label}: Z to wysokość od dna obudowy. Połowa wysokości daje środek ściany.'
            if wall in ['bottom', 'bottom_inside', 'lid', 'lid_inside']:
                if axis == 'x':
                    return f'{prefix} na {wall_label}: X przesuwa {element} lewo/prawo na płaszczyźnie. X=0 oznacza środek.'
                if axis == 'y':
                    return f'{prefix} na {wall_label}: Y przesuwa {element} przód/tył na płaszczyźnie. Y=0 oznacza środek.'
                if axis == 'z':
                    return f'{prefix} na {wall_label}: Z nie ustawia pozycji na tej płaszczyźnie. Zwykle zostaw 0; używaj X i Y.'
            if axis == 'x':
                return f'{prefix}: X przesuwa element w osi poziomej zależnie od wybranej ściany.'
            if axis == 'y':
                return f'{prefix}: Y przesuwa element w osi głębokości/długości zależnie od wybranej ściany.'
            if axis == 'z':
                return f'{prefix}: Z zwykle oznacza wysokość od dna, chyba że wybrana płaszczyzna używa tylko X/Y.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 'Pole pozycji elementu. Znaczenie zależy od wybranej ściany.'

    def get_current_hole_type_for_hint(self):
        """FIX243B: aktualny typ otworu dla dynamicznych podpowiedzi W/H/R."""
        try:
            value = str(self.hole_type.get() or 'rect').strip().lower()
        except Exception:
            value = 'rect'
        aliases = {'prostokąt': 'rect', 'prostokat': 'rect', 'rectangle': 'rect', 'rect': 'rect', 'rounded': 'rounded', 'zaokrąglony': 'rounded', 'zaokraglony': 'rounded', 'koło': 'circle', 'kolo': 'circle', 'circle': 'circle', 'oval': 'oval', 'owal': 'oval', 'slot': 'slot', 'fasolka': 'slot'}
        return aliases.get(value, value)

    def get_current_feature_mode_for_hint(self):
        """FIX243B: aktualny tryb geometrii otworu."""
        try:
            raw = str(self.hole_feature_mode.get() or '').strip().lower()
        except Exception:
            raw = ''
        try:
            mode = self.feature_label_to_mode(raw)
            if mode:
                return str(mode).strip().lower()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if 'wgł' in raw or 'wgl' in raw or 'recess' in raw:
            return 'recess'
        if 'wyp' in raw or 'raised' in raw:
            return 'raised'
        return 'cut'

    def get_current_text_mode_for_hint(self):
        """FIX243B: aktualny tryb napisu."""
        try:
            raw = str(self.text_mode.get() or '').strip().lower()
        except Exception:
            raw = ''
        try:
            mode = self.text_mode_to_code(raw)
            if mode:
                return str(mode).strip().lower()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if 'wkl' in raw or 'wklęs' in raw or 'grawer' in raw or ('engr' in raw):
            return 'engraved'
        if 'wyc' in raw or 'cut' in raw:
            return 'cut'
        return 'raised'

    def get_smart_hole_size_tooltip(self, field):
        """FIX243B: dynamiczny opis rozmiarów otworu zależny od typu kształtu."""
        try:
            field = str(field or '').strip().lower()
            hole_type = self.get_current_hole_type_for_hint()
            wall = self.get_wall_for_smart_hint('hole')
            wall_label = {'front': 'front/back/panel: W jest poziomo po ścianie, H/Z jest wysokością kształtu', 'back': 'front/back/panel: W jest poziomo po ścianie, H/Z jest wysokością kształtu', 'panel_front': 'panel: W jest szerokością otworu na panelu, H wysokością otworu', 'panel_back': 'panel: W jest szerokością otworu na panelu, H wysokością otworu', 'left': 'bok: W zwykle idzie w osi długości ściany, H w osi wysokości kształtu', 'right': 'bok: W zwykle idzie w osi długości ściany, H w osi wysokości kształtu', 'bottom': 'spód/lid: W i H są wymiarami na płaskiej powierzchni X/Y', 'lid': 'spód/lid: W i H są wymiarami na płaskiej powierzchni X/Y', 'lid_inside': 'spód/lid inside: W i H są wymiarami na płaskiej powierzchni X/Y'}.get(wall, 'wymiary odnoszą się do aktualnej powierzchni')
            if field == 'w':
                if hole_type == 'circle':
                    return 'W dla typu KOŁO oznacza średnicę otworu. Pole H jest wtedy pomocnicze i zwykle powinno być takie samo.'
                if hole_type == 'oval':
                    return f'W dla OWALU oznacza szerokość owalu. {wall_label}.'
                if hole_type == 'slot':
                    return f'W dla SLOT/FASOLKA oznacza długość fasolki. H ustawia jej grubość/średnicę końców. {wall_label}.'
                if hole_type == 'rounded':
                    return f'W dla prostokąta zaokrąglonego oznacza szerokość. Promień narożnika nie powinien przekraczać połowy mniejszego wymiaru. {wall_label}.'
                return f'W oznacza szerokość otworu. {wall_label}.'
            if field == 'h':
                if hole_type == 'circle':
                    return 'H dla typu KOŁO jest pomocnicze. Koło bierze średnicę z pola W; najbezpieczniej zostawić H takie samo jak W.'
                if hole_type == 'oval':
                    return f'H dla OWALU oznacza wysokość/grubość owalu. {wall_label}.'
                if hole_type == 'slot':
                    return f'H dla SLOT/FASOLKA oznacza szerokość fasolki i średnicę zaokrąglonych końców. {wall_label}.'
                return f'H oznacza wysokość albo drugi wymiar otworu. {wall_label}.'
            if field == 'radius':
                if hole_type == 'rounded':
                    return 'Promień narożnika dla prostokąta zaokrąglonego. Ustaw nie większy niż połowa mniejszego wymiaru W/H.'
                if hole_type in ['circle', 'oval', 'slot']:
                    return 'Promień narożnika ma małe znaczenie dla koła/owalu/fasolki, bo kształt sam jest zaokrąglony.'
                return 'Promień narożnika działa głównie dla typu zaokrąglonego. Dla zwykłego prostokąta może być pomijany.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 'Wymiar otworu. Znaczenie zależy od typu otworu i wybranej ściany.'

    def get_smart_hole_mode_tooltip(self, field):
        """FIX243B: dynamiczny opis trybu otworu i pola głębokości/wysokości."""
        try:
            field = str(field or '').strip().lower()
            mode = self.get_current_feature_mode_for_hint()
            if field == 'feature_mode':
                return 'Tryb elementu: otwór = wycina na wylot; wgłębienie = robi kieszeń/recess o podanej głębokości; wypukłe = dodaje wystający element o podanej wysokości.'
            if field == 'feature_depth':
                if mode == 'cut':
                    return 'Dla trybu OTWÓR NA WYLOT to pole jest pomocnicze. Wycięcie przechodzi przez ścianę.'
                if mode == 'recess':
                    return 'Dla trybu WGŁĘBIENIE to jest głębokość kieszeni/recess. Nie dawaj większej niż grubość ścianki/panelu.'
                if mode == 'raised':
                    return 'Dla trybu WYPUKŁE to jest wysokość wystającego elementu ponad powierzchnię.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 'Parametr trybu geometrii otworu/wgłębienia/wypukłości.'

    def get_smart_text_shape_tooltip(self, field):
        """FIX243B: dynamiczny opis rozmiaru, głębokości i trybu napisu."""
        try:
            field = str(field or '').strip().lower()
            mode = self.get_current_text_mode_for_hint()
            wall = self.get_wall_for_smart_hint('text')
            wall_label = {'front': 'na ścianie front', 'back': 'na ścianie back', 'left': 'na lewej ścianie', 'right': 'na prawej ścianie', 'bottom': 'na spodzie', 'lid': 'na zewnętrznej stronie pokrywki', 'lid_inside': 'wewnątrz pokrywki', 'panel_front': 'na przednim panelu', 'panel_back': 'na tylnym panelu'}.get(wall, 'na wybranej powierzchni')
            if field == 'text_mode':
                return 'Tryb napisu: wypukły = litery wystają ponad powierzchnię; wklęsły/grawerowany = litery wchodzą w materiał; wycinany = tekst wycina materiał na wylot.'
            if field == 'text_size':
                return f'Rozmiar fontu w mm {wall_label}. Zwiększenie powiększa cały napis w STL i na podglądzie.'
            if field == 'text_depth':
                if mode == 'raised':
                    return f'Głębokość dla trybu WYPUKŁY oznacza wysokość liter ponad powierzchnię {wall_label}.'
                if mode == 'engraved':
                    return f'Głębokość dla trybu WKLĘSŁY/GRAWER oznacza, jak głęboko litery wchodzą w materiał {wall_label}.'
                if mode == 'cut':
                    return f'Dla trybu WYCINANY tekst przechodzi przez materiał; głębokość jest pomocnicza lub używana technicznie.'
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return 'Parametr napisu. Znaczenie zależy od trybu napisu i wybranej powierzchni.'

    def refresh_smart_shape_tooltips(self):
        """FIX243B: nazwa pomocnicza; dymki są liczone przy pokazaniu."""
        return

    def refresh_smart_xyz_tooltips(self):
        """FIX243A: czytelna nazwa pomocnicza — same dymki są dynamiczne."""
        return

    def attach_manual_field_tooltips(self):
        """FIX241D: uzupełnia dymki dla pól, które nie przechodzą przez _add_entry."""
        manual = {'hole_name': ('hole_name', 'Nazwa'), 'hole_wall': ('hole_wall', 'Ściana'), 'hole_type': ('hole_type', 'Typ'), 'hole_feature_mode': ('hole_feature_mode', 'Tryb elementu'), 'hole_feature_depth': ('hole_feature_depth', 'Głębokość / wysokość'), 'hole_x': ('hole_x', 'X lewo/prawo'), 'hole_y': ('hole_y', 'Y przód/tył'), 'hole_z': ('hole_z', 'Z wysokość od dna'), 'hole_w': ('hole_w', 'Szerokość / średnica'), 'hole_h': ('hole_h', 'Wysokość / długość'), 'hole_radius': ('hole_radius', 'Promień narożnika'), 'circle_mode': ('circle_mode', 'Koło'), 'circle_value': ('circle_value', 'Wartość koła'), 'compound_screw_spacing': ('compound_screw_spacing', 'Rozstaw śrub'), 'compound_screw_d': ('compound_screw_d', 'Średnica śrub'), 'hole_preset_combo': ('hole_preset', 'Preset otworu'), 'holes_surface_filter_combo': ('holes_surface_filter', 'Filtr otworów'), 'text_content': ('text_content', 'Treść'), 'text_wall': ('text_wall', 'Ściana'), 'text_mode': ('text_mode', 'Tryb'), 'text_x': ('text_x', 'X'), 'text_y': ('text_y', 'Y'), 'text_z': ('text_z', 'Z'), 'text_size': ('text_size', 'Rozmiar'), 'text_depth': ('text_depth', 'Grubość / głębokość'), 'text_rotate': ('text_rotate', 'Obrót'), 'text_font': ('text_font', 'Font'), 'text_align': ('text_align', 'Wyrównanie'), 'text_locked_check': ('text_locked', 'Lock pozycji'), 'text_preset_combo': ('text_preset', 'Preset tekstu'), 'texts_surface_filter_combo': ('texts_surface_filter', 'Filtr napisów'), 'active_surface_context_combo': ('active_surface_context', 'Aktywna ściana'), 'active_surface_from_selection_button': ('active_surface_from_selection', 'Z elem.'), 'active_surface_from_projection_button': ('active_surface_from_projection', 'Z rzutu'), 'project_audit_button': ('project_audit', 'Audyt'), 'fix_recess_walls_button': ('panel_recess_depth', 'Napraw wpust'), 'fix_panel_size_button': ('lid_rim_h', 'Napraw panel: wybierz dopasowanie panelu albo powiększenie obudowy'), 'active_surface_from_preview_button': ('active_surface_from_preview', 'Z podgl.'), 'front_panel_x': ('front_panel_x', 'Panel front X'), 'front_panel_z': ('front_panel_z', 'Panel front Z'), 'front_panel_w': ('front_panel_w', 'Panel front W'), 'front_panel_h': ('front_panel_h', 'Panel front H'), 'back_panel_x': ('back_panel_x', 'Panel back X'), 'back_panel_z': ('back_panel_z', 'Panel back Z'), 'back_panel_w': ('back_panel_w', 'Panel back W'), 'back_panel_h': ('back_panel_h', 'Panel back H'), 'front_slide_pocket_x': ('front_slide_pocket_x', 'Kieszeń front X'), 'front_slide_pocket_z': ('front_slide_pocket_z', 'Z kieszeni front'), 'front_slide_pocket_w': ('front_slide_pocket_w', 'Kieszeń front W'), 'front_slide_pocket_h': ('front_slide_pocket_h', 'Kieszeń front H'), 'back_slide_pocket_x': ('back_slide_pocket_x', 'Kieszeń back X'), 'back_slide_pocket_z': ('back_slide_pocket_z', 'Z kieszeni back'), 'back_slide_pocket_w': ('back_slide_pocket_w', 'Kieszeń back W'), 'back_slide_pocket_h': ('back_slide_pocket_h', 'Kieszeń back H'), 'post_h': ('post_h', 'Wysokość słupka'), 'post_d': ('post_d', 'Średnica słupka'), 'post_hole_d': ('post_hole_d', 'Otwór słupka'), 'post_offset': ('post_offset', 'Offset słupków'), 'screw_hole_d': ('screw_hole_d', 'Otwór śruby'), 'screw_head_d': ('screw_head_d', 'Łeb śruby'), 'pcb_board_x': ('pcb_board_x', 'PCB X'), 'pcb_board_y': ('pcb_board_y', 'PCB Y'), 'pcb_board_w': ('pcb_board_w', 'PCB W'), 'pcb_board_h': ('pcb_board_h', 'PCB H'), 'pcb_board_z': ('pcb_board_z', 'PCB Z'), 'pcb_board_th': ('pcb_board_th', 'PCB laminat'), 'pcb_components_bottom_h': ('pcb_components_bottom_h', 'Elementy pod PCB'), 'pcb_components_top_h': ('pcb_components_top_h', 'Elementy nad PCB'), 'lid_th': ('lid_th', 'Grubość LID'), 'lid_gap': ('lid_gap', 'Luz LID'), 'lid_rim_h': ('lid_rim_h', 'Rant LID H'), 'lid_rim_wall': ('lid_rim_wall', 'Rant LID ścianka'), 'lid_display_x': ('lid_display_x', 'Display X'), 'lid_display_y': ('lid_display_y', 'Display Y'), 'lid_display_w': ('lid_display_w', 'Display W'), 'lid_display_h': ('lid_display_h', 'Display H'), 'lid_display_frame_wall': ('lid_display_frame_wall', 'Ramka display'), 'lid_display_clearance': ('lid_display_clearance', 'Luz display'), 'internal_dividers_x': ('internal_dividers_x', 'Przegrody X'), 'internal_dividers_y': ('internal_dividers_y', 'Przegrody Y'), 'internal_divider_th': ('internal_divider_th', 'Grubość przegrody'), 'internal_divider_h': ('internal_divider_h', 'Wysokość przegrody'), 'internal_divider_floor': ('internal_divider_floor', 'Start przegrody'), 'internal_divider_margin': ('internal_divider_margin', 'Margines przegrody'), 'corner_style': ('corner_style', 'Styl narożników'), 'corner_r': ('corner_r', 'Promień narożników'), 'clearance': ('clearance', 'Luz drukarski'), 'preview_grid_step': ('preview_grid_step', 'Krok siatki'), 'top_snap_step_combo': ('preview_snap_step', 'Krok snap'), 'export_file_name': ('export_file_name', 'Nazwa eksportu'), 'export_mode': ('export_mode', 'Tryb eksportu'), 'output_dir_entry': ('output_dir', 'Folder wyjściowy'), 'openscad_path': ('openscad_path', 'OpenSCAD.exe'), 'openscad_img_w': ('openscad_img_w', 'PNG szerokość'), 'openscad_img_h': ('openscad_img_h', 'PNG wysokość'), 'openscad_camera_distance': ('openscad_camera_distance', 'Kamera PNG'), 'png_preview_mode': ('png_preview_mode', 'Tryb PNG'), 'png_preview_quality': ('png_preview_quality', 'Jakość PNG'), 'export_diagnostics': ('export_diagnostics', 'Diagnostyka eksportu'), 'recent_project_combo': ('recent_project_combo', 'Ostatnie projekty'), 'usb_x': ('usb_x', 'USB X'), 'usb_y': ('usb_y', 'USB Y'), 'usb_z': ('usb_z', 'USB Z'), 'usb_w': ('usb_w', 'USB W'), 'usb_h': ('usb_h', 'USB H'), 'sma_d': ('sma_d', 'SMA średnica'), 'antenna_d': ('antenna_d', 'Antena średnica'), 'vent_w': ('vent_w', 'Wentylacja W'), 'vent_h': ('vent_h', 'Wentylacja H'), 'battery_w': ('battery_w', 'Bateria W'), 'battery_h': ('battery_h', 'Bateria H'), 'battery_d': ('battery_d', 'Bateria D'), 'case_w': ('case_w', 'Szerokość obudowy'), 'case_l': ('case_l', 'Długość obudowy'), 'case_h': ('case_h', 'Wysokość body'), 'wall_front': ('wall_front', 'Ściana front'), 'wall_back': ('wall_back', 'Ściana back'), 'wall_left': ('wall_left', 'Ściana left'), 'wall_right': ('wall_right', 'Ściana right'), 'bottom': ('bottom', 'Dno'), 'material': ('material', 'Materiał'), 'nozzle': ('nozzle', 'Dysza'), 'layer_h': ('layer_h', 'Warstwa')}
        for attr, (key, label) in manual.items():
            self.attach_tooltip_to_widget_attr(attr, key, label)
        smart_xyz = {'hole_x': lambda: self.get_smart_xyz_tooltip('hole', 'x'), 'hole_y': lambda: self.get_smart_xyz_tooltip('hole', 'y'), 'hole_z': lambda: self.get_smart_xyz_tooltip('hole', 'z'), 'hole_w': lambda: self.get_smart_hole_size_tooltip('w'), 'hole_h': lambda: self.get_smart_hole_size_tooltip('h'), 'hole_radius': lambda: self.get_smart_hole_size_tooltip('radius'), 'hole_feature_mode': lambda: self.get_smart_hole_mode_tooltip('feature_mode'), 'hole_feature_depth': lambda: self.get_smart_hole_mode_tooltip('feature_depth'), 'text_x': lambda: self.get_smart_xyz_tooltip('text', 'x'), 'text_y': lambda: self.get_smart_xyz_tooltip('text', 'y'), 'text_z': lambda: self.get_smart_xyz_tooltip('text', 'z'), 'text_mode': lambda: self.get_smart_text_shape_tooltip('text_mode'), 'text_size': lambda: self.get_smart_text_shape_tooltip('text_size'), 'text_depth': lambda: self.get_smart_text_shape_tooltip('text_depth')}
        for attr, callback in smart_xyz.items():
            try:
                widget = getattr(self, attr, None)
                if widget is not None:
                    # FIX278W1740X: aktualizuj dostawcę dynamicznej treści bez
                    # ponownego podpinania Enter/Leave/Button-1.
                    self.attach_field_tooltip(widget, callback)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if hasattr(self, 'hole_wall'):
                self.hole_wall.bind('<<ComboboxSelected>>', lambda _e: self.refresh_smart_xyz_tooltips(), add='+')
            if hasattr(self, 'text_wall'):
                self.text_wall.bind('<<ComboboxSelected>>', lambda _e: self.refresh_smart_xyz_tooltips(), add='+')
            if hasattr(self, 'hole_type'):
                self.hole_type.bind('<<ComboboxSelected>>', lambda _e: self.refresh_smart_shape_tooltips(), add='+')
            if hasattr(self, 'hole_feature_mode'):
                self.hole_feature_mode.bind('<<ComboboxSelected>>', lambda _e: self.refresh_smart_shape_tooltips(), add='+')
            if hasattr(self, 'text_mode'):
                self.text_mode.bind('<<ComboboxSelected>>', lambda _e: self.refresh_smart_shape_tooltips(), add='+')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def close_active_field_tooltip(self):
        """FIX249I: zamyka aktywny dymek i zeruje jego uchwyt globalny."""
        try:
            closer = getattr(self, '_active_field_tooltip', None)
            if callable(closer):
                closer()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self._active_field_tooltip = None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def close_all_field_tooltips(self):
        """FIX249I: zamyka wszystkie dymki i kasuje opóźnione pokazanie.

            To jest mocniejsze niż close_active_field_tooltip(), bo tooltip mógł mieć już
            zaplanowane self.after(...), ale jeszcze nie być aktywnym oknem. Dzięki temu
            dymek nie wyskakuje po przewinięciu, kliknięciu, zmianie zakładki albo
            zwinięciu paska.
            """
        try:
            closers = list(getattr(self, '_field_tooltip_closers', []) or [])
            for closer in closers:
                try:
                    if callable(closer):
                        closer()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self._active_field_tooltip = None
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def bind_global_tooltip_autoclose_events(self):
        """FIX249J: globalne chowanie dymków bez zabijania ich przy pokazaniu.

            FIX249I gasił dymki także na <Configure>. Utworzenie okna tooltipa samo
            generuje Configure, więc dymek potrafił zniknąć natychmiast i zostawał
            tylko kursor znaku zapytania. Teraz kliknięcie w kontrolkę z tooltipem
            obsługuje sama kontrolka, a globalne gaszenie działa dla przewijania,
            klawiatury, kliknięcia poza kontrolką i zmiany zakładki.
            """

        def _hide(event=None):
            try:
                w = getattr(event, 'widget', None)
                if w is not None and bool(getattr(w, '_caselab_tooltip_attached', False)):
                    return
                self.close_all_field_tooltips()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            for seq in ('<ButtonPress-1>', '<ButtonPress-2>', '<ButtonPress-3>', '<MouseWheel>', '<Button-4>', '<Button-5>', '<KeyPress>'):
                self.bind_all(seq, _hide, add='+')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.bind('<<NotebookTabChanged>>', lambda _e=None: self.close_all_field_tooltips(), add='+')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def attach_field_tooltip(self, widget, text):
        """Podłącza jeden zestaw zdarzeń tooltipa i pozwala aktualizować jego treść.

        FIX278W1740X: dynamiczne podpowiedzi otworów/napisów były wcześniej
        instalowane ponownie po podmianie zwykłego tekstu na funkcję. Powstawały
        dwa callbacki Enter/Leave/Click na tej samej kontrolce. Teraz ponowne
        wywołanie aktualizuje wyłącznie źródło treści w istniejącym stanie.
        """
        if widget is None or not text:
            return
        try:
            existing_state = getattr(widget, '_caselab_tooltip_state', None)
            if isinstance(existing_state, dict):
                existing_state['text'] = text
                return
            if getattr(widget, '_caselab_tooltip_attached', False):
                return
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        state = {'after': None, 'tip': None, 'sticky': False, 'text': text}
        try:
            setattr(widget, '_caselab_tooltip_state', state)
            setattr(widget, '_caselab_tooltip_attached', True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def destroy_tip():
            try:
                if state.get('after'):
                    self.after_cancel(state['after'])
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            state['after'] = None
            tip = state.get('tip')
            if tip is not None:
                try:
                    tip.destroy()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            state['tip'] = None
        try:
            self._field_tooltip_closers.append(destroy_tip)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def show_tip(sticky=False):
            try:
                try:
                    active = getattr(self, '_active_field_tooltip', None)
                    if callable(active) and active is not destroy_tip:
                        active()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                destroy_tip()
                state['sticky'] = bool(sticky)
                tip = tk.Toplevel(widget)
                tip.wm_overrideredirect(True)
                tip.wm_geometry('+0+0')
                try:
                    tip.withdraw()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                box = tk.Frame(tip, bg='#fff7cc', bd=1, relief='solid', padx=8, pady=6)
                box.pack(fill='both', expand=True)
                tooltip_source = state.get('text', '')
                try:
                    tip_text = tooltip_source() if callable(tooltip_source) else tooltip_source
                except Exception:
                    tip_text = tooltip_source
                tk.Label(box, text=tip_text, bg='#fff7cc', fg='#202020', justify='left', anchor='w', wraplength=340, font=('Segoe UI', 9)).pack(fill='both', expand=True)
                try:
                    tip.update_idletasks()
                    sw = int(widget.winfo_screenwidth())
                    sh = int(widget.winfo_screenheight())
                    tw = int(tip.winfo_reqwidth())
                    th = int(tip.winfo_reqheight())
                    wx = int(widget.winfo_rootx())
                    wy = int(widget.winfo_rooty())
                    ww = int(widget.winfo_width())
                    wh = int(widget.winfo_height())
                    x = wx + min(18, max(0, ww // 2))
                    y = wy + wh + 8
                    margin = 12
                    if y + th + margin > sh:
                        y = wy - th - 8
                    if x + tw + margin > sw:
                        x = sw - tw - margin
                    if x < margin:
                        x = margin
                    if y < margin:
                        y = margin
                    tip.wm_geometry(f'+{x}+{y}')
                    try:
                        tip.deiconify()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                    try:
                        tip.lift()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                except Exception:
                    x = widget.winfo_rootx() + 8
                    y = widget.winfo_rooty() + widget.winfo_height() + 8
                    tip.wm_geometry(f'+{x}+{y}')
                    try:
                        tip.deiconify()
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                state['tip'] = tip
                self._active_field_tooltip = destroy_tip
                if sticky:
                    state['after'] = self.after(4500, lambda: (state.update({'sticky': False}), destroy_tip()))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def on_enter(_event=None):
            try:
                try:
                    active = getattr(self, '_active_field_tooltip', None)
                    if callable(active) and active is not destroy_tip:
                        active()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                try:
                    if state.get('after'):
                        self.after_cancel(state['after'])
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                state['after'] = self.after(450, lambda: show_tip(False))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def on_leave(_event=None):
            if state.get('sticky'):
                return
            destroy_tip()
            try:
                if getattr(self, '_active_field_tooltip', None) is destroy_tip:
                    self._active_field_tooltip = None
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        def on_click(_event=None):
            try:
                active = getattr(self, '_active_field_tooltip', None)
                if callable(active) and active is not destroy_tip:
                    active()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            show_tip(True)
        try:
            widget.bind('<Enter>', on_enter, add='+')
            widget.bind('<Leave>', on_leave, add='+')
            widget.bind('<Button-1>', on_click, add='+')
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def get_export_button_tooltip(self, text):
        """FIX242B: podpowiedzi dla przycisków w zakładce Eksport."""
        key = str(text or '').strip().lower()
        tips = {'gen. scad': 'Generuje plik .scad z aktualnych parametrów projektu. To pierwszy krok przed OpenSCAD/STL.', 'otwórz scad': 'Otwiera wygenerowany plik SCAD w OpenSCAD, jeśli ścieżka do programu jest ustawiona.', 'gen. stl': 'Generuje STL bezpośrednio z OpenSCAD dla aktualnego trybu eksportu.', 'komplet stl': 'Generuje osobne STL dla aktywnych części: body, lid oraz panele FRONT/BACK, jeśli są włączone.', 'png preview': 'Generuje pojedynczy obraz PNG poglądowy z OpenSCAD.', '6 widoków': 'Generuje komplet 6 obrazów PNG z różnych widoków modelu.', 'paczka': 'Tworzy podstawową paczkę plików do druku / przekazania dalej.', '1 png': 'Tworzy/uruchamia BAT dla pojedynczego renderu PNG w OpenSCAD.', 'stl': 'Tworzy/uruchamia BAT dla eksportu STL w OpenSCAD albo otwiera log STL, zależnie od sekcji.', 'status': 'Odświeża diagnostykę eksportu: pliki, ścieżki, logi i stan OpenSCAD.', 'wybierz': 'Wybiera katalog wyjściowy dla plików SCAD/STL/PNG.', 'katalog': 'Otwiera aktualny katalog wyjściowy.', 'output': 'Otwiera folder output programu.', 'openscad': 'Wskaż plik OpenSCAD.exe ręcznie.', 'exe': 'Wskaż bezpośrednio wykonywalny plik OpenSCAD.exe.', 'portable': 'Spróbuj wykryć przenośną instalację OpenSCAD obok programu.', 'auto': 'Spróbuj automatycznie odnaleźć OpenSCAD w typowych lokalizacjach.', 'pobierz': 'Otwiera stronę pobierania OpenSCAD.', 'zapisz': 'Zapisuje ustawienia programu albo projekt — zależnie od sekcji.', 'zapisz ustawienia png': 'Zapisuje szerokość, wysokość i odległość kamery dla renderów PNG.', 'odśwież': 'Odświeża listę, diagnostykę albo podgląd w tej sekcji.', 'kopiuj': 'Kopiuje raport diagnostyczny do schowka.', 'sprawdź png': 'Sprawdza, czy komplet PNG 6 widoków wygląda na poprawnie wygenerowany.', 'kopiuj png': 'Kopiuje wynik sprawdzenia PNG do schowka.', 'png': 'Otwiera log generowania PNG.', 'bat': 'Otwiera log startu BAT.', 'log bat': 'Otwiera pełny log renderowania OpenSCAD/BAT.', 'pokaż log': 'Pokazuje albo ukrywa dolny panel logu programu.', 'bat 1 png': 'Tworzy plik BAT dla pojedynczego renderu PNG.', 'bat 6 png': 'Tworzy plik BAT dla kompletu 6 widoków PNG.', 'bat stl': 'Tworzy plik BAT dla eksportu STL.', 'html': 'Tworzy stronę HTML z podglądem wygenerowanych PNG.', 'otwórz html': 'Otwiera ostatnio wygenerowaną galerię HTML.', 'otwórz stl': 'Otwiera najnowszy wygenerowany plik STL.', 'pokaż stl': 'Pokazuje najnowszy plik STL w folderze.', 'otwórz png': 'Otwiera wybrany lub najnowszy obraz PNG.', 'wyczyść': 'Czyści wygenerowane pliki eksportu/output.', 'poprzedni': 'Pokazuje poprzedni PNG z galerii.', 'następny': 'Pokazuje następny PNG z galerii.', 'ostatni': 'Wybiera najnowszy dostępny PNG.', 'folder': 'Otwiera folder wskazanego pliku/projektu.', 'galeria html': 'Tworzy galerię HTML dla wygenerowanych PNG.', 'zip galerii': 'Pakuje galerię PNG/HTML do pliku ZIP.', '-': 'Zmniejsza zoom podglądu PNG.', '+': 'Zwiększa zoom podglądu PNG.', '100%': 'Ustawia podgląd PNG w skali 100%.', 'dopasuj': 'Dopasowuje PNG do okna podglądu.', 'nowy': 'Tworzy nowy projekt JSON.', 'zapisz jako': 'Zapisuje projekt JSON pod nową nazwą.', 'otwórz': 'Otwiera wybrany projekt lub plik, zależnie od sekcji.', 'szablony': 'Przełącza do zakładki Szablony.', 'kopie': 'Otwiera folder kopii zapasowych projektów.', 'przywróć': 'Przywraca projekt z kopii zapasowej.', 'pokaż': 'Pokazuje wybrany plik w folderze.', 'diag.': 'Pokazuje diagnostykę aktualnego projektu.', 'test projektu': 'Uruchamia pełny test regresji: audyt, SCAD wszystkich aktywnych części oraz kontrolę STL, jeśli OpenSCAD jest dostępny.'}
        return tips.get(key, 'Akcja eksportu/projektu. Kliknij, aby wykonać operację z tej sekcji.')

