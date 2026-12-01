"""R9.11A: eksport domyślnych parametrów świeżego projektu desktopu.

Wynik: ``caselab_core/data/desktop_construction_defaults.json``. Serwer WWW
używa go, gdy niepełny projekt (szablon, klient API) nie ma klucza wymaganego
przez generator SCAD.

Uruchomienie (wymaga Tk; na Linuksie bez ekranu: ``xvfb-run``):
    python -m caselab_tools.export_desktop_defaults          # zapis
    python -m caselab_tools.export_desktop_defaults --check  # kontrola zgodności
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "caselab_core" / "data" / "desktop_construction_defaults.json"

# Klucze wyliczane przez generator albo zależne od sesji/projektu.
_SKIP_SUFFIXES = ("_scad", "_json_comment")
_SKIP_KEYS = {"name", "holes", "texts", "text_items", "displays", "constraints",
              "_project_constraints", "pcb_image_path"}


def _clean(params: dict) -> dict:
    from caselab_core.default_project import blank_project_overlay

    result = {}
    for key, value in params.items():
        if key.startswith("_") or key in _SKIP_KEYS or key.endswith(_SKIP_SUFFIXES):
            continue
        if isinstance(value, float) and not math.isfinite(value):
            continue
        if isinstance(value, (bool, int, float, str)):
            result[key] = value
    for key, value in blank_project_overlay().items():
        if key in result and isinstance(value, bool):
            result[key] = value
    return dict(sorted(result.items()))


def collect_desktop_defaults() -> dict:
    sys.path.insert(0, str(ROOT))
    from caselab_app import application

    app = application.CaseLabApp()
    try:
        app.withdraw()
        app.update_idletasks()
        return _clean(app.read_params())
    finally:
        try:
            app.destroy()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def build_document(parameters: dict) -> dict:
    return {
        "schema": 1,
        "source": "CaseLabApp.read_params() świeżego projektu; moduły opcjonalne wyłączone",
        "generator": "python -m caselab_tools.export_desktop_defaults",
        "parameters": parameters,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    params = collect_desktop_defaults()
    if args.check:
        stored = json.loads(OUT_PATH.read_text(encoding="utf-8")).get("parameters", {})
        diff = sorted(k for k in set(stored) | set(params) if stored.get(k) != params.get(k))
        for key in diff:
            print(f"{key}: plik={stored.get(key)!r} desktop={params.get(key)!r}")
        print("ZGODNE" if not diff else f"NIEZGODNE: {len(diff)} kluczy")
        return 0 if not diff else 1
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(build_document(params), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Zapisano {OUT_PATH.relative_to(ROOT)}: {len(params)} parametrów")
    return 0


if __name__ == "__main__":
    sys.exit(main())
