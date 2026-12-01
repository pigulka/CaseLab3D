from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping
import hashlib
import json
import re


@dataclass(frozen=True)
class ScadRegressionCase:
    name: str
    project_file: str
    export_mode: str
    expected_sha256: str


@dataclass(frozen=True)
class ScadRegressionResult:
    name: str
    export_mode: str
    expected_sha256: str
    actual_sha256: str
    matched: bool
    code_length: int


def normalize_scad(code: str) -> str:
    """Normalizuje wyłącznie techniczne różnice tekstu, nie geometrię."""
    text = str(code).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    return text.strip() + "\n"


def scad_sha256(code: str) -> str:
    return hashlib.sha256(normalize_scad(code).encode("utf-8")).hexdigest()


def load_cases(path: str | Path) -> tuple[ScadRegressionCase, ...]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    return tuple(ScadRegressionCase(**item) for item in manifest.get("cases", []))


def run_scad_regression(
    root: str | Path,
    cases: tuple[ScadRegressionCase, ...],
    generator: Callable[[dict[str, Any], str], str],
) -> tuple[ScadRegressionResult, ...]:
    base = Path(root)
    results: list[ScadRegressionResult] = []
    for case in cases:
        params = json.loads((base / case.project_file).read_text(encoding="utf-8"))
        code = generator(params, case.export_mode)
        actual = scad_sha256(code)
        results.append(ScadRegressionResult(
            name=case.name,
            export_mode=case.export_mode,
            expected_sha256=case.expected_sha256,
            actual_sha256=actual,
            matched=(actual == case.expected_sha256),
            code_length=len(code),
        ))
    return tuple(results)


def assert_scad_regression(results: tuple[ScadRegressionResult, ...]) -> None:
    failed = [r for r in results if not r.matched]
    if failed:
        details = ", ".join(f"{r.name}: {r.expected_sha256[:12]} != {r.actual_sha256[:12]}" for r in failed)
        raise AssertionError(f"Regresja generatora SCAD: {details}")
