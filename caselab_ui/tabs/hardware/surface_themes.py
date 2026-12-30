"""Zestawy tematyczne, tapety, nity, pancerz krawędzi, panele, motywy obudowy i uchylny TFT.

R9.12I: wydzielone z caselab_ui/tabs/hardware_tabs.py bez zmian logiki.
Funkcje z argumentem ``self`` instaluje w CaseLabApp
hardware_tabs.install_hardware_tab_methods.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)

from caselab_ui.tabs.hardware._common import (  # noqa: F401
    SurfaceObstacle,
    WallpaperElement,
    edge_armor_body_corner_segments,
    edge_armor_lid_keepouts,
    edge_armor_style_defaults,
    enclosure_selector_default_motif,
    enclosure_selector_default_style,
    enclosure_selector_motif_description,
    enclosure_selector_motif_names,
    enclosure_selector_preset_description,
    enclosure_selector_preset_names,
    enclosure_selector_resolve,
    enclosure_selector_style_description,
    enclosure_selector_style_names,
    enclosure_theme_default_variant,
    enclosure_theme_names,
    enclosure_theme_summary,
    enclosure_theme_variants,
    filter_elements_against_obstacles,
    fit_tilting_display_spec_to_surface,
    generate_wallpaper_elements,
    make_edge_armor_config,
    make_panel_seam_config,
    messagebox,
    normalize_enclosure_theme_selection,
    normalize_tilting_display_spec,
    panel_seam_body_keepouts,
    panel_seam_style_defaults,
    riveted_theme_profile,
    tilting_display_summary,
)

def get_hole_case_theme_kits(self, style="Wszystkie"):
    """W1745N: zwróć kompletne motywy obudowy LID/FRONT/BACK/SIDE.

    Zestaw jest uznany za kompletny dopiero wtedy, gdy biblioteka ma wszystkie
    cztery role. Dzięki temu przycisk nie oferuje połowicznego motywu.
    """
    wanted = str(style or "Wszystkie").strip().upper()
    roles_by_theme = {}
    for _name, preset in self.get_hole_presets().items():
        role = str(preset.get("case_kit_role", "") or "").strip().lower()
        theme = str(preset.get("design_theme", "") or "").strip().upper()
        family = str(preset.get("style_family", "") or "").strip().upper()
        if role not in {"lid", "front", "back", "side"} or not theme:
            continue
        if wanted != "WSZYSTKIE" and family != wanted:
            continue
        roles_by_theme.setdefault(theme, set()).add(role)
    complete = {theme for theme, roles in roles_by_theme.items() if {"lid", "front", "back", "side"}.issubset(roles)}
    preferred = [
        "CLEAN FLOW", "CLEAN EDGE",
        "INDUSTRIAL X", "INDUSTRIAL RIVET",
        "CYBER HEX", "CYBER CIRCUIT",
        "RETRO RADIO", "RETRO METER",
    ]
    ordered = [x for x in preferred if x in complete]
    ordered.extend(sorted(complete - set(ordered), key=str.casefold))
    return ordered

def get_hole_case_theme_kit_components(self, theme):
    """Zwróć mapę role -> nazwa presetu dla wybranego zestawu."""
    wanted = str(theme or "").strip().upper()
    result = {}
    for name, preset in self.get_hole_presets().items():
        if str(preset.get("design_theme", "") or "").strip().upper() != wanted:
            continue
        role = str(preset.get("case_kit_role", "") or "").strip().lower()
        if role in {"lid", "front", "back", "side"}:
            result.setdefault(role, name)
    return result

def refresh_case_theme_kit_values(self):
    if not hasattr(self, "hole_case_theme_kit"):
        return
    style = self.hole_preset_style.get() if hasattr(self, "hole_preset_style") else "Wszystkie"
    values = self.get_hole_case_theme_kits(style)
    current = self.hole_case_theme_kit.get()
    self.hole_case_theme_kit["values"] = values
    if current not in values:
        selected_theme = self.hole_preset_theme.get() if hasattr(self, "hole_preset_theme") else ""
        self.hole_case_theme_kit.set(selected_theme if selected_theme in values else (values[0] if values else ""))

def on_case_theme_kit_changed(self, event=None):
    """Synchronizuj wybór zestawu z filtrami Styl/Motyw biblioteki."""
    theme = self.hole_case_theme_kit.get() if hasattr(self, "hole_case_theme_kit") else ""
    if not theme:
        return
    components = self.get_hole_case_theme_kit_components(theme)
    first_name = next(iter(components.values()), "")
    preset = self.get_hole_presets().get(first_name, {}) if first_name else {}
    family = str(preset.get("style_family", "") or "").strip().upper()
    if family and hasattr(self, "hole_preset_style"):
        self.hole_preset_style.set(family)
        self.refresh_hole_preset_theme_values()
    if hasattr(self, "hole_preset_theme") and theme in self.get_hole_preset_themes(family or "Wszystkie"):
        self.hole_preset_theme.set(theme)
    cfg = self._hole_preset_ui_config()
    cfg["case_theme_kit"] = theme
    try:
        self.save_app_config()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.refresh_hole_preset_list(keep_current=True)

def _set_hole_position_fields_for_case_kit(self, wall):
    """Ustaw środek wybranej ściany jako kotwicę gotowego zestawu."""
    try:
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
    except Exception:
        case_h = 0.0
    wall = str(wall or "lid").strip().lower()
    x = 0.0
    y = 0.0
    z = case_h / 2.0 if wall in {"front", "back", "left", "right"} else 0.0
    try:
        self.hole_wall.set(wall)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for widget_name, value in (("hole_x", x), ("hole_y", y), ("hole_z", z)):
        widget = getattr(self, widget_name, None)
        if widget is None:
            continue
        try:
            widget.delete(0, "end")
            widget.insert(0, f"{value:g}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

def _case_theme_kit_surface_size(self, wall):
    """Zwróć (szerokość, wysokość) użyteczną dla wskazanej ściany."""
    def ev(name):
        try:
            return max(float(self.get_entry_float(name, 0.0)), 0.0)
        except Exception:
            return 0.0
    case_w, case_l, case_h = ev("case_w"), ev("case_l"), ev("case_h")
    wall = str(wall or "").lower()
    if wall == "lid":
        return case_w, case_l
    if wall in {"front", "back"}:
        return case_w, case_h
    if wall in {"left", "right"}:
        return case_l, case_h
    return 0.0, 0.0

def case_theme_kit_component_fits(self, preset_name, wall):
    """Sprawdź prostą kopertę bezpieczeństwa przed automatycznym wstawieniem."""
    preset = self.get_hole_presets().get(preset_name, {}) or {}
    surf_w, surf_h = self._case_theme_kit_surface_size(wall)
    try:
        need_w = float(preset.get("case_kit_min_w", preset.get("w", 0.0)) or 0.0)
        need_h = float(preset.get("case_kit_min_h", preset.get("h", 0.0)) or 0.0)
    except Exception:
        return False
    if surf_w <= 0.0 or surf_h <= 0.0:
        return False
    return need_w <= surf_w + 1e-9 and need_h <= surf_h + 1e-9

def add_selected_case_theme_kit(self):
    """W1745N: dodaj spójny motyw na LID/FRONT/BACK oraz obie ściany boczne.

    Wszystkie części trafiają do jednej operacji Undo. Istniejących otworów nie
    usuwamy; zestaw jest wyśrodkowany na każdej zaznaczonej ścianie.
    """
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed dodaniem zestawu.", parent=self)
        return False
    theme = self.hole_case_theme_kit.get().strip() if hasattr(self, "hole_case_theme_kit") else ""
    if not theme:
        messagebox.showwarning("Brak zestawu", "Wybierz gotowy motyw obudowy.", parent=self)
        return False
    components = self.get_hole_case_theme_kit_components(theme)
    if not {"lid", "front", "back", "side"}.issubset(components):
        messagebox.showwarning("Niepełny zestaw", f"Motyw {theme} nie ma kompletu LID/FRONT/BACK/SIDE.", parent=self)
        return False

    targets = []
    if bool(getattr(self, "case_kit_use_lid", None).get() if hasattr(self, "case_kit_use_lid") else True):
        targets.append(("lid", components["lid"]))
    if bool(getattr(self, "case_kit_use_front", None).get() if hasattr(self, "case_kit_use_front") else True):
        targets.append(("front", components["front"]))
    if bool(getattr(self, "case_kit_use_back", None).get() if hasattr(self, "case_kit_use_back") else True):
        targets.append(("back", components["back"]))
    if bool(getattr(self, "case_kit_use_sides", None).get() if hasattr(self, "case_kit_use_sides") else True):
        targets.extend([("left", components["side"]), ("right", components["side"])])
    if not targets:
        messagebox.showwarning("Brak ścian", "Zaznacz co najmniej jedną ścianę zestawu.", parent=self)
        return False

    skipped = [(wall, name) for wall, name in targets if not self.case_theme_kit_component_fits(name, wall)]
    ready = [(wall, name) for wall, name in targets if self.case_theme_kit_component_fits(name, wall)]
    if not ready:
        messagebox.showwarning("Zestaw za duży", "Wybrany motyw nie mieści się na żadnej zaznaczonej ścianie tej obudowy.", parent=self)
        return False

    # W1745N: budujemy wszystkie części przy użyciu sprawdzonego kodu presetu,
    # ale przechwytujemy commit. Dopiero na końcu wysyłamy cały zestaw jednym
    # project_controller.add_holes(), więc TransactionManager tworzy dokładnie
    # jeden wpis Undo dla LID/FRONT/BACK/LEFT/RIGHT.
    from types import SimpleNamespace
    captured_holes = []
    base_index = len(getattr(self, "holes", []) or [])
    real_add_holes = self.project_controller.add_holes

    def capture_add_holes(_app, holes, *, source="ui"):
        start = base_index + len(captured_holes)
        items = [dict(h or {}) for h in list(holes or [])]
        captured_holes.extend(items)
        return SimpleNamespace(indices=list(range(start, start + len(items))), items=items)

    self._preset_batch_mode = True
    self._preset_batch_last_index = None
    self._preset_batch_usage_names = []
    added = []
    try:
        self.project_controller.add_holes = capture_add_holes
        for wall, preset_name in ready:
            self._set_hole_position_fields_for_case_kit(wall)
            if hasattr(self, "hole_preset"):
                try:
                    self.hole_preset.set(preset_name)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            ok = self._add_hole_from_preset_core(preset_name)
            if ok:
                added.append((wall, preset_name))
    finally:
        self.project_controller.add_holes = real_add_holes
        self._preset_batch_mode = False

    final_result = None
    if captured_holes:
        final_result = real_add_holes(self, captured_holes, source=f"preset:kit:{theme}")

    for used_name in dict.fromkeys(getattr(self, "_preset_batch_usage_names", []) or []):
        self.record_hole_preset_usage(used_name)
    last_idx = final_result.indices[-1] if final_result is not None and final_result.indices else None
    last_name = added[-1][1] if added else theme
    if added:
        self._finish_preset_add_nonblocking(last_name, last_idx, record_usage=False)

    if hasattr(self, "case_theme_kit_status"):
        text = f"Dodano {theme}: {len(added)} ścian"
        if skipped:
            text += f" • pominięto {len(skipped)} (za małe)"
        self.case_theme_kit_status.configure(text=text)
    self.write_log(f"W1745N zestaw obudowy {theme}: dodano {len(added)}, pominięto {len(skipped)}")
    if skipped:
        walls = ", ".join(w.upper() for w, _n in skipped)
        messagebox.showinfo("Zestaw dodany częściowo", f"Dodano motyw {theme}.\nPominięte ściany (za małe): {walls}", parent=self)
    return bool(added)


def _wallpaper_surface_size(self, wall):
    """W1745O: rzeczywisty wymiar płaszczyzny wskazanej ściany."""
    def ev(name):
        try:
            return max(float(self.get_entry_float(name, 0.0)), 0.0)
        except Exception:
            return 0.0

    case_w = ev("case_w")
    case_l = ev("case_l")
    case_h = ev("case_h")
    wall = str(wall or "").strip().lower()
    if wall in {"lid", "bottom"}:
        return case_w, case_l
    if wall in {"front", "back"}:
        return case_w, case_h
    if wall in {"left", "right"}:
        return case_l, case_h
    return 0.0, 0.0


def _wallpaper_wall_aliases(wall):
    """Fizycznie równoważne powierzchnie, które mają tworzyć strefę ochronną."""
    wall = str(wall or "").strip().lower()
    mapping = {
        "front": {"front", "front_inside", "panel_front"},
        "back": {"back", "back_inside", "panel_back"},
        "left": {"left", "left_inside"},
        "right": {"right", "right_inside"},
        "lid": {"lid", "lid_inside"},
        "bottom": {"bottom", "bottom_inside"},
    }
    return mapping.get(wall, {wall})


def _wallpaper_existing_obstacles(self, wall, *, ignore_riveted_wallpaper=False, ignore_universal_theme=False):
    """Zamień istniejące otwory i konstrukcje mocujące na lokalne strefy A/B.

    W1745O1: poza listą ``holes`` chronione są również słupki LID, cztery
    słupki wyświetlacza, otwory montażowe LID oraz słupki BODY na dnie.
    Słupki są przekazywane jako przeszkody okrągłe, dlatego tapeta pozostawia
    mały, naturalny pierścień bezpieczeństwa zamiast dużej prostokątnej dziury.

    FRONT/BACK: A=X, B=Z-case_h/2
    LEFT/RIGHT: A=Y, B=Z-case_h/2
    LID/BOTTOM: A=X, B=Y
    """
    wall = str(wall or "").strip().lower()
    aliases = _wallpaper_wall_aliases(wall)

    def entry(name, default=0.0):
        try:
            return float(self.get_entry_float(name, default))
        except Exception:
            return float(default)

    def flag(attr_name, default=False):
        value = getattr(self, attr_name, None)
        if value is None:
            return bool(default)
        try:
            return bool(value.get())
        except Exception:
            return bool(value)

    def corner_enabled(code):
        return flag(f"post_enabled_{code}_var", True)

    case_h = max(entry("case_h", 0.0), 0.0)
    result = []

    # Zwykłe otwory/presety użytkownika.
    for item in list(getattr(self, "holes", []) or []):
        if not isinstance(item, dict) or not bool(item.get("enabled", True)):
            continue
        if str(item.get("wall", "") or "").strip().lower() not in aliases:
            continue
        # A41D: przy odświeżaniu całej skóry stare człony RIVETED na tej
        # samej powierzchni nie mogą stać się przeszkodami dla nowej wersji.
        if ignore_riveted_wallpaper and bool(item.get("wallpaper_riveted_metal", False)):
            continue
        # A47: przy odświeżaniu całego motywu poprzednia instancja A47 nie
        # może stać się przeszkodą dla własnej nowej geometrii.
        if ignore_universal_theme and bool(item.get("universal_theme_generated", False)):
            continue
        try:
            if wall in {"front", "back"}:
                a = float(item.get("x", 0.0) or 0.0)
                b = float(item.get("z", 0.0) or 0.0) - case_h / 2.0
            elif wall in {"left", "right"}:
                a = float(item.get("y", 0.0) or 0.0)
                b = float(item.get("z", 0.0) or 0.0) - case_h / 2.0
            else:
                a = float(item.get("x", 0.0) or 0.0)
                b = float(item.get("y", 0.0) or 0.0)
            w = max(float(item.get("w", item.get("diameter", 0.0)) or 0.0), 0.1)
            h = max(float(item.get("h", item.get("diameter", w)) or w), 0.1)
            rotate = float(item.get("rotate", item.get("rotation", 0.0)) or 0.0)
        except Exception:
            continue
        item_type = str(item.get("type", "") or "").strip().lower()
        obstacle_shape = "circle" if item_type in {"circle", "fan_post_ring", "fan_support_ring"} else "rect"
        result.append(SurfaceObstacle(a=a, b=b, w=w, h=h, rotate=rotate, shape=obstacle_shape, kind="hole"))

    if wall == "lid":
        # W1745O6: okno wyświetlacza jest rzeczywistym otworem w LID, ale nie
        # zawsze występuje jako rekord w self.holes. Traktujemy je jawnie jako
        # przeszkodę tapety. To zachowuje poprawkę O5 bez eksperymentalnego
        # wielościeżkowego profilu SCAD, który okazał się wolniejszy w CGAL.
        if flag("lid_display_enabled_var", False):
            window_w = max(entry("lid_display_window_w", 0.0), 0.1)
            window_h = max(entry("lid_display_window_h", 0.0), 0.1)
            result.append(SurfaceObstacle(
                a=entry("lid_display_x", 0.0),
                b=entry("lid_display_y", 0.0),
                w=window_w,
                h=window_h,
                shape="rect",
                kind="display_window",
            ))

            # A41A: jeżeli na zewnętrznej stronie LID jest ozdobna/
            # wciskana ramka, tekstura blachy nie może pod nią wchodzić.
            if flag("lid_display_bezel_enabled_var", False):
                result.append(SurfaceObstacle(
                    a=entry("lid_display_bezel_x", entry("lid_display_x", 0.0)),
                    b=entry("lid_display_bezel_y", entry("lid_display_y", 0.0)),
                    w=max(entry("lid_display_bezel_outer_w", window_w), window_w),
                    h=max(entry("lid_display_bezel_outer_h", window_h), window_h),
                    shape="rect",
                    kind="display_bezel",
                ))

        # Cztery słupki mocujące wyświetlacza. To właśnie one muszą pozostać
        # pełnymi wyspami materiału pod tapetą wycinaną na wylot.
        if flag("lid_display_enabled_var", False) and flag("lid_display_posts_enabled_var", False):
            cx = entry("lid_display_posts_x", 0.0)
            cy = entry("lid_display_posts_y", 0.0)
            spacing_x = max(entry("lid_display_screw_spacing_x", 0.0), 0.0)
            spacing_y = max(entry("lid_display_screw_spacing_y", 0.0), 0.0)
            post_d = max(entry("lid_display_post_d", 4.5), 0.1)
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    result.append(SurfaceObstacle(
                        a=cx + sx * spacing_x / 2.0,
                        b=cy + sy * spacing_y / 2.0,
                        w=post_d, h=post_d, shape="circle", kind="display_post",
                    ))

        # Standardowe słupki od spodu pokrywki.
        if flag("lid_posts_var", False):
            post_d = max(entry("lid_post_d", 7.0), 0.1)
            for code in ("fl", "fr", "bl", "br"):
                if not corner_enabled(code):
                    continue
                result.append(SurfaceObstacle(
                    a=entry(f"lid_post_{code}_x", 0.0),
                    b=entry(f"lid_post_{code}_y", 0.0),
                    w=post_d, h=post_d, shape="circle", kind="lid_post",
                ))

        # Dedykowane otwory montażowe LID nie zawsze znajdują się w self.holes.
        if flag("lid_mount_holes_var", False):
            mount_d = max(
                entry("body_post_hole_d", entry("post_hole_d", 2.8)),
                entry("lid_post_hole_d", 2.8),
                entry("screw_head_d", 5.5),
                0.1,
            )
            for code in ("fl", "fr", "bl", "br"):
                if not corner_enabled(code):
                    continue
                result.append(SurfaceObstacle(
                    a=entry(f"lid_hole_{code}_x", 0.0),
                    b=entry(f"lid_hole_{code}_y", 0.0),
                    w=mount_d, h=mount_d, shape="circle", kind="lid_mount_hole",
                ))

    elif wall == "bottom" and flag("body_posts_var", False):
        # Tapeta dna nie może podcinać podstaw słupków BODY.
        post_d = max(entry("body_post_d", entry("post_d", 7.0)), 0.1)
        for code in ("fl", "fr", "bl", "br"):
            if not corner_enabled(code):
                continue
            result.append(SurfaceObstacle(
                a=entry(f"post_{code}_x", 0.0),
                b=entry(f"post_{code}_y", 0.0),
                w=post_d, h=post_d, shape="circle", kind="body_post",
            ))

    return result


def _wallpaper_element_to_hole(
    self, element, *, wall, mode, depth, pattern, group_id, instance_id, index,
    rivet_profile="FLAT", rivet_head_height=0.0,
):
    """Przenieś lokalny element tapety do współrzędnych modelu CaseLab."""
    if not isinstance(element, WallpaperElement):
        raise TypeError("element tapety ma niepoprawny typ")
    wall = str(wall or "lid").strip().lower()
    try:
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
    except Exception:
        case_h = 0.0

    x = 0.0
    y = 0.0
    z = 0.0
    if wall in {"front", "back"}:
        x = element.a
        z = case_h / 2.0 + element.b
    elif wall in {"left", "right"}:
        y = element.a
        z = case_h / 2.0 + element.b
    else:
        x = element.a
        y = element.b

    effective_mode = str(mode or "cut").strip().lower()
    if effective_mode == "mixed":
        effective_mode = str(getattr(element, "feature_mode", "") or "recess").strip().lower()
    if effective_mode not in {"cut", "recess", "raised"}:
        effective_mode = "recess"
    element_depth = float(getattr(element, "depth", 0.0) or 0.0)
    effective_depth = element_depth if element_depth > 0.0 else float(depth)

    is_riveted = str(pattern).upper().startswith("RIVETED METAL")
    role_text = str(element.role or "")
    is_rivet_head = bool(is_riveted and effective_mode == "raised" and element.shape == "circle" and "rivet" in role_text.lower())
    profile = str(rivet_profile or "FLAT").strip().upper()
    if profile not in {"DOME", "FLAT", "COUNTERSUNK"}:
        profile = "FLAT"
    head_h = max(float(rivet_head_height or 0.0), 0.0) if is_rivet_head else 0.0

    row = {
        "name": f"Tapeta {pattern} #{index}",
        "wall": wall,
        "type": element.shape,
        "feature_mode": effective_mode,
        "depth": effective_depth,
        "feature_depth": effective_depth,
        "radius": float(element.radius),
        "rotate": float(element.rotate),
        "x": round(float(x), 6),
        "y": round(float(y), 6),
        "z": round(float(z), 6),
        "w": round(float(element.w), 6),
        "h": round(float(element.h), 6),
        "enabled": True,
        "group_id": str(group_id),
        "group_name": f"Tapeta {pattern}",
        "group_role": str(element.role),
        "wallpaper_generated": True,
        "wallpaper_pattern": str(pattern),
        "wallpaper_instance_id": str(instance_id),
        "wallpaper_member_index": int(index),
        "wallpaper_compact_preview": True,
        "wallpaper_riveted_metal": is_riveted,
    }
    if is_rivet_head:
        # A41E: metadata prawdziwej główki 3D. Projekty A41D i starsze bez
        # tych pól pozostają płaskie i zachowują dotychczasową geometrię.
        row["wallpaper_rivet_head"] = True
        row["rivet_profile"] = profile
        row["rivet_head_height"] = round(min(head_h, effective_depth), 6)
    return row


def on_wallpaper_pattern_changed(self, event=None):
    """A47: dopasuj tryb zwykłej tekstury; zachowaj zgodność starszych RIVETED."""
    pattern = str(getattr(self, "wallpaper_pattern_var", None).get() if hasattr(self, "wallpaper_pattern_var") else "").strip().upper()
    current = str(getattr(self, "wallpaper_mode_var", None).get() if hasattr(self, "wallpaper_mode_var") else "cut").strip().lower()
    is_riveted = pattern.startswith("RIVETED METAL")
    is_advanced = pattern in {
        "RIVETED METAL — DOUBLE FRAME",
        "RIVETED METAL — CORNER PLATES",
        "RIVETED METAL — CRATE ARMOR",
    }
    is_heavy = pattern.endswith("HEAVY") or pattern.endswith("CRATE") or is_advanced
    is_surface_relief = pattern.startswith("WOOD GRAIN") or pattern.startswith("BRUSHED PANEL")
    if is_riveted and current == "cut":
        self.wallpaper_mode_var.set("mixed")
    elif is_surface_relief and current in {"cut", "mixed"}:
        self.wallpaper_mode_var.set("recess")
    elif not is_riveted and current == "mixed":
        self.wallpaper_mode_var.set("recess")

    # A41B: po przejściu z domyślnych parametrów A41A do HEAVY podbij
    # wartości tylko wtedy, gdy użytkownik nie zdążył ich ręcznie zmienić.
    if is_heavy:
        defaults = [
            ("wallpaper_rivet_diameter_var", {"", "2.2"}, "2.8" if is_advanced else "2.6"),
            ("wallpaper_rivet_pitch_var", {"", "10", "10.0"}, "13.0" if is_advanced else "12.0"),
            ("wallpaper_rivet_height_var", {"", "0.7"}, "0.85" if is_advanced else "0.8"),
            ("wallpaper_rivet_head_height_var", {"", "0.55"}, "0.70" if is_advanced else "0.65"),
            ("wallpaper_seam_depth_var", {"", "0.5"}, "0.60" if is_advanced else "0.55"),
            ("wallpaper_seam_width_var", {"", "0.9"}, "1.10" if is_advanced else "1.0"),
        ]
        if is_advanced:
            defaults.extend([
                ("wallpaper_rivet_rows_var", {"", "1"}, "2"),
                ("wallpaper_corner_plate_size_var", {"", "10", "10.0", "11"}, "11.0"),
            ])
        for attr, old_values, new_value in defaults:
            var = getattr(self, attr, None)
            if var is None:
                continue
            try:
                if str(var.get()).strip() in old_values:
                    var.set(new_value)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if hasattr(self, "wallpaper_status"):
        if is_advanced:
            self.wallpaper_status.configure(text="RIVETED 2.0: narożne blachy + AUTO rozstaw; wyrównany rytm chroni duże nity narożne, keep-out działa lokalnie. Podgląd 2D pozostaje grupowany.")
        elif is_heavy:
            self.wallpaper_status.configure(text="RIVETED HEAVY: większe nity + ciągłe linie blachy + SMART spacing bez zbitków przy narożnikach; keep-out usuwa tylko lokalne segmenty.")
        elif is_riveted:
            self.wallpaper_status.configure(text="RIVETED METAL: główki 3D + segmentowane linie recess; keep-out omija otwory, TFT i mocowania.")
        else:
            self.wallpaper_status.configure(text="Wzór wypełni ścianę i ominie otwory oraz słupki/mocowania z zachowaniem luzu.")


def _riveted_skin_selected_walls(self):
    """A41D: zwróć ściany zaznaczone w sekcji pełnej skóry RIVETED."""
    mapping = [
        ("lid", "riveted_skin_lid_var"),
        ("front", "riveted_skin_front_var"),
        ("back", "riveted_skin_back_var"),
        ("left", "riveted_skin_left_var"),
        ("right", "riveted_skin_right_var"),
        ("bottom", "riveted_skin_bottom_var"),
    ]
    result = []
    for wall, attr in mapping:
        var = getattr(self, attr, None)
        try:
            enabled = bool(var.get()) if var is not None else False
        except Exception:
            enabled = bool(var)
        if enabled:
            result.append(wall)
    return result


def _riveted_skin_settings(self):
    """A47: odczytaj parametry skóry INDUSTRIAL bez mieszania ich z tapetą użytkową."""
    pattern = str(getattr(self, "riveted_skin_pattern_var", None).get() if hasattr(self, "riveted_skin_pattern_var") else "RIVETED METAL — CRATE ARMOR").strip().upper()
    if not pattern.startswith("RIVETED METAL"):
        pattern = "RIVETED METAL — CRATE ARMOR"
        try: self.riveted_skin_pattern_var.set(pattern)
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    density = str(getattr(self, "riveted_skin_density_var", None).get() if hasattr(self, "riveted_skin_density_var") else "Średnia").strip()
    mode = str(getattr(self, "riveted_skin_mode_var", None).get() if hasattr(self, "riveted_skin_mode_var") else "mixed").strip().lower()
    if mode not in {"recess", "raised", "mixed"} or mode == "cut":
        mode = "mixed"
        try: self.riveted_skin_mode_var.set("mixed")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    def f(attr, default, minimum):
        var = getattr(self, attr, None)
        raw = var.get() if var is not None else default
        return max(float(raw or default), minimum)
    rows = 1
    try:
        rows = 2 if int(float(getattr(self, "wallpaper_rivet_rows_var").get() or "1")) >= 2 else 1
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return {
        "pattern": pattern, "density": density, "mode": mode,
        "margin": f("riveted_skin_margin_var", "3.0", 0.0),
        "clearance": f("riveted_skin_clearance_var", "1.5", 0.0),
        "angle": 35.0,
        "depth": f("riveted_skin_depth_var", "0.6", 0.05),
        "rivet_diameter": f("wallpaper_rivet_diameter_var", "2.8", 1.0),
        "rivet_pitch": f("wallpaper_rivet_pitch_var", "13.0", 3.0),
        "rivet_height": f("wallpaper_rivet_height_var", "0.85", 0.1),
        "rivet_profile": str(getattr(self, "wallpaper_rivet_profile_var", None).get() or "DOME").strip().upper() if hasattr(self, "wallpaper_rivet_profile_var") else "DOME",
        "rivet_head_height": min(f("wallpaper_rivet_head_height_var", "0.70", 0.0), f("wallpaper_rivet_height_var", "0.85", 0.1)),
        "seam_depth": f("wallpaper_seam_depth_var", "0.60", 0.1),
        "seam_width": f("wallpaper_seam_width_var", "1.10", 0.35),
        "rivet_rows": rows,
        "corner_plate_size": f("wallpaper_corner_plate_size_var", "11.0", 6.0),
        "smart_rivet_spacing": bool(getattr(self, "wallpaper_rivet_auto_spacing_var", None).get() if hasattr(self, "wallpaper_rivet_auto_spacing_var") else True),
        "rivet_corner_guard": f("wallpaper_rivet_corner_guard_var", "6.5", 0.0),
        "avoid": bool(getattr(self, "riveted_skin_avoid_holes_var", None).get() if hasattr(self, "riveted_skin_avoid_holes_var") else True),
    }


def _build_riveted_skin_for_wall(self, wall, settings, *, ignore_existing_riveted=False):
    """Zbuduj jedną instancję tapety dla ściany bez modyfikowania projektu."""
    surf_w, surf_h = self._wallpaper_surface_size(wall)
    margin = float(settings["margin"])
    if surf_w <= 0.0 or surf_h <= 0.0:
        raise ValueError("nie można odczytać wymiaru ściany")
    if margin * 2.0 >= min(surf_w, surf_h):
        raise ValueError("margines jest zbyt duży")
    generated = generate_wallpaper_elements(
        settings["pattern"], surf_w, surf_h, margin=margin,
        density=settings["density"], angle=settings["angle"],
        rivet_diameter=settings["rivet_diameter"], rivet_pitch=settings["rivet_pitch"],
        rivet_height=settings["rivet_height"], seam_width=settings["seam_width"],
        seam_depth=settings["seam_depth"], rivet_rows=settings["rivet_rows"],
        corner_plate_size=settings["corner_plate_size"],
        smart_rivet_spacing=settings.get("smart_rivet_spacing", True),
        rivet_corner_guard=settings.get("rivet_corner_guard", 6.5),
    )
    accepted = list(generated)
    skipped = 0
    if settings["avoid"]:
        obstacles = self._wallpaper_existing_obstacles(
            wall, ignore_riveted_wallpaper=ignore_existing_riveted
        )
        accepted, skipped = filter_elements_against_obstacles(
            generated, obstacles, clearance=settings["clearance"]
        )
    if not accepted:
        raise ValueError("brak bezpiecznego miejsca po zastosowaniu keep-out")
    group_id = self.make_compound_group_id("wallpaper")
    instance_id = f"wallpaper:{group_id}"
    pending = [
        self._wallpaper_element_to_hole(
            element, wall=wall, mode=settings["mode"], depth=settings["depth"],
            pattern=settings["pattern"], group_id=group_id, instance_id=instance_id, index=i,
            rivet_profile=settings.get("rivet_profile", "DOME"),
            rivet_head_height=settings.get("rivet_head_height", 0.0),
        )
        for i, element in enumerate(accepted, start=1)
    ]
    for row in pending:
        row["wallpaper_case_skin"] = True
    return pending, skipped, len(generated)


def _after_bulk_wallpaper_change(self):
    for name in ("refresh_holes_tree", "refresh_element_filter_counters", "draw_preview", "schedule_autosave"):
        try:
            getattr(self, name)()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def fill_selected_walls_with_riveted_skin(self):
    """A41D: nałóż jedną konfigurację RIVETED na wiele ścian w jednej transakcji."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed dodaniem skóry RIVETED.", parent=self)
        return False
    walls = self._riveted_skin_selected_walls()
    if not walls:
        messagebox.showwarning("RIVETED METAL", "Wybierz co najmniej jedną ścianę.", parent=self)
        return False
    try:
        settings = self._riveted_skin_settings()
    except Exception as exc:
        messagebox.showerror("RIVETED METAL", f"Niepoprawny parametr: {exc}", parent=self)
        return False
    replace = bool(getattr(self, "riveted_skin_replace_var", None).get() if hasattr(self, "riveted_skin_replace_var") else True)
    all_pending = []
    summaries = []
    failed = []
    for wall in walls:
        try:
            pending, skipped, generated = self._build_riveted_skin_for_wall(
                wall, settings, ignore_existing_riveted=replace
            )
            all_pending.extend(pending)
            summaries.append((wall, len(pending), skipped, generated))
        except Exception as exc:
            failed.append((wall, str(exc)))
    if not all_pending:
        messagebox.showwarning("RIVETED METAL", "Nie udało się wygenerować skóry na żadnej wybranej ścianie.", parent=self)
        return False
    try:
        if replace:
            old = list(getattr(self, "holes", []) or [])
            selected = set(walls)
            keep = [h for h in old if not (
                isinstance(h, dict) and str(h.get("wall", "")).lower() in selected
                and bool(h.get("wallpaper_riveted_metal", False))
            )]
            prepared = self.project_core.holes.prepare_many(all_pending)
            try: self.push_undo_state("RIVETED METAL — skóra całej obudowy")
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            self.project_core.replace_holes(keep + prepared, modified=True)
        else:
            self.project_controller.add_holes(self, all_pending, source=f"wallpaper:case_skin:{settings['pattern']}")
    except Exception as exc:
        self.log_exception("riveted case skin", exc)
        messagebox.showerror("RIVETED METAL", str(exc), parent=self)
        return False
    self._after_bulk_wallpaper_change()
    detail = ", ".join(f"{w.upper()} {count}" for w, count, _skip, _gen in summaries)
    skipped_total = sum(row[2] for row in summaries)
    text = f"Skóra {settings['pattern']}: {detail}; razem {len(all_pending)} elementów"
    if skipped_total:
        text += f", keep-out pominął {skipped_total}"
    if failed:
        text += ". Pominięte ściany: " + ", ".join(w.upper() for w, _ in failed)
    try: self.wallpaper_status.configure(text=text)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log(f"A41D RIVETED CASE SKIN: {text}")
    if failed:
        messagebox.showinfo("RIVETED METAL — częściowo", text, parent=self)
    return True


def remove_riveted_skin_from_selected_walls(self):
    """A41D: usuń wszystkie człony RIVETED z zaznaczonych ścian."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed usunięciem skóry RIVETED.", parent=self)
        return False
    walls = set(self._riveted_skin_selected_walls())
    if not walls:
        return False
    old = list(getattr(self, "holes", []) or [])
    keep = [h for h in old if not (
        isinstance(h, dict) and str(h.get("wall", "")).lower() in walls
        and bool(h.get("wallpaper_riveted_metal", False))
    )]
    removed = len(old) - len(keep)
    if removed <= 0:
        try: self.wallpaper_status.configure(text="Na wybranych ścianach nie ma tapety RIVETED METAL.")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False
    try: self.push_undo_state("usunięcie skóry RIVETED METAL")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.project_core.replace_holes(keep, modified=True)
    self._after_bulk_wallpaper_change()
    text = f"Usunięto {removed} członów RIVETED z: " + ", ".join(w.upper() for w in sorted(walls))
    try: self.wallpaper_status.configure(text=text)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log(f"A41D RIVETED CASE SKIN: {text}")
    return True



def edge_armor_apply_style_defaults(self):
    """A42: wpisz bezpieczne wartości startowe wybranego stylu."""
    style = str(getattr(self, "edge_armor_style_var", None).get() if hasattr(self, "edge_armor_style_var") else "INDUSTRIAL").strip().upper()
    cfg = edge_armor_style_defaults(style)
    mapping = {
        "edge_armor_width_var": cfg["width"],
        "edge_armor_depth_var": cfg["depth"],
        "edge_armor_rivet_d_var": cfg["rivet_d"],
        "edge_armor_rivet_pitch_var": cfg["rivet_pitch"],
        "edge_armor_rivet_profile_var": cfg["rivet_profile"],
    }
    for attr, value in mapping.items():
        var = getattr(self, attr, None)
        if var is not None:
            try: var.set(f"{value:g}" if isinstance(value, (int, float)) else str(value))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.edge_armor_rivets_var.set(bool(cfg["rivets"]))
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return cfg


def _edge_armor_settings(self):
    style = str(getattr(self, "edge_armor_style_var", None).get() if hasattr(self, "edge_armor_style_var") else "INDUSTRIAL").strip().upper()
    defaults = edge_armor_style_defaults(style)
    def num(attr, default, minimum):
        var = getattr(self, attr, None)
        raw = var.get() if var is not None else default
        return max(float(raw or default), minimum)
    return {
        "style": style,
        "body": bool(getattr(self, "edge_armor_body_var", None).get() if hasattr(self, "edge_armor_body_var") else True),
        "lid": bool(getattr(self, "edge_armor_lid_var", None).get() if hasattr(self, "edge_armor_lid_var") else True),
        "width": num("edge_armor_width_var", defaults["width"], 0.8),
        "depth": num("edge_armor_depth_var", defaults["depth"], 0.15),
        "rivets": bool(getattr(self, "edge_armor_rivets_var", None).get() if hasattr(self, "edge_armor_rivets_var") else defaults["rivets"]),
        "rivet_d": num("edge_armor_rivet_d_var", defaults["rivet_d"], 1.0),
        "rivet_pitch": num("edge_armor_rivet_pitch_var", defaults["rivet_pitch"], 5.0),
        "rivet_profile": str(getattr(self, "edge_armor_rivet_profile_var", None).get() if hasattr(self, "edge_armor_rivet_profile_var") else defaults["rivet_profile"]).strip().upper(),
        "rivet_height": float(defaults["rivet_height"]),
        "rivet_head_height": float(defaults["rivet_head_height"]),
        "clearance": num("edge_armor_clearance_var", 1.5, 0.0),
    }


def _edge_armor_after_change(self):
    for name in ("refresh_holes_tree", "refresh_element_filter_counters", "draw_preview", "schedule_autosave"):
        try: getattr(self, name)()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # Lekki Mini3D powinien od razu zobaczyć nowy rekord meta.
    # R9.12J: wcześniejsze nazwy (schedule_desktop_web_refresh / refresh_desktop_web_viewer)
    # nie istnieją w aplikacji - Mini3D odświeżało się dopiero z opóźnieniem draw_preview.
    try:
        self.schedule_desktop_web_sync(120, force=False)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek (edge_armor)", exc_info=True)


def apply_riveted_edge_armor(self):
    """A42: dodaj/odśwież parametryczne okucia BODY i/lub LID."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed zmianą EDGE ARMOR.", parent=self)
        return False
    try:
        settings = self._edge_armor_settings()
        if not settings["body"] and not settings["lid"]:
            raise ValueError("zaznacz BODY i/lub LID")
        params = self.read_params()
        if not isinstance(params, dict):
            raise ValueError("nie można odczytać parametrów obudowy")
        if str(params.get("case_shape", "prostokątna")).strip().lower().startswith("okr"):
            raise ValueError("A42 EDGE ARMOR jest na tym etapie przeznaczony dla obudowy prostokątnej")
        corner_r = float(params.get("corner_r", 0.0) or 0.0)
        if settings["body"] and corner_r < 0.6:
            raise ValueError("BODY EDGE ARMOR wymaga narożników round R >= 0,6 mm")
    except Exception as exc:
        messagebox.showerror("RIVETED EDGE ARMOR", f"Niepoprawna konfiguracja: {exc}", parent=self)
        return False

    old = list(getattr(self, "holes", []) or [])
    keep = [h for h in old if not (isinstance(h, dict) and bool(h.get("edge_armor_config", False)) and (
        (settings["body"] and str(h.get("edge_armor_scope", "")).lower() == "body") or
        (settings["lid"] and str(h.get("edge_armor_scope", "")).lower() == "lid")
    ))]
    pending = []
    if settings["body"]:
        segments = edge_armor_body_corner_segments(old, params, settings["width"], settings["clearance"])
        pending.append(make_edge_armor_config(
            "body", settings["style"], width=settings["width"], depth=settings["depth"],
            rivets=settings["rivets"], rivet_d=settings["rivet_d"], rivet_pitch=settings["rivet_pitch"],
            rivet_profile=settings["rivet_profile"], rivet_height=settings["rivet_height"],
            rivet_head_height=settings["rivet_head_height"], clearance=settings["clearance"],
            segments=segments,
        ))
    if settings["lid"]:
        pending.append(make_edge_armor_config(
            "lid", settings["style"], width=settings["width"], depth=settings["depth"],
            rivets=settings["rivets"], rivet_d=settings["rivet_d"], rivet_pitch=settings["rivet_pitch"],
            rivet_profile=settings["rivet_profile"], rivet_height=settings["rivet_height"],
            rivet_head_height=settings["rivet_head_height"], clearance=settings["clearance"],
            keepouts=edge_armor_lid_keepouts(old, params, settings["clearance"]),
        ))
    try:
        prepared = self.project_core.holes.prepare_many(pending)
        try: self.push_undo_state("A42 RIVETED EDGE ARMOR")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.project_core.replace_holes(keep + prepared, modified=True)
    except Exception as exc:
        self.log_exception("A42 edge armor", exc)
        messagebox.showerror("RIVETED EDGE ARMOR", str(exc), parent=self)
        return False
    self._edge_armor_after_change()
    scopes = "+".join(x.upper() for x in ("body", "lid") if settings[x])
    body_segments = 0
    if settings["body"]:
        body_segments = sum(len(row) for row in pending[0].get("edge_armor_segments", {}).values())
    text = f"{settings['style']}: {scopes}; szer. {settings['width']:g} mm, wypukłość {settings['depth']:g} mm"
    if settings["rivets"]:
        text += f", nity {settings['rivet_profile']} Ø{settings['rivet_d']:g} / {settings['rivet_pitch']:g} mm"
    if body_segments:
        text += f"; BODY segmentów keep-out: {body_segments}"
    try: self.edge_armor_status.configure(text=text)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log("A42 EDGE ARMOR: " + text)
    return True


def remove_riveted_edge_armor(self):
    """Usuń okucia tylko z zaznaczonego zakresu BODY/LID."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed usunięciem EDGE ARMOR.", parent=self)
        return False
    body = bool(getattr(self, "edge_armor_body_var", None).get() if hasattr(self, "edge_armor_body_var") else True)
    lid = bool(getattr(self, "edge_armor_lid_var", None).get() if hasattr(self, "edge_armor_lid_var") else True)
    scopes = ({"body"} if body else set()) | ({"lid"} if lid else set())
    if not scopes:
        return False
    old = list(getattr(self, "holes", []) or [])
    keep = [h for h in old if not (isinstance(h, dict) and bool(h.get("edge_armor_config", False)) and str(h.get("edge_armor_scope", "")).lower() in scopes)]
    if len(keep) == len(old):
        return False
    try: self.push_undo_state("usunięcie A42 EDGE ARMOR")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.project_core.replace_holes(keep, modified=True)
    self._edge_armor_after_change()
    try: self.edge_armor_status.configure(text="Usunięto EDGE ARMOR z: " + ", ".join(sorted(x.upper() for x in scopes)))
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True



def panel_seam_apply_style_defaults(self):
    """A43: wpisz wartości startowe wybranego typu ciągłego łączenia."""
    style = str(getattr(self, "panel_seam_style_var", None).get() if hasattr(self, "panel_seam_style_var") else "SINGLE SEAM").strip().upper()
    cfg = panel_seam_style_defaults(style)
    mapping = {
        "panel_seam_mode_var": cfg["mode"],
        "panel_seam_height_var": cfg["height"],
        "panel_seam_depth_var": cfg["depth"],
        "panel_seam_count_var": cfg["count"],
        "panel_seam_gap_var": cfg["gap"],
        "panel_seam_rivet_d_var": cfg["rivet_d"],
        "panel_seam_rivet_pitch_var": cfg["rivet_pitch"],
        "panel_seam_rivet_profile_var": cfg["rivet_profile"],
    }
    for attr, value in mapping.items():
        var=getattr(self,attr,None)
        if var is not None:
            try: var.set(f"{value:g}" if isinstance(value,(int,float)) else str(value))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.panel_seam_rivets_var.set(bool(cfg["rivets"]))
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return cfg


def _panel_seam_settings(self):
    style=str(getattr(self,"panel_seam_style_var",None).get() if hasattr(self,"panel_seam_style_var") else "SINGLE SEAM").strip().upper()
    defaults=panel_seam_style_defaults(style)
    def num(attr, default, minimum=None):
        var=getattr(self,attr,None); raw=var.get() if var is not None else default
        v=float(raw if str(raw).strip() else default)
        return max(v, minimum) if minimum is not None else v
    return {
        "style":style,
        "center_z":num("panel_seam_z_var", 15.0),
        "mode":str(getattr(self,"panel_seam_mode_var",None).get() if hasattr(self,"panel_seam_mode_var") else defaults["mode"]).strip().lower(),
        "height":num("panel_seam_height_var",defaults["height"],0.25),
        "depth":num("panel_seam_depth_var",defaults["depth"],0.1),
        "count":max(1,min(int(float(getattr(self,"panel_seam_count_var",None).get() if hasattr(self,"panel_seam_count_var") else defaults["count"])),3)),
        "gap":num("panel_seam_gap_var",defaults["gap"],0.0),
        "rivets":bool(getattr(self,"panel_seam_rivets_var",None).get() if hasattr(self,"panel_seam_rivets_var") else defaults["rivets"]),
        "rivet_d":num("panel_seam_rivet_d_var",defaults["rivet_d"],1.0),
        "rivet_pitch":num("panel_seam_rivet_pitch_var",defaults["rivet_pitch"],5.0),
        "rivet_profile":str(getattr(self,"panel_seam_rivet_profile_var",None).get() if hasattr(self,"panel_seam_rivet_profile_var") else defaults["rivet_profile"]).strip().upper(),
        "rivet_height":float(defaults["rivet_height"]),
        "rivet_head_height":float(defaults["rivet_head_height"]),
        "clearance":num("panel_seam_clearance_var",1.5,0.0),
    }


def _panel_seam_after_change(self):
    for name in ("refresh_holes_tree","refresh_element_filter_counters","draw_preview","schedule_autosave"):
        try: getattr(self,name)()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # R9.12J: wcześniejsze nazwy (schedule_desktop_web_refresh / refresh_desktop_web_viewer)
    # nie istnieją w aplikacji - Mini3D odświeżało się dopiero z opóźnieniem draw_preview.
    try:
        self.schedule_desktop_web_sync(120, force=False)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek (panel_seam)", exc_info=True)


def apply_continuous_panel_seams(self):
    """A43: dodaj/odśwież ciągłe seam'y dookoła BODY."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany","Odblokuj projekt przed zmianą CONTINUOUS SEAMS.",parent=self); return False
    try:
        settings=self._panel_seam_settings()
        params=self.read_params()
        if not isinstance(params,dict): raise ValueError("nie można odczytać parametrów obudowy")
        if str(params.get("case_shape","prostokątna")).strip().lower().startswith("okr"):
            raise ValueError("A43 CONTINUOUS SEAMS jest na tym etapie przeznaczony dla obudowy prostokątnej")
        H=float(params.get("case_h",30.0) or 30.0)
        levels=[settings["center_z"]] if settings["count"]==1 else ([settings["center_z"]-settings["gap"]/2,settings["center_z"]+settings["gap"]/2] if settings["count"]==2 else [settings["center_z"]-settings["gap"],settings["center_z"],settings["center_z"]+settings["gap"]])
        if min(levels)-settings["height"]/2 < 0.2 or max(levels)+settings["height"]/2 > H-0.2:
            raise ValueError(f"łączenie wychodzi poza wysokość BODY 0…{H:g} mm")
        if settings["mode"] not in {"recess","raised"}: raise ValueError("tryb musi być recess albo raised")
    except Exception as exc:
        messagebox.showerror("CONTINUOUS PANEL SEAMS",f"Niepoprawna konfiguracja: {exc}",parent=self); return False
    old=list(getattr(self,"holes",[]) or [])
    keep=[h for h in old if not (isinstance(h,dict) and bool(h.get("panel_seam_config",False)))]
    cfg=make_panel_seam_config(
        settings["style"], center_z=settings["center_z"], seam_height=settings["height"], depth=settings["depth"],
        mode=settings["mode"], count=settings["count"], gap=settings["gap"], rivets=settings["rivets"],
        rivet_d=settings["rivet_d"], rivet_pitch=settings["rivet_pitch"], rivet_profile=settings["rivet_profile"],
        rivet_height=settings["rivet_height"], rivet_head_height=settings["rivet_head_height"], clearance=settings["clearance"],
        keepouts=panel_seam_body_keepouts(old,params,clearance=settings["clearance"]),
    )
    try:
        prepared=self.project_core.holes.prepare_many([cfg])
        try: self.push_undo_state("A43 CONTINUOUS PANEL SEAMS")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.project_core.replace_holes(keep+prepared,modified=True)
    except Exception as exc:
        self.log_exception("A43 panel seams",exc); messagebox.showerror("CONTINUOUS PANEL SEAMS",str(exc),parent=self); return False
    self._panel_seam_after_change()
    text=f"{settings['style']}: Z={settings['center_z']:g} mm, {settings['count']} seam, {settings['mode']}, szer. {settings['height']:g} mm"
    if settings["rivets"]: text+=f", nity {settings['rivet_profile']} Ø{settings['rivet_d']:g}/{settings['rivet_pitch']:g} mm"
    try: self.panel_seam_status.configure(text=text)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log("A43 CONTINUOUS SEAMS: "+text)
    return True


def remove_continuous_panel_seams(self):
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany","Odblokuj projekt przed usunięciem CONTINUOUS SEAMS.",parent=self); return False
    old=list(getattr(self,"holes",[]) or [])
    keep=[h for h in old if not (isinstance(h,dict) and bool(h.get("panel_seam_config",False)))]
    if len(keep)==len(old): return False
    try: self.push_undo_state("usunięcie A43 CONTINUOUS SEAMS")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.project_core.replace_holes(keep,modified=True); self._panel_seam_after_change()
    try: self.panel_seam_status.configure(text="Usunięto ciągłe łączenia blach BODY.")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def riveted_theme_load_profile(self):
    """A44: wpisz profil LIGHT/STANDARD/HEAVY do istniejących pól A41-A43."""
    name = str(getattr(self, "riveted_theme_profile_var", None).get() if hasattr(self, "riveted_theme_profile_var") else "STANDARD").strip().upper()
    cfg = riveted_theme_profile(name)
    wp = cfg["wallpaper"]
    mapping = {
        "riveted_skin_pattern_var": wp["pattern"], "riveted_skin_mode_var": wp["mode"],
        "riveted_skin_margin_var": wp["margin"], "riveted_skin_clearance_var": wp["clearance"],
        "riveted_skin_depth_var": wp.get("depth", 0.6),
        "wallpaper_rivet_diameter_var": wp["rivet_diameter"], "wallpaper_rivet_pitch_var": wp["rivet_pitch"],
        "wallpaper_rivet_height_var": wp["rivet_height"], "wallpaper_rivet_head_height_var": wp["rivet_head_height"],
        "wallpaper_rivet_profile_var": wp["rivet_profile"], "wallpaper_seam_width_var": wp["seam_width"],
        "wallpaper_seam_depth_var": wp["seam_depth"], "wallpaper_rivet_rows_var": wp["rivet_rows"],
        "wallpaper_corner_plate_size_var": wp["corner_plate_size"], "wallpaper_rivet_corner_guard_var": wp["rivet_corner_guard"],
    }
    for attr, value in mapping.items():
        var = getattr(self, attr, None)
        if var is not None:
            try: var.set(f"{value:g}" if isinstance(value, (int, float)) else str(value))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.wallpaper_rivet_auto_spacing_var.set(True)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.riveted_skin_avoid_holes_var.set(True)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    edge = edge_armor_style_defaults(cfg["edge"]["style"])
    edge_map = {
        "edge_armor_style_var": cfg["edge"]["style"], "edge_armor_width_var": edge["width"],
        "edge_armor_depth_var": edge["depth"], "edge_armor_rivet_d_var": edge["rivet_d"],
        "edge_armor_rivet_pitch_var": edge["rivet_pitch"], "edge_armor_rivet_profile_var": edge["rivet_profile"],
        "edge_armor_clearance_var": cfg["edge"]["clearance"],
    }
    for attr, value in edge_map.items():
        var=getattr(self,attr,None)
        if var is not None:
            try: var.set(f"{value:g}" if isinstance(value,(int,float)) else str(value))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.edge_armor_rivets_var.set(bool(edge["rivets"]))
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    seam = panel_seam_style_defaults(cfg["seam"]["style"])
    seam_map = {
        "panel_seam_style_var": cfg["seam"]["style"], "panel_seam_mode_var": seam["mode"],
        "panel_seam_height_var": seam["height"], "panel_seam_depth_var": seam["depth"],
        "panel_seam_count_var": seam["count"], "panel_seam_gap_var": seam["gap"],
        "panel_seam_rivet_d_var": seam["rivet_d"], "panel_seam_rivet_pitch_var": seam["rivet_pitch"],
        "panel_seam_rivet_profile_var": seam["rivet_profile"], "panel_seam_clearance_var": cfg["seam"]["clearance"],
    }
    for attr, value in seam_map.items():
        var=getattr(self,attr,None)
        if var is not None:
            try: var.set(f"{value:g}" if isinstance(value,(int,float)) else str(value))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try: self.panel_seam_rivets_var.set(bool(seam["rivets"]))
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.riveted_theme_status.configure(text=f"Załadowano profil {name}. Możesz skorygować pola A41/A42/A43 przed zastosowaniem.")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return cfg


def _riveted_theme_after_change(self):
    for name in ("refresh_holes_tree", "refresh_element_filter_counters", "draw_preview", "schedule_autosave"):
        try: getattr(self, name)()
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    # R9.12J: wcześniejsze nazwy (schedule_desktop_web_refresh / refresh_desktop_web_viewer)
    # nie istnieją w aplikacji - Mini3D odświeżało się dopiero z opóźnieniem draw_preview.
    try:
        self.schedule_desktop_web_sync(120, force=False)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek (riveted_theme)", exc_info=True)


def apply_riveted_crate_theme_kit(
    self, *, profile_name=None, skin_walls=None, components=None,
    target_body=None, target_lid=None, push_undo=True, refresh=True,
    wizard_owned=False, silent=False, universal_theme_name=None,
    universal_theme_variant=None,
):
    """A44/A46: atomowo zastosuj spójny zestaw A41+A42+A43.

    A46 dodaje parametry wywołania dla Kreatora 2.0. Zwykły przycisk A44 nadal
    używa dokładnie tych samych domyślnych pól UI. Kreator może podać profil,
    ściany i komponenty jawnie, wyłączyć dodatkowy krok Undo/refresh oraz
    oznaczyć wynik jako własność Kreatora do bezpiecznego reopen/edit.
    """
    self._last_riveted_theme_error = ""
    if self._project_edit_is_locked():
        if not silent:
            messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed zastosowaniem RIVETED CRATE THEME.", parent=self)
        self._last_riveted_theme_error = "projekt jest zablokowany"
        return False
    try:
        if profile_name is not None:
            profile_name = str(profile_name or "STANDARD").strip().upper()
            try: self.riveted_theme_profile_var.set(profile_name)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        else:
            profile_name = str(getattr(self,"riveted_theme_profile_var",None).get() if hasattr(self,"riveted_theme_profile_var") else "STANDARD").strip().upper()
        profile = riveted_theme_load_profile(self)
        params = self.read_params()
        if not isinstance(params, dict): raise ValueError("nie można odczytać parametrów obudowy")
        if str(params.get("case_shape","prostokątna")).strip().lower().startswith("okr"):
            raise ValueError("A44 RIVETED CRATE jest przeznaczony dla obudowy prostokątnej")
        H=float(params.get("case_h",30.0) or 30.0)
        corner_r=float(params.get("corner_r",0.0) or 0.0)
        if isinstance(components, dict):
            skin_on=bool(components.get("skin", True))
            edge_on=bool(components.get("edge", True))
            seam_on=bool(components.get("seam", True))
        else:
            skin_on=bool(getattr(self,"riveted_theme_skin_var",None).get() if hasattr(self,"riveted_theme_skin_var") else True)
            edge_on=bool(getattr(self,"riveted_theme_edge_var",None).get() if hasattr(self,"riveted_theme_edge_var") else True)
            seam_on=bool(getattr(self,"riveted_theme_seam_var",None).get() if hasattr(self,"riveted_theme_seam_var") else True)
        if not (skin_on or edge_on or seam_on): raise ValueError("włącz co najmniej: Skóra, Okucia lub Seam")
        walls=[str(w).strip().lower() for w in skin_walls] if skin_walls is not None else (self._riveted_skin_selected_walls() if skin_on else [])
        walls=[w for w in walls if w in {"lid","front","back","left","right","bottom"}]
        if skin_on and not walls: raise ValueError("dla Skóry wybierz co najmniej jedną ścianę")
        side_selected = bool(target_body) if target_body is not None else (any(w in {"front","back","left","right"} for w in walls) if skin_on else True)
        lid_selected = bool(target_lid) if target_lid is not None else (("lid" in walls) if skin_on else True)
        if edge_on and side_selected and corner_r < 0.6:
            raise ValueError("EDGE ARMOR BODY wymaga narożników round R >= 0,6 mm")
    except Exception as exc:
        self._last_riveted_theme_error = str(exc)
        if not silent:
            messagebox.showerror("RIVETED CRATE THEME", f"Niepoprawna konfiguracja: {exc}", parent=self)
        return False

    old=list(getattr(self,"holes",[]) or [])
    # Usuń poprzedni A44 oraz komponenty, które ten profil zastępuje.
    selected=set(walls)
    def remove_row(row):
        if not isinstance(row,dict): return False
        if universal_theme_name and row.get("universal_theme_generated"): return True
        if row.get("riveted_theme_kit"): return True
        if skin_on and str(row.get("wall","")).lower() in selected and row.get("wallpaper_riveted_metal"): return True
        if edge_on and row.get("edge_armor_config"):
            scope=str(row.get("edge_armor_scope","")).lower()
            if (scope=="body" and side_selected) or (scope=="lid" and lid_selected): return True
        if seam_on and side_selected and row.get("panel_seam_config"): return True
        return False
    keep=[r for r in old if not remove_row(r)]
    pending=[]
    summaries=[]

    if skin_on:
        settings=self._riveted_skin_settings()
        for wall in walls:
            rows, skipped, generated=self._build_riveted_skin_for_wall(wall,settings,ignore_existing_riveted=True)
            for row in rows:
                row["riveted_theme_kit"]=True; row["riveted_theme_profile"]=profile_name
                if universal_theme_name:
                    row["universal_theme_generated"] = True
                    row["universal_theme_name"] = str(universal_theme_name)
                    row["universal_theme_variant"] = str(universal_theme_variant or profile_name)
                    row["universal_theme_layer"] = "surface"
                if wizard_owned: row["_wizard2_owned"] = True
            pending.extend(rows); summaries.append(f"{wall.upper()} {len(rows)}")

    if edge_on:
        es=self._edge_armor_settings()
        if side_selected:
            cfg=make_edge_armor_config(
                "body",es["style"],width=es["width"],depth=es["depth"],rivets=es["rivets"],
                rivet_d=es["rivet_d"],rivet_pitch=es["rivet_pitch"],rivet_profile=es["rivet_profile"],
                rivet_height=es["rivet_height"],rivet_head_height=es["rivet_head_height"],clearance=es["clearance"],
                segments=edge_armor_body_corner_segments(keep,params,es["width"],es["clearance"]),
            )
            cfg["riveted_theme_kit"]=True; cfg["riveted_theme_profile"]=profile_name
            if universal_theme_name:
                cfg["universal_theme_generated"] = True
                cfg["universal_theme_name"] = str(universal_theme_name)
                cfg["universal_theme_variant"] = str(universal_theme_variant or profile_name)
                cfg["universal_theme_layer"] = "hardware"
            if wizard_owned: cfg["_wizard2_owned"] = True
            pending.append(cfg)
        if lid_selected:
            cfg=make_edge_armor_config(
                "lid",es["style"],width=es["width"],depth=es["depth"],rivets=es["rivets"],
                rivet_d=es["rivet_d"],rivet_pitch=es["rivet_pitch"],rivet_profile=es["rivet_profile"],
                rivet_height=es["rivet_height"],rivet_head_height=es["rivet_head_height"],clearance=es["clearance"],
                keepouts=edge_armor_lid_keepouts(keep,params,es["clearance"]),
            )
            cfg["riveted_theme_kit"]=True; cfg["riveted_theme_profile"]=profile_name
            if universal_theme_name:
                cfg["universal_theme_generated"] = True
                cfg["universal_theme_name"] = str(universal_theme_name)
                cfg["universal_theme_variant"] = str(universal_theme_variant or profile_name)
                cfg["universal_theme_layer"] = "hardware"
            if wizard_owned: cfg["_wizard2_owned"] = True
            pending.append(cfg)

    if seam_on and side_selected:
        ss=self._panel_seam_settings()
        center=max(1.0,min(H-1.0,H*float(profile["seam"].get("center_ratio",0.5))))
        try: self.panel_seam_z_var.set(f"{center:.3f}".rstrip("0").rstrip("."))
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        cfg=make_panel_seam_config(
            ss["style"],center_z=center,seam_height=ss["height"],depth=ss["depth"],mode=ss["mode"],
            count=ss["count"],gap=ss["gap"],rivets=ss["rivets"],rivet_d=ss["rivet_d"],
            rivet_pitch=ss["rivet_pitch"],rivet_profile=ss["rivet_profile"],rivet_height=ss["rivet_height"],
            rivet_head_height=ss["rivet_head_height"],clearance=ss["clearance"],
            keepouts=panel_seam_body_keepouts(keep,params,clearance=ss["clearance"]),
        )
        cfg["riveted_theme_kit"]=True; cfg["riveted_theme_profile"]=profile_name
        if universal_theme_name:
            cfg["universal_theme_generated"] = True
            cfg["universal_theme_name"] = str(universal_theme_name)
            cfg["universal_theme_variant"] = str(universal_theme_variant or profile_name)
            cfg["universal_theme_layer"] = "decoration"
        if wizard_owned: cfg["_wizard2_owned"] = True
        pending.append(cfg)

    try:
        prepared=self.project_core.holes.prepare_many(pending)
        if push_undo:
            try: self.push_undo_state(f"A44 RIVETED CRATE THEME {profile_name}")
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.project_core.replace_holes(keep+prepared,modified=True)
    except Exception as exc:
        self._last_riveted_theme_error = str(exc)
        self.log_exception("A44 riveted theme",exc)
        if not silent:
            messagebox.showerror("RIVETED CRATE THEME",str(exc),parent=self)
        return False
    if refresh:
        _riveted_theme_after_change(self)
    text=f"{profile_name}: {len(pending)} rekordów konfig./członów"
    if summaries: text += "; skóra " + ", ".join(summaries)
    if edge_on: text += "; EDGE ARMOR"
    if seam_on and side_selected: text += "; CONTINUOUS SEAM"
    try: self.riveted_theme_status.configure(text=text)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log("A44 RIVETED CRATE THEME: "+text)
    return True


def remove_riveted_crate_theme_kit(self):
    """A44: usuń wyłącznie elementy oznaczone jako część zestawu A44."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany","Odblokuj projekt przed usunięciem RIVETED CRATE THEME.",parent=self); return False
    old=list(getattr(self,"holes",[]) or [])
    keep=[r for r in old if not (isinstance(r,dict) and bool(r.get("riveted_theme_kit",False)))]
    removed=len(old)-len(keep)
    if removed<=0: return False
    try: self.push_undo_state("usunięcie A44 RIVETED CRATE THEME")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.project_core.replace_holes(keep,modified=True); _riveted_theme_after_change(self)
    try: self.riveted_theme_status.configure(text=f"Usunięto {removed} członów/konfiguracji A44; ręczne A41/A42/A43 pozostawiono.")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def get_enclosure_selector_preset_names(self):
    """A47A: proste presety całej obudowy widoczne w głównym UI."""
    return list(enclosure_selector_preset_names())


def get_enclosure_selector_preset_description(self, preset_name):
    return enclosure_selector_preset_description(preset_name)


def get_enclosure_selector_motif_names(self, preset_name):
    return list(enclosure_selector_motif_names(preset_name))


def get_enclosure_selector_default_motif(self, preset_name):
    return enclosure_selector_default_motif(preset_name)


def get_enclosure_selector_motif_description(self, preset_name, motif_name):
    return enclosure_selector_motif_description(preset_name, motif_name)


def get_enclosure_selector_style_names(self, preset_name, motif_name):
    return list(enclosure_selector_style_names(preset_name, motif_name))


def get_enclosure_selector_default_style(self, preset_name, motif_name):
    return enclosure_selector_default_style(preset_name, motif_name)


def get_enclosure_selector_style_description(self, preset_name, motif_name, style_name):
    return enclosure_selector_style_description(preset_name, motif_name, style_name)


def resolve_enclosure_selector(self, preset_name, motif_name=None, style_name=None):
    return enclosure_selector_resolve(preset_name, motif_name, style_name)


def enclosure_selector_from_theme(self, theme_name, variant_name=None):
    # R9.13: nazwa metody przesłania symbol domenowy z _common; dawniej metoda
    # wołała samą siebie (RecursionError), więc szybki selektor zawsze pokazywał
    # pierwszy preset zamiast motywu projektu.
    from caselab_ui.tabs.hardware import _common as _hw_common
    return _hw_common.enclosure_selector_from_theme(theme_name, variant_name)


def get_universal_enclosure_theme_names(self):
    """A47: lista gotowych motywów całej obudowy."""
    return list(enclosure_theme_names())


def get_universal_enclosure_theme_variants(self, theme_name=None):
    name = str(theme_name or (self.universal_theme_name_var.get() if hasattr(self, "universal_theme_name_var") else "") or "")
    try:
        return list(enclosure_theme_variants(name))
    except Exception:
        return []


def refresh_universal_enclosure_theme_variants(self):
    if not hasattr(self, "universal_theme_variant_combo"):
        return
    name = self.universal_theme_name_var.get() if hasattr(self, "universal_theme_name_var") else ""
    values = self.get_universal_enclosure_theme_variants(name)
    current = self.universal_theme_variant_var.get() if hasattr(self, "universal_theme_variant_var") else ""
    self.universal_theme_variant_combo["values"] = values
    if current not in values:
        try:
            self.universal_theme_variant_var.set(enclosure_theme_default_variant(name))
        except Exception:
            self.universal_theme_variant_var.set(values[0] if values else "")


def on_universal_enclosure_theme_changed(self, event=None):
    """A47: po zmianie motywu odśwież wariant i krótki opis warstw."""
    self.refresh_universal_enclosure_theme_variants()
    try:
        selection = normalize_enclosure_theme_selection({
            "theme": self.universal_theme_name_var.get(),
            "variant": self.universal_theme_variant_var.get(),
            "surfaces": self._universal_theme_selected_surfaces(),
        })
        text = enclosure_theme_summary(selection)
        if selection["backend"] == "wood_hifi":
            text += " • drewno + front audio; istniejące otwory są chronione keep-out"
        elif selection["backend"] == "lab_console":
            try:
                spec = self.get_universal_tilting_display_spec(selection)
                text += " • panel pomiarowy/operatorski + " + tilting_display_summary(spec)
            except Exception:
                text += " • panel pomiarowy/operatorski + aktywny moduł ruchomego ekranu"
        elif selection["backend"] == "riveted_a44":
            text += " • delegacja do sprawdzonego A44"
        self.universal_theme_status.configure(text=text)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _universal_theme_selected_surfaces(self):
    result = []
    mapping = (
        ("lid", "universal_theme_lid_var"),
        ("front", "universal_theme_front_var"),
        ("back", "universal_theme_back_var"),
        ("left", "universal_theme_left_var"),
        ("right", "universal_theme_right_var"),
        ("bottom", "universal_theme_bottom_var"),
    )
    for wall, attr in mapping:
        var = getattr(self, attr, None)
        try:
            enabled = bool(var.get()) if var is not None else False
        except Exception:
            enabled = False
        if enabled:
            result.append(wall)
    return result


def _hifi_front_theme_elements(self, surface_w, surface_h, variant_payload):
    """A47: lekki, parametryczny front segmentu audio.

    To nie są jeszcze funkcjonalne otwory pod konkretny enkoder/TFT. Są to
    warstwy stylistyczne: kieszeń ekranu, gałka-model i linia podziału. Gdy na
    froncie istnieją realne otwory, keep-out usuwa kolidujące akcenty.
    """
    sw = max(float(surface_w), 0.0)
    sh = max(float(surface_h), 0.0)
    if sw < 22.0 or sh < 10.0:
        return []
    cfg = dict(variant_payload.get("front_layout", {}) or {})
    recess = max(float(cfg.get("accent_depth", 0.4) or 0.4), 0.1)
    knob_h = max(float(cfg.get("knob_height", 1.8) or 1.8), 0.2)
    silver = str(cfg.get("style", "")).upper().endswith("SILVER")

    display_w = min(max(sw * 0.30, 18.0), 42.0)
    display_h = min(max(sh * 0.23, 5.0), 10.0)
    display_x = -min(sw * 0.16, 17.0)
    display_y = min(sh * 0.10, 4.0)
    knob_d = min(max(sh * 0.30, 5.5), 14.0)
    knob_x = min(sw * 0.31, sw / 2.0 - knob_d / 2.0 - 2.0)
    knob_y = display_y
    sep_w = max(sw - 7.0, sw * 0.70)
    sep_h = 0.55 if not silver else 0.42

    items = [
        WallpaperElement("rounded", display_x, display_y, display_w, display_h, 1.2, 0.0,
                         "hifi_display_bay", "recess", recess),
        WallpaperElement("circle", knob_x, knob_y, knob_d, knob_d, knob_d / 2.0, 0.0,
                         "hifi_volume_knob", "raised", knob_h),
        WallpaperElement("rounded", 0.0, -sh * 0.17, sep_w, sep_h, sep_h / 2.0, 0.0,
                         "hifi_section_line", "recess", max(recess * 0.72, 0.12)),
    ]
    # Trzy małe przyciski/enkodery jako spokojny rytm pod ekranem.
    small_d = min(max(sh * 0.105, 2.0), 3.4)
    base_x = display_x - min(display_w * 0.23, 7.0)
    for idx in range(3):
        items.append(WallpaperElement(
            "circle", base_x + idx * (small_d + 2.4), -sh * 0.16,
            small_d, small_d, small_d / 2.0, 0.0,
            f"hifi_button_{idx+1}", "raised", max(knob_h * 0.42, 0.55),
        ))
    return items


def _build_universal_theme_wall_rows(self, *, wall, pattern, depth, density, margin, clearance,
                                     theme_name, variant_name, layer, wizard_owned=False):
    surf_w, surf_h = self._wallpaper_surface_size(wall)
    if surf_w <= 0.0 or surf_h <= 0.0:
        return [], 0
    generated = generate_wallpaper_elements(
        pattern, surf_w, surf_h, margin=margin, density=density,
    )
    obstacles = self._wallpaper_existing_obstacles(
        wall, ignore_riveted_wallpaper=True, ignore_universal_theme=True,
    )
    accepted, skipped = filter_elements_against_obstacles(generated, obstacles, clearance=clearance)
    if not accepted:
        return [], skipped
    group_id = self.make_compound_group_id("theme")
    instance_id = f"theme:{theme_name}:{variant_name}:{wall}:{group_id}"
    rows = []
    for index, element in enumerate(accepted, start=1):
        row = self._wallpaper_element_to_hole(
            element, wall=wall, mode="mixed", depth=depth, pattern=pattern,
            group_id=group_id, instance_id=instance_id, index=index,
        )
        row["name"] = f"{theme_name} — {wall.upper()} {element.role} #{index}"
        row["group_name"] = f"Motyw {theme_name} — {wall.upper()}"
        row["universal_theme_generated"] = True
        row["universal_theme_name"] = str(theme_name)
        row["universal_theme_variant"] = str(variant_name)
        row["universal_theme_layer"] = str(layer)
        if wizard_owned:
            row["_wizard2_owned"] = True
        rows.append(row)
    return rows, skipped


def _build_universal_hifi_front_rows(self, *, wall, selection, clearance, wizard_owned=False):
    if wall != "front":
        return [], 0
    surf_w, surf_h = self._wallpaper_surface_size(wall)
    elements = self._hifi_front_theme_elements(surf_w, surf_h, selection.get("layers", {}))
    if not elements:
        # normalize_theme_selection przechowuje front_layout bezpośrednio w layers.
        payload = {"front_layout": selection.get("layers", {}).get("front_layout", {})}
        elements = self._hifi_front_theme_elements(surf_w, surf_h, payload)
    obstacles = self._wallpaper_existing_obstacles(
        wall, ignore_riveted_wallpaper=True, ignore_universal_theme=True,
    )
    accepted, skipped = filter_elements_against_obstacles(elements, obstacles, clearance=clearance)
    if not accepted:
        return [], skipped
    group_id = self.make_compound_group_id("hifi_front")
    instance_id = f"theme:hifi-front:{group_id}"
    rows = []
    for index, element in enumerate(accepted, start=1):
        row = self._wallpaper_element_to_hole(
            element, wall="front", mode="mixed", depth=0.4, pattern="AUDIO TOWER FRONT",
            group_id=group_id, instance_id=instance_id, index=index,
        )
        row["name"] = f"{selection['theme']} — FRONT {element.role}"
        row["group_name"] = f"Motyw {selection['theme']} — FRONT LAYOUT"
        row["universal_theme_generated"] = True
        row["universal_theme_name"] = selection["theme"]
        row["universal_theme_variant"] = selection["variant"]
        row["universal_theme_layer"] = "front_layout"
        if wizard_owned:
            row["_wizard2_owned"] = True
        rows.append(row)
    return rows, skipped


def _lab_front_theme_elements(self, surface_w, surface_h, variant_payload):
    """A48/A50: front przyrządu LAB / konsoli operatorskiej.

    Elementy są celowo lekką geometrią funkcjonalno-stylistyczną: płytka wnęka
    ekranu, podniesione pokrętła/klawisze i płytkie strefy BNC/banana. Nie
    zastępują jeszcze konkretnych presetów złączy ani ruchomego modułu TFT.
    Warstwa ``display_assembly`` jest od A50 powiązana z osobnymi częściami do druku.
    """
    sw = max(float(surface_w), 0.0)
    sh = max(float(surface_h), 0.0)
    if sw < 32.0 or sh < 15.0:
        return []

    cfg = dict(variant_payload.get("front_layout", {}) or {})
    style = str(cfg.get("style", "LAB MODERN") or "LAB MODERN").strip().upper()
    recess = max(float(cfg.get("accent_depth", 0.44) or 0.44), 0.10)
    knob_h = max(float(cfg.get("knob_height", 1.8) or 1.8), 0.25)
    port_d = max(float(cfg.get("port_depth", 0.58) or 0.58), 0.15)
    is_console = style.startswith("CONSOLE")
    is_retro = "RETRO" in style
    is_field = "FIELD" in style
    is_bench = "BENCH" in style

    items = []
    if is_console:
        # Konsola: ekran jest szerszy, a elementy operatorskie tworzą dolny pas.
        display_w = min(max(sw * (0.40 if not is_retro else 0.28), 24.0), 58.0)
        display_h = min(max(sh * (0.26 if not is_retro else 0.23), 6.0), 12.0)
        display_x = -min(sw * (0.10 if not is_field else 0.17), 15.0)
        display_y = min(sh * 0.16, 5.0)
        items.append(WallpaperElement(
            "rounded", display_x, display_y, display_w, display_h, 1.2, 0.0,
            "console_display_bay", "recess", recess,
        ))

        knob_d = min(max(sh * (0.24 if not is_retro else 0.29), 5.2), 13.0)
        knob_x = min(sw * 0.34, sw / 2.0 - knob_d / 2.0 - 2.0)
        items.append(WallpaperElement(
            "circle", knob_x, display_y, knob_d, knob_d, knob_d / 2.0, 0.0,
            "console_main_encoder", "raised", knob_h,
        ))

        key_w = min(max(sw * 0.055, 4.0), 7.5)
        key_h = min(max(sh * 0.10, 2.2), 3.8)
        key_count = 5 if not is_retro else 4
        key_pitch = key_w + 2.2
        key_start = display_x - (key_count - 1) * key_pitch / 2.0
        key_y = -min(sh * 0.12, 4.0)
        for idx in range(key_count):
            items.append(WallpaperElement(
                "rounded", key_start + idx * key_pitch, key_y, key_w, key_h,
                min(0.8, key_h / 3.0), 0.0,
                f"console_key_{idx+1}", "raised", max(knob_h * 0.38, 0.55),
            ))

        # Dwa wejścia po lewej; w FIELD są większe i mocniej odseparowane.
        connector_d = min(max(sh * (0.105 if not is_field else 0.125), 2.8), 4.8)
        ports_y = -min(sh * 0.28, 7.0)
        for idx, xfac in enumerate((-0.26, -0.17), start=1):
            items.append(WallpaperElement(
                "circle", sw * xfac, ports_y, connector_d, connector_d,
                connector_d / 2.0, 0.0,
                f"console_port_{idx}", "recess", port_d,
            ))

        if is_retro:
            # Drugi duży regulator daje klasyczny rytm panelu analogowego.
            second_d = knob_d * 0.78
            items.append(WallpaperElement(
                "circle", min(sw * 0.19, knob_x - knob_d * 0.95), display_y,
                second_d, second_d, second_d / 2.0, 0.0,
                "console_aux_knob", "raised", max(knob_h * 0.90, 0.7),
            ))
    else:
        # Przyrząd stołowy LAB: ekran po lewej/środku, sterowanie po prawej,
        # wejścia pomiarowe w dolnej części panelu.
        display_w = min(max(sw * (0.34 if not is_retro else 0.28), 22.0), 48.0)
        display_h = min(max(sh * (0.25 if not is_retro else 0.29), 6.0), 12.0)
        display_x = 0.0 if is_bench else -min(sw * 0.16, 16.0)
        display_y = min(sh * 0.15, 5.0)
        display_role = "lab_meter_window" if is_retro else "lab_display_bay"
        items.append(WallpaperElement(
            "rounded", display_x, display_y, display_w, display_h,
            1.4 if is_retro else 1.0, 0.0,
            display_role, "recess", recess,
        ))

        knob_d = min(max(sh * (0.25 if not is_retro else 0.30), 5.4), 13.5)
        knob_x = min(sw * 0.32, sw / 2.0 - knob_d / 2.0 - 2.0)
        items.append(WallpaperElement(
            "circle", knob_x, display_y, knob_d, knob_d, knob_d / 2.0, 0.0,
            "lab_main_encoder", "raised", knob_h,
        ))
        if is_retro:
            aux_d = knob_d * 0.76
            items.append(WallpaperElement(
                "circle", min(sw * 0.18, knob_x - knob_d * 0.95), display_y,
                aux_d, aux_d, aux_d / 2.0, 0.0,
                "lab_aux_knob", "raised", max(knob_h * 0.88, 0.7),
            ))

        button_d = min(max(sh * 0.095, 2.0), 3.4)
        button_count = 4 if not is_retro else 3
        button_pitch = button_d + 2.2
        button_start = display_x - (button_count - 1) * button_pitch / 2.0
        button_y = -min(sh * 0.11, 3.6)
        for idx in range(button_count):
            items.append(WallpaperElement(
                "circle", button_start + idx * button_pitch, button_y,
                button_d, button_d, button_d / 2.0, 0.0,
                f"lab_button_{idx+1}", "raised", max(knob_h * 0.36, 0.50),
            ))

        connector_d = min(max(sh * 0.115, 2.8), 4.8)
        connector_y = -min(sh * 0.29, 7.5)
        for idx, xfac in enumerate((-0.30, -0.20), start=1):
            items.append(WallpaperElement(
                "circle", sw * xfac, connector_y, connector_d, connector_d,
                connector_d / 2.0, 0.0,
                f"lab_bnc_{idx}", "recess", port_d,
            ))
        banana_d = max(connector_d * 0.78, 2.3)
        for idx, xfac in enumerate((-0.06, 0.02), start=1):
            items.append(WallpaperElement(
                "circle", sw * xfac, connector_y, banana_d, banana_d,
                banana_d / 2.0, 0.0,
                f"lab_banana_{idx}", "recess", max(port_d * 0.82, 0.18),
            ))

    # Delikatna linia dzieląca panel pomaga czytać strefy bez ciężkiej ramki.
    line_w = max(sw - 8.0, sw * 0.72)
    line_h = 0.46 if not is_retro else 0.62
    items.append(WallpaperElement(
        "rounded", 0.0, -min(sh * 0.20, 5.5), line_w, line_h,
        line_h / 2.0, 0.0,
        "lab_console_section_line", "recess", max(recess * 0.65, 0.12),
    ))
    return items


def _build_universal_lab_front_rows(self, *, wall, selection, clearance, wizard_owned=False):
    if wall != "front":
        return [], 0
    surf_w, surf_h = self._wallpaper_surface_size(wall)
    payload = {"front_layout": selection.get("layers", {}).get("front_layout", {})}
    elements = self._lab_front_theme_elements(surf_w, surf_h, payload)
    # A50A: aktywny ruchomy ekran ZASTĘPUJE statyczną wnękę ekranu motywu.
    # Pozostają przyciski, enkodery, gniazda i linie sekcji.
    try:
        _tilt_spec = self.get_universal_tilting_display_spec(selection)
    except Exception:
        _tilt_spec = {"enabled": False}
    if _tilt_spec.get("enabled"):
        _static_display_roles = {"lab_display_bay", "lab_meter_window", "console_display_bay"}
        elements = [e for e in elements if str(getattr(e, "role", "")) not in _static_display_roles]
    if not elements:
        return [], 0
    obstacles = self._wallpaper_existing_obstacles(
        wall, ignore_riveted_wallpaper=True, ignore_universal_theme=True,
    )
    accepted, skipped = filter_elements_against_obstacles(elements, obstacles, clearance=clearance)
    if not accepted:
        return [], skipped
    group_id = self.make_compound_group_id("lab_front")
    instance_id = f"theme:lab-front:{selection['theme']}:{selection['variant']}:{group_id}"
    rows = []
    for index, element in enumerate(accepted, start=1):
        row = self._wallpaper_element_to_hole(
            element, wall="front", mode="mixed", depth=0.45, pattern="LAB / CONSOLE FRONT",
            group_id=group_id, instance_id=instance_id, index=index,
        )
        row["name"] = f"{selection['theme']} — FRONT {element.role}"
        row["group_name"] = f"Motyw {selection['theme']} — FRONT LAYOUT"
        row["universal_theme_generated"] = True
        row["universal_theme_name"] = selection["theme"]
        row["universal_theme_variant"] = selection["variant"]
        row["universal_theme_layer"] = "front_layout"
        row["lab_console_generated"] = True
        if wizard_owned:
            row["_wizard2_owned"] = True
        rows.append(row)
    return rows, skipped


def _project_tft_dimensions_for_tilting(self):
    """A50B: pobierz istniejący TFT/LCD z bieżącego projektu.

    Ruchomy ekran nie powinien wymagać ponownego wpisywania wymiarów, jeżeli
    projekt ma już aktywny zespół TFT na LID. Zwracamy rzeczywiste okno oraz
    kieszeń modułu; panel dostaje dodatkowe ~1.5 mm materiału poza kieszenią.
    """
    try:
        enabled_var = getattr(self, "lid_display_enabled_var", None)
        enabled = bool(enabled_var.get()) if enabled_var is not None else False
    except Exception:
        enabled = False

    def _entry(key, default=0.0):
        try:
            widget = getattr(self, "entries", {}).get(key)
            if widget is None:
                return float(default)
            return float(str(widget.get()).strip().replace(",", "."))
        except Exception:
            return float(default)

    window_w = max(_entry("lid_display_window_w", 0.0), 0.0)
    window_h = max(_entry("lid_display_window_h", 0.0), 0.0)
    pocket_w = max(_entry("lid_display_pocket_w", window_w), window_w)
    pocket_h = max(_entry("lid_display_pocket_h", window_h), window_h)
    pocket_depth = max(_entry("lid_display_pocket_depth", 0.0), 0.0)
    screw_spacing_x = max(_entry("lid_display_screw_spacing_x", 0.0), 0.0)
    screw_spacing_y = max(_entry("lid_display_screw_spacing_y", 0.0), 0.0)
    post_d = max(_entry("lid_display_post_d", 4.5), 2.4)
    screw_d = max(_entry("lid_display_screw_d", 2.2), 1.0)
    try:
        posts_var = getattr(self, "lid_display_posts_enabled_var", None)
        posts_enabled = bool(posts_var.get()) if posts_var is not None else True
    except Exception:
        posts_enabled = True
    if window_w <= 0.0 or window_h <= 0.0:
        return {
            "available": False, "enabled": enabled,
            "reason": "brak prawidłowych wymiarów okna TFT w projekcie",
        }

    # Margines liczony od widocznego okna musi objąć cały moduł/kieszeń i
    # zostawić materiał obudowy panelu poza modułem.
    edge_material = 1.5
    margin_x = max((pocket_w - window_w) / 2.0 + edge_material, 2.0)
    margin_y = max((pocket_h - window_h) / 2.0 + edge_material, 2.0)
    panel_margin = max(margin_x, margin_y)
    return {
        "available": True,
        "enabled": enabled,
        "window_w": window_w,
        "window_h": window_h,
        "module_w": pocket_w,
        "module_h": pocket_h,
        "module_depth": pocket_depth,
        "panel_margin": panel_margin,
        "panel_w": window_w + 2.0 * panel_margin,
        "panel_h": window_h + 2.0 * panel_margin,
        "screw_spacing_x": screw_spacing_x,
        "screw_spacing_y": screw_spacing_y,
        "post_d": post_d,
        "screw_d": screw_d,
        "posts_enabled": posts_enabled,
    }


def _tilting_tft_mount_plan(self, info=None):
    """A50F: wybierz realny sposób zamocowania TFT w ruchomej klapce.

    AUTO używa istniejących otworów/słupków tylko wtedy, gdy ich geometria
    mieści się poza aktywnym oknem. W każdym innym przypadku CaseLab przechodzi
    na uniwersalną, osobną RAMKĘ DOCISKOWĄ przykręcaną od tyłu.
    """
    info = info if isinstance(info, dict) else self._project_tft_dimensions_for_tilting()
    def _v(attr, default):
        obj = getattr(self, attr, None)
        try: return obj.get() if obj is not None else default
        except Exception: return default
    requested = str(_v("tilting_display_mount_mode_var", "AUTO") or "AUTO").strip().upper()
    ww = float(info.get("window_w", 0.0) or 0.0); wh = float(info.get("window_h", 0.0) or 0.0)
    mw = float(info.get("module_w", 0.0) or 0.0); mh = float(info.get("module_h", 0.0) or 0.0)
    spx = float(info.get("screw_spacing_x", 0.0) or 0.0); spy = float(info.get("screw_spacing_y", 0.0) or 0.0)
    pd = float(info.get("post_d", 4.5) or 4.5); pr = pd/2.0
    px = spx/2.0; py = spy/2.0
    valid = bool(info.get("posts_enabled", True)) and spx > pd+2.0 and spy > pd+2.0
    valid = valid and (px+pr <= mw/2.0+3.0 and py+pr <= mh/2.0+3.0)
    valid = valid and (px-pr >= ww/2.0+0.35 or py-pr >= wh/2.0+0.35)
    if requested in {"ŚRUBY Z PROJEKTU", "SRUBY Z PROJEKTU"}:
        mode = "project_screws" if valid else "retainer"
    elif requested == "RAMKA DOCISKOWA":
        mode = "retainer"
    else:
        mode = "project_screws" if valid else "retainer"
    return {
        "requested": requested, "mode": mode, "project_screws_valid": bool(valid),
        "label": ("ŚRUBY Z PROJEKTU" if mode == "project_screws" else "RAMKA DOCISKOWA"),
    }


def _install_tilting_tft_project_autosync(self):
    """A50F: TFT Z PROJEKTU synchronizuje się sam po zmianie parametrów TFT.

    Przycisk ręcznego odświeżania zostaje tylko jako awaryjne wymuszenie.
    """
    if getattr(self, "_tilting_tft_autosync_installed", False):
        return
    self._tilting_tft_autosync_installed = True
    keys = (
        "lid_display_window_w", "lid_display_window_h", "lid_display_pocket_w",
        "lid_display_pocket_h", "lid_display_pocket_depth",
        "lid_display_screw_spacing_x", "lid_display_screw_spacing_y",
        "lid_display_post_d", "lid_display_screw_d",
    )
    def _queue(_event=None):
        try:
            if str(getattr(self, "tilting_display_source_var").get()).strip().upper() != "TFT Z PROJEKTU":
                return
            self.after_idle(lambda: self.sync_tilting_display_from_project(update_status=True))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for key in keys:
        try:
            w = getattr(self, "entries", {}).get(key)
            if w is not None:
                w.bind("<FocusOut>", _queue, add="+")
                w.bind("<Return>", _queue, add="+")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    for attr in ("lid_display_enabled_var", "lid_display_posts_enabled_var"):
        try:
            var = getattr(self, attr, None)
            if var is not None and hasattr(var, "trace_add"):
                var.trace_add("write", lambda *_a: _queue())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def sync_tilting_display_from_project(self, *, update_status=True):
    """A50B: skopiuj wymiary aktywnego TFT projektu do pól ruchomego ekranu."""
    info = self._project_tft_dimensions_for_tilting()
    if not info.get("available"):
        msg = "TFT Z PROJEKTU: " + str(info.get("reason", "brak danych"))
        label = getattr(self, "tilting_display_fit_status", None)
        if update_status and label is not None:
            try: label.configure(text=msg)
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False
    for attr, key in (
        ("tilting_display_window_w_var", "window_w"),
        ("tilting_display_window_h_var", "window_h"),
        ("tilting_display_panel_margin_var", "panel_margin"),
    ):
        var = getattr(self, attr, None)
        if var is not None:
            try: var.set(round(float(info[key]), 2))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        cable_w = float(getattr(self, "tilting_display_cable_slot_w_var").get())
        cable_h = float(getattr(self, "tilting_display_cable_slot_h_var").get())
    except Exception:
        cable_w, cable_h = 8.0, 2.4
    mount_plan = self._tilting_tft_mount_plan(info)
    msg = (
        f"TFT Z PROJEKTU • WYCIĘCIE EKRANU {info['window_w']:.1f}×{info['window_h']:.1f} • "
        f"KIESZEŃ TFT {info['module_w']:.1f}×{info['module_h']:.1f}×{info['module_depth']:.1f} mm • "
        f"MOCOWANIE: {mount_plan['label']} • "
        f"KANAŁ PRZEWODU {cable_w:.1f}×{cable_h:.1f} mm → pod osią zawiasu"
    )
    if not info.get("enabled"):
        msg += " • UWAGA: zespół TFT LID jest obecnie wyłączony"
    label = getattr(self, "tilting_display_fit_status", None)
    if update_status and label is not None:
        try: label.configure(text=msg)
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def get_universal_tilting_display_spec(self, selection=None, *, fit_to_surface=True):
    """A50A: odczytaj jeden wspólny spec ruchomego ekranu.

    Gdy AUTO FIT jest włączony, dokładnie ten sam spec trafia do podglądu,
    punktów mocujących i eksportu STL. Nie ma już lokalnego "przycinania"
    tylko w Mini3D.
    """
    selection = selection if isinstance(selection, dict) else {}
    fallback_position = str(((selection.get("layers", {}) or {}).get("display_assembly", {}) or {}).get("position", "upper_center") or "upper_center")

    def _read(attr, default=None):
        obj = getattr(self, attr, None)
        if obj is None:
            return default
        try:
            return obj.get()
        except Exception:
            return default

    source = str(_read("tilting_display_source_var", "TFT Z PROJEKTU") or "TFT Z PROJEKTU").strip().upper()
    project_tft = self._project_tft_dimensions_for_tilting() if source == "TFT Z PROJEKTU" else {}
    use_project_tft = bool(project_tft.get("available"))

    raw = {
        "enabled": _read("tilting_display_enabled_var", False),
        "auto_fit": _read("tilting_display_auto_fit_var", True),
        "mode": _read("tilting_display_mode_var", "PODNIESIONY"),
        "angle_deg": _read("tilting_display_angle_var", 35.0),
        "position": _read("tilting_display_position_var", "AUTO"),
        "window_w": (project_tft.get("window_w") if use_project_tft else _read("tilting_display_window_w_var", 38.0)),
        "window_h": (project_tft.get("window_h") if use_project_tft else _read("tilting_display_window_h_var", 18.0)),
        "panel_margin": (project_tft.get("panel_margin") if use_project_tft else _read("tilting_display_panel_margin_var", 6.0)),
        "panel_thickness": _read("tilting_display_panel_thickness_var", 2.2),
        "support_width": _read("tilting_display_support_width_var", 4.0),
        "cable_slot_w": _read("tilting_display_cable_slot_w_var", 8.0),
        "cable_slot_h": _read("tilting_display_cable_slot_h_var", 2.4),
        "lock_notch": _read("tilting_display_lock_notch_var", True),
        "hinge_pin_d": _read("tilting_display_hinge_pin_d_var", 2.4),
        "hinge_clearance": _read("tilting_display_hinge_clearance_var", 0.25),
        "hinge_pin_entry_side": _read("tilting_display_hinge_pin_entry_side_var", "PRAWA"),
        "hinge_pin_access_extra": 0.20,
        "mount_hole_d": _read("tilting_display_mount_hole_d_var", 3.0),
        "mount_mode": _read("tilting_display_mount_mode_var", "AUTO"),
        "retainer_thickness": _read("tilting_display_retainer_thickness_var", 1.8),
        "retainer_screw_d": _read("tilting_display_retainer_screw_d_var", 2.0),
        "retainer_clearance": _read("tilting_display_retainer_clearance_var", 0.30),
        "retainer_overlap": _read("tilting_display_retainer_overlap_var", 1.6),
        "pcb_clearance": _read("tilting_display_pcb_clearance_var", 0.30),
        "locator_enabled": _read("tilting_display_locator_enabled_var", True),
        "locator_clearance": _read("tilting_display_locator_clearance_var", 0.18),
        "strain_relief_enabled": _read("tilting_display_strain_relief_enabled_var", True),
        "strain_relief_offset": 1.2,
        "retainer_boss_height": 0.80,
        "lid_integration_mode": _read("tilting_display_lid_integration_mode_var", "ZLICOWANY Z LID"),
        "lid_flush_gap": _read("tilting_display_lid_flush_gap_var", 0.45),
        "hinge_motion_clearance": _read("tilting_display_hinge_motion_clearance_var", 0.40),
    }
    spec = normalize_tilting_display_spec(raw, fallback_position=fallback_position)
    spec["source"] = ("project_tft" if use_project_tft else "manual")
    if use_project_tft:
        spec["source_module_w"] = float(project_tft.get("module_w", spec["panel_w"]))
        spec["source_module_h"] = float(project_tft.get("module_h", spec["panel_h"]))
        spec["source_module_depth"] = float(project_tft.get("module_depth", 0.0))
        spec["source_display_enabled"] = bool(project_tft.get("enabled", False))
        try:
            spec["mount_plan"] = self._tilting_tft_mount_plan(project_tft)
        except Exception:
            spec["mount_plan"] = {"mode": "retainer", "label": "RAMKA DOCISKOWA"}
    if fit_to_surface and spec.get("enabled") and spec.get("auto_fit", True):
        try:
            # A50C: ruchomy TFT należy do LID, więc walidujemy/dopasowujemy do
            # powierzchni pokrywy, nie do niskiej ściany FRONT. Fizycznego TFT
            # z projektu nie skalujemy — jedynie sprawdzamy, czy się mieści.
            surf_w, surf_h = self._wallpaper_surface_size("lid")
            source_meta = {k: v for k, v in spec.items() if str(k).startswith("source")}
            if spec.get("source") == "project_tft":
                margin_w = max(float(surf_w) * 0.90, float(surf_w) - 6.0) if float(surf_w) > 0 else float(spec["panel_w"])
                margin_h = max(float(surf_h) * 0.86, float(surf_h) - 8.0) if float(surf_h) > 0 else float(spec["panel_h"])
                valid = float(spec["panel_w"]) <= margin_w + 1e-6 and float(spec["panel_h"]) <= margin_h + 1e-6
                spec.update({
                    "auto_fit_applied": False,
                    "auto_fit_scale": 1.0,
                    "auto_fit_valid": bool(valid),
                    "fit_surface_w": float(surf_w),
                    "fit_surface_h": float(surf_h),
                    "fit_max_panel_w": float(margin_w),
                    "fit_max_panel_h": float(margin_h),
                    "requested_window_w": float(spec["window_w"]),
                    "requested_window_h": float(spec["window_h"]),
                    "requested_panel_w": float(spec["panel_w"]),
                    "requested_panel_h": float(spec["panel_h"]),
                })
            else:
                spec = fit_tilting_display_spec_to_surface(
                    spec, surf_w, surf_h, fallback_position=fallback_position,
                    max_width_ratio=0.86, max_height_ratio=0.78,
                )
            spec.update(source_meta)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return spec


def _sync_tilting_display_autofit_to_ui(self, selection=None):
    """A50A: wpisz do pól UI faktyczne wymiary po AUTO FIT i pokaż komunikat."""
    requested = self.get_universal_tilting_display_spec(selection, fit_to_surface=False)
    fitted = self.get_universal_tilting_display_spec(selection, fit_to_surface=True)
    self._last_tilting_display_fit_info = dict(fitted)
    # Przy źródle projektowym pola W/H są tylko lustrem danych TFT projektu.
    # Pokazujemy wartości źródłowe, a nie wynik AUTO FIT, aby nie sugerować,
    # że CaseLab zmienił rzeczywisty wyświetlacz zapisany w LID/TFT.
    if requested.get("source") == "project_tft":
        for attr, key in (
            ("tilting_display_window_w_var", "window_w"),
            ("tilting_display_window_h_var", "window_h"),
            ("tilting_display_panel_margin_var", "panel_margin"),
        ):
            var = getattr(self, attr, None)
            if var is not None:
                try: var.set(round(float(requested[key]), 2))
                except Exception:  # noqa: E722
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if fitted.get("enabled") and fitted.get("source") == "project_tft" and fitted.get("auto_fit_valid") is False:
        msg = (
            f"TFT Z PROJEKTU: panel {fitted['panel_w']:.1f}×{fitted['panel_h']:.1f} mm NIE MIEŚCI SIĘ "
            f"na LID {fitted.get('fit_surface_w',0):.1f}×{fitted.get('fit_surface_h',0):.1f} mm — fizycznego TFT nie skaluję."
        )
    elif fitted.get("enabled") and fitted.get("auto_fit", True) and fitted.get("auto_fit_applied"):
        if requested.get("source") != "project_tft":
            for attr, key in (
                ("tilting_display_window_w_var", "window_w"),
                ("tilting_display_window_h_var", "window_h"),
                ("tilting_display_panel_margin_var", "panel_margin"),
            ):
                var = getattr(self, attr, None)
                if var is not None:
                    try: var.set(round(float(fitted[key]), 2))
                    except Exception:  # noqa: E722
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        source_label = "TFT Z PROJEKTU • " if requested.get("source") == "project_tft" else "RĘCZNIE • "
        msg = (
            source_label + f"AUTO FIT: okno {requested['window_w']:.1f}×{requested['window_h']:.1f} → "
            f"{fitted['window_w']:.1f}×{fitted['window_h']:.1f} mm • "
            f"panel {fitted['panel_w']:.1f}×{fitted['panel_h']:.1f} mm • "
            f"LID {fitted.get('fit_surface_w',0):.1f}×{fitted.get('fit_surface_h',0):.1f} mm"
        )
    elif fitted.get("enabled") and fitted.get("auto_fit", True):
        source_label = "TFT Z PROJEKTU • " if requested.get("source") == "project_tft" else "RĘCZNIE • "
        msg = (
            source_label + f"AUTO FIT: bez zmiany • panel {fitted['panel_w']:.1f}×{fitted['panel_h']:.1f} mm "
            f"mieści się na LID {fitted.get('fit_surface_w',0):.1f}×{fitted.get('fit_surface_h',0):.1f} mm"
        )
    elif fitted.get("enabled"):
        msg = "AUTO FIT wyłączony — CaseLab nie zmienia wymiarów panelu."
    else:
        msg = "Ruchomy ekran wyłączony."
    if fitted.get("enabled"):
        msg += (
            f" • PCB luz {float(fitted.get('pcb_clearance',0.30)):.2f}→{float(fitted.get('locator_clearance',0.18)):.2f} mm"
            f" • prowadniki {'ON' if fitted.get('locator_enabled',True) else 'OFF'}"
            f" • przewód S {'ON' if fitted.get('strain_relief_enabled',True) else 'OFF'}"
            + (
                f" • ZLICOWANY LID {float(fitted.get('lid_flush_gap',0.45)):.2f} mm"
                if fitted.get('lid_integration_mode','flush') == 'flush'
                else " • KLASYCZNY / NA LID"
            )
        )
    label = getattr(self, "tilting_display_fit_status", None)
    if label is not None:
        try:
            label.configure(text=msg)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return fitted


def _tilting_display_theme_elements(self, surface_w, surface_h, selection, spec):
    """A50: warstwa roboczego podglądu + realnych punktów montażowych na FRONT.

    Panel/wsporniki są oznaczane jako preview-only i nie trafiają do produkcyjnego
    SCAD BODY. Fizyczna obudowa dostaje tylko dwa otwory bazy oraz przepust kabla;
    panel i baza są osobnymi częściami STL A50.
    """
    spec = normalize_tilting_display_spec(spec, fallback_position=((selection.get("layers", {}) or {}).get("display_assembly", {}) or {}).get("position", "upper_center"))
    if not spec.get("enabled"):
        return []
    sw = max(float(surface_w), 0.0)
    sh = max(float(surface_h), 0.0)
    if sw < 34.0 or sh < 18.0:
        return []

    # A50A: spec jest już proporcjonalnie dopasowany. Tutaj nie tniemy osobno
    # W/H, bo to deformowało ekran i rozjeżdżało podgląd z osobnym STL.
    panel_w = float(spec["panel_w"])
    panel_h = float(spec["panel_h"])
    projected_h = float(spec["projected_panel_h"])
    lift_h = float(spec["lift_h"])
    support_w = min(float(spec["support_width"]), max(sw * 0.10, 1.0))
    cable_w = min(float(spec["cable_slot_w"]), panel_w * 0.5)
    cable_h = min(float(spec["cable_slot_h"]), max(panel_h * 0.12, 0.8))
    angle = float(spec["angle_deg"])
    position = str(spec.get("position", "upper_center"))
    margin_x = panel_w / 2.0 + 4.0
    if position == "upper_left":
        center_x = -min(sw * 0.16, sw / 2.0 - margin_x)
    else:
        center_x = 0.0

    # Panel siedzi w górnej połowie frontu. Im większy kąt, tym wyżej przesuwamy
    # górną krawędź i skracamy rzut pionowy prostokąta panelu.
    center_y = min(sh * 0.18 + lift_h * 0.25, sh / 2.0 - projected_h / 2.0 - 2.0)
    hinge_y = center_y - projected_h / 2.0 + 1.4
    panel_depth = max(float(spec["panel_thickness"]), 0.8)
    bezel_depth = max(panel_depth * 0.55, 0.9)
    recess_depth = max(panel_depth * 0.45, 0.8)

    items = [
        WallpaperElement(
            "rounded", center_x, center_y, panel_w, projected_h, 1.4, 0.0,
            "tilt_display_panel", "raised", panel_depth,
        ),
        WallpaperElement(
            "rounded", center_x, center_y,
            min(float(spec["window_w"]), max(panel_w - 4.0, 8.0)),
            min(float(spec["window_h"]) * (projected_h / max(panel_h, 0.001)), max(projected_h - 4.0, 4.0)),
            1.0, 0.0, "tilt_display_window", "recess", recess_depth,
        ),
        WallpaperElement(
            "rounded", center_x, hinge_y, max(panel_w * 0.52, 10.0), max(panel_h * 0.10, 1.6),
            0.8, 0.0, "tilt_display_hinge", "raised", max(panel_depth * 0.65, 0.8),
        ),
        WallpaperElement(
            "rounded", center_x, center_y - projected_h / 2.0 - 1.4, cable_w, cable_h,
            min(cable_h / 2.0, 0.8), 0.0, "tilt_display_cable_slot", "recess", max(recess_depth * 0.85, 0.6),
        ),
    ]
    # A50A: wsporniki są małymi ramionami przy osi zawiasu, nie pionowymi
    # słupami na prawie całą wysokość panelu.
    support_h = max(4.0, min(projected_h * 0.28, 8.0))
    support_offset = panel_w / 2.0 - support_w / 2.0 - 1.2
    support_y = hinge_y + support_h * 0.45
    for side, direction in (("left", -1.0), ("right", 1.0)):
        items.append(WallpaperElement(
            "rounded", center_x + direction * support_offset, support_y,
            support_w, support_h, min(0.9, support_w / 3.0), 0.0,
            f"tilt_display_support_{side}", "raised", max(panel_depth * 0.80, 0.95),
        ))
    if angle >= 18.0 and bool(spec.get("lock_notch", True)):
        notch_w = max(panel_w * 0.10, 2.0)
        notch_h = max(projected_h * 0.12, 1.4)
        items.append(WallpaperElement(
            "rounded", center_x + panel_w * 0.30, center_y + projected_h * 0.28,
            notch_w, notch_h, min(0.6, notch_h / 3.0), 0.0,
            "tilt_display_lock_stop", "recess", max(recess_depth * 0.90, 0.7),
        ))

    # A50: realne punkty montażowe osobnej bazy. Te trzy elementy MUSZĄ
    # pozostać w produkcyjnym BODY/FRONT, bo są interfejsem z częścią STL.
    base_w = panel_w + max(8.0, support_w * 2.0)
    mount_spacing = max(base_w - 12.0, 10.0)
    mount_d = min(max(float(spec.get("mount_hole_d", 3.0)), 1.6), 5.0)
    max_half_spacing = max(sw / 2.0 - mount_d / 2.0 - 2.0, 2.0)
    mount_half = min(mount_spacing / 2.0, max_half_spacing)
    mount_y = hinge_y
    items.extend([
        WallpaperElement("circle", center_x - mount_half, mount_y, mount_d, mount_d, mount_d/2.0, 0.0,
                         "tilt_display_mount_hole_left", "cut", max(panel_depth + 2.0, 3.0)),
        WallpaperElement("circle", center_x + mount_half, mount_y, mount_d, mount_d, mount_d/2.0, 0.0,
                         "tilt_display_mount_hole_right", "cut", max(panel_depth + 2.0, 3.0)),
        WallpaperElement("rounded", center_x, mount_y, cable_w, cable_h, min(cable_h/2.0, 0.8), 0.0,
                         "tilt_display_body_cable_pass", "cut", max(panel_depth + 2.0, 3.0)),
    ])
    return items


def _build_universal_display_assembly_rows(self, *, wall, selection, clearance, wizard_owned=False):
    if wall != "front":
        return [], 0
    # A50C: ruchomy ekran nie jest już zbiorem pseudo-otworów na FRONT.
    # Całość jest generowana przez nowy LID + klapkę TFT w SCAD/Mini3D.
    return [], 0

    display_meta = ((selection.get("layers", {}) or {}).get("display_assembly", {}) or {})
    if str(display_meta.get("kind", "")).strip().lower() not in {"reserved_tilting", "tilting_display", "tilting_display_ready"}:
        return [], 0
    spec = self.get_universal_tilting_display_spec(selection)
    if not spec.get("enabled"):
        return [], 0
    surf_w, surf_h = self._wallpaper_surface_size(wall)
    elements = self._tilting_display_theme_elements(surf_w, surf_h, selection, spec)
    if not elements:
        return [], 0
    obstacles = self._wallpaper_existing_obstacles(
        wall, ignore_riveted_wallpaper=True, ignore_universal_theme=True,
    )
    accepted, skipped = filter_elements_against_obstacles(elements, obstacles, clearance=clearance)
    if not accepted:
        return [], skipped
    group_id = self.make_compound_group_id("display_assembly")
    instance_id = f"theme:display:{selection['theme']}:{selection['variant']}:{group_id}"
    rows = []
    for index, element in enumerate(accepted, start=1):
        row = self._wallpaper_element_to_hole(
            element, wall="front", mode="mixed", depth=max(float(spec.get("panel_thickness", 2.2)), 0.6),
            pattern="TILTING DISPLAY ASSEMBLY",
            group_id=group_id, instance_id=instance_id, index=index,
        )
        row["name"] = f"{selection['theme']} — DISPLAY {element.role}"
        row["group_name"] = f"Motyw {selection['theme']} — DISPLAY ASSEMBLY"
        row["universal_theme_generated"] = True
        row["universal_theme_name"] = selection["theme"]
        row["universal_theme_variant"] = selection["variant"]
        row["universal_theme_layer"] = "display_assembly"
        row["display_assembly_generated"] = True
        row["display_assembly_mode"] = spec.get("mode")
        row["display_assembly_angle_deg"] = float(spec.get("angle_deg", 0.0))
        row["display_assembly_position"] = spec.get("position")
        # A50: tylko punkty montażowe/cable pass są geometrią BODY. Pozostałe
        # człony istnieją po to, aby szybki 2D/Mini3D nadal pokazywał ruchomy panel.
        _physical_roles = {
            "tilt_display_mount_hole_left", "tilt_display_mount_hole_right",
            "tilt_display_body_cable_pass",
        }
        row["display_assembly_preview_only"] = str(element.role) not in _physical_roles
        if wizard_owned:
            row["_wizard2_owned"] = True
        rows.append(row)
    return rows, skipped


def apply_universal_enclosure_theme(
    self, *, theme_name=None, variant_name=None, surfaces=None,
    push_undo=True, refresh=True, wizard_owned=False, silent=False,
):
    """A47: zastosuj jeden motyw całej obudowy przez wspólny kontrakt warstw."""
    self._last_universal_theme_error = ""
    if self._project_edit_is_locked():
        self._last_universal_theme_error = "projekt jest zablokowany"
        if not silent:
            messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed zastosowaniem motywu obudowy.", parent=self)
        return False

    if theme_name is None:
        theme_name = self.universal_theme_name_var.get() if hasattr(self, "universal_theme_name_var") else enclosure_theme_names()[0]
    if variant_name is None:
        variant_name = self.universal_theme_variant_var.get() if hasattr(self, "universal_theme_variant_var") else ""
    if surfaces is None:
        surfaces = self._universal_theme_selected_surfaces()
    selection = normalize_enclosure_theme_selection({
        "theme": theme_name, "variant": variant_name, "surfaces": list(surfaces or []),
    })
    if not selection["surfaces"]:
        self._last_universal_theme_error = "nie wybrano żadnej powierzchni"
        if not silent:
            messagebox.showwarning("Motyw obudowy", "Wybierz co najmniej jedną powierzchnię.", parent=self)
        return False

    backend = selection["backend"]
    # A50C: LID z ruchomym TFT jest niezależny od motywu obudowy. Działa
    # również np. z AUDIO TOWER / WOOD, o ile projekt ma aktywny TFT.
    try:
        _tilt_spec = self._sync_tilting_display_autofit_to_ui(selection)
        if _tilt_spec.get("enabled") and _tilt_spec.get("source") == "project_tft" and _tilt_spec.get("auto_fit_valid") is False:
            raise ValueError(
                f"Fizyczny TFT/panel {_tilt_spec['panel_w']:.1f}×{_tilt_spec['panel_h']:.1f} mm "
                f"nie mieści się na LID {_tilt_spec.get('fit_surface_w',0):.1f}×{_tilt_spec.get('fit_surface_h',0):.1f} mm."
            )
    except Exception as exc:
        self._last_universal_theme_error = f"LID z ruchomym TFT: {exc}"
        if not silent:
            messagebox.showerror("LID z ruchomym TFT", str(exc), parent=self)
        return False
    if backend == "riveted_a44":
        ok = self.apply_riveted_crate_theme_kit(
            profile_name=selection["profile"] or selection["variant"],
            skin_walls=selection["surfaces"],
            components={"skin": True, "edge": True, "seam": True},
            target_body=any(w in {"front", "back", "left", "right", "bottom"} for w in selection["surfaces"]),
            target_lid="lid" in selection["surfaces"],
            push_undo=push_undo, refresh=refresh, wizard_owned=wizard_owned, silent=silent,
            universal_theme_name=selection["theme"], universal_theme_variant=selection["variant"],
        )
        if ok:
            try: self.universal_theme_status.configure(text="Zastosowano: " + enclosure_theme_summary(selection))
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        else:
            self._last_universal_theme_error = str(getattr(self, "_last_riveted_theme_error", "nie udało się zastosować backendu A44"))
        return bool(ok)

    if backend not in {"wood_hifi", "lab_console"}:
        self._last_universal_theme_error = f"brak adaptera wykonawczego dla {selection['theme']}"
        if not silent:
            messagebox.showerror("Motyw obudowy", f"Brak adaptera wykonawczego dla {selection['theme']}.", parent=self)
        return False

    try:
        params = self.read_params()
        if isinstance(params, dict) and str(params.get("case_shape", "prostokątna")).strip().lower().startswith("okr"):
            raise ValueError(f"{selection['theme']} jest obecnie przeznaczony dla obudowy prostokątnej / rounded box")
        surface_cfg = dict(selection["layers"].get("surface", {}) or {})
        density = str(surface_cfg.get("density", "Średnia") or "Średnia")
        margin = max(float(surface_cfg.get("margin", 2.6) or 2.6), 0.0)
        clearance = max(float(surface_cfg.get("clearance", 1.5) or 1.5), 0.0)

        if backend == "wood_hifi":
            wood_pattern = str(surface_cfg.get("wood_pattern", "WOOD GRAIN — WALNUT"))
            front_pattern = str(surface_cfg.get("front_pattern", "BRUSHED PANEL — HORIZONTAL"))
            wood_depth = max(float(surface_cfg.get("wood_depth", 0.3) or 0.3), 0.05)
            front_depth = max(float(surface_cfg.get("front_depth", 0.18) or 0.18), 0.05)
            front_walls = set(surface_cfg.get("front_walls", ("front", "back")) or ())
            panel_pattern = panel_depth = None
        else:
            panel_pattern = str(surface_cfg.get("panel_pattern", "BRUSHED PANEL — FINE"))
            panel_depth = max(float(surface_cfg.get("panel_depth", 0.16) or 0.16), 0.05)
            wood_pattern = front_pattern = None
            wood_depth = front_depth = None
            front_walls = set()
    except Exception as exc:
        self._last_universal_theme_error = str(exc)
        if not silent:
            messagebox.showerror(selection["theme"], f"Niepoprawna konfiguracja: {exc}", parent=self)
        return False

    pending = []
    skipped_total = 0
    summaries = []
    try:
        for wall in selection["surfaces"]:
            if backend == "wood_hifi":
                if wall in front_walls:
                    pattern, depth, layer = front_pattern, front_depth, "surface_front"
                else:
                    # BOTTOM lub nietypowy wybór też może dostać drewno; użytkownik
                    # jawnie zaznaczył tę powierzchnię w A47/A48.
                    pattern, depth, layer = wood_pattern, wood_depth, "surface_wood"
            else:
                pattern, depth, layer = panel_pattern, panel_depth, "surface_lab"
            rows, skipped = self._build_universal_theme_wall_rows(
                wall=wall, pattern=pattern, depth=depth, density=density,
                margin=margin, clearance=clearance, theme_name=selection["theme"],
                variant_name=selection["variant"], layer=layer, wizard_owned=wizard_owned,
            )
            pending.extend(rows)
            skipped_total += skipped
            summaries.append(f"{wall.upper()} {len(rows)}")

        if "front" in selection["surfaces"]:
            if backend == "wood_hifi":
                front_rows, skipped = self._build_universal_hifi_front_rows(
                    wall="front", selection=selection, clearance=clearance, wizard_owned=wizard_owned,
                )
            else:
                front_rows, skipped = self._build_universal_lab_front_rows(
                    wall="front", selection=selection, clearance=clearance, wizard_owned=wizard_owned,
                )
            pending.extend(front_rows)
            skipped_total += skipped
            if front_rows:
                summaries.append(f"FRONT-LAYOUT {len(front_rows)}")

        if backend == "lab_console" and "front" in selection["surfaces"]:
            display_rows, skipped = self._build_universal_display_assembly_rows(
                wall="front", selection=selection, clearance=clearance, wizard_owned=wizard_owned,
            )
            pending.extend(display_rows)
            skipped_total += skipped
            if display_rows:
                summaries.append(f"DISPLAY {len(display_rows)}")

        if not pending:
            raise ValueError("brak bezpiecznego miejsca na elementy motywu po uwzględnieniu keep-out")

        old = list(getattr(self, "holes", []) or [])
        keep = [row for row in old if not (
            isinstance(row, dict) and (
                bool(row.get("universal_theme_generated", False)) or
                bool(row.get("riveted_theme_kit", False))
            )
        )]
        prepared = self.project_core.holes.prepare_many(pending)
        if push_undo:
            try: self.push_undo_state(f"A47 UNIVERSAL THEME {selection['theme']} {selection['variant']}")
            except Exception:  # noqa: E722
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self.project_core.replace_holes(keep + prepared, modified=True)
    except Exception as exc:
        self._last_universal_theme_error = str(exc)
        try: self.log_exception("A47 universal theme", exc)
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if not silent:
            messagebox.showerror("Motyw obudowy", str(exc), parent=self)
        return False

    if refresh:
        _riveted_theme_after_change(self)
    text = f"{selection['theme']} / {selection['variant']}: " + ", ".join(summaries)
    if skipped_total:
        text += f" • keep-out pominął {skipped_total} elementów"
    try: self.universal_theme_status.configure(text=text)
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.write_log("A47 UNIVERSAL THEME: " + text)
    return True


def remove_universal_enclosure_theme(self):
    """A47: usuń tylko elementy utworzone przez nadrzędny system motywów."""
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed usunięciem motywu.", parent=self)
        return False
    old = list(getattr(self, "holes", []) or [])
    keep = [row for row in old if not (isinstance(row, dict) and bool(row.get("universal_theme_generated", False)))]
    removed = len(old) - len(keep)
    if removed <= 0:
        try: self.universal_theme_status.configure(text="Brak aktywnego motywu obudowy do usunięcia.")
        except Exception:  # noqa: E722
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return False
    try: self.push_undo_state("usunięcie A47 UNIVERSAL THEME")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.project_core.replace_holes(keep, modified=True)
    _riveted_theme_after_change(self)
    try: self.universal_theme_status.configure(text=f"Usunięto {removed} elementów aktywnego motywu obudowy.")
    except Exception:  # noqa: E722
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def fill_selected_wall_with_wallpaper(self):
    """W1745O1: automatycznie wypełnij wskazaną ścianę tapetą z ochroną słupków.

    Wzór jest liczony od wymiaru ściany. Jeżeli na tej ścianie istnieją już
    otwory lub elementy mocujące, każdy moduł tapety, który wszedłby w ich strefę
    powiększoną o zadany luz, jest pomijany. Cała tapeta to jedna transakcja Undo.
    """
    if self._project_edit_is_locked():
        messagebox.showwarning("Projekt zablokowany", "Odblokuj projekt przed dodaniem tapety.", parent=self)
        return False

    wall = str(getattr(self, "wallpaper_wall_var", None).get() if hasattr(self, "wallpaper_wall_var") else "lid").strip().lower()
    pattern = str(getattr(self, "wallpaper_pattern_var", None).get() if hasattr(self, "wallpaper_pattern_var") else "HEX MESH").strip().upper()
    density = str(getattr(self, "wallpaper_density_var", None).get() if hasattr(self, "wallpaper_density_var") else "Średnia").strip()
    mode = str(getattr(self, "wallpaper_mode_var", None).get() if hasattr(self, "wallpaper_mode_var") else "cut").strip().lower()
    is_riveted = pattern.startswith("RIVETED METAL")
    if mode not in {"cut", "recess", "raised", "mixed"}:
        mode = "mixed" if is_riveted else "cut"
    if is_riveted and mode == "cut":
        # Nitowana blacha ma być fakturą, nie perforacją.
        mode = "mixed"
        if hasattr(self, "wallpaper_mode_var"):
            self.wallpaper_mode_var.set("mixed")
    if not is_riveted and mode == "mixed":
        mode = "recess"

    try:
        margin = max(float(self.wallpaper_margin_var.get() or "3.0"), 0.0)
        clearance = max(float(self.wallpaper_clearance_var.get() or "1.5"), 0.0)
        angle = float(self.wallpaper_angle_var.get() or "35")
        depth = max(float(self.wallpaper_depth_var.get() or "0.6"), 0.05)
        rivet_diameter = max(float(getattr(self, "wallpaper_rivet_diameter_var", None).get() or "2.2"), 1.0) if hasattr(self, "wallpaper_rivet_diameter_var") else 2.2
        rivet_pitch = max(float(getattr(self, "wallpaper_rivet_pitch_var", None).get() or "10.0"), 3.0) if hasattr(self, "wallpaper_rivet_pitch_var") else 10.0
        rivet_height = max(float(getattr(self, "wallpaper_rivet_height_var", None).get() or "0.7"), 0.1) if hasattr(self, "wallpaper_rivet_height_var") else 0.7
        rivet_profile = str(getattr(self, "wallpaper_rivet_profile_var", None).get() or "DOME").strip().upper() if hasattr(self, "wallpaper_rivet_profile_var") else "DOME"
        if rivet_profile not in {"DOME", "FLAT", "COUNTERSUNK"}:
            rivet_profile = "DOME"
        rivet_head_height = max(float(getattr(self, "wallpaper_rivet_head_height_var", None).get() or "0.55"), 0.0) if hasattr(self, "wallpaper_rivet_head_height_var") else 0.55
        rivet_head_height = min(rivet_head_height, rivet_height)
        seam_depth = max(float(getattr(self, "wallpaper_seam_depth_var", None).get() or "0.5"), 0.1) if hasattr(self, "wallpaper_seam_depth_var") else 0.5
        seam_width = max(float(getattr(self, "wallpaper_seam_width_var", None).get() or "0.9"), 0.35) if hasattr(self, "wallpaper_seam_width_var") else 0.9
        if hasattr(self, "wallpaper_rivet_rows_var"):
            rivet_rows = 2 if int(float(self.wallpaper_rivet_rows_var.get() or "1")) >= 2 else 1
        else:
            rivet_rows = 1
        if hasattr(self, "wallpaper_corner_plate_size_var"):
            corner_plate_size = max(float(self.wallpaper_corner_plate_size_var.get() or "11.0"), 6.0)
        else:
            corner_plate_size = 11.0
        smart_rivet_spacing = bool(getattr(self, "wallpaper_rivet_auto_spacing_var", None).get()) if hasattr(self, "wallpaper_rivet_auto_spacing_var") else True
        rivet_corner_guard = max(float(getattr(self, "wallpaper_rivet_corner_guard_var", None).get() or "6.5"), 0.0) if hasattr(self, "wallpaper_rivet_corner_guard_var") else 6.5
    except Exception as exc:
        messagebox.showerror("Tapeta ściany", f"Niepoprawny parametr tapety: {exc}", parent=self)
        return False

    surf_w, surf_h = self._wallpaper_surface_size(wall)
    if surf_w <= 0.0 or surf_h <= 0.0:
        messagebox.showwarning("Tapeta ściany", "Nie można odczytać wymiaru wybranej ściany.", parent=self)
        return False
    if margin * 2.0 >= min(surf_w, surf_h):
        messagebox.showwarning("Tapeta ściany", "Margines jest zbyt duży dla tej ściany.", parent=self)
        return False

    try:
        generated = generate_wallpaper_elements(
            pattern,
            surf_w,
            surf_h,
            margin=margin,
            density=density,
            angle=angle,
            rivet_diameter=rivet_diameter,
            rivet_pitch=rivet_pitch,
            rivet_height=rivet_height,
            seam_width=seam_width,
            seam_depth=seam_depth,
            rivet_rows=rivet_rows,
            corner_plate_size=corner_plate_size,
            smart_rivet_spacing=smart_rivet_spacing,
            rivet_corner_guard=rivet_corner_guard,
        )
    except Exception as exc:
        self.log_exception("wallpaper generation", exc)
        messagebox.showerror("Tapeta ściany", str(exc), parent=self)
        return False

    obstacles = []
    skipped = 0
    avoid = bool(getattr(self, "wallpaper_avoid_holes_var", None).get() if hasattr(self, "wallpaper_avoid_holes_var") else True)
    accepted = list(generated)
    if avoid:
        obstacles = self._wallpaper_existing_obstacles(wall)
        accepted, skipped = filter_elements_against_obstacles(
            generated,
            obstacles,
            clearance=clearance,
        )

    if not accepted:
        if hasattr(self, "wallpaper_status"):
            self.wallpaper_status.configure(text=f"Brak miejsca na tapetę {pattern}: wszystkie moduły kolidują lub są poza marginesem.")
        messagebox.showwarning(
            "Tapeta ściany",
            "Nie pozostał żaden bezpieczny element tapety. Zmniejsz gęstość/luz albo margines.",
            parent=self,
        )
        return False

    group_id = self.make_compound_group_id("wallpaper")
    instance_id = f"wallpaper:{group_id}"
    pending = [
        self._wallpaper_element_to_hole(
            element,
            wall=wall,
            mode=mode,
            depth=depth,
            pattern=pattern,
            group_id=group_id,
            instance_id=instance_id,
            index=i,
            rivet_profile=rivet_profile,
            rivet_head_height=rivet_head_height,
        )
        for i, element in enumerate(accepted, start=1)
    ]

    result = self.project_controller.add_holes(self, pending, source=f"wallpaper:{pattern}")
    first_index = result.indices[0] if result.indices else None
    self._finish_preset_add_nonblocking(f"Tapeta {pattern}", first_index, record_usage=False)

    msg = (
        f"{wall.upper()}: {pattern} — dodano {len(pending)} elementów"
        + (f", pominięto {skipped} przy otworach/słupkach/mocowaniach" if avoid else "")
        + f". Margines {margin:g} mm, luz {clearance:g} mm."
        + ((f" Nity Ø{rivet_diameter:g} / cel {rivet_pitch:g} mm; {rivet_profile}, główka {rivet_head_height:g} mm; tryb {mode}."
            + (f" AUTO spacing, narożnik ≥{rivet_corner_guard:g} mm." if smart_rivet_spacing else "")) if is_riveted else "")
        + (f" Rzędy {rivet_rows}; blacha narożna {corner_plate_size:g} mm." if pattern in {"RIVETED METAL — DOUBLE FRAME", "RIVETED METAL — CORNER PLATES", "RIVETED METAL — CRATE ARMOR"} else "")
    )
    if hasattr(self, "wallpaper_status"):
        self.wallpaper_status.configure(text=msg)
    self.write_log(f"W1745O1 tapeta: {msg}")
    return True
