from __future__ import annotations

import unittest
import tkinter as tk
from tkinter import ttk

from caselab_ui.tabs.hardware_tabs import build_hardware_tabs


class _FakeHardwareApp:
    def __init__(self, root: tk.Tk) -> None:
        self.tab_screws = ttk.Frame(root)
        self.tab_posts = ttk.Frame(root)
        self.tab_pcb = ttk.Frame(root)
        self.tab_lipo = ttk.Frame(root)
        for tab in (self.tab_screws, self.tab_posts, self.tab_pcb, self.tab_lipo):
            tab.pack(fill="x")

        self.entries: dict[str, ttk.Entry] = {}
        self.pcb_component_profile_var = tk.StringVar(master=root, value="")
        self.pcb_component_status_var = tk.StringVar(master=root, value="")

    def blue_label_frame(self, parent, text, padding=8):
        return ttk.LabelFrame(parent, text=text, padding=padding)

    def _add_entry(self, parent, row, label, key, unit="mm", width=7, column=0, expand=False):
        # Odwzorowanie geometrii produkcyjnego _add_entry z R9.9.3 BALANCED 300.
        parent.columnconfigure(column, weight=0, minsize=110)
        parent.columnconfigure(column + 1, weight=0, minsize=60)
        parent.columnconfigure(column + 2, weight=0, minsize=28)
        parent.columnconfigure(column + 3, weight=1)

        ttk.Label(
            parent,
            text=label,
            width=14,
            anchor="w",
            justify="left",
            wraplength=140,
        ).grid(row=row, column=column, sticky="w", padx=(2, 2), pady=2)

        entry = ttk.Entry(parent, width=width)
        entry.grid(row=row, column=column + 1, sticky="w", padx=(0, 2), pady=2)
        ttk.Label(parent, text=unit, width=3, anchor="w").grid(
            row=row, column=column + 2, sticky="w", padx=(0, 4), pady=2
        )
        self.entries[key] = entry
        return entry

    def attach_field_tooltip(self, *_args, **_kwargs):
        return None

    def schedule_preview_update(self, *_args, **_kwargs):
        return None

    def get_pcb_component_profiles(self):
        return {
            "ESP32 DevKit 55x28": {},
            "Arduino Nano": {},
        }

    def __getattr__(self, name):
        if name.startswith(("set_", "choose_", "clear_", "reset_", "apply_", "show_", "calibrate_")):
            return lambda *_args, **_kwargs: None
        raise AttributeError(name)


def _assert_no_grid_overlap(test: unittest.TestCase, frame: ttk.Widget) -> None:
    occupied: dict[tuple[int, int], str] = {}
    for child in frame.winfo_children():
        info = child.grid_info()
        if not info:
            continue
        row = int(info["row"])
        col = int(info["column"])
        rowspan = int(info.get("rowspan", 1))
        colspan = int(info.get("columnspan", 1))
        for r in range(row, row + rowspan):
            for c in range(col, col + colspan):
                cell = (r, c)
                test.assertNotIn(
                    cell,
                    occupied,
                    f"Nakładanie grid w {frame}: komórka {cell}, {occupied.get(cell)} i {child}",
                )
                occupied[cell] = str(child)


class PcbLipoBalanced300ContractTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk niedostępny: {exc}")
        self.root.withdraw()
        self.app = _FakeHardwareApp(self.root)
        build_hardware_tabs(
            self.app,
            custom_presets_path="test-presets.json",
            preset_user_plugin_dir="test-presets",
            preset_rejected_report_path="test-rejected.txt",
            all_hole_shapes=(),
            hole_presets={},
        )
        self.root.update_idletasks()

    def tearDown(self) -> None:
        if hasattr(self, "root"):
            self.root.destroy()

    def test_pcb_and_lipo_fit_inside_300px_sidebar(self) -> None:
        # 300 px panel daje ok. 280 px realnej szerokości treści po scrollbarze/paddingu.
        self.assertLessEqual(self.app.tab_pcb.winfo_reqwidth(), 280)
        self.assertLessEqual(self.app.tab_lipo.winfo_reqwidth(), 280)

        for frame in self.app.tab_pcb.winfo_children():
            self.assertLessEqual(frame.winfo_reqwidth(), 280, frame.cget("text"))
        for frame in self.app.tab_lipo.winfo_children():
            self.assertLessEqual(frame.winfo_reqwidth(), 280, frame.cget("text"))

    def test_pcb_and_lipo_keep_all_model_fields(self) -> None:
        required = {
            "pcb_board_x", "pcb_board_y", "pcb_board_z", "pcb_board_w", "pcb_board_l",
            "pcb_board_th", "pcb_components_bottom_h", "pcb_components_top_h",
            "pcb_zone_top_enabled", "pcb_zone_top_h", "pcb_zone_top_margin",
            "pcb_post_edge_margin", "front_connector_overhang", "back_connector_overhang",
            "front_connector_target_gap", "back_connector_target_gap",
            "pcb_edge_holder_1_x", "pcb_edge_holder_1_y", "pcb_edge_holder_1_z",
            "pcb_edge_holder_2_x", "pcb_edge_holder_2_y", "pcb_edge_holder_2_z",
            "pcb_edge_holder_len", "pcb_edge_holder_depth", "pcb_edge_holder_slot_h",
            "pcb_edge_holder_wall", "pcb_edge_holder_lip",
            "battery_lipo_enabled", "battery_lipo_x", "battery_lipo_y",
            "battery_lipo_w", "battery_lipo_l", "battery_lipo_h", "battery_lipo_clearance",
            "battery_lipo_auto_raise_pcb", "battery_lipo_tray_enabled", "battery_lipo_tray_wall",
            "battery_lipo_tray_h", "battery_lipo_tray_gap", "battery_lipo_tray_end_stops",
            "battery_lipo_wire_channel", "battery_lipo_wire_channel_w", "battery_lipo_wire_channel_l",
            "battery_lipo_wire_channel_side", "battery_lipo_top_clips_enabled",
            "battery_lipo_top_clip_w", "battery_lipo_top_clip_d", "battery_lipo_top_clip_th",
            "battery_lipo_top_clip_z_gap", "battery_lipo_hatch_enabled", "battery_lipo_hatch_margin",
            "battery_lipo_hatch_cover_th", "battery_lipo_print_membrane_enabled",
            "battery_lipo_print_membrane_th", "battery_lipo_hatch_lip_h", "battery_lipo_hatch_lip_gap",
            "battery_lipo_hatch_screw_enabled", "battery_lipo_hatch_screw_d",
            "battery_lipo_pocket_enabled", "battery_lipo_pocket_wall", "battery_lipo_pocket_h",
            "battery_lipo_pocket_gap", "battery_lipo_pocket_wire_holes",
            "battery_lipo_pocket_wire_hole_d", "battery_lipo_pocket_wire_hole_spacing",
            "battery_lipo_pocket_wire_hole_side",
        }
        missing = sorted(required - set(self.app.entries))
        self.assertEqual(missing, [])

    def test_top_level_pcb_lipo_grids_do_not_overlap(self) -> None:
        for frame in self.app.tab_pcb.winfo_children():
            _assert_no_grid_overlap(self, frame)
        for frame in self.app.tab_lipo.winfo_children():
            _assert_no_grid_overlap(self, frame)


if __name__ == "__main__":
    unittest.main()
