"""R9.4B — retirement contract for the experimental D6 physical-key router."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = (ROOT / "caselab_runtime" / "app_bootstrap_workspace.py").read_text(encoding="utf-8")
INTERACTION = (ROOT / "caselab_ui" / "preview" / "interaction_controller.py").read_text(encoding="utf-8")


def test_physical_router_is_not_part_of_production_runtime():
    assert "def install_physical_display_arrow_router" not in BOOTSTRAP


def test_async_keystate_polling_is_removed():
    assert "GetAsyncKeyState" not in BOOTSTRAP
    assert "_display_arrow_physical_state" not in BOOTSTRAP


def test_interaction_controller_has_no_physical_event_branch():
    assert "_caselab_physical_arrow" not in INTERACTION
    assert "physical_event" not in INTERACTION


def test_startup_installs_only_tk_router_and_safe_mini3d_bridge():
    assert "self.install_priority_arrow_key_router()" in BOOTSTRAP
    assert "install_mini3d_arrow_key_bridge(self)" in BOOTSTRAP
