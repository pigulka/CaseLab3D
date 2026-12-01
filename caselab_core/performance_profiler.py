"""Lekki profiler wykonania CaseLab 3D — FIX278W1732.

Zbiera wyłącznie czasy i liczniki. Nie zmienia kolejności operacji,
danych projektu ani geometrii.
"""
from __future__ import annotations

from caselab_core.io_port import application_io as io_fs
import json
import time
from collections import defaultdict, deque
from pathlib import Path

_MAX_SAMPLES = 120

def _state(app):
    state = getattr(app, "_performance_profile_state", None)
    if not isinstance(state, dict):
        state = {
            "started_at": time.time(),
            "samples": defaultdict(lambda: deque(maxlen=_MAX_SAMPLES)),
            "counters": defaultdict(int),
            "slow_events": deque(maxlen=80),
            "threshold_ms": 120.0,
        }
        app._performance_profile_state = state
    return state

def record_duration(app, name: str, started: float, *, detail: str = "", threshold_ms: float | None = None) -> float:
    elapsed_ms = max(0.0, (time.perf_counter() - started) * 1000.0)
    state = _state(app)
    state["samples"][str(name)].append(elapsed_ms)
    limit = float(state.get("threshold_ms", 120.0) if threshold_ms is None else threshold_ms)
    if elapsed_ms >= limit:
        state["slow_events"].appendleft({
            "at": time.strftime("%H:%M:%S"),
            "name": str(name),
            "ms": round(elapsed_ms, 2),
            "detail": str(detail or ""),
        })
    return elapsed_ms

def increment(app, name: str, value: int = 1) -> None:
    _state(app)["counters"][str(name)] += int(value)

def reset(app) -> None:
    app._performance_profile_state = None
    _state(app)

def snapshot(app) -> dict:
    state = _state(app)
    operations = []
    for name, values in state["samples"].items():
        vals = list(values)
        if not vals:
            continue
        operations.append({
            "name": name,
            "count": len(vals),
            "last_ms": round(vals[-1], 2),
            "avg_ms": round(sum(vals) / len(vals), 2),
            "max_ms": round(max(vals), 2),
        })
    operations.sort(key=lambda row: row["max_ms"], reverse=True)
    return {
        "started_at": state["started_at"],
        "uptime_s": round(time.time() - state["started_at"], 1),
        "threshold_ms": state["threshold_ms"],
        "operations": operations,
        "top3": operations[:3],
        "counters": dict(sorted(state["counters"].items())),
        "slow_events": list(state["slow_events"]),
    }

def _report_path(app) -> Path:
    try:
        root = Path(getattr(app, "APP_DIR", Path.cwd()))
    except Exception:
        root = Path.cwd()
    out = root / "output"
    io_fs.ensure_directory(out, parents=True, exist_ok=True)
    return out / "performance_profile_FIX278W1732.json"

def save_report(app) -> Path:
    path = _report_path(app)
    io_fs.save_text(path, json.dumps(snapshot(app), ensure_ascii=False, indent=2), encoding='utf-8')
    return path
