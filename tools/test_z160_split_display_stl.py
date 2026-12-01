from __future__ import annotations

import copy
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caselab_app.foundation import generate_rectangular_scad


def triangle_count(path: Path) -> int:
    data = path.read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from('<I', data, 80)[0]
        if 84 + 50 * count == len(data):
            return count
    return sum(1 for line in data.decode('utf-8', errors='ignore').splitlines() if line.lstrip().startswith('facet normal'))


def clean_project() -> dict:
    p = json.loads((ROOT / 'PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json').read_text(encoding='utf-8'))
    for key, value in list(p.items()):
        if isinstance(value, bool):
            p[key] = False
    p.update({
        'case_w': 74.0, 'case_l': 92.4, 'case_h': 42.0,
        'wall': 2.0, 'wall_front': 2.0, 'wall_back': 2.0,
        'wall_left': 2.0, 'wall_right': 2.0, 'bottom': 2.0, 'lid_th': 2.0,
        'shell_construction_mode': '2 połówki poziome', 'shell_two_halves': True,
        'shell_split_z': 21.0, 'shell_upper_top_th': 2.0, 'shell_preview_gap': 0.0,
        'tilting_display_enabled': False, 'lid_mode': 'plain', 'fn': 20,
        'texts': [], 'text_items': [],
    })
    return p


def with_split_display(base: dict) -> dict:
    p = copy.deepcopy(base)
    display = {
        'id': 'screen', 'name': 'Screen', 'wall': 'front', 'x': 0.0, 'y': 0.0, 'z': 20.0,
        'window_w': 24.0, 'window_h': 12.0, 'module_w': 28.0, 'module_h': 16.0,
        'recess_depth': 0.0, 'enabled': True, 'locked': False, '_display_half': 'split',
    }
    hole = {
        'id': 'screen:window', '_core_id': 'screen:window', '_display_module_id': 'screen',
        '_display_role': 'window', 'name': 'Screen — okno', 'wall': 'front',
        'x': 0.0, 'y': 0.0, 'z': 20.0, 'w': 24.0, 'h': 12.0,
        'type': 'rect', 'radius': 0, 'feature_mode': 'cut', 'feature_depth': 1,
        'enabled': True, 'locked': False,
    }
    p['_web_displays'] = [display]
    p['holes'] = [hole]
    p['hole_items'] = [copy.deepcopy(hole)]
    return p


base = clean_project()
with_hole = with_split_display(base)

for part in ('half_lower', 'half_upper'):
    scad = generate_rectangular_scad(copy.deepcopy(with_hole), part)
    assert 'shaped_hole_front_back(0.0, 20.0, 24.0, 12.0' in scad or 'shaped_hole_front_back(0.0, 20.0, 24.6, 12.6' in scad
    assert f'export_mode = "{part}"' in scad

openscad = shutil.which('openscad') or shutil.which('openscad.com') or shutil.which('openscad.exe')
if openscad:
    with tempfile.TemporaryDirectory(prefix='caselab_z160_') as tmp_name:
        tmp = Path(tmp_name)
        for part in ('half_lower', 'half_upper'):
            counts = {}
            for label, project in {'base': base, 'cut': with_hole}.items():
                scad_path = tmp / f'{part}_{label}.scad'
                stl_path = tmp / f'{part}_{label}.stl'
                scad_path.write_text(generate_rectangular_scad(copy.deepcopy(project), part), encoding='utf-8')
                subprocess.run([openscad, '-o', str(stl_path), str(scad_path)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
                assert stl_path.is_file() and stl_path.stat().st_size > 1000
                counts[label] = triangle_count(stl_path)
            assert counts['cut'] != counts['base'], f'{part}: TFT window did not alter STL ({counts})'
        print('Z160 exact OpenSCAD: split TFT window changes BOTH half_lower and half_upper STL PASS')
else:
    print('Z160 exact OpenSCAD render SKIP: OpenSCAD CLI not found; SCAD structure PASS')
