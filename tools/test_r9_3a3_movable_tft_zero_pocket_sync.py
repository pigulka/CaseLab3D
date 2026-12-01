"""R9.3A3 — movable TFT receiver pocket follows flap even when its UI is disabled."""
from __future__ import annotations

from caselab_ui.preview.interaction_controller import PreviewInteractionController


class _Var:
    def __init__(self, value): self.value = value
    def get(self): return self.value


class _Entry:
    def __init__(self, value: float, state: str = "normal"):
        self.value = str(value)
        self.state = state

    def get(self):
        return self.value

    def cget(self, key):
        if key == "state":
            return self.state
        raise KeyError(key)

    def configure(self, **kwargs):
        if "state" in kwargs:
            self.state = str(kwargs["state"])

    def delete(self, _first, _last=None):
        if self.state in {"disabled", "readonly"}:
            raise RuntimeError("entry locked")
        self.value = ""

    def insert(self, _index, value):
        if self.state in {"disabled", "readonly"}:
            raise RuntimeError("entry locked")
        self.value = str(value)


class _FakeApp:
    def __init__(self):
        values = {
            "lid_display_x": 0.0, "lid_display_y": -24.0,
            "lid_display_frame_x": 0.0, "lid_display_frame_y": -24.0,
            "lid_display_posts_x": 0.0, "lid_display_posts_y": -24.0,
            "lid_display_bezel_x": 0.0, "lid_display_bezel_y": -24.0,
            # Stan zgłoszony przez użytkownika: klapka już przesunięta, a
            # wyszarzona kieszeń odbiorcza nadal tkwi w starym Y=0.
            "lid_inside_tft_zero_x": 0.0, "lid_inside_tft_zero_y": 0.0,
        }
        self.entries = {
            key: _Entry(value, "disabled" if key.startswith("lid_inside_tft_zero_") else "normal")
            for key, value in values.items()
        }
        self.tft_lid_type_var = _Var("RUCHOMY / UCHYLNY TFT")
        self.tilting_display_enabled_var = _Var(True)
        self.lid_display_posts_enabled_var = _Var(True)
        self.lid_display_bezel_enabled_var = _Var(False)
        self.preview_locked_display_targets = set()

    def get_entry_float(self, key, default=0.0):
        entry = self.entries.get(key)
        return float(entry.get()) if entry is not None else float(default)

    def format_preview_value(self, value):
        return f"{float(value):.3f}".rstrip("0").rstrip(".")

    def is_boolean_param_key(self, _key):
        return False

    def set_entry_value(self, key, value):
        # Emulacja produkcyjnego navigation_fields._impl_set_entry_value().
        entry = self.entries.get(key)
        if entry is None:
            return
        try:
            entry.delete(0, "end")
            entry.insert(0, self.format_preview_value(value))
        except Exception:
            pass


def test_disabled_zero_receiver_position_is_programmatically_moved_with_flap() -> None:
    app = _FakeApp()
    ctrl = PreviewInteractionController(app)

    originals = ctrl._capture_primary_tft_group_positions()
    assert originals["lid_inside_tft_zero_y"] == 0.0
    assert app.entries["lid_inside_tft_zero_y"].cget("state") == "disabled"

    ctrl._apply_primary_tft_group_delta(originals, 3.0, -12.0)

    # Klapka/okno przesuwa się o delta.
    assert app.get_entry_float("lid_display_x") == 3.0
    assert app.get_entry_float("lid_display_y") == -36.0
    # Ta sama delta trafia do fizycznej kieszeni odbiorczej mimo disabled UI.
    assert app.get_entry_float("lid_inside_tft_zero_x") == 3.0
    assert app.get_entry_float("lid_inside_tft_zero_y") == -12.0
    # Stan kontrolki wraca do pierwotnego — użytkownik nadal nie edytuje jej ręcznie.
    assert app.entries["lid_inside_tft_zero_x"].cget("state") == "disabled"
    assert app.entries["lid_inside_tft_zero_y"].cget("state") == "disabled"
