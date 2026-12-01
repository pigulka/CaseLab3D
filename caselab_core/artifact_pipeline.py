from __future__ import annotations

"""R7.6 — headless pipeline artefaktów Desktop/Web.

Warstwa nie zna Tkintera, HTTP ani DOM. Buduje zestawy STL, PNG i kompletne
Print Package na podstawie kanonicznego fingerprintu projektu. Fizyczne I/O
plików przechodzi przez ExportFileSystemPort; uruchamianie OpenSCAD przez
ScadEngineProcessRunner.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping
import copy
import json
import os
import shutil
import time

from .command_manifest import canonical_project_snapshot, fingerprint_canonical_project_snapshot, project_fingerprint
from .export_port import ExportFileSystemPort
from .display_mode_contract import (
    fixed_display_bezel_active, fixed_display_clamp_active, tilting_display_active,
)
from .scad_engine_port import ScadEngineProcessRunner


EXPORT_PROFILES: dict[str, dict[str, bool]] = {
    "TEST": {"scad": True, "stl": True, "png": False, "project": True, "report": True},
    "PRINT": {"scad": True, "stl": True, "png": False, "project": True, "report": True},
    "PRESENTATION": {"scad": True, "stl": False, "png": True, "project": True, "report": True},
    "FULL_PACKAGE": {"scad": True, "stl": True, "png": True, "project": True, "report": True},
}

PNG_VIEWS: dict[str, dict[str, str]] = {
    "isometric": {"camera": "0,0,0,55,0,35,160"},
    "front": {"camera": "0,0,0,90,0,0,160"},
    "side": {"camera": "0,0,0,90,0,90,160"},
    "exploded": {"camera": "0,0,0,58,0,32,190"},
}


@dataclass(frozen=True)
class ArtifactRecord:
    kind: str
    name: str
    path: Path
    cache_hit: bool


class ExportArtifactPipeline:
    def __init__(
        self,
        *,
        output_root: Path,
        cache_root: Path,
        openscad: str,
        scad_generator: Callable[[Mapping[str, Any], str], str],
        renderer: Callable[[list[str], Path, str], tuple[int, str, str]] | None = None,
        filesystem: ExportFileSystemPort | None = None,
        process_runner: ScadEngineProcessRunner | None = None,
        png_size: tuple[int, int] = (1280, 960),
    ) -> None:
        self.output_root = Path(output_root)
        self.cache_root = Path(cache_root)
        self.openscad = str(openscad)
        self.scad_generator = scad_generator
        self.fs = filesystem or ExportFileSystemPort()
        self.process_runner = process_runner or ScadEngineProcessRunner()
        self.png_size = (max(320, int(png_size[0])), max(240, int(png_size[1])))
        self.renderer = renderer or self._render_cli
        self.fs.ensure_dir(self.output_root)
        self.fs.ensure_dir(self.cache_root)

    @staticmethod
    def _safe_name(project: Mapping[str, Any]) -> str:
        raw = str(project.get("name") or "CaseLab3D").strip() or "CaseLab3D"
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in raw)
        return safe[:80] or "CaseLab3D"

    def _snapshot(self, project: Mapping[str, Any]) -> dict[str, Any]:
        # canonical_project_snapshot() zapewnia własną głęboką izolację.
        return canonical_project_snapshot(project)

    def _fingerprint(self, project: Mapping[str, Any]) -> str:
        # Publiczny helper zachowuje dotychczasową semantykę dla dowolnego inputu.
        return project_fingerprint(project)

    def _snapshot_and_fingerprint(self, project: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
        # R6.3: eksport jest właścicielem świeżego kanonicznego snapshotu, więc
        # fingerprint może zostać policzony bez ponownej canonicalizacji/deepcopy.
        snapshot = self._snapshot(project)
        return snapshot, fingerprint_canonical_project_snapshot(snapshot)

    def _cache_dir(self, fingerprint: str) -> Path:
        path = self.cache_root / fingerprint
        self.fs.ensure_dir(path)
        return path

    @staticmethod
    def _valid(path: Path, minimum: int = 1) -> bool:
        try:
            return path.is_file() and path.stat().st_size >= minimum
        except OSError:
            return False

    def _render_cli(self, command: list[str], target: Path, kind: str) -> tuple[int, str, str]:
        # R2.3: pełny kontrakt procesu (bounded capture + timeout + tree-kill).
        completed = self.process_runner.run_polled_capture(
            command, timeout=900, poll_interval=0.08
        )
        return int(completed.returncode), str(completed.stdout or ""), str(completed.stderr or "")

    def _run_render(self, command: list[str], target: Path, kind: str) -> None:
        rc, stdout, stderr = self.renderer(command, target, kind)
        if rc != 0 or not self._valid(target, 8):
            detail = (stderr or stdout or f"OpenSCAD return code {rc}").strip()
            raise RuntimeError(f"Eksport {kind.upper()} nie powiódł się: {detail[:2000]}")

    def _stl_parts(self, project: Mapping[str, Any]) -> list[str]:
        parts = ["body", "lid"]
        if bool(project.get("front_panel_enabled")): parts.append("panel_front")
        if bool(project.get("back_panel_enabled")): parts.append("panel_back")
        if fixed_display_bezel_active(project):
            parts.append("display_bezel")
        if bool(project.get("battery_enabled")) or bool(project.get("battery_cover_enabled")):
            parts.append("battery_cover")
        if fixed_display_clamp_active(project):
            parts.append("display_clamp")
        if tilting_display_active(project):
            parts.extend(["tilting_display_panel", "tilting_display_retainer", "tilting_display_pin"])
        # Stabilna kolejność i brak duplikatów.
        return list(dict.fromkeys(parts))

    def _ensure_scad(self, project: Mapping[str, Any], mode: str, fingerprint: str) -> tuple[Path, bool]:
        cache = self._cache_dir(fingerprint) / "SCAD"
        self.fs.ensure_dir(cache)
        path = cache / f"{mode}.scad"
        if self._valid(path): return path, True
        code = self.scad_generator(project, mode)
        self.fs.store_text(path, code, encoding="utf-8")
        return path, False

    def _ensure_stl(self, project: Mapping[str, Any], part: str, fingerprint: str) -> tuple[Path, bool]:
        cache = self._cache_dir(fingerprint) / "STL"
        self.fs.ensure_dir(cache)
        target = cache / f"{part}.stl"
        if self._valid(target, 8): return target, True
        scad, _ = self._ensure_scad(project, part, fingerprint)
        command = [self.openscad, "-o", str(target), str(scad)]
        self._run_render(command, target, "stl")
        return target, False

    def _ensure_png(self, project: Mapping[str, Any], view: str, fingerprint: str) -> tuple[Path, bool]:
        if view not in PNG_VIEWS: raise ValueError(f"Nieznany widok PNG: {view}")
        cache = self._cache_dir(fingerprint) / "PNG"
        self.fs.ensure_dir(cache)
        target = cache / f"{view}.png"
        if self._valid(target, 8): return target, True
        if view == "exploded":
            scad = self._ensure_exploded_scad(project, fingerprint)
        else:
            scad, _ = self._ensure_scad(project, "assembly", fingerprint)
        width, height = self.png_size
        prefix: list[str] = []
        if os.name != "nt":
            xvfb = shutil.which("xvfb-run")
            if xvfb:
                prefix = [xvfb, "-a"]
        command = [
            *prefix, self.openscad, "-o", str(target),
            f"--imgsize={width},{height}", "--viewall", "--autocenter",
            f"--camera={PNG_VIEWS[view]['camera']}", str(scad),
        ]
        self._run_render(command, target, "png")
        return target, False

    def _ensure_exploded_scad(self, project: Mapping[str, Any], fingerprint: str) -> Path:
        cache = self._cache_dir(fingerprint) / "SCAD"
        self.fs.ensure_dir(cache)
        target = cache / "exploded_view.scad"
        if self._valid(target): return target
        parts = [p for p in self._stl_parts(project) if p in {"body", "lid", "panel_front", "panel_back", "display_bezel", "battery_cover"}]
        paths = {}
        for part in parts:
            stl, _hit = self._ensure_stl(project, part, fingerprint); paths[part] = stl.as_posix().replace('"', '\"')
        w=float(project.get("case_w",70) or 70); l=float(project.get("case_l",90) or 90); h=float(project.get("case_h",30) or 30)
        gap=max(12.0, min(w,l)*0.16)
        lines=["// R7.6 exact exploded view from cached STL parts"]
        if "body" in paths: lines.append(f'import("{paths["body"]}");')
        if "lid" in paths: lines.append(f'translate([0,0,{h+gap:.3f}]) import("{paths["lid"]}");')
        if "panel_front" in paths: lines.append(f'translate([0,{-gap:.3f},{h*0.35:.3f}]) import("{paths["panel_front"]}");')
        if "panel_back" in paths: lines.append(f'translate([0,{l+gap:.3f},{h*0.35:.3f}]) import("{paths["panel_back"]}");')
        if "display_bezel" in paths: lines.append(f'translate([{w+gap:.3f},{l*0.5:.3f},{h+gap:.3f}]) import("{paths["display_bezel"]}");')
        if "battery_cover" in paths: lines.append(f'translate([{-gap:.3f},{l*0.5:.3f},0]) import("{paths["battery_cover"]}");')
        self.fs.store_text(target, "\n".join(lines)+"\n", encoding="utf-8")
        return target

    def _zip_paths(self, target: Path, entries: list[tuple[Path, str]]) -> Path:
        return self.fs.create_zip(target, entries)

    def export_complete_stl_set(self, project: Mapping[str, Any]) -> dict[str, Any]:
        snapshot, fingerprint = self._snapshot_and_fingerprint(project)
        out = self.output_root / f"{self._safe_name(snapshot)}_{fingerprint[:12]}_STL_SET"
        self.fs.ensure_dir(out / "STL")
        entries: list[tuple[Path, str]] = []
        parts = self._stl_parts(snapshot); misses = 0
        files = []
        for part in parts:
            cached, hit = self._ensure_stl(snapshot, part, fingerprint); misses += int(not hit)
            dest = out / "STL" / f"{part}.stl"; self.fs.copy2(cached, dest)
            entries.append((dest, f"STL/{part}.stl")); files.append(str(dest))
        zip_path = self.output_root / f"{self._safe_name(snapshot)}_{fingerprint[:12]}_COMPLETE_STL.zip"
        self._zip_paths(zip_path, entries)
        return {"kind":"complete_stl_set","fingerprint":fingerprint,"parts":parts,"files":files,"zip_path":str(zip_path),"cache_hit":misses==0}

    def export_png_viewset(self, project: Mapping[str, Any]) -> dict[str, Any]:
        snapshot, fingerprint = self._snapshot_and_fingerprint(project)
        out = self.output_root / f"{self._safe_name(snapshot)}_{fingerprint[:12]}_PNG_VIEWSET"
        self.fs.ensure_dir(out / "PNG")
        entries: list[tuple[Path, str]] = []; misses = 0; files=[]
        for view in PNG_VIEWS:
            cached, hit = self._ensure_png(snapshot, view, fingerprint); misses += int(not hit)
            dest = out / "PNG" / f"{view}.png"; self.fs.copy2(cached, dest)
            entries.append((dest, f"PNG/{view}.png")); files.append(str(dest))
        zip_path = self.output_root / f"{self._safe_name(snapshot)}_{fingerprint[:12]}_PNG_VIEWSET.zip"
        self._zip_paths(zip_path, entries)
        return {"kind":"png_viewset","fingerprint":fingerprint,"views":list(PNG_VIEWS),"files":files,"zip_path":str(zip_path),"cache_hit":misses==0}

    def _summary(self, snapshot: Mapping[str, Any], profile: str, fingerprint: str, stl_parts: list[str], png_views: list[str]) -> str:
        return (
            "# CaseLab3D Print Package\n\n"
            f"- Profile: **{profile}**\n"
            f"- Project: **{self._safe_name(snapshot)}**\n"
            f"- Fingerprint: `{fingerprint}`\n"
            f"- Dimensions: {snapshot.get('case_w','?')} × {snapshot.get('case_l','?')} × {snapshot.get('case_h','?')} mm\n"
            f"- STL: {', '.join(stl_parts) if stl_parts else '—'}\n"
            f"- PNG: {', '.join(png_views) if png_views else '—'}\n"
            f"- Generated UTC epoch: {int(time.time())}\n"
        )

    def export_profile(self, project: Mapping[str, Any], profile: str) -> dict[str, Any]:
        profile = str(profile or "FULL_PACKAGE").upper()
        if profile not in EXPORT_PROFILES: raise ValueError(f"Nieznany profil eksportu: {profile}")
        cfg = EXPORT_PROFILES[profile]; snapshot, fingerprint = self._snapshot_and_fingerprint(project)
        root = self.output_root / f"{self._safe_name(snapshot)}_{fingerprint[:12]}_{profile}"
        self.fs.ensure_dir(root)
        entries: list[tuple[Path,str]]=[]; stl_parts=[]; png_views=[]; all_hits=True
        if cfg["scad"]:
            if profile == "PRESENTATION": modes=["assembly"]
            elif profile == "TEST": modes=["assembly","body","lid"]
            else: modes=list(dict.fromkeys(["assembly", *self._stl_parts(snapshot)]))
            for mode in modes:
                source, hit=self._ensure_scad(snapshot,mode,fingerprint); all_hits &= hit
                dest=root/"SCAD"/f"{mode}.scad"; self.fs.copy2(source,dest); entries.append((dest,f"SCAD/{mode}.scad"))
        if cfg["stl"]:
            stl_parts=self._stl_parts(snapshot) if profile != "TEST" else ["body","lid"]
            for part in stl_parts:
                source,hit=self._ensure_stl(snapshot,part,fingerprint); all_hits &= hit
                dest=root/"STL"/f"{part}.stl"; self.fs.copy2(source,dest); entries.append((dest,f"STL/{part}.stl"))
        if cfg["png"]:
            png_views=list(PNG_VIEWS)
            for view in png_views:
                source,hit=self._ensure_png(snapshot,view,fingerprint); all_hits &= hit
                dest=root/"PNG"/f"{view}.png"; self.fs.copy2(source,dest); entries.append((dest,f"PNG/{view}.png"))
        if cfg["project"]:
            project_path=root/"PROJECT"/"project.json"; self.fs.store_text(project_path,json.dumps(snapshot,ensure_ascii=False,indent=2,sort_keys=True),encoding="utf-8"); entries.append((project_path,"PROJECT/project.json"))
        if cfg["report"]:
            report=root/"REPORTS"/"summary.md"; self.fs.store_text(report,self._summary(snapshot,profile,fingerprint,stl_parts,png_views),encoding="utf-8"); entries.append((report,"REPORTS/summary.md"))
        zip_path=self.output_root/f"{self._safe_name(snapshot)}_{fingerprint[:12]}_{profile}.zip"; self._zip_paths(zip_path,entries)
        return {"kind":"print_package","profile":profile,"fingerprint":fingerprint,"zip_path":str(zip_path),"files":[str(p) for p,_ in entries],"stl_parts":stl_parts,"png_views":png_views,"cache_hit":bool(all_hits)}
