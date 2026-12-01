"""R1.2.1: safety-net dla czystego kontraktu performance_profiler z Z160.

Ten test celowo NIE sprawdza warstwy Tkinter/UI. Jego zadaniem jest
zamrożenie zachowania części danych/profilowania przed refaktoryzacją R1.2.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# Pozwala uruchomić plik bezpośrednio z katalogu tools/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from caselab_core import performance_profiler as profiler


class PerformanceProfilerContractTests(unittest.TestCase):
    """Kontrakt czystej części profilera istniejący już w baseline Z160."""

    def make_app(self, app_dir: Path | None = None) -> SimpleNamespace:
        """Minimalny obiekt aplikacji z reprezentatywnym stanem projektu."""
        app = SimpleNamespace(
            holes=[
                {
                    "shape": "rect",
                    "wall": "front",
                    "x": 12.5,
                    "y": 8.0,
                    "w": 6.0,
                    "h": 4.0,
                    "locked": False,
                    "metadata": {"source": "R1"},
                }
            ],
            text_items=[
                {
                    "text": "TEST",
                    "wall": "lid",
                    "x": 3.0,
                    "y": 4.0,
                    "size": 5.0,
                }
            ],
            params={
                "width": 100.0,
                "depth": 70.0,
                "height": 30.0,
                "wall": 2.0,
            },
            project_constraints={
                "snap": True,
                "clearance": 0.25,
            },
            current_project_path="example.caselab.json",
        )
        if app_dir is not None:
            app.APP_DIR = app_dir
        return app

    @staticmethod
    def record_ms(
        app: SimpleNamespace,
        name: str,
        elapsed_ms: float,
        *,
        detail: str = "",
        threshold_ms: float | None = None,
    ) -> float:
        """Dodaje deterministyczny pomiar bez rzeczywistego czekania."""
        started = 100.0
        finished = started + (elapsed_ms / 1000.0)
        with patch.object(profiler.time, "perf_counter", return_value=finished):
            return profiler.record_duration(
                app,
                name,
                started,
                detail=detail,
                threshold_ms=threshold_ms,
            )

    @staticmethod
    def project_footprint(app: SimpleNamespace) -> dict:
        """Stan domenowy, którego profiler nie może modyfikować."""
        return copy.deepcopy(
            {
                "holes": app.holes,
                "text_items": app.text_items,
                "params": app.params,
                "project_constraints": app.project_constraints,
                "current_project_path": app.current_project_path,
            }
        )

    def test_record_duration_snapshot_sorting_averages_and_slow_events(self):
        app = self.make_app()

        # Trzy próbki tej samej operacji: last=20, avg=20, max=30 ms.
        with patch.object(profiler.time, "time", return_value=1_000.0):
            elapsed = self.record_ms(app, "preview.fast", 10.0)
        self.assertAlmostEqual(elapsed, 10.0, places=6)

        self.record_ms(
            app,
            "preview.fast",
            30.0,
            detail="drag frame",
            threshold_ms=25.0,
        )
        self.record_ms(app, "preview.fast", 20.0)

        # Ta operacja ma wyższe max_ms, więc ma znaleźć się przed preview.fast.
        self.record_ms(
            app,
            "export.scad",
            50.0,
            detail="exact export",
            threshold_ms=25.0,
        )

        with patch.object(profiler.time, "time", return_value=1_002.34):
            data = profiler.snapshot(app)

        self.assertEqual(data["started_at"], 1_000.0)
        self.assertEqual(data["uptime_s"], 2.3)
        self.assertEqual(data["threshold_ms"], 120.0)

        self.assertEqual(
            [row["name"] for row in data["operations"]],
            ["export.scad", "preview.fast"],
        )
        self.assertEqual(data["top3"], data["operations"][:3])

        export_row = data["operations"][0]
        self.assertEqual(
            export_row,
            {
                "name": "export.scad",
                "count": 1,
                "last_ms": 50.0,
                "avg_ms": 50.0,
                "max_ms": 50.0,
            },
        )

        preview_row = data["operations"][1]
        self.assertEqual(preview_row["count"], 3)
        self.assertEqual(preview_row["last_ms"], 20.0)
        self.assertEqual(preview_row["avg_ms"], 20.0)
        self.assertEqual(preview_row["max_ms"], 30.0)

        # slow_events używa appendleft(), więc najnowsze zdarzenie jest pierwsze.
        self.assertEqual(len(data["slow_events"]), 2)
        self.assertEqual(data["slow_events"][0]["name"], "export.scad")
        self.assertEqual(data["slow_events"][0]["ms"], 50.0)
        self.assertEqual(data["slow_events"][0]["detail"], "exact export")
        self.assertEqual(data["slow_events"][1]["name"], "preview.fast")
        self.assertEqual(data["slow_events"][1]["ms"], 30.0)
        self.assertEqual(data["slow_events"][1]["detail"], "drag frame")

    def test_increment_accumulates_and_snapshot_sorts_counter_names(self):
        app = self.make_app()

        profiler.increment(app, "z_counter")
        profiler.increment(app, "a_counter", 2)
        profiler.increment(app, "z_counter", 4)
        profiler.increment(app, "negative_adjustment", -1)

        data = profiler.snapshot(app)

        self.assertEqual(
            data["counters"],
            {
                "a_counter": 2,
                "negative_adjustment": -1,
                "z_counter": 5,
            },
        )
        self.assertEqual(
            list(data["counters"]),
            ["a_counter", "negative_adjustment", "z_counter"],
        )

    def test_reset_starts_fresh_profile_without_changing_project_state(self):
        app = self.make_app()
        before_project = self.project_footprint(app)

        self.record_ms(app, "preview.fast", 15.0)
        profiler.increment(app, "frames", 7)
        old_state = app._performance_profile_state

        with patch.object(profiler.time, "time", return_value=2_000.0):
            profiler.reset(app)

        self.assertIsNot(app._performance_profile_state, old_state)
        self.assertEqual(app._performance_profile_state["started_at"], 2_000.0)

        data = profiler.snapshot(app)
        self.assertEqual(data["operations"], [])
        self.assertEqual(data["top3"], [])
        self.assertEqual(data["counters"], {})
        self.assertEqual(data["slow_events"], [])
        self.assertEqual(data["threshold_ms"], 120.0)

        self.assertEqual(self.project_footprint(app), before_project)

    def test_save_report_writes_expected_json_without_project_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = self.make_app(root)
            before_project = self.project_footprint(app)

            self.record_ms(app, "preview.fast", 12.0)
            self.record_ms(
                app,
                "export.scad",
                150.0,
                detail="slow exact export",
            )
            profiler.increment(app, "preview_requests", 3)

            path = profiler.save_report(app)

            self.assertEqual(
                path,
                root / "output" / "performance_profile_FIX278W1732.json",
            )
            self.assertTrue(path.is_file())

            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                [row["name"] for row in payload["operations"]],
                ["export.scad", "preview.fast"],
            )
            self.assertEqual(payload["operations"][0]["max_ms"], 150.0)
            self.assertEqual(payload["operations"][1]["max_ms"], 12.0)
            self.assertEqual(payload["top3"], payload["operations"][:3])
            self.assertEqual(payload["counters"], {"preview_requests": 3})
            self.assertEqual(len(payload["slow_events"]), 1)
            self.assertEqual(payload["slow_events"][0]["name"], "export.scad")
            self.assertEqual(payload["slow_events"][0]["detail"], "slow exact export")

            # Najważniejsza własność safety-net: profiler może tworzyć wyłącznie
            # swój stan techniczny i raport, ale nie może modyfikować projektu.
            self.assertEqual(self.project_footprint(app), before_project)

    def test_profiling_operations_never_mutate_project_state(self):
        app = self.make_app()
        before_project = self.project_footprint(app)

        self.record_ms(app, "operation.one", 5.0)
        self.record_ms(app, "operation.two", 125.0, detail="threshold test")
        profiler.increment(app, "counter", 2)
        _ = profiler.snapshot(app)

        self.assertEqual(self.project_footprint(app), before_project)


if __name__ == "__main__":
    unittest.main(verbosity=2)
