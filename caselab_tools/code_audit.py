"""FIX278W1150: bezpieczny audyt duplikatów i potencjalnie martwego kodu.

Audyt nie usuwa metod automatycznie. Callbacki Tkinter są często przekazywane
pośrednio, dlatego wynik `unreferenced_methods` jest listą do ręcznej kontroli.
"""
from __future__ import annotations

import ast
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class FunctionLocation:
    name: str
    file: str
    line: int
    end_line: int


def _source_files(root: Path) -> Iterable[Path]:
    yield from sorted(root.rglob("*.py"))
    yield from sorted(root.glob("*.pyw"))


def _parse(path: Path) -> ast.AST | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    except (OSError, UnicodeError, SyntaxError):
        return None


def build_audit(root: Path, main_file: Path) -> dict:
    root = root.resolve()
    parsed: dict[Path, ast.AST] = {}
    identical: dict[str, list[FunctionLocation]] = defaultdict(list)
    duplicate_class_methods: list[dict] = []

    for path in _source_files(root):
        if "__pycache__" in path.parts or "tests" in path.parts:
            continue
        tree = _parse(path)
        if tree is None:
            continue
        parsed[path] = tree
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                body = ast.dump(ast.Module(body=node.body, type_ignores=[]), include_attributes=False)
                digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
                identical[digest].append(FunctionLocation(
                    node.name, str(path.relative_to(root)), node.lineno,
                    getattr(node, "end_lineno", node.lineno),
                ))
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            names: dict[str, list[int]] = defaultdict(list)
            for item in cls.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    names[item.name].append(item.lineno)
            for name, lines in names.items():
                if len(lines) > 1:
                    duplicate_class_methods.append({
                        "file": str(path.relative_to(root)), "class": cls.name,
                        "method": name, "lines": lines,
                    })

    main_tree = parsed.get(main_file.resolve()) or _parse(main_file)
    unreferenced: list[FunctionLocation] = []
    if main_tree is not None:
        app = next((n for n in ast.walk(main_tree)
                    if isinstance(n, ast.ClassDef) and n.name == "CaseLabApp"), None)
        refs: Counter[str] = Counter()
        for node in ast.walk(main_tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id in {"self", "app"}:
                    refs[node.attr] += 1
        if app is not None:
            for node in app.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if refs[node.name] == 0 and not node.name.startswith("__"):
                        unreferenced.append(FunctionLocation(
                            node.name, str(main_file.relative_to(root)), node.lineno,
                            getattr(node, "end_lineno", node.lineno),
                        ))

    groups = [v for v in identical.values() if len(v) > 1]
    groups.sort(key=lambda g: (-len(g), g[0].file, g[0].line))
    return {
        "schema": 1,
        "source_files_scanned": len(parsed),
        "duplicate_class_methods": duplicate_class_methods,
        "identical_function_body_groups": [[asdict(x) for x in group] for group in groups],
        "unreferenced_methods_heuristic": [asdict(x) for x in unreferenced],
        "notes": [
            "Brak odwołania nie oznacza automatycznie martwej metody; callback Tkinter może być przekazany pośrednio.",
            "Usuwać można automatycznie tylko nadpisane metody tej samej klasy; taki przypadek jest błędem jednoznacznym.",
        ],
    }


def write_audit(root: Path, main_name: str, output: Path) -> dict:
    report = build_audit(root, root / main_name)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[1]
    report = write_audit(
        project_root,
        "CaseLab3D_FIX278W1191_REPORTS_GLOBALS_FIX.pyw",
        project_root / "CODE_AUDIT_FIX278W1150.json",
    )
    print(json.dumps({
        "source_files_scanned": report["source_files_scanned"],
        "duplicate_class_methods": len(report["duplicate_class_methods"]),
        "identical_function_body_groups": len(report["identical_function_body_groups"]),
        "unreferenced_methods_heuristic": len(report["unreferenced_methods_heuristic"]),
    }, ensure_ascii=False, indent=2))
