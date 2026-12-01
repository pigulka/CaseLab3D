from __future__ import annotations
import hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

def fail(msg):
    print('BLAD',msg)
    raise SystemExit(1)

def test_app_routing_z131():
    # Oddzielny proces testuje prawdziwa klase aplikacji bez atrap mixinow.
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z131_app_routing.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z132_hole_dimensions.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z133_circle_lifecycle.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z135_integrity.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z136_web_ports.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z137_web_server.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z156_display_export_contract.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z158_text_alias_merge.py')], check=True)
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/test_z160_split_display_stl.py')], check=True)
    node = shutil.which('node')
    if node:
        subprocess.run([node, str(ROOT/'tools/test_z159_text_split_parity.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z160_split_display_preview.js')], check=True)
    else:
        print('SKIP Z159/Z160 JavaScript regressions: brak Node.js.')
    node = shutil.which('node')
    if node:
        subprocess.run([node, str(ROOT/'tools/test_z134_mini3d_visibility.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z137_web.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z138_displays.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z139_display_state.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z144_display_move.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z148_drag_frame.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z149_gpu_drag.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z150_primary_tft_move.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z151_keyboard_nudge.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z152_display_direct_edit.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z153_display_lock_immediate.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z154_display_selection_sync.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z155_display_window_autofit.js')], check=True)
        subprocess.run([node, str(ROOT/'tools/test_z156_display_half_window_cut.js')], check=True)
    else:
        print('SKIP Mini3D JavaScript: brak Node.js; uruchamianie aplikacji go nie wymaga.')


def ok(msg):
    print('OK  ',msg)

def req(cond,msg):
    if not cond:
        fail(msg)
    ok(msg)

def read(rel):
    p=ROOT/rel
    req(p.is_file(),f'plik istnieje: {rel}')
    return p.read_text(encoding='utf-8',errors='replace')

def _scad_num(scad: str, name: str) -> float:
    m=re.search(rf'(?m)^\s*{re.escape(name)}\s*=\s*([-+0-9.eE]+)\s*;', scad)
    if not m:
        fail(f'brak zmiennej SCAD: {name}')
    return float(m.group(1))


def _detect_openscad():
    """Znajdź CLI OpenSCAD bez zależności od GUI CaseLab."""
    candidates=[]
    env=os.environ.get('CASELAB_OPENSCAD','').strip()
    if env:
        candidates.append(Path(env))
    for cfg_rel in ('OpenSCAD/openscad_config.json','caselab3d_config.json'):
        cfg=ROOT/cfg_rel
        if cfg.is_file():
            try:
                data=json.loads(cfg.read_text(encoding='utf-8',errors='replace'))
                raw=str(data.get('openscad_path','') or '').strip()
                if raw:
                    candidates.append(Path(raw))
            except Exception:
                pass
    candidates += [
        ROOT/'OpenSCAD'/'openscad.com',
        ROOT/'OpenSCAD'/'openscad.exe',
        ROOT/'openscad_portable'/'openscad.com',
        ROOT/'openscad_portable'/'openscad.exe',
    ]
    for name in ('openscad','openscad.com','openscad.exe'):
        found=shutil.which(name)
        if found:
            candidates.append(Path(found))
    for base_name in ('ProgramFiles','ProgramFiles(x86)'):
        base=os.environ.get(base_name,'').strip()
        if base:
            candidates += [Path(base)/'OpenSCAD'/'openscad.com',Path(base)/'OpenSCAD'/'openscad.exe']
    seen=set()
    for c in candidates:
        try:
            c=Path(c).expanduser().resolve()
        except Exception:
            c=Path(c)
        key=str(c).lower()
        if key in seen:
            continue
        seen.add(key)
        if c.is_file():
            if c.name.lower()=='openscad.exe':
                cli=c.with_name('openscad.com')
                if cli.is_file():
                    return cli
            return c
    return None


def _stl_triangles(path: Path):
    """Minimalny parser STL ASCII/binary do testu manifold bez zewnętrznych bibliotek."""
    data=path.read_bytes()
    if len(data)>=84:
        count=struct.unpack_from('<I',data,80)[0]
        if 84+count*50==len(data):
            out=[]
            off=84
            for _ in range(count):
                vals=struct.unpack_from('<12fH',data,off)
                out.append((vals[3:6],vals[6:9],vals[9:12]))
                off += 50
            return out
    verts=[]
    for raw in data.decode('utf-8',errors='replace').splitlines():
        parts=raw.strip().split()
        if len(parts)==4 and parts[0].lower()=='vertex':
            try:
                verts.append(tuple(float(v) for v in parts[1:4]))
            except ValueError:
                pass
    return [tuple(verts[i:i+3]) for i in range(0,len(verts)-2,3)]


def _mesh_edge_stats(triangles):
    """Dla zamkniętej manifold siatki każda krawędź musi należeć do 2 trójkątów."""
    counts={}
    def vkey(v):
        # OpenSCAD potrafi zapisać -0; normalizacja i 6 miejsc zachowują dokładność
        # znacznie większą niż potrzeby FDM, a usuwają różnice serializacji float.
        return tuple(0.0 if abs(float(x))<0.5e-6 else round(float(x),6) for x in v)
    for tri in triangles:
        if len(tri)!=3:
            continue
        vv=[vkey(v) for v in tri]
        for a,b in ((0,1),(1,2),(2,0)):
            edge=tuple(sorted((vv[a],vv[b])))
            counts[edge]=counts.get(edge,0)+1
    bad=[n for n in counts.values() if n!=2]
    return len(counts),len(bad),bad

def main():
    print('CaseLab3D Z160 — ONE TFT + SPLIT BODY/LID WINDOW PREVIEW — test wydania')
    from caselab_app.version import APP_VERSION
    req(APP_VERSION == 'Z160','wersja Z160')
    req((ROOT/'CaseLab3D_Z160.pyw').is_file(),'launcher Z160')

    # Z74 package integrity: wszystkie BAT-y muszą wskazywać bieżący launcher.
    for bat_name in (
        'URUCHOM_CASELAB.bat',
        'URUCHOM_CASELAB_DIAGNOSTYKA.bat',
        'BUILD_CASELAB3D_EXE.bat',
    ):
        bat = read(bat_name)
        req('CaseLab3D_Z160.pyw' in bat, f'{bat_name}: wskazuje launcher Z160')
        req('CaseLab3D_Z69.pyw' not in bat, f'{bat_name}: brak starego launchera Z69')
    req('CaseLab 3D Z160 - TEST WYDANIA' in read('TESTUJ_CASELAB.bat'),
        'TESTUJ_CASELAB.bat: etykieta Z160')
    req('build=Z160' in read('START_CASELAB_WEB.bat'),
        'START_CASELAB_WEB.bat: build Z160')

    for rel in [
        'caselab_app/resource_paths.py','caselab_app/reference_lid_compat.py','caselab_app/frozen_bootstrap.py','caselab_app/foundation.py',
        'caselab_core/tilting_display_assembly.py','caselab_geometry/scad_generation.py',
        'caselab_runtime/project_parameters.py','caselab_runtime/export_execution_parts/export_presets.py',
        'caselab_runtime/preview_selection/visibility_context.py','caselab_runtime/preview_interaction_parts/drag_snap.py','caselab_runtime/preview_interaction_parts/navigation_fields.py',
        'caselab_ui/desktop_web_viewer.py','caselab_ui/embedded_webview2.py',
        'caselab_ui/preview/lid_inside_usb_overlay.py','caselab_ui/preview/lid_inside_tft_zero_overlay.py','caselab_ui/preview/interaction_controller.py','caselab_ui/preview/lid_top_view_renderer.py',
        'caselab_ui/preview/body_top_view_renderer.py','caselab_ui/preview/single_projection_renderer.py',
        'caselab_ui/preview/section_preview_renderer.py','caselab_ui/preview/reference_layers.py',
        'tools/z115_variant_geometry_test.py','caselab_runtime/surface_elements/hole_editor.py'
    ]:
        try:
            source=(ROOT/rel).read_text(encoding='utf-8',errors='replace')
            compile(source,str(ROOT/rel),'exec')
        except Exception as e:
            fail(f'skladnia {rel}: {e}')
    ok('skladnia kluczowych modulow')

    req('reference_geometry;reference_geometry' in read('BUILD_CASELAB3D_EXE.bat'),'EXE pakuje reference_geometry')
    build_bat=read('BUILD_CASELAB3D_EXE.bat')
    req('set "EXE_NAME=CaseLab3D_Z160"' in build_bat,'EXE ma aktualna nazwe CaseLab3D_Z160')
    cfg=json.loads(read('caselab3d_config.json'))
    from caselab_runtime.app_ui_infrastructure import _impl_normalize_saved_output_dir
    req(_impl_normalize_saved_output_dir(None, cfg.get('output_dir')).resolve() == (ROOT/'output').resolve(),
        'Z120 konfiguracja semantycznie wskazuje lokalny katalog output')
    req(_impl_normalize_saved_output_dir(None, 'output').resolve() == (ROOT/'output').resolve(),
        'Z120 wzgledny output trafia obok programu, nie do caselab_runtime')

    # Z120 — komplet ustawień TFT ma własną kartę i nie pozostaje w Pokrywce.
    bootstrap_src=read('caselab_runtime/app_bootstrap_workspace.py')
    lid_ui_src=read('caselab_ui/tabs/case_lid_tabs.py')
    nav_src=read('caselab_ui/tab_navigation_bar.py')
    jump_src=read('caselab_runtime/preview_interaction_parts/navigation_fields.py')
    req('self.tab_tft = self.create_scrollable_tab(notebook, "TFT")' in bootstrap_src,
        'Z120 tworzy osobna zakladke TFT')
    req('tft_parent = getattr(self, "tab_tft", self.tab_lid)' in lid_ui_src,
        'Z120 ma zgodny fallback dla starszych integracji UI')
    req('self.blue_label_frame(self.tab_lid, text="TFT' not in lid_ui_src
        and 'ttk.Frame(self.tab_lid)' not in lid_ui_src,
        'Z120 kontrolki TFT nie sa juz osadzone w zakladce Pokrywka')
    # R9 Studio zastąpił płaski pasek zakładek nawigacją zadaniową. TFT nadal
    # ma własną zakładkę techniczną, ale użytkownik widzi ją jako "Wyświetlacz"
    # w kategorii Elektronika.
    req('"Elektronika": ("PCB", "TFT", "LiPo")' in nav_src
        and '"TFT": "Wyświetlacz"' in nav_src,
        'Z120/R9 Studio nawigacja pokazuje TFT jako Wyświetlacz w Elektronice')
    req('else "tab_tft"' in jump_src,
        'Z120 klikniecie elementu wyswietlacza prowadzi do zakladki TFT')

    # Z120 — jedna umowa pozycji/blokady/nawigacji dla elementów TFT.
    visibility_src=read('caselab_runtime/preview_selection/visibility_context.py')
    interaction_src=read('caselab_ui/preview/interaction_controller.py')
    drag_src=read('caselab_runtime/preview_interaction_parts/drag_snap.py')
    zero_overlay_src=read('caselab_ui/preview/lid_inside_tft_zero_overlay.py')
    for target, x_key, y_key in (
        ('lid_inside_tft_zero_pocket','lid_inside_tft_zero_x','lid_inside_tft_zero_y'),
        ('lid_inside_usb_pocket','lid_inside_usb_x','lid_inside_usb_y'),
        ('lid_display_bezel','lid_display_bezel_x','lid_display_bezel_y'),
    ):
        req(target in visibility_src and x_key in visibility_src and y_key in visibility_src,
            f'Z120 kontrakt pozycji obejmuje {target}')
    req('fields = self.get_preview_display_position_fields(target)' in jump_src,
        'Z120 nawigacja klikniecia korzysta ze wspolnego kontraktu X/Y')
    req('fields = self.get_preview_display_position_fields(target)' in interaction_src,
        'Z120 strzalki korzystaja ze wspolnego kontraktu X/Y')
    delegates_src=read('caselab_app/controller_delegates.py')
    for method_name in (
        'normalize_preview_display_target',
        'get_preview_display_position_fields',
        'get_preview_display_target_label',
    ):
        req(f'def {method_name}(self, target):' in delegates_src
            and f'._get_preview_selection_edit_controller().{method_name}(target)' in delegates_src,
            f'R9.4 kontrakt CaseLabApp deleguje DISPLAY: {method_name}')
    bootstrap_src=read('caselab_runtime/app_bootstrap_workspace.py')
    preview_panel_src=read('caselab_ui/preview_panel.py')
    req('def install_physical_display_arrow_router' not in bootstrap_src
        and 'GetAsyncKeyState' not in bootstrap_src,
        'R9.4B usunieto eksperymentalny polling fizycznych strzalek D6/D7')
    req('def _restore_display_arrow_focus' not in interaction_src
        and '_caselab_physical_arrow' not in interaction_src
        and '_preview_arrow_last_delivery' not in interaction_src,
        'R9.4B kontroler ruchu nie ma starej sciezki Win32/deduplikatora')
    req('self.install_priority_arrow_key_router()' in bootstrap_src
        and 'install_mini3d_arrow_key_bridge(self)' in bootstrap_src,
        'R9.4B start instaluje router Tk i bezpieczny bridge Mini3D')
    req('R9.4B: strzałki nie mają osobnych bindów Canvasu' in preview_panel_src,
        'R9.4B Sketch nie dubluje bindów strzalek na Canvasie')
    req('R9.4C INTERACTION FREEZE' in interaction_src,
        'R9.4C wykonawca ruchu ma jawny marker zamrozonego kontraktu')
    req('R9.4C DISPLAY DELEGATE FREEZE' in delegates_src,
        'R9.4C delegaty DISPLAY maja jawny marker zamrozonego kontraktu')
    req((ROOT/'tools'/'test_r9_4c_interaction_regression_freeze.py').is_file(),
        'R9.4C test regresyjny interakcji jest w paczce')
    req((ROOT/'verification'/'R9_4C_FUTURE1_INTERACTION_BASE.caselab.json').is_file(),
        'R9.4C projekt Future1 do regresji jest w paczce')
    # R9.7A — manualnie zaakceptowany wyglad R9.6N jest zamrozony jako RC baseline.
    req((ROOT/'tools'/'test_r9_7a_release_candidate_ui_freeze.py').is_file(),
        'R9.7A test zamrozenia UI jest w paczce')
    req((ROOT/'verification'/'R9_7A_UI_FREEZE_MANIFEST.json').is_file(),
        'R9.7A manifest zamrozonego UI jest w paczce')
    req('target == "lid_inside_tft_zero_pocket"' in drag_src
        and 'lid_inside_tft_zero_outer_w' in drag_src and 'lid_inside_tft_zero_outer_h' in drag_src,
        'Z120 clamp kieszeni 0 stopni uzywa jej rzeczywistego obrysu')
    req('target == "lid_display_bezel"' in drag_src
        and 'lid_display_bezel_outer_w' in drag_src and 'lid_display_bezel_outer_h' in drag_src,
        'Z120 clamp bezel uzywa obrysu zewnetrznego')
    req('"locked": locked' in zero_overlay_src and 'lid_inside_tft_zero_pocket' in zero_overlay_src,
        'Z120 hitbox kieszeni 0 stopni respektuje trwala blokade')
    variant_src=read('tools/z115_variant_geometry_test.py')
    req('C:\\Users\\' not in variant_src,
        'Z120 test wariantow nie zawiera prywatnej sciezki użytkownika')
    req('TEST3_Z115_VARIANT_BASE.caselab.json' in variant_src
        and (ROOT/'verification'/'TEST3_Z115_VARIANT_BASE.caselab.json').is_file(),
        'Z120 test wariantow ma projekt kontrolny w paczce')
    req('_default_openscad()' in variant_src and 'shutil.which("openscad")' in variant_src,
        'Z120 test wariantow automatycznie wykrywa OpenSCAD')
    req('BUILD_WEB' in build_bat and 'rmdir /S /Q "!BUILD_WEB!\\runtime"' in build_bat,
        'Z120 build EXE usuwa runtime Mini3D z kopii web przed pakowaniem')

    # Z120 — pojedyncze kliknięcie wiersza listy otworów prowadzi do rzutu 2D
    # odpowiadającego powierzchni i ustawia ten sam otwór jako zaznaczenie CAD.
    hole_editor_src=read('caselab_runtime/surface_elements/hole_editor.py')
    req('def focus_hole_from_list_in_2d(self, index):' in hole_editor_src,
        'Z120 ma wspolna akcje lista otworow -> rzut 2D')
    req('self.preview_selected_element = {"kind": "hole", "data": {"index": index}}' in hole_editor_src
        and 'self.apply_text_surface_preview_mode(wall)' in hole_editor_src,
        'Z120 klik listy ustawia zaznaczenie CAD i projekcje powierzchni')
    req('self.focus_hole_from_list_in_2d(index)' in hole_editor_src,
        'Z120 TreeviewSelect wywoluje nawigacje do 2D')

    from caselab_runtime.surface_elements.hole_editor import HoleEditorMixin
    from caselab_runtime.surface_elements.hole_presets import HolePresetOperationsMixin
    class _Z120Canvas:
        def __init__(self): self.focused=False
        def focus_set(self): self.focused=True
    class _Z120HoleListProbe(HoleEditorMixin):
        def __init__(self):
            self.holes=[
                {'name':'front','wall':'front'},
                {'name':'lid-in','wall':'lid_inside'},
                {'name':'pb','wall':'panel_back'},
            ]
            self.preview_canvas=_Z120Canvas()
            self.preview_multi_selection=[{'kind':'hole','data':{'index':2}}]
            self.projection=None
        def normalize_text_wall_name(self, wall): return str(wall)
        def clear_preview_multi_selection(self): self.preview_multi_selection=[]
        def apply_text_surface_preview_mode(self, wall): self.projection=wall
        def write_log(self, _msg): pass
        def after_idle(self, fn): fn()
    _z118=_Z120HoleListProbe()
    req(_z118.focus_hole_from_list_in_2d(1) is True
        and _z118.projection == 'lid_inside'
        and _z118.preview_selected_element == {'kind':'hole','data':{'index':1}}
        and _z118.preview_multi_selection == []
        and _z118.preview_canvas.focused,
        'Z120 funkcjonalnie wybiera otwor LID INSIDE i przechodzi do jego rzutu 2D')
    req(_z118.focus_hole_from_list_in_2d(2) is True and _z118.projection == 'panel_back',
        'Z120 funkcjonalnie obsluguje pseudo-panel BACK')

    # Z120 — samo kliknięcie wiersza musi być operacją read-only. W Z119
    # on_hole_selected() clampował Z i zapisywał skorygowany otwór do modelu
    # bez Undo/Aktualizuj. Test celowo podstawia clamp zmieniający dane i
    # sprawdza, że zaznaczenie go w ogóle nie wywołuje.
    req('fixed_hole = self.clamp_hole_position(self.holes[index])' not in hole_editor_src,
        'Z120 TreeviewSelect nie clampuje i nie mutuje modelu otworu')
    class _Z120Tree:
        def selection(self): return ('0',)
    class _Z120ReadOnlyProbe(HoleEditorMixin):
        def __init__(self):
            self.holes=[{'name':'legacy-outside','wall':'back','z':999.0,'x':1.0,'y':0.0}]
            self.holes_tree=_Z120Tree()
            self.preview_canvas=_Z120Canvas()
            self.preview_multi_selection=[]
            self._suppress_hole_select=False
            self._handling_hole_selection=False
            self.editing_hole_index=None
            self.clamp_calls=0
            self.projection=None
            self.fields=None
        def guard_pending_editors_before_selection_change(self,*_a,**_k): return True
        def clamp_hole_position(self,hole):
            self.clamp_calls += 1
            changed=dict(hole); changed['z']=32.0; return changed
        def set_hole_fields(self,hole): self.fields=dict(hole)
        def update_hole_editor_context(self): pass
        def normalize_text_wall_name(self,wall): return str(wall)
        def clear_preview_multi_selection(self): self.preview_multi_selection=[]
        def apply_text_surface_preview_mode(self,wall): self.projection=wall
        def write_log(self,_msg): pass
        def after_idle(self,fn): fn()
        def reset_hole_preset_to_custom(self): pass
        def schedule_preview_update(self): pass
        def refresh_hole_info_panel(self): pass
        def update_context_highlight(self): pass
    _ro=_Z120ReadOnlyProbe()
    _ro_before=dict(_ro.holes[0])
    _ro.on_hole_selected()
    req(_ro.holes[0] == _ro_before and _ro.clamp_calls == 0
        and _ro.preview_selected_element == {'kind':'hole','data':{'index':0}}
        and _ro.projection == 'back',
        'Z120 klik listy wybiera BACK bez cichej zmiany wspolrzednych otworu')

    # Z121 — Treeview ma selectmode=extended. Aktywny wiersz musi wynikać
    # z focus(), a nie z pierwszego elementu selection(), bo Ctrl/Shift może
    # pozostawić starszy wiersz jako selection()[0].
    req('focused = str(tree.focus() or "")' in hole_editor_src
        and 'if focused and focused in selected:' in hole_editor_src,
        'Z121 wielozaznaczenie listy korzysta z aktywnego wiersza Treeview.focus')

    class _Z121MultiTree:
        def selection(self): return ('0','2')
        def focus(self): return '2'
    class _Z121MultiProbe(_Z120ReadOnlyProbe):
        def __init__(self):
            super().__init__()
            self.holes=[
                {'name':'first','wall':'front','x':0.0,'y':0.0,'z':0.0},
                {'name':'middle','wall':'left','x':0.0,'y':0.0,'z':0.0},
                {'name':'active','wall':'panel_back','x':0.0,'y':0.0,'z':0.0},
            ]
            self.holes_tree=_Z121MultiTree()
    _multi=_Z121MultiProbe()
    _multi.on_hole_selected()
    req(_multi.editing_hole_index == 2
        and _multi.preview_selected_element == {'kind':'hole','data':{'index':2}}
        and _multi.projection == 'panel_back',
        'Z121 Ctrl/Shift otwiera ostatnio aktywny wiersz, nie pierwszy stary wybor')

    # Z121 — selection_set() emituje <<TreeviewSelect>> dopiero po powrocie
    # do pętli Tk. Blokada musi pozostać aktywna do after_idle.
    req('token = int(getattr(self, "_hole_select_release_token", 0) or 0) + 1' in hole_editor_src
        and 'self.after_idle(release_selection_guard)' in hole_editor_src,
        'Z121 programowe zaznaczenie otworu trzyma guard do after_idle')
    class _Z121ProgramTree:
        def __init__(self): self.sel=(); self.focused=''; self.seen=''
        def exists(self,iid): return iid in ('0','1')
        def selection_set(self,iid): self.sel=(iid,)
        def focus(self,iid=None):
            if iid is not None: self.focused=iid
            return self.focused
        def see(self,iid): self.seen=iid
    class _Z121GuardProbe(HoleEditorMixin):
        def __init__(self):
            self.holes_tree=_Z121ProgramTree()
            self._suppress_hole_select=False
            self.idle=[]
        def after_idle(self,fn): self.idle.append(fn)
    _guard=_Z121GuardProbe()
    _guard.select_hole_index(1)
    req(_guard._suppress_hole_select is True
        and _guard.holes_tree.sel == ('1',)
        and _guard.holes_tree.focused == '1'
        and len(_guard.idle) == 1,
        'Z121 guard pozostaje aktywny po selection_set do kolejki idle')
    _guard.idle.pop(0)()
    req(_guard._suppress_hole_select is False,
        'Z121 guard jest zwalniany dopiero w after_idle')

    # Z123 — wszystkie ścieżki edycji muszą używać tego samego aktywnego
    # indeksu co nawigacja listy. selection()[0] nie może już występować w
    # update_selected_hole ani on_hole_wall_combobox_changed.
    req('def get_active_hole_index(self):' in hole_editor_src
        and 'index = self.get_active_hole_index()' in hole_editor_src,
        'Z123 wspolny helper aktywnego indeksu otworu jest uzywany przez edycje')
    _z122_update=hole_editor_src[hole_editor_src.index('    def update_selected_hole(self):'):hole_editor_src.index('    def cancel_hole_edit(self):')]
    _z122_wall=hole_editor_src[hole_editor_src.index('    def on_hole_wall_combobox_changed(self, event=None):'):hole_editor_src.index('    def update_selected_hole(self):')]
    req('selection()[0]' not in _z122_update and 'selected[0]' not in _z122_update
        and 'self.get_active_hole_index()' in _z122_update,
        'Z123 Aktualizuj zapisuje aktywny focus, nie pierwszy stary wybor')
    req('selection()[0]' not in _z122_wall and 'selected[0]' not in _z122_wall
        and 'self.get_active_hole_index()' in _z122_wall,
        'Z123 zmiana sciany dotyczy aktywnego focus, nie pierwszego starego wybor')
    class _Z123Tree:
        def selection(self): return ('0','2')
        def focus(self): return '2'
    class _Z123IndexProbe(HoleEditorMixin):
        def __init__(self):
            self.holes_tree=_Z123Tree()
            self.holes=[{}, {}, {}]
            self.editing_hole_index=2
    req(_Z123IndexProbe().get_active_hole_index() == 2,
        'Z123 helper selection 0,2 + focus 2 zwraca indeks 2')


    # Z124 — konsolidacja wszystkich równoległych poprawek Z123.
    selection_actions = read('caselab_runtime/preview_interaction_parts/selection_actions.py')
    req('fixed_hole = self.clamp_hole_position(self.holes[index])' not in selection_actions,
        'Z124 Canvas selection nie clampuje ani nie mutuje modelu')
    req('selected_hole = self.holes[index]' in selection_actions
        and 'self.set_hole_fields(selected_hole)' in selection_actions,
        'Z124 Canvas selection laduje dane read-only')

    param_hist_src=read('caselab_runtime/parameter_edit_history.py')
    _save_start=param_hist_src.index('def _impl_commit_active_hole_editor_before_save(self):')
    _save_end=param_hist_src.index('def _impl__get_active_hole_editor_index(self):', _save_start)
    _save_src=param_hist_src[_save_start:_save_end]
    req('index = self._get_active_hole_editor_index()' in _save_src
        and 'index = int(selected[0])' not in _save_src,
        'Z124 zapis projektu domyka formularz do aktywnego edytora')

    hole_presets_src=read('caselab_runtime/surface_elements/hole_presets.py')
    _sel_start=hole_presets_src.index('    def get_selected_hole_index(self):')
    _sel_end=hole_presets_src.find('\n    def ', _sel_start + 8)
    _sel_src=hole_presets_src[_sel_start:_sel_end]
    req('return self.get_active_hole_index()' in _sel_src
        and 'selected[0]' not in _sel_src,
        'Z124 panel informacji deleguje do wspolnego aktywnego indeksu')

    surface_ctx_src=read('caselab_runtime/surface_elements/surface_context.py')
    _ctx_start=surface_ctx_src.index('    def get_selected_element_surface_context(self):')
    _ctx_end=surface_ctx_src.find('\n    def ', _ctx_start + 8)
    _ctx_src=surface_ctx_src[_ctx_start:_ctx_end]
    _ctx_hole_src=_ctx_src[:_ctx_src.index('        try:\n            if hasattr(self, "texts_tree")')]
    req('idx = self.get_active_hole_index()' in _ctx_hole_src
        and 'sel[0]' not in _ctx_hole_src,
        'Z124 kontekst powierzchni uzywa aktywnego otworu, nie pierwszego zaznaczonego')

    req('def _clear_active_hole_selection_state(self):' in hole_editor_src
        and 'self._active_hole_identity = None' in hole_editor_src,
        'Z124 wspolne czyszczenie obejmuje stabilna tozsamosc')

    class _Z124Tree:
        def __init__(self):
            self.children=[]; self.sel=(); self.focused=''
        def get_children(self): return tuple(self.children)
        def delete(self,iid):
            iid=str(iid)
            if iid in self.children: self.children.remove(iid)
            if iid in self.sel: self.sel=tuple(x for x in self.sel if x != iid)
            if self.focused == iid: self.focused=''
        def insert(self,parent,pos,iid,values): self.children.append(str(iid))
        def exists(self,iid): return str(iid) in self.children
        def selection(self): return self.sel
        def selection_set(self,iid):
            if isinstance(iid,(list,tuple)): self.sel=tuple(str(x) for x in iid)
            else: self.sel=(str(iid),)
        def selection_remove(self,items):
            rm={str(x) for x in (items if isinstance(items,(list,tuple)) else [items])}
            self.sel=tuple(x for x in self.sel if x not in rm)
        def focus(self,iid=None):
            if iid is not None: self.focused=str(iid)
            return self.focused
        def see(self,iid): pass

    class _Z124IdentityProbe(HoleEditorMixin):
        def __init__(self):
            self.holes_tree=_Z124Tree()
            self.holes=[
                {'name':'A','wall':'front','_core_id':'A'},
                {'name':'B','wall':'front','_core_id':'B'},
                {'name':'C','wall':'front','_core_id':'C'},
            ]
            self.editing_hole_index=1
            self.preview_selected_element={'kind':'hole','data':{'index':1}}
            self.preview_multi_selection=[]
            self._preview_arrow_capture_active=True
            self._preview_arrow_capture_selection={'kind':'hole','data':{'index':1}}
            self._active_hole_identity=None
            self._suppress_hole_select=False
            self.filter='all'
            for i in range(3): self.holes_tree.insert('', 'end', iid=str(i), values=())
            self.holes_tree.selection_set('1'); self.holes_tree.focus('1')
            self._remember_active_hole_identity(1)
        def after_idle(self,fn): fn()
        def get_current_surface_filter_value(self,name): return self.filter
        def element_matches_surface_filter(self,hole,flt):
            return flt in ('','all',None) or str(hole.get('wall','')) == str(flt)
        def refresh_hole_info_panel(self): pass
        def refresh_element_filter_counters(self): pass
        def clear_preview_multi_selection(self): self.preview_multi_selection=[]

    _z124=_Z124IdentityProbe()
    # Symulujemy reorder, przy którym stary indeks formularza nadal wynosi 1.
    _z124.holes[0],_z124.holes[1]=_z124.holes[1],_z124.holes[0]
    _z124.refresh_holes_tree()
    req(_z124.holes[0]['name']=='B'
        and _z124.editing_hole_index==0
        and _z124.preview_selected_element=={'kind':'hole','data':{'index':0}}
        and _z124.holes_tree.selection()==('0',)
        and _z124.holes_tree.focus()=='0',
        'Z124 po reorderze aktywny B jest odnaleziony po tozsamosci jako indeks 0')

    _z124.holes[0]['_ui_hidden']=True
    _z124.refresh_holes_tree()
    req(_z124.editing_hole_index is None
        and _z124._active_hole_identity is None
        and _z124.preview_selected_element is None
        and _z124._preview_arrow_capture_active is False
        and _z124._preview_arrow_capture_selection is None
        and _z124.holes_tree.selection()==()
        and _z124.holes_tree.focus()=='',
        'Z124 ukrycie aktywnego otworu czysci liste formularz Canvas i capture')

    # Stary fokus Treeview nie może wskazać przypadkowego otworu nowego projektu.
    _stale=_Z124IdentityProbe()
    old_identity=_stale._active_hole_identity
    _stale.holes=[
        {'name':'N0','wall':'front','_core_id':'N0'},
        {'name':'N1','wall':'front','_core_id':'N1'},
        {'name':'N2','wall':'front','_core_id':'N2'},
    ]
    _stale.editing_hole_index=None
    _stale._active_hole_identity=old_identity
    req(_stale._capture_active_hole_identity() is None,
        'Z124 brak aktywnego edytora ignoruje stary focus/tozsamosc po zmianie projektu')

    multi_src=read('caselab_runtime/preview_interaction_parts/multi_selection_commands.py')
    _clr_start=multi_src.index('def _impl_clear_hole_selection_from_preview(self):')
    _clr_end=multi_src.index('\ndef ', _clr_start + 5)
    _clr_src=multi_src[_clr_start:_clr_end]
    req('self._active_hole_identity = None' in _clr_src
        and '_preview_arrow_capture_selection' in _clr_src,
        'Z124 klikniecie innego typu obiektu uniewaznia identity i capture otworu')

    # Z125 — wszystkie programowe aktywacje muszą przejąć stabilną
    # tożsamość zanim refresh_holes_tree() spróbuje odtworzyć stary cel.
    class _Z125ActivationProbe(_Z124IdentityProbe, HolePresetOperationsMixin):
        def set_hole_fields(self, hole): self.loaded_hole = hole
        class _Canvas:
            def focus_set(self): pass
        preview_canvas = _Canvas()

    _z125=_Z125ActivationProbe()
    _z125.editing_hole_index=0
    _z125.preview_selected_element={'kind':'hole','data':{'index':0}}
    _z125.holes_tree.selection_set('0'); _z125.holes_tree.focus('0')
    _z125._remember_active_hole_identity(0)
    _z125._activate_hole_keyboard_target([1])
    req(_z125.editing_hole_index==1
        and _z125._active_hole_identity is not None
        and _z125._find_hole_index_by_identity(_z125._active_hole_identity)==1,
        'Z125 programowa aktywacja B przejmuje stabilna tozsamosc B')
    _z125.refresh_holes_tree()
    req(_z125.editing_hole_index==1
        and _z125.preview_selected_element=={'kind':'hole','data':{'index':1}}
        and _z125.holes_tree.focus()=='1',
        'Z125 refresh po programowej aktywacji nie wraca do poprzedniego A')

    # Fallback ochronny: nawet jeśli jakaś przyszła ścieżka wybierze inny typ
    # bez helpera clear_hole_selection_from_preview(), refresh nie może
    # wskrzesić starego otworu. Zaznaczenie nie-otworu ma pozostać nietknięte.
    _other=_Z124IdentityProbe()
    _other.preview_selected_element={'kind':'text','data':{'index':0}}
    _other.refresh_holes_tree()
    req(_other.editing_hole_index is None
        and _other._active_hole_identity is None
        and _other.preview_selected_element=={'kind':'text','data':{'index':0}}
        and _other._preview_arrow_capture_active is False,
        'Z125 refresh przy aktywnym nie-otworze uniewaznia tylko warstwe active-hole')

    _hp_src=read('caselab_runtime/surface_elements/hole_presets.py')
    _act_start=_hp_src.index('    def _activate_hole_keyboard_target(self, indices):')
    _act_end=_hp_src.index('\n    def ', _act_start + 8)
    _act_src=_hp_src[_act_start:_act_end]
    req('_remember_active_hole_identity(index)' in _act_src,
        'Z125 wspolny helper programowej aktywacji aktualizuje identity przed dalszym refreshem')

    _route_files = [
        'caselab_runtime/preview_selection/element_info.py',
        'caselab_runtime/preview_selection/alignment_tools.py',
        'caselab_runtime/preview_selection/clipboard_toolbar.py',
        'caselab_runtime/preview_selection/multi_selection.py',
        'caselab_runtime/parameter_edit_history.py',
        'caselab_ui/tabs/holes_tab.py',
        'caselab_ui/preset_library_editor.py',
    ]
    req(all('_remember_active_hole_identity' in read(path) for path in _route_files),
        'Z125 glowne sciezki programowej aktywacji sa podlaczone do stabilnej tozsamosci')

    # Z126 — scalenie obu Z125: fallback lifecycle ma rozpoznać jawną zmianę
    # editing_hole_index nawet wtedy, gdy przyszła ścieżka zapomni jawnego remember().
    _z126=_Z125ActivationProbe()
    _z126.editing_hole_index=0
    _z126.preview_selected_element={'kind':'hole','data':{'index':0}}
    _z126.holes_tree.selection_set('0'); _z126.holes_tree.focus('0')
    _z126._remember_active_hole_identity(0)
    _z126.editing_hole_index=2
    _z126.preview_selected_element={'kind':'hole','data':{'index':2}}
    _z126.refresh_holes_tree()
    req(_z126.editing_hole_index==2
        and _z126._active_hole_identity is not None
        and _z126._active_hole_identity.get('index')==2
        and _z126._find_hole_index_by_identity(_z126._active_hole_identity)==2
        and _z126.holes_tree.focus()=='2',
        'Z126 fallback lifecycle przejmuje jawny cel C bez powrotu do A')

    # Z126 — post-refresh select/helper nie mogą wskrzesić wiersza ukrytego filtrem.
    _hidden=_Z125ActivationProbe()
    _hidden.filter='front'
    _hidden.editing_hole_index=1
    _hidden.preview_selected_element={'kind':'hole','data':{'index':1}}
    _hidden._remember_active_hole_identity(1)
    _hidden.holes[1]['wall']='back'
    _hidden.refresh_holes_tree()
    req(_hidden.editing_hole_index is None and _hidden._active_hole_identity is None
        and not _hidden.holes_tree.exists('1'),
        'Z126 refresh czysci aktywny otwor po przeniesieniu poza filtr')
    req(_hidden.select_hole_index(1) is False
        and _hidden._active_hole_identity is None
        and _hidden.editing_hole_index is None,
        'Z126 select_hole_index nie odtwarza identity dla niewidocznego IID')
    req(_hidden._activate_hole_keyboard_target([1]) is None
        and _hidden._active_hole_identity is None
        and _hidden.editing_hole_index is None,
        'Z126 helper klawiatury nie reaktywuje otworu ukrytego filtrem')

    _he_src=read('caselab_runtime/surface_elements/hole_editor.py')
    req('"index": index' in _he_src,
        'Z126 identity przechowuje indeks z chwili aktywacji')
    _preset_finish=read('caselab_ui/tabs/hardware_tabs.py')
    _pf_start=_preset_finish.index('def _finish_preset_add_nonblocking')
    _pf_end=_preset_finish.index('def apply_preset_and_update_selected_hole', _pf_start)
    _pf=_preset_finish[_pf_start:_pf_end]
    req(_pf.index('_remember_active_hole_identity') < _pf.index('refresh_holes_tree()'),
        'Z126 dodawanie presetu przejmuje identity przed refreshem')


    # Z127 — scalenie drugiej linii Z126: po usunięciu aktywnego B stabilna
    # identity musi wygrać ze starym indeksem i wymusić atomowe wyczyszczenie.
    _z127_deleted=_Z124IdentityProbe()
    _z127_deleted.holes.pop(1)
    _z127_deleted.refresh_holes_tree()
    req(_z127_deleted.editing_hole_index is None
        and _z127_deleted._active_hole_identity is None
        and _z127_deleted.preview_selected_element is None
        and _z127_deleted.holes_tree.selection()==()
        and _z127_deleted.holes_tree.focus()=='',
        'Z127 usuniecie aktywnego B nie aktywuje sasiada C na dawnym indeksie')

    # Z127 — live edit ma zachować metadane modelu i reguły sztywnej grupy.
    from caselab_runtime.preview_state_refresh import _impl_live_update_preview
    class _Z127Bool:
        def get(self): return 1
    class _Z127LiveProbe(_Z124IdentityProbe):
        def _project_edit_is_locked(self): return False
        def __init__(self):
            super().__init__()
            self.live_edit_hole=_Z127Bool()
            self._preview_after_id='scheduled'
            self.holes[1].update({
                'group_id':'grp_1','group_name':'Preset G','group_role':'main',
                'preset_source_id':'preset_source_1','preset_instance_id':'inst_1',
                'locked':False,'shape_fit_active':True,
            })
            self.editing_hole_index=1
            self.preview_selected_element={'kind':'hole','data':{'index':1}}
            self._remember_active_hole_identity(1)
            self.group_update_called=False
        def read_hole_fields(self):
            return {
                'name':'B edited','wall':'front','type':'rect','feature_mode':'cut',
                'feature_depth':1.0,'panel_feature_side':'outside','radius':0.0,
                'x':12.5,'y':0.0,'z':8.0,'w':5.0,'h':3.0,'enabled':True,
            }
        def update_group_after_hole_field_edit(self,index,old_hole,new_hole):
            self.group_update_called=True
            return 0
        def draw_preview(self,*args,**kwargs): pass

    _z127_live=_Z127LiveProbe()
    _impl_live_update_preview(_z127_live)
    _live_hole=_z127_live.holes[1]
    req(_live_hole.get('_core_id')=='B'
        and _live_hole.get('group_id')=='grp_1'
        and _live_hole.get('preset_source_id')=='preset_source_1'
        and _live_hole.get('preset_instance_id')=='inst_1'
        and _live_hole.get('locked') is False
        and _live_hole.get('shape_fit_active') is True
        and _live_hole.get('x')==12.5
        and _z127_live.group_update_called,
        'Z127 live edit zachowuje identity/metadane i uruchamia logike sztywnej grupy')
    req(_z127_live.editing_hole_index==1
        and _z127_live._find_hole_index_by_identity(_z127_live._active_hole_identity)==1,
        'Z127 live edit pozostawia ten sam aktywny otwor po refreshu')

    # Z128 — kopia lustrzana musi przejść przez ten sam mechanizm zmiany
    # identity co zwykłe Duplikuj. Sprawdzamy też deepcopy i identyfikowanie
    # całej partii przed dołączeniem jej do modelu.
    _hp_src=read('caselab_runtime/surface_elements/hole_presets.py')
    _mirror_start=_hp_src.index('def mirror_selected_holes(')
    _mirror_end=_hp_src.index('def mirror_selected_holes_x(', _mirror_start)
    _mirror_src=_hp_src[_mirror_start:_mirror_end]
    req('copy.deepcopy(source) if make_copy else source' in _mirror_src,
        'Z128 kopia lustrzana używa deepcopy zamiast płytkiej kopii słownika')
    req('reidentify_copied_holes(mirrored_copies)' in _mirror_src,
        'Z128 kopia lustrzana nadaje nowe identity _core/group/preset instance')
    req(_mirror_src.index('reidentify_copied_holes(mirrored_copies)')
        < _mirror_src.index('self.holes.append(hole)',
                            _mirror_src.index('reidentify_copied_holes(mirrored_copies)')),
        'Z128 cała partia kopii jest identyfikowana przed dołączeniem do modelu')

    # Z129 — Undo/Redo odbudowuje słowniki otworów, ale aktywny element ma
    # pozostać ten sam dzięki _core_id, również po zmianie indeksu w migawce.
    from caselab_runtime.project_templates_history import _impl_restore_project_snapshot
    class _Z129UndoProbe(_Z124IdentityProbe):
        def set_hole_fields(self, hole): self.loaded_hole = dict(hole)
        def update_hole_editor_context(self): pass
        def apply_params(self, snapshot):
            self.holes=[dict(item) for item in snapshot.get('holes', [])]
            self.editing_hole_index=None
            self._active_hole_identity=None
        def draw_preview(self): pass

    _z129=_Z129UndoProbe()
    _z129_snapshot={'holes':[
        {'name':'C restored','wall':'front','_core_id':'C'},
        {'name':'A restored','wall':'front','_core_id':'A'},
        {'name':'B restored','wall':'front','_core_id':'B'},
    ]}
    req(_impl_restore_project_snapshot(_z129, _z129_snapshot) is True
        and _z129.editing_hole_index==2
        and _z129._active_hole_identity.get('core_id')=='B'
        and _z129.preview_selected_element=={'kind':'hole','data':{'index':2}}
        and _z129.holes_tree.selection()==('2',)
        and _z129.holes_tree.focus()=='2',
        'Z129 Undo/Redo odtwarza aktywny otwor po core_id mimo nowej referencji i indeksu')
    req(getattr(_z129, 'loaded_hole', {}).get('name') == 'B restored'
        and _z129._preview_arrow_capture_active
        and _z129._preview_arrow_capture_selection == {'kind':'hole','data':{'index':2}},
        'Z130 formularz i strzalki wskazuja odtworzony B zamiast starego indeksu 1')
    class _Z130Field:
        def delete(self, *args): self.value = ''
        def insert(self, pos, value): self.value = value
        def set(self, value): self.value = value
    class _Z130Form:
        def __init__(self):
            for key in ('name','wall','type','x','y','z','w','h','radius'):
                setattr(self, 'hole_'+key, _Z130Field())
        def clamp_hole_position(self, hole):
            raise AssertionError('Odczyt formularza nie moze clampowac modelu')
        def set_hole_feature_mode_from_code(self, code): pass
    _form130 = _Z130Form()
    _hole130 = {'name':'Poza limitem','type':'rect','x':999.5,'z':-3.0}
    HoleEditorMixin.set_hole_fields(_form130, _hole130)
    req(_form130.hole_x.value == '999.5' and _form130.hole_z.value == '-3.0'
        and _hole130 == {'name':'Poza limitem','type':'rect','x':999.5,'z':-3.0},
        'Z130 prawdziwy setter formularza pokazuje dane bez clamp i bez zmiany modelu')

    _z129_missing=_Z129UndoProbe()
    _z129_missing_snapshot={'holes':[
        {'name':'A restored','wall':'front','_core_id':'A'},
        {'name':'C restored','wall':'front','_core_id':'C'},
    ]}
    req(_impl_restore_project_snapshot(_z129_missing, _z129_missing_snapshot) is True
        and _z129_missing.editing_hole_index is None
        and _z129_missing._active_hole_identity is None
        and _z129_missing.preview_selected_element is None,
        'Z129 Undo/Redo czysci aktywny stan gdy otworu nie ma w migawce')

    _z129_hidden=_Z129UndoProbe()
    _z129_hidden.filter='front'
    _z129_hidden_snapshot={'holes':[
        {'name':'A restored','wall':'front','_core_id':'A'},
        {'name':'B restored','wall':'back','_core_id':'B'},
        {'name':'C restored','wall':'front','_core_id':'C'},
    ]}
    req(_impl_restore_project_snapshot(_z129_hidden, _z129_hidden_snapshot) is True
        and _z129_hidden.editing_hole_index is None
        and _z129_hidden._active_hole_identity is None
        and not _z129_hidden.holes_tree.exists('1'),
        'Z129 filtr nadal blokuje odtworzenie niewidocznego aktywnego otworu')

    # Z120 — regresje zgłoszone z Windows: pojedynczy rzut BOTTOM nie może
    # odwoływać się do zmiennej `hole` spoza pętli, a serwer web musi tolerować
    # starszą stronę kodową cp1250 nawet przy etykietach Unicode.
    single_src=read('caselab_ui/preview/single_projection_renderer.py')
    _bottom_loop_start=single_src.index('for source_index, source in enumerate(getattr(self, "holes", []))')
    _bottom_loop_end=single_src.index('for text_index, item in enumerate(getattr(self, "text_items", [])):', _bottom_loop_start)
    _bottom_loop=single_src[_bottom_loop_start:_bottom_loop_end]
    req('source.get("wallpaper_generated")' in _bottom_loop
        and 'hole.get("wallpaper_generated")' not in _bottom_loop,
        'Z120 pojedynczy rzut BOTTOM uzywa aktualnego source, nie niezdefiniowanego hole')
    from caselab_web_server import console_safe_text
    _cp1250_label=console_safe_text('CaseLab 3D Z120 → test', 'cp1250')
    try:
        _cp1250_label.encode('cp1250')
        _cp1250_ok=True
    except UnicodeEncodeError:
        _cp1250_ok=False
    req(_cp1250_ok and '→' not in _cp1250_label,
        'Z120 serwer web bezpiecznie drukuje etykiety przy Windows cp1250')

    # Z104 — izolacja stanu podczas przełączania projektów.
    from caselab_runtime.project_parameters import (
        resolve_project_entry_values, missing_tilting_display_control_defaults,
    )
    startup_defaults={
        'case_w':'80',
        'lid_inside_tft_zero_outer_w':'56.8',
        'lid_inside_usb_depth':'15.5',
    }
    sparse_project={'case_w':74.0}
    resolved=resolve_project_entry_values(
        sparse_project, startup_defaults,
        ('case_w','lid_inside_tft_zero_outer_w','lid_inside_usb_depth'),
    )
    req(resolved['case_w']==74.0,'Z104 obecny klucz projektu ma pierwszenstwo przed defaultem')
    req(resolved['lid_inside_tft_zero_outer_w']=='56.8','Z104 brakujacy LID INSIDE nie dziedziczy poprzedniego projektu')
    req(resolved['lid_inside_usb_depth']=='15.5','Z104 brakujacy USB depth bierze wartosc startowa')
    req('lid_inside_usb_depth' not in sparse_project,'Z104 resolver nie mutuje starego projektu i nie maskuje migracji')
    tilt_defaults=missing_tilting_display_control_defaults()
    req(tilt_defaults.get('tilting_display_enabled_var') is False,'Z104 brak sekcji tilting resetuje ruchomy TFT do OFF')
    req(tilt_defaults.get('tilting_display_angle_var')==35.0,'Z104 brak sekcji tilting przywraca kat bazowy 35 stopni')
    params_src=read('caselab_runtime/project_parameters.py')
    req('_project_default_entry_values' in params_src and 'resolve_project_entry_values(params' in params_src,
        'Z104 apply_params uzywa migawki domyslnych Entry')
    bootstrap_src=read('caselab_runtime/app_bootstrap_workspace.py')
    req('self._project_default_entry_values = {' in bootstrap_src,
        'Z104 bootstrap zapisuje migawke startowych Entry')
    persistence_src=read('caselab_runtime/project_persistence.py')
    req('self.schedule_desktop_web_sync(80, force=True)' in persistence_src,
        'Z104 po Otworz projekt wymusza nowa rewizje Mini3D')
    req('request_exact' not in persistence_src[persistence_src.find('self.schedule_desktop_web_sync(80, force=True)')-250:persistence_src.find('self.schedule_desktop_web_sync(80, force=True)')+250],
        'Z104 force po zmianie projektu nie uruchamia exact OpenSCAD')

    from caselab_ui.desktop_web_viewer import sync_desktop_web_viewer
    class _Z105FakeApp:
        def __init__(self):
            self._desktop_web_viewer_revision=0
            self._desktop_web_viewer_signature=None
            self._mini3d_exact_after_id=None
            self._mini3d_session_id='z105-smoke-session'
        def get_clean_project_params(self):
            return {'case_w':74.0,'case_l':92.4,'case_h':32.0,'holes':[],'texts':[]}
        def after_cancel(self,_token):
            return None
    _fake=_Z105FakeApp()
    req(sync_desktop_web_viewer(_fake,force=False) is True and _fake._desktop_web_viewer_revision==1,
        'Z104 pierwszy FAST sync publikuje rewizje 1')
    req(sync_desktop_web_viewer(_fake,force=False) is False and _fake._desktop_web_viewer_revision==1,
        'Z104 identyczny zwykly sync jest pomijany')
    req(sync_desktop_web_viewer(_fake,force=True) is True and _fake._desktop_web_viewer_revision==2,
        'Z104 wymuszony sync identycznego payloadu tworzy nowa rewizje')


    # Z105 — ręczny exact ma być pełnym złożeniem niezależnym od rzutu 2D,
    # a cache musi reagować na zmianę toolchainu i integralności STL.
    from caselab_ui import desktop_web_viewer as _dv105
    projection_case={
        '_mini3d_projection':'lid',
        'battery_lipo_enabled':True, 'battery_lipo_hatch_enabled':True,
        'lid_mode':'classic', 'lid_display_enabled':False, 'lid_display_clamp_enabled':False,
        'holes':[], 'texts':[],
    }
    scoped_groups=_dv105._group_texts_by_exact_part(projection_case,[])
    req(list(scoped_groups)==['lid'], 'Z105 kontrola: zwykly zakres exact nadal respektuje rzut LID')
    manual_case=dict(projection_case); manual_case['_mini3d_projection']='auto'
    manual_groups=_dv105._group_texts_by_exact_part(manual_case,[])
    req({'body','lid','battery_cover'}.issubset(set(manual_groups)),
        'Z105 pelne reczne zlozenie obejmuje BODY LID i klapke LiPo')
    desktop_src=read('caselab_ui/desktop_web_viewer.py')
    req('exact_data["_mini3d_projection"] = "auto"' in desktop_src and 'if manual:' in desktop_src,
        'Z105 Odśwież 3D wymusza zakres assembly niezaleznie od 2D')

    with tempfile.TemporaryDirectory() as _td105:
        td105=Path(_td105)
        fake_stl=td105/'part.stl'
        fake_stl.write_bytes(b'0'*128)
        req(_dv105._cache_entry_matches_stl({'hash':'abc','size':128},fake_stl,expected_hash='abc'),
            'Z105 cache akceptuje zgodny hash i rozmiar STL')
        req(not _dv105._cache_entry_matches_stl({'hash':'abc','size':127},fake_stl,expected_hash='abc'),
            'Z105 cache odrzuca STL o innym rozmiarze niz zapisany')
        req(not _dv105._cache_entry_matches_stl({'hash':'old','size':128},fake_stl,expected_hash='abc'),
            'Z105 cache odrzuca inny hash SCAD')
        fake_open=td105/'openscad.exe'
        fake_open.write_bytes(b'openscad-A')
        class _ToolApp:
            def __init__(self,path): self.app_config={'openscad_path':str(path)}
        tool_app=_ToolApp(fake_open)
        fp1=_dv105._openscad_cache_fingerprint(tool_app)
        time.sleep(0.002)
        fake_open.write_bytes(b'openscad-B-longer')
        fp2=_dv105._openscad_cache_fingerprint(tool_app)
        req(bool(fp1) and bool(fp2) and fp1!=fp2,
            'Z105 fingerprint cache zmienia sie po podmianie openscad.exe')
    req('stored_toolchain != current_toolchain' in desktop_src and '_toolchain' in desktop_src,
        'Z105 cache exact jest zwiazany z fingerprintem OpenSCAD')

    # Z100 — podgląd referencyjny musi odróżniać konfigurację od master switcha.
    from caselab_ui.preview.reference_layers import (
        lipo_hatch_reference_state, lipo_reference_state, pcb_reference_state,
    )
    reference_case={
        'pcb_board_enabled': False,
        'pcb_board_w': 66.0, 'pcb_board_l': 80.0, 'pcb_board_x': 0.0, 'pcb_board_y': 3.0,
        'battery_lipo_enabled': False,
        'battery_lipo_w': 35.0, 'battery_lipo_l': 50.0, 'battery_lipo_h': 6.0,
        'battery_lipo_hatch_enabled': False,
        'battery_lipo_hatch_cover_th': 1.0,
    }
    req(pcb_reference_state(reference_case)==(True,False),'Z101 PCB OFF pozostaje skonfigurowana referencja')
    req(lipo_reference_state(reference_case)==(True,False),'Z101 LiPo OFF pozostaje skonfigurowana referencja')
    req(lipo_hatch_reference_state(reference_case)==(True,False),'Z101 klapka dolna OFF pozostaje skonfigurowana referencja')
    empty_case={'case_w':74.0,'case_l':92.4}
    req(pcb_reference_state(empty_case)==(False,False),'Z101 brak PCB nie tworzy sztucznej referencji')
    req(lipo_reference_state(empty_case)==(False,False),'Z101 brak LiPo nie tworzy sztucznej referencji')
    req(lipo_hatch_reference_state(empty_case)==(False,False),'Z101 brak klapki nie tworzy sztucznej referencji')

    body_preview=read('caselab_ui/preview/body_top_view_renderer.py')
    req('pcb_configured, pcb_enabled = pcb_reference_state(params)' in body_preview,'Z101 główny 2D używa stanu referencji PCB')
    req('lipo_configured, lipo_enabled = lipo_reference_state(params)' in body_preview,'Z101 główny 2D używa stanu referencji LiPo')
    req('KLAPKA OFF / REF' in body_preview and 'OFF — REFERENCJA' in body_preview,'Z101 2D jawnie oznacza elementy OFF/REF')
    req('if pocket_enabled:' in body_preview,'Z101 aktywna kieszeń LiPo ma osiągalną gałąź rysowania')

    live_preview=read('web/live_viewer.js')
    # Z103 — ruchomy TFT: checkbox ekranu i ramki muszą działać niezależnie.
    req('const showDisplay=!ctx.vis||ctx.vis.display!==false;' in live_preview,
        'Z103 ruchomy TFT ma osobny stan widocznosci ekranu')
    req('const showFrame=!ctx.vis||ctx.vis.frames!==false;' in live_preview,
        'Z103 ruchomy TFT ma osobny stan widocznosci ramki')
    req("withGeometryCategory('tilting_tft_fast_frame'" in live_preview and "withGeometryCategory('tilting_tft_fast_display'" in live_preview,
        'Z103 ramka i TFT sa osobnymi kategoriami geometrii')
    req("if(showFrame&&angleDeg>.05)" in live_preview and "if(showFrame)this.withGeometryCategory('tilting_tft_fast_hinge'" in live_preview,
        'Z103 obrys 0 stopni i zawias naleza do Ramki')
    req("if(lidOn&&(vis.display!==false||vis.frames!==false))" in live_preview and 'lidDy,lidDz,vis' in live_preview,
        'Z103 szybki TFT startuje gdy widoczny jest TFT lub Ramka')
    req('pcbReferenceState(p)' in live_preview and 'lipoReferenceState(p)' in live_preview and 'lipoHatchReferenceState(p' in live_preview,'Z101 Mini3D rozdziela configured/enabled')
    req("this.referencePartsBadge.push('PCB OFF')" in live_preview,'Z101 Mini3D raportuje PCB OFF')
    req("this.referencePartsBadge.push('LiPo OFF')" in live_preview,'Z101 Mini3D raportuje LiPo OFF')
    req("this.referencePartsBadge.push('klapka dolna OFF')" in live_preview,'Z101 Mini3D raportuje klapkę OFF')
    req("withGeometryCategory('pcb_reference'" in live_preview and "withGeometryCategory('bottom_cover_reference'" in live_preview,'Z101 referencje 3D mają osobne obrysy')
    req('boxWire(cx,cy,cz,w,l,h,color=[.02,.06,.09],alpha=.9,layer=42,depthTest=false)' in live_preview,
        'Z101 boxWire wspiera jawny test glebi')
    req("[.05,.36,.18],.92,48,true" in live_preview and "[.42,.12,.62],.90,49,true" in live_preview,
        'Z101 PCB/LiPo OFF maja obrysy z testem glebi')
    req("[.12,.50,.28],1" in live_preview and "lipoRef?1:" in live_preview,
        'Z103 PCB/LiPo OFF sa pelnymi brylami bez artefaktow alpha')
    req("PODGLĄD OFF:" in live_preview and "REFERENCJE:" not in live_preview,
        'Z101 status nie nazywa fizycznych bryl rentgenowskimi referencjami')
    req('PODGLĄD OFF:' in live_preview,'Z101 pasek Mini3D jawnie opisuje elementy podgladowe OFF')
    desktop_html=read('web/desktop_viewer.html')
    # Z100: integralność Mini3D HTML jest testem wydania. Z99 zepsuł ten plik
    # przez zbyt szeroki replace cache-bustera, co usunęło <style> i tag skryptu.
    req(desktop_html.count('<style>')==1 and desktop_html.count('</style>')==1,
        'Z101 Mini3D ma kompletna sekcje CSS')
    viewport_tag_match=re.search(r'<script\s+src="viewport\.js\?v=[^"]+"></script>', desktop_html)
    live_tag_match=re.search(r'<script\s+src="live_viewer\.js\?v=[^"]+"></script>', desktop_html)
    live_tags=re.findall(r'<script\s+src="live_viewer\.js\?v=[^"]+"></script>', desktop_html)
    req(len(live_tags)==1 and viewport_tag_match is not None and live_tag_match is not None
        and viewport_tag_match.start() < live_tag_match.start(),
        'R7.8 Mini3D ma jeden live_viewer.js po responsywnym viewport.js')
    req('const viewer=new CaseLabLiveViewer' in desktop_html and 'const exactViewer=new CaseLabSTLViewer' in desktop_html,
        'Z101 Mini3D inicjalizuje oba renderery')
    req('<!-- zgodność testu historycznego: live_viewer.js?v=z100-preview-reference-layers"live_viewer.js' not in desktop_html,
        'Z101 brak uszkodzonego taga Z99')
    web_index=read('web/index.html')
    web_viewport_tag=re.search(r'<script\s+src="viewport\.js\?v=[^"]+"></script>', web_index)
    web_live_tag=re.search(r'<script\s+src="live_viewer\.js\?v=[^"]+"></script>', web_index)
    req(web_viewport_tag is not None and web_live_tag is not None and web_viewport_tag.start() < web_live_tag.start(),
        'R7.8 web laduje responsywny viewport przed swiezym live_viewer.js')


    # Z106 — TEST3: wnęka USB-C nie może zniknąć po utracie zgodności SAFE Z46.
    from caselab_app.reference_lid_compat import (
        safe_z46_reference_available, safe_z46_reference_compatible, safe_z46_reference_adaptable,
        procedural_usb_pocket_fallback_required, effective_lid_inside_usb_pocket_present,
    )
    test3={
        'case_w':71.0,'case_l':87.0,'case_h':31.7,'shell_split_z':15.6,
        'wall_front':2.8,'wall_back':2.8,'wall_left':2.2,'wall_right':2.2,
        'corner_r':5.0,'lid_th':2.2,'lid_mode':'tilting_tft',
        'tilting_display_enabled':True,'tilting_display_lid_integration_mode':'flush',
        'lid_display_window_w':38.0,'lid_display_window_h':32.0,
        'lid_display_pocket_w':47.0,'lid_display_pocket_h':35.0,
        'lid_inside_tft_zero_enabled':True,'lid_inside_tft_zero_outer_w':56.8,
        'lid_inside_tft_zero_outer_h':47.2,'lid_inside_tft_zero_wall':1.6,
        'lid_inside_tft_zero_depth':8.4,'lid_inside_tft_zero_floor_th':1.5,
        'lid_inside_tft_zero_top_gap':0.9,'z47_parametric_tft_pocket_enabled':False,
        'lid_inside_usb_pocket_enabled':False,'lid_inside_usb_x':-14.0,
        'lid_inside_usb_y':40.7,'lid_inside_usb_inner_w':21.0,'lid_inside_usb_inner_h':8.0,
        'lid_inside_usb_depth':15.5,'lid_inside_usb_z_from_roof':8.4,
        'lid_inside_usb_wall':1.4,'lid_inside_usb_floor_th':1.4,
    }
    req(not safe_z46_reference_available(test3),'Z107 TEST3 aktualnie nie jest zgodny z SAFE Z46')
    req(procedural_usb_pocket_fallback_required(test3),'Z107 TEST3 wymaga proceduralnego fallbacku USB-C')
    req(effective_lid_inside_usb_pocket_present(test3),'Z107 TEST3 zachowuje fizyczna wnęke USB-C')
    req(test3['lid_inside_usb_pocket_enabled'] is False,
        'Z107 stan projektu TEST3 pozostaje jawnie OFF przed generowaniem')
    params_src=read('caselab_runtime/project_parameters.py')
    req('_usb_pocket_runtime = _usb_pocket_saved' in params_src and 'fallback USB-C jest stanem EFEKTYWNYM' in params_src,
        'Z107 loader nie mutuje checkboxa projektu tylko z powodu fallbacku')
    # R6.3a: sprawdzamy zachowanie generatora, a nie historyczny literal źródła.
    scad_src=read('caselab_geometry/scad_generation.py')
    from caselab_app.foundation import generate_rectangular_scad as _z107_generate_scad
    test3_full=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json')); test3_full.update(test3)
    test3_scad=_z107_generate_scad(test3_full,'half_upper')
    req('lid_inside_usb_pocket_enabled = true' in test3_scad,
        'Z107 TEST3 half_upper ma fizyczna proceduralna wnęke mimo zapisanej flagi OFF')
    req(test3_full['lid_inside_usb_pocket_enabled'] is False and test3['lid_inside_usb_pocket_enabled'] is False,
        'Z107 generator nie mutuje slownika projektu podczas fallbacku')
    safe_again=dict(test3_full)
    safe_again.update({
        'case_w':71.0,'case_l':86.2,'case_h':30.5,'shell_split_z':18.3,
        'wall_front':2.4,'wall_back':2.4,'wall_left':2.0,'wall_right':2.0,
        'lid_inside_tft_zero_x':0.0,'lid_inside_tft_zero_y':15.0,
    })
    req(safe_z46_reference_available(safe_again) and not procedural_usb_pocket_fallback_required(safe_again),
        'Z107 powrot do podpisu SAFE Z46 automatycznie wylacza fallback proceduralny')
    safe_scad=_z107_generate_scad(safe_again,'half_upper')
    req('A50H15Z46' in safe_scad and 'import(' in safe_scad,
        'Z107 po powrocie do SAFE half_upper uzywa referencji zamiast drugiej kieszeni proceduralnej')
    req('_mini3d_usb_pocket_present' in desktop_src and 'effective_lid_inside_usb_pocket_present(data)' in desktop_src,
        'Z107 backend przekazuje efektywny stan USB-C do Mini3D')
    req('drawFastLidInsideUsbPocket' in live_preview and "withGeometryCategory('lid_inside_usb_pocket'" in live_preview,
        'Z107 szybki Mini3D buduje fizyczna wnęke USB-C')
    usb_overlay=read('caselab_ui/preview/lid_inside_usb_overlay.py')
    req('procedural_usb_pocket_fallback_required(params)' in usb_overlay and 'FALLBACK 3D' in usb_overlay,
        'Z107 2D rozpoznaje fallback niezaleznie od zapisanego checkboxa')
    lid_tab_src=read('caselab_ui/tabs/case_lid_tabs.py')
    req('USB-C: FALLBACK 3D aktywny' in lid_tab_src and 'SAFE Z46 niedostępny' in lid_tab_src,
        'Z107 UI nie opisuje proceduralnego TEST3 jako Dokladny Z46')

    # Z108 — SAFE Z46 jest mechaniczną referencją ruchomego TFT, a nie
    # neutralną pokrywą dla każdego projektu o tych samych wymiarach.
    from caselab_app.reference_lid_compat import prepare_z46_reference_for_params
    plain_same_shell=dict(safe_again)
    plain_same_shell.update({
        'tilting_display_enabled':False, 'lid_mode':'classic',
        'z47_parametric_tft_pocket_enabled':False,
        'lid_display_enabled':False,
    })
    req(safe_z46_reference_compatible(plain_same_shell),
        'Z108 kontrola: zwykly LID moze miec korpus wymiarowo zgodny z Z46')
    req(not safe_z46_reference_available(plain_same_shell),
        'Z108 zwykly LID bez ruchomego TFT nie kwalifikuje sie do SAFE Z46')
    req(not safe_z46_reference_adaptable(plain_same_shell),
        'Z108 adaptable nie przemyca SAFE Z46 do projektu bez ruchomego TFT')
    _z108_ref=ROOT/'reference_geometry/OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl'
    req(prepare_z46_reference_for_params(plain_same_shell,_z108_ref) is None,
        'Z108 helper referencji zwraca None dla zwyklej pokrywy')
    req(not effective_lid_inside_usb_pocket_present(plain_same_shell),
        'Z108 zwykly LID nie dostaje sztucznej wnęki USB-C w Mini3D')
    plain_scad=_z107_generate_scad(plain_same_shell,'half_upper')
    req('OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl' not in plain_scad,
        'Z108 exact zwyklego LID nie importuje mechanicznego STL Z46')

    # Z108 — FAST USB-C ma odpowiadać exact po edycji Y/X i pokazywać kanał.
    req('const hostBackY=L/2-wb+lidDy' in live_preview and 'hostSideX=(sideSign<0?-W/2+wl:W/2-wr)' in live_preview,
        'Z108 FAST USB-C uzywa rzeczywistych plaszczyzn host BACK/side')
    req('wireY0=frontInnerY+wall' in live_preview and 'this.boxWire(leftX,wireCy,wireCz' in live_preview,
        'Z108 FAST USB-C pokazuje fizyczny kanal przewodow w lewej sciance')
    req('drawFastLidInsideUsbPocket(p,{W,L,H,roof,wb,wl,wr,isTwoHalves,lidDy,lidDz})' in live_preview,
        'Z108 FAST przekazuje grubosci scian do modelu wnęki')
    req('_z109_toggle_parametric_tft_editor' in lid_tab_src and '_z109_usb_pocket_promoted_for_edit' in lid_tab_src,
        'Z109 wejscie do edytora zachowuje fizyczna wnęke USB-C przy zmianie źródła geometrii')
    req('effective_lid_inside_usb_pocket_present(probe)' in lid_tab_src,
        'Z109 promocja obejmuje SAFE Z46 oraz fallback TEST3, nie tylko fallback')


    # Z109 — SAFE Z46 -> edytor parametryczny nie może rozjechać FAST/exact.
    from caselab_app.reference_lid_compat import effective_lid_inside_usb_pocket_present
    safe_editor={
        'case_w':71.0,'case_l':86.2,'case_h':30.5,'shell_split_z':18.3,
        'wall_front':2.4,'wall_back':2.4,'wall_left':2.0,'wall_right':2.0,
        'corner_r':5.0,'lid_th':2.2,'lid_mode':'tilting_tft',
        'tilting_display_enabled':True,'tilting_display_lid_integration_mode':'flush',
        'lid_display_window_w':38.0,'lid_display_window_h':32.0,
        'lid_display_pocket_w':47.0,'lid_display_pocket_h':35.0,
        'lid_inside_tft_zero_enabled':True,'lid_inside_tft_zero_x':0.0,'lid_inside_tft_zero_y':15.0,
        'lid_inside_tft_zero_outer_w':56.8,'lid_inside_tft_zero_outer_h':47.2,
        'lid_inside_tft_zero_wall':1.6,'lid_inside_tft_zero_depth':8.4,
        'lid_inside_tft_zero_floor_th':1.5,'lid_inside_tft_zero_top_gap':0.9,
        'lid_inside_usb_pocket_enabled':False,'lid_inside_usb_x':-14.0,'lid_inside_usb_y':40.7,
        'lid_inside_usb_inner_w':21.0,'lid_inside_usb_inner_h':8.0,'lid_inside_usb_depth':15.5,
        'lid_inside_usb_z_from_roof':8.4,'lid_inside_usb_wall':1.4,'lid_inside_usb_floor_th':1.4,
        'z47_parametric_tft_pocket_enabled':False,
    }
    req(safe_z46_reference_available(safe_editor) and effective_lid_inside_usb_pocket_present(safe_editor),
        'Z109 przed edycja SAFE Z46 jest aktywne i niesie fizyczna wnęke USB-C')
    safe_editing=dict(safe_editor); safe_editing['z47_parametric_tft_pocket_enabled']=True
    req(not safe_z46_reference_available(safe_editing),
        'Z109 po wlaczeniu edytora SAFE Z46 nie jest raportowane jako aktywne źródło')
    req(not effective_lid_inside_usb_pocket_present(safe_editing),
        'Z109 bez promocji checkboxa edytor nie udaje wnęki, której exact nie zbuduje')
    safe_promoted=dict(safe_editing); safe_promoted['lid_inside_usb_pocket_enabled']=True
    req(effective_lid_inside_usb_pocket_present(safe_promoted),
        'Z109 promocja jawnego checkboxa zachowuje wnęke po przejsciu na proceduralny LID')
    from caselab_app.foundation import generate_rectangular_scad as _z109_generate_rectangular_scad
    _base=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json'))
    _base.update(safe_editing); _base.update({'shell_construction_mode':'2 połówki poziome','shell_two_halves':True,'shell_upper_h':12.2,'shell_upper_top_th':2.2})
    _scad_off=_z109_generate_rectangular_scad(dict(_base),'half_upper')
    req('lid_inside_usb_pocket_enabled = false' in _scad_off and 'OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl' not in _scad_off,
        'Z109 exact w edytorze bez promocji ma proceduralny LID i USB-C OFF — zgodnie z helperem')
    _base['lid_inside_usb_pocket_enabled']=True
    _scad_on=_z109_generate_rectangular_scad(dict(_base),'half_upper')
    req('lid_inside_usb_pocket_enabled = true' in _scad_on and 'OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl' not in _scad_on,
        'Z109 po promocji exact proceduralny zachowuje USB-C ON')


    # Z112 — zatwierdzony half_upper TEST3 BACK-FLUSH jest wzorcem druku 1:1.
    from caselab_app.reference_lid_compat import approved_test3_half_upper_reference_available
    _z110_test3 = {
        'case_w':71.0,'case_l':87.0,'case_h':31.7,'shell_split_z':15.6,
        'shell_upper_h':16.1,'shell_upper_top_th':2.4,
        'wall_front':2.8,'wall_back':2.8,'wall_left':2.2,'wall_right':2.2,
        'corner_r':5.0,'lid_th':2.2,'lid_mode':'tilting_tft',
        'tilting_display_enabled':True,'tilting_display_lid_integration_mode':'flush',
        'back_panel_enabled':True,'back_panel_mount':'scalony — udawany panel w ścianie',
        'back_panel_w':60.0,'back_panel_h':21.6,'back_panel_z':15.5,'back_panel_x':0.0,
        'shell_joint_enabled':True,'shell_joint_h':2.0,'shell_joint_th':1.0,'shell_joint_clearance':0.18,
        'lid_display_window_w':38.0,'lid_display_window_h':32.0,
        'lid_display_pocket_w':47.0,'lid_display_pocket_h':35.0,
        'lid_inside_tft_zero_enabled':True,'lid_inside_tft_zero_x':0.0,'lid_inside_tft_zero_y':15.0,
        'lid_inside_tft_zero_outer_w':56.8,'lid_inside_tft_zero_outer_h':47.2,
        'lid_inside_tft_zero_wall':1.6,'lid_inside_tft_zero_depth':8.4,
        'lid_inside_tft_zero_floor_th':1.5,'lid_inside_tft_zero_top_gap':0.9,
        'z47_parametric_tft_pocket_enabled':False,
        'lid_inside_usb_pocket_enabled':False,'lid_inside_usb_x':-14.0,'lid_inside_usb_y':40.7,
        'lid_inside_usb_inner_w':21.0,'lid_inside_usb_inner_h':8.0,'lid_inside_usb_depth':15.5,
        'lid_inside_usb_z_from_roof':8.4,'lid_inside_usb_wall':1.4,'lid_inside_usb_floor_th':1.4,
        'lid_inside_usb_wire_w':5.0,'lid_inside_usb_wire_h':3.0,
    }
    req(approved_test3_half_upper_reference_available(_z110_test3),
        'Z112 podpis geometrii TEST3 wybiera BACK-FLUSH half_upper')
    _z112_switches=dict(_z110_test3); _z112_switches['lid_inside_usb_pocket_enabled']=True
    req(approved_test3_half_upper_reference_available(_z112_switches),
        'Z112 nieaktywny parametr USB nie wyłącza poprawnego BACK-FLUSH half_upper')
    _z112_switch_scad=_z109_generate_rectangular_scad(dict(_z112_switches),'half_upper')
    req('TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl' in _z112_switch_scad,
        'Z112 half_upper bez edytora nadal używa poprawnej bryły przy tych samych wymiarach')
    from caselab_runtime.export_execution_parts.export_presets import ExportPresetsMixin as _Z112ExportPresets
    with tempfile.TemporaryDirectory(prefix='caselab_z112_copy_') as _z112_td:
        _z112_out=Path(_z112_td)/'half_upper.stl'
        _z112_src,_z112_label=_Z112ExportPresets._copy_exact_lid_reference_to(_z112_switches,_z112_out)
        req(_z112_src is not None and _z112_out.read_bytes()==_z112_src.read_bytes(),
            'Z112 właściwy tor eksportu half_upper kopiuje BACK-FLUSH STL bajt w bajt w trybie exact')
    # R6.3a: semantyczny test adaptera I/O używanego przez print-package zamiast
    # literalnego wyszukiwania dawnego shutil.copy2 w źródle.
    from caselab_core.io_port import ApplicationFileSystemPort
    with tempfile.TemporaryDirectory(prefix='caselab_z112_io_port_') as _z112_io_td:
        _z112_io_out=Path(_z112_io_td)/'half_upper_port_copy.stl'
        ApplicationFileSystemPort().copy_metadata(_z112_src, _z112_io_out)
        req(_z112_io_out.is_file() and _z112_io_out.read_bytes()==_z112_src.read_bytes(),
            'Z112 adapter I/O paczki kopiuje BACK-FLUSH STL 1:1')
    _approved_ref = ROOT/'reference_geometry'/'TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl'
    req(_approved_ref.is_file() and _approved_ref.stat().st_size > 200000,
        'Z112 BACK-FLUSH STL TEST3 jest spakowany w reference_geometry')
    _approved_tris = _stl_triangles(_approved_ref)
    req(len(_approved_tris) == 4652,
        'Z114 wzorzec ma dokladnie 4652 trojkaty jak dostarczony Z110')
    _approved_vertex_bytes = b''.join(
        struct.pack('<3f', *(float(x) for x in vertex))
        for triangle in _approved_tris for vertex in triangle
    )
    req(hashlib.sha256(_approved_vertex_bytes).hexdigest()
        == '8453f52a2f8384454c99a3114fe755234b1fee5fae725a703f6e338959acd448',
        'Z114 wszystkie wierzcholki sa identyczne z dostarczonym STL Z110')
    _approved_points = [v for tri in _approved_tris for v in tri]
    _approved_min = tuple(min(float(v[i]) for v in _approved_points) for i in range(3))
    _approved_max = tuple(max(float(v[i]) for v in _approved_points) for i in range(3))
    _approved_size = tuple(_approved_max[i]-_approved_min[i] for i in range(3))
    req(abs(_approved_size[0]-71.0)<0.002 and abs(_approved_size[1]-86.9997)<0.002
        and abs(_approved_size[2]-16.186)<0.002,
        'Z114 bbox wzorca jest zgodny z TEST3_Z110_half_upper_GOTOWY_DO_DRUKU')
    _approved_edges, _approved_bad, _approved_bad_values = _mesh_edge_stats(_approved_tris)
    req(_approved_edges > 6000 and _approved_bad == 0,
        'Z114 wzorzec Z110 jest jedna zamknieta siatka manifold')
    _z110_scad = _z109_generate_rectangular_scad(dict(_z110_test3),'half_upper')
    req('TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl' in _z110_scad and 'USER APPROVED TEST3' in _z110_scad,
        'Z112 produkcyjny half_upper TEST3 importuje BACK-FLUSH wzorzec 1:1')
    # Z113: poboczne pola BACK/joint/USB nie mogą już wyłączyć poprawnego LID-a.
    # W realnej sesji użytkownika właśnie taki drift powodował powrót do starej
    # geometrii z lewitującą kieszenią i schodkami od BACK.
    _z113_drift = dict(_z110_test3)
    _z113_drift['back_panel_enabled'] = False
    _z113_drift['shell_joint_enabled'] = False
    _z113_drift['lid_inside_usb_depth'] = 14.5
    req(approved_test3_half_upper_reference_available(_z113_drift),
        'Z113 poboczny drift BACK/joint/USB nie wyłącza poprawnego half_upper TEST3')
    _z113_drift_full=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json')); _z113_drift_full.update(_z113_drift)
    req('TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl' in _z109_generate_rectangular_scad(_z113_drift_full,'half_upper'),
        'Z113 po drift sesji half_upper nadal używa zatwierdzonego BACK-FLUSH STL')

    # Z114: wartości rzeczywiście zapisane przez bieżącą sesję TEST3 nie mogą
    # odrzucić fizycznie zatwierdzonego Z110 half_upper.
    _z114_session = dict(_z110_test3)
    _z114_session['lid_inside_tft_zero_outer_w'] = 59.96
    _z114_session['lid_inside_tft_zero_outer_h'] = 45.96
    _z114_session['lid_inside_tft_zero_x'] = 2.25
    _z114_session['lid_inside_usb_depth'] = 14.5
    req(approved_test3_half_upper_reference_available(_z114_session),
        'Z114 drift edytowalnej wneki 0 stopni i USB-C nie wylacza wzorca Z110')
    _z114_session_full=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json')); _z114_session_full.update(_z114_session)
    _z114_session_scad=_z109_generate_rectangular_scad(_z114_session_full,'half_upper')
    req('TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl' in _z114_session_scad and len(_z114_session_scad)<1000,
        'Z114 aktualny TEST3 generuje tylko import zatwierdzonego half_upper')

    # Dopiero zmiana obudowy albo widocznego modułu/okna TFT odblokowuje generator.
    _z114_core_changed = dict(_z110_test3)
    _z114_core_changed['lid_display_pocket_w'] = 48.0
    req(not approved_test3_half_upper_reference_available(_z114_core_changed),
        'Z114 zmiana wymiaru modulu TFT wyłącza wzorzec i wraca do generatora')
    _z114_core_full=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json')); _z114_core_full.update(_z114_core_changed)
    req('TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl' not in _z109_generate_rectangular_scad(_z114_core_full,'half_upper'),
        'Z114 zmieniony modul TFT nie używa nieaktualnego wzorca Z110')

    # Z115: przełącznik edytora jest jawnym wyborem generatora parametrycznego.
    # Nie wolno przykrywać nowych wymiarów/położeń importem stałego Z110.
    _z115_editing = dict(_z114_session)
    _z115_editing['z47_parametric_tft_pocket_enabled'] = True
    _z115_editing['lid_inside_usb_pocket_enabled'] = True
    _z115_editing['lid_inside_usb_x'] = -11.0
    _z115_editing['lid_inside_usb_y'] = 38.7
    req(not approved_test3_half_upper_reference_available(_z115_editing),
        'Z115 wlaczony edytor wyłącza staly wzorzec Z110')
    _z115_full=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json')); _z115_full.update(_z115_editing)
    _z115_scad=_z109_generate_rectangular_scad(_z115_full,'half_upper')
    req('TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl' not in _z115_scad
        and 'lid_inside_usb_x = -11.00000' in _z115_scad
        and 'lid_inside_usb_back_y = 38.70000' in _z115_scad,
        'Z115 proceduralny half_upper otrzymuje nowe położenie USB-C')
    _z115_off=dict(_z115_full); _z115_off['lid_inside_usb_pocket_enabled']=False
    req('lid_inside_usb_pocket_enabled = false' in _z109_generate_rectangular_scad(_z115_off,'half_upper'),
        'Z115 wariant bez wnęki USB-C pozostaje rzeczywiście bez wnęki')
    req('Z115: wyposażenie wnętrza LID-a' in scad_src
        and 'integrated_panel_upper_clearance_cuts();' in scad_src,
        'Z115 późne dodatki zachowują rowek BODY-LID i wycięcia pseudo-paneli')
    req((ROOT/'tools'/'z115_variant_geometry_test.py').is_file(),
        'Z115 zawiera dokładny test STL wariantów i profilu składania')

    # Z103 — osobne części drukowane muszą wejść do dokładnego Mini3D.
    desktop_src=read('caselab_ui/desktop_web_viewer.py')
    req('"display_clamp", "battery_cover"' in desktop_src,
        'Z103 kolejność exact obejmuje docisk TFT i klapkę LiPo')
    req('groups.setdefault("battery_cover", [])' in desktop_src,
        'Z103 aktywna klapka LiPo trafia do manifestu exact')
    req('groups.setdefault("display_clamp", [])' in desktop_src,
        'Z103 aktywny docisk TFT trafia do manifestu exact')
    req('mode == "battery_cover"' in desktop_src and 'mode == "display_clamp"' in desktop_src,
        'Z103 exact ma transformacje montażowe części pomocniczych')
    req('mode==="battery_cover"&&$("bottomCover").checked' in desktop_html,
        'Z103 checkbox Klapka dolna filtruje exact battery_cover')
    req('mode==="display_clamp"&&$("frames").checked' in desktop_html,
        'Z103 checkbox Ramka filtruje exact display_clamp')
    req("lipoHatchConfigured&&!exactPartSet.has('battery_cover')" in live_preview,
        'Z103 szybka klapka znika po zaladowaniu exact battery_cover')
    req("p.lid_display_clamp_enabled&&!exactPartSet.has('display_clamp')" in live_preview,
        'Z103 szybki docisk znika po zaladowaniu exact display_clamp')
    req(live_preview.count("withGeometryCategory('display_clamp_fast'")==1,
        'Z103 docisk TFT ma tylko jedna lekka bryle w widoku technicznym')
    req('if(!bodyOnly&&technicalInterior&&vis.frames!==false&&p.lid_display_clamp_enabled' not in live_preview,
        'Z103 usunieto dawna zduplikowana galaz docisku TFT')

    from caselab_ui.desktop_web_viewer import _group_texts_by_exact_part, _hybrid_overlay_transform
    aux_case={
        'case_w':74.0,'case_l':92.4,'case_h':32.0,'bottom':2.0,'lid_th':2.4,'shell_upper_top_th':2.4,
        'shell_construction_mode':'2 połówki poziome','shell_split_z':16.0,
        'battery_lipo_enabled':True,'battery_lipo_hatch_enabled':True,
        'battery_lipo_x':3.0,'battery_lipo_y':-4.0,'battery_lipo_hatch_cover_th':1.0,
        'lid_mode':'classic','lid_display_enabled':True,'lid_display_clamp_enabled':True,
        'lid_display_frame_x':2.0,'lid_display_frame_y':5.0,'lid_display_post_h':5.0,
        'lid_display_clamp_th':1.6,'lid_display_clamp_offset_z':0.3,
        'front_panel_enabled':False,'back_panel_enabled':False,'holes':[],
    }
    aux_groups=_group_texts_by_exact_part(aux_case,[])
    req('battery_cover' in aux_groups and 'display_clamp' in aux_groups,
        'Z103 dynamicznie wykrywa obie aktywne części pomocnicze')
    bt=_hybrid_overlay_transform(aux_case,'battery_cover')
    req(abs(bt['x']-3.0)<1e-9 and abs(bt['y']+4.0)<1e-9 and abs(bt['z'])<1e-9,
        'Z103 battery_cover trafia do rzeczywistego X/Y i gniazda BOTTOM')
    ct=_hybrid_overlay_transform(aux_case,'display_clamp')
    expected_clamp_z=32.0-2.4-5.0-0.3-1.6
    req(abs(ct['x']-2.0)<1e-9 and abs(ct['y']-5.0)<1e-9 and abs(ct['z']-expected_clamp_z)<1e-9,
        'Z103 display_clamp trafia pod LID na końcu słupków')

    project_params=read('caselab_runtime/project_parameters.py')
    req('self.z47_parametric_tft_pocket_enabled_var' not in project_params,'Z71 usunieto bledna nieistniejaca zmienna enabled_var')

    core=read('caselab_core/tilting_display_assembly.py')
    req('lid_inside_usb_host_back_anchor_y' in core and 'lid_inside_usb_host_side_x' in core,'USB-C ma niezalezne kotwienie')
    req('resolved_panel_w = max(float(params.get("tilting_display_panel_w"' in core,'exact TFT respektuje resolved panel W z 2D')
    req('resolved_panel_h = max(float(params.get("tilting_display_panel_h"' in core,'exact TFT respektuje resolved panel H z 2D')
    req('explicit_zero_receiver = zero_pocket_enabled or parametric_pocket' in core,'Z74 fizyczna kuweta jest niezalezna od parametric OFF')
    req('d=tilting_retainer_panel_pilot_d+0.01' in core,'Z98 boss TFT ma rozsuniete powierzchnie CSG o 0.01 mm')

    # Dynamiczny test Z69: exact SCAD nie może zmniejszyć jawnie rozwiązanego panelu.
    import sys
    sys.path.insert(0,str(ROOT))
    from caselab_core.tilting_display_assembly import make_tilting_display_print_scad
    params={
        'tilting_display_enabled': True,
        'tilting_display_source': 'TFT Z PROJEKTU',
        'tilting_display_mode': 'raised',
        'tilting_display_window_w': 38.0,
        'tilting_display_window_h': 32.0,
        'tilting_display_panel_margin': 6.0,
        'tilting_display_panel_w': 60.0,
        'tilting_display_panel_h': 52.0,
        'tilting_display_lid_integration_mode': 'flush',
        'tilting_display_mount_mode': 'project_screws',
        'tilting_display_source_module_w': 47.0,
        'tilting_display_source_module_h': 35.0,
        'tilting_display_source_module_depth': 3.0,
        'lid_display_pocket_w': 47.0,
        'lid_display_pocket_h': 35.0,
        'lid_display_pocket_depth': 3.0,
        'lid_display_window_w': 38.0,
        'lid_display_window_h': 32.0,
        'lid_display_posts_enabled': True,
        'lid_display_screw_spacing_x': 42.0,
        'lid_display_screw_spacing_y': 30.0,
        'lid_display_post_d': 4.5,
        'case_w': 74.0,
        'case_l': 92.4,
        'lid_display_x': 0.0,
        'lid_display_y': 15.0,
        'z47_parametric_tft_pocket_enabled': False,
    }
    scad=make_tilting_display_print_scad(params)
    req(_scad_num(scad,'tilting_panel_w') >= 60.0-1e-6,'exact TFT nie zmniejsza resolved panel W=60 mm')
    req(_scad_num(scad,'tilting_panel_h') >= 52.0-1e-6,'exact TFT nie zmniejsza resolved panel H=52 mm')
    req(abs(_scad_num(scad,'tilting_panel_resolved_source_w')-60.0)<1e-6,'SCAD zapisuje zrodlo resolved W=60 mm')
    req(abs(_scad_num(scad,'tilting_panel_resolved_source_h')-52.0)<1e-6,'SCAD zapisuje zrodlo resolved H=52 mm')

    # Z78: krytyczny przypadek użytkownika — generator parametryczny LID jest OFF,
    # aktywna jest KIESZEŃ POZYCJI 0° TFT, ale klapka zachowuje własny większy
    # obrys mechaniczny z Z64. Kuweta 0° jest osobnym, mniejszym odbiornikiem.
    hard=dict(params)
    hard.update({
        'z47_parametric_tft_pocket_enabled': False,
        'tilting_display_panel_w': 61.7,
        'tilting_display_panel_h': 49.7,
        'lid_inside_tft_zero_enabled': True,
        'lid_inside_tft_zero_x': 0.0,
        'lid_inside_tft_zero_y': 15.0,
        'lid_inside_tft_zero_outer_w': 56.8,
        'lid_inside_tft_zero_outer_h': 47.2,
    })
    hard_scad=make_tilting_display_print_scad(hard)
    req(abs(_scad_num(hard_scad,'tilting_center_x')-0.0)<1e-6,'Z71 HARD SYNC X=0 przy parametric OFF')
    req(abs(_scad_num(hard_scad,'tilting_center_y')-15.0)<1e-6,'Z71 HARD SYNC Y=15 przy parametric OFF')

    # Z78: fizyczna kuweta LID zachowuje jawne 56.8 x 47.2 mm i X=0, Y=15,
    # natomiast klapka pozostaje większa (ok. 61.7 x 49.7 mm) i zachodzi na kuwetę.
    req(abs(_scad_num(hard_scad,'tilting_zero_pocket_outer_w_target')-56.8)<1e-6,'Z74 fizyczna kuweta W=56.8 mm przy parametric OFF')
    req(abs(_scad_num(hard_scad,'tilting_zero_pocket_outer_h_target')-47.2)<1e-6,'Z74 fizyczna kuweta H=47.2 mm przy parametric OFF')
    req(abs(_scad_num(hard_scad,'tilting_zero_pocket_center_x')-0.0)<1e-6,'Z74 fizyczna kuweta X=0 przy parametric OFF')
    req(abs(_scad_num(hard_scad,'tilting_zero_pocket_center_y')-15.0)<1e-6,'Z74 fizyczna kuweta Y=15 przy parametric OFF')
    req(_scad_num(hard_scad,'tilting_panel_w') > _scad_num(hard_scad,'tilting_zero_pocket_outer_w_target'),'Z78 klapka jest szersza od kuwety 0 stopni')
    req(_scad_num(hard_scad,'tilting_panel_h') > _scad_num(hard_scad,'tilting_zero_pocket_outer_h_target'),'Z78 klapka jest wyzsza od kuwety 0 stopni')
    req(abs(_scad_num(hard_scad,'tilting_panel_w')-61.6)<0.25,'Z78 TEST3 klapka W wraca do mechaniki Z64 ok. 61.6 mm')
    req(abs(_scad_num(hard_scad,'tilting_panel_h')-49.6)<0.25,'Z78 TEST3 klapka H wraca do mechaniki Z64 ok. 49.6 mm')
    req(abs(_scad_num(hard_scad,'tilting_retainer_outer_w')-60.0)<0.25,'Z78 TEST3 ramka dociskowa W ok. 60.0 mm')
    req(abs(_scad_num(hard_scad,'tilting_retainer_outer_h')-48.0)<0.25,'Z78 TEST3 ramka dociskowa H ok. 48.0 mm')

    lid2d=read('caselab_ui/preview/lid_top_view_renderer.py')
    single2d=read('caselab_ui/preview/single_projection_renderer.py')
    req('_z71_zero_sync' not in lid2d,'Z78 LID 2D nie skleja klapki z kuweta 0 stopni')
    req('disp_x = float(params.get("lid_display_x", 0))' in lid2d and 'disp_y = float(params.get("lid_display_y", 0))' in lid2d,'Z78 LID 2D używa położenia klapki TFT')
    req('_z71_zero_sync' not in single2d,'Z78 rzut pojedynczy nie skleja klapki z kuweta 0 stopni')

    webview=read('caselab_ui/embedded_webview2.py')
    req('"--guest"' not in webview,'Mini3D nie uruchamia Edge w trybie Guest')
    req('mini3d_profile_v4' in webview and '--profile-directory=Default' in webview,'Mini3D ma izolowany staly profil')
    req('def _viewer_identity_ok' in webview and 'identity_lost' in webview,'watchdog kontroluje tozsamosc strony Mini3D')
    req('def _is_attached_to_host' in webview and 'host_detached' in webview,'watchdog kontroluje osadzenie HWND w host Tk')
    req('def _visual_surface_probe' in webview and 'visual_blank' in webview and 'visual_restart' in webview,'watchdog kontroluje realny obraz compositora Mini3D')
    req('VISUAL_SOFT_REPAINT_DELAY_MS = 900' in webview,'R9.3B1 pierwszy etap visual recovery jest miękkim repaintem')
    req('VISUAL_REEMBED_DELAY_MS = 2500' in webview,'Z69 re-embed ma twardy deadline 2.5 s')
    req('VISUAL_RELOAD_DELAY_MS = 7000' in webview,'Z69 reload ma twardy deadline 7 s')
    req('def _continue_visual_recovery' in webview and 'visual_probe_deferred' in webview,'Z69 recovery kontynuuje po utracie foreground')

    # Dynamiczny test state-machine bez Win32: pojedynczy blank nie może od
    # razu reparentować Chromium. Dopiero utrzymujący się problem eskaluje:
    # soft repaint -> reembed -> reload -> restart.
    from caselab_ui.embedded_webview2 import EmbeddedWebViewer
    w=EmbeddedWebViewer.__new__(EmbeddedWebViewer)
    events=[]; scheduled=[]; actions=[]
    w._visual_blank_count=0; w._visual_next_probe_at=0.0; w._visual_last_detail=''; w._visual_recovery_due_at=0.0
    w.hwnd=123
    w._record_health_event=lambda event,detail='': events.append((event,str(detail)))
    w._notify_lost=lambda message: actions.append(('notify',message))
    w._embed=lambda hwnd: actions.append(('embed',hwnd))
    w.restore=lambda: actions.append(('restore',None))
    w.resize=lambda **kw: actions.append(('resize',kw))
    w._force_repaint=lambda: actions.append(('repaint',None))
    w.reload=lambda: actions.append(('reload',None))
    w._restart_native=lambda reason,**kw: actions.append(('restart',reason)) or True
    w._schedule_health=lambda delay=None: scheduled.append(delay)
    w._visual_surface_probe=lambda: (None,'not_foreground')
    w._recover_visual_surface('white=1.000')
    req(w._visual_blank_count==1 and any(a[0]=='repaint' for a in actions) and not any(a[0]=='embed' for a in actions),'recovery etap 1 = soft repaint bez reembed')
    w._visual_recovery_due_at=0.0
    w._continue_visual_recovery()
    req(w._visual_blank_count==2 and any(a[0]=='embed' for a in actions),'recovery etap 2 = reembed mimo braku foreground')
    w._visual_recovery_due_at=0.0
    w._continue_visual_recovery()
    req(w._visual_blank_count==3 and any(a[0]=='reload' for a in actions),'recovery etap 3 = reload mimo braku foreground')
    w._visual_recovery_due_at=0.0
    w._continue_visual_recovery()
    req(any(a[0]=='restart' for a in actions),'recovery etap 4 = restart mimo braku foreground')
    req(sum(1 for e,_ in events if e=='visual_probe_deferred')>=3,'log zapisuje odroczone sondy podczas recovery')

    desktop=read('caselab_ui/desktop_web_viewer.py')
    req('_mini3d_session_id' in desktop and 'project_key' in desktop and 'hashlib.sha256(project_json.encode' in desktop,'manifest exact ma tozsamosc sesji i projektu')
    html=read('web/desktop_viewer.html')
    req('identityOk' in html and 'projectSessionId' in html and 'projectKey' in html,'viewer odrzuca obcy/stary overlay exact')

    # Z76: większa obudowa z kalibrowanym rdzeniem TFT nie może wpadać
    # w niedokalibrowany proceduralny zawias. SAFE Z46 dostaje nowe W/L
    # przez piecewise warp tylko zewnętrznych pasów; rdzeń TFT zostaje 1:1.
    from caselab_app.reference_lid_compat import (
        Z46_PROTECT_X_MIN, Z46_PROTECT_X_MAX, Z46_PROTECT_Y_MIN, Z46_PROTECT_Y_MAX,
        Z46_REFERENCE_CENTER_X, Z46_REFERENCE_CENTER_Y,
        prepare_z46_reference_for_params, safe_z46_reference_adaptable,
        safe_z46_reference_available, safe_z46_reference_compatible,
    )
    from caselab_app.foundation import generate_rectangular_scad
    z46_sig={
        'case_w':71.0,'case_l':86.2,'case_h':30.5,'shell_split_z':18.3,
        'wall_front':2.4,'wall_back':2.4,'wall_left':2.0,'wall_right':2.0,
        'corner_r':5.0,'lid_th':2.2,
    }
    req(safe_z46_reference_compatible(z46_sig),'Z76 rozpoznaje zgodny podpis SAFE Z46')
    current=dict(z46_sig)
    current.update({
        # Z89: adaptive SAFE może zmieniać tylko W/L. Przekrój Z i ściany
        # muszą pozostać identyczne z referencją Z46.
        'case_w':74.0,'case_l':92.4,
        'tilting_display_enabled':True,'z47_parametric_tft_pocket_enabled':False,
        'lid_inside_tft_zero_enabled':True,'lid_inside_tft_zero_x':0.0,
        'lid_inside_tft_zero_y':15.0,'lid_inside_tft_zero_outer_w':56.8,
        'lid_inside_tft_zero_outer_h':47.2,'lid_inside_tft_zero_wall':1.6,
        'lid_inside_tft_zero_depth':8.4,'lid_inside_tft_zero_floor_th':1.5,
        'lid_inside_tft_zero_top_gap':0.9,
        # Z79R1: adaptive SAFE wymaga także zgodnej mechaniki TFT Z46/Z64.
        'lid_display_window_w':38.0,'lid_display_window_h':32.0,
        'lid_display_pocket_w':47.0,'lid_display_pocket_h':35.0,
        'tilting_display_lid_integration_mode':'flush',
    })
    req(not safe_z46_reference_compatible(current),'Z76 74 x 92.4 nie jest surowym Z46 1:1')
    req(safe_z46_reference_adaptable(current),'Z76 74 x 92.4 kwalifikuje sie do SAFE adaptive')
    req(safe_z46_reference_available(current),'Z76 adaptive jest dostepny dla Mini3D/exportu')

    # Z89: TEST3 TM5400 ma zgodne TFT Z46, ale INNY korpus: H=31.7, split=15.6,
    # ściany F/B=2.8 i L/R=2.2. Nie wolno nakładać na niego SAFE Z46, bo warp
    # adaptuje wyłącznie XY i tworzył LID z innego modelu.
    test3_shell=dict(current)
    test3_shell.update({
        'case_w':71.0,'case_l':87.0,'case_h':31.7,'shell_split_z':15.6,
        'wall_front':2.8,'wall_back':2.8,'wall_left':2.2,'wall_right':2.2,
        'lid_th':2.2,'corner_r':5.0,
    })
    req(not safe_z46_reference_adaptable(test3_shell),'Z89 TEST3 nie używa SAFE adaptive przy innym przekroju/ścianach')
    req(not safe_z46_reference_available(test3_shell),'Z89 TEST3 przechodzi na parametryczny LID/H8')

    ref=ROOT/'reference_geometry/OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl'
    adapted=prepare_z46_reference_for_params(current,ref)
    req(adapted is not None and adapted.is_file(),'Z76 tworzy adaptowany STL SAFE')
    raw=adapted.read_bytes(); tri_n=struct.unpack_from('<I',raw,80)[0]
    xs=[]; ys=[]
    for i in range(tri_n):
        vals=struct.unpack_from('<12fH',raw,84+i*50)
        for j in (3,6,9):
            xs.append(vals[j]-Z46_REFERENCE_CENTER_X); ys.append(vals[j+1]-Z46_REFERENCE_CENTER_Y)
    req(abs((max(xs)-min(xs))-74.0)<0.002,'Z76 adaptowany LID ma bbox W=74.0')
    req(abs((max(ys)-min(ys))-92.4)<0.002,'Z76 adaptowany LID ma bbox L=92.4')

    # Chroniony rdzeń nie może zostać przeskalowany. Porównujemy wierzchołki
    # 1:1 w tym samym porządku trójkątów.
    src=ref.read_bytes(); src_n=struct.unpack_from('<I',src,80)[0]
    req(src_n==tri_n,'Z76 adaptacja zachowuje liczbe trojkatow SAFE Z46')
    max_core_err=0.0; core_count=0
    for i in range(src_n):
        a=struct.unpack_from('<12fH',src,84+i*50); b=struct.unpack_from('<12fH',raw,84+i*50)
        for j in (3,6,9):
            lx=a[j]-Z46_REFERENCE_CENTER_X; ly=a[j+1]-Z46_REFERENCE_CENTER_Y
            if Z46_PROTECT_X_MIN < lx < Z46_PROTECT_X_MAX and Z46_PROTECT_Y_MIN < ly < Z46_PROTECT_Y_MAX:
                core_count+=1
                max_core_err=max(max_core_err,abs(a[j]-b[j]),abs(a[j+1]-b[j+1]),abs(a[j+2]-b[j+2]))
    req(core_count>1000 and max_core_err<1e-7,'Z76 rdzen TFT/USB-C pozostaje 1:1')

    full_project=__import__('json').loads(read('PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json'))
    full_project.update(current)
    full_project.update({
        'shell_upper_h':16.0,'shell_upper_top_th':2.4,
        'shell_construction_mode':'2 połówki poziome','shell_two_halves':True,
        'lid_mode':'tilting_tft','tilting_display_enabled':True,
    })
    adaptive_lid=generate_rectangular_scad(dict(full_project),'half_upper')
    req('z46_adapt_' in adaptive_lid,'Z76 LID 74 x 92.4 importuje SAFE adaptive zamiast proceduralnego zawiasu')
    ref_lid=generate_rectangular_scad(dict({**full_project,**z46_sig}),'half_upper')
    req('OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl' in ref_lid,'Z76 zgodny projekt nadal używa oryginalnego SAFE Z46')

    # Zmiana kalibrowanego wymiaru rdzenia musi wyłączyć adaptive.
    custom_core=dict(current); custom_core['lid_inside_tft_zero_outer_w']=60.0
    req(not safe_z46_reference_adaptable(custom_core),'Z76 inna wnęka TFT nie jest rozciagana z SAFE')

    desktop=read('caselab_ui/desktop_web_viewer.py')
    req('safe_z46_reference_available(data)' in desktop,'Z76 Mini3D merge obsluguje original + adaptive SAFE')
    req('prepare_z46_reference_for_params(data, reference_source)' in desktop,'Z76 Mini3D scala klapke z tym samym adaptowanym LID')
    # R6.3a: zachowanie generatora/exportu adaptive SAFE jest zweryfikowane
    # powyżej przez rzeczywiście wygenerowany half_upper (`adaptive_lid`).

    ref=ROOT/'reference_geometry/OBUDOWA_Z46_USB_POCKET_RESTORED_SOCKET065.stl'
    req(hashlib.sha256(ref.read_bytes()).hexdigest()=='8438d6e3ee3cefed4297eba27bfb8d0b7a1d47c6967ed886e50a4970e4bfc9d1','SAFE Z46 bez zmian')

    # Z80: migracja musi być NIEDESKTRUKCYJNA dla danych TFT.
    from caselab_app.reference_lid_compat import (
        repair_legacy_tft_project_params,
        safe_z46_reference_available,
        safe_z46_tft_mechanics_compatible,
    )
    legacy = {
        "_app_version": "Z78",
        "tft_model_preset": "TFT 1.8 — aktywne okno 36×29",
        "tilting_display_enabled": True,
        "lid_inside_tft_zero_enabled": True,
        "lid_inside_tft_zero_outer_w": 56.8,
        "lid_inside_tft_zero_outer_h": 47.2,
        "tilting_display_panel_w": 47.2,
        "tilting_display_panel_h": 40.2,
        "tilting_display_lid_integration_mode": "classic",
        "tilting_display_lid_flush_gap": 0.45,
        "tilting_display_hinge_motion_clearance": 0.40,
        "case_w": 74.0, "case_l": 92.4,
        "lid_display_window_w": 36.0, "lid_display_window_h": 29.0,
        "lid_display_pocket_w": 44.0, "lid_display_pocket_h": 37.0,
        "tilting_display_source_module_w": 44.0,
        "tilting_display_source_module_h": 37.0,
        "z47_parametric_tft_pocket_enabled": False,
        "lid_inside_tft_zero_wall": 1.6,
        "lid_inside_tft_zero_depth": 8.4,
        "lid_inside_tft_zero_floor_th": 1.5,
        "lid_inside_tft_zero_top_gap": 0.9,
    }
    before=dict(legacy)
    repaired, repairs = repair_legacy_tft_project_params(legacy)
    req(repairs == ["legacy_h7_to_h8"], 'Z80 migruje tylko H7 -> H8 dla linii po H8')
    req(repaired.get("tilting_display_lid_integration_mode") == "flush", 'Z80 efektywny zawias H8/flush')
    protected=("tft_model_preset","lid_display_window_w","lid_display_window_h","lid_display_pocket_w","lid_display_pocket_h","tilting_display_source_module_w","tilting_display_source_module_h","tilting_display_panel_w","tilting_display_panel_h")
    req(all(repaired.get(k)==before.get(k) for k in protected), 'Z80 nie zmienia presetu ani wymiarow TFT')
    req(not safe_z46_tft_mechanics_compatible(repaired), 'Z80 TFT 1.8 nie podszywa sie pod rdzen Z46')
    req(not safe_z46_reference_available(repaired), 'Z80 TFT 1.8 nie uzywa SAFE/adaptive Z46')

    # Z81: regresja BACK pseudo-panel. Luz w głąb nie może już przecinać
    # zewnętrznego lica ściany BACK. Dla projektu użytkownika 74x92.4,
    # wall_back=2.0 pozostaje co najmniej 1.9 mm zewnętrznej skóry.
    scadgen_src=read('caselab_geometry/scad_generation.py')
    req('cut_y1 = back_inner_y + inner_face_fuse' in scadgen_src, 'Z81 BACK clearance kończy się na wewnętrznym licu')
    req('cut_y1 = case_l/2 + 0.30' not in scadgen_src, 'Z81 BACK clearance nie przecina zewnętrznej skóry')
    req('panel_top_z = back_panel_z + back_panel_h/2' in scadgen_src, 'Z81 dolna granica clearance śledzi górę pseudo-panelu')
    case_l=92.4; wall_back=2.0; inward_clear=2.5; fuse=0.06
    back_inner_y=case_l/2-wall_back
    cut_y0=back_inner_y-inward_clear; cut_y1=back_inner_y+fuse
    skin_left=case_l/2-cut_y1
    req(abs(skin_left-1.94)<1e-9 and cut_y1>cut_y0, 'Z81 projekt użytkownika zachowuje 1.94 mm skóry BACK')

    # Z83: rzeczywisty TFT 1.8 użytkownika. Cała średnica zawiasu H8 musi
    # znajdować się poniżej górnego lica LID, także gdy klapka jest cieńsza
    # od zewnętrznej średnicy ucha.
    from caselab_core.tilting_display_assembly import make_tilting_display_print_scad
    user_tft = {
        'case_w':74.0,'case_l':92.4,'lid_th':2.4,
        'tilting_display_enabled':True,'tilting_display_source':'TFT Z PROJEKTU',
        'tilting_display_source_module_w':44.0,'tilting_display_source_module_h':37.0,
        'tilting_display_source_module_depth':2.0,
        'tilting_display_window_w':36.0,'tilting_display_window_h':29.0,
        'tilting_display_panel_w':47.2,'tilting_display_panel_h':40.2,
        'tilting_display_panel_thickness':2.2,
        'tilting_display_hinge_pin_d':2.4,'tilting_display_hinge_clearance':0.25,
        'tilting_display_lid_integration_mode':'flush',
        'tilting_display_lid_flush_gap':0.45,
        'tilting_display_hinge_motion_clearance':0.40,
        'lid_display_pocket_depth':2.0,
    }
    z83_scad = make_tilting_display_print_scad(user_tft)
    panel_total = _scad_num(z83_scad,'tilting_panel_total_th')
    ear_d = _scad_num(z83_scad,'tilting_ear_d')
    ear_axis_local = _scad_num(z83_scad,'tilting_panel_ear_axis_z')
    roof = 2.4
    hinge_axis = roof - panel_total + ear_axis_local
    hinge_top = hinge_axis + ear_d/2.0
    cover_skin = _scad_num(z83_scad,'tilting_hidden_hinge_cover_skin')
    req(hinge_top <= roof-0.499, f'Z84 pełne schowanie ucha: top={hinge_top:.3f} <= {roof-0.499:.3f} mm')
    req(abs(cover_skin-0.30)<1e-9, f'Z84 skóra nad uszami = {cover_skin:.2f} mm')
    req((roof-cover_skin)-hinge_top >= 0.199, f'Z84 luz ucho-skóra >=0.20 mm: {(roof-cover_skin)-hinge_top:.3f}')
    req('hidden_hinge_top_clearance = 0.50' in core, 'Z84 jawne schowanie osi 0.50 mm')
    req('hidden_hinge_cover_skin = 0.30' in core, 'Z84 jawna skóra 0.30 mm nad uszami')
    req('ear_cut_top = roof_th - tilting_hidden_hinge_cover_skin' in core, 'Z84 kieszeń ucha nie przebija góry LID')
    req('arm_relief_top = roof_th - tilting_hidden_hinge_cover_skin' in core, 'Z85 gniazdo ramion zachowuje zewnętrzną skórę LID')
    req('edge_relief_top = roof_th - tilting_hidden_hinge_cover_skin' in core, 'Z85 gniazdo frontowej krawędzi zachowuje zewnętrzną skórę LID')
    req('arm_relief_h = max(arm_relief_top - arm_relief_bottom, 0.20)' in core, 'Z85 ograniczony pionowo relief ramion')
    req('edge_relief_h = max(edge_relief_top - edge_relief_bottom, 0.20)' in core, 'Z85 ograniczony pionowo relief frontu')

    # Z88: regresja OpenSCAD 2021.01 / CSG normalization.
    # Dziesięć osobnych intersection() dla 0..45° powodowało eksplozję drzewa
    # po połączeniu z bocznym kanałem bolca. Obwiednia jest teraz jednym hull().
    core = read('caselab_core/tilting_display_assembly.py')
    scadgen = read('caselab_geometry/scad_generation.py')
    req('for (aa=[0,45])' in core, 'Z88 obwiednia frontu używa tylko skrajnych pozycji 0/45')
    req('for (aa=[0:5:45])' not in core, 'Z88 usunięto 10-próbkową obwiednię CSG')
    req('hull()' in core and 'edge_relief_top = roof_th - tilting_hidden_hinge_cover_skin' in core,
        'Z88 hull pozostaje ograniczony pod skórą LID')
    req(scadgen.count('tilting_tft_lid_pin_access_cut(lid_th);') >= 2,
        'Z88 LID zachowuje bazowy i końcowy przelot bolca')
    req(scadgen.count('tilting_tft_lid_pin_access_cut(top_th_safe);') >= 2,
        'Z88 half_upper zachowuje bazowy i końcowy przelot bolca')

    # Z90: starszy Future1/B3R nie ma klucza RIDGE. Otwieranie po projekcie
    # z RIDGE=1 nie może odziedziczyć tego ukrytego stanu z GUI.
    from caselab_runtime.project_parameters import normalize_legacy_shell_snap_params
    legacy_snap = {
        '_app_version': 'FIX278W1746B3R',
        'shell_joint_enabled': True,
        'shell_joint_th': 1.2,
        'shell_snap_enabled': True,
        'shell_snap_d': 1.6,
        'shell_snap_projection': 0.45,
        'shell_snap_clearance': 0.2,
        'shell_snap_lr': True,
        'shell_snap_fb': True,
    }
    normalized_snap, snap_repairs = normalize_legacy_shell_snap_params(legacy_snap)
    req(normalized_snap['shell_snap_ridge_enabled'] is False,
        'Z90 brak pola RIDGE w starym projekcie jawnie oznacza RIDGE=0')
    req(abs(float(normalized_snap['shell_snap_socket_depth'])-0.65)<1e-9,
        'Z90 stary projekt dostaje bezpieczną głębokość gniazda 0.65 mm')
    req(abs(float(normalized_snap['shell_snap_socket_inset']))<1e-9,
        'Z90 stary projekt dostaje neutralny inset RIDGE 0.00 mm')
    explicit_ridge = dict(legacy_snap, shell_snap_ridge_enabled=True,
                          shell_snap_socket_depth=0.60, shell_snap_socket_inset=0.12)
    preserved_ridge, _ = normalize_legacy_shell_snap_params(explicit_ridge)
    req(preserved_ridge['shell_snap_ridge_enabled'] is True and
        abs(float(preserved_ridge['shell_snap_socket_depth'])-0.60)<1e-9 and
        abs(float(preserved_ridge['shell_snap_socket_inset'])-0.12)<1e-9,
        'Z90 jawnie zapisany RIDGE=1 pozostaje bez zmian')

    # Z92: zachowaj prawy/stary otwór TFT, a migrację Z91 potraf przywrócić.
    from caselab_app.reference_lid_compat import (
        restore_z91_legacy_tft_wall_holes,
        legacy_tft_zero_receiver_seed,
    )
    z91_saved = {"holes":[{
        "name":"Okno OLED/TFT", "wall":"right", "enabled":False,
        "_z91_legacy_tft_disabled":True,
    }]}
    restored, ch = restore_z91_legacy_tft_wall_holes(z91_saved)
    req(restored["holes"][0]["enabled"] is True and ch,
        'Z92 przywraca otwor TFT automatycznie wylaczony przez Z91')
    req("_z91_legacy_tft_disabled" not in restored["holes"][0],
        'Z92 usuwa tylko marker migracji Z91')

    legacy = {
        "case_w":74.0, "case_l":92.4,
        "wall_front":2.0, "wall_back":2.0, "wall_left":2.0, "wall_right":2.0,
        "lid_gap":0.22, "lid_rim_wall":1.6,
        "lid_display_x":0.0, "lid_display_y":0.0,
        "lid_display_window_w":28.0, "lid_display_window_h":14.0,
        "lid_display_pocket_w":36.0, "lid_display_pocket_h":24.0,
        "lid_display_screw_spacing_x":30.0, "lid_display_screw_spacing_y":18.0,
        "lid_display_post_d":4.5, "lid_display_posts_enabled":True,
    }
    seed = legacy_tft_zero_receiver_seed(legacy)
    req(seed is not None and abs(seed["lid_inside_tft_zero_y"]) < 1e-9,
        'Z93 legacy TFT: kieszen 0° Y synchronizowana z klapka')
    req(seed["lid_inside_tft_zero_outer_w"] < 56.8 and seed["lid_inside_tft_zero_outer_h"] < 47.2,
        'Z93 legacy TFT: brak wymiarow referencyjnych Z46 dla malego TFT')
    polluted = dict(legacy)
    polluted.update({
        "lid_inside_tft_zero_enabled": True,
        "lid_inside_tft_zero_x": 0.0,
        "lid_inside_tft_zero_y": 15.0,
        "lid_inside_tft_zero_outer_w": 56.8,
        "lid_inside_tft_zero_outer_h": 47.2,
    })
    seed_polluted = legacy_tft_zero_receiver_seed(polluted)
    req(seed_polluted is not None,
        'Z93 legacy TFT: wykrycie utrwalonego defaultu Z46')
    req(abs(seed_polluted["lid_inside_tft_zero_y"]) < 1e-9,
        'Z93 legacy TFT: resync Y kieszeni 0° do TFT')
    req(abs(seed_polluted["lid_inside_tft_zero_outer_w"] - seed["lid_inside_tft_zero_outer_w"]) < 1e-9,
        'Z93 legacy TFT: resync W kieszeni 0°')
    req(abs(seed_polluted["lid_inside_tft_zero_outer_h"] - seed["lid_inside_tft_zero_outer_h"]) < 1e-9,
        'Z93 legacy TFT: resync H kieszeni 0°')
    custom_polluted = dict(polluted)
    custom_polluted["lid_inside_tft_zero_y"] = 7.0
    req(legacy_tft_zero_receiver_seed(custom_polluted) is None,
        'Z93 legacy TFT: nie nadpisuje swiadomie zmienionej kieszeni')
    req('under_tft_flap' in read('caselab_ui/preview/lid_top_view_renderer.py'),
        'Z93 2D: elementy LID pod klapka sa wyciszane')
    req('text="KIESZEŃ 0°"' in read('caselab_ui/preview/lid_inside_tft_zero_overlay.py'),
        'Z93 2D: skrocona etykieta kieszeni 0° od zewnatrz')

    from caselab_app.reference_lid_compat import canonicalize_legacy_tft_zero_receiver_params
    active_polluted = dict(polluted,
        tft_system_enabled=True,
        tft_mount_location="POKRYWKA / LID",
        tft_lid_type="RUCHOMY / UCHYLNY TFT",
        tilting_display_enabled=True,
    )
    canonical, repairs = canonicalize_legacy_tft_zero_receiver_params(active_polluted)
    req(bool(repairs), 'Z95 wykrywa aktywny legacy TFT z defaultem Z46')
    req(abs(float(canonical['lid_inside_tft_zero_x'])-0.0)<1e-9 and
        abs(float(canonical['lid_inside_tft_zero_y'])-0.0)<1e-9,
        'Z95 kanoniczne X/Y kieszeni 0 stopni = 0/0 dla Future1 legacy')
    req(abs(float(canonical['lid_inside_tft_zero_outer_w'])-49.7)<1e-6 and
        abs(float(canonical['lid_inside_tft_zero_outer_h'])-37.7)<1e-6,
        'Z95 kanoniczne W/H kieszeni 0 stopni = 49.7/37.7')
    custom_active = dict(active_polluted, lid_inside_tft_zero_y=7.0)
    custom_canonical, custom_repairs = canonicalize_legacy_tft_zero_receiver_params(custom_active)
    req(not custom_repairs and abs(float(custom_canonical['lid_inside_tft_zero_y'])-7.0)<1e-9,
        'Z95 nie nadpisuje recznie zmienionej kieszeni 0 stopni')

    controller = read('caselab_runtime/project_parameters.py')
    req('canonicalize_legacy_tft_zero_receiver_params(params)' in controller and
        '_z96_force_entry_value(self.app, _key, params[_key])' in controller,
        'Z96 read_params: ten sam kanon trafia do params i zablokowanego GUI')
    overlay = read('caselab_ui/preview/lid_inside_tft_zero_overlay.py')
    req('legacy_tft_zero_receiver_seed(params)' not in overlay and 'effective.update(_seed)' not in overlay,
        'Z95 2D nie ma prywatnego fallbacku/migracji')
    req('x = float(params.get("lid_inside_tft_zero_x"' in overlay,
        'Z95 2D czyta bezposrednio kanoniczne pola params')
    ui = read('caselab_ui/tabs/case_lid_tabs.py')
    req('Z96: kieszeń 0° = jedno źródło' in ui and
        'canonicalize_legacy_tft_zero_receiver_params(_probe)' in ui,
        'Z95 workflow TAK/LID/RUCHOMY aktualizuje prawdziwe pola GUI')

    # Z96 — programowa migracja musi móc wpisać wartości do zablokowanych pól Z46.
    tabs_src = read('caselab_ui/tabs/case_lid_tabs.py')
    pp_src = read('caselab_runtime/project_parameters.py')
    req('entry.configure(state="normal")' in tabs_src and 'entry.configure(state=old_state)' in tabs_src,
        'Z96 setter UI zapisuje do disabled i przywraca blokadę')
    req('_z96_force_entry_value' in pp_src and 'lid_inside_tft_zero_outer_h' in pp_src,
        'Z96 apply_params wymusza kanoniczną kieszeń 0 stopni w zablokowanych polach')

    case_lid = read('caselab_ui/tabs/case_lid_tabs.py')
    req('_queue_tilting_tft_2d_refresh' in case_lid, 'Z97 live refresh TFT 2D')
    req('self.tilting_display_angle_var,' in case_lid and 'trace_add("write", _queue_tilting_tft_2d_refresh)' in case_lid, 'Z97 trace kąta TFT')
    req('schedule_preview_update(delay=24, live=False)' in case_lid, 'Z97 lekki debounce 2D')

    # Z98 — prawdziwy test geometrii: przypadek docisku TFT, który w Z97
    # generował mikroskopijną zerowo-objętościową płachtę przy bossie.
    openscad=_detect_openscad()
    if openscad is None:
        print('SKIP realny STL Z98: OpenSCAD nie jest dostępny dla smoke-testu.')
    else:
        mesh_params=dict(hard)
        mesh_params.update({
            'tilting_display_mount_mode':'retainer',
            'tilting_display_retainer_boss_height':0.80,
            'tilting_display_locator_enabled':True,
            'tilting_display_angle_deg':45.0,
            'tilting_display_lock_notch':True,
        })
        mesh_scad=make_tilting_display_print_scad(mesh_params)
        mesh_scad += '\n$fn=64; tilting_display_panel_print();\n'
        with tempfile.TemporaryDirectory(prefix='caselab_z98_mesh_') as td:
            td=Path(td)
            scad_path=td/'tft_panel_z98.scad'
            stl_path=td/'tft_panel_z98.stl'
            scad_path.write_text(mesh_scad,encoding='utf-8')
            proc=subprocess.run(
                [str(openscad),'-o',str(stl_path),str(scad_path)],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,
                timeout=120,check=False,
            )
            req(proc.returncode==0 and stl_path.is_file() and stl_path.stat().st_size>1000,
                'Z98 OpenSCAD renderuje realny STL klapki TFT')
            triangles=_stl_triangles(stl_path)
            req(len(triangles)>100,'Z98 STL klapki zawiera rzeczywista siatke')
            edge_count,bad_count,bad_values=_mesh_edge_stats(triangles)
            req(edge_count>100 and bad_count==0,
                f'Z98 STL klapki jest manifold/watertight (bledne krawedzie={bad_count})')

    if "--pytest-gate" not in sys.argv:
        test_app_routing_z131()
    else:
        print('OK - pytest gate: nested regression runners skipped; canonical pytest owns them.')
    print('OK - Z160 test wydania zakonczony powodzeniem.')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
