"""R9.15: elementy BODY wtapiają się w obudowę zamiast stać na styk.

Audyt 2026-12-30 (G1–G3): render STL pokazał osobne bryły – słupki stojące
na dnie tylko płaszczyzną, uchwyty krawędzi PCB wiszące w powietrzu oraz
membranę klapki LiPo leżącą z luzem w gnieździe. Pełna kontrola (liczba
skorup w STL) wymaga OpenSCAD; tu pilnujemy kodu SCAD, który ją zapewnia.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from caselab_geometry import scad_generation  # noqa: E402

try:  # silnik bez Tk (od wersji online); w starszych kopiach go nie ma
    from caselab_core import headless_scad_engine  # noqa: E402
except ImportError:  # pragma: no cover
    headless_scad_engine = None


def _module(code: str, name: str) -> str:
    start = code.index(f"module {name}(")
    depth = 0
    for i in range(code.index("{", start), len(code)):
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        if depth == 0:
            return code[start:i + 1]
    raise AssertionError(name)


def _example_scad(**overrides) -> str:
    import caselab_web_server as server
    from caselab_core.web_form_defaults import desktop_construction_defaults

    params = dict(desktop_construction_defaults())
    params.update(json.loads((ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json").read_text(encoding="utf-8")))
    params.update(overrides)
    params = server.prepare_full_project(params)
    return headless_scad_engine.generate_rectangular_scad(params, "body")


@unittest.skipIf(headless_scad_engine is None, "brak caselab_core/headless_scad_engine.py")
class SolidConnectivityScadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = _example_scad(pcb_edge_holder_enabled=True, pcb_edge_holder_1_z=8.4)

    def test_rectangular_posts_have_fusing_foot(self):
        post = _module(self.code, "post_at_position")
        self.assertRegex(post, r"translate\(\[x, y, bottom - 0\.05\]\)\s*cylinder\(d = body_post_d, h = 0\.1\)")

    def test_edge_holder_has_support_to_floor(self):
        holder = _module(self.code, "pcb_edge_holder_at")
        self.assertIn("support_h = z - bottom;", holder)
        self.assertEqual(holder.count("cube([len, wall, support_h + 0.04]") + holder.count("cube([wall, len, support_h + 0.04]"), 2)

    def test_membrane_overlaps_hatch_seat(self):
        membrane = _module(self.code, "battery_lipo_print_membrane")
        seat = _module(self.code, "battery_lipo_hatch_cut")
        seat_grow = float(re.search(r"cube\(\[cover_w \+ ([\d.]+), cover_l", seat).group(1))
        membrane_grow = float(re.search(r"cube\(\[cover_w \+ ([\d.]+), cover_l", membrane).group(1))
        self.assertGreater(membrane_grow, seat_grow, "membrana musi zachodzić na ścianki gniazda klapki")

    def test_round_posts_have_fusing_foot(self):
        round_src = Path(scad_generation.__file__).read_text(encoding="utf-8")
        self.assertIn("module round_post_at(x,y) {{ translate([x,y,bottom-0.05]) cylinder(d=body_post_d,h=0.1);", round_src)


def _stl_shells(path: Path) -> int:
    text = path.read_text(encoding="utf-8", errors="replace")
    verts = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", text)
    index: dict[tuple, int] = {}
    parent: list[int] = []

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i in range(0, len(verts), 3):
        ids = []
        for v in verts[i:i + 3]:
            key = tuple(round(float(c), 4) for c in v)
            if key not in index:
                index[key] = len(parent)
                parent.append(len(parent))
            ids.append(index[key])
        for other in ids[1:]:
            parent[find(other)] = find(ids[0])
    return len({find(i) for i in index.values()})


@unittest.skipIf(headless_scad_engine is None, "brak caselab_core/headless_scad_engine.py")
@unittest.skipUnless(shutil.which("openscad"), "brak OpenSCAD w PATH")
class SolidConnectivityRenderTests(unittest.TestCase):
    def test_template_01_body_is_one_solid(self):
        import caselab_web_server as server
        from caselab_core.web_form_defaults import desktop_construction_defaults

        params = dict(desktop_construction_defaults())
        params.update(json.loads((ROOT / "templates" / "01_esp32_usb_panel_start.caselab.json").read_text(encoding="utf-8")))
        code = headless_scad_engine.generate_rectangular_scad(server.prepare_full_project(params), "body")
        with tempfile.TemporaryDirectory() as tmp:
            scad = Path(tmp) / "body.scad"
            stl = Path(tmp) / "body.stl"
            scad.write_text(code, encoding="utf-8")
            subprocess.run(["openscad", "--export-format", "asciistl", "-o", str(stl), str(scad)],
                           check=True, capture_output=True, timeout=600)
            self.assertEqual(_stl_shells(stl), 1)


if __name__ == "__main__":
    unittest.main()
