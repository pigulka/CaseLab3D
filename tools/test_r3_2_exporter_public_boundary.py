"""R3.2 — publiczny kontrakt AsyncExporter i WebExportRunner.

Test naprowadzający dla hermetyzacji granicy modułów eksportu.
"""
from __future__ import annotations

import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.async_exporter import AsyncExporter, AsyncExportJob, AsyncExportResult


class R32ExporterPublicBoundaryTests(unittest.TestCase):
    def test_async_exporter_exposes_public_single_job_execution_boundary(self) -> None:
        self.assertTrue(hasattr(AsyncExporter, "execute_export"))
        self.assertTrue(callable(getattr(AsyncExporter, "execute_export", None)))

    def test_public_boundary_is_thin_and_preserves_exact_result_object(self) -> None:
        exporter = object.__new__(AsyncExporter)
        sentinel = AsyncExportResult(
            job_id="r3-2", kind="stl", output_path=Path("out.stl"), success=True,
            returncode=0, stdout="OUT", stderr="ERR", metadata={"marker": 7},
        )
        job = AsyncExportJob(
            "stl", [["openscad", "-o", "out.stl", "input.scad"]], Path("out.stl"),
            5.0, lambda _result: None,
        )
        exporter._execute = Mock(return_value=sentinel)

        result = exporter.execute_export(job)

        self.assertIs(result, sentinel)
        exporter._execute.assert_called_once_with(job)

    def test_web_export_runner_does_not_call_private_async_exporter_execute(self) -> None:
        source = (PROJECT_ROOT / "caselab_web_server.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        private_calls = []
        public_calls = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr == "_execute":
                private_calls.append(node.lineno)
            if node.func.attr == "execute_export":
                public_calls.append(node.lineno)
        self.assertEqual(private_calls, [], f"Prywatne _execute() użyte w liniach {private_calls}")
        self.assertTrue(public_calls, "WebExportRunner musi używać publicznego execute_export().")

    def test_async_worker_itself_routes_jobs_through_public_boundary(self) -> None:
        source = (PROJECT_ROOT / "caselab_core" / "async_exporter.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        worker = next(
            node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "_worker"
        )
        calls = [
            node.func.attr for node in ast.walk(worker)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "self"
        ]
        self.assertIn("execute_export", calls)
        self.assertNotIn("_execute", calls)

    def test_no_production_consumer_uses_async_exporter_private_execute(self) -> None:
        offenders = []
        for path in PROJECT_ROOT.rglob("*.py"):
            rel = path.relative_to(PROJECT_ROOT)
            if rel.parts and rel.parts[0] == "tools":
                continue
            if rel.as_posix() == "caselab_core/async_exporter.py":
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if "._execute(" in text:
                offenders.append(rel.as_posix())
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
