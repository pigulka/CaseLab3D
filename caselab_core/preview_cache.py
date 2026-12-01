"""Fingerprint cache for CaseLab 3D canvas preview — W460."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from typing import Any, Callable, Iterable


_VOLATILE_KEYS = {
    "_repository_saved_utc", "_last_saved_project_hash", "_print_job_history",
    "_assembly_instruction_progress", "_project_release_history",
    "_project_release_branch_origin", "_project_design_variants",
    "active_project_design_variant_id", "current_project_path",
}


def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _normalize(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))
                if str(k) not in _VOLATILE_KEYS and not str(k).startswith("_ui_")}
    if isinstance(value, (list, tuple)):
        return [_normalize(v) for v in value]
    if isinstance(value, set):
        return sorted((_normalize(v) for v in value), key=repr)
    if isinstance(value, float):
        return round(value, 9)
    if value is None or isinstance(value, (str, int, bool)):
        return value
    try:
        return str(value)
    except Exception:
        return repr(value)


@dataclass(frozen=True)
class PreviewCacheDecision:
    render: bool
    fingerprint: str
    reason: str


class PreviewCache:
    """Skips Canvas rendering when visual input fingerprint is unchanged.

    It intentionally caches the render *decision*, not Tk canvas objects. This is
    safe across resize/rebuild operations and avoids retaining widget resources.
    """

    DEFAULT_FORCE_PREFIXES = (
        "selection", "ui.selection", "diagnostics_force", "forced", "immediate",
        "resize", "canvas", "zoom", "pan", "camera", "projection", "section",
        "visibility", "focus", "view", "view_drag", "tab.visual",
    )

    def __init__(self, snapshot_provider: Callable[[], Any] | None = None,
                 force_prefixes: Iterable[str] | None = None) -> None:
        self.snapshot_provider = snapshot_provider
        self.force_prefixes = tuple(force_prefixes or self.DEFAULT_FORCE_PREFIXES)
        self._current_fingerprint: str | None = None
        self._last_snapshot_error = ""
        self._reason_counts: Counter[str] = Counter()
        self.reset_stats(clear_fingerprint=True)

    def get_fingerprint(self, snapshot: Any = None) -> str:
        if snapshot is None:
            if self.snapshot_provider is None:
                raise RuntimeError("PreviewCache nie ma snapshot_provider")
            snapshot = self.snapshot_provider()
        normalized = _normalize(snapshot)
        payload = json.dumps(normalized, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _is_forced(self, reasons: Iterable[str], force: bool) -> bool:
        if force:
            return True
        for reason in reasons:
            low = str(reason or "").lower()
            if any(low.startswith(prefix) or prefix in low for prefix in self.force_prefixes):
                return True
        return False

    def decide(self, reasons: Iterable[str] = (), *, force: bool = False,
               snapshot: Any = None) -> PreviewCacheDecision:
        reasons = tuple(str(r or "unspecified") for r in reasons) or ("unspecified",)
        self._checks += 1
        for reason in reasons:
            self._reason_counts[reason] += 1
        try:
            fingerprint = self.get_fingerprint(snapshot)
            self._last_snapshot_error = ""
        except Exception as exc:
            self._errors += 1
            self._last_snapshot_error = f"{type(exc).__name__}: {exc}"
            return PreviewCacheDecision(True, "", "snapshot_error")

        forced = self._is_forced(reasons, force)
        if forced:
            self._forced += 1
            self._current_fingerprint = fingerprint
            return PreviewCacheDecision(True, fingerprint, "forced")
        if self._current_fingerprint == fingerprint:
            self._hits += 1
            self._skipped += 1
            return PreviewCacheDecision(False, fingerprint, "fingerprint_hit")
        self._misses += 1
        self._current_fingerprint = fingerprint
        return PreviewCacheDecision(True, fingerprint, "fingerprint_changed")

    def invalidate(self, reason: str = "manual") -> None:
        self._invalidations += 1
        self._reason_counts[f"invalidate:{reason}"] += 1
        self._current_fingerprint = None

    def mark_rendered(self, fingerprint: str | None = None) -> None:
        self._renders += 1
        if fingerprint:
            self._current_fingerprint = fingerprint

    def get_stats(self) -> dict[str, Any]:
        ratio = (self._hits / self._checks * 100.0) if self._checks else 0.0
        return {
            "checks": self._checks, "hits": self._hits, "misses": self._misses,
            "skipped": self._skipped, "forced": self._forced, "renders": self._renders,
            "invalidations": self._invalidations, "errors": self._errors,
            "hit_ratio": ratio, "fingerprint": self._current_fingerprint or "",
            "last_snapshot_error": self._last_snapshot_error,
            "reasons": self._reason_counts.most_common(30),
        }

    def reset_stats(self, *, clear_fingerprint: bool = False) -> None:
        self._checks = self._hits = self._misses = self._skipped = 0
        self._forced = self._renders = self._invalidations = self._errors = 0
        self._reason_counts = Counter()
        if clear_fingerprint:
            self._current_fingerprint = None
