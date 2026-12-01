# -*- coding: utf-8 -*-
"""FIX278W1500 — asystent projektowania obudowy.

Profile PCB i drukarki, SMART CASE, presety wymiarów oraz szybkie
narzędzia kontroli ścian i narożników.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import messagebox as messagebox

def _impl_get_pcb_component_profiles(self):
    """Gotowe wymiary startowe popularnych płytek.

    Wymiary modułów-klonów mogą się nieznacznie różnić, dlatego po użyciu
    profilu wszystkie wartości pozostają normalnie edytowalne.
    """
    return {
        "Własne wymiary": None,
        "ESP32 DevKit V1 (typ.)": {"w": 30.0, "l": 55.0, "th": 1.6, "zone": 12.0, "margin": 1.0},
        "ESP32-C3 SuperMini (typ.)": {"w": 18.0, "l": 22.5, "th": 1.6, "zone": 6.0, "margin": 1.0},
        "ESP32-S3 SuperMini (typ.)": {"w": 18.0, "l": 25.5, "th": 1.6, "zone": 6.5, "margin": 1.0},
        "Arduino Nano (typ.)": {"w": 18.0, "l": 45.0, "th": 1.6, "zone": 9.0, "margin": 1.0},
        "Raspberry Pi Pico (typ.)": {"w": 21.0, "l": 51.0, "th": 1.0, "zone": 4.5, "margin": 1.0},
        "Wemos D1 mini (typ.)": {"w": 25.6, "l": 34.2, "th": 1.6, "zone": 9.0, "margin": 1.0},
        "Moduł 30 × 50 mm": {"w": 30.0, "l": 50.0, "th": 1.6, "zone": 10.0, "margin": 1.0},
        "Moduł 50 × 70 mm": {"w": 50.0, "l": 70.0, "th": 1.6, "zone": 12.0, "margin": 1.0},
    }


def _impl_apply_pcb_component_profile(self):
    """Wpisuje wymiary profilu do istniejących pól jako jedną operację Cofnij."""
    name = str(self.pcb_component_profile_var.get() or "").strip()
    profile = self.get_pcb_component_profiles().get(name)
    if not profile:
        self.pcb_component_status_var.set("PCB: własne wymiary")
        return
    before = self.make_project_snapshot()
    values = {
        "pcb_board_enabled": 1,
        "pcb_board_w": profile["w"],
        "pcb_board_l": profile["l"],
        "pcb_board_th": profile["th"],
        "pcb_zone_top_enabled": 1,
        "pcb_zone_top_h": profile["zone"],
        "pcb_zone_top_margin": profile["margin"],
    }
    changed = False
    for key, value in values.items():
        entry = self.entries.get(key)
        if entry is not None:
            old = str(entry.get()).strip()
            self.set_entry_value(key, value)
            changed = changed or (str(entry.get()).strip() != old)
        elif key == "pcb_board_enabled":
            old = int(self.pcb_board_enabled_var.get())
            self.pcb_board_enabled_var.set(int(value))
            changed = changed or old != int(value)
    if changed:
        self.push_undo_snapshot(before, f"profil PCB: {name}")
        self.update_top_status_bar()
        self.draw_preview()
    self.pcb_component_status_var.set(f"PCB: {name}")


def _impl_show_pcb_component_profile_details(self):
    """Pokazuje wymiary profilu przed wpisaniem ich do projektu."""
    name = str(self.pcb_component_profile_var.get() or "").strip()
    profile = self.get_pcb_component_profiles().get(name)
    if not profile:
        messagebox.showinfo(
            "Biblioteka PCB",
            "Wybierz gotową płytkę z listy.\n\nWymiary profili są wartościami typowymi; przed drukiem porównaj je z własnym modułem."
        )
        return
    total_zone = float(profile["zone"]) + float(profile["margin"])
    messagebox.showinfo(
        "Biblioteka PCB",
        f"{name}\n\n"
        f"Szerokość: {profile['w']:.1f} mm\n"
        f"Długość: {profile['l']:.1f} mm\n"
        f"Grubość płytki: {profile['th']:.1f} mm\n"
        f"Elementy nad PCB: {profile['zone']:.1f} mm\n"
        f"Margines bezpieczeństwa: {profile['margin']:.1f} mm\n"
        f"Łączna strefa nad PCB: {total_zone:.1f} mm\n\n"
        "Po zastosowaniu wszystkie wartości można ręcznie poprawić i cofnąć jednym kliknięciem Cofnij."
    )


def _impl_get_printer_tolerance_profiles(self):
    """Zwraca gotowe profile wpisujące wartości do istniejących parametrów.

    Profile nie dodają ukrytych korekt w generatorze. Po zastosowaniu
    użytkownik widzi normalne wartości w polach projektu i może je dalej
    ręcznie zmieniać.
    """
    return {
        "Precyzyjny / kalibrowany": {
            "lid_gap": 0.20, "panel_clearance": 0.15,
            "battery_lipo_hatch_lip_gap": 0.15, "clearance": 0.15,
            "body_snap_clearance": 0.15, "pcb_clip_clearance": 0.20,
            "panel_press_tab_clearance": 0.15,
        },
        "PLA standard": {
            "lid_gap": 0.30, "panel_clearance": 0.25,
            "battery_lipo_hatch_lip_gap": 0.25, "clearance": 0.25,
            "body_snap_clearance": 0.25, "pcb_clip_clearance": 0.30,
            "panel_press_tab_clearance": 0.25,
        },
        "PETG standard": {
            "lid_gap": 0.40, "panel_clearance": 0.35,
            "battery_lipo_hatch_lip_gap": 0.35, "clearance": 0.30,
            "body_snap_clearance": 0.35, "pcb_clip_clearance": 0.40,
            "panel_press_tab_clearance": 0.35,
        },
        "ABS / ASA standard": {
            "lid_gap": 0.45, "panel_clearance": 0.40,
            "battery_lipo_hatch_lip_gap": 0.40, "clearance": 0.35,
            "body_snap_clearance": 0.40, "pcb_clip_clearance": 0.45,
            "panel_press_tab_clearance": 0.40,
        },
        "Luźny montaż testowy": {
            "lid_gap": 0.60, "panel_clearance": 0.50,
            "battery_lipo_hatch_lip_gap": 0.50, "clearance": 0.45,
            "body_snap_clearance": 0.50, "pcb_clip_clearance": 0.55,
            "panel_press_tab_clearance": 0.50,
        },
    }


def _impl_apply_printer_tolerance_profile(self):
    """Wpisuje profil do pól projektu jako jedną operację Cofnij."""
    name = str(self.printer_tolerance_profile_var.get() or "").strip()
    profile = self.get_printer_tolerance_profiles().get(name)
    if not profile:
        self.printer_tolerance_status_var.set("Tolerancje: wybierz profil")
        return
    before = self.make_project_snapshot()
    changed = []
    for key, value in profile.items():
        var = self.vars.get(key)
        if var is None:
            continue
        old = str(var.get())
        text = f"{float(value):.2f}".rstrip("0").rstrip(".")
        if old != text:
            var.set(text)
            changed.append(key)
    if changed:
        self.push_undo_snapshot(before, f"profil tolerancji: {name}")
        self.update_top_status_bar()
        self.draw_preview()
        self.printer_tolerance_status_var.set(f"Tolerancje: {name}")
    else:
        self.printer_tolerance_status_var.set(f"Tolerancje: {name} (już ustawione)")


def _impl_show_printer_tolerance_profile_details(self):
    """Pokazuje dokładne wartości wybranego profilu przed zastosowaniem."""
    name = str(self.printer_tolerance_profile_var.get() or "").strip()
    profile = self.get_printer_tolerance_profiles().get(name)
    if not profile:
        messagebox.showinfo("Profile tolerancji", "Wybierz gotowy profil z listy.")
        return
    labels = {
        "lid_gap": "Luz pokrywki",
        "panel_clearance": "Luz montażowy panelu",
        "battery_lipo_hatch_lip_gap": "Luz klapki LiPo",
        "clearance": "Korekta otworów",
        "body_snap_clearance": "Luz zatrzasków LID",
        "pcb_clip_clearance": "Luz zatrzasków PCB",
        "panel_press_tab_clearance": "Luz wypustek panelu",
    }
    lines = [name, "", "Po kliknięciu Zastosuj zostaną wpisane:"]
    for key, value in profile.items():
        lines.append(f"• {labels.get(key, key)}: {value:.2f} mm")
    lines += ["", "Wszystkie zmiany można cofnąć jednym kliknięciem Cofnij."]
    messagebox.showinfo("Profil tolerancji drukarki", "\n".join(lines))


def _impl__smart_case_material_defaults(self):
    material = str(self.material_var.get() if hasattr(self, "material_var") else "PLA").upper()
    profile = str(self.smart_case_profile_var.get() or "ZRÓWNOWAŻONY").upper()
    base = {
        "PLA":  {"wall": 2.4, "panel_gap": 0.35, "joint_gap": 0.25, "snap_gap": 0.18},
        "PETG": {"wall": 2.6, "panel_gap": 0.45, "joint_gap": 0.30, "snap_gap": 0.22},
        "ABS":  {"wall": 3.0, "panel_gap": 0.50, "joint_gap": 0.30, "snap_gap": 0.22},
        "ASA":  {"wall": 3.0, "panel_gap": 0.50, "joint_gap": 0.30, "snap_gap": 0.22},
        "TPU":  {"wall": 2.8, "panel_gap": 0.60, "joint_gap": 0.40, "snap_gap": 0.30},
    }.get(material, {"wall": 2.6, "panel_gap": 0.45, "joint_gap": 0.30, "snap_gap": 0.22})
    factor = {"KOMPAKTOWY": 0.88, "ZRÓWNOWAŻONY": 1.0, "WYTRZYMAŁY": 1.22}.get(profile, 1.0)
    side_margin = {"KOMPAKTOWY": 0.7, "ZRÓWNOWAŻONY": 1.0, "WYTRZYMAŁY": 1.5}.get(profile, 1.0)
    top_margin = {"KOMPAKTOWY": 1.5, "ZRÓWNOWAŻONY": 2.5, "WYTRZYMAŁY": 4.0}.get(profile, 2.5)
    return {
        "wall": round(base["wall"] * factor, 2),
        "panel_gap": base["panel_gap"],
        "joint_gap": base["joint_gap"],
        "snap_gap": base["snap_gap"],
        "side_margin": side_margin,
        "top_margin": top_margin,
    }


def _impl_calculate_smart_case_plan(self):
    """FIX270Z: wylicza bezpieczny plan, w tym minimalne ściany panelowe."""
    d = self._smart_case_material_defaults()
    pcb_w = self.get_entry_float("pcb_board_w", 0)
    pcb_l = self.get_entry_float("pcb_board_l", 0)
    pcb_z = self.get_entry_float("pcb_board_z", 0)
    pcb_th = self.get_entry_float("pcb_board_th", 1.6)
    top_h = self.get_entry_float("pcb_components_top_h", 0)
    bottom_h = self.get_entry_float("pcb_components_bottom_h", 0)
    wall = d["wall"]
    profile = str(self.smart_case_profile_var.get() or "ZRÓWNOWAŻONY").upper()
    panel_th = {"KOMPAKTOWY": 1.5, "ZRÓWNOWAŻONY": 2.0, "WYTRZYMAŁY": 2.4}.get(profile, 2.0)
    keep_wall = max(1.2, round(wall * 0.4, 2))
    # FIX270Z: ściana z panelem wpuszczanym od przodu musi pomieścić
    # cały panel, zachować minimalną ściankę za wpustem i niewielki zapas CGAL/druku.
    panel_wall_safety = {"KOMPAKTOWY": 0.10, "ZRÓWNOWAŻONY": 0.20, "WYTRZYMAŁY": 0.30}.get(profile, 0.20)
    panel_wall_min = round(panel_th + keep_wall + panel_wall_safety, 2)
    current_front_wall = self.get_entry_float("wall_front", wall)
    current_back_wall = self.get_entry_float("wall_back", wall)
    front_panel_on = bool(getattr(self, "front_panel_enabled_var", tk.IntVar(value=0)).get())
    back_panel_on = bool(getattr(self, "back_panel_enabled_var", tk.IntVar(value=0)).get())
    front_wall = max(wall, current_front_wall, panel_wall_min if front_panel_on else wall)
    back_wall = max(wall, current_back_wall, panel_wall_min if back_panel_on else wall)
    target_w = round(pcb_w + 2*d["side_margin"] + 2*wall, 2)
    # Długość bazowa daje luz z przodu/tyłu; dokładny offset złączy przelicza istniejący automat.
    target_l = round(pcb_l + 2*d["side_margin"] + front_wall + back_wall, 2)
    min_h = round(max(pcb_z + pcb_th + top_h + d["top_margin"] + self.get_entry_float("shell_upper_top_th", 2.4), 20.0), 2)
    snap_d = {"KOMPAKTOWY": 1.6, "ZRÓWNOWAŻONY": 2.0, "WYTRZYMAŁY": 2.4}.get(profile, 2.0)
    snap_proj = {"KOMPAKTOWY": 0.35, "ZRÓWNOWAŻONY": 0.45, "WYTRZYMAŁY": 0.50}.get(profile, 0.45)
    values = {
        "wall_front": front_wall, "wall_back": back_wall, "wall_left": wall, "wall_right": wall,
        "case_w": max(self.get_entry_float("case_w", target_w), target_w),
        "case_l": max(self.get_entry_float("case_l", target_l), target_l),
        "case_h": max(self.get_entry_float("case_h", min_h), min_h),
        "panel_th": panel_th, "panel_clearance": d["panel_gap"],
        "shell_joint_h": 2.0 if str(self.smart_case_profile_var.get()).upper() != "WYTRZYMAŁY" else 2.5,
        "shell_joint_th": 1.2 if str(self.smart_case_profile_var.get()).upper() != "WYTRZYMAŁY" else 1.4,
        "shell_joint_clearance": d["joint_gap"],
        "shell_snap_d": snap_d, "shell_snap_projection": snap_proj, "shell_snap_clearance": d["snap_gap"],
        "panel_recess_keep_wall": keep_wall,
    }
    # Blokady użytkownika.
    if self.smart_case_lock_case_w_var.get(): values.pop("case_w", None)
    if self.smart_case_lock_case_l_var.get(): values.pop("case_l", None)
    if self.smart_case_lock_case_h_var.get(): values.pop("case_h", None)
    return values


def _impl_show_smart_case_plan(self):
    values = self.calculate_smart_case_plan()
    labels = {
        "case_w":"Szerokość obudowy", "case_l":"Długość obudowy", "case_h":"Wysokość obudowy",
        "wall_front":"Ściana FRONT", "wall_back":"Ściana BACK", "wall_left":"Ściana LEFT", "wall_right":"Ściana RIGHT",
        "panel_th":"Grubość panelu", "panel_clearance":"Luz montażowy panelu", "shell_joint_h":"Wysokość pióra i rowka",
        "shell_joint_th":"Grubość pióra", "shell_joint_clearance":"Luz pióro–rowek", "shell_snap_d":"Ø wypustki klik",
        "shell_snap_projection":"Wysunięcie wypustki zatrzasku", "shell_snap_clearance":"Luz gniazda wypustki",
        "panel_recess_keep_wall":"Minimalna ścianka za wpustem",
    }
    lines=[f"TRYB: {self.smart_case_mode_var.get()} | PROFIL: {self.smart_case_profile_var.get()}", "", "Planowane wartości:"]
    for k,v in values.items():
        old=self.get_entry_float(k, v)
        marker="=" if abs(old-float(v))<0.001 else "→"
        lines.append(f"• {labels.get(k,k)}: {old:g} {marker} {float(v):g} mm")
    lines += ["", "Otwory złączy nie są przesuwane. Po zastosowaniu program może powiększyć obudowę i przeliczyć pozycję PCB."]
    text="\n".join(lines)
    self.smart_case_plan_var.set(text)
    try:
        self.smart_case_plan_text.configure(state="normal")
        self.smart_case_plan_text.delete("1.0","end")
        self.smart_case_plan_text.insert("1.0",text)
        self.smart_case_plan_text.configure(state="disabled")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return values


def _impl_apply_smart_case_plan(self, fast=False):
    values=self.show_smart_case_plan()
    title="FAST SPEED CASE" if fast else "SMART CASE"
    question=("Zastosować automatycznie wszystkie proponowane ustawienia?" if fast else
              "Zastosować pokazany plan? Otwory złączy i wymiary PCB pozostaną bez zmian.")
    if not messagebox.askyesno(title, question): return
    try:
        for k,v in values.items(): self.set_entry_value(k,v)
        if hasattr(self,"front_panel_near_pcb_var") and bool(getattr(self,"front_panel_enabled_var",tk.IntVar(value=0)).get()): self.front_panel_near_pcb_var.set(1)
        if hasattr(self,"back_panel_near_pcb_var") and bool(getattr(self,"back_panel_enabled_var",tk.IntVar(value=0)).get()): self.back_panel_near_pcb_var.set(1)
        if hasattr(self,"connector_offset_auto_var"): self.connector_offset_auto_var.set(1)
        try: self.apply_connector_panel_offset_from_main()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.schedule_preview_update(delay=50, live=False)
        self.write_log(f"OK: {title} zastosował bezpieczne ustawienia profilu {self.smart_case_profile_var.get()}. Otwory złączy nie zostały przesunięte.")
        if fast:
            self.after(200, self.run_project_audit_log)
        messagebox.showinfo(title, "Ustawienia zastosowane. Sprawdź podgląd i uruchom Audyt projektu.")
    except Exception as e:
        self.log_exception("apply_smart_case_plan",e)
        messagebox.showerror(title,f"Nie udało się zastosować planu:\n{e}")


def _impl_update_case_dimension_summary(self):
    """FIX238F: aktualizuje krótkie podsumowanie wymiarów obudowy.

    Pokazuje wymiary wewnętrzne wynikające z aktualnych pól oraz prostą
    kontrolę, czy grubości ścian nie zabierają całego światła obudowy.
    """
    try:
        if not hasattr(self, "case_dimension_summary_var"):
            return
        cw = self.get_entry_float("case_w", 0)
        cl = self.get_entry_float("case_l", 0)
        ch = self.get_entry_float("case_h", 0)
        wf = self.get_entry_float("wall_front", 0)
        wb = self.get_entry_float("wall_back", 0)
        wl = self.get_entry_float("wall_left", 0)
        wr = self.get_entry_float("wall_right", 0)
        bottom = self.get_entry_float("bottom", 0)
        inner_w = cw - wl - wr
        inner_l = cl - wf - wb
        inner_h = ch - bottom
        if inner_w <= 0 or inner_l <= 0 or inner_h <= 0:
            msg = (
                "Wewnętrzne: BŁĄD — ściany/dno są za duże dla wymiarów obudowy "
                f"(X={inner_w:.1f}, Y={inner_l:.1f}, Z={inner_h:.1f} mm)."
            )
        else:
            msg = (
                f"Wewnętrzne: X={inner_w:.1f} mm  Y={inner_l:.1f} mm  Z≈{inner_h:.1f} mm  | "
                f"zewn.: {cw:.1f}×{cl:.1f}×{ch:.1f} mm"
            )
        self.case_dimension_summary_var.set(msg)
    except Exception:
        try:
            self.case_dimension_summary_var.set("Wewnętrzne: —")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _impl_apply_case_size_preset(self, preset_name):
    """FIX238F: szybkie ustawienia startowych rozmiarów obudowy."""
    presets = {
        "small": {
            "label": "Mała",
            "case_w": 60, "case_l": 40, "case_h": 20,
            "wall_front": 2.4, "wall_back": 2.4, "wall_left": 2.4, "wall_right": 2.4,
            "bottom": 2.0, "lid_th": 2.0, "corner_r": 3.0,
        },
        "medium": {
            "label": "Średnia",
            "case_w": 80, "case_l": 55, "case_h": 28,
            "wall_front": 2.4, "wall_back": 2.4, "wall_left": 2.4, "wall_right": 2.4,
            "bottom": 2.2, "lid_th": 2.4, "corner_r": 4.0,
        },
        "tm5400": {
            "label": "TM5400",
            "case_w": 110, "case_l": 70, "case_h": 35,
            "wall_front": 2.6, "wall_back": 2.6, "wall_left": 2.6, "wall_right": 2.6,
            "bottom": 2.4, "lid_th": 2.4, "corner_r": 5.0,
        },
    }
    try:
        p = presets.get(str(preset_name), presets["medium"])
        if hasattr(self, "case_shape"):
            self.case_shape.set("prostokątna")
        if hasattr(self, "corner_style"):
            self.corner_style.set("round")
        for key, value in p.items():
            if key == "label":
                continue
            if key in self.entries:
                self.set_entry_value(key, value)
        self.update_case_dimension_summary()
        self.schedule_preview_update()
        self.write_log(f"Obudowa: zastosowano szybki rozmiar {p.get('label', preset_name)}.")
    except Exception as e:
        messagebox.showerror("Błąd szybkiej obudowy", str(e))


def _impl_focus_lid_thickness_field(self):
    """Przełącza do zakładki Obudowa i zaznacza pole Grubość pokrywy."""
    try:
        self.select_app_tab("tab_case")
        entry = self.entries.get("lid_th")
        if entry is not None:
            entry.focus_set()
            entry.selection_range(0, "end")
        self.write_log("Pole 'Grubość pokrywy' jest w zakładce Obudowa / Wymiary podstawowe.")
    except Exception as e:
        messagebox.showerror("Błąd przejścia", str(e))


def _impl_set_all_walls(self, value):
    """Ustawia jedną grubość dla wszystkich ścian bocznych."""
    for key in ["wall_front", "wall_back", "wall_left", "wall_right"]:
        self.entries[key].delete(0, "end")
        self.entries[key].insert(0, value)
    self.update_case_dimension_summary()
    self.draw_preview()
    self.write_log(f"Obudowa: ustawiono wszystkie ściany na {value} mm.")


def _impl_copy_front_wall_to_back(self):
    """FIX238F: kopiuje grubość ściany przedniej na tylną."""
    try:
        value = self.entries["wall_front"].get().strip() or "2.4"
        self.set_entry_value("wall_back", value)
        self.update_case_dimension_summary()
        self.draw_preview()
        self.write_log("Obudowa: wyrównano ściany front/back według ściany przedniej.")
    except Exception as e:
        messagebox.showerror("Błąd ścian", str(e))


def _impl_copy_left_wall_to_right(self):
    """FIX238F: kopiuje grubość ściany lewej na prawą."""
    try:
        value = self.entries["wall_left"].get().strip() or "2.4"
        self.set_entry_value("wall_right", value)
        self.update_case_dimension_summary()
        self.draw_preview()
        self.write_log("Obudowa: wyrównano ściany lewa/prawa według ściany lewej.")
    except Exception as e:
        messagebox.showerror("Błąd ścian", str(e))


def _impl_set_corner_quick(self, style, radius):
    """FIX238F: szybkie ustawienie typu i promienia narożnika."""
    try:
        if hasattr(self, "corner_style"):
            self.corner_style.set(str(style))
        self.set_entry_value("corner_r", radius)
        self.draw_preview()
        self.write_log(f"Obudowa: narożniki ustawione na {style}, wartość {radius} mm.")
    except Exception as e:
        messagebox.showerror("Błąd narożników", str(e))


def _impl_show_case_dimension_check(self):
    """FIX238F: pokazuje prosty raport kontroli wymiarów obudowy."""
    try:
        cw = self.get_entry_float("case_w", 0)
        cl = self.get_entry_float("case_l", 0)
        ch = self.get_entry_float("case_h", 0)
        wf = self.get_entry_float("wall_front", 0)
        wb = self.get_entry_float("wall_back", 0)
        wl = self.get_entry_float("wall_left", 0)
        wr = self.get_entry_float("wall_right", 0)
        bottom = self.get_entry_float("bottom", 0)
        lid = self.get_entry_float("lid_th", 0)
        inner_w = cw - wl - wr
        inner_l = cl - wf - wb
        inner_h = ch - bottom
        warnings = []
        if inner_w <= 0 or inner_l <= 0 or inner_h <= 0:
            warnings.append("BŁĄD: grubości zabierają całe światło obudowy.")
        if min(wf, wb, wl, wr, bottom, lid) <= 0:
            warnings.append("BŁĄD: jedna z grubości jest równa 0 lub mniejsza.")
        if min(wf, wb, wl, wr) < 1.2:
            warnings.append("UWAGA: bardzo cienka ścianka — może być słaba w druku FDM.")
        if max(wf, wb, wl, wr) > 5.0:
            warnings.append("UWAGA: bardzo gruba ścianka — większy czas druku i skurcz materiału.")
        if not warnings:
            warnings.append("OK: podstawowe wymiary wyglądają poprawnie.")
        msg = (
            f"Zewnętrzne: X={cw:.1f}  Y={cl:.1f}  Z={ch:.1f} mm\n"
            f"Wewnętrzne: X={inner_w:.1f}  Y={inner_l:.1f}  Z≈{inner_h:.1f} mm\n"
            f"Ściany: F={wf:.1f}  B={wb:.1f}  L={wl:.1f}  P={wr:.1f} mm\n"
            f"Dno={bottom:.1f} mm, pokrywa={lid:.1f} mm\n\n"
            + "\n".join(warnings)
        )
        self.update_case_dimension_summary()
        messagebox.showinfo("Kontrola obudowy", msg)
        self.write_log("Obudowa: wykonano kontrolę wymiarów.")
    except Exception as e:
        messagebox.showerror("Błąd kontroli obudowy", str(e))


class CaseDesignAssistantController:
    """Obsługuje profile, inteligentne wymiarowanie i kontrolę obudowy."""

    def __init__(self, app):
        self.app = app
        # R9.11C: symbole aplikacji wiąże jawny port (app_symbols w nagłówku).
        from caselab_runtime.app_port import ensure_app_symbols_bound

        ensure_app_symbols_bound(app)

    def get_pcb_component_profiles(self):
        return _impl_get_pcb_component_profiles(self.app)

    def apply_pcb_component_profile(self):
        return _impl_apply_pcb_component_profile(self.app)

    def show_pcb_component_profile_details(self):
        return _impl_show_pcb_component_profile_details(self.app)

    def get_printer_tolerance_profiles(self):
        return _impl_get_printer_tolerance_profiles(self.app)

    def apply_printer_tolerance_profile(self):
        return _impl_apply_printer_tolerance_profile(self.app)

    def show_printer_tolerance_profile_details(self):
        return _impl_show_printer_tolerance_profile_details(self.app)

    def _smart_case_material_defaults(self):
        return _impl__smart_case_material_defaults(self.app)

    def calculate_smart_case_plan(self):
        return _impl_calculate_smart_case_plan(self.app)

    def show_smart_case_plan(self):
        return _impl_show_smart_case_plan(self.app)

    def apply_smart_case_plan(self, fast=False):
        return _impl_apply_smart_case_plan(self.app, fast)

    def update_case_dimension_summary(self):
        return _impl_update_case_dimension_summary(self.app)

    def apply_case_size_preset(self, preset_name):
        return _impl_apply_case_size_preset(self.app, preset_name)

    def focus_lid_thickness_field(self):
        return _impl_focus_lid_thickness_field(self.app)

    def set_all_walls(self, value):
        return _impl_set_all_walls(self.app, value)

    def copy_front_wall_to_back(self):
        return _impl_copy_front_wall_to_back(self.app)

    def copy_left_wall_to_right(self):
        return _impl_copy_left_wall_to_right(self.app)

    def set_corner_quick(self, style, radius):
        return _impl_set_corner_quick(self.app, style, radius)

    def show_case_dimension_check(self):
        return _impl_show_case_dimension_check(self.app)

