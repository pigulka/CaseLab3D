"""R9.13: silnik SCAD bez Tk daje ten sam kod co silnik desktop."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _projects():
    import caselab_web_server as server
    items = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "templates").glob("*.json"))]
    items.append(copy.deepcopy(server.DEFAULT_PROJECT))
    items.append(json.loads((ROOT / "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json").read_text(encoding="utf-8")))
    fixture = ROOT / "verification" / "R3_3_TEST3_Z160_FIXTURE.caselab.json"
    if fixture.is_file():
        items.append(json.loads(fixture.read_text(encoding="utf-8")))
    return items


def test_headless_engine_matches_desktop_engine_byte_for_byte():
    import caselab_web_server as server
    from caselab_core import headless_scad_engine

    desktop = server.load_desktop_engine()
    saved = server._ENGINE
    try:
        compared = 0
        for project in _projects():
            for part in ("assembly", "body", "lid"):
                server._ENGINE = desktop
                expected = server.generate_full_scad(copy.deepcopy(project), part)
                server._ENGINE = headless_scad_engine
                actual = server.generate_full_scad(copy.deepcopy(project), part)
                assert actual == expected, (project.get("name"), part)
                compared += 1
        assert compared >= 30
    finally:
        server._ENGINE = saved


def test_web_server_generates_scad_without_tk_or_ui():
    import subprocess
    code = (
        "import builtins, sys\n"
        "real = builtins.__import__\n"
        "def guard(name, *a, **k):\n"
        "    if name.split('.')[0] in ('tkinter', '_tkinter', 'caselab_ui'):\n"
        "        raise ImportError('zablokowane: ' + name)\n"
        "    return real(name, *a, **k)\n"
        "builtins.__import__ = guard\n"
        "import caselab_web_server as server\n"
        "from caselab_core import headless_scad_engine as e\n"
        "server._ENGINE = e\n"
        "print(len(server.generate_scad_via_core(server.DEFAULT_PROJECT, 'assembly')) > 1000)\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip() == "True"
