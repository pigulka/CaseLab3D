# -*- coding: utf-8 -*-
"""W1660 — wydzielona część kontrolera eksportu."""
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D
import zlib
from .base import (
    copy, csv, hashlib, json, math, os, Path, re, shutil, subprocess, sys, threading,
    time, traceback, webbrowser, datetime, timedelta, Image, ImageTk, export_fs,
)
from caselab_runtime.print_package import PrintExportCancelled

PIL_AVAILABLE = Image is not None


class ProcessValidationMixin:

        def openscad_supports_manifold_backend(self, openscad):
            """Sprawdza raz, czy dana instalacja OpenSCAD zna backend Manifold."""
            key = str(openscad)
            cache = getattr(self, "_openscad_manifold_cache", {})
            if key in cache:
                return bool(cache[key])

            supported = False
            try:
                result = self.scad_process_runner.run(
                    [openscad, "--help"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                help_text = ((result.stdout or "") + "\n" + (result.stderr or "")).lower()
                supported = "--backend" in help_text and "manifold" in help_text
            except Exception:
                supported = False

            cache[key] = supported
            self._openscad_manifold_cache = cache
            return supported

        def _prepare_export_target(self, path):
            """Usuwa wynik poprzedniego eksportu, aby nie uznać starego pliku za nowy."""
            target = Path(path)
            try:
                if target.exists():
                    export_fs(self).delete_path(target)
            except Exception as e:
                raise RuntimeError(f"Nie można usunąć poprzedniego pliku eksportu: {target}\n{e}")
            return target

        def _validate_stl_file(self, path):
            """Ściśle sprawdza całą strukturę binarnego lub tekstowego STL.

            FIX278W70:
            - binarny STL musi mieć dokładnie 84 + 50*n bajtów,
            - ASCII STL jest analizowany linia po linii do końca pliku,
            - wymagane są zbilansowane facet/outer loop/vertex/endloop/endfacet,
            - każdy facet musi zawierać dokładnie 3 wierzchołki,
            - plik musi kończyć się endsolid i nie może mieć danych po endsolid.
            """
            path = Path(path)
            if not path.is_file():
                return False, "Plik STL nie został utworzony."
            try:
                size = path.stat().st_size
            except Exception as e:
                return False, f"Nie można odczytać rozmiaru STL: {e}"
            if size < 84:
                return False, f"Plik STL jest zbyt mały ({size} B)."

            try:
                with path.open("rb") as fh:
                    head = fh.read(84)
                if len(head) < 84:
                    return False, "Plik STL jest niekompletny."
                tri_count = int.from_bytes(head[80:84], "little", signed=False)
                expected = 84 + tri_count * 50
                if tri_count > 0 and expected == size:
                    return True, ""

                # Jeśli rozmiar wygląda jak binarny STL, ale nie zgadza się z nagłówkiem,
                # nie próbujemy akceptować go przypadkowo jako tekstowego bez słowa 'solid'.
                with path.open("rb") as fh:
                    prefix = fh.read(512)
                if not prefix.lstrip().lower().startswith(b"solid"):
                    return False, (
                        "Nieprawidłowy binarny STL: liczba trójkątów w nagłówku "
                        f"({tri_count}) wymaga {expected} B, plik ma {size} B."
                    )

                facet_count = 0
                in_facet = False
                in_loop = False
                vertices_in_facet = 0
                saw_solid = False
                saw_endsolid = False
                line_no = 0

                with path.open("r", encoding="utf-8", errors="strict", newline=None) as fh:
                    for raw_line in fh:
                        line_no += 1
                        if len(raw_line) > 1024 * 1024:
                            return False, f"STL ASCII zawiera nienaturalnie długą linię {line_no}."
                        line = raw_line.strip()
                        if not line:
                            continue
                        low = line.lower()

                        if saw_endsolid:
                            return False, f"STL ASCII zawiera dane po endsolid (linia {line_no})."

                        if not saw_solid:
                            if not low.startswith("solid"):
                                return False, f"STL ASCII nie zaczyna się od solid (linia {line_no})."
                            saw_solid = True
                            continue

                        if low.startswith("facet normal"):
                            if in_facet or in_loop:
                                return False, f"Nieprawidłowe zagnieżdżenie facet (linia {line_no})."
                            in_facet = True
                            vertices_in_facet = 0
                        elif low == "outer loop":
                            if not in_facet or in_loop:
                                return False, f"Nieprawidłowy outer loop (linia {line_no})."
                            in_loop = True
                        elif low.startswith("vertex"):
                            if not in_facet or not in_loop:
                                return False, f"Vertex poza outer loop (linia {line_no})."
                            parts = line.split()
                            if len(parts) != 4:
                                return False, f"Nieprawidłowy zapis vertex (linia {line_no})."
                            try:
                                coords = [float(v) for v in parts[1:]]
                            except Exception:
                                return False, f"Nieprawidłowe współrzędne vertex (linia {line_no})."
                            if not all(math.isfinite(v) for v in coords):
                                return False, f"Nieskończona wartość vertex (linia {line_no})."
                            vertices_in_facet += 1
                            if vertices_in_facet > 3:
                                return False, f"Facet ma więcej niż 3 wierzchołki (linia {line_no})."
                        elif low == "endloop":
                            if not in_loop or not in_facet:
                                return False, f"endloop bez outer loop (linia {line_no})."
                            if vertices_in_facet != 3:
                                return False, (
                                    f"Facet ma {vertices_in_facet} wierzchołków zamiast 3 "
                                    f"(linia {line_no})."
                                )
                            in_loop = False
                        elif low == "endfacet":
                            if not in_facet or in_loop:
                                return False, f"endfacet w nieprawidłowym miejscu (linia {line_no})."
                            if vertices_in_facet != 3:
                                return False, f"Niekompletny facet przed linią {line_no}."
                            in_facet = False
                            facet_count += 1
                        elif low.startswith("endsolid"):
                            if in_facet or in_loop:
                                return False, f"endsolid przed zamknięciem facet (linia {line_no})."
                            saw_endsolid = True
                        else:
                            return False, f"Nieznany element STL ASCII w linii {line_no}: {line[:80]}"

                if not saw_solid:
                    return False, "STL ASCII nie zawiera nagłówka solid."
                if in_loop or in_facet:
                    return False, "STL ASCII jest ucięty — niezakończony facet lub outer loop."
                if not saw_endsolid:
                    return False, "STL ASCII jest niekompletny — brak końcowego endsolid."
                if facet_count <= 0:
                    return False, "STL ASCII nie zawiera żadnych trójkątów."
                return True, ""
            except UnicodeDecodeError:
                return False, "Plik nie jest poprawnym binarnym ani tekstowym STL."
            except Exception as e:
                return False, f"Nie można zweryfikować STL: {e}"

        def _validate_png_file(self, path, expected_size=None):
            """Sprawdza pełny łańcuch bloków PNG wraz z CRC i końcem pliku."""
            path = Path(path)
            if not path.is_file():
                return False, "Plik PNG nie został utworzony."
            try:
                size = path.stat().st_size
                if size < 57:
                    return False, f"Plik PNG jest zbyt mały ({size} B)."

                width = height = None
                saw_ihdr = False
                saw_idat = False
                saw_iend = False
                chunk_index = 0

                with path.open("rb") as fh:
                    if fh.read(8) != b"\x89PNG\r\n\x1a\n":
                        return False, "Nieprawidłowa sygnatura PNG."

                    while True:
                        length_raw = fh.read(4)
                        if not length_raw:
                            break
                        if len(length_raw) != 4:
                            return False, "PNG jest ucięty w polu długości bloku."
                        length = int.from_bytes(length_raw, "big")
                        if length > 256 * 1024 * 1024:
                            return False, f"Blok PNG ma nieprawidłową długość: {length} B."
                        chunk_type = fh.read(4)
                        if len(chunk_type) != 4:
                            return False, "PNG jest ucięty w nazwie bloku."
                        data = fh.read(length)
                        crc_raw = fh.read(4)
                        if len(data) != length or len(crc_raw) != 4:
                            return False, f"PNG jest ucięty w bloku {chunk_type!r}."

                        expected_crc = int.from_bytes(crc_raw, "big")
                        actual_crc = zlib.crc32(chunk_type)
                        actual_crc = zlib.crc32(data, actual_crc) & 0xFFFFFFFF
                        if actual_crc != expected_crc:
                            name = chunk_type.decode("ascii", errors="replace")
                            return False, f"Nieprawidłowa suma CRC bloku PNG {name}."

                        chunk_index += 1
                        if chunk_index == 1 and chunk_type != b"IHDR":
                            return False, "Pierwszym blokiem PNG nie jest IHDR."
                        if chunk_type == b"IHDR":
                            if saw_ihdr or length != 13:
                                return False, "Nieprawidłowy lub powtórzony blok IHDR PNG."
                            width = int.from_bytes(data[0:4], "big")
                            height = int.from_bytes(data[4:8], "big")
                            if width <= 0 or height <= 0:
                                return False, f"Nieprawidłowy rozmiar PNG: {width}x{height}."
                            saw_ihdr = True
                        elif chunk_type == b"IDAT":
                            if not saw_ihdr or saw_iend:
                                return False, "Blok IDAT znajduje się w nieprawidłowym miejscu."
                            saw_idat = True
                        elif chunk_type == b"IEND":
                            if length != 0:
                                return False, "Blok IEND PNG ma nieprawidłową długość."
                            saw_iend = True
                            if fh.read(1):
                                return False, "PNG zawiera dodatkowe dane po bloku IEND."
                            break

                if not saw_ihdr:
                    return False, "Brak bloku IHDR PNG."
                if not saw_idat:
                    return False, "Brak danych obrazu IDAT w PNG."
                if not saw_iend:
                    return False, "PNG jest niekompletny — brak końcowego bloku IEND."
                if expected_size:
                    ew, eh = expected_size
                    if int(width) != int(ew) or int(height) != int(eh):
                        return False, f"Nieprawidłowy rozmiar PNG: {width}x{height}, oczekiwano {ew}x{eh}."

                if PIL_AVAILABLE and Image is not None:
                    try:
                        with Image.open(path) as img:
                            img.verify()
                    except Exception as e:
                        return False, f"PNG nie przechodzi dekodowania: {e}"
                return True, ""
            except Exception as e:
                return False, f"Nie można zweryfikować PNG: {e}"

        def run_openscad_stl_export(self, openscad, scad_path, stl_path, timeout=1800, stage_text="OpenSCAD renderuje STL"):
            """Uruchamia eksport STL z bezpiecznym fallbackiem dla różnych wersji OpenSCAD."""
            commands = []
            if self.openscad_supports_manifold_backend(openscad):
                commands.append((
                    [openscad, "--backend=Manifold", "-o", str(stl_path), str(scad_path)],
                    "Manifold",
                ))
            commands.append((
                [openscad, "-o", str(stl_path), str(scad_path)],
                "klasyczny",
            ))

            last_result = None
            for cmd, label in commands:
                try:
                    self._prepare_export_target(stl_path)
                    self.write_log("OpenSCAD STL " + label + ": " + " ".join(str(x) for x in cmd))
                    result = self._run_process_with_print_progress(
                        cmd,
                        timeout=timeout,
                        stage_text=f"{stage_text} ({label})",
                    )
                    last_result = result
                    valid, validation_error = self._validate_stl_file(stl_path)
                    if result.returncode == 0 and valid:
                        return result
                    if result.returncode == 0 and not valid:
                        result = subprocess.CompletedProcess(
                            result.args, 1, result.stdout,
                            ((result.stderr or "") + "\nWalidacja STL: " + validation_error).strip(),
                        )
                        last_result = result
                        self.write_log(f"BŁĄD walidacji STL ({label}): {validation_error}")
                    if result.stderr or result.stdout:
                        self.write_log((result.stderr or result.stdout)[:2000])
                except subprocess.TimeoutExpired:
                    raise
                except PrintExportCancelled:
                    raise
                except Exception as e:
                    self.write_log(f"UWAGA: OpenSCAD STL {label} nieudany: {e}")

            return last_result or subprocess.CompletedProcess([openscad], 1, "", "OpenSCAD nie zostal uruchomiony")

        def _read_process_log_bounded(self, file_obj, max_bytes=262144, head_bytes=65536):
            """Czyta diagnostykę procesu bez ładowania nieograniczonego logu do RAM.

            Zachowuje początek i koniec komunikatów, ponieważ OpenSCAD zwykle podaje
            kontekst na początku, a właściwy błąd i podsumowanie na końcu. Gdy log
            przekracza limit, środkowa część zostaje pominięta z czytelnym znacznikiem.
            """
            try:
                file_obj.flush()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                file_obj.seek(0, os.SEEK_END)
                size = int(file_obj.tell())
                file_obj.seek(0)
                if size <= max_bytes:
                    raw = file_obj.read()
                    if isinstance(raw, str):
                        return raw
                    return raw.decode("utf-8", errors="replace")

                head_bytes = max(0, min(int(head_bytes), int(max_bytes)))
                tail_bytes = max(0, int(max_bytes) - head_bytes)
                head = file_obj.read(head_bytes)
                file_obj.seek(max(0, size - tail_bytes), os.SEEK_SET)
                tail = file_obj.read(tail_bytes)
                if isinstance(head, str):
                    head_text = head
                    tail_text = tail
                else:
                    head_text = head.decode("utf-8", errors="replace")
                    tail_text = tail.decode("utf-8", errors="replace")
                omitted = max(0, size - head_bytes - tail_bytes)
                return (
                    head_text
                    + f"\n\n--- POMINIĘTO {omitted} BAJTÓW ŚRODKOWEJ CZĘŚCI LOGU ---\n\n"
                    + tail_text
                )
            except Exception as e:
                return f"Nie udało się odczytać diagnostyki procesu: {e}"

        def _run_process_quiet_safe(self, cmd, timeout=None):
            """Uruchamia proces przez wspólny tree-safe boundary R2.3."""
            def on_poll(_process, _elapsed):
                try:
                    self.update_idletasks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            return self.scad_process_runner.run_polled_capture(
                cmd,
                timeout=timeout,
                poll_interval=0.10,
                on_poll=on_poll,
            )

        def run_openscad_stl_export_quiet(self, openscad, scad_path, stl_path, timeout=1800):
            """Wariant bez okna postępu do automatycznych testów projektu."""
            commands = []
            if self.openscad_supports_manifold_backend(openscad):
                commands.append([openscad, "--backend=Manifold", "-o", str(stl_path), str(scad_path)])
            commands.append([openscad, "-o", str(stl_path), str(scad_path)])

            last_result = None
            for cmd in commands:
                self._prepare_export_target(stl_path)
                last_result = self._run_process_quiet_safe(cmd, timeout=timeout)
                valid, validation_error = self._validate_stl_file(stl_path)
                if last_result.returncode == 0 and valid:
                    return last_result
                if last_result.returncode == 0 and not valid:
                    last_result = subprocess.CompletedProcess(
                        last_result.args, 1, last_result.stdout,
                        ((last_result.stderr or "") + "\nWalidacja STL: " + validation_error).strip(),
                    )
            return last_result or subprocess.CompletedProcess([openscad], 1, "", "OpenSCAD nie zostal uruchomiony")

        def run_openscad_png_preview(self, scad_path, png_path, img_w, img_h):
            """FIX171C: wspólny, bezpieczny eksport pojedynczego PNG przez OpenSCAD.

            Nie zmienia geometrii. Przyjmuje gotowy plik SCAD i zapisuje wskazany PNG.
            Zwraca krotkę: (ok, komunikat_bledu).
            """
            try:
                openscad = self.get_openscad_executable()
            except Exception as e:
                return False, str(e)

            base_cmd = [
                openscad,
                "-o", str(png_path),
                f"--imgsize={img_w},{img_h}",
            ]
            try:
                if bool(self.png_preview_viewall_var.get()):
                    base_cmd.extend(["--viewall", "--autocenter"])
            except Exception:
                base_cmd.extend(["--viewall", "--autocenter"])
            base_cmd.append(str(scad_path))

            commands = [
                base_cmd,
                # Awaryjny wariant dla starszych wersji OpenSCAD.
                [openscad, "-o", str(png_path), f"--imgsize={img_w},{img_h}", str(scad_path)],
                # Ostatni wariant minimalny, gdyby starszy OpenSCAD nie znał opcji obrazu.
                [openscad, "-o", str(png_path), str(scad_path)],
            ]

            last_stderr = ""
            for index, cmd in enumerate(commands, start=1):
                try:
                    self._prepare_export_target(png_path)
                    self.write_log("OpenSCAD PNG preview: " + " ".join([str(x) for x in cmd]))
                    if getattr(self, "_print_progress_state", None):
                        result = self._run_process_with_print_progress(
                            cmd,
                            timeout=900,
                            stage_text=f"OpenSCAD renderuje PNG: {Path(png_path).name}"
                        )
                    else:
                        # FIX278W68: także pojedynczy PNG poza oknem paczki korzysta
                        # z bezpiecznego I/O, limitu czasu i kończenia całej grupy procesu.
                        result = self._run_process_quiet_safe(cmd, timeout=900)
                    last_stderr = result.stderr or result.stdout or ""

                    expected = (img_w, img_h) if index < 3 else None
                    valid, validation_error = self._validate_png_file(png_path, expected_size=expected)
                    if result.returncode == 0 and valid:
                        return True, ""
                    if result.returncode == 0 and not valid:
                        last_stderr = (last_stderr + "\nWalidacja PNG: " + validation_error).strip()
                        self.write_log(f"BŁĄD walidacji PNG {png_path.name}: {validation_error}")

                    self.write_log(f"OpenSCAD PNG preview: wariant {index} nieudany dla {png_path.name}.")
                    if last_stderr:
                        self.write_log(last_stderr[:2000])
                except PrintExportCancelled:
                    raise
                except subprocess.TimeoutExpired:
                    last_stderr = "Przekroczono limit 15 minut dla renderowania PNG."
                    self.write_log(f"BŁĄD PNG preview dla {png_path.name}: {last_stderr}")
                    return False, last_stderr
                except Exception as e:
                    last_stderr = str(e)
                    self.write_log(f"BŁĄD PNG preview wariant {index} dla {png_path.name}: {e}")

            return False, str(last_stderr)[:1200]
