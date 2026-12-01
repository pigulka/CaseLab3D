"""R9.10C: zamrożenie kodu produkcyjnego (SHA-256 każdego pliku).

Zastępuje łańcuch ręcznie dopisywanych manifestów R9.7x, który przestał
odpowiadać paczce (43 pliki zmienione w R9.8/R9.9 bez manifestu).

Użycie:
    python -m caselab_tools.production_baseline --write   # po zaakceptowanej zmianie
    python -m caselab_tools.production_baseline --check   # bramka wydania

Pliki konfiguracji i dane użytkownika (``caselab3d_config.json``,
``presets/user``, ``projekty`` itd.) celowo NIE są zamrażane.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = ROOT / "verification" / "R9_10_PRODUCTION_BASELINE.json"
RELEASE = "R9.10"

PRODUCTION_DIRS = (
    "caselab_app", "caselab_core", "caselab_geometry", "caselab_runtime",
    "caselab_ui", "caselab_tools", "web", "presets", "templates", "reference_geometry",
)
EXCLUDED_PREFIXES = ("web/runtime/", "presets/user/")
EXCLUDED_NAMES = {"caselab3d_config.json", "caselab3d_config.backup.json", "caselab_web_config.json"}
# R9.12: raport zapisywany przez program przy kazdym starcie (foundation.PRESET_REJECTED_REPORT_PATH).
EXCLUDED_PATHS = {"presets/PRESETY_ODRZUCONE.txt"}
ROOT_FILES_GLOBS = ("*.pyw", "caselab_web_server.py", "*.bat", "requirements-build.txt")


def _is_excluded(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return (
        "/__pycache__/" in f"/{rel}"
        or name.endswith((".pyc", ".pyo"))
        or ".bak" in name
        or name in EXCLUDED_NAMES
        or rel.startswith(EXCLUDED_PREFIXES)
        or rel in EXCLUDED_PATHS
    )


def production_files(root: Path = ROOT) -> list[str]:
    found: set[str] = set()
    for folder in PRODUCTION_DIRS:
        base = root / folder
        if base.is_dir():
            for path in base.rglob("*"):
                if path.is_file():
                    found.add(path.relative_to(root).as_posix())
    for pattern in ROOT_FILES_GLOBS:
        for path in root.glob(pattern):
            if path.is_file():
                found.add(path.relative_to(root).as_posix())
    return sorted(rel for rel in found if not _is_excluded(rel))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(root: Path = ROOT) -> dict:
    files = {rel: {"size": (root / rel).stat().st_size, "sha256": _sha256(root / rel)}
             for rel in production_files(root)}
    tree = hashlib.sha256()
    for rel, info in files.items():
        tree.update(f"{rel}\0{info['sha256']}\n".encode("utf-8"))
    return {
        "schema": 1,
        "release": RELEASE,
        "purpose": "Zamrożony kod produkcyjny po etapach naprawczych R9.10A-C.",
        "production_file_count": len(files),
        "production_tree_sha256": tree.hexdigest(),
        "production_files": files,
    }


def compare(root: Path = ROOT, baseline: dict | None = None) -> dict:
    """Zwraca różnice: changed / missing / unexpected (puste = zgodność)."""
    if baseline is None:
        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    expected = baseline["production_files"]
    current = set(production_files(root))
    changed = sorted(rel for rel in expected if rel in current and _sha256(root / rel) != expected[rel]["sha256"])
    missing = sorted(rel for rel in expected if rel not in current)
    unexpected = sorted(current - set(expected))
    return {"changed": changed, "missing": missing, "unexpected": unexpected}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="zapisz nowy manifest")
    group.add_argument("--check", action="store_true", help="porównaj z manifestem")
    args = parser.parse_args(argv)
    if args.write:
        data = build_manifest()
        BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Zapisano {BASELINE_PATH.name}: {data['production_file_count']} plików")
        return 0
    diff = compare()
    for key, items in diff.items():
        for rel in items:
            print(f"{key}: {rel}")
    ok = not any(diff.values())
    print("ZGODNE" if ok else "NIEZGODNE z manifestem produkcyjnym")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
