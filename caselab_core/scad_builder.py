from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping
import copy
import hashlib
import json
import time


@dataclass(frozen=True)
class ScadBuildContext:
    params: dict[str, Any]
    mode: str
    builder_name: str
    shape: str
    construction_mode: str
    project_fingerprint: str


@dataclass(frozen=True)
class ScadBuildProduct:
    code: str
    builder_name: str
    mode: str
    stages: tuple[str, ...]
    duration_ms: float
    project_fingerprint: str
    code_sha256: str


class ScadBuilder:
    """Etapowy builder SCAD bez zależności od Tkintera.

    W fazie W440 sprawdzony generator monolityczny pozostaje adapterem geometrii.
    Builder przejmuje normalizację, wybór strategii, kolejność etapów, diagnostykę
    i format wyniku. Następne fazy mogą przenosić kolejne sekcje z adaptera do
    metod add_* bez zmiany kontraktu ScadService.
    """

    builder_name = "base"

    def __init__(self, params: Mapping[str, Any], mode: str, legacy_generator: Callable[[dict[str, Any], str], str]):
        if not callable(legacy_generator):
            raise TypeError("legacy_generator musi być funkcją wywoływalną")
        if not isinstance(params, Mapping):
            raise TypeError("params musi być mapowaniem")
        self.params = copy.deepcopy(dict(params))
        self.mode = str(mode or "assembly").strip() or "assembly"
        self.legacy_generator = legacy_generator
        self.parts: list[str] = []
        self.stages: list[str] = []
        self._geometry_code: str | None = None

    def _mark(self, stage: str) -> None:
        self.stages.append(stage)

    def normalize_params(self) -> "ScadBuilder":
        self.params.setdefault("case_shape", "prostokątna")
        self.params.setdefault("shell_construction_mode", "klasyczna BODY + LID")
        self._mark("normalize_params")
        return self

    def add_header(self) -> "ScadBuilder":
        # Nagłówek pozostaje częścią wyniku adaptera, aby zachować zgodność bajtową.
        self._mark("add_header")
        return self

    def add_parameters(self) -> "ScadBuilder":
        self._mark("add_parameters")
        return self

    def add_body(self) -> "ScadBuilder":
        self._mark("add_body")
        return self

    def add_lid(self) -> "ScadBuilder":
        self._mark("add_lid")
        return self

    def add_panels(self) -> "ScadBuilder":
        self._mark("add_panels")
        return self

    def add_holes(self) -> "ScadBuilder":
        self._mark("add_holes")
        return self

    def add_texts(self) -> "ScadBuilder":
        self._mark("add_texts")
        return self

    def add_accessories(self) -> "ScadBuilder":
        self._mark("add_accessories")
        return self

    def add_export_dispatch(self) -> "ScadBuilder":
        self._mark("add_export_dispatch")
        return self

    def add_geometry(self) -> "ScadBuilder":
        # Jedyny adapter do starego generatora w W440. Wywoływany dokładnie raz.
        self._geometry_code = self.legacy_generator(copy.deepcopy(self.params), self.mode)
        if not isinstance(self._geometry_code, str) or not self._geometry_code.strip():
            raise ValueError(f"Generator geometrii zwrócił pusty SCAD dla trybu {self.mode!r}.")
        self.parts.append(self._geometry_code)
        self._mark("legacy_geometry_adapter")
        return self

    def build(self) -> ScadBuildProduct:
        started = time.perf_counter()
        self.normalize_params()
        self.add_header()
        self.add_parameters()
        self.add_body()
        self.add_lid()
        self.add_panels()
        self.add_holes()
        self.add_texts()
        self.add_accessories()
        self.add_export_dispatch()
        self.add_geometry()
        code = "".join(self.parts)
        duration = (time.perf_counter() - started) * 1000.0
        raw = json.dumps(self.params, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
        return ScadBuildProduct(
            code=code,
            builder_name=self.builder_name,
            mode=self.mode,
            stages=tuple(self.stages),
            duration_ms=duration,
            project_fingerprint=hashlib.sha256(raw).hexdigest(),
            code_sha256=hashlib.sha256(code.encode("utf-8")).hexdigest(),
        )


class RectangularScadBuilder(ScadBuilder):
    builder_name = "rectangular"


class RoundScadBuilder(ScadBuilder):
    builder_name = "round"


class TwoHalvesScadBuilder(ScadBuilder):
    builder_name = "two_halves"


class ScadBuilderFactory:
    ROUND_NAMES = {"okrągła", "okragla", "round", "circle"}

    @classmethod
    def create(cls, params: Mapping[str, Any], mode: str, legacy_generator: Callable[[dict[str, Any], str], str]) -> ScadBuilder:
        shape = str(params.get("case_shape", "prostokątna")).strip().lower()
        construction = str(params.get("shell_construction_mode", "")).strip().lower()
        if shape in cls.ROUND_NAMES:
            return RoundScadBuilder(params, mode, legacy_generator)
        if "2 połówki" in construction or "2 polowki" in construction:
            return TwoHalvesScadBuilder(params, mode, legacy_generator)
        return RectangularScadBuilder(params, mode, legacy_generator)
