"""R9.11C: moduły runtime nie korzystają z ukrytego wstrzykiwania globali.

1. Każda wolna nazwa globalna w ``caselab_runtime`` jest zdefiniowana,
   zaimportowana albo zadeklarowana przez ``app_symbols`` (analiza symtable —
   ten sam błąd, który dawał NameError w R9.9.3B: SimpleNamespace, cos, html...).
2. Każdy zadeklarowany symbol istnieje w przestrzeni nazw aplikacji.
3. Żaden moduł nie kopiuje już całej przestrzeni nazw aplikacji do globals().
"""
from __future__ import annotations

import builtins
import re
import symtable
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_BUILTIN_NAMES = set(dir(builtins)) | {
    "__file__", "__name__", "__doc__", "__spec__", "__loader__", "__package__",
    "__builtins__", "__path__", "__annotations__", "__dict__", "__class__",
}


def _free_globals(path: Path) -> list[str]:
    top = symtable.symtable(path.read_text(encoding="utf-8"), str(path), "exec")
    defined = {s.get_name() for s in top.get_symbols()
               if s.is_assigned() or s.is_imported() or s.is_namespace()}
    used: set[str] = set()

    def walk(table):
        for sym in table.get_symbols():
            if table is top:
                if sym.is_referenced() and not (sym.is_assigned() or sym.is_imported() or sym.is_namespace()):
                    used.add(sym.get_name())
            elif sym.is_referenced() and (sym.is_global() or sym.is_declared_global()):
                used.add(sym.get_name())
        for child in table.get_children():
            walk(child)

    walk(top)
    return sorted(used - defined - _BUILTIN_NAMES)


class RuntimeNameResolutionTests(unittest.TestCase):
    def test_every_runtime_global_name_resolves_statically(self):
        problems = {}
        for path in sorted((ROOT / "caselab_runtime").rglob("*.py")):
            missing = _free_globals(path)
            if missing:
                problems[str(path.relative_to(ROOT))] = missing
        self.assertEqual(problems, {}, "nazwy bez definicji/importu/app_symbols")

    def test_checker_detects_a_missing_name(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "probe.py"
            probe.write_text("import math\n\ndef f():\n    return cos(30) + math.pi\n", encoding="utf-8")
            self.assertEqual(_free_globals(probe), ["cos"])

    def test_no_wholesale_namespace_copying(self):
        patterns = (
            re.compile(r"globals\(\)\.update\(\s*vars\("),
            re.compile(r"globals\(\)\.update\(\s*init_globals"),
            re.compile(r"\.setdefault\(name, value\)"),
            re.compile(r"globals\(\)\[name\]\s*=\s*getattr\("),  # R9.12
        )
        offenders = []
        for path in sorted((ROOT / "caselab_runtime").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for pattern in patterns:
                for match in pattern.finditer(text):
                    line = text.count("\n", 0, match.start()) + 1
                    offenders.append(f"{path.relative_to(ROOT)}:{line}")
        self.assertEqual(offenders, [])


def _import_all_runtime_modules():
    import importlib

    import caselab_app.application  # noqa: F401 - rejestracja portu

    failures = {}
    for path in sorted((ROOT / "caselab_runtime").rglob("*.py")):
        name = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        if name.endswith("__init__"):
            name = name.rsplit(".", 1)[0]
        try:
            importlib.import_module(name)
        except Exception as exc:  # pragma: no cover - diagnostyka
            failures[name] = repr(exc)
    return failures


class AppPortContractTests(unittest.TestCase):
    def test_declared_symbols_exist_and_are_bound(self):
        import importlib

        import caselab_app.application as application
        from caselab_runtime import app_port

        self.assertEqual(_import_all_runtime_modules(), {})

        self.assertTrue(app_port.is_registered())
        declared = app_port.declared_app_symbols()
        self.assertGreaterEqual(len(declared), 10)
        for module_name, names in declared.items():
            module = importlib.import_module(module_name)
            for name in names:
                self.assertIn(name, vars(application), f"{module_name}: {name}")
                self.assertIs(getattr(module, name), getattr(application, name), f"{module_name}: {name}")

    def test_every_runtime_module_imports_after_registration(self):
        self.assertEqual(_import_all_runtime_modules(), {})

    def test_registration_rejects_missing_symbols_without_side_effects(self):
        from caselab_runtime import app_port

        before = app_port.is_registered()
        with self.assertRaises(app_port.AppPortError) as ctx:
            app_port.register_app_namespace({})
        self.assertIn("parse_float", str(ctx.exception))
        self.assertEqual(app_port.is_registered(), before)

    def test_unbound_placeholder_fails_loudly(self):
        from caselab_runtime.app_port import AppPortError, _UnboundAppSymbol

        placeholder = _UnboundAppSymbol("caselab_runtime.demo", "DEFAULT_OUTPUT_DIR")
        for use in (lambda: placeholder(), lambda: placeholder / "x", lambda: str(placeholder),
                    lambda: placeholder.name, lambda: bool(placeholder)):
            with self.assertRaises(AppPortError) as ctx:
                use()
            self.assertIn("DEFAULT_OUTPUT_DIR", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
