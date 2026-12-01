"""Regresja Z132: zapis wymiarów przez rzeczywiste delegaty aplikacji."""
import sys
import copy
from types import SimpleNamespace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from caselab_app.application import CaseLabApp

class Field:
    def __init__(self, value=''): self.value = str(value)
    def get(self): return self.value
    def set(self, value): self.value = str(value)
    def delete(self, *args): self.value = ''
    def insert(self, index, value): self.value = str(value)

def make_app(shape='circle'):
    app = CaseLabApp.__new__(CaseLabApp)
    app.tk = object()
    for name in ('hole_name', 'hole_wall', 'hole_type', 'hole_feature_mode',
                 'hole_feature_depth', 'hole_panel_side', 'hole_radius',
                 'hole_x', 'hole_y', 'hole_z', 'hole_w', 'hole_h',
                 'circle_mode', 'circle_value'):
        setattr(app, name, Field())
    hole = dict(name='A', wall='back', type=shape, feature_mode='cut',
                feature_depth=1, panel_feature_side='outside', radius=0,
                x=20, y=0, z=15, w=4, h=4, enabled=True, _core_id='A')
    app.holes = [hole, dict(hole, name='B', _core_id='B')]
    app.editing_hole_index = 0
    app.get_active_hole_index = lambda: 0
    app._project_edit_is_locked = lambda: False
    app.clamp_hole_position = lambda h: h
    app.update_group_after_hole_field_edit = lambda *args: 0
    for name in ('warn_surface_context_mismatch', 'warn_projection_context_mismatch',
                 'refresh_holes_tree', 'select_hole_index', '_activate_hole_keyboard_target',
                 'update_hole_editor_context', 'reset_hole_preset_to_custom',
                 'draw_preview', 'write_log', 'log_hole_operation_details',
                 'warn_operation_can_be_undone'):
        setattr(app, name, lambda *args, **kwargs: None)
    # R9.10C: od R9.8C update_selected_hole domyka więzy przez ProjectController.
    app.project_controller = SimpleNamespace(normalize_after_geometry_mutation=lambda *a, **k: {})
    app.snapshots = []
    app.push_undo_state = lambda label: app.snapshots.append(copy.deepcopy(app.holes))
    app.set_hole_fields(hole)
    # Kontroler ma własne metody mixinów: izolujemy tylko UI/limity położenia.
    controller = app._get_surface_elements_editor_controller()
    for name in ('get_active_hole_index', 'clamp_hole_position',
                 'refresh_holes_tree', 'select_hole_index',
                 'update_hole_editor_context', 'reset_hole_preset_to_custom'):
        object.__setattr__(controller, name, getattr(app, name))
    return app

def run():
    for edits in ({'hole_w': '6'}, {'hole_h': '6'},
                  {'hole_w': '6', 'hole_h': '6'}, {'circle_value': '6'},
                  {'circle_mode': 'promień', 'circle_value': '3'},
                  {'hole_w': '6,0', 'hole_h': '6,0'}):
        app = make_app()
        for field, value in edits.items(): getattr(app, field).set(value)
        # Wielokrotny odczyt podglądu nie może skonsumować oczekującej edycji.
        for _ in range(2): assert app.read_hole_fields()['w'] == 6
        app.execute_hole_primary_action()
        assert app.holes[0]['w'] == app.holes[0]['h'] == 6, edits
        assert float(app.hole_w.get()) == float(app.hole_h.get()) == 6
        assert float(app.circle_value.get()) == 6
        assert app.holes[0]['_core_id'] == 'A'
        assert app.holes[1]['w'] == 4
        assert len(app.snapshots) == 1 and app.snapshots[0][0]['w'] == 4
        # Druga edycja po zapisie ma nową bazę porównania.
        app.hole_h.set('8')
        app.execute_hole_primary_action()
        assert app.holes[0]['w'] == app.holes[0]['h'] == 8
    app = make_app('rect')
    app.hole_w.set('6'); app.hole_h.set('9')
    app.execute_hole_primary_action()
    assert (app.holes[0]['w'], app.holes[0]['h']) == (6, 9)
    app = make_app()
    app.hole_w.set('6'); app.hole_h.set('7')
    try: app.read_hole_fields()
    except ValueError: pass
    else: raise AssertionError('Sprzeczne średnice muszą być zgłoszone')
    assert app.holes[0]['w'] == 4
    print('PASS Z132: W/H, średnica/promień, zapis, ponowna edycja, snapshot, prostokąt, konflikt')

if __name__ == '__main__': run()
