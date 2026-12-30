"""Buduje stronę CaseLab 3D (GitHub Pages) z wersją online działającą w przeglądarce.

Użycie:
    npm install pyodide openscad-wasm-prebuilt      # w dowolnym katalogu, np. build/npm
    python tools/build_online_site.py --npm build/npm/node_modules --fonts <katalog z LiberationSans-*.ttf> --out _site

Wynik (_site/):
    index.html, style.css      strona projektu (site/)
    app/                       interfejs WWW CaseLab (web/) + warstwa online (online/)
    app/online/caselab.zip     kod Python CaseLab uruchamiany w Pyodide
    app/vendor/                Pyodide, OpenSCAD-WASM, czcionki Liberation (SIL OFL)
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Kod i dane potrzebne silnikowi w przeglądarce (bez caselab_ui i testów).
ZIP_DIRS = ["caselab_core", "caselab_geometry", "caselab_app", "caselab_runtime", "caselab_tools",
            "templates", "presets/builtin", "reference_geometry", "web"]
ZIP_FILES = ["caselab_web_server.py", "caselab_web_config.json", "presets/index.json",
             "PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json"]
SKIP_PARTS = {"__pycache__", "runtime"}

ONLINE_SCRIPT = '<script src="online/caselab-online.js?v=R9_14"></script>'
# R9.14: CSP ogranicza skutki ewentualnego XSS (brak skryptów inline i obcych hostów).
# Workery mają własną politykę (z nagłówków), więc Pyodide i OpenSCAD-WASM jej nie dziedziczą.
CSP_META = (
    '<meta http-equiv="Content-Security-Policy" content="'
    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; "
    "connect-src 'self' blob: data:; frame-src 'self' blob:; object-src 'none'; base-uri 'self'; "
    "form-action 'self'\">"
)
APP_JS_PATCHES = [
    ("if(download)location.href=j.url;", "if(download)caselabDownload(j.url,j.filename);"),
    ("msg('Gotowe: '+d.filename);location.href=d.url", "msg('Gotowe: '+d.filename);caselabDownload(d.url,d.filename)"),
]
PYODIDE_FILES = ["pyodide.js", "pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm",
                 "python_stdlib.zip", "pyodide-lock.json", "package.json"]
FONT_FILES = ["LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"]


def build_zip(target: Path) -> int:
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in ZIP_FILES:
            zf.write(ROOT / rel, rel)
            count += 1
        for rel_dir in ZIP_DIRS:
            for path in sorted((ROOT / rel_dir).rglob("*")):
                if not path.is_file() or SKIP_PARTS & set(path.relative_to(ROOT).parts):
                    continue
                zf.write(path, path.relative_to(ROOT).as_posix())
                count += 1
    return count


def build_app(out_app: Path) -> None:
    shutil.copytree(ROOT / "web", out_app, ignore=shutil.ignore_patterns("runtime", "__pycache__"))
    index = out_app / "index.html"
    html = index.read_text(encoding="utf-8")
    head_end = html.index("<head>") + len("<head>")
    html = html[:head_end] + "\n" + CSP_META + "\n" + ONLINE_SCRIPT + html[head_end:]
    html = html.replace("<title>", "<title>Online · ", 1)
    index.write_text(html, encoding="utf-8")
    app_js = out_app / "app.js"
    text = app_js.read_text(encoding="utf-8")
    for old, new in APP_JS_PATCHES:
        if text.count(old) != 1:
            raise SystemExit(f"Łatka app.js nie pasuje (oczekiwano 1 wystąpienia): {old!r}")
        text = text.replace(old, new)
    app_js.write_text(text, encoding="utf-8")
    online = out_app / "online"
    online.mkdir()
    for name in ("caselab-online.js", "engine-worker.js", "openscad-worker.js"):
        shutil.copy2(ROOT / "online" / name, online / name)
    files = build_zip(online / "caselab.zip")
    print(f"caselab.zip: {files} plików, {(online / 'caselab.zip').stat().st_size // 1024} KB")


def build_vendor(out_vendor: Path, npm: Path, fonts: Path) -> None:
    pyo = out_vendor / "pyodide"
    pyo.mkdir(parents=True)
    for name in PYODIDE_FILES:
        shutil.copy2(npm / "pyodide" / name, pyo / name)
    osc = out_vendor / "openscad"
    osc.mkdir()
    shutil.copy2(npm / "openscad-wasm-prebuilt" / "dist" / "openscad.js", osc / "openscad.js")
    for lic in ("COPYING", "README.md"):
        src = npm / "openscad-wasm-prebuilt" / lic
        if src.is_file():
            shutil.copy2(src, osc / lic)
    fdir = out_vendor / "fonts"
    fdir.mkdir()
    for name in FONT_FILES:
        shutil.copy2(fonts / name, fdir / name)
    (fdir / "LICENSE.txt").write_text(
        "Liberation Sans — Copyright (c) 2012 Red Hat, Inc.\n"
        "Licencja: SIL Open Font License 1.1 — https://openfontlicense.org/\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--npm", type=Path, required=True, help="node_modules z pyodide i openscad-wasm-prebuilt")
    parser.add_argument("--fonts", type=Path, required=True, help="katalog z LiberationSans-Regular/Bold.ttf")
    parser.add_argument("--out", type=Path, default=ROOT / "_site")
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "site", out)
    build_app(out / "app")
    build_vendor(out / "app" / "vendor", args.npm.resolve(), args.fonts.resolve())
    (out / ".nojekyll").write_text("", encoding="utf-8")
    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"Gotowe: {out} ({total // (1024 * 1024)} MB)")


if __name__ == "__main__":
    main()
