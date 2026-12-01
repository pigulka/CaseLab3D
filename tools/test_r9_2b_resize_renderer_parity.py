"""R9.2B — post-resize 2D/Mini3D renderer parity (R9.0-012).

After the user accepts a deterministic bounds repair, the repaired snapshot must
become the one authoritative state for both the 2D preview and fast Mini3D.
The exact OpenSCAD renderer remains manual/on-demand.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "caselab_runtime" / "parameter_edit_history.py"


def test_bounds_repair_uses_dedicated_renderer_sync_helper():
    source = SOURCE.read_text(encoding="utf-8")
    assert "_synchronize_bounds_repair_renderers(self, repaired_snapshot)" in source
    assert "if not _synchronize_bounds_repair_renderers(self, repaired_snapshot):" in source


def test_renderer_sync_invalidates_2d_and_forces_fast_webgl_snapshot():
    from caselab_runtime.parameter_edit_history import _synchronize_bounds_repair_renderers

    calls = []

    class App:
        def invalidate_preview_cache(self, reason):
            calls.append(("invalidate", reason))

        def restore_project_snapshot(self, snapshot):
            calls.append(("restore", snapshot["case_w"], snapshot["post_fl_x"]))
            return True

        def schedule_preview_update(self, *, delay, live):
            calls.append(("preview", delay, live))

        def schedule_floating_preview_object_info_update(self):
            calls.append(("info",))

        def schedule_desktop_web_sync(self, delay, force=False):
            calls.append(("web", delay, force))

    repaired = {"case_w": 50.0, "post_fl_x": -19.1}
    assert _synchronize_bounds_repair_renderers(App(), repaired) is True
    assert calls[0] == ("invalidate", "r9.2b.bounds_repair")
    assert calls[1] == ("restore", 50.0, -19.1)
    assert ("preview", 20, False) in calls
    assert ("web", 30, True) in calls


def test_failed_snapshot_restore_does_not_publish_stale_fast_model():
    from caselab_runtime.parameter_edit_history import _synchronize_bounds_repair_renderers

    calls = []

    class App:
        def invalidate_preview_cache(self, reason):
            calls.append(("invalidate", reason))

        def restore_project_snapshot(self, snapshot):
            calls.append(("restore",))
            return False

        def schedule_preview_update(self, **kwargs):
            calls.append(("preview",))

        def schedule_desktop_web_sync(self, *args, **kwargs):
            calls.append(("web",))

    assert _synchronize_bounds_repair_renderers(App(), {"case_w": 50.0}) is False
    assert ("preview",) not in calls
    assert ("web",) not in calls


def test_bounds_repair_sync_never_requests_exact_openscad():
    source = SOURCE.read_text(encoding="utf-8")
    start = source.index("def _synchronize_bounds_repair_renderers")
    end = source.index("def _run_post_dimension_bounds_audit", start)
    helper = source[start:end]
    assert "request_exact_mini3d_refresh" not in helper
    assert "request_exact=True" not in helper
    assert "OpenSCAD" not in helper
