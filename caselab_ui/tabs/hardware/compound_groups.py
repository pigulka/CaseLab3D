"""Grupy elementów: zawijanie na narożniku, dopasowanie do obrysu, transformacje i powielanie.

R9.12I: wydzielone z caselab_ui/tabs/hardware_tabs.py bez zmian logiki.
Funkcje z argumentem ``self`` instaluje w CaseLabApp
hardware_tabs.install_hardware_tab_methods.
"""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)

from caselab_ui.tabs.hardware._common import (  # noqa: F401
    copy,
    fit_hole_to_case_outline,
    messagebox,
    nearest_vertical_corner_target,
    simpledialog,
    time,
    tk,
    ttk,
    vertical_corner_wrap_conflict_report,
    vertical_corner_wrap_group_bridge_report,
    vertical_corner_wrap_group_safety_shift,
    vertical_corner_wrap_plan,
    wraps,
)

def make_compound_group_id(self, prefix="grp"):
    """FIX251Y: tworzy stabilny identyfikator grupy presetu złożonego."""
    try:
        import time
        import random
        return f"{prefix}_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"
    except Exception:
        return f"{prefix}_{len(getattr(self, 'holes', [])) + 1}"

def get_hole_group_indices(self, group_id):
    """Zwraca indeksy otworów należących do tej samej grupy logicznej."""
    if not group_id:
        return []
    try:
        return [i for i, h in enumerate(self.holes) if h.get("group_id") == group_id]
    except Exception:
        return []

def get_hole_preset_instance_id_for_index(self, index):
    """W1745A: zwraca stabilny identyfikator instancji presetu w projekcie."""
    try:
        idx = int(index)
        if 0 <= idx < len(self.holes):
            return str(self.holes[idx].get("preset_instance_id", "") or "")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return ""

def get_preset_instance_indices(self, instance_id):
    """W1745A: wszystkie elementy należące do jednej kopii presetu."""
    instance_id = str(instance_id or "").strip()
    if not instance_id:
        return []
    try:
        return [
            i for i, hole in enumerate(self.holes)
            if str(hole.get("preset_instance_id", "") or "") == instance_id
        ]
    except Exception:
        return []

def get_selected_preset_instance_indices(self):
    """W1745A: pełna instancja dla aktywnego elementu; baza pod W1745B group/ungroup."""
    index = None
    selected = getattr(self, "preview_selected_element", None)
    try:
        if isinstance(selected, dict) and selected.get("kind") == "hole":
            index = int(selected.get("data", {}).get("index"))
    except Exception:
        index = None
    if index is None:
        try:
            index = self.get_selected_hole_index()
        except Exception:
            index = None
    if index is None:
        return []
    instance_id = self.get_hole_preset_instance_id_for_index(index)
    return self.get_preset_instance_indices(instance_id)

def get_selected_compound_group_indices(self):
    """FIX277I: zwraca pełną grupę presetu złożonego dla aktywnego elementu."""
    index = None
    try:
        selected = getattr(self, "preview_selected_element", None)
        if isinstance(selected, dict) and selected.get("kind") == "hole":
            index = selected.get("data", {}).get("index")
    except Exception:
        index = None
    if index is None:
        try:
            index = self.get_selected_hole_index()
        except Exception:
            index = None
    try:
        index = int(index)
    except Exception:
        return []
    if not (0 <= index < len(self.holes)):
        return []
    group_id = str(self.holes[index].get("group_id", "") or "")
    indices = self.get_hole_group_indices(group_id) if group_id else []
    if len(indices) < 2:
        self.write_log("Operacja grupowa: zaznacz element należący do presetu złożonego.")
        return []
    return indices


def _selected_hole_indices_for_manual_group(self):
    """W1745B: indeksy otworów wskazane przez wielokrotne zaznaczenie/listę."""
    indices = set()
    try:
        indices.update(int(i) for i in self.get_selected_hole_indices())
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        for record in list(getattr(self, "preview_multi_selection", []) or []):
            if isinstance(record, dict) and record.get("kind") == "hole":
                idx = record.get("data", {}).get("index")
                if idx is not None:
                    indices.add(int(idx))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        selected = getattr(self, "preview_selected_element", None)
        if isinstance(selected, dict) and selected.get("kind") == "hole":
            idx = selected.get("data", {}).get("index")
            if idx is not None:
                indices.add(int(idx))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return sorted(i for i in indices if 0 <= i < len(getattr(self, "holes", [])))


def _selected_compound_indices_quiet(self):
    """W1745B: pełna bieżąca grupa bez komunikatów ostrzegawczych."""
    index = None
    try:
        selected = getattr(self, "preview_selected_element", None)
        if isinstance(selected, dict) and selected.get("kind") == "hole":
            index = int(selected.get("data", {}).get("index"))
    except Exception:
        index = None
    if index is None:
        try:
            index = self.get_selected_hole_index()
        except Exception:
            index = None
    try:
        index = int(index)
    except Exception:
        return []
    if not (0 <= index < len(getattr(self, "holes", []))):
        return []

    group_id = str(self.holes[index].get("group_id", "") or "")
    if group_id:
        members = self.get_hole_group_indices(group_id)
        if len(members) >= 2:
            return members
    try:
        instance_id = self.get_hole_preset_instance_id_for_index(index)
        members = self.get_preset_instance_indices(instance_id) if instance_id else []
        if len(members) >= 2:
            return members
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return []


def _refresh_compound_selection_after_command(self, indices, *, active_index=None, keep_multi=True):
    """W1745B: wspólny refresh po operacjach na presecie złożonym.

    ``keep_multi=False`` jest używane po rozgrupowaniu.  To ważne: pozostawienie
    dawnych członków w ``preview_multi_selection`` sprawiałoby, że pierwszy drag
    po rozgrupowaniu nadal przesuwałby komplet, mimo że ``group_id`` został już
    usunięty.
    """
    indices = sorted(i for i in set(indices or []) if 0 <= i < len(getattr(self, "holes", [])))
    try:
        self.refresh_holes_tree()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if active_index not in indices:
            active_index = indices[-1] if indices else None
        if keep_multi:
            self.preview_multi_selection = [
                {"kind": "hole", "data": {"index": int(i)}} for i in indices
            ]
        else:
            self.preview_multi_selection = []
        self.preview_selected_element = (
            {"kind": "hole", "data": {"index": int(active_index)}}
            if active_index is not None else None
        )
        self.sync_preview_multi_selection_to_trees()
        if not keep_multi and active_index is not None:
            try:
                self.select_hole_index(int(active_index))
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        if active_index is not None and 0 <= int(active_index) < len(self.holes):
            self.editing_hole_index = int(active_index)
            self.set_hole_fields(self.holes[int(active_index)])
            self.update_hole_editor_context()
            self.refresh_hole_info_panel()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.draw_preview()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.schedule_preview_update()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.update_selected_preview_toolbar()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        self.schedule_autosave()
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)


def _hardware_holes(self):
    """R4.3: aktywny draft ``holes`` podczas atomowej operacji UI."""
    draft = getattr(self, "_r4_hardware_holes_draft", None)
    return draft if draft is not None else self.holes


def _hardware_hole_transaction(source):
    """R4.3: legacy callback pracuje na kopii i publikuje stan przez ProjectController raz.

    Zewnętrzny callback otrzymuje draft jako tymczasowe ``self.holes``, więc
    istniejące helpery/refresh zachowują dotychczasową semantykę. Model rdzenia
    pozostaje nietknięty do końcowego ``replace_model_collection``. Zagnieżdżone
    helpery współdzielą ten sam draft i nie publikują dodatkowych eventów.
    """
    def decorator(func):
        @wraps(func)
        def wrapped(self, *args, **kwargs):
            depth = int(getattr(self, "_r4_hardware_holes_depth", 0) or 0)
            outer = depth == 0
            if outer:
                original = self.holes
                draft = copy.deepcopy(original)
                self._r4_hardware_holes_original = original
                self._r4_hardware_holes_draft = draft
                self.holes = draft
            self._r4_hardware_holes_depth = depth + 1
            completed = False
            try:
                result = func(self, *args, **kwargs)
                completed = True
                return result
            finally:
                self._r4_hardware_holes_depth = max(int(getattr(self, "_r4_hardware_holes_depth", 1)) - 1, 0)
                if outer:
                    draft = getattr(self, "_r4_hardware_holes_draft", [])
                    original = getattr(self, "_r4_hardware_holes_original", self.holes)
                    self.holes = original
                    try:
                        if completed:
                            self.project_controller.replace_model_collection(
                                "holes", draft, app=self, source=source
                            )
                    finally:
                        self.__dict__.pop("_r4_hardware_holes_draft", None)
                        self.__dict__.pop("_r4_hardware_holes_original", None)
                        self.__dict__.pop("_r4_hardware_holes_depth", None)
        return wrapped
    return decorator

@_hardware_hole_transaction("hardware_tabs:group_selected_holes")
def group_selected_holes(self, group_name=None, event=None):
    """W1745B: PPM -> Grupuj zaznaczone.

    Tworzy sztywną grupę logiczną z zaznaczonych otworów.  Jeżeli zaznaczenie
    jest dokładnie pełną istniejącą instancją presetu, zachowujemy jej
    ``preset_instance_id``.  Przy scalaniu różnych instancji odłączamy tylko
    identyfikator instancji, ale pozostawiamy provenance źródła bibliotecznego.
    """
    if self._project_edit_is_locked():
        self.write_log("Grupowanie zablokowane: projekt jest zablokowany.")
        return "break" if event is not None else False

    indices = _selected_hole_indices_for_manual_group(self)
    if len(indices) < 2:
        messagebox.showwarning("Grupuj zaznaczone", "Zaznacz co najmniej dwa otwory na tej samej ścianie.", parent=self)
        return "break" if event is not None else False
    walls = {str(_hardware_holes(self)[i].get("wall", "front") or "front").lower() for i in indices}
    if len(walls) != 1:
        messagebox.showwarning("Różne ściany", "Jedna grupa może zawierać otwory z jednej ściany.\nKopiowanie grupy na inną ścianę będzie osobną operacją.", parent=self)
        return "break" if event is not None else False

    existing_ids = {str(_hardware_holes(self)[i].get("group_id", "") or "") for i in indices}
    if len(existing_ids) == 1 and next(iter(existing_ids), ""):
        gid = next(iter(existing_ids))
        if set(self.get_hole_group_indices(gid)) == set(indices):
            self.write_log(f"Grupuj: zaznaczenie już jest jedną grupą ({len(indices)} elem.).")
            return "break" if event is not None else True

    if group_name is None:
        suggested = "Grupa użytkownika"
        source_names = {
            str(_hardware_holes(self)[i].get("preset_source_name", "") or "").strip()
            for i in indices if str(_hardware_holes(self)[i].get("preset_source_name", "") or "").strip()
        }
        if len(source_names) == 1:
            suggested = next(iter(source_names))
        group_name = simpledialog.askstring(
            "Grupuj zaznaczone",
            f"Nazwa grupy ({len(indices)} elementów):",
            initialvalue=suggested,
            parent=self,
        )
        if group_name is None:
            return "break" if event is not None else False
    group_name = str(group_name or "Grupa użytkownika").strip() or "Grupa użytkownika"

    # Jednorodna, kompletna instancja może zachować własną tożsamość presetu.
    instance_ids = {
        str(_hardware_holes(self)[i].get("preset_instance_id", "") or "").strip()
        for i in indices if str(_hardware_holes(self)[i].get("preset_instance_id", "") or "").strip()
    }
    preserve_instance = False
    if len(instance_ids) == 1:
        instance_id = next(iter(instance_ids))
        try:
            preserve_instance = set(self.get_preset_instance_indices(instance_id)) == set(indices)
        except Exception:
            preserve_instance = False

    self.push_undo_state("grupowanie otworów")
    gid = self.make_compound_group_id("usergrp")
    for member_no, idx in enumerate(indices, start=1):
        item = dict(_hardware_holes(self)[idx])
        if not preserve_instance:
            old_instance = str(item.get("preset_instance_id", "") or "").strip()
            if old_instance:
                item["preset_detached_from_instance_id"] = old_instance
            for key in (
                "preset_instance_id", "preset_instance_kind", "preset_member_index",
                "preset_member_id", "preset_instance_schema",
            ):
                item.pop(key, None)
        item["group_id"] = gid
        item["group_name"] = group_name
        # Zachowaj istniejącą rolę techniczną (DB9/FAN/unipost itp.).
        # Dla zwykłych elementów nadaj neutralną rolę członka grupy.
        if not str(item.get("group_role", "") or "").strip():
            item["group_role"] = f"member_{member_no}"
        item["manual_group_member_index"] = member_no
        item["rigid_group"] = True
        item["grouped"] = True
        item["manual_group"] = not preserve_instance
        _hardware_holes(self)[idx] = item

    _refresh_compound_selection_after_command(self, indices, active_index=indices[-1])
    self.write_log(
        f"Grupuj: utworzono sztywną grupę „{group_name}” ({len(indices)} elem.)"
        + ("; zachowano instancję presetu." if preserve_instance else ".")
    )
    return "break" if event is not None else True


@_hardware_hole_transaction("hardware_tabs:ungroup_selected_compound_preset")
def ungroup_selected_compound_preset(self, event=None):
    """W1745B: rozłącza preset/grupę na niezależne elementy."""
    if self._project_edit_is_locked():
        self.write_log("Rozgrupowanie zablokowane: projekt jest zablokowany.")
        return "break" if event is not None else False
    indices = _selected_compound_indices_quiet(self)
    if len(indices) < 2:
        messagebox.showwarning("Rozgrupuj", "Zaznacz element należący do presetu złożonego lub grupy.", parent=self)
        return "break" if event is not None else False

    group_name = str(_hardware_holes(self)[indices[0]].get("group_name", "") or _hardware_holes(self)[indices[0]].get("preset_source_name", "") or "grupa")
    self.push_undo_state("rozgrupowanie presetu złożonego")
    for idx in indices:
        item = dict(_hardware_holes(self)[idx])
        if bool(item.get("corner_wrap_active", False)):
            item = _clear_corner_wrap_metadata(item, restore_geometry=True)
        old_instance = str(item.get("preset_instance_id", "") or "").strip()
        if old_instance:
            item["preset_ungrouped_from_instance_id"] = old_instance
        for key in (
            "group_id", "group_name", "group_role", "manual_group_member_index", "rigid_group", "grouped", "manual_group",
            "preset_instance_id", "preset_instance_kind", "preset_member_index",
            "preset_member_id", "preset_instance_schema",
            # Po rozgrupowaniu bieżące, dopasowane wymiary zostają przy każdym
            # elemencie, ale tryb automatycznego shape-fit przestaje być stanem
            # grupy. Dzięki temu nie zostają ukryte metadane bez polecenia
            # „Przywróć wymiary”.
            "shape_fit_original_w", "shape_fit_original_radius", "shape_fit_axis",
            "shape_fit_center_shift", "shape_fit_margin", "shape_fit_mode", "shape_fit_active",
            "corner_wrap_active", "corner_wrap_mode", "corner_wrap_source_wall", "corner_wrap_target_wall",
            "corner_wrap_corner", "corner_wrap_source_axis", "corner_wrap_target_axis",
            "corner_wrap_logical_center", "corner_wrap_original_w", "corner_wrap_original_radius",
            "corner_wrap_source_center", "corner_wrap_source_w", "corner_wrap_target_center", "corner_wrap_target_w",
            "corner_wrap_arc_length", "corner_wrap_arc_a0_deg", "corner_wrap_arc_a1_deg",
            "corner_wrap_corner_cx", "corner_wrap_corner_cy", "corner_wrap_radius",
            "corner_wrap_margin", "corner_wrap_safety_surface_min", "corner_wrap_safety_surface_max",
            "corner_wrap_safety_z_min", "corner_wrap_safety_z_max",
        ):
            item.pop(key, None)
        _hardware_holes(self)[idx] = item

    _refresh_compound_selection_after_command(self, indices, active_index=indices[-1], keep_multi=False)
    self.write_log(f"Rozgrupuj: „{group_name}” -> {len(indices)} niezależnych elementów.")
    return "break" if event is not None else True


def _shape_fit_baseline_hole(item):
    """Odtwarza bazową geometrię przed poprzednim shape-fit bez cofania ruchu grupy."""
    baseline = dict(item or {})
    axis = str(baseline.get("shape_fit_axis", "") or "")
    if axis in ("x", "y") and "shape_fit_center_shift" in baseline:
        try:
            baseline[axis] = float(baseline.get(axis, 0.0)) - float(baseline.get("shape_fit_center_shift", 0.0) or 0.0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if "shape_fit_original_w" in baseline:
        try:
            baseline["w"] = float(baseline.get("shape_fit_original_w"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if "shape_fit_original_radius" in baseline:
        try:
            baseline["radius"] = float(baseline.get("shape_fit_original_radius"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return baseline


@_hardware_hole_transaction("hardware_tabs:_reapply_active_shape_fit_for_indices")
def _reapply_active_shape_fit_for_indices(self, indices):
    """W1745B: przelicza aktywny shape-fit po przesunięciu grupy.

    Tryb ``Dopasuj do zaokrąglonego obrysu`` jest stanem grupy, a nie
    jednorazowym skróceniem.  Każdy element jest najpierw odtwarzany do
    bazowej geometrii (z zachowaniem późniejszego przesunięcia), a następnie
    ponownie dopasowywany do aktualnego narożnika i marginesu.

    Funkcja nie tworzy punktu Undo i nie odświeża GUI — wywołuje ją istniejąca
    operacja ruchu, która odpowiada już za historię i końcowy redraw.
    """
    active = [
        int(i) for i in sorted(set(indices or []))
        if 0 <= int(i) < len(getattr(self, "holes", []))
        and bool(_hardware_holes(self)[int(i)].get("shape_fit_active", False))
    ]
    if not active:
        return 0

    try:
        case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
        case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
        corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
    except Exception:
        return 0
    try:
        corner_style = str(self.corner_style.get() or "round").lower()
    except Exception:
        corner_style = "round"

    changed = 0
    for idx in active:
        current = dict(_hardware_holes(self)[idx])
        baseline = _shape_fit_baseline_hole(current)
        try:
            margin = max(float(current.get("shape_fit_margin", 0.8) or 0.0), 0.0)
        except Exception:
            margin = 0.8

        fitted, info = fit_hole_to_case_outline(
            baseline,
            case_w=case_w,
            case_l=case_l,
            case_h=case_h,
            corner_r=corner_r,
            corner_style=corner_style,
            margin=margin,
        )

        axis = str(info.get("axis", current.get("shape_fit_axis", "")) or "")
        if info.get("supported"):
            if axis in ("x", "y"):
                current[axis] = fitted.get(axis, baseline.get(axis, 0.0))
            current["w"] = fitted.get("w", baseline.get("w", current.get("w", 0.0)))
            current["radius"] = fitted.get("radius", baseline.get("radius", current.get("radius", 0.0)))
            current["shape_fit_axis"] = axis
            current["shape_fit_center_shift"] = (
                float(fitted.get(axis, 0.0) or 0.0) - float(baseline.get(axis, 0.0) or 0.0)
                if axis else 0.0
            )
            if info.get("changed"):
                changed += 1
        else:
            # Gdy użytkownik chwilowo zmieni typ narożnika na inny niż round,
            # nie zostawiamy starego skrócenia. Geometria wraca do bazy, ale
            # flaga trybu pozostaje aktywna i po powrocie do round dopasowanie
            # znów zadziała automatycznie.
            old_axis = str(current.get("shape_fit_axis", "") or "")
            if old_axis in ("x", "y"):
                current[old_axis] = baseline.get(old_axis, current.get(old_axis, 0.0))
            current["w"] = baseline.get("w", current.get("w", 0.0))
            current["radius"] = baseline.get("radius", current.get("radius", 0.0))
            current["shape_fit_center_shift"] = 0.0

        _hardware_holes(self)[idx] = current
    return changed




def _corner_wrap_safety_context(self, margin, bridge_margin=None):
    """W1745C3A: wspólne parametry bezpieczeństwa BODY dla wrap.

    ``margin`` jest marginesem FIZYCZNEJ KRAWĘDZI: góra/dół BODY, odległe
    końce ścian i linia podziału dwóch połówek. Mostek pomiędzy członami
    presetu jest osobnym niezmiennikiem. Jeżeli ``bridge_margin`` nie jest
    podany, nie narzucamy dodatkowej szerokości mostka ponad bieżący układ.
    """
    protect_split = False
    split_z = None
    try:
        mode = self.shell_construction_mode.get() if hasattr(self, "shell_construction_mode") else ""
        if hasattr(self, "is_two_halves_mode"):
            protect_split = bool(self.is_two_halves_mode(mode))
        else:
            text = str(mode or "").lower()
            protect_split = "2 połówki" in text or "2 polowki" in text
    except Exception:
        protect_split = False
    if protect_split:
        try:
            split_z = float(self.get_entry_float("shell_split_z", 0.0))
        except Exception:
            split_z = None
    return {
        "protect_split": bool(protect_split),
        "split_z": split_z,
        "bridge_margin": max(float(bridge_margin or 0.0), 0.0),
    }


def _corner_wrap_preset_z_layout(self, items):
    """Zwróć oryginalny układ Z członów z definicji presetu, jeżeli istnieje.

    Dla ścian FRONT/BACK/LEFT/RIGHT lokalne ``child.y`` jest osią pionową Z.
    Wynik służy wyłącznie do odzyskania rozstawu zniekształconego przez stare
    indywidualne snapowanie C1/C2/C3; nie zmienia samodzielnie modelu.
    """
    rows = [dict(item or {}) for item in list(items or []) if isinstance(item, dict)]
    if len(rows) < 2:
        return None
    source_names = {str(row.get("preset_source_name", "") or "").strip() for row in rows}
    source_names.discard("")
    if len(source_names) != 1:
        return None
    source_name = next(iter(source_names))
    try:
        definition = self.project_core.presets.get(source_name) or {}
    except Exception:
        return None
    children = definition.get("children") if isinstance(definition, dict) else None
    if not isinstance(children, list):
        children = definition.get("items") if isinstance(definition, dict) and isinstance(definition.get("items"), list) else None
    if not children:
        return None

    local_z = []
    pseudo = []
    member_indices = []
    for pos, row in enumerate(rows):
        try:
            member_index = int(row.get("preset_member_index"))
            child = children[member_index]
            if not isinstance(child, dict):
                return None
            z = float(child.get("y", 0.0) or 0.0)
            h = max(float(child.get("h", row.get("h", 0.0)) or 0.0), 0.0)
        except Exception:
            return None
        local_z.append(z)
        member_indices.append(member_index)
        pseudo.append({"name": str(child.get("name", row.get("name", f"#{pos+1}")) or f"#{pos+1}"), "z": z, "h": h})

    mean_local = sum(local_z) / len(local_z)
    offsets = [z - mean_local for z in local_z]
    report = vertical_corner_wrap_group_bridge_report(pseudo, bridge_margin=0.0)
    minimum_bridge = float(report.get("minimum_bridge", 0.0) or 0.0)
    if minimum_bridge > 1e10:
        minimum_bridge = 0.0
    return {
        "source_name": source_name,
        "offsets": offsets,
        "member_indices": member_indices,
        "minimum_bridge": max(minimum_bridge, 0.0),
    }


def _corner_wrap_current_bridge(items):
    report = vertical_corner_wrap_group_bridge_report(items, bridge_margin=0.0)
    value = float(report.get("minimum_bridge", 0.0) or 0.0)
    if value > 1e10:
        value = 0.0
    return max(value, 0.0)


def _repair_corner_wrap_prepared_from_preset(self, prepared):
    """Odbuduj rozstaw w przygotowanej kopii, bez mutowania projektu przed Undo.

    Zwraca ``(prepared, repaired, preset_bridge)``. Naprawa jest stosowana gdy
    bieżący rozstaw jest ciaśniejszy od definicji bibliotecznej. To usuwa
    dokładnie regresję, w której 2.4 mm skoku w presencie wentylacyjnym zostało
    zaokrąglone człon-po-członie do 2.0 mm przez snap.
    """
    data = list(prepared or [])
    baselines = [dict(row[2]) for row in data]
    layout = _corner_wrap_preset_z_layout(self, baselines)
    if not layout:
        return data, False, _corner_wrap_current_bridge(baselines)
    current_bridge = _corner_wrap_current_bridge(baselines)
    preset_bridge = max(float(layout.get("minimum_bridge", 0.0) or 0.0), 0.0)
    if current_bridge >= preset_bridge - 1e-9:
        return data, False, max(current_bridge, preset_bridge)

    offsets = list(layout.get("offsets") or [])
    if len(offsets) != len(data):
        return data, False, current_bridge
    anchor_z = sum(float(row[2].get("z", 0.0) or 0.0) for row in data) / len(data)
    repaired = []
    for pos, (idx, current, baseline) in enumerate(data):
        b = dict(baseline)
        b["z"] = float(anchor_z + offsets[pos])
        repaired.append((idx, current, b))
    repaired_bridge = _corner_wrap_current_bridge([row[2] for row in repaired])
    if repaired_bridge + 1e-9 < preset_bridge:
        return data, False, current_bridge
    return repaired, True, preset_bridge


@_hardware_hole_transaction("hardware_tabs:_repair_corner_wrap_member_z_offsets_from_preset")
def _repair_corner_wrap_member_z_offsets_from_preset(self, bucket, *, bridge_margin):
    """Napraw tylko historycznie uszkodzony rozstaw C1/C2 z definicji presetu.

    Automatyczna naprawa uruchamia się wyłącznie, gdy bieżąca grupa NIE spełnia
    minimalnego mostka materiału.  Nie ingeruje więc w poprawne, świadomie
    zmodyfikowane presety.  Dla pionowych ścian ``child.y`` definicji presetu
    jest dokładnie lokalnym offsetem Z używanym przy jego wstawianiu.
    """
    indices = [int(i) for i in bucket or [] if 0 <= int(i) < len(getattr(self, "holes", []))]
    if len(indices) < 2:
        return False
    current = [dict(_hardware_holes(self)[i]) for i in indices]
    if vertical_corner_wrap_group_bridge_report(current, bridge_margin=bridge_margin).get("supported"):
        return False
    first = current[0]
    source_name = str(first.get("preset_source_name", "") or "").strip()
    if not source_name:
        return False
    try:
        service = self.project_core.presets
        definition = service.get(source_name) or {}
    except Exception:
        return False
    children = definition.get("children") if isinstance(definition, dict) else None
    if not isinstance(children, list):
        children = definition.get("items") if isinstance(definition, dict) and isinstance(definition.get("items"), list) else None
    if not children:
        return False
    local_z = []
    for item in current:
        try:
            member_index = int(item.get("preset_member_index"))
            child = children[member_index]
            if not isinstance(child, dict):
                return False
            local_z.append(float(child.get("y", 0.0) or 0.0))
        except Exception:
            return False
    mean_local = sum(local_z) / len(local_z)
    offsets = [value - mean_local for value in local_z]
    anchor_z = sum(float(item.get("z", 0.0) or 0.0) for item in current) / len(current)
    repaired = []
    for pos, item in enumerate(current):
        candidate = dict(item)
        candidate["z"] = anchor_z + offsets[pos]
        repaired.append(candidate)
    report = vertical_corner_wrap_group_bridge_report(repaired, bridge_margin=bridge_margin)
    if not report.get("supported"):
        return False
    for pos, idx in enumerate(indices):
        item = dict(_hardware_holes(self)[idx])
        item["corner_wrap_group_anchor_z"] = float(anchor_z)
        item["corner_wrap_member_z_offset"] = float(offsets[pos])
        item["z"] = float(anchor_z + offsets[pos])
        item["corner_wrap_frame_version"] = 3
        _hardware_holes(self)[idx] = item
    try:
        self.write_log(
            f"W1745C3: naprawiono bezpieczny rozstaw {len(indices)} członów z definicji presetu '{source_name}'."
        )
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return True


def _corner_wrap_baseline_hole(item):
    """Odtwórz logiczną, pełną szczelinę sprzed podziału LEFT→łuk→FRONT."""
    baseline = dict(item or {})
    if not bool(baseline.get("corner_wrap_active", False)):
        return baseline
    axis = str(baseline.get("corner_wrap_source_axis", "") or "")
    if axis in ("x", "y"):
        try:
            baseline[axis] = float(baseline.get("corner_wrap_logical_center", baseline.get(axis, 0.0)))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        baseline["w"] = float(baseline.get("corner_wrap_original_w", baseline.get("w", 0.0)))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        baseline["radius"] = float(baseline.get("corner_wrap_original_radius", baseline.get("radius", 0.0)))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return baseline


def _clear_corner_wrap_metadata(item, *, restore_geometry=True):
    """Usuń stan W1745C; opcjonalnie przywróć pełną geometrię źródłową."""
    current = dict(item or {})
    if restore_geometry and bool(current.get("corner_wrap_active", False)):
        current = _corner_wrap_baseline_hole(current)
    for key in (
        "corner_wrap_active", "corner_wrap_mode", "corner_wrap_source_wall", "corner_wrap_target_wall",
        "corner_wrap_corner", "corner_wrap_source_axis", "corner_wrap_target_axis",
        "corner_wrap_logical_center", "corner_wrap_original_w", "corner_wrap_original_radius",
        "corner_wrap_source_center", "corner_wrap_source_w", "corner_wrap_target_center", "corner_wrap_target_w",
        "corner_wrap_arc_length", "corner_wrap_arc_a0_deg", "corner_wrap_arc_a1_deg",
        "corner_wrap_corner_cx", "corner_wrap_corner_cy", "corner_wrap_radius",
        "corner_wrap_margin", "corner_wrap_safety_surface_min", "corner_wrap_safety_surface_max",
        "corner_wrap_safety_z_min", "corner_wrap_safety_z_max",
        "corner_wrap_source_sign", "corner_wrap_target_sign",
        "corner_wrap_group_anchor_axis", "corner_wrap_member_axis_offset",
        "corner_wrap_group_anchor_z", "corner_wrap_member_z_offset",
        "corner_wrap_bridge_margin", "corner_wrap_split_z", "corner_wrap_split_protected",
        "corner_wrap_frame_version",
    ):
        current.pop(key, None)
    return current


def _apply_corner_wrap_plan_to_item(current, baseline, plan):
    """Wstaw wynik czystego planera W1745C do słownika elementu."""
    item = dict(current or {})
    source_axis = str(plan.get("source_axis", "") or "")
    target_axis = str(plan.get("target_axis", "") or "")
    if source_axis in ("x", "y"):
        item[source_axis] = float(plan.get("source_center", baseline.get(source_axis, 0.0)) or 0.0)
    # W1745C1: margines bezpieczeństwa ogranicza cały preset, więc Z musi być
    # identyczne w modelu, 2D, Mini3D i późniejszym SCAD.
    if "safe_z" in plan:
        item["z"] = float(plan.get("safe_z", baseline.get("z", item.get("z", 0.0))) or 0.0)
    source_w = max(float(plan.get("source_w", 0.0) or 0.0), 0.01)
    item["w"] = source_w
    item["radius"] = min(
        max(float(baseline.get("radius", item.get("radius", 0.0)) or 0.0), 0.0),
        source_w / 2.0,
        max(float(item.get("h", 0.0) or 0.0), 0.0) / 2.0,
    )
    item["corner_wrap_active"] = True
    item["corner_wrap_mode"] = "vertical_round_corner"
    item["corner_wrap_source_wall"] = str(plan.get("source_wall", item.get("wall", "")) or "")
    item["corner_wrap_target_wall"] = str(plan.get("target_wall", "") or "")
    item["corner_wrap_corner"] = str(plan.get("corner", "") or "")
    item["corner_wrap_source_axis"] = source_axis
    item["corner_wrap_target_axis"] = target_axis
    item["corner_wrap_logical_center"] = float(plan.get("logical_center", baseline.get(source_axis, 0.0)) or 0.0)
    item["corner_wrap_original_w"] = float(plan.get("total_w", baseline.get("w", 0.0)) or 0.0)
    item["corner_wrap_original_radius"] = float(baseline.get("radius", item.get("radius", 0.0)) or 0.0)
    item["corner_wrap_source_center"] = float(plan.get("source_center", 0.0) or 0.0)
    item["corner_wrap_source_w"] = float(plan.get("source_w", 0.0) or 0.0)
    item["corner_wrap_target_center"] = float(plan.get("target_center", 0.0) or 0.0)
    item["corner_wrap_target_w"] = float(plan.get("target_w", 0.0) or 0.0)
    item["corner_wrap_arc_length"] = float(plan.get("arc_length", 0.0) or 0.0)
    item["corner_wrap_arc_a0_deg"] = float(plan.get("arc_a0_deg", 0.0) or 0.0)
    item["corner_wrap_arc_a1_deg"] = float(plan.get("arc_a1_deg", 0.0) or 0.0)
    item["corner_wrap_corner_cx"] = float(plan.get("corner_cx", 0.0) or 0.0)
    item["corner_wrap_corner_cy"] = float(plan.get("corner_cy", 0.0) or 0.0)
    item["corner_wrap_radius"] = float(plan.get("radius", 0.0) or 0.0)
    item["corner_wrap_source_sign"] = float(plan.get("source_sign", current.get("corner_wrap_source_sign", 1.0)) or 1.0)
    item["corner_wrap_target_sign"] = float(plan.get("target_sign", current.get("corner_wrap_target_sign", 1.0)) or 1.0)
    item["corner_wrap_margin"] = max(float(plan.get("safety_margin", current.get("corner_wrap_margin", 0.0)) or 0.0), 0.0)
    item["corner_wrap_safety_surface_min"] = float(plan.get("safety_surface_min", 0.0) or 0.0)
    item["corner_wrap_safety_surface_max"] = float(plan.get("safety_surface_max", 0.0) or 0.0)
    item["corner_wrap_safety_z_min"] = float(plan.get("safety_z_min", -1e12) or -1e12)
    item["corner_wrap_safety_z_max"] = float(plan.get("safety_z_max", 1e12) or 1e12)
    return item


def _shift_corner_wrap_rigid_frame(item, *, dx=0.0, dy=0.0, dz=0.0):
    """W1745C2: przesuń wspólną kotwicę wrap dokładnie tą samą deltą co grupę."""
    current = dict(item or {})
    axis = str(current.get("corner_wrap_source_axis", "") or "")
    delta_axis = float(dx if axis == "x" else dy if axis == "y" else 0.0)
    if "corner_wrap_group_anchor_axis" in current:
        try:
            current["corner_wrap_group_anchor_axis"] = float(current.get("corner_wrap_group_anchor_axis", 0.0) or 0.0) + delta_axis
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if "corner_wrap_group_anchor_z" in current:
        try:
            current["corner_wrap_group_anchor_z"] = float(current.get("corner_wrap_group_anchor_z", 0.0) or 0.0) + float(dz)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return current


@_hardware_hole_transaction("hardware_tabs:_reapply_active_corner_wrap_for_indices")
def _reapply_active_corner_wrap_for_indices(self, indices):
    """W1745C2: przelicz wrap z niezmiennej ramy grupy.

    C1 opierał kolejne przeliczenia na bieżących pozycjach każdego członu.
    Przy mocnym overshoot, zmianie fragmentu źródłowego/targetowego albo
    kolejnym snapie mogło to skumulować drobne korekty i zmienić rozstaw.
    C2 zapisuje jedną kotwicę grupy + stałe offsety każdego członu w osi
    powierzchniowej ściany źródłowej i w Z. Każda klatka jest odbudowywana
    od tej ramy, więc grupa nie może się "złożyć" ani odbić członami osobno.
    """
    active = [
        int(i) for i in sorted(set(indices or []))
        if 0 <= int(i) < len(getattr(self, "holes", []))
        and bool(_hardware_holes(self)[int(i)].get("corner_wrap_active", False))
    ]
    if not active:
        return 0
    try:
        case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
        case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
        corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
    except Exception:
        return 0

    buckets = {}
    for idx in active:
        cur = _hardware_holes(self)[idx]
        key = (
            str(cur.get("corner_wrap_source_wall", cur.get("wall", "")) or "").lower(),
            str(cur.get("corner_wrap_target_wall", "") or "").lower(),
            round(max(float(cur.get("corner_wrap_margin", 0.8) or 0.0), 0.0), 9),
            round(max(float(cur.get("corner_wrap_bridge_margin", 0.0) or 0.0), 0.0), 9),
            str(cur.get("group_id", "") or cur.get("preset_instance_id", "") or f"idx:{idx}"),
        )
        buckets.setdefault(key, []).append(idx)

    changed = 0
    for (source_wall, target_wall, margin, bridge_margin, _group_key), bucket in buckets.items():
        source_axis = str(_hardware_holes(self)[bucket[0]].get("corner_wrap_source_axis", "") or "")
        if source_axis not in ("x", "y"):
            continue

        # W1745C3: jeśli do C2 trafił historycznie zgnieciony preset i pomiędzy
        # członami nie ma już zadanego mostka materiału, spróbuj jednorazowo
        # odbudować lokalne offsety Z z definicji bibliotecznej presetu.
        bridge_before = vertical_corner_wrap_group_bridge_report(
            [_hardware_holes(self)[i] for i in bucket], bridge_margin=bridge_margin
        )
        if bridge_margin > 0.0 and not bridge_before.get("supported"):
            _repair_corner_wrap_member_z_offsets_from_preset(self, bucket, bridge_margin=bridge_margin)

        # Migracja C1 -> C2: jeśli grupa nie ma jeszcze zapisanej sztywnej ramy,
        # utwórz ją z LOGICZNYCH środków (nie z przyciętych fragmentów).
        frame_ready = all(
            "corner_wrap_group_anchor_axis" in _hardware_holes(self)[i]
            and "corner_wrap_member_axis_offset" in _hardware_holes(self)[i]
            and "corner_wrap_group_anchor_z" in _hardware_holes(self)[i]
            and "corner_wrap_member_z_offset" in _hardware_holes(self)[i]
            for i in bucket
        )
        if frame_ready:
            anchor_axis = float(_hardware_holes(self)[bucket[0]].get("corner_wrap_group_anchor_axis", 0.0) or 0.0)
            anchor_z = float(_hardware_holes(self)[bucket[0]].get("corner_wrap_group_anchor_z", 0.0) or 0.0)
            axis_offsets = [float(_hardware_holes(self)[i].get("corner_wrap_member_axis_offset", 0.0) or 0.0) for i in bucket]
            z_offsets = [float(_hardware_holes(self)[i].get("corner_wrap_member_z_offset", 0.0) or 0.0) for i in bucket]
        else:
            logical_values = []
            z_values = []
            for idx in bucket:
                cur = _hardware_holes(self)[idx]
                logical_values.append(float(cur.get("corner_wrap_logical_center", _corner_wrap_baseline_hole(cur).get(source_axis, 0.0)) or 0.0))
                z_values.append(float(cur.get("z", 0.0) or 0.0))
            anchor_axis = sum(logical_values) / len(logical_values)
            anchor_z = sum(z_values) / len(z_values)
            axis_offsets = [v - anchor_axis for v in logical_values]
            z_offsets = [v - anchor_z for v in z_values]

        # Odbuduj pełne człony wyłącznie z ramy grupy.
        baselines = []
        for pos, idx in enumerate(bucket):
            current = dict(_hardware_holes(self)[idx])
            baseline = _corner_wrap_baseline_hole(current)
            baseline[source_axis] = anchor_axis + axis_offsets[pos]
            baseline["z"] = anchor_z + z_offsets[pos]
            baseline["corner_wrap_source_wall"] = source_wall
            baseline["corner_wrap_target_wall"] = target_wall
            baselines.append(baseline)

        safety_ctx = _corner_wrap_safety_context(self, margin, bridge_margin=bridge_margin)
        safety = vertical_corner_wrap_group_safety_shift(
            baselines, target_wall=target_wall, case_w=case_w, case_l=case_l, case_h=case_h,
            corner_r=corner_r, margin=margin, **safety_ctx,
        )
        if not safety.get("supported"):
            continue

        # Jedna saturacja całej ramy. Overshoot myszy może być dowolnie duży,
        # ale kotwica zatrzymuje się na granicy zamiast "odbijać" poszczególne
        # szczeliny do ich własnych pozycji bezpiecznych.
        axis_delta = float(safety.get("axis_delta", 0.0) or 0.0)
        z_delta = float(safety.get("z_delta", 0.0) or 0.0)
        anchor_axis += axis_delta
        anchor_z += z_delta

        for pos, idx in enumerate(bucket):
            current = dict(_hardware_holes(self)[idx])
            baseline = dict(baselines[pos])
            baseline[source_axis] = anchor_axis + axis_offsets[pos]
            baseline["z"] = anchor_z + z_offsets[pos]
            plan = vertical_corner_wrap_plan(
                baseline, target_wall=target_wall, case_w=case_w, case_l=case_l, case_h=case_h,
                corner_r=corner_r, margin=margin,
            )
            if not plan.get("supported"):
                continue
            before = (
                float(current.get("corner_wrap_source_w", 0.0) or 0.0),
                float(current.get("corner_wrap_target_w", 0.0) or 0.0),
                float(current.get("corner_wrap_arc_length", 0.0) or 0.0),
                float(current.get("z", 0.0) or 0.0),
                float(current.get("corner_wrap_logical_center", 0.0) or 0.0),
            )
            updated = _apply_corner_wrap_plan_to_item(current, baseline, plan)
            updated["corner_wrap_group_anchor_axis"] = float(anchor_axis)
            updated["corner_wrap_member_axis_offset"] = float(axis_offsets[pos])
            updated["corner_wrap_group_anchor_z"] = float(anchor_z)
            updated["corner_wrap_member_z_offset"] = float(z_offsets[pos])
            updated["corner_wrap_bridge_margin"] = float(bridge_margin)
            updated["corner_wrap_split_protected"] = bool(safety_ctx.get("protect_split", False))
            if safety_ctx.get("split_z") is not None:
                updated["corner_wrap_split_z"] = float(safety_ctx.get("split_z"))
            updated["corner_wrap_frame_version"] = 3
            _hardware_holes(self)[idx] = updated
            after = (
                float(updated.get("corner_wrap_source_w", 0.0) or 0.0),
                float(updated.get("corner_wrap_target_w", 0.0) or 0.0),
                float(updated.get("corner_wrap_arc_length", 0.0) or 0.0),
                float(updated.get("z", 0.0) or 0.0),
                float(updated.get("corner_wrap_logical_center", 0.0) or 0.0),
            )
            if any(abs(a-b) > 1e-8 for a, b in zip(before, after)):
                changed += 1
    return changed



def _corner_wrap_external_body_cutouts(self):
    """Otwory BODY + główne wycięcia paneli FRONT/BACK jako pseudo-otwory."""
    items = [dict(h) for h in list(getattr(self, "holes", []) or []) if isinstance(h, dict)]
    for side in ("front", "back"):
        try:
            enabled_var = getattr(self, f"{side}_panel_enabled_var", None)
            if enabled_var is not None and not bool(enabled_var.get()):
                continue
            # Gdy var nie istnieje, nie zgadujemy aktywności panelu.
            if enabled_var is None:
                continue
            w = max(float(self.get_entry_float(f"{side}_panel_w", 0.0)), 0.0)
            h = max(float(self.get_entry_float(f"{side}_panel_h", 0.0)), 0.0)
            if w <= 1e-9 or h <= 1e-9:
                continue
            items.append({
                "name": f"Wycięcie panelu {side.upper()}",
                "wall": side, "type": "rect", "feature_mode": "cut", "enabled": True,
                "x": float(self.get_entry_float(f"{side}_panel_x", 0.0)),
                "y": 0.0,
                "z": float(self.get_entry_float(f"{side}_panel_z", 0.0)),
                "w": w, "h": h, "_corner_wrap_pseudo_cutout": True,
            })
        except Exception:
            continue
    return items


def _corner_wrap_external_conflict_report(self, wrapped_items, *, exclude_indices, clearance):
    """W1745C3C: konflikt wrap z obcymi otworami/wycięciami BODY."""
    try:
        return vertical_corner_wrap_conflict_report(
            wrapped_items,
            _corner_wrap_external_body_cutouts(self),
            case_w=max(float(self.get_entry_float("case_w", 0.0)), 0.0),
            case_l=max(float(self.get_entry_float("case_l", 0.0)), 0.0),
            corner_r=max(float(self.get_entry_float("corner_r", 0.0)), 0.0),
            clearance=max(float(clearance or 0.0), 0.0),
            exclude_indices=list(exclude_indices or []),
        )
    except Exception as exc:
        try:
            self.log_exception("corner_wrap_external_conflict_report", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return {"supported": True, "reason": "check_failed", "conflicts": []}


def _corner_wrap_conflict_text(report, *, prefix="Konflikt owijania"):
    first = (report or {}).get("first") if isinstance(report, dict) else None
    if not isinstance(first, dict):
        conflicts = (report or {}).get("conflicts", []) if isinstance(report, dict) else []
        first = conflicts[0] if conflicts else {}
    candidate = str(first.get("candidate_name", "preset") or "preset")
    other = str(first.get("other_name", "istniejący otwór") or "istniejący otwór")
    wall = str(first.get("other_wall", "") or "").upper()
    req = float(first.get("required_clearance", (report or {}).get("clearance", 0.0)) or 0.0)
    gap_s = float(first.get("surface_gap", 0.0) or 0.0)
    gap_z = float(first.get("z_gap", 0.0) or 0.0)
    kind = "nakładanie otworów" if bool(first.get("overlap", False)) else f"za mały mostek (< {req:g} mm)"
    suffix = f" na {wall}" if wall else ""
    return (
        f"{prefix}: „{candidate}” ↔ „{other}”{suffix} — {kind}. "
        f"Luz powierzchniowy={gap_s:.3g} mm, Z={gap_z:.3g} mm."
    )


def _note_corner_wrap_conflict(self, report, *, blocked=False):
    """Status bez messagebox podczas B1-Motion; nie zalewaj logu co klatkę."""
    text = _corner_wrap_conflict_text(
        report,
        prefix=("Ruch zatrzymany przed konfliktem" if blocked else "Konflikt owijania"),
    )
    first = (report or {}).get("first", {}) if isinstance(report, dict) else {}
    signature = (
        str(first.get("candidate_name", "")), str(first.get("other_name", "")),
        str(first.get("other_wall", "")), bool(blocked),
    )
    try:
        var = getattr(self, "hole_move_status_var", None)
        if var is not None and hasattr(var, "set"):
            var.set(text)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        qvar = getattr(self, "preview_selected_quick_status_var", None)
        if qvar is not None and hasattr(qvar, "set"):
            qvar.set(text)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        top = getattr(self, "top_status_hint_var", None)
        if top is not None and hasattr(top, "set"):
            top.set("KONFLIKT: " + text)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if getattr(self, "_corner_wrap_last_conflict_signature", None) != signature:
        try:
            self.write_log("W1745C3C: " + text)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._corner_wrap_last_conflict_signature = signature
    self._corner_wrap_last_conflict_report = dict(report or {})


def _corner_wrap_scaled_move_conflict_report(self, group_originals, allowed, scale):
    """Zbuduj pełne logiczne szczeliny dla jednej wspólnej delty i sprawdź kolizję."""
    proposed = []
    exclude = []
    clearance = 0.0
    for gi, original_hole in group_originals or []:
        if not bool((original_hole or {}).get("corner_wrap_active", False)):
            continue
        exclude.append(int(gi))
        base = _corner_wrap_baseline_hole(original_hole)
        item = dict(base)
        for axis in ("x", "y", "z"):
            item[axis] = float(base.get(axis, 0.0) or 0.0) + float(allowed.get(axis, 0.0) or 0.0) * float(scale)
        item["corner_wrap_source_wall"] = str(original_hole.get("corner_wrap_source_wall", original_hole.get("wall", "")) or "")
        item["corner_wrap_target_wall"] = str(original_hole.get("corner_wrap_target_wall", "") or "")
        item["corner_wrap_logical_center"] = float(item.get(str(original_hole.get("corner_wrap_source_axis", "") or ""), 0.0) or 0.0)
        item["corner_wrap_original_w"] = float(original_hole.get("corner_wrap_original_w", base.get("w", 0.0)) or 0.0)
        proposed.append(item)
        clearance = max(clearance, max(float(original_hole.get("corner_wrap_margin", 0.8) or 0.0), 0.0))
    if not proposed:
        return {"supported": True, "reason": "no_wrap", "conflicts": []}
    return _corner_wrap_external_conflict_report(
        self, proposed, exclude_indices=exclude, clearance=clearance,
    )


def _clamp_corner_wrap_delta_against_external_holes(self, group_originals, allowed):
    """Zatrzymaj wspólną deltę przed pierwszym obcym wycięciem.

    Szukamy pierwszego konfliktu na odcinku 0→1, a potem doprecyzowujemy granicę
    binarnie. Skalowana jest CAŁA delta, więc sztywna rama grupy i rozstaw Z
    pozostają nietknięte. Jeśli stan początkowy już koliduje (np. stary projekt),
    nie blokujemy ruchu — użytkownik musi mieć możliwość wyjechania z konfliktu.
    """
    if not any(bool((h or {}).get("corner_wrap_active", False)) for _i, h in (group_originals or [])):
        return dict(allowed), None
    start = _corner_wrap_scaled_move_conflict_report(self, group_originals, allowed, 0.0)
    end = _corner_wrap_scaled_move_conflict_report(self, group_originals, allowed, 1.0)
    if not start.get("supported", True):
        return dict(allowed), end if not end.get("supported", True) else None
    if end.get("supported", True):
        return dict(allowed), None

    # Znajdź pierwszą strefę konfliktu. 48 próbek zabezpiecza również duży
    # overshoot myszy przed "przeskoczeniem" przez istniejący otwór.
    previous_t = 0.0
    hit_t = 1.0
    hit_report = end
    for step in range(1, 49):
        t = step / 48.0
        rep = _corner_wrap_scaled_move_conflict_report(self, group_originals, allowed, t)
        if not rep.get("supported", True):
            hit_t = t
            hit_report = rep
            break
        previous_t = t

    lo, hi = previous_t, hit_t
    for _ in range(18):
        mid = (lo + hi) / 2.0
        rep = _corner_wrap_scaled_move_conflict_report(self, group_originals, allowed, mid)
        if rep.get("supported", True):
            lo = mid
        else:
            hi = mid
            hit_report = rep
    safe_scale = max(0.0, min(lo, 1.0))
    # Pozycje CaseLab są zapisywane do 0.001 mm. Cofamy grupę o 0.002 mm
    # wzdłuż wektora ruchu, aby późniejsze round(..., 3) nie zjadło ostatnich
    # mikrometrów wymaganego mostka i nie utworzyło konfliktu po ButtonRelease.
    max_component = max(abs(float(allowed.get(axis, 0.0) or 0.0)) for axis in ("x", "y", "z"))
    if max_component > 1e-12:
        safe_scale = max(0.0, safe_scale - min(1.0, 0.002 / max_component))
    result = {axis: float(allowed.get(axis, 0.0) or 0.0) * safe_scale for axis in ("x", "y", "z")}
    return result, hit_report

@_hardware_hole_transaction("hardware_tabs:wrap_selected_compound_preset_around_corner")
def wrap_selected_compound_preset_around_corner(self, target_wall=None, margin=None, event=None):
    """W1745C2: owiń preset przez narożnik z obwiednią i sztywną ramą grupy."""
    interactive_target = target_wall is None
    if self._project_edit_is_locked():
        return "break" if event is not None else False
    indices = _selected_compound_indices_quiet(self)
    if len(indices) < 2:
        messagebox.showwarning("Owiń przez narożnik", "Zaznacz preset złożony lub grupę.", parent=self)
        return "break" if event is not None else False
    walls = {str(_hardware_holes(self)[i].get("wall", "") or "").strip().lower() for i in indices}
    if len(walls) != 1:
        messagebox.showwarning("Owiń przez narożnik", "W1745C rozpoczyna owijanie od jednej wspólnej ściany.", parent=self)
        return "break" if event is not None else False
    source_wall = next(iter(walls))
    if source_wall not in {"front", "back", "left", "right"}:
        messagebox.showinfo("Owiń przez narożnik", "Pierwszy etap obsługuje FRONT/BACK/LEFT/RIGHT.", parent=self)
        return "break" if event is not None else False
    try:
        if str(self.corner_style.get() or "round").lower() != "round":
            messagebox.showinfo("Owiń przez narożnik", "Owijanie wymaga narożnika typu round.", parent=self)
            return "break" if event is not None else False
        case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
        case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
        corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
    except Exception:
        return "break" if event is not None else False
    if corner_r <= 0.0:
        messagebox.showinfo("Owiń przez narożnik", "Promień narożnika musi być większy od 0 mm.", parent=self)
        return "break" if event is not None else False

    # Kierunek jest wykrywany z położenia środka grupy. Można go podać jawnie
    # w testach / kolejnych poleceniach kopiowania między ścianami.
    axis = "y" if source_wall in {"left", "right"} else "x"
    logical = []
    for idx in indices:
        base = _shape_fit_baseline_hole(_hardware_holes(self)[idx]) if bool(_hardware_holes(self)[idx].get("shape_fit_active", False)) else dict(_hardware_holes(self)[idx])
        if bool(base.get("corner_wrap_active", False)):
            base = _corner_wrap_baseline_hole(base)
        try:
            logical.append(float(base.get(axis, 0.0)))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    center = sum(logical) / len(logical) if logical else 0.0
    if target_wall is None:
        target_wall = nearest_vertical_corner_target(source_wall, center)
    target_wall = str(target_wall or "").strip().lower()
    if (source_wall, target_wall) not in {
        ("left", "front"), ("left", "back"), ("right", "front"), ("right", "back"),
        ("front", "left"), ("front", "right"), ("back", "left"), ("back", "right"),
    }:
        messagebox.showwarning("Owiń przez narożnik", f"Nieprawidłowy narożnik {source_wall.upper()} → {target_wall.upper()}.", parent=self)
        return "break" if event is not None else False

    previous_margin = None
    for idx in indices:
        for key in ("corner_wrap_margin", "shape_fit_margin"):
            if key in _hardware_holes(self)[idx]:
                try:
                    previous_margin = max(float(_hardware_holes(self)[idx].get(key) or 0.0), 0.0)
                    break
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if previous_margin is not None:
            break
    if margin is None:
        if not interactive_target:
            # Wywołania programowe/testowe z jawnym targetem pozostają bez GUI.
            margin = previous_margin if previous_margin is not None else 0.8
        else:
            margin = simpledialog.askfloat(
                "Owiń preset przez narożnik",
                "Margines bezpieczeństwa [mm]:\n\n"
                "Margines chroni górę/dół BODY, linię podziału dwóch połówek,\n"
                "zewnętrzne końce ścian i mostki między sąsiednimi otworami.\n"
                "Na przejściu ŚCIANA → ŁUK → ŚCIANA nie powstaje przerwa.",
                initialvalue=(previous_margin if previous_margin is not None else 0.8),
                minvalue=0.0, maxvalue=5.0, parent=self,
            )
            if margin is None:
                return "break" if event is not None else False
    margin = min(max(float(margin), 0.0), 5.0)

    # Najpierw budujemy pełne bazowe szczeliny i wyliczamy JEDNĄ korektę dla
    # całej grupy. Nie wolno poprawiać każdego członu osobno, bo zmieniłby się
    # rozstaw presetu.
    prepared = []
    for idx in indices:
        current = dict(_hardware_holes(self)[idx])
        baseline = _shape_fit_baseline_hole(current) if bool(current.get("shape_fit_active", False)) else dict(current)
        baseline = _clear_corner_wrap_metadata(baseline, restore_geometry=True)
        baseline["wall"] = source_wall
        baseline["corner_wrap_source_wall"] = source_wall
        baseline["corner_wrap_target_wall"] = target_wall
        prepared.append((idx, current, baseline))
    # W1745C3A: przed walidacją wrap odzyskaj rozstaw presetu, jeżeli stary
    # indywidualny snap zgniótł go względem definicji bibliotecznej. Margines
    # krawędzi 0.8 mm NIE jest już automatycznie wymaganym mostkiem pomiędzy
    # szczelinami; mostek wewnętrzny zachowujemy z definicji/instancji.
    prepared, repaired_spacing, bridge_margin = _repair_corner_wrap_prepared_from_preset(self, prepared)
    if repaired_spacing:
        try:
            self.write_log(
                f"W1745C3A: odzyskano oryginalny rozstaw presetu przed owijaniem; "
                f"minimalny mostek={bridge_margin:.3g} mm."
            )
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    if bridge_margin <= 0.0:
        bridge_margin = _corner_wrap_current_bridge([b for _i, _c, b in prepared])
    safety_ctx = _corner_wrap_safety_context(self, margin, bridge_margin=bridge_margin)
    safety = vertical_corner_wrap_group_safety_shift(
        [b for _i, _c, b in prepared], target_wall=target_wall,
        case_w=case_w, case_l=case_l, case_h=case_h, corner_r=corner_r, margin=margin,
        **safety_ctx,
    )
    if not safety.get("supported"):
        reason = str(safety.get("reason", "brak miejsca"))
        detail = safety.get("detail") if isinstance(safety.get("detail"), dict) else {}
        if reason == "member_bridge":
            pair = detail.get("pair") or ("?", "?")
            bridge = float(detail.get("minimum_bridge", 0.0) or 0.0)
            reason_text = (
                f"za mały mostek materiału pomiędzy {pair[0]} i {pair[1]}: "
                f"{bridge:.3g} mm < zachowywane minimum {float(detail.get('required_bridge', bridge_margin) or bridge_margin):.3g} mm"
            )
        elif reason == "group_no_room_split":
            reason_text = "grupa nie mieści się bez przecięcia linii podziału dwóch połówek BODY"
        else:
            reason_text = reason
        messagebox.showwarning(
            "Owiń przez narożnik",
            f"Preset nie mieści się w bezpiecznej obwiedni dla marginesu {margin:g} mm.\n\nPowód: {reason_text}",
            parent=self,
        )
        return "break" if event is not None else False
    safety_axis = str(safety.get("source_axis", "") or "")
    safety_axis_delta = float(safety.get("axis_delta", 0.0) or 0.0)
    safety_z_delta = float(safety.get("z_delta", 0.0) or 0.0)

    self.push_undo_state("owinięcie presetu przez narożnik")
    wrapped = 0
    reaches_target = 0
    for idx, current, baseline in prepared:
        # Owijanie zastępuje B2 shape-fit. Wracamy najpierw do pełnej długości,
        # bo od tej chwili W jest długością po powierzchni, nie po jednej ścianie.
        for key in (
            "shape_fit_original_w", "shape_fit_original_radius", "shape_fit_axis",
            "shape_fit_center_shift", "shape_fit_margin", "shape_fit_mode", "shape_fit_active",
        ):
            baseline.pop(key, None)
        if safety_axis in ("x", "y") and abs(safety_axis_delta) > 1e-12:
            baseline[safety_axis] = float(baseline.get(safety_axis, 0.0) or 0.0) + safety_axis_delta
        if abs(safety_z_delta) > 1e-12:
            baseline["z"] = float(baseline.get("z", 0.0) or 0.0) + safety_z_delta
        plan = vertical_corner_wrap_plan(
            baseline, target_wall=target_wall, case_w=case_w, case_l=case_l, case_h=case_h,
            corner_r=corner_r, margin=margin
        )
        if not plan.get("supported"):
            continue
        item = dict(current)
        for key in (
            "shape_fit_original_w", "shape_fit_original_radius", "shape_fit_axis",
            "shape_fit_center_shift", "shape_fit_margin", "shape_fit_mode", "shape_fit_active",
        ):
            item.pop(key, None)
        item["wall"] = source_wall
        item = _apply_corner_wrap_plan_to_item(item, baseline, plan)
        item["corner_wrap_bridge_margin"] = float(bridge_margin)
        item["corner_wrap_split_protected"] = bool(safety_ctx.get("protect_split", False))
        if safety_ctx.get("split_z") is not None:
            item["corner_wrap_split_z"] = float(safety_ctx.get("split_z"))
        item["corner_wrap_frame_version"] = 3
        _hardware_holes(self)[idx] = item
        wrapped += 1
        if plan.get("target_present"):
            reaches_target += 1

    if wrapped == 0:
        try:
            self.undo_stack.pop()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        messagebox.showinfo("Owiń przez narożnik", "Brak obsługiwanych szczelin/otworów CUT typu rect/rounded/slot/oval.", parent=self)
        return "break" if event is not None else False

    # W1745C3C: nowo utworzony wrap nie może wejść w istniejący otwór ani
    # skasować wymaganego mostka materiału do obcego wycięcia. Własne człony
    # presetu są wyłączone z kontroli — ich mostek obsługuje osobny invariant.
    initial_wrapped_indices = [i for i in indices if 0 <= i < len(_hardware_holes(self)) and bool(_hardware_holes(self)[i].get("corner_wrap_active", False))]
    conflict = _corner_wrap_external_conflict_report(
        self, [_hardware_holes(self)[i] for i in initial_wrapped_indices],
        exclude_indices=initial_wrapped_indices, clearance=margin,
    )
    if not conflict.get("supported", True):
        # Cofnij dokładnie do stanu sprzed wrap; nie pozostawiaj częściowo
        # ustawionych metadanych ani zdeformowanych fragmentów źródłowych.
        for idx, current, _baseline in prepared:
            if 0 <= idx < len(_hardware_holes(self)):
                _hardware_holes(self)[idx] = dict(current)
        try:
            self.undo_stack.pop()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _note_corner_wrap_conflict(self, conflict, blocked=False)
        messagebox.showwarning(
            "Owiń przez narożnik — konflikt",
            _corner_wrap_conflict_text(conflict) +
            "\n\nOwijanie nie zostało włączone. Przesuń preset albo istniejący otwór, "
            "tak aby pozostał wymagany mostek materiału.",
            parent=self,
        )
        try:
            self.refresh_holes_tree()
            self.draw_preview()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return "break" if event is not None else False

    # W1745C2: zamroź relacje członów dokładnie w chwili włączenia owijania.
    # Od tej pory żaden clamp/snap/zmiana udziału LEFT→łuk→FRONT nie może
    # przeliczać odstępów z widocznych, przyciętych fragmentów.
    wrapped_indices = [i for i in indices if 0 <= i < len(_hardware_holes(self)) and bool(_hardware_holes(self)[i].get("corner_wrap_active", False))]
    if wrapped_indices:
        frame_axis = str(_hardware_holes(self)[wrapped_indices[0]].get("corner_wrap_source_axis", "") or "")
        if frame_axis in ("x", "y"):
            axis_values = [float(_hardware_holes(self)[i].get("corner_wrap_logical_center", 0.0) or 0.0) for i in wrapped_indices]
            z_values = [float(_hardware_holes(self)[i].get("z", 0.0) or 0.0) for i in wrapped_indices]
            anchor_axis = sum(axis_values) / len(axis_values)
            anchor_z = sum(z_values) / len(z_values)
            for pos, i in enumerate(wrapped_indices):
                item = dict(_hardware_holes(self)[i])
                item["corner_wrap_group_anchor_axis"] = float(anchor_axis)
                item["corner_wrap_member_axis_offset"] = float(axis_values[pos] - anchor_axis)
                item["corner_wrap_group_anchor_z"] = float(anchor_z)
                item["corner_wrap_member_z_offset"] = float(z_values[pos] - anchor_z)
                item["corner_wrap_bridge_margin"] = float(bridge_margin)
                item["corner_wrap_split_protected"] = bool(safety_ctx.get("protect_split", False))
                if safety_ctx.get("split_z") is not None:
                    item["corner_wrap_split_z"] = float(safety_ctx.get("split_z"))
                item["corner_wrap_frame_version"] = 3
                _hardware_holes(self)[i] = item

    _refresh_compound_selection_after_command(self, indices, active_index=indices[-1])
    self.write_log(
        f"W1745C2: owinięto preset {source_wall.upper()} → {target_wall.upper()} przez R={corner_r:g} mm; "
        f"margines={margin:g} mm; elementów={wrapped}, druga ściana aktywna={reaches_target}."
    )
    if reaches_target == 0:
        self.write_log("W1745C2: przesuń grupę bliżej narożnika — łuk/druga ściana pojawią się automatycznie.")
    return "break" if event is not None else True


@_hardware_hole_transaction("hardware_tabs:set_selected_compound_preset_corner_wrap_margin")
def set_selected_compound_preset_corner_wrap_margin(self, margin=None, event=None):
    """W1745C2: zmień margines aktywnego wrap bez rozpinania presetu."""
    indices = _selected_compound_indices_quiet(self)
    active = [i for i in indices if 0 <= i < len(_hardware_holes(self)) and bool(_hardware_holes(self)[i].get("corner_wrap_active", False))]
    if not active:
        return "break" if event is not None else False
    current_margin = max(float(_hardware_holes(self)[active[0]].get("corner_wrap_margin", 0.8) or 0.0), 0.0)
    if margin is None:
        margin = simpledialog.askfloat(
            "Margines owijania",
            "Margines bezpieczeństwa [mm] (0…5):\n\n"
            "Chroni górę/dół BODY, linię podziału połówek, końce ścian i mostki między otworami.\n"
            "Nie rozcina przejścia ŚCIANA → ŁUK → ŚCIANA.",
            initialvalue=current_margin, minvalue=0.0, maxvalue=5.0, parent=self,
        )
        if margin is None:
            return "break" if event is not None else False
    margin = min(max(float(margin), 0.0), 5.0)
    try:
        case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
        case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
        case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
        corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
        target_wall = str(_hardware_holes(self)[active[0]].get("corner_wrap_target_wall", "") or "")
        baselines = []
        for idx in active:
            cur = dict(_hardware_holes(self)[idx])
            base = _corner_wrap_baseline_hole(cur)
            axis = str(cur.get("corner_wrap_source_axis", "") or "")
            if axis in ("x", "y"):
                base[axis] = float(cur.get("corner_wrap_logical_center", base.get(axis, 0.0)) or 0.0)
            base["corner_wrap_source_wall"] = str(cur.get("corner_wrap_source_wall", cur.get("wall", "")) or "")
            base["corner_wrap_target_wall"] = target_wall
            baselines.append(base)
        bridge_margin = max(float(_hardware_holes(self)[active[0]].get("corner_wrap_bridge_margin", 0.0) or 0.0), 0.0)
        if bridge_margin <= 0.0:
            bridge_margin = _corner_wrap_current_bridge(baselines)
        safety_ctx = _corner_wrap_safety_context(self, margin, bridge_margin=bridge_margin)
        safety = vertical_corner_wrap_group_safety_shift(
            baselines, target_wall=target_wall, case_w=case_w, case_l=case_l, case_h=case_h,
            corner_r=corner_r, margin=margin, **safety_ctx,
        )
    except Exception:
        safety = {"supported": False, "reason": "błąd danych"}
    if not safety.get("supported"):
        messagebox.showwarning(
            "Margines owijania",
            f"Preset nie mieści się z marginesem {margin:g} mm.\n\nPowód: {safety.get('reason', 'brak miejsca')}",
            parent=self,
        )
        return "break" if event is not None else False

    before_margin_items = {idx: dict(_hardware_holes(self)[idx]) for idx in active}
    self.push_undo_state("zmiana marginesu owijania narożnika")
    for idx in active:
        item = dict(_hardware_holes(self)[idx])
        item["corner_wrap_margin"] = margin
        item["corner_wrap_bridge_margin"] = float(bridge_margin)
        item["corner_wrap_split_protected"] = bool(safety_ctx.get("protect_split", False))
        if safety_ctx.get("split_z") is not None:
            item["corner_wrap_split_z"] = float(safety_ctx.get("split_z"))
        item["corner_wrap_frame_version"] = 3
        _hardware_holes(self)[idx] = item
    _reapply_active_corner_wrap_for_indices(self, active)
    conflict = _corner_wrap_external_conflict_report(
        self, [_hardware_holes(self)[i] for i in active], exclude_indices=active, clearance=margin,
    )
    if not conflict.get("supported", True):
        for idx, item in before_margin_items.items():
            _hardware_holes(self)[idx] = dict(item)
        try:
            self.undo_stack.pop()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _note_corner_wrap_conflict(self, conflict, blocked=False)
        messagebox.showwarning(
            "Margines owijania — konflikt",
            _corner_wrap_conflict_text(conflict) +
            "\n\nNowy margines nie został zapisany.",
            parent=self,
        )
        _refresh_compound_selection_after_command(self, indices, active_index=active[-1])
        return "break" if event is not None else False
    _refresh_compound_selection_after_command(self, indices, active_index=active[-1])
    self.write_log(
        f"W1745C3A: margines krawędzi owijania = {margin:g} mm; "
        f"zachowywany mostek wewnętrzny = {bridge_margin:.3g} mm."
    )
    return "break" if event is not None else True


@_hardware_hole_transaction("hardware_tabs:restore_selected_compound_preset_corner_wrap")
def restore_selected_compound_preset_corner_wrap(self, event=None):
    """Wyłącz W1745C i przywróć pełne szczeliny na ścianie źródłowej."""
    indices = _selected_compound_indices_quiet(self)
    active = [i for i in indices if bool(_hardware_holes(self)[i].get("corner_wrap_active", False))]
    if not active:
        return "break" if event is not None else False
    self.push_undo_state("wyłączenie owijania narożnika")
    for idx in active:
        _hardware_holes(self)[idx] = _clear_corner_wrap_metadata(_hardware_holes(self)[idx], restore_geometry=True)
    _refresh_compound_selection_after_command(self, indices, active_index=indices[-1])
    self.write_log(f"W1745C: wyłączono owijanie narożnika ({len(active)} elem.).")
    return "break" if event is not None else True


@_hardware_hole_transaction("hardware_tabs:fit_selected_compound_preset_to_outline")
def fit_selected_compound_preset_to_outline(self, margin=None, event=None):
    """W1745B: skraca/odsuwa człony presetu, aby nie wchodziły w strefę narożnika."""
    if self._project_edit_is_locked():
        self.write_log("Dopasowanie presetu zablokowane: projekt jest zablokowany.")
        return "break" if event is not None else False
    indices = _selected_compound_indices_quiet(self)
    if len(indices) < 2:
        messagebox.showwarning("Dopasuj preset", "Zaznacz element presetu złożonego lub grupy.", parent=self)
        return "break" if event is not None else False

    walls = {str(_hardware_holes(self)[i].get("wall", "front") or "front").lower() for i in indices}
    if len(walls) != 1:
        messagebox.showwarning("Dopasuj preset", "Dopasowanie wymaga jednej wspólnej ściany.", parent=self)
        return "break" if event is not None else False

    try:
        corner_style = str(self.corner_style.get() or "round").lower()
    except Exception:
        corner_style = "round"
    if corner_style != "round":
        messagebox.showinfo("Dopasuj preset", "Automatyczne dopasowanie W1745B obsługuje obecnie narożniki typu round.", parent=self)
        return "break" if event is not None else False

    if margin is None:
        previous = None
        for idx in indices:
            if "shape_fit_margin" in _hardware_holes(self)[idx]:
                try:
                    previous = float(_hardware_holes(self)[idx].get("shape_fit_margin"))
                    break
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        margin = simpledialog.askfloat(
            "Dopasuj preset do zaokrągleń",
            "Margines bezpieczeństwa od strefy narożnika [mm]:\n\n"
            "FRONT/BACK/LEFT/RIGHT — dopasowanie do rzeczywistego łuku w rzucie ściany.\n"
            "LID/BOTTOM — dopasowanie do rzeczywistego łuku narożnika.",
            initialvalue=(previous if previous is not None else 0.8),
            minvalue=0.0,
            maxvalue=50.0,
            parent=self,
        )
        if margin is None:
            return "break" if event is not None else False
    margin = max(float(margin), 0.0)

    case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
    case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
    case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
    corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
    self.push_undo_state("dopasowanie presetu do zaokrągleń")

    changed = 0
    supported = 0
    skipped = 0
    for idx in indices:
        current = dict(_hardware_holes(self)[idx])
        if bool(current.get("corner_wrap_active", False)):
            current = _clear_corner_wrap_metadata(current, restore_geometry=True)
        baseline = _shape_fit_baseline_hole(current)
        fitted, info = fit_hole_to_case_outline(
            baseline,
            case_w=case_w,
            case_l=case_l,
            case_h=case_h,
            corner_r=corner_r,
            corner_style=corner_style,
            margin=margin,
        )
        if not info.get("supported"):
            skipped += 1
            continue
        supported += 1
        axis = str(info.get("axis", "") or "")
        if "shape_fit_original_w" not in current:
            current["shape_fit_original_w"] = float(baseline.get("w", current.get("w", 0.0)) or 0.0)
            current["shape_fit_original_radius"] = float(baseline.get("radius", current.get("radius", 0.0)) or 0.0)
        # Wstaw wynik do bieżącego słownika, zachowując provenance/group metadata.
        if axis in ("x", "y"):
            current[axis] = fitted.get(axis, baseline.get(axis, 0.0))
        current["w"] = fitted.get("w", baseline.get("w", current.get("w", 0.0)))
        current["radius"] = fitted.get("radius", baseline.get("radius", current.get("radius", 0.0)))
        current["shape_fit_axis"] = axis
        current["shape_fit_center_shift"] = float(fitted.get(axis, 0.0) or 0.0) - float(baseline.get(axis, 0.0) or 0.0) if axis else 0.0
        current["shape_fit_margin"] = margin
        current["shape_fit_mode"] = "rounded_outline"
        current["shape_fit_active"] = True
        _hardware_holes(self)[idx] = current
        if info.get("changed"):
            changed += 1

    if supported == 0:
        try:
            self.undo_stack.pop()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        messagebox.showinfo("Dopasuj preset", "W tej grupie nie ma obsługiwanych elementów rect/rounded/slot/oval.", parent=self)
        return "break" if event is not None else False

    _refresh_compound_selection_after_command(self, indices, active_index=indices[-1])
    wall = next(iter(walls))
    self.write_log(
        f"Preset: dopasowanie do zaokrągleń — ściana {wall.upper()}, R={corner_r:g} mm, "
        f"margines={margin:g} mm; zmieniono {changed}/{supported}, pominięto {skipped}."
    )
    return "break" if event is not None else True


@_hardware_hole_transaction("hardware_tabs:restore_selected_compound_preset_shape_fit")
def restore_selected_compound_preset_shape_fit(self, event=None):
    """W1745B: odwraca shape-fit zachowując późniejsze przesunięcie całej grupy."""
    if self._project_edit_is_locked():
        return "break" if event is not None else False
    indices = _selected_compound_indices_quiet(self)
    if len(indices) < 2:
        return "break" if event is not None else False
    fitted_indices = [i for i in indices if bool(_hardware_holes(self)[i].get("shape_fit_active", False))]
    if not fitted_indices:
        self.write_log("Preset: brak aktywnego dopasowania do przywrócenia.")
        return "break" if event is not None else False

    self.push_undo_state("przywrócenie wymiarów presetu przed dopasowaniem")
    for idx in fitted_indices:
        item = dict(_hardware_holes(self)[idx])
        axis = str(item.get("shape_fit_axis", "") or "")
        shift = float(item.get("shape_fit_center_shift", 0.0) or 0.0)
        if axis in ("x", "y"):
            item[axis] = float(item.get(axis, 0.0) or 0.0) - shift
        if "shape_fit_original_w" in item:
            item["w"] = float(item.get("shape_fit_original_w", item.get("w", 0.0)) or 0.0)
        if "shape_fit_original_radius" in item:
            item["radius"] = float(item.get("shape_fit_original_radius", item.get("radius", 0.0)) or 0.0)
        for key in (
            "shape_fit_original_w", "shape_fit_original_radius", "shape_fit_axis",
            "shape_fit_center_shift", "shape_fit_margin", "shape_fit_mode", "shape_fit_active",
        ):
            item.pop(key, None)
        _hardware_holes(self)[idx] = item

    _refresh_compound_selection_after_command(self, indices, active_index=indices[-1])
    self.write_log(f"Preset: przywrócono geometrię sprzed dopasowania ({len(fitted_indices)} elem.).")
    return "break" if event is not None else True


def _compound_group_plane_fields(self, indices):
    """Zwraca dwie osie powierzchni dla jednorodnej grupy."""
    walls = {str(self.holes[i].get("wall", "front") or "front").lower() for i in indices}
    if len(walls) != 1:
        self.write_log("Operacja grupowa: elementy grupy znajdują się na różnych powierzchniach.")
        return None
    wall = next(iter(walls))
    if wall in ["front", "front_inside", "back", "back_inside", "panel_front", "panel_back"]:
        return ("x", "z")
    if wall in ["left", "left_inside", "right", "right_inside"]:
        return ("y", "z")
    if wall in ["lid", "lid_inside", "bottom", "bottom_inside"]:
        return ("x", "y")
    self.write_log(f"Operacja grupowa: nieobsługiwana powierzchnia {wall}.")
    return None

@_hardware_hole_transaction("hardware_tabs:rotate_selected_compound_group_90")
def rotate_selected_compound_group_90(self, clockwise=True, event=None):
    """FIX277I: obraca cały preset złożony o 90° wokół środka grupy."""
    if self._project_edit_is_locked():
        return "break" if event is not None else None
    indices = self.get_selected_compound_group_indices()
    if not indices:
        return "break" if event is not None else None
    fields = self._compound_group_plane_fields(indices)
    if not fields:
        return "break" if event is not None else None
    a, b = fields
    editable = [i for i in indices if not bool(_hardware_holes(self)[i].get("locked", False))]
    if not editable:
        self.write_log("Obrót grupy: wszystkie elementy są zablokowane.")
        return "break" if event is not None else None
    center_a = sum(float(_hardware_holes(self)[i].get(a, 0) or 0) for i in editable) / len(editable)
    center_b = sum(float(_hardware_holes(self)[i].get(b, 0) or 0) for i in editable) / len(editable)
    self.push_undo_state("Preset złożony: obrót 90°")
    for i in editable:
        item = dict(_hardware_holes(self)[i])
        da = float(item.get(a, 0) or 0) - center_a
        db = float(item.get(b, 0) or 0) - center_b
        if clockwise:
            na, nb = db, -da
        else:
            na, nb = -db, da
        item[a] = self.snap_preview_value(center_a + na)
        item[b] = self.snap_preview_value(center_b + nb)
        item["w"], item["h"] = float(item.get("h", 1) or 1), float(item.get("w", 1) or 1)
        item["rotation_deg"] = (float(item.get("rotation_deg", 0) or 0) + (90 if clockwise else -90)) % 360
        _hardware_holes(self)[i] = self.clamp_hole_position(item)
    active = self.get_selected_hole_index()
    self.refresh_holes_tree()
    if active is not None:
        self.select_hole_index(active)
        self.set_hole_fields(_hardware_holes(self)[active])
    self.draw_preview()
    self.schedule_autosave()
    self.write_log(f"Preset złożony: obrócono całą grupę o {'90°' if clockwise else '-90°'}.")
    return "break" if event is not None else None

@_hardware_hole_transaction("hardware_tabs:mirror_selected_compound_group")
def mirror_selected_compound_group(self, axis_index=0, event=None):
    """FIX277I: odbija cały preset złożony wokół środka jego obrysu."""
    if self._project_edit_is_locked():
        return "break" if event is not None else None
    indices = self.get_selected_compound_group_indices()
    if not indices:
        return "break" if event is not None else None
    fields = self._compound_group_plane_fields(indices)
    if not fields:
        return "break" if event is not None else None
    field = fields[0 if int(axis_index) == 0 else 1]
    editable = [i for i in indices if not bool(_hardware_holes(self)[i].get("locked", False))]
    values = [float(_hardware_holes(self)[i].get(field, 0) or 0) for i in editable]
    if not values:
        return "break" if event is not None else None
    center = (min(values) + max(values)) / 2.0
    self.push_undo_state(f"Preset złożony: lustro osi {field.upper()}")
    for i in editable:
        item = dict(_hardware_holes(self)[i])
        item[field] = self.snap_preview_value(2.0 * center - float(item.get(field, 0) or 0))
        _hardware_holes(self)[i] = self.clamp_hole_position(item)
    active = self.get_selected_hole_index()
    self.refresh_holes_tree()
    if active is not None:
        self.select_hole_index(active)
        self.set_hole_fields(_hardware_holes(self)[active])
    self.draw_preview()
    self.schedule_autosave()
    self.write_log(f"Preset złożony: odbito całą grupę względem osi {field.upper()}.")
    return "break" if event is not None else None

def get_selected_compound_groups(self):
    """FIX277L: zwraca zaznaczone grupy presetów złożonych na jednej powierzchni."""
    candidate_indices = set()
    try:
        candidate_indices.update(self.get_selected_hole_indices())
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        for record in list(getattr(self, "preview_multi_selection", []) or []):
            if isinstance(record, dict) and record.get("kind") == "hole":
                idx = record.get("data", {}).get("index")
                if idx is not None:
                    candidate_indices.add(int(idx))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    try:
        selected = getattr(self, "preview_selected_element", None)
        if isinstance(selected, dict) and selected.get("kind") == "hole":
            idx = selected.get("data", {}).get("index")
            if idx is not None:
                candidate_indices.add(int(idx))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    group_ids = []
    for idx in sorted(candidate_indices):
        if not (0 <= idx < len(self.holes)):
            continue
        gid = str(self.holes[idx].get("group_id", "") or "")
        if gid and gid not in group_ids:
            group_ids.append(gid)
    groups = []
    for gid in group_ids:
        indices = self.get_hole_group_indices(gid)
        if len(indices) >= 2:
            groups.append({"group_id": gid, "indices": indices})
    if len(groups) < 2:
        messagebox.showwarning(
            "Wybierz co najmniej 2 grupy",
            "Zaznacz elementy należące do co najmniej dwóch presetów złożonych.\n"
            "Możesz użyć Ctrl w tabeli otworów albo wielokrotnego zaznaczenia w podglądzie."
        )
        return []
    walls = {
        str(self.holes[g["indices"][0]].get("wall", "front") or "front").lower()
        for g in groups
    }
    if len(walls) != 1:
        messagebox.showwarning(
            "Różne powierzchnie",
            "Wyrównywane grupy muszą znajdować się na tej samej powierzchni."
        )
        return []
    fields = self._compound_group_plane_fields(groups[0]["indices"])
    if not fields:
        return []
    for group in groups:
        group["fields"] = fields
        group["wall"] = next(iter(walls))
    return groups

def _compound_group_bounds(self, group, axis_a, axis_b):
    """Oblicza obrys grupy w dwóch osiach aktywnej powierzchni."""
    min_a = float("inf"); max_a = float("-inf")
    min_b = float("inf"); max_b = float("-inf")
    for idx in group["indices"]:
        item = self.holes[idx]
        ca = float(item.get(axis_a, 0) or 0)
        cb = float(item.get(axis_b, 0) or 0)
        wa = max(float(item.get("w", 0) or 0), 0.0)
        hb = max(float(item.get("h", 0) or 0), 0.0)
        min_a = min(min_a, ca - wa / 2.0)
        max_a = max(max_a, ca + wa / 2.0)
        min_b = min(min_b, cb - hb / 2.0)
        max_b = max(max_b, cb + hb / 2.0)
    return {
        "min_a": min_a, "max_a": max_a, "center_a": (min_a + max_a) / 2.0,
        "min_b": min_b, "max_b": max_b, "center_b": (min_b + max_b) / 2.0,
        "size_a": max_a - min_a, "size_b": max_b - min_b,
    }

@_hardware_hole_transaction("hardware_tabs:_move_compound_group_exact")
def _move_compound_group_exact(self, group, axis_a, axis_b, delta_a=0.0, delta_b=0.0):
    """Przesuwa całą grupę jednakowym wektorem, bez rozjeżdżania elementów."""
    before_items = {idx: dict(_hardware_holes(self)[idx]) for idx in group["indices"] if 0 <= idx < len(_hardware_holes(self))}
    for idx in group["indices"]:
        if bool(_hardware_holes(self)[idx].get("locked", False)):
            continue
        visible = dict(_hardware_holes(self)[idx])
        if bool(visible.get("corner_wrap_active", False)):
            base = _corner_wrap_baseline_hole(visible)
        elif bool(visible.get("shape_fit_active", False)):
            base = _shape_fit_baseline_hole(visible)
        else:
            base = dict(visible)
        item = dict(visible)
        item[axis_a] = self.snap_preview_value(float(base.get(axis_a, 0) or 0) + delta_a)
        item[axis_b] = self.snap_preview_value(float(base.get(axis_b, 0) or 0) + delta_b)
        if bool(visible.get("corner_wrap_active", False)):
            source_axis = str(visible.get("corner_wrap_source_axis", "") or "")
            if source_axis in ("x", "y"):
                item["corner_wrap_logical_center"] = float(item.get(source_axis, base.get(source_axis, 0.0)) or 0.0)
            item["w"] = float(base.get("w", item.get("w", 0.0)) or 0.0)
            item["radius"] = float(base.get("radius", item.get("radius", 0.0)) or 0.0)
        _hardware_holes(self)[idx] = item
    _reapply_active_shape_fit_for_indices(self, group.get("indices", []))
    _reapply_active_corner_wrap_for_indices(self, group.get("indices", []))
    wrapped_indices = [i for i in group.get("indices", []) if 0 <= i < len(_hardware_holes(self)) and bool(_hardware_holes(self)[i].get("corner_wrap_active", False))]
    if wrapped_indices:
        clearance = max(float(_hardware_holes(self)[wrapped_indices[0]].get("corner_wrap_margin", 0.8) or 0.0), 0.0)
        conflict = _corner_wrap_external_conflict_report(
            self, [_hardware_holes(self)[i] for i in wrapped_indices],
            exclude_indices=wrapped_indices, clearance=clearance,
        )
        if not conflict.get("supported", True):
            for idx, item in before_items.items():
                _hardware_holes(self)[idx] = dict(item)
            _note_corner_wrap_conflict(self, conflict, blocked=True)
            return False
    return True

def _refresh_after_compound_multi_transform(self, groups, log_message):
    all_indices = sorted({idx for group in groups for idx in group["indices"]})
    self.refresh_holes_tree()
    try:
        self.holes_tree.selection_set([str(i) for i in all_indices])
        if all_indices:
            self.holes_tree.see(str(all_indices[-1]))
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    self.preview_multi_selection = [
        {"kind": "hole", "data": {"index": i}} for i in all_indices
    ]
    self.preview_selected_element = self.preview_multi_selection[-1] if self.preview_multi_selection else None
    self.sync_preview_multi_selection_to_trees()
    self.draw_preview()
    self.update_selected_preview_toolbar()
    self.schedule_autosave()
    self.write_log(log_message)

def align_selected_compound_groups(self, mode):
    """FIX277L: wyrównuje lub rozkłada zaznaczone grupy presetów złożonych."""
    if self._project_edit_is_locked():
        return
    groups = self.get_selected_compound_groups()
    if not groups:
        return
    axis_a, axis_b = groups[0]["fields"]
    data = [(group, self._compound_group_bounds(group, axis_a, axis_b)) for group in groups]

    self.push_undo_state("Preset złożony: wyrównanie grup")
    if mode in ("min_a", "max_a", "center_a", "min_b", "max_b", "center_b"):
        if mode.startswith("min_"):
            target = min(bounds[mode] for _, bounds in data)
        elif mode.startswith("max_"):
            target = max(bounds[mode] for _, bounds in data)
        else:
            target = sum(bounds[mode] for _, bounds in data) / len(data)
        for group, bounds in data:
            delta = target - bounds[mode]
            if mode.endswith("_a"):
                self._move_compound_group_exact(group, axis_a, axis_b, delta_a=delta)
            else:
                self._move_compound_group_exact(group, axis_a, axis_b, delta_b=delta)
        label_map = {
            "min_a": f"do początku osi {axis_a.upper()}",
            "max_a": f"do końca osi {axis_a.upper()}",
            "center_a": f"do środka osi {axis_a.upper()}",
            "min_b": f"do początku osi {axis_b.upper()}",
            "max_b": f"do końca osi {axis_b.upper()}",
            "center_b": f"do środka osi {axis_b.upper()}",
        }
        self._refresh_after_compound_multi_transform(
            groups, f"Preset złożony: wyrównano {len(groups)} grup {label_map[mode]}."
        )
        return

    axis_key = "a" if mode.endswith("_a") else "b"
    center_key = f"center_{axis_key}"
    min_key = f"min_{axis_key}"
    max_key = f"max_{axis_key}"
    ordered = sorted(data, key=lambda pair: pair[1][center_key])
    if len(ordered) < 3:
        try:
            self.undo_stack.pop()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        messagebox.showinfo("Za mało grup", "Równomierne rozmieszczenie wymaga co najmniej 3 grup.")
        return

    if mode.startswith("centers"):
        first = ordered[0][1][center_key]
        last = ordered[-1][1][center_key]
        step = (last - first) / (len(ordered) - 1)
        for pos, (group, bounds) in enumerate(ordered[1:-1], start=1):
            delta = first + pos * step - bounds[center_key]
            if axis_key == "a":
                self._move_compound_group_exact(group, axis_a, axis_b, delta_a=delta)
            else:
                self._move_compound_group_exact(group, axis_a, axis_b, delta_b=delta)
        detail = "równomiernie według środków"
    else:
        total_span = ordered[-1][1][max_key] - ordered[0][1][min_key]
        total_sizes = sum(bounds[f"size_{axis_key}"] for _, bounds in ordered)
        gap = (total_span - total_sizes) / (len(ordered) - 1)
        cursor = ordered[0][1][max_key] + gap
        for group, bounds in ordered[1:-1]:
            delta = cursor - bounds[min_key]
            if axis_key == "a":
                self._move_compound_group_exact(group, axis_a, axis_b, delta_a=delta)
            else:
                self._move_compound_group_exact(group, axis_a, axis_b, delta_b=delta)
            cursor += bounds[f"size_{axis_key}"] + gap
        detail = "z równymi odstępami między obrysami"
    axis_name = axis_a.upper() if axis_key == "a" else axis_b.upper()
    self._refresh_after_compound_multi_transform(
        groups, f"Preset złożony: rozmieszczono {len(groups)} grup w osi {axis_name} {detail}."
    )

def set_selected_compound_groups_exact_gap(self):
    """FIX277L: ustawia dokładny odstęp między kolejnymi grupami."""
    if self._project_edit_is_locked():
        return
    groups = self.get_selected_compound_groups()
    if not groups:
        return
    axis_a, axis_b = groups[0]["fields"]
    win = tk.Toplevel(self)
    win.title("Dokładny odstęp między grupami")
    win.transient(self)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=12)
    frm.pack(fill="both", expand=True)
    axis_var = tk.StringVar(value=axis_a)
    gap_var = tk.StringVar(value="5.0")
    ttk.Label(frm, text="Oś rozmieszczenia").grid(row=0, column=0, sticky="w", padx=3, pady=4)
    ttk.Combobox(frm, textvariable=axis_var, values=[axis_a, axis_b], state="readonly", width=8).grid(row=0, column=1, sticky="ew", padx=3, pady=4)
    ttk.Label(frm, text="Odstęp między obrysami [mm]").grid(row=1, column=0, sticky="w", padx=3, pady=4)
    ttk.Entry(frm, textvariable=gap_var, width=10).grid(row=1, column=1, sticky="ew", padx=3, pady=4)
    ttk.Label(
        frm,
        text="Pierwsza grupa pozostaje na miejscu. Kolejne są ustawiane za nią z podanym odstępem.",
        foreground="#555555", wraplength=340, justify="left"
    ).grid(row=2, column=0, columnspan=2, sticky="w", padx=3, pady=(4, 8))

    def apply_gap():
        try:
            gap = float(gap_var.get().replace(",", "."))
        except Exception:
            messagebox.showerror("Błędny odstęp", "Podaj poprawną wartość odstępu.", parent=win)
            return
        axis = axis_var.get()
        key = "a" if axis == axis_a else "b"
        min_key = f"min_{key}"; max_key = f"max_{key}"; center_key = f"center_{key}"
        data = [(group, self._compound_group_bounds(group, axis_a, axis_b)) for group in groups]
        ordered = sorted(data, key=lambda pair: pair[1][center_key])
        self.push_undo_state("Preset złożony: dokładny odstęp grup")
        cursor = ordered[0][1][max_key] + gap
        for group, bounds in ordered[1:]:
            delta = cursor - bounds[min_key]
            if key == "a":
                self._move_compound_group_exact(group, axis_a, axis_b, delta_a=delta)
            else:
                self._move_compound_group_exact(group, axis_a, axis_b, delta_b=delta)
            cursor += bounds[f"size_{key}"] + gap
        self._refresh_after_compound_multi_transform(
            groups, f"Preset złożony: ustawiono odstęp {gap:g} mm między {len(groups)} grupami w osi {axis.upper()}."
        )
        win.destroy()

    buttons = ttk.Frame(frm)
    buttons.grid(row=3, column=0, columnspan=2, sticky="ew")
    buttons.columnconfigure(0, weight=1); buttons.columnconfigure(1, weight=1)
    ttk.Button(buttons, text="Zastosuj", command=apply_gap).grid(row=0, column=0, sticky="ew", padx=(0, 4))
    ttk.Button(buttons, text="Anuluj", command=win.destroy).grid(row=0, column=1, sticky="ew", padx=(4, 0))
    frm.columnconfigure(1, weight=1)
    win.update_idletasks()
    try:
        x = self.winfo_rootx() + max((self.winfo_width() - win.winfo_width()) // 2, 0)
        y = self.winfo_rooty() + max((self.winfo_height() - win.winfo_height()) // 2, 0)
        win.geometry(f"+{x}+{y}")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    win.grab_set()
    win.wait_window()

@_hardware_hole_transaction("hardware_tabs:duplicate_selected_compound_group_array")
def duplicate_selected_compound_group_array(self, event=None):
    """FIX277J: tworzy serię kopii całego presetu złożonego z zadanym przesunięciem."""
    if self._project_edit_is_locked():
        return "break" if event is not None else None
    indices = self.get_selected_compound_group_indices()
    if not indices:
        return "break" if event is not None else None
    fields = self._compound_group_plane_fields(indices)
    if not fields:
        return "break" if event is not None else None
    axis_a, axis_b = fields

    win = tk.Toplevel(self)
    win.title("Powiel cały preset złożony")
    win.transient(self)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=12)
    frm.pack(fill="both", expand=True)

    ttk.Label(frm, text="Liczba kopii").grid(row=0, column=0, sticky="w", padx=3, pady=4)
    count_var = tk.StringVar(value="1")
    ttk.Entry(frm, textvariable=count_var, width=10).grid(row=0, column=1, sticky="ew", padx=3, pady=4)

    ttk.Label(frm, text=f"Przesunięcie osi {axis_a.upper()} [mm]").grid(row=1, column=0, sticky="w", padx=3, pady=4)
    offset_a_var = tk.StringVar(value="10.0")
    ttk.Entry(frm, textvariable=offset_a_var, width=10).grid(row=1, column=1, sticky="ew", padx=3, pady=4)

    ttk.Label(frm, text=f"Przesunięcie osi {axis_b.upper()} [mm]").grid(row=2, column=0, sticky="w", padx=3, pady=4)
    offset_b_var = tk.StringVar(value="0.0")
    ttk.Entry(frm, textvariable=offset_b_var, width=10).grid(row=2, column=1, sticky="ew", padx=3, pady=4)

    ttk.Label(
        frm,
        text="Każda kopia dostaje własną grupę i zachowuje układ wszystkich elementów.",
        foreground="#555555",
        wraplength=330,
        justify="left",
    ).grid(row=3, column=0, columnspan=2, sticky="w", padx=3, pady=(5, 8))

    result = {"ok": False}

    def apply_copy():
        try:
            count = int(float(count_var.get().replace(",", ".")))
            da = float(offset_a_var.get().replace(",", "."))
            db = float(offset_b_var.get().replace(",", "."))
        except Exception:
            messagebox.showerror("Błędne dane", "Podaj poprawną liczbę kopii i przesunięcia.", parent=win)
            return
        if count < 1 or count > 50:
            messagebox.showerror("Błędna liczba", "Liczba kopii musi być z zakresu 1–50.", parent=win)
            return
        if abs(da) < 1e-9 and abs(db) < 1e-9:
            messagebox.showerror("Brak przesunięcia", "Co najmniej jedno przesunięcie musi być różne od zera.", parent=win)
            return

        self.push_undo_state("Preset złożony: seria kopii")
        original_items = [copy.deepcopy(_hardware_holes(self)[i]) for i in indices]
        new_selection = []
        last_group_id = ""
        for copy_no in range(1, count + 1):
            copied_group = []
            for source in original_items:
                item = copy.deepcopy(source)
                item[axis_a] = self.snap_preview_value(float(item.get(axis_a, 0) or 0) + da * copy_no)
                item[axis_b] = self.snap_preview_value(float(item.get(axis_b, 0) or 0) + db * copy_no)
                base_group_name = str(item.get("group_name", "Preset złożony") or "Preset złożony")
                item["group_name"] = f"{base_group_name} — kopia {copy_no}"
                item["locked"] = False
                item["enabled"] = True
                copied_group.append(item)
            self.project_core.presets.reidentify_copied_holes(copied_group)
            if copied_group and not str(copied_group[0].get("group_id", "") or ""):
                fallback_group_id = self.make_compound_group_id("grp_copy")
                for item in copied_group:
                    item["group_id"] = fallback_group_id
            last_group_id = str(copied_group[0].get("group_id", "") or "") if copied_group else ""
            for item in copied_group:
                item = self.clamp_hole_position(item)
                _hardware_holes(self).append(item)
                new_selection.append({"kind": "hole", "data": {"index": len(_hardware_holes(self)) - 1}})

        self.preview_multi_selection = [
            rec for rec in new_selection
            if str(_hardware_holes(self)[rec["data"]["index"]].get("group_id", "")) == last_group_id
        ]
        self.preview_selected_element = self.preview_multi_selection[-1] if self.preview_multi_selection else None
        self.refresh_holes_tree()
        self.sync_preview_multi_selection_to_trees()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        self.write_log(
            f"Preset złożony: utworzono {count} kopii; krok {axis_a.upper()}={da:g} mm, {axis_b.upper()}={db:g} mm."
        )
        result["ok"] = True
        win.destroy()

    buttons = ttk.Frame(frm)
    buttons.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(4, 0))
    buttons.columnconfigure(0, weight=1)
    buttons.columnconfigure(1, weight=1)
    ttk.Button(buttons, text="Utwórz kopie", command=apply_copy).grid(row=0, column=0, sticky="ew", padx=(0, 4))
    ttk.Button(buttons, text="Anuluj", command=win.destroy).grid(row=0, column=1, sticky="ew", padx=(4, 0))
    frm.columnconfigure(1, weight=1)
    win.update_idletasks()
    try:
        x = self.winfo_rootx() + max((self.winfo_width() - win.winfo_width()) // 2, 0)
        y = self.winfo_rooty() + max((self.winfo_height() - win.winfo_height()) // 2, 0)
        win.geometry(f"+{x}+{y}")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    win.grab_set()
    win.wait_window()
    return "break" if event is not None else result["ok"]

@_hardware_hole_transaction("hardware_tabs:duplicate_selected_compound_group_grid")
def duplicate_selected_compound_group_grid(self, event=None):
    """FIX277K: tworzy siatkę kopii całego presetu złożonego."""
    if self._project_edit_is_locked():
        return "break" if event is not None else None
    indices = self.get_selected_compound_group_indices()
    if not indices:
        return "break" if event is not None else None
    fields = self._compound_group_plane_fields(indices)
    if not fields:
        return "break" if event is not None else None
    axis_a, axis_b = fields

    win = tk.Toplevel(self)
    win.title("Siatka kopii presetu złożonego")
    win.transient(self)
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=12)
    frm.pack(fill="both", expand=True)

    cols_var = tk.StringVar(value="2")
    rows_var = tk.StringVar(value="2")
    step_a_var = tk.StringVar(value="15.0")
    step_b_var = tk.StringVar(value="15.0")
    stagger_enabled_var = tk.BooleanVar(value=False)
    stagger_var = tk.StringVar(value="7.5")
    skip_center_var = tk.BooleanVar(value=False)
    include_original_var = tk.BooleanVar(value=True)

    ttk.Label(frm, text="Liczba kolumn").grid(row=0, column=0, sticky="w", padx=3, pady=4)
    ttk.Entry(frm, textvariable=cols_var, width=10).grid(row=0, column=1, sticky="ew", padx=3, pady=4)
    ttk.Label(frm, text="Liczba rzędów").grid(row=1, column=0, sticky="w", padx=3, pady=4)
    ttk.Entry(frm, textvariable=rows_var, width=10).grid(row=1, column=1, sticky="ew", padx=3, pady=4)
    ttk.Label(frm, text=f"Odstęp osi {axis_a.upper()} [mm]").grid(row=2, column=0, sticky="w", padx=3, pady=4)
    ttk.Entry(frm, textvariable=step_a_var, width=10).grid(row=2, column=1, sticky="ew", padx=3, pady=4)
    ttk.Label(frm, text=f"Odstęp osi {axis_b.upper()} [mm]").grid(row=3, column=0, sticky="w", padx=3, pady=4)
    ttk.Entry(frm, textvariable=step_b_var, width=10).grid(row=3, column=1, sticky="ew", padx=3, pady=4)

    ttk.Checkbutton(frm, text="Przesuń co drugi rząd", variable=stagger_enabled_var).grid(row=4, column=0, sticky="w", padx=3, pady=4)
    ttk.Entry(frm, textvariable=stagger_var, width=10).grid(row=4, column=1, sticky="ew", padx=3, pady=4)
    ttk.Checkbutton(frm, text="Pomiń środkową pozycję", variable=skip_center_var).grid(row=5, column=0, columnspan=2, sticky="w", padx=3, pady=4)
    ttk.Checkbutton(frm, text="Oryginał jest pierwszą pozycją siatki", variable=include_original_var).grid(row=6, column=0, columnspan=2, sticky="w", padx=3, pady=4)

    ttk.Label(
        frm,
        text=(
            "Każda kopia dostaje własny identyfikator grupy. "
            "Odstępy są mierzone od środka jednej grupy do środka następnej."
        ),
        foreground="#555555", wraplength=360, justify="left",
    ).grid(row=7, column=0, columnspan=2, sticky="w", padx=3, pady=(5, 8))

    result = {"ok": False}

    def apply_grid():
        try:
            cols = int(float(cols_var.get().replace(",", ".")))
            rows = int(float(rows_var.get().replace(",", ".")))
            step_a = float(step_a_var.get().replace(",", "."))
            step_b = float(step_b_var.get().replace(",", "."))
            stagger = float(stagger_var.get().replace(",", "."))
        except Exception:
            messagebox.showerror("Błędne dane", "Podaj poprawne liczby kolumn, rzędów i odstępów.", parent=win)
            return
        if not (1 <= cols <= 20 and 1 <= rows <= 20):
            messagebox.showerror("Błędny zakres", "Kolumny i rzędy muszą być z zakresu 1–20.", parent=win)
            return
        if cols * rows > 200:
            messagebox.showerror("Za dużo kopii", "Siatka może zawierać maksymalnie 200 pozycji.", parent=win)
            return
        if cols > 1 and abs(step_a) < 1e-9:
            messagebox.showerror("Brak odstępu", f"Dla wielu kolumn odstęp osi {axis_a.upper()} nie może wynosić 0.", parent=win)
            return
        if rows > 1 and abs(step_b) < 1e-9:
            messagebox.showerror("Brak odstępu", f"Dla wielu rzędów odstęp osi {axis_b.upper()} nie może wynosić 0.", parent=win)
            return

        original_items = [copy.deepcopy(_hardware_holes(self)[i]) for i in indices]
        self.push_undo_state("Preset złożony: siatka kopii")
        created_records = []
        last_group_id = ""
        position_no = 0
        center_col = (cols - 1) / 2.0
        center_row = (rows - 1) / 2.0

        for row_no in range(rows):
            for col_no in range(cols):
                is_origin = (row_no == 0 and col_no == 0)
                if include_original_var.get() and is_origin:
                    continue
                if skip_center_var.get() and abs(col_no - center_col) < 1e-9 and abs(row_no - center_row) < 1e-9:
                    continue
                position_no += 1
                da = step_a * col_no
                db = step_b * row_no
                if stagger_enabled_var.get() and (row_no % 2 == 1):
                    da += stagger
                copied_group = []
                for source in original_items:
                    item = copy.deepcopy(source)
                    item[axis_a] = self.snap_preview_value(float(item.get(axis_a, 0) or 0) + da)
                    item[axis_b] = self.snap_preview_value(float(item.get(axis_b, 0) or 0) + db)
                    base_group_name = str(item.get("group_name", "Preset złożony") or "Preset złożony")
                    item["group_name"] = f"{base_group_name} — siatka R{row_no + 1}C{col_no + 1}"
                    item["locked"] = False
                    item["enabled"] = True
                    copied_group.append(item)
                self.project_core.presets.reidentify_copied_holes(copied_group)
                if copied_group and not str(copied_group[0].get("group_id", "") or ""):
                    fallback_group_id = self.make_compound_group_id("grp_grid")
                    for item in copied_group:
                        item["group_id"] = fallback_group_id
                last_group_id = str(copied_group[0].get("group_id", "") or "") if copied_group else ""
                for item in copied_group:
                    item = self.clamp_hole_position(item)
                    _hardware_holes(self).append(item)
                    created_records.append({"kind": "hole", "data": {"index": len(_hardware_holes(self)) - 1}})

        if not created_records:
            messagebox.showinfo("Brak nowych kopii", "Wybrane ustawienia nie tworzą żadnej nowej kopii.", parent=win)
            try:
                self.undo_stack.pop()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            return

        self.preview_multi_selection = [
            rec for rec in created_records
            if str(_hardware_holes(self)[rec["data"]["index"]].get("group_id", "")) == last_group_id
        ]
        self.preview_selected_element = self.preview_multi_selection[-1] if self.preview_multi_selection else None
        self.refresh_holes_tree()
        self.sync_preview_multi_selection_to_trees()
        self.draw_preview()
        self.update_selected_preview_toolbar()
        self.schedule_autosave()
        self.write_log(
            f"Preset złożony: utworzono siatkę {cols}×{rows}; nowych grup: {position_no}; "
            f"odstępy {axis_a.upper()}={step_a:g} mm, {axis_b.upper()}={step_b:g} mm."
        )
        result["ok"] = True
        win.destroy()

    buttons = ttk.Frame(frm)
    buttons.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(4, 0))
    buttons.columnconfigure(0, weight=1)
    buttons.columnconfigure(1, weight=1)
    ttk.Button(buttons, text="Utwórz siatkę", command=apply_grid).grid(row=0, column=0, sticky="ew", padx=(0, 4))
    ttk.Button(buttons, text="Anuluj", command=win.destroy).grid(row=0, column=1, sticky="ew", padx=(4, 0))
    frm.columnconfigure(1, weight=1)
    win.update_idletasks()
    try:
        x = self.winfo_rootx() + max((self.winfo_width() - win.winfo_width()) // 2, 0)
        y = self.winfo_rooty() + max((self.winfo_height() - win.winfo_height()) // 2, 0)
        win.geometry(f"+{x}+{y}")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    win.grab_set()
    win.wait_window()
    return "break" if event is not None else result["ok"]

def get_hole_group_id_for_index(self, index):
    """FIX253C: zwraca identyfikator grupy otworu lub pusty tekst."""
    if index is None:  # R9.12: brak zaznaczenia to normalny stan, nie wyjątek
        return ""
    try:
        idx = int(index)
        if 0 <= idx < len(self.holes):
            return str(self.holes[idx].get("group_id") or "")
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return ""

def is_hole_index_in_group(self, index, group_id):
    """FIX273H: zaznaczenie obejmuje grupę logiczną oraz grupę edycyjną podglądu."""
    try:
        idx = int(index)
        if self.is_preview_element_in_multi_selection("hole", index=idx):
            return True
        if not group_id:
            return False
        if 0 <= idx < len(self.holes):
            return str(self.holes[idx].get("group_id") or "") == str(group_id)
    except Exception:
        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return False

def capture_hole_group_originals(self, index):
    """FIX251Y: zapamiętuje stan całej grupy przed przeciąganiem."""
    try:
        if index is None or index < 0 or index >= len(self.holes):
            return []
        group_id = self.holes[index].get("group_id")
        if not group_id:
            return []
        return [(i, dict(self.holes[i])) for i in self.get_hole_group_indices(group_id)]
    except Exception:
        return []

def _clamp_compound_group_delta(self, group_originals, dx=0.0, dy=0.0, dz=0.0):
    """W1745A3: ogranicza deltę CAŁEJ grupy zamiast każdego elementu osobno.

    Starszy kod najpierw przesuwał wszystkie człony presetu, a potem wywoływał
    ``clamp_hole_position()`` osobno dla każdego z nich. Gdy grupa wyjechała np.
    dołem ściany LEFT, kilka szczelin dostawało Z=0 i po puszczeniu myszy ich
    wzajemny rozstaw był bezpowrotnie tracony. Tutaj wyznaczamy jedną wspólną
    deltę, którą może wykonać *każdy* człon grupy. Dzięki temu grupa zatrzymuje
    się na granicy jako sztywny układ i nigdy się nie składa.
    """
    requested = {"x": float(dx or 0.0), "y": float(dy or 0.0), "z": float(dz or 0.0)}
    allowed = dict(requested)

    for _gi, original_hole in group_originals or []:
        try:
            original_visible = dict(original_hole or {})
            # W1745B1: aktywny shape-fit może przesuwać środek szczeliny, gdy
            # przycina tylko jeden koniec. Deltę grupy zawsze liczymy od
            # NIEZDEFORMOWANEJ geometrii bazowej, inaczej snap widocznego
            # środka powoduje dryf presetu przy kolejnych klatkach drag.
            active_wrap = bool(original_visible.get("corner_wrap_active", False))
            if active_wrap:
                original = _corner_wrap_baseline_hole(original_visible)
            elif bool(original_visible.get("shape_fit_active", False)):
                original = _shape_fit_baseline_hole(original_visible)
            else:
                original = original_visible
            candidate = dict(original)
            for axis, delta in requested.items():
                if delta:
                    raw_value = float(original.get(axis, 0.0)) + delta
                    # W1745C1: delta aktywnego wrap jest już wyznaczona z
                    # zasnapowanego elementu prowadzącego. Ponowny snap KAŻDEGO
                    # członu osobno niszczył rozstaw po korekcie marginesu 0.5 mm.
                    candidate[axis] = round(raw_value, 3) if active_wrap else self.snap_preview_value(raw_value)
            # Aktywny wrap ma własną obwiednię bezpieczeństwa. Nie wolno tu
            # ponownie snapować każdego członu przez clamp_hole_position().
            clamped = candidate if active_wrap else self.clamp_hole_position(candidate)

            for axis, delta in requested.items():
                if not delta:
                    continue
                achieved = float(clamped.get(axis, candidate.get(axis, 0.0))) - float(original.get(axis, 0.0))
                # Dla ruchu dodatniego wybieramy najmniejszą osiągalną deltę,
                # dla ujemnego — największą (najbliższą zeru).
                if delta > 0:
                    allowed[axis] = min(float(allowed[axis]), achieved)
                else:
                    allowed[axis] = max(float(allowed[axis]), achieved)
        except Exception:
            continue

    # W1745C1: dla aktywnego owijania zwykły clamp Z=0..H jest za słaby,
    # a osi powierzchniowej nie ogranicza wcale. Sprawdzamy proponowaną pozycję
    # całej grupy w jednej ciągłej obwiedni bezpieczeństwa.
    wrapped = []
    for _gi, original_hole in group_originals or []:
        if not bool((original_hole or {}).get("corner_wrap_active", False)):
            continue
        base = _corner_wrap_baseline_hole(original_hole)
        proposed = dict(base)
        for axis in ("x", "y", "z"):
            proposed[axis] = float(base.get(axis, 0.0) or 0.0) + float(allowed.get(axis, 0.0) or 0.0)
        proposed["corner_wrap_source_wall"] = str(original_hole.get("corner_wrap_source_wall", original_hole.get("wall", "")) or "")
        proposed["corner_wrap_target_wall"] = str(original_hole.get("corner_wrap_target_wall", "") or "")
        wrapped.append((proposed, original_hole))
    if wrapped:
        try:
            case_w = max(float(self.get_entry_float("case_w", 0.0)), 0.0)
            case_l = max(float(self.get_entry_float("case_l", 0.0)), 0.0)
            case_h = max(float(self.get_entry_float("case_h", 0.0)), 0.0)
            corner_r = max(float(self.get_entry_float("corner_r", 0.0)), 0.0)
            target_wall = str(wrapped[0][1].get("corner_wrap_target_wall", "") or "")
            margin = max(float(wrapped[0][1].get("corner_wrap_margin", 0.8) or 0.0), 0.0)
            bridge_margin = max(float(wrapped[0][1].get("corner_wrap_bridge_margin", 0.0) or 0.0), 0.0)
            safety_ctx = _corner_wrap_safety_context(self, margin, bridge_margin=bridge_margin)
            safety = vertical_corner_wrap_group_safety_shift(
                [p for p, _meta in wrapped], target_wall=target_wall, case_w=case_w, case_l=case_l,
                case_h=case_h, corner_r=corner_r, margin=margin, **safety_ctx,
            )
            if safety.get("supported"):
                axis = str(safety.get("source_axis", "") or "")
                if axis in ("x", "y"):
                    allowed[axis] = float(allowed.get(axis, 0.0) or 0.0) + float(safety.get("axis_delta", 0.0) or 0.0)
                allowed["z"] = float(allowed.get("z", 0.0) or 0.0) + float(safety.get("z_delta", 0.0) or 0.0)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    # W1745C3C: po obwiedni BODY zatrzymaj wrap przed obcym otworem/wycięciem.
    try:
        allowed, conflict = _clamp_corner_wrap_delta_against_external_holes(self, group_originals, allowed)
        if conflict is not None:
            _note_corner_wrap_conflict(self, conflict, blocked=True)
        else:
            self._corner_wrap_last_conflict_report = None
            self._corner_wrap_last_conflict_signature = None
    except Exception as exc:
        try:
            self.log_exception("clamp_corner_wrap_external_conflict", exc)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    return allowed["x"], allowed["y"], allowed["z"]


@_hardware_hole_transaction("hardware_tabs:apply_group_delta_from_originals")
def apply_group_delta_from_originals(self, group_originals, dx=0.0, dy=0.0, dz=0.0):
    """Przesuwa sztywną grupę jedną wspólną, bezpieczną deltą.

    W1745A3: granice obudowy są liczone dla całej grupy, więc wyjazd poza
    ścianę nie może już zgnieść odstępów między członami presetu złożonego.
    """
    dx, dy, dz = _clamp_compound_group_delta(self, group_originals, dx, dy, dz)
    moved = 0
    for gi, original_hole in group_originals or []:
        try:
            if not (0 <= gi < len(_hardware_holes(self))):
                continue
            original_visible = dict(original_hole)
            active_fit = bool(original_visible.get("shape_fit_active", False))
            active_wrap = bool(original_visible.get("corner_wrap_active", False))
            if active_wrap:
                base = _corner_wrap_baseline_hole(original_visible)
            elif active_fit:
                base = _shape_fit_baseline_hole(original_visible)
            else:
                base = dict(original_visible)
            moved_hole = dict(original_visible)
            if active_wrap:
                # Rigid wrap: zachowaj dokładnie wspólną deltę. Delta z drag jest
                # już snapowana przez aktywny hitbox; strzałki również podają jeden
                # wspólny krok. Nie kwantyzujemy członków grupy niezależnie.
                moved_hole["x"] = round(float(base.get("x", 0)) + dx, 3)
                moved_hole["y"] = round(float(base.get("y", 0)) + dy, 3)
                moved_hole["z"] = round(float(base.get("z", 0)) + dz, 3)
            else:
                moved_hole["x"] = self.snap_preview_value(float(base.get("x", 0)) + dx)
                moved_hole["y"] = self.snap_preview_value(float(base.get("y", 0)) + dy)
                moved_hole["z"] = self.snap_preview_value(float(base.get("z", 0)) + dz)
            if active_fit:
                # Przed ponownym shape-fit wstawiamy stan bazowy. Dzięki temu
                # poprzednie przesunięcie środka po przycięciu nie sumuje się
                # z nową deltą ani nie jest kwantowane przez snap.
                moved_hole["w"] = float(base.get("w", moved_hole.get("w", 0.0)) or 0.0)
                moved_hole["radius"] = float(base.get("radius", moved_hole.get("radius", 0.0)) or 0.0)
                moved_hole["shape_fit_center_shift"] = 0.0
            if active_wrap:
                moved_hole = _shift_corner_wrap_rigid_frame(moved_hole, dx=dx, dy=dy, dz=dz)
                source_axis = str(original_visible.get("corner_wrap_source_axis", "") or "")
                if source_axis in ("x", "y"):
                    moved_hole["corner_wrap_logical_center"] = float(moved_hole.get(source_axis, base.get(source_axis, 0.0)) or 0.0)
                moved_hole["w"] = float(base.get("w", moved_hole.get("w", 0.0)) or 0.0)
                moved_hole["radius"] = float(base.get("radius", moved_hole.get("radius", 0.0)) or 0.0)
            # Dla wrap obwiednia C1 jest już mocniejsza niż zwykły clamp i
            # zachowuje wspólną deltę. Zwykły clamp snapowałby człony osobno.
            if not active_wrap:
                moved_hole = self.clamp_hole_position(moved_hole)
            _hardware_holes(self)[gi] = moved_hole
            moved += 1
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    moved_indices = [gi for gi, _original in (group_originals or [])]
    _reapply_active_shape_fit_for_indices(self, moved_indices)
    _reapply_active_corner_wrap_for_indices(self, moved_indices)
    return moved

@_hardware_hole_transaction("hardware_tabs:update_group_after_hole_field_edit")
def update_group_after_hole_field_edit(self, index, old_hole, new_hole):
    """Przesuwa resztę grupy o zmianę pozycji edytowanego elementu.

    W1745A3: dla edycji na tej samej ścianie używamy jednej wspólnej delty
    ograniczonej granicami całej grupy. Dzięki temu wpisanie pozycji przy
    krawędzi nie ściska pozostałych członów presetu. Zmiana samego typu,
    wymiaru czy promienia nadal dotyczy wyłącznie aktywnego elementu.
    """
    group_id = old_hole.get("group_id") if isinstance(old_hole, dict) else None
    if not group_id:
        return 0
    try:
        dx = float(new_hole.get("x", 0)) - float(old_hole.get("x", 0))
        dy = float(new_hole.get("y", 0)) - float(old_hole.get("y", 0))
        dz = float(new_hole.get("z", 0)) - float(old_hole.get("z", 0))
    except Exception:
        return 0

    group_indices = self.get_hole_group_indices(group_id)
    old_wall = str(old_hole.get("wall", "front") or "front").lower()
    new_wall = str(new_hole.get("wall", old_wall) or old_wall).lower()

    # Jeżeli element ma aktywny shape-fit i użytkownik świadomie zmienił W/R
    # w formularzu, traktujemy nową wartość jako nową geometrię bazową. Sama
    # edycja pozycji nie nadpisuje oryginalnego wymiaru.
    if bool(old_hole.get("shape_fit_active", False)):
        try:
            if abs(float(new_hole.get("w", 0.0)) - float(old_hole.get("w", 0.0))) > 1e-9:
                new_hole["shape_fit_original_w"] = float(new_hole.get("w", 0.0))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if abs(float(new_hole.get("radius", 0.0)) - float(old_hole.get("radius", 0.0))) > 1e-9:
                new_hole["shape_fit_original_radius"] = float(new_hole.get("radius", 0.0))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    if old_wall == new_wall:
        originals = []
        for gi in group_indices:
            if not (0 <= gi < len(_hardware_holes(self))):
                continue
            originals.append((gi, dict(old_hole) if gi == index else dict(_hardware_holes(self)[gi])))

        common_dx, common_dy, common_dz = _clamp_compound_group_delta(
            self, originals, dx, dy, dz
        )
        moved = 0
        for gi, original in originals:
            try:
                if gi == index:
                    # Zachowaj wszystkie właśnie edytowane parametry aktywnego
                    # członu; koryguj wyłącznie pozycję wspólną dla grupy.
                    item = dict(new_hole)
                else:
                    item = dict(original)
                active_wrap = bool(original.get("corner_wrap_active", False) or item.get("corner_wrap_active", False))
                if active_wrap:
                    item["x"] = round(float(original.get("x", 0)) + common_dx, 3)
                    item["y"] = round(float(original.get("y", 0)) + common_dy, 3)
                    item["z"] = round(float(original.get("z", 0)) + common_dz, 3)
                    item = _shift_corner_wrap_rigid_frame(item, dx=common_dx, dy=common_dy, dz=common_dz)
                    _hardware_holes(self)[gi] = item
                else:
                    item["x"] = self.snap_preview_value(float(original.get("x", 0)) + common_dx)
                    item["y"] = self.snap_preview_value(float(original.get("y", 0)) + common_dy)
                    item["z"] = self.snap_preview_value(float(original.get("z", 0)) + common_dz)
                    _hardware_holes(self)[gi] = self.clamp_hole_position(item)
                if gi != index:
                    moved += 1
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        _reapply_active_shape_fit_for_indices(self, group_indices)
        _reapply_active_corner_wrap_for_indices(self, group_indices)
        return moved

    # Zmiana ściany zachowuje dotychczasową logikę. Pełna transformacja
    # układów współrzędnych między ścianami będzie realizowana w W1745C.
    moved = 0
    for gi in group_indices:
        if gi == index or not (0 <= gi < len(_hardware_holes(self))):
            continue
        try:
            h = dict(_hardware_holes(self)[gi])
            h["wall"] = new_wall
            h["x"] = self.snap_preview_value(float(h.get("x", 0)) + dx)
            h["y"] = self.snap_preview_value(float(h.get("y", 0)) + dy)
            h["z"] = self.snap_preview_value(float(h.get("z", 0)) + dz)
            _hardware_holes(self)[gi] = self.clamp_hole_position(h)
            moved += 1
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    return moved
