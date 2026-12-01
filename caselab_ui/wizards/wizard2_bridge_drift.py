"""Kreator 2.0 — szczegółowy drift i operacje naprawcze mostu.

A31 rozwija trwały manifest A30 w narzędzie robocze. Moduł jest celowo wolny
od Tkintera: wylicza różnice, odtwarza wybrany człon / cały most i pozwala
zaakceptować bieżący stan jako nową bazę manifestu.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from .wizard2_layout import project_to_local

from .wizard2_bridge_manifest import (
    MANIFEST_SCHEMA,
    _canonical_member,
    _clean_value,
    _json_safe_row,
    _manifest_baseline,
    _number,
    _payload_digest,
)


@dataclass(frozen=True)
class DriftItem:
    kind: str                 # member_changed/member_missing/member_extra/display/global
    feature_key: str
    index: int
    preset_name: str
    instance_id: str
    member_index: int | None
    field: str
    baseline: Any
    current: Any
    message: str

    @property
    def target_key(self) -> tuple[str, int, str, int | None]:
        return (self.feature_key, self.index, self.instance_id, self.member_index)


def _member_index(row: Mapping[str, Any]) -> int:
    try:
        return int(row.get("preset_member_index", -1))
    except Exception:
        return -1


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, (dict, list, tuple)):
        return str(value)
    return str(value)


def collect_bridge_drift(
    manifest: Mapping[str, Any] | None,
    holes: Iterable[Mapping[str, Any]],
    *,
    display_actual_params: Mapping[str, Any] | None = None,
    display_enabled: bool = False,
) -> tuple[DriftItem, ...]:
    """Zwraca szczegółowe różnice względem manifestu, pole po polu."""
    if not isinstance(manifest, Mapping):
        return ()
    out: list[DriftItem] = []
    hole_list = list(holes)

    expected_digest = str(manifest.get("baseline_sha256", "") or "")
    actual_digest = _payload_digest(_manifest_baseline(manifest))
    if not expected_digest or expected_digest != actual_digest:
        out.append(DriftItem(
            "global", "manifest", 0, "Manifest", "", None, "baseline_sha256",
            expected_digest, actual_digest,
            "Manifest został zmieniony lub jest niekompletny; operacje przywracania wymagają ostrożności.",
        ))

    instances = manifest.get("instances") if isinstance(manifest.get("instances"), list) else []
    for raw_inst in instances:
        if not isinstance(raw_inst, Mapping):
            continue
        feature_key = str(raw_inst.get("feature_key", "") or "")
        try:
            index = int(raw_inst.get("index", 0))
        except Exception:
            index = 0
        preset_name = str(raw_inst.get("preset_name", "") or "")
        instance_id = str(raw_inst.get("instance_id", "") or "")
        expected_rows = raw_inst.get("members") if isinstance(raw_inst.get("members"), list) else []
        current_rows = [row for row in hole_list if str(row.get("preset_instance_id", "") or "") == instance_id]
        expected_indices = [_member_index(r) for r in expected_rows if isinstance(r, Mapping)]
        current_indices = [_member_index(r) for r in current_rows]
        for duplicate_idx in sorted({idx for idx in current_indices if current_indices.count(idx) > 1}):
            out.append(DriftItem(
                "member_duplicate", feature_key, index, preset_name, instance_id, duplicate_idx,
                "preset_member_index", "unikalny", f"duplikat #{duplicate_idx}",
                f"{preset_name}: zduplikowany indeks członu #{duplicate_idx}; grupa nie ma jednoznacznej tożsamości.",
            ))
        if len(set(expected_indices)) != len(expected_indices):
            out.append(DriftItem(
                "global", feature_key, index, preset_name, instance_id, None,
                "preset_member_index", "unikalny manifest", "duplikat w manifeście",
                f"{preset_name}: sam manifest zawiera zduplikowany indeks członu; baseline wymaga odbudowy.",
            ))
        expected_by_index = {_member_index(r): r for r in expected_rows if isinstance(r, Mapping)}
        current_by_index = {_member_index(r): _canonical_member(r) for r in current_rows}

        for member_idx in sorted(set(expected_by_index) | set(current_by_index)):
            expected = expected_by_index.get(member_idx)
            actual = current_by_index.get(member_idx)
            if expected is None and actual is not None:
                out.append(DriftItem(
                    "member_extra", feature_key, index, preset_name, instance_id, member_idx,
                    "(dodatkowy człon)", None, actual,
                    f"{preset_name} #{member_idx}: w projekcie jest dodatkowy człon spoza migawki Kreatora.",
                ))
                continue
            if expected is not None and actual is None:
                out.append(DriftItem(
                    "member_missing", feature_key, index, preset_name, instance_id, member_idx,
                    "(brak członu)", expected, None,
                    f"{preset_name} #{member_idx}: człon zapisany przez Kreator został usunięty.",
                ))
                continue
            if expected is None or actual is None:
                continue
            for field in sorted(expected.keys()):
                before = _clean_value(expected.get(field))
                now = _clean_value(actual.get(field))
                if before == now:
                    continue
                out.append(DriftItem(
                    "member_changed", feature_key, index, preset_name, instance_id, member_idx,
                    field, expected.get(field), actual.get(field),
                    f"{preset_name} #{member_idx}: {field}: {_fmt(expected.get(field))} → {_fmt(actual.get(field))}.",
                ))

    display = manifest.get("display")
    if isinstance(display, Mapping):
        preset_name = str(display.get("preset_name", "") or "OLED/TFT")
        expected_enabled = bool(display.get("enabled", False))
        if bool(display_enabled) != expected_enabled:
            out.append(DriftItem(
                "display", "oled", 0, preset_name, "display", None, "enabled",
                expected_enabled, bool(display_enabled),
                f"{preset_name}: enabled: {expected_enabled} → {bool(display_enabled)}.",
            ))
        expected_params = display.get("params") if isinstance(display.get("params"), Mapping) else {}
        actual_params = display_actual_params or {}
        for field, before in expected_params.items():
            if field not in actual_params:
                out.append(DriftItem(
                    "display", "oled", 0, preset_name, "display", None, str(field),
                    before, None, f"{preset_name}: brak parametru {field}.",
                ))
                continue
            now = _number(actual_params.get(field))
            if _number(before) != now:
                out.append(DriftItem(
                    "display", "oled", 0, preset_name, "display", None, str(field),
                    _number(before), now,
                    f"{preset_name}: {field}: {_fmt(_number(before))} → {_fmt(now)}.",
                ))
    return tuple(out)



_DISPLAY_POSITION_KEYS = {
    "lid_display_x", "lid_display_y",
    "lid_display_frame_x", "lid_display_frame_y",
    "lid_display_posts_x", "lid_display_posts_y",
    "lid_display_bezel_x", "lid_display_bezel_y",
}

def reopen_acceptance_issues(
    manifest: Mapping[str, Any] | None,
    holes: Iterable[Mapping[str, Any]],
    *,
    display_actual_params: Mapping[str, Any] | None = None,
    display_enabled: bool = False,
) -> tuple[str, ...]:
    """Sprawdza, czy bieżący drift da się odtworzyć 1:1 po `Edytuj 2.0`.

    A31 pozwalał zaakceptować dowolną zmianę członu. Od A32 Kreator potrafi
    jednak ponownie generować presety z biblioteki, więc zmiana struktury,
    rozmiaru, typu albo pojedynczego członu compound nie jest reprezentowalna
    przez formularz. A34 blokuje takie rebazowanie zamiast tworzyć baseline,
    który później zostałby po cichu utracony. Bezpieczne są sztywne translacje
    całej instancji oraz spójna translacja / przełączenie zespołu LCD/TFT.
    """
    if not isinstance(manifest, Mapping):
        return ()
    issues: list[str] = []
    hole_list = list(holes)
    instances = manifest.get("instances") if isinstance(manifest.get("instances"), list) else []

    for inst in instances:
        if not isinstance(inst, Mapping):
            continue
        name = str(inst.get("preset_name", "") or inst.get("feature_key", "") or "Preset")
        iid = str(inst.get("instance_id", "") or "")
        expected_rows = [r for r in (inst.get("members") or []) if isinstance(r, Mapping)]
        current_rows = [r for r in hole_list if str(r.get("preset_instance_id", "") or "") == iid]

        def index_map(rows, *, canonical=False):
            out = {}
            duplicates = set()
            for row in rows:
                idx = _member_index(row)
                if idx in out:
                    duplicates.add(idx)
                out[idx] = _canonical_member(row) if canonical else row
            return out, duplicates

        exp_by, exp_dup = index_map(expected_rows)
        cur_by, cur_dup = index_map(current_rows, canonical=True)
        if exp_dup or cur_dup or set(exp_by) != set(cur_by) or len(expected_rows) != len(current_rows):
            issues.append(f"{name}: zmieniono skład członów presetu; tę zmianę wykonaj przez Edytuj w Kreatorze 2.0 albo przywróć preset.")
            continue

        translations: list[tuple[float, float, float]] = []
        unsafe_fields: set[str] = set()
        for idx in sorted(exp_by):
            expected = exp_by[idx]
            current = cur_by[idx]
            exp_clean = _canonical_member(expected)
            for field in sorted(exp_clean.keys()):
                if field in {"x", "y", "z"}:
                    continue
                if _clean_value(exp_clean.get(field)) != _clean_value(current.get(field)):
                    unsafe_fields.add(field)
            translations.append(tuple(
                round(_number(current.get(axis)) - _number(exp_clean.get(axis)), 6)
                for axis in ("x", "y", "z")
            ))
        if unsafe_fields:
            fields = ", ".join(sorted(unsafe_fields))
            issues.append(f"{name}: zmieniono pola spoza pozycji ({fields}); Kreator 2.0 odtworzyłby je ponownie z biblioteki.")
            continue
        if translations and any(delta != translations[0] for delta in translations[1:]):
            issues.append(f"{name}: człony compound nie zostały przesunięte jako jedna sztywna grupa.")

    display = manifest.get("display")
    if isinstance(display, Mapping):
        expected_params = display.get("params") if isinstance(display.get("params"), Mapping) else {}
        actual = display_actual_params or {}
        non_position_changes: list[str] = []
        dx: list[float] = []
        dy: list[float] = []
        for key, before in expected_params.items():
            if key not in actual:
                non_position_changes.append(str(key))
                continue
            if key in _DISPLAY_POSITION_KEYS:
                delta = round(_number(actual.get(key)) - _number(before), 6)
                (dx if key.endswith("_x") else dy).append(delta)
            elif _number(actual.get(key)) != _number(before):
                non_position_changes.append(str(key))
        if non_position_changes:
            issues.append(
                "LCD/TFT: zmieniono parametry geometrii zespołu (" + ", ".join(sorted(non_position_changes)) + "); "
                "zmień je w Kreatorze 2.0 albo przywróć z manifestu."
            )
        if dx and any(v != dx[0] for v in dx[1:]):
            issues.append("LCD/TFT: części zespołu mają różne przesunięcia X; nie jest to sztywna translacja.")
        if dy and any(v != dy[0] for v in dy[1:]):
            issues.append("LCD/TFT: części zespołu mają różne przesunięcia Y; nie jest to sztywna translacja.")
        # Samo enabled jest reprezentowalne przez pole OLED/TFT w formularzu.
        _ = bool(display_enabled)

    return tuple(dict.fromkeys(issues))

def _restore_row_for_member(instance: Mapping[str, Any], member_index: int) -> dict[str, Any] | None:
    rows = instance.get("restore_rows") if isinstance(instance.get("restore_rows"), list) else []
    for row in rows:
        if isinstance(row, Mapping) and _member_index(row) == member_index:
            return deepcopy(dict(row))
    members = instance.get("members") if isinstance(instance.get("members"), list) else []
    for row in members:
        if isinstance(row, Mapping) and _member_index(row) == member_index:
            # Manifest schema 1 (A30): nie ma pełnego rekordu. Minimalny rekord
            # nadal wystarcza do odtworzenia geometrii/identyfikatorów mostu.
            restored = deepcopy(dict(row))
            restored.setdefault("name", str(instance.get("preset_name", "Preset")))
            restored.setdefault("feature_mode", "cut")
            restored.setdefault("feature_depth", 0.0)
            restored.setdefault("locked", False)
            restored.setdefault("hidden", False)
            return restored
    return None


def restore_bridge_member(
    manifest: Mapping[str, Any], holes: Iterable[Mapping[str, Any]],
    *, feature_key: str, index: int, instance_id: str, member_index: int,
) -> list[dict[str, Any]]:
    """Odtwarza jeden człon presetu. Inne rekordy pozostają nietknięte."""
    result = [deepcopy(dict(row)) for row in holes]
    instances = manifest.get("instances") if isinstance(manifest.get("instances"), list) else []
    target = next((r for r in instances if isinstance(r, Mapping)
                   and str(r.get("feature_key", "")) == str(feature_key)
                   and int(r.get("index", 0)) == int(index)
                   and str(r.get("instance_id", "")) == str(instance_id)), None)
    if target is None:
        return result
    baseline_row = _restore_row_for_member(target, int(member_index))
    matching = [i for i, row in enumerate(result)
                if str(row.get("preset_instance_id", "") or "") == str(instance_id)
                and _member_index(row) == int(member_index)]
    if baseline_row is None:
        # Dodatkowy człon nieobecny w bazie: przywrócenie oznacza usunięcie go.
        for i in reversed(matching):
            result.pop(i)
        return result
    if matching:
        # Zachowaj ewentualne pola pluginu, ale wszystkie pola z migawki wróć 1:1.
        first = matching[0]
        merged = deepcopy(result[first])
        merged.update(deepcopy(baseline_row))
        result[first] = merged
        for i in reversed(matching[1:]):
            result.pop(i)
    else:
        result.append(deepcopy(baseline_row))
    return result


def restore_all_bridge_members(manifest: Mapping[str, Any], holes: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    result = [deepcopy(dict(row)) for row in holes]
    instances = manifest.get("instances") if isinstance(manifest.get("instances"), list) else []
    for inst in instances:
        if not isinstance(inst, Mapping):
            continue
        feature_key = str(inst.get("feature_key", "") or "")
        try:
            index = int(inst.get("index", 0))
        except Exception:
            index = 0
        instance_id = str(inst.get("instance_id", "") or "")
        members = inst.get("members") if isinstance(inst.get("members"), list) else []
        expected_indices = {_member_index(r) for r in members if isinstance(r, Mapping)}
        # Usuń dodatkowe człony tej instancji.
        result = [r for r in result if not (
            str(r.get("preset_instance_id", "") or "") == instance_id
            and _member_index(r) not in expected_indices
        )]
        for member_idx in sorted(expected_indices):
            result = restore_bridge_member(
                manifest, result, feature_key=feature_key, index=index,
                instance_id=instance_id, member_index=member_idx,
            )
    return result


def display_restore_values(manifest: Mapping[str, Any]) -> tuple[dict[str, Any], bool] | None:
    display = manifest.get("display")
    if not isinstance(display, Mapping):
        return None
    params = display.get("params") if isinstance(display.get("params"), Mapping) else {}
    return ({str(k): deepcopy(v) for k, v in params.items()}, bool(display.get("enabled", False)))


def accept_current_bridge_state(
    manifest: Mapping[str, Any], holes: Iterable[Mapping[str, Any]],
    *, display_actual_params: Mapping[str, Any] | None = None,
    display_enabled: bool = False,
) -> dict[str, Any]:
    """Uznaje aktualny model za nową bazę, zachowując zakres śledzenia manifestu."""
    updated = deepcopy(dict(manifest))
    updated["schema"] = MANIFEST_SCHEMA
    hole_list = list(holes)
    instances = updated.get("instances") if isinstance(updated.get("instances"), list) else []
    for inst in instances:
        if not isinstance(inst, dict):
            continue
        instance_id = str(inst.get("instance_id", "") or "")
        old_members = [r for r in (inst.get("members") or []) if isinstance(r, Mapping)]
        rows = [r for r in hole_list if str(r.get("preset_instance_id", "") or "") == instance_id]
        rows.sort(key=lambda r: (_member_index(r), str(r.get("_core_id", ""))))

        # A36: po bezpiecznym „Zaakceptuj obecny stan” kotwica U/V musi
        # przesunąć się razem z całą sztywną instancją. Używamy tego samego
        # członu przed/po, dzięki czemu lokalny offset dziecka się skraca.
        if "u" in inst and "v" in inst and old_members and rows:
            old_by = {_member_index(r): r for r in old_members}
            cur_by = {_member_index(r): r for r in rows}
            common = sorted(set(old_by) & set(cur_by))
            if common:
                idx0 = common[0]
                old_row, cur_row = old_by[idx0], cur_by[idx0]
                old_wall = str(old_row.get("wall", inst.get("surface", "")) or "")
                cur_wall = str(cur_row.get("wall", old_wall) or old_wall)
                if old_wall == cur_wall:
                    try:
                        old_u, old_v = project_to_local(old_wall, _number(old_row.get("x")), _number(old_row.get("y")), _number(old_row.get("z")))
                        cur_u, cur_v = project_to_local(cur_wall, _number(cur_row.get("x")), _number(cur_row.get("y")), _number(cur_row.get("z")))
                        inst["surface"] = cur_wall
                        inst["u"] = _number(_number(inst.get("u")) + (cur_u - old_u))
                        inst["v"] = _number(_number(inst.get("v")) + (cur_v - old_v))
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        inst["members"] = [_canonical_member(r) for r in rows]
        inst["restore_rows"] = [_json_safe_row(r) for r in rows]

    display = updated.get("display")
    if isinstance(display, dict):
        display["enabled"] = bool(display_enabled)
        params = display.get("params") if isinstance(display.get("params"), Mapping) else {}
        actual = display_actual_params or {}
        display["params"] = {
            str(k): _number(actual.get(k, v)) for k, v in params.items()
        }

    updated["baseline_sha256"] = _payload_digest(_manifest_baseline(updated))
    return updated
