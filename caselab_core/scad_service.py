from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
import copy
import hashlib
import json
import time

from .scad_builder import ScadBuilderFactory, ScadBuildProduct
from .export_port import ExportFileSystemPort


@dataclass(frozen=True)
class ScadProjectSnapshot:
    """Niezależna od UI migawka danych wejściowych generatora SCAD."""
    params: dict[str, Any]
    created_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def from_params(cls, params: Mapping[str, Any]) -> "ScadProjectSnapshot":
        if not isinstance(params, Mapping):
            raise TypeError("Parametry SCAD muszą być mapowaniem.")
        # deepcopy odcina generator od zmiennych Tkintera i zmian wykonywanych w trakcie eksportu.
        return cls(params=copy.deepcopy(dict(params)))

    def fingerprint(self) -> str:
        raw = json.dumps(self.params, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class ScadGenerationContext:
    """Jednoznaczny kontrakt wejściowy generatora SCAD, niezależny od UI."""
    project: ScadProjectSnapshot
    export_mode: str = "assembly"
    quality: str = "production"
    preview_mode: bool = False
    selected_parts: tuple[str, ...] = ()

    @classmethod
    def from_params(
        cls,
        params: Mapping[str, Any],
        export_mode: str = "assembly",
        *,
        quality: str = "production",
        preview_mode: bool = False,
        selected_parts: tuple[str, ...] | list[str] = (),
    ) -> "ScadGenerationContext":
        mode = str(export_mode or "assembly").strip() or "assembly"
        normalized_quality = str(quality or "production").strip() or "production"
        return cls(
            project=ScadProjectSnapshot.from_params(params),
            export_mode=mode,
            quality=normalized_quality,
            preview_mode=bool(preview_mode),
            selected_parts=tuple(str(item) for item in selected_parts),
        )

    @property
    def params(self) -> dict[str, Any]:
        return self.project.params

    def fingerprint(self) -> str:
        payload = {
            "project": self.project.fingerprint(),
            "export_mode": self.export_mode,
            "quality": self.quality,
            "preview_mode": self.preview_mode,
            "selected_parts": self.selected_parts,
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class ScadGenerationResult:
    code: str
    mode: str
    project_fingerprint: str
    code_sha256: str
    duration_ms: float
    builder_name: str = "legacy"
    build_stages: tuple[str, ...] = ()


class ScadService:
    """Centralny punkt generowania i zapisu SCAD, bez zależności od Tkintera.

    W710: usługa przyjmuje ScadGenerationContext jako jawny kontrakt generowania.
    Dla zgodności nadal akceptuje migawkę projektu lub mapowanie parametrów. Stary argument
    ``generator`` pozostaje obsługiwany dla zgodności z testami i rozszerzeniami.
    """

    ROUND_NAMES = frozenset({"okrągła", "okragla", "round", "circle"})

    def __init__(
        self,
        generator: Callable[[dict[str, Any], str], str] | None = None,
        *,
        rectangular_generator: Callable[[dict[str, Any], str], str] | None = None,
        round_generator: Callable[[dict[str, Any], str], str] | None = None,
    ):
        if generator is not None:
            if rectangular_generator is not None or round_generator is not None:
                raise TypeError("Podaj generator legacy albo jawne backendy, nie oba warianty.")
            if not callable(generator):
                raise TypeError("generator musi być funkcją wywoływalną")
            self._legacy_generator = generator
            self._rectangular_generator = generator
            self._round_generator = generator
            self._explicit_backends = False
        else:
            if not callable(rectangular_generator):
                raise TypeError("rectangular_generator musi być funkcją wywoływalną")
            if not callable(round_generator):
                raise TypeError("round_generator musi być funkcją wywoływalną")
            self._legacy_generator = None
            self._rectangular_generator = rectangular_generator
            self._round_generator = round_generator
            self._explicit_backends = True
        self.generation_count = 0
        self.last_result: ScadGenerationResult | None = None
        self.fs = ExportFileSystemPort()

    @classmethod
    def is_round_shape(cls, params: Mapping[str, Any]) -> bool:
        shape = str(params.get("case_shape", "prostokątna")).strip().lower()
        return shape in cls.ROUND_NAMES

    def backend_name(self, params: Mapping[str, Any]) -> str:
        return "round" if self.is_round_shape(params) else "rectangular"

    def _select_generator(self, params: Mapping[str, Any]) -> Callable[[dict[str, Any], str], str]:
        return self._round_generator if self.is_round_shape(params) else self._rectangular_generator

    def snapshot(self, params: Mapping[str, Any]) -> ScadProjectSnapshot:
        return ScadProjectSnapshot.from_params(params)

    def context(
        self,
        params: Mapping[str, Any],
        mode: str = "assembly",
        *,
        quality: str = "production",
        preview_mode: bool = False,
        selected_parts: tuple[str, ...] | list[str] = (),
    ) -> ScadGenerationContext:
        return ScadGenerationContext.from_params(
            params, mode, quality=quality, preview_mode=preview_mode, selected_parts=selected_parts
        )

    def _coerce_context(
        self,
        source: Mapping[str, Any] | ScadProjectSnapshot | ScadGenerationContext,
        mode: str = "assembly",
    ) -> ScadGenerationContext:
        if isinstance(source, ScadGenerationContext):
            return source
        if isinstance(source, ScadProjectSnapshot):
            return ScadGenerationContext(project=source, export_mode=str(mode or "assembly").strip() or "assembly")
        return self.context(source, mode)

    def generate_result(self, params_or_context: Mapping[str, Any] | ScadProjectSnapshot | ScadGenerationContext, mode: str = "assembly") -> ScadGenerationResult:
        context = self._coerce_context(params_or_context, mode)
        snapshot = context.project
        normalized_mode = context.export_mode
        selected_generator = self._select_generator(snapshot.params)
        builder = ScadBuilderFactory.create(snapshot.params, normalized_mode, selected_generator)
        product = builder.build()
        result = ScadGenerationResult(
            code=product.code,
            mode=normalized_mode,
            project_fingerprint=product.project_fingerprint,
            code_sha256=product.code_sha256,
            duration_ms=product.duration_ms,
            builder_name=product.builder_name,
            build_stages=product.stages,
        )
        self.generation_count += 1
        self.last_result = result
        return result

    def generate(self, params_or_context: Mapping[str, Any] | ScadProjectSnapshot | ScadGenerationContext, mode: str = "assembly") -> str:
        return self.generate_result(params_or_context, mode).code

    def write_text_atomic(self, path: str | Path, code: str) -> Path:
        target = Path(path)
        if not isinstance(code, str) or not code.strip():
            raise ValueError("Nie można zapisać pustego kodu SCAD.")
        self.fs.atomic_write_text(target, code, encoding="utf-8", fsync=True)
        if target.read_text(encoding="utf-8") != code:
            raise IOError("Kontrola zapisanego pliku SCAD nie powiodła się.")
        return target

    def generate_to_file(self, params_or_context: Mapping[str, Any] | ScadProjectSnapshot | ScadGenerationContext, mode: str, path: str | Path) -> ScadGenerationResult:
        result = self.generate_result(params_or_context, mode)
        self.write_text_atomic(path, result.code)
        return result

    def compare_with_backend(self, params: Mapping[str, Any], mode: str = "assembly") -> bool:
        """Test regresji: usługa musi dawać bajtowo identyczny wynik jak wybrany backend."""
        snapshot = self.snapshot(params)
        direct_params = copy.deepcopy(snapshot.params)
        # ScadBuilder.normalize_params() jest częścią kontraktu usługi.
        direct_params.setdefault("case_shape", "prostokątna")
        direct_params.setdefault("shell_construction_mode", "klasyczna BODY + LID")
        selected = self._select_generator(direct_params)
        direct = selected(direct_params, str(mode or "assembly"))
        serviced = self.generate(snapshot, mode)
        return direct == serviced

