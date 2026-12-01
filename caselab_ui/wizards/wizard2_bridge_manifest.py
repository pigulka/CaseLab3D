"""Kreator 2.0 — trwała migawka mostu do głównego CaseLab.

A30 zapisuje do projektu zweryfikowany stan elementów utworzonych przez
Kreator 2.0. Po ponownym otwarciu projektu można dzięki temu odróżnić zwykłe
nowe elementy użytkownika od zmian/utraty członów, które należały do mostu
Kreatora.

Migawka nie zależy od bieżącej biblioteki presetów. Jeżeli użytkownik później
zmieni definicję presetu w bibliotece, zapisany projekt nadal jest porównywany
z geometrią, którą Kreator faktycznie utworzył w chwili powstania projektu.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Iterable, Mapping


MANIFEST_SCHEMA = 2
SUPPORTED_MANIFEST_SCHEMAS = (1, 2)
_FLOAT_DIGITS = 6


@dataclass(frozen=True)
class PersistentBridgeIssue:
    code: str
    feature_key: str
    index: int
    message: str


@dataclass(frozen=True)
class PersistentBridgeReport:
    checked_instances: int
    checked_members: int
    checked_display: bool
    issues: tuple[PersistentBridgeIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues

    def summary(self) -> str:
        if self.ok:
            state = "OK"
        else:
            state = f"ZMIANY: {len(self.issues)}"
        display = ", LCD/TFT" if self.checked_display else ""
        return (
            f"Kreator 2.0 po wczytaniu: {state} — instancje {self.checked_instances}, "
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


def _number(value: Any) -> float:
    try:
        return round(float(str(value).replace(",", ".")), _FLOAT_DIGITS)
    except Exception:
        return 0.0


def _clean_value(value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return _number(value)
    if isinstance(value, Mapping):
        return {str(k): _clean_value(v) for k, v in sorted(value.items(), key=lambda row: str(row[0]))}
    if isinstance(value, (list, tuple)):
        return [_clean_value(v) for v in value]
    return str(value)


def _canonical_member(row: Mapping[str, Any]) -> dict[str, Any]:
    """Pola, których integralność ma znaczenie dla mostu Kreatora 2.0."""
    data: dict[str, Any] = {}
    for key in (
        "_core_id",
        "preset_source_id", "preset_source_name", "preset_instance_id",
        "preset_member_id", "preset_member_index",
        "group_id", "group_role",
        "wall", "panel_feature_side", "type", "feature_mode",
        "x", "y", "z", "w", "h", "radius", "rotate", "depth",
    ):
        if key in row:
            value = row.get(key)
            if key in {"x", "y", "z", "w", "h", "radius", "rotate", "depth"}:
                value = _number(value)
            elif key == "preset_member_index":
                try:
                    value = int(value)
                except Exception:
                    value = -1
            else:
                value = _clean_value(value)
            data[key] = value
    if isinstance(row.get("lightpipe_params"), Mapping):
        data["lightpipe_params"] = _clean_value(row.get("lightpipe_params"))
    return data


def _payload_digest(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _json_safe_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """Zwraca pełny rekord otworu w formie bezpiecznej dla JSON.

    Rekordy CaseLab są już serializowalne, ale fallback ``default=str`` chroni
    trwały manifest przed nietypową wartością dołożoną przez plugin.
    """
    try:
        return json.loads(json.dumps(dict(row), ensure_ascii=False, default=str))
    except Exception:
        return {str(k): _clean_value(v) for k, v in row.items()}


def build_bridge_manifest(
    expectations: Iterable[Any],
    holes: Iterable[Mapping[str, Any]],
    *,
    display_expectation: Any | None = None,
    display_actual_params: Mapping[str, Any] | None = None,
    display_enabled: bool = False,
) -> dict[str, Any]:
    """Buduje trwałą migawkę ze stanu, który przeszedł self-check A29."""
    hole_list = list(holes)
    instances: list[dict[str, Any]] = []
    for exp in expectations:
        instance_id = str(getattr(exp, "instance_id", "") or "")
        members = [
            _canonical_member(row)
            for row in hole_list
            if str(row.get("preset_instance_id", "") or "") == instance_id
        ]
        members.sort(key=lambda row: (int(row.get("preset_member_index", -1)), str(row.get("_core_id", ""))))
        restore_rows = [
            _json_safe_row(row)
            for row in hole_list
            if str(row.get("preset_instance_id", "") or "") == instance_id
        ]
        restore_rows.sort(key=lambda row: (int(row.get("preset_member_index", -1)), str(row.get("_core_id", ""))))
        instances.append({
            "feature_key": str(getattr(exp, "feature_key", "")),
            "index": int(getattr(exp, "index", 0)),
            "preset_name": str(getattr(exp, "preset_name", "")),
            "instance_id": instance_id,
            # A36: kotwica całej instancji. Dla compound pierwszy człon nie musi
            # leżeć w (0,0), więc reopen nie może odtwarzać środka z members[0].
            "surface": str(getattr(exp, "surface", "") or ""),
            "u": _number(getattr(exp, "u", 0.0)),
            "v": _number(getattr(exp, "v", 0.0)),
            "members": members,
            # A31/schema 2: pełny, JSON-bezpieczny rekord pozwala managerowi
            # odtworzyć także brakujący człon presetu, a nie tylko porównać pola.
            "restore_rows": restore_rows,
        })
    instances.sort(key=lambda row: (row["feature_key"], row["index"], row["instance_id"]))

    display = None
    if display_expectation is not None:
        expected_params = dict(getattr(display_expectation, "params", {}) or {})
        actual = display_actual_params or expected_params
        # Zapisujemy dokładnie te klucze, które należą do zespołu z Kreatora.
        display = {
            "preset_name": str(getattr(display_expectation, "preset_name", "")),
            "enabled": bool(display_enabled),
            "params": {key: _number(actual.get(key, value)) for key, value in sorted(expected_params.items())},
        }

    baseline = {
        "schema": MANIFEST_SCHEMA,
        "origin": "Kreator 2.0",
        "instances": instances,
        "display": display,
    }
    manifest = deepcopy(baseline)
    manifest["baseline_sha256"] = _payload_digest(baseline)
    return manifest


def display_param_keys(manifest: Mapping[str, Any] | None) -> tuple[str, ...]:
    if not isinstance(manifest, Mapping):
        return ()
    display = manifest.get("display")
    if not isinstance(display, Mapping):
        return ()
    params = display.get("params")
    if not isinstance(params, Mapping):
        return ()
    return tuple(str(key) for key in params.keys())


def _manifest_baseline(manifest: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "schema": manifest.get("schema"),
        "origin": manifest.get("origin"),
        "instances": deepcopy(manifest.get("instances", [])),
        "display": deepcopy(manifest.get("display")),
    }


def audit_bridge_manifest(
    manifest: Mapping[str, Any] | None,
    holes: Iterable[Mapping[str, Any]],
    *,
    display_actual_params: Mapping[str, Any] | None = None,
    display_enabled: bool = False,
) -> PersistentBridgeReport:
    """Porównuje wczytany projekt z migawką utworzoną przez Kreator 2.0."""
    if not isinstance(manifest, Mapping):
        return PersistentBridgeReport(0, 0, False, ())

    issues: list[PersistentBridgeIssue] = []
    instances = manifest.get("instances") if isinstance(manifest.get("instances"), list) else []
    hole_list = list(holes)

    try:
        schema = int(manifest.get("schema", 0))
    except Exception:
        schema = 0
    if schema not in SUPPORTED_MANIFEST_SCHEMAS:
        issues.append(PersistentBridgeIssue(
            "manifest_schema", "manifest", 0,
            f"Nieobsługiwana wersja manifestu mostu: {schema}; obsługiwane {SUPPORTED_MANIFEST_SCHEMAS}.",
        ))

    expected_digest = str(manifest.get("baseline_sha256", "") or "")
    actual_digest = _payload_digest(_manifest_baseline(manifest))
    if not expected_digest or expected_digest != actual_digest:
        issues.append(PersistentBridgeIssue(
            "manifest_digest", "manifest", 0,
            "Migawka mostu w pliku projektu została zmieniona lub jest niekompletna.",
        ))

    checked_members = 0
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
        checked_members += len(current_rows)

        if len(current_rows) != len(expected_rows):
            issues.append(PersistentBridgeIssue(
                "member_count", feature_key, index,
                f"{preset_name}: zapisano {len(expected_rows)} członów, po wczytaniu jest {len(current_rows)}.",
            ))

        def member_index(row: Mapping[str, Any]) -> int:
            try:
                return int(row.get("preset_member_index", -1))
            except Exception:
                return -1

        expected_indices = [member_index(row) for row in expected_rows if isinstance(row, Mapping)]
        current_indices = [member_index(row) for row in current_rows]
        duplicate_expected = sorted({idx for idx in expected_indices if expected_indices.count(idx) > 1})
        duplicate_current = sorted({idx for idx in current_indices if current_indices.count(idx) > 1})
        if duplicate_expected:
            issues.append(PersistentBridgeIssue(
                "manifest_member_index_duplicate", feature_key, index,
                f"{preset_name}: manifest zawiera zduplikowane indeksy członów {duplicate_expected}.",
            ))
        if duplicate_current:
            issues.append(PersistentBridgeIssue(
                "member_index_duplicate", feature_key, index,
                f"{preset_name}: projekt zawiera zduplikowane indeksy członów {duplicate_current}.",
            ))

        expected_by_index = {member_index(row): row for row in expected_rows if isinstance(row, Mapping)}
        current_by_index = {member_index(row): _canonical_member(row) for row in current_rows}
        for member_idx, expected in expected_by_index.items():
            actual = current_by_index.get(member_idx)
            if actual is None:
                issues.append(PersistentBridgeIssue(
                    "member_missing", feature_key, index,
                    f"{preset_name}: brak członu #{member_idx} po wczytaniu projektu.",
                ))
                continue
            # Porównujemy pole po polu, aby raport wskazywał konkretną zmianę.
            # Kompatybilność A30-A35: starszy baseline nie znał np. rotate/depth.
            # Dodatkowe pola aktualnego rekordu nie są zmianą; nowe manifesty A36
            # zapisują je w `expected` i wtedy są normalnie kontrolowane.
            all_keys = sorted(expected.keys())
            for key in all_keys:
                if _clean_value(expected.get(key)) != _clean_value(actual.get(key)):
                    issues.append(PersistentBridgeIssue(
                        "member_changed", feature_key, index,
                        f"{preset_name} #{member_idx}: zmieniono {key}: "
                        f"{expected.get(key)!r} → {actual.get(key)!r}.",
                    ))

    display = manifest.get("display")
    checked_display = isinstance(display, Mapping)
    if checked_display:
        expected_enabled = bool(display.get("enabled", False))
        if bool(display_enabled) != expected_enabled:
            issues.append(PersistentBridgeIssue(
                "display_enabled", "oled", 0,
                f"Zespół LCD/TFT: enabled={bool(display_enabled)}, w migawce było {expected_enabled}.",
            ))
        expected_params = display.get("params") if isinstance(display.get("params"), Mapping) else {}
        actual_params = display_actual_params or {}
        for key, value in expected_params.items():
            if key not in actual_params:
                issues.append(PersistentBridgeIssue(
                    "display_param_missing", "oled", 0,
                    f"Zespół LCD/TFT: brak parametru {key}.",
                ))
                continue
            if _number(actual_params.get(key)) != _number(value):
                issues.append(PersistentBridgeIssue(
                    "display_changed", "oled", 0,
                    f"Zespół LCD/TFT: {key}={_number(actual_params.get(key))}; "
                    f"w migawce {_number(value)}.",
                ))

    return PersistentBridgeReport(
        checked_instances=len(instances),
        checked_members=checked_members,
        checked_display=checked_display,
        issues=tuple(issues),
    )
