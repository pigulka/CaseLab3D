"""R9.4B — single-action keyboard routing regression contracts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTERACTION = (ROOT / "caselab_ui/preview/interaction_controller.py").read_text(encoding="utf-8")
BOOTSTRAP = (ROOT / "caselab_runtime/app_bootstrap_workspace.py").read_text(encoding="utf-8")
VIEWER = (ROOT / "web/desktop_viewer.html").read_text(encoding="utf-8")


def test_duplicate_physical_delivery_deduplicator_is_removed():
    assert "_preview_arrow_last_delivery" not in INTERACTION
    assert "time.monotonic()" not in INTERACTION


def test_sketch_and_mini3d_share_one_movement_action():
    assert "return self.move_selected_preview_element_by_arrow(event)" in BOOTSTRAP
    assert "self.move_selected_preview_element_by_arrow(" in BOOTSTRAP


def test_mini3d_bridge_is_local_and_limited_to_arrow_keys():
    assert 'fetch("/api/desktop/arrow"' in VIEWER
    assert 'key not in {"Left", "Right", "Up", "Down"}' in BOOTSTRAP
    assert "desktop_arrow_command.json" in BOOTSTRAP


def test_no_system_keyboard_hook_or_global_win32_polling_remains():
    for forbidden in ("WH_KEYBOARD_LL", "GetAsyncKeyState", "SetWindowsHookEx", "install_physical_display_arrow_router"):
        assert forbidden not in BOOTSTRAP
