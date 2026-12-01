"""Testy awarii i wycofania Kreatora 2.0."""
import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from caselab_ui.wizards.wizard2_engine import compute_core_geometry
from caselab_ui.wizards.wizard2_transaction import (
    WizardTransactionError, begin_wizard_transaction, rollback_wizard_transaction,
)


class TransactionTests(unittest.TestCase):
    def make_app(self, backup):
        app = Mock()
        app.make_current_project_state_backup.return_value = backup
        app._capture_project_load_guard_state.return_value = {
            "snapshot": {"project_title": "Stan użytkownika"},
            "current_project_path": "projekt.caselab.json",
        }
        app._restore_project_load_guard_state.return_value = True
        return app

    def test_missing_backup_blocks_before_mutation(self):
        app = self.make_app(None)
        with self.assertRaises(WizardTransactionError):
            begin_wizard_transaction(app, "before_wizard")
        app._capture_project_load_guard_state.assert_not_called()

    def test_missing_or_empty_file_blocks_before_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy.json"
            app = self.make_app(path)
            with self.assertRaises(WizardTransactionError):
                begin_wizard_transaction(app, "before_wizard")
            path.touch()
            with self.assertRaises(WizardTransactionError):
                begin_wizard_transaction(app, "before_wizard")
            app._capture_project_load_guard_state.assert_not_called()

    def test_missing_snapshot_blocks_before_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy.json"
            path.write_text("{}", encoding="utf-8")
            app = self.make_app(path)
            app._capture_project_load_guard_state.return_value = {"snapshot": None}
            with self.assertRaises(WizardTransactionError):
                begin_wizard_transaction(app, "before_wizard")

    def test_generation_failure_restores_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy.json"
            path.write_text("{}", encoding="utf-8")
            app = self.make_app(path)
            guard = begin_wizard_transaction(app, "before_wizard2_edit")
            try:
                raise RuntimeError("Błąd generowania")
            except RuntimeError:
                rollback_wizard_transaction(app, guard)
            app._restore_project_load_guard_state.assert_called_once_with(guard)
            app.sync_desktop_web_viewer.assert_called_once_with(force=True)

    def test_rollback_failure_is_reported(self):
        app = self.make_app(None)
        app._restore_project_load_guard_state.return_value = False
        with self.assertRaises(WizardTransactionError):
            rollback_wizard_transaction(app, {"snapshot": {}})

    def test_nonfinite_geometry_is_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compute_core_geometry({"board_w": value})


class WizardIntegrationContractTests(unittest.TestCase):
    def test_apply_contains_transaction_and_bridge_abort(self):
        source = Path(__file__).resolve().parents[1] / "caselab_ui" / "wizards" / "new_case_wizard_v2.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        apply_nodes = [node for node in ast.walk(tree)
                       if isinstance(node, ast.FunctionDef) and node.name == "apply_wizard"]
        self.assertEqual(len(apply_nodes), 1)
        calls = [node.func.id for node in ast.walk(apply_nodes[0])
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
        self.assertIn("begin_wizard_transaction", calls)
        self.assertIn("rollback_wizard_transaction", calls)


if __name__ == "__main__":
    unittest.main()
