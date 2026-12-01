# -*- coding: utf-8 -*-
"""FIX278W1680 — moduł walidacji projektu."""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import copy
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import traceback
import webbrowser
import zlib
from datetime import datetime
from pathlib import Path

from caselab_runtime.ui_bridge import tk
from caselab_runtime.ui_bridge import filedialog as filedialog
from caselab_runtime.ui_bridge import messagebox as messagebox
from caselab_runtime.ui_bridge import simpledialog as simpledialog
from caselab_runtime.ui_bridge import ttk as ttk

from caselab_core.mesh_diagnostics import (
    MeshDiagnosticsAnalyzer, assess_mesh, cluster_problem_points, problem_region,
)
from caselab_core.project_feature_locator import annotate_problems
from caselab_core.print_validation_certificate import build_validation_certificate
from caselab_core.stl_provenance import sha256_file, geometry_sha256, compare_package_stls

class ProjectTestMixin:
    def inspect_stl_file_for_project_test(self, stl_path):
            """FIX260: sprawdza podstawową poprawność STL i zwraca jego metryki.

            Obsługuje STL binarny i ASCII. Kontrola jest celowo niezależna od
            generatora geometrii: nie modyfikuje projektu ani pliku wynikowego.
            """
            path = Path(stl_path)
            result = {
                "ok": False,
                "path": str(path),
                "size": 0,
                "triangles": 0,
                "bounds": None,
                "format": "?",
                "error": "",
            }
            try:
                if not path.exists() or not path.is_file():
                    result["error"] = "plik nie istnieje"
                    return result
                size = path.stat().st_size
                result["size"] = size
                if size < 84:
                    result["error"] = "plik jest zbyt mały, aby zawierać poprawny STL"
                    return result

                raw = path.read_bytes()
                vertices = []
                # STL binarny: 80 bajtów nagłówka + uint32 liczby trójkątów.
                tri_count = struct.unpack("<I", raw[80:84])[0]
                expected = 84 + tri_count * 50
                if tri_count > 0 and expected == len(raw):
                    result["format"] = "binary"
                    result["triangles"] = tri_count
                    offset = 84
                    for _ in range(tri_count):
                        # normalna 12 B, potem 3 wierzchołki po 12 B.
                        vals = struct.unpack("<12fH", raw[offset:offset + 50])
                        vertices.extend([
                            (vals[3], vals[4], vals[5]),
                            (vals[6], vals[7], vals[8]),
                            (vals[9], vals[10], vals[11]),
                        ])
                        offset += 50
                else:
                    result["format"] = "ascii"
                    text = raw.decode("utf-8", errors="ignore")
                    for match in re.finditer(
                        r"\bvertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)",
                        text,
                        flags=re.IGNORECASE,
                    ):
                        vertices.append(tuple(float(match.group(i)) for i in (1, 2, 3)))
                    result["triangles"] = len(vertices) // 3

                if result["triangles"] <= 0 or len(vertices) < 3:
                    result["error"] = "STL nie zawiera trójkątów"
                    return result

                xs = [v[0] for v in vertices]
                ys = [v[1] for v in vertices]
                zs = [v[2] for v in vertices]
                bounds = (
                    min(xs), max(xs),
                    min(ys), max(ys),
                    min(zs), max(zs),
                )
                dims = (
                    bounds[1] - bounds[0],
                    bounds[3] - bounds[2],
                    bounds[5] - bounds[4],
                )
                if min(dims) <= 0:
                    result["error"] = "STL ma zerowy wymiar co najmniej w jednej osi"
                    return result
                result["bounds"] = bounds
                result["dimensions"] = dims
                result["ok"] = True
                return result
            except Exception as e:
                result["error"] = str(e)
                return result

    def run_complete_project_test(self):
            """FIX260: kompleksowy test regresji aktualnego projektu.

            Kolejność:
            1. pełny audyt bez zmiany geometrii,
            2. kontrola stabilności odczytu parametrów,
            3. generowanie SCAD wszystkich aktywnych części,
            4. opcjonalny render STL przez OpenSCAD,
            5. kontrola zawartości i wymiarów STL,
            6. zapis czytelnego raportu TXT w katalogu output.
            """
            try:
                self.show_log_panel_for_audit()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            started = datetime.now()
            report = []
            passed = 0
            warnings = 0
            errors = 0

            def add(status, text):
                nonlocal passed, warnings, errors
                line = f"{status}: {text}"
                report.append(line)
                try:
                    self.write_log(line)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
                if status == "OK":
                    passed += 1
                elif status == "UWAGA":
                    warnings += 1
                elif status == "BŁĄD":
                    errors += 1

            self.write_log("=== FIX260 — TEST KOMPLETNEGO PROJEKTU ===")
            report.extend([
                "CaseLab 3D — FIX260 TEST KOMPLETNEGO PROJEKTU",
                f"Data: {started.strftime('%Y-%m-%d %H:%M:%S')}",
                f"Wersja programu: {self.APP_VERSION_LABEL}",
                "",
            ])

            try:
                params_1 = self.read_params()
                params_2 = self.read_params()
                serialized_1 = json.dumps(params_1, ensure_ascii=False, sort_keys=True, default=str)
                serialized_2 = json.dumps(params_2, ensure_ascii=False, sort_keys=True, default=str)
                if serialized_1 == serialized_2:
                    add("OK", f"Parametry projektu są stabilne ({len(params_1)} pól).")
                else:
                    add("BŁĄD", "Dwa kolejne odczyty parametrów dały różne wyniki.")
            except Exception as e:
                params_1 = None
                add("BŁĄD", f"Nie można odczytać parametrów projektu: {e}")

            try:
                audit_text = self.run_project_audit_log(show_popup=False, show_panel=False, force=True) or ""
                mech = int(getattr(self, "_last_audit_mechanical_warnings", 0) or 0)
                config = int(getattr(self, "_last_audit_config_warnings", 0) or 0)
                audit_errors = audit_text.count("BŁĄD:") + audit_text.count("BŁĄD audyt")
                if audit_errors:
                    add("BŁĄD", f"Audyt projektu wykazał błędy: {audit_errors}.")
                elif mech:
                    add("UWAGA", f"Audyt: ostrzeżenia mechaniczne/projektowe={mech}, konfiguracja/eksport={config}.")
                elif config:
                    add("UWAGA", f"Audyt mechaniczny OK; ostrzeżenia konfiguracji/eksportu={config}.")
                else:
                    add("OK", "Pełny audyt projektu nie wykazał oczywistych problemów.")
                report.extend(["", "--- PEŁNY AUDYT ---", audit_text, "--- KONIEC AUDYTU ---", ""])
            except Exception as e:
                add("BŁĄD", f"Nie udało się uruchomić audytu: {e}")

            try:
                out_dir = self.get_output_dir_safe()
            except Exception:
                out_dir = self.get_output_dir()
            try:
                io_fs.ensure_directory(out_dir, parents=True, exist_ok=True)
                probe = out_dir / ".__fix260_write_test.tmp"
                io_fs.save_text(probe, 'FIX260', encoding='utf-8')
                io_fs.remove_path(probe, missing_ok=True)
                add("OK", f"Katalog output jest dostępny do zapisu: {out_dir}")
            except Exception as e:
                add("BŁĄD", f"Katalog output nie jest dostępny do zapisu: {e}")

            if params_1 is not None:
                modes = self.get_complete_stl_export_modes(params_1)
            else:
                modes = [("body", "Body"), ("lid", "Lid")]
            report.append("Aktywne części: " + ", ".join(label for _, label in modes))

            scad_files = []
            for mode, label in modes:
                try:
                    scad_path = self.generate_scad_file(mode=mode)
                    if scad_path and Path(scad_path).exists() and Path(scad_path).stat().st_size > 100:
                        scad_files.append((mode, label, Path(scad_path)))
                        add("OK", f"{label}: SCAD wygenerowany ({Path(scad_path).stat().st_size / 1024:.1f} kB).")
                    else:
                        add("BŁĄD", f"{label}: SCAD nie powstał albo jest pusty.")
                except Exception as e:
                    add("BŁĄD", f"{label}: błąd generowania SCAD: {e}")

            openscad = None
            try:
                openscad = self.get_openscad_executable()
                add("OK", f"OpenSCAD dostępny: {openscad}")
            except Exception as e:
                add("UWAGA", f"OpenSCAD niedostępny — pomijam render i kontrolę STL: {e}")

            if openscad:
                for mode, label, scad_path in scad_files:
                    stl_path = scad_path.with_suffix(".stl")
                    try:
                        completed = self.run_openscad_stl_export_quiet(openscad, scad_path, stl_path)
                        if completed.returncode != 0:
                            msg = (completed.stderr or completed.stdout or "brak komunikatu").strip()
                            add("BŁĄD", f"{label}: OpenSCAD zakończył się kodem {completed.returncode}: {msg[:300]}")
                            continue
                        info = self.inspect_stl_file_for_project_test(stl_path)
                        if not info.get("ok"):
                            add("BŁĄD", f"{label}: STL nie przeszedł kontroli: {info.get('error', 'nieznany błąd')}")
                            continue
                        dx, dy, dz = info["dimensions"]
                        add(
                            "OK",
                            f"{label}: STL OK, {info['triangles']} trójkątów, "
                            f"{info['size'] / 1024:.1f} kB, wymiary {dx:.2f} × {dy:.2f} × {dz:.2f} mm.",
                        )
                    except subprocess.TimeoutExpired:
                        add("BŁĄD", f"{label}: przekroczono limit czasu OpenSCAD.")
                    except Exception as e:
                        add("BŁĄD", f"{label}: błąd renderowania/kontroli STL: {e}")

            elapsed = (datetime.now() - started).total_seconds()
            final_status = "PROJEKT GOTOWY DO DRUKU" if errors == 0 and warnings == 0 else (
                "PROJEKT WYMAGA KONTROLI" if errors == 0 else "PROJEKT NIE PRZESZEDŁ TESTU"
            )
            report.extend([
                "",
                "=== PODSUMOWANIE FIX260 ===",
                f"Testy OK: {passed}",
                f"Ostrzeżenia: {warnings}",
                f"Błędy: {errors}",
                f"Czas testu: {elapsed:.1f} s",
                f"STATUS: {final_status}",
            ])

            try:
                base = self.get_base_filename() or "projekt"
            except Exception:
                base = "projekt"
            report_path = out_dir / f"{base}_FIX260_TEST_REPORT.txt"
            try:
                io_fs.save_text(report_path, '\n'.join(report), encoding='utf-8')
                self.write_log(f"Raport FIX260 zapisany: {report_path}")
            except Exception as e:
                self.write_log(f"BŁĄD zapisu raportu FIX260: {e}")

            try:
                self.refresh_export_diagnostics()
                self.refresh_export_ready_table()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            summary = (
                f"{final_status}\n\n"
                f"OK: {passed}\nOstrzeżenia: {warnings}\nBłędy: {errors}\n\n"
                f"Raport:\n{report_path}"
            )
            if errors:
                messagebox.showerror("FIX260 — test projektu", summary)
            elif warnings:
                messagebox.showwarning("FIX260 — test projektu", summary)
            else:
                messagebox.showinfo("FIX260 — test projektu", summary)
            return errors == 0, report_path
