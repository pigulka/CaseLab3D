"""Z133: zmiana typu i czyszczenie nie dziedziczą starej średnicy."""
from test_z132_hole_dimensions import make_app

def run():
    app = make_app()
    app.schedule_preview_update = lambda *a, **k: None
    controller = app._get_surface_elements_editor_controller()
    app.hole_type.set('rect')
    app.on_hole_type_changed()
    assert app._circle_editor_diameter is None
    assert app.circle_value.get() == ''
    app.hole_w.set('10'); app.hole_h.set('7')
    app.hole_type.set('circle')
    app.on_hole_type_changed()
    assert app.read_hole_fields()['w'] == app.read_hole_fields()['h'] == 10
    assert app.holes[0]['w'] == 4  # Nawigacja w formularzu nie zapisuje modelu.
    app.hole_h.set('6')
    app.execute_hole_primary_action()
    assert app.holes[0]['w'] == app.holes[0]['h'] == 6
    object.__setattr__(controller, '_clear_active_hole_selection_state', lambda: None)
    app.clear_hole_fields()
    assert app._circle_editor_diameter is None
    assert app.circle_value.get() == '' and app.circle_mode.get() == 'średnica'
    app.hole_w.set('12'); app.hole_h.set('8')
    app.hole_type.set('circle')
    app.on_hole_type_changed()
    assert app.get_circle_diameter_from_ui() == 12
    print('PASS Z133: typ rect/circle, edycja po zmianie typu, czyszczenie, brak zapisu przy zmianie typu')

if __name__ == '__main__': run()
