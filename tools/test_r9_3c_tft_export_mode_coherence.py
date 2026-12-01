from __future__ import annotations

from pathlib import Path

from caselab_core.artifact_pipeline import ExportArtifactPipeline
from caselab_core.display_mode_contract import (
    fixed_display_bezel_active,
    fixed_display_clamp_active,
    tilting_display_active,
)


def _pipeline(tmp_path: Path) -> ExportArtifactPipeline:
    return ExportArtifactPipeline(
        output_root=tmp_path / "out",
        cache_root=tmp_path / "cache",
        openscad="openscad",
        scad_generator=lambda _p, _m: "",
    )


def test_current_tilting_key_is_authoritative_and_legacy_key_still_works() -> None:
    assert tilting_display_active({"tilting_display_enabled": True})
    assert not tilting_display_active({"tilting_display_enabled": False, "tilting_tft_lid_enabled": True})
    assert tilting_display_active({"tilting_tft_lid_enabled": True})


def test_fixed_only_extras_are_effectively_off_for_moving_tft() -> None:
    p = {
        "lid_display_enabled": True,
        "lid_display_clamp_enabled": True,
        "lid_display_bezel_enabled": True,
        "tilting_display_enabled": True,
    }
    assert not fixed_display_clamp_active(p)
    assert not fixed_display_bezel_active(p)


def test_artifact_pipeline_exports_moving_parts_not_stale_fixed_parts(tmp_path: Path) -> None:
    p = {
        "lid_display_enabled": True,
        "lid_display_clamp_enabled": True,
        "lid_display_bezel_enabled": True,
        "tilting_display_enabled": True,
    }
    parts = _pipeline(tmp_path)._stl_parts(p)
    assert "display_clamp" not in parts
    assert "display_bezel" not in parts
    assert "tilting_display_panel" in parts
    assert "tilting_display_retainer" in parts
    assert "tilting_display_pin" in parts


def test_artifact_pipeline_keeps_fixed_extras_for_fixed_tft(tmp_path: Path) -> None:
    p = {
        "lid_display_enabled": True,
        "lid_display_clamp_enabled": True,
        "lid_display_bezel_enabled": True,
        "tilting_display_enabled": False,
    }
    parts = _pipeline(tmp_path)._stl_parts(p)
    assert "display_clamp" in parts
    assert "display_bezel" in parts
    assert "tilting_display_panel" not in parts


def test_png_and_docs_use_effective_fixed_display_contract() -> None:
    root = Path(__file__).resolve().parents[1]
    print_pkg = (root / "caselab_runtime" / "print_package.py").read_text(encoding="utf-8")
    png = (root / "caselab_runtime" / "export_execution_parts" / "png_generation.py").read_text(encoding="utf-8")
    docs = (root / "caselab_runtime" / "technical_documentation.py").read_text(encoding="utf-8")
    guide = (root / "caselab_runtime" / "validation_parts" / "assembly_guide.py").read_text(encoding="utf-8")
    assert "fixed_display_clamp_active(params)" in print_pkg
    assert "fixed_display_clamp_active(params)" in png
    assert "fixed_display_clamp_active(params)" in docs
    assert "fixed_display_bezel_active(params)" in guide
    assert "fixed_display_clamp_active(params)" in guide
