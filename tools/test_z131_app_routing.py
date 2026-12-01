"""Regresja logu Z130: rzeczywista klasa aplikacji i kontrolery, bez okna Tk."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from caselab_app.application import CaseLabApp

def run():
    # Nie uruchamiamy GUI, ale zachowujemy prawdziwe dziedziczenie i delegaty.
    app = CaseLabApp.__new__(CaseLabApp)
    app.tk = object()
    class Tree:
        selected = ()
        focused = ''
        def exists(self, iid): return str(iid) in ('0', '1')
        def selection(self): return self.selected
        def selection_set(self, items):
            self.selected = tuple(items) if isinstance(items, list) else (items,)
        def selection_remove(self, items): self.selected = ()
        def focus(self, iid=None):
            if iid is not None: self.focused = iid
            return self.focused
        def see(self, iid): pass
    app.holes_tree = Tree()
    app.holes = [{'name': 'A', '_core_id': 'A'}, {'name': 'B', '_core_id': 'B'}]
    app.editing_hole_index = None
    app.preview_selected_element = None
    app._active_hole_identity = None
    app.preview_multi_selection = []
    app._preview_arrow_capture_active = False
    app._preview_arrow_capture_selection = None
    for name in ('clear_text_selection_from_preview', 'reset_hole_preset_to_custom',
                 'refresh_hole_info_panel', 'jump_to_selected_element_settings',
                 'draw_preview', 'update_floating_preview_object_info_if_open', 'write_log'):
        setattr(app, name, lambda *args, **kwargs: None)
    app.normalize_text_wall_name = lambda wall: ''
    app.set_hole_fields = lambda hole: setattr(app, 'loaded_hole', dict(hole))
    app.after_idle = lambda callback: callback()
    # Pełna ścieżka z logu: app -> preview controller -> implementacja -> app.
    app.select_preview_element('hole', {'index': 1})
    assert app._active_hole_identity['core_id'] == 'B'
    assert app.loaded_hole['_core_id'] == 'B'
    identity = app._capture_active_hole_identity()
    app.holes.reverse()
    assert app._find_hole_index_by_identity(identity) == 0
    app._activate_hole_keyboard_target([0])
    assert app.editing_hole_index == 0
    assert app.get_active_hole_index() == 0
    app._clear_active_hole_selection_state()
    assert app.editing_hole_index is None
    assert app._active_hole_identity is None
    assert app._preview_arrow_capture_active is False
    print('PASS Z131: CaseLabApp -> kontrolery -> identity/wybor/klawiatura/czyszczenie')

if __name__ == '__main__':
    run()
