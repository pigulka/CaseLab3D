"""Kreator 2.0 — automatyczna kontrola mostu do głównego CaseLab.

A29 porównuje zaakceptowany plan Kreatora 2.0 z rekordami, które rzeczywiście
trafiły do modelu projektu. Moduł nie importuje Tkintera i może działać w
testach jednostkowych.

Kontrola obejmuje przede wszystkim presety biblioteczne (USB-C, Micro USB,
DB9, light-pipe oraz OLED/TFT wstawiane jako zwykły preset) i dedykowany zespół
OLED/TFT na LID. Błąd audytu nie zmienia geometrii — raportuje rozjazd zanim
użytkownik zacznie dalszą edycję projektu.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from copy import deepcopy
from typing import Any, Iterable, Mapping

from caselab_app.ui_state_manager import domain_symbol as _domain_symbol
PresetService = _domain_symbol("caselab_core.preset_service", "PresetService")
from .wizard2_layout import normalize_surface, project_to_local
from .wizard2_preset_library import preset_definition


EPS = 1e-5


@dataclass(frozen=True)
class PresetBridgeExpectation:
    feature_key: str
    index: int
    preset_name: str
    instance_id: str
    surface: str
    u: float
    v: float
    lightpipe_clearance_side: float | None = None


@dataclass(frozen=True)
class DisplayBridgeExpectation:
    preset_name: str
    params: Mapping[str, float]
    enabled: bool = True


@dataclass(frozen=True)
class BridgeIssue:
    code: str
    feature_key: str
    index: int
    message: str


@dataclass(frozen=True)
class BridgeReport:
    checked_instances: int
    checked_members: int
    checked_display: bool
    issues: tuple[BridgeIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues

    def summary(self) -> str:
        state = "OK" if self.ok else f"BŁĄD: {len(self.issues)}"
        display = ", LCD/TFT" if self.checked_display else ""
        return (
            f"Most Kreator 2.0: {state} — instancje {self.checked_instances}, "
            f"człony {self.checked_members}{display}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "checked_instances": self.checked_instances,
            "checked_members": self.checked_members,
            "checked_display": self.checked_display,
            "summary": self.summary(),
            "issues": [asdict(issue) for issue in self.issues],
        }


def make_preset_expectation(
    *,
    feature_key: str,
    index: int,
    preset_name: str,
    holes: Iterable[Mapping[str, Any]],
    surface: str,
    u: float,
    v: float,
    lightpipe_clearance_side: float | None = None,
) -> PresetBridgeExpectation:
    """Buduje oczekiwanie po utworzeniu instancji, używając tylko jej ID.

    Geometria oczekiwana nie jest kopiowana z ``holes``. Przy audycie zostanie
    odtworzona niezależnie z efektywnej definicji biblioteki.
    """
    rows = list(holes)
    instance_ids = {str(h.get("preset_instance_id", "") or "") for h in rows}
    instance_ids.discard("")
    if len(instance_ids) != 1:
        raise ValueError(f"Preset {preset_name}: brak jednoznacznego preset_instance_id")
    return PresetBridgeExpectation(
        feature_key=str(feature_key),
        index=int(index),
        preset_name=str(preset_name),
        instance_id=next(iter(instance_ids)),
        surface=normalize_surface(surface),
        u=float(u),
        v=float(v),
        lightpipe_clearance_side=(
            None if lightpipe_clearance_side is None
            else max(float(lightpipe_clearance_side), 0.0)
        ),
    )


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).replace(",", "."))
    except Exception:
        return float(default)


def _close(a: Any, b: Any, eps: float = EPS) -> bool:
    return abs(_num(a) - _num(b)) <= eps


def _expected_members(
    expectation: PresetBridgeExpectation,
    service: PresetService | None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    preset = preset_definition(expectation.preset_name, service=service)
    children = preset.get("children") if isinstance(preset.get("children"), list) else None
    if not children:
        return preset, [{
            "index": 0,
            "role": "main",
            "du": 0.0,
            "dv": 0.0,
            "w": _num(preset.get("w", 10.0), 10.0),
            "h": _num(preset.get("h", preset.get("w", 10.0)), 10.0),
            "radius": _num(preset.get("radius", 0.0)),
            "type": str(preset.get("type", "rect") or "rect"),
            "rotate": _num(preset.get("rotate", preset.get("rotation", 0.0))),
            "feature_mode": str(preset.get("feature_mode", "cut") or "cut"),
            "depth": _num(preset.get("depth", preset.get("feature_depth", 1.0)), 1.0),
        }]

    lightpipe_params = deepcopy(preset.get("lightpipe_params", {})) if str(preset.get("module_kind", "")) == "rounded_rect_lightpipe" else {}
    if lightpipe_params and expectation.lightpipe_clearance_side is not None:
        lightpipe_params["clearance"] = expectation.lightpipe_clearance_side

    out: list[dict[str, Any]] = []
    for index, raw in enumerate(children):
        if not isinstance(raw, Mapping):
            continue
        child = deepcopy(dict(raw))
        role = str(child.get("role", "") or "part")
        w = _num(child.get("w", 10.0), 10.0)
        h = _num(child.get("h", child.get("w", 10.0)), 10.0)
        radius = _num(child.get("radius", 0.0))
        if lightpipe_params and role == "lightpipe_opening":
            insert_w = _num(lightpipe_params.get("insert_w", w or 8.0), 8.0)
            insert_h = _num(lightpipe_params.get("insert_h", h or 3.0), 3.0)
            clearance = _num(lightpipe_params.get("clearance", 0.15), 0.15)
            corner_r = _num(lightpipe_params.get("corner_r", 1.0), 1.0)
            w = insert_w + 2.0 * clearance
            h = insert_h + 2.0 * clearance
            radius = min(corner_r + clearance, w / 2.0, h / 2.0)
        out.append({
            "index": index,
            "role": role,
            "du": _num(child.get("x", 0.0)),
            "dv": _num(child.get("y", 0.0)),
            "w": w,
            "h": h,
            "radius": radius,
            "type": str(child.get("type", "rect") or "rect"),
            "rotate": _num(child.get("rotate", child.get("rotation", 0.0))),
            "feature_mode": str(child.get("feature_mode", "cut") or "cut"),
            "depth": _num(child.get("depth", child.get("feature_depth", 1.0)), 1.0),
            "lightpipe_params": lightpipe_params,
        })
    return preset, out


def _issue(issues: list[BridgeIssue], expectation: PresetBridgeExpectation, code: str, message: str) -> None:
    issues.append(BridgeIssue(code, expectation.feature_key, expectation.index, message))


def _audit_preset(
    expectation: PresetBridgeExpectation,
    holes: list[Mapping[str, Any]],
    *,
    service: PresetService | None,
    issues: list[BridgeIssue],
) -> int:
    members = [h for h in holes if str(h.get("preset_instance_id", "") or "") == expectation.instance_id]
    preset, expected = _expected_members(expectation, service)
    source_id = PresetService.definition_id(expectation.preset_name, preset)

    if len(members) != len(expected):
        _issue(
            issues, expectation, "member_count",
            f"{expectation.preset_name}: oczekiwano {len(expected)} członów, w projekcie jest {len(members)}.",
        )

    by_index: dict[int, Mapping[str, Any]] = {}
    for member in members:
        try:
            idx = int(member.get("preset_member_index", -1))
        except Exception:
            idx = -1
        if idx in by_index:
            _issue(issues, expectation, "member_index_duplicate", f"{expectation.preset_name}: powtórzony preset_member_index={idx}.")
        by_index[idx] = member

    core_ids = [str(h.get("_core_id", "") or "") for h in members]
    if any(not cid for cid in core_ids) or len(set(core_ids)) != len(core_ids):
        _issue(issues, expectation, "core_id", f"{expectation.preset_name}: brakujące lub nieunikalne _core_id.")

    group_ids = {str(h.get("group_id", "") or "") for h in members}
    grouped = bool(preset.get("grouped", True)) and len(expected) > 1
    if grouped and (len(group_ids) != 1 or "" in group_ids):
        _issue(issues, expectation, "group_id", f"{expectation.preset_name}: preset złożony nie ma jednego wspólnego group_id.")

    for exp in expected:
        member = by_index.get(int(exp["index"]))
        if member is None:
            _issue(issues, expectation, "member_missing", f"{expectation.preset_name}: brak członu #{exp['index']} ({exp['role']}).")
            continue
        if str(member.get("preset_source_name", "") or "") != expectation.preset_name:
            _issue(issues, expectation, "source_name", f"{expectation.preset_name}: błędny preset_source_name w członie #{exp['index']}.")
        if str(member.get("preset_source_id", "") or "") != source_id:
            _issue(issues, expectation, "source_id", f"{expectation.preset_name}: preset_source_id nie odpowiada aktywnej definicji biblioteki.")
        if normalize_surface(member.get("wall", "")) != expectation.surface:
            _issue(issues, expectation, "surface", f"{expectation.preset_name}: człon #{exp['index']} trafił na {member.get('wall')}, oczekiwano {expectation.surface}.")

        actual_u, actual_v = project_to_local(
            expectation.surface,
            _num(member.get("x", 0.0)), _num(member.get("y", 0.0)), _num(member.get("z", 0.0)),
        )
        expected_u = expectation.u + _num(exp["du"])
        expected_v = expectation.v + _num(exp["dv"])
        if not _close(actual_u, expected_u) or not _close(actual_v, expected_v):
            _issue(
                issues, expectation, "position",
                f"{expectation.preset_name} #{exp['index']}: pozycja U/V={actual_u:.3f}/{actual_v:.3f}, "
                f"oczekiwano {expected_u:.3f}/{expected_v:.3f}.",
            )
        if not _close(member.get("w", 0.0), exp["w"]) or not _close(member.get("h", 0.0), exp["h"]):
            _issue(
                issues, expectation, "size",
                f"{expectation.preset_name} #{exp['index']}: wymiar {member.get('w')}×{member.get('h')}, "
                f"oczekiwano {exp['w']:.3f}×{exp['h']:.3f} mm.",
            )
        if str(member.get("type", "") or "") != str(exp["type"]):
            _issue(issues, expectation, "type", f"{expectation.preset_name} #{exp['index']}: typ geometrii nie odpowiada bibliotece.")
        if not _close(member.get("radius", 0.0), exp["radius"]):
            _issue(issues, expectation, "radius", f"{expectation.preset_name} #{exp['index']}: promień narożnika nie odpowiada bibliotece/profilowi.")
        if not _close(member.get("rotate", 0.0), exp.get("rotate", 0.0)):
            _issue(issues, expectation, "rotate", f"{expectation.preset_name} #{exp['index']}: obrót nie odpowiada bibliotece.")
        if str(member.get("feature_mode", "cut") or "cut") != str(exp.get("feature_mode", "cut")):
            _issue(issues, expectation, "feature_mode", f"{expectation.preset_name} #{exp['index']}: feature_mode nie odpowiada bibliotece.")
        if not _close(member.get("depth", member.get("feature_depth", 1.0)), exp.get("depth", 1.0)):
            _issue(issues, expectation, "depth", f"{expectation.preset_name} #{exp['index']}: głębokość nie odpowiada bibliotece.")
        role = str(member.get("group_role", "") or ("main" if len(expected) == 1 else "part"))
        if len(expected) > 1 and role != str(exp["role"]):
            _issue(issues, expectation, "role", f"{expectation.preset_name} #{exp['index']}: rola {role}, oczekiwano {exp['role']}.")
        if exp.get("lightpipe_params"):
            actual_lp = member.get("lightpipe_params") if isinstance(member.get("lightpipe_params"), Mapping) else {}
            for key in ("insert_w", "insert_h", "corner_r", "clearance"):
                if key in exp["lightpipe_params"] and not _close(actual_lp.get(key), exp["lightpipe_params"].get(key)):
                    _issue(issues, expectation, "lightpipe_params", f"{expectation.preset_name}: lightpipe_params.{key} nie odpowiada profilowi 2.0.")

    return len(members)


def _audit_display(
    expectation: DisplayBridgeExpectation,
    actual_params: Mapping[str, Any],
    *,
    enabled: bool,
    issues: list[BridgeIssue],
) -> None:
    if bool(enabled) != bool(expectation.enabled):
        issues.append(BridgeIssue("display_enabled", "oled", 0, "Zespół OLED/TFT LID ma niezgodny stan włączenia."))
    for key, expected_value in expectation.params.items():
        if key not in actual_params:
            issues.append(BridgeIssue("display_param_missing", "oled", 0, f"Brak parametru projektu {key}."))
            continue
        if not _close(actual_params.get(key), expected_value):
            issues.append(BridgeIssue(
                "display_param", "oled", 0,
                f"{key}={actual_params.get(key)}; Kreator oczekiwał {float(expected_value):.3f}.",
            ))


def audit_bridge(
    expectations: Iterable[PresetBridgeExpectation],
    holes: Iterable[Mapping[str, Any]],
    *,
    service: PresetService | None = None,
    display_expectation: DisplayBridgeExpectation | None = None,
    display_actual_params: Mapping[str, Any] | None = None,
    display_enabled: bool = False,
) -> BridgeReport:
    """Porównuje finalny model projektu z oczekiwaniami Kreatora 2.0."""
    exp_list = list(expectations)
    hole_list = list(holes)
    issues: list[BridgeIssue] = []
    checked_members = 0
    for expectation in exp_list:
        checked_members += _audit_preset(expectation, hole_list, service=service, issues=issues)
    if display_expectation is not None:
        _audit_display(
            display_expectation,
            display_actual_params or {},
            enabled=display_enabled,
            issues=issues,
        )
    return BridgeReport(
        checked_instances=len(exp_list),
        checked_members=checked_members,
        checked_display=display_expectation is not None,
        issues=tuple(issues),
    )
