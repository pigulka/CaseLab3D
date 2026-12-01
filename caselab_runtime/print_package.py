"""Runtime tworzenia paczki do druku CaseLab 3D.

FIX278W1190: wydziela generowanie kompletnej paczki projektu, postęp,
anulowanie, manifest, weryfikator i zestaw SCAD z głównej klasy aplikacji.
Publiczne metody CaseLabApp pozostają kompatybilnymi delegatami.
"""
from __future__ import annotations
import logging as _swallowed_logging
_SWALLOWED = _swallowed_logging.getLogger("caselab.swallowed." + __name__)  # R9.11D

from caselab_core.io_port import application_io as io_fs
import hashlib
import os
import re
import shutil
import subprocess
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from caselab_core.resource_paths import bundled_resource_path
from caselab_core.scad_engine_port import ProcessCancelledError
from caselab_core.reference_lid_compat import approved_test3_half_upper_reference_available
from caselab_core.display_mode_contract import fixed_display_clamp_active
from typing import Any

from caselab_core.version_info import APP_VERSION, APP_VERSION_LABEL

from caselab_core.print_validation_certificate import build_validation_certificate
from caselab_core.stl_provenance import compare_package_stls
from caselab_geometry.lightpipe_insert import has_lightpipe_instances
from caselab_runtime.export_context import ExportRuntimeFacade


class PrintExportCancelled(Exception):
    """Kontrolowane anulowanie eksportu OpenSCAD przez użytkownika."""


class PrintPackageController(ExportRuntimeFacade):
    """Obsługuje przygotowanie i publikację kompletnej paczki do druku."""

    def __init__(self, context_or_host: Any) -> None:
        super().__init__(context_or_host)

    @property
    def APP_VERSION(self) -> str:
        return getattr(self.context.host, "APP_VERSION", APP_VERSION)

    def safe_project_file_stem(self):
        """FIX173: bezpieczna nazwa bazowa dla folderów i plików paczki do druku."""
        try:
            name = self.get_base_filename()
        except Exception:
            name = "CaseLab3D_project"
        name = re.sub(r"[^A-Za-z0-9_\-]+", "_", str(name)).strip("_")
        return name or "CaseLab3D_project"
    def _unique_package_path(self, candidate):
        """Zwraca wolną ścieżkę bez ryzyka połączenia dwóch paczek w jeden folder."""
        candidate = Path(candidate)
        if not candidate.exists():
            return candidate
        index = 2
        while True:
            alternative = candidate.with_name(f"{candidate.name}_{index}")
            if not alternative.exists():
                return alternative
            index += 1
    def _remap_package_path(self, path, old_root, new_root):
        """Przelicza ścieżkę po atomowym przeniesieniu folderu roboczego paczki."""
        if path is None:
            return None
        try:
            relative = Path(path).relative_to(Path(old_root))
            return Path(new_root) / relative
        except Exception:
            return Path(path)
    def _atomic_write_text_file(self, out_path, text):
        """Atomowy zapis przez ExportFileSystemPort."""
        out_path = Path(out_path)
        return self.fs.atomic_write_text(out_path, str(text), encoding="utf-8", fsync=True)

    def _write_print_package_verifier(self, package_dir):
        """Dodaje samodzielny weryfikator paczki dla Windows/Linux/macOS.

        FIX278W75: Windows nie musi mieć zainstalowanego Pythona. Plik BAT
        najpierw próbuje Python Launcher, potem python.exe, a na końcu używa
        wbudowanego w Windows PowerShell. Oba warianty wykonują te same kontrole.
        """
        package_dir = Path(package_dir)
        verifier_py = package_dir / "WERYFIKUJ_PACZKE.py"
        verifier_ps1 = package_dir / "WERYFIKUJ_PACZKE.ps1"
        verifier_bat = package_dir / "WERYFIKUJ_PACZKE.bat"

        verifier_code = r"""#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "MANIFEST_SHA256.txt"
RESULT = ROOT / "WERYFIKACJA_WYNIK.txt"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_package_path(rel_text: str) -> tuple[str, Path]:
    rel_text = str(rel_text).strip()
    if not rel_text or "\\" in rel_text:
        raise RuntimeError(f"Nieprawidłowa ścieżka w manifeście: {rel_text!r}")
    pure = PurePosixPath(rel_text)
    if pure.is_absolute() or any(part in ("", ".", "..") for part in pure.parts):
        raise RuntimeError(f"Niebezpieczna ścieżka w manifeście: {rel_text}")
    normalized = pure.as_posix()
    candidate = ROOT.joinpath(*pure.parts)
    try:
        candidate.resolve(strict=False).relative_to(ROOT)
    except Exception as exc:
        raise RuntimeError(f"Ścieżka wychodzi poza folder paczki: {rel_text}") from exc
    return normalized, candidate


def load_manifest(path: Path):
    if not path.is_file():
        raise RuntimeError("Brak pliku MANIFEST_SHA256.txt")
    entries = []
    seen = set()
    in_entries = False
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig", errors="strict").splitlines(), start=1):
        if line == "SHA256  ROZMIAR  PLIK":
            if in_entries:
                raise RuntimeError("Manifest zawiera powtórzony nagłówek listy plików")
            in_entries = True
            continue
        if not in_entries or not line.strip():
            continue
        parts = line.split("  ", 2)
        if len(parts) != 3:
            raise RuntimeError(f"Nieprawidłowy wiersz manifestu {line_no}: {line}")
        digest, size_text, rel_text = parts
        if len(digest) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in digest):
            raise RuntimeError(f"Nieprawidłowa suma SHA-256 w wierszu {line_no}")
        try:
            size = int(size_text)
        except ValueError as exc:
            raise RuntimeError(f"Nieprawidłowy rozmiar w wierszu {line_no}: {size_text}") from exc
        if size < 0:
            raise RuntimeError(f"Ujemny rozmiar pliku w wierszu {line_no}")
        rel, _candidate = safe_package_path(rel_text)
        key = rel.casefold() if os.name == "nt" else rel
        if key in seen:
            raise RuntimeError(f"Powtórzona ścieżka w manifeście: {rel}")
        seen.add(key)
        entries.append((rel, size, digest.lower()))
    if not in_entries:
        raise RuntimeError("Brak nagłówka listy plików w manifeście")
    if not entries:
        raise RuntimeError("Manifest nie zawiera listy plików")
    return entries


def scan_actual_files():
    actual = set()
    errors = []
    for path in ROOT.rglob("*"):
        try:
            rel = path.relative_to(ROOT).as_posix()
            if rel in {MANIFEST.name, RESULT.name}:
                continue
            if path.is_symlink():
                errors.append(f"NIEDOZWOLONY LINK SYMBOLICZNY: {rel}")
                continue
            if path.is_file():
                if ".tmp" in path.name:
                    errors.append(f"POZOSTAŁY PLIK TYMCZASOWY: {rel}")
                else:
                    actual.add(rel)
        except OSError as exc:
            errors.append(f"NIE MOŻNA ODCZYTAĆ WPISU: {path} ({exc})")
    return actual, errors


def save_result_best_effort(text: str) -> str | None:
    tmp_path = None
    try:
        fd, tmp_name = tempfile.mkstemp(prefix=".WERYFIKACJA_", suffix=".tmp", dir=str(ROOT))
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, RESULT)
        return None
    except Exception as exc:
        try:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        return str(exc)


def main() -> int:
    print("CaseLab 3D - weryfikacja integralności paczki")
    print(f"Folder: {ROOT}")
    try:
        entries = load_manifest(MANIFEST)
    except Exception as exc:
        print(f"\nBŁĄD MANIFESTU: {exc}")
        return 2

    expected = {rel for rel, _, _ in entries}
    actual, errors = scan_actual_files()
    errors.extend(f"BRAK: {item}" for item in sorted(expected - actual))
    errors.extend(f"NIEUJĘTY W MANIFEŚCIE: {item}" for item in sorted(actual - expected))

    for rel, expected_size, expected_digest in entries:
        try:
            _normalized, path = safe_package_path(rel)
            if path.is_symlink():
                errors.append(f"NIEDOZWOLONY LINK SYMBOLICZNY: {rel}")
                continue
            if not path.is_file():
                continue
            size = path.stat().st_size
            if size != expected_size:
                errors.append(f"ZŁY ROZMIAR: {rel} ({size}, oczekiwano {expected_size})")
                continue
            if sha256_file(path) != expected_digest:
                errors.append(f"ZŁA SUMA SHA-256: {rel}")
        except Exception as exc:
            errors.append(f"BŁĄD ODCZYTU: {rel} ({exc})")

    if errors:
        report = "PACZKA USZKODZONA LUB ZMIENIONA\n\n" + "\n".join(f"- {error}" for error in errors) + "\n"
        report_error = save_result_best_effort(report)
        print("\nNIEPOWODZENIE: paczka nie przeszła weryfikacji.")
        for error in errors:
            print(f"- {error}")
        if report_error:
            print(f"\nUWAGA: nie udało się zapisać raportu: {report_error}")
        else:
            print(f"\nRaport: {RESULT}")
        return 1

    report = f"PACZKA POPRAWNA\nSprawdzono plików: {len(entries)}\n"
    report_error = save_result_best_effort(report)
    print(f"\nOK: paczka poprawna. Sprawdzono plików: {len(entries)}")
    if report_error:
        print(f"UWAGA: wynik jest poprawny, ale nie udało się zapisać raportu: {report_error}")
    else:
        print(f"Raport: {RESULT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""

        verifier_ps1_code = r"""$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Manifest = Join-Path $Root "MANIFEST_SHA256.txt"
$Result = Join-Path $Root "WERYFIKACJA_WYNIK.txt"

function Save-ResultBestEffort([string]$Text) {
    try {
        $tmp = Join-Path $Root (".WERYFIKACJA_{0}.tmp" -f [Guid]::NewGuid().ToString("N"))
        [System.IO.File]::WriteAllText($tmp, $Text, [System.Text.UTF8Encoding]::new($false))
        Move-Item -LiteralPath $tmp -Destination $Result -Force
        return $null
    } catch {
        if ($tmp -and (Test-Path -LiteralPath $tmp)) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
        return $_.Exception.Message
    }
}

function Normalize-SafeRelativePath([string]$RelText) {
    $rel = $RelText.Trim()
    if ([string]::IsNullOrWhiteSpace($rel) -or $rel.Contains("\")) { throw "Nieprawidłowa ścieżka w manifeście: $RelText" }
    if ([System.IO.Path]::IsPathRooted($rel)) { throw "Niebezpieczna ścieżka absolutna w manifeście: $rel" }
    $parts = $rel.Split('/')
    if ($parts | Where-Object { $_ -eq "" -or $_ -eq "." -or $_ -eq ".." }) { throw "Niebezpieczna ścieżka w manifeście: $rel" }
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $Root ($parts -join [System.IO.Path]::DirectorySeparatorChar)))
    $rootFull = [System.IO.Path]::GetFullPath($Root).TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
    if (-not $candidate.StartsWith($rootFull, [System.StringComparison]::OrdinalIgnoreCase)) { throw "Ścieżka wychodzi poza folder paczki: $rel" }
    return [PSCustomObject]@{ Rel = ($parts -join '/'); Full = $candidate }
}

Write-Host "CaseLab 3D - weryfikacja integralności paczki"
Write-Host "Folder: $Root"

try {
    if (-not (Test-Path -LiteralPath $Manifest -PathType Leaf)) { throw "Brak pliku MANIFEST_SHA256.txt" }
    $lines = [System.IO.File]::ReadAllLines($Manifest, [System.Text.Encoding]::UTF8)
    $entries = @()
    $seen = @{}
    $inEntries = $false
    for ($i = 0; $i -lt $lines.Length; $i++) {
        $line = $lines[$i]
        if ($line -eq "SHA256  ROZMIAR  PLIK") {
            if ($inEntries) { throw "Manifest zawiera powtórzony nagłówek listy plików" }
            $inEntries = $true
            continue
        }
        if (-not $inEntries -or [string]::IsNullOrWhiteSpace($line)) { continue }
        $parts = $line -split '  ', 3
        if ($parts.Count -ne 3) { throw "Nieprawidłowy wiersz manifestu $($i + 1): $line" }
        $digest = $parts[0]
        [long]$size = 0
        if ($digest -notmatch '^[0-9a-fA-F]{64}$') { throw "Nieprawidłowa suma SHA-256 w wierszu $($i + 1)" }
        if (-not [long]::TryParse($parts[1], [ref]$size) -or $size -lt 0) { throw "Nieprawidłowy rozmiar w wierszu $($i + 1)" }
        $safe = Normalize-SafeRelativePath $parts[2]
        $key = $safe.Rel.ToLowerInvariant()
        if ($seen.ContainsKey($key)) { throw "Powtórzona ścieżka w manifeście: $($safe.Rel)" }
        $seen[$key] = $true
        $entries += [PSCustomObject]@{ Rel = $safe.Rel; Full = $safe.Full; Size = $size; Hash = $digest.ToLowerInvariant() }
    }
    if (-not $inEntries) { throw "Brak nagłówka listy plików w manifeście" }
    if ($entries.Count -eq 0) { throw "Manifest nie zawiera listy plików" }
} catch {
    Write-Host "`nBŁĄD MANIFESTU: $($_.Exception.Message)" -ForegroundColor Red
    exit 2
}

$errors = [System.Collections.Generic.List[string]]::new()
$actual = @{}
Get-ChildItem -LiteralPath $Root -File -Recurse -Force | ForEach-Object {
    $full = $_.FullName
    $rel = $full.Substring($Root.Length).TrimStart('\','/') -replace '\\','/'
    if ($rel -eq "MANIFEST_SHA256.txt" -or $rel -eq "WERYFIKACJA_WYNIK.txt") { return }
    if ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { $errors.Add("NIEDOZWOLONY LINK/REPARSE POINT: $rel"); return }
    if ($_.Name.Contains(".tmp")) { $errors.Add("POZOSTAŁY PLIK TYMCZASOWY: $rel"); return }
    $actual[$rel.ToLowerInvariant()] = $rel
}

$expected = @{}
foreach ($entry in $entries) { $expected[$entry.Rel.ToLowerInvariant()] = $entry.Rel }
foreach ($key in $expected.Keys) { if (-not $actual.ContainsKey($key)) { $errors.Add("BRAK: $($expected[$key])") } }
foreach ($key in $actual.Keys) { if (-not $expected.ContainsKey($key)) { $errors.Add("NIEUJĘTY W MANIFEŚCIE: $($actual[$key])") } }

foreach ($entry in $entries) {
    try {
        if (-not (Test-Path -LiteralPath $entry.Full -PathType Leaf)) { continue }
        $item = Get-Item -LiteralPath $entry.Full -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { $errors.Add("NIEDOZWOLONY LINK/REPARSE POINT: $($entry.Rel)"); continue }
        if ($item.Length -ne $entry.Size) { $errors.Add("ZŁY ROZMIAR: $($entry.Rel) ($($item.Length), oczekiwano $($entry.Size))"); continue }
        $hash = (Get-FileHash -LiteralPath $entry.Full -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($hash -ne $entry.Hash) { $errors.Add("ZŁA SUMA SHA-256: $($entry.Rel)") }
    } catch { $errors.Add("BŁĄD ODCZYTU: $($entry.Rel) ($($_.Exception.Message))") }
}

if ($errors.Count -gt 0) {
    $report = "PACZKA USZKODZONA LUB ZMIENIONA`r`n`r`n" + (($errors | ForEach-Object { "- $_" }) -join "`r`n") + "`r`n"
    $reportError = Save-ResultBestEffort $report
    Write-Host "`nNIEPOWODZENIE: paczka nie przeszła weryfikacji." -ForegroundColor Red
    $errors | ForEach-Object { Write-Host "- $_" }
    if ($reportError) { Write-Host "`nUWAGA: nie udało się zapisać raportu: $reportError" } else { Write-Host "`nRaport: $Result" }
    exit 1
}

$report = "PACZKA POPRAWNA`r`nSprawdzono plików: $($entries.Count)`r`n"
$reportError = Save-ResultBestEffort $report
Write-Host "`nOK: paczka poprawna. Sprawdzono plików: $($entries.Count)" -ForegroundColor Green
if ($reportError) { Write-Host "UWAGA: wynik jest poprawny, ale nie udało się zapisać raportu: $reportError" } else { Write-Host "Raport: $Result" }
exit 0
"""

        verifier_bat_text = r"""@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        py -3 "WERYFIKUJ_PACZKE.py"
        goto :done
    )
)

where python >nul 2>&1
if %errorlevel%==0 (
    python --version >nul 2>&1
    if not errorlevel 1 (
        python "WERYFIKUJ_PACZKE.py"
        goto :done
    )
)

where powershell >nul 2>&1
if %errorlevel%==0 (
    powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File "WERYFIKUJ_PACZKE.ps1"
    goto :done
)

echo.
echo BLAD: Nie znaleziono Python ani Windows PowerShell.
echo Nie mozna uruchomic weryfikatora paczki.
exit /b 3

:done
set "VERIFY_EXIT=%errorlevel%"
echo.
pause
exit /b %VERIFY_EXIT%
"""
        self._atomic_write_text_file(verifier_py, verifier_code)
        self._atomic_write_text_file(verifier_ps1, verifier_ps1_code)
        self._atomic_write_text_file(verifier_bat, verifier_bat_text)
        return verifier_py, verifier_ps1, verifier_bat
    def _write_print_package_manifest(self, package_dir):
        """Tworzy i weryfikuje manifest SHA-256 wszystkich plików paczki."""
        package_dir = Path(package_dir)
        manifest_path = package_dir / "MANIFEST_SHA256.txt"
        excluded = {manifest_path.name}
        files = sorted(
            p for p in package_dir.rglob("*")
            if p.is_file() and p.name not in excluded and ".tmp" not in p.name
        )
        if not files:
            raise RuntimeError("Paczka nie zawiera plików do objęcia manifestem.")

        entries = []
        for path in files:
            size = path.stat().st_size
            if size <= 0:
                raise RuntimeError(f"Pusty plik w paczce: {path.relative_to(package_dir)}")
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            entries.append((path.relative_to(package_dir).as_posix(), size, digest.hexdigest()))

        lines = [
            "CaseLab 3D - manifest integralności paczki do druku",
            f"Wersja: {APP_VERSION_LABEL}",
            f"Utworzono: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Liczba plików: {len(entries)}",
            "",
            "SHA256  ROZMIAR  PLIK",
        ]
        lines.extend(f"{digest}  {size}  {rel}" for rel, size, digest in entries)
        self._atomic_write_text_file(manifest_path, "\n".join(lines) + "\n")

        # Kontrola po zapisie: ponownie obliczamy skróty wszystkich pozycji.
        for rel, expected_size, expected_digest in entries:
            path = package_dir / Path(rel)
            if not path.exists() or path.stat().st_size != expected_size:
                raise RuntimeError(f"Plik zmienił rozmiar podczas finalizacji: {rel}")
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != expected_digest:
                raise RuntimeError(f"Niezgodna suma SHA-256 po finalizacji: {rel}")
        return manifest_path, entries
    def write_print_package_readme(self, package_dir, params, stl_ok, stl_failed, png_ok, png_failed, html_path, zip_path, project_path, audit_paths=None, validation_paths=None, validation_info=None):
        """FIX173: zapisuje prosty README_DRUK.txt do paczki projektu."""
        try:
            lines = []
            lines.append("CaseLab 3D - paczka projektu do druku")
            lines.append("=" * 44)
            lines.append("")
            lines.append(f"Data utworzenia: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            lines.append(f"Wersja programu: {APP_VERSION_LABEL}")
            lines.append(f"Nazwa projektu: {self.safe_project_file_stem()}")
            lines.append("")
            lines.append("Podstawowe parametry:")
            for key, label in [
                ("case_shape", "Kształt"),
                ("case_w", "Szerokość"),
                ("case_l", "Długość"),
                ("case_h", "Wysokość dołu"),
                ("lid_th", "Grubość pokrywki"),
                ("wall_front", "Ściana przód"),
                ("wall_back", "Ściana tył"),
                ("wall_left", "Ściana lewa"),
                ("wall_right", "Ściana prawa"),
            ]:
                try:
                    lines.append(f"- {label}: {params.get(key)}")
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            lines.append("")
            lines.append("Pliki STL:")
            if stl_ok:
                for path in stl_ok:
                    lines.append(f"- OK: STL/{Path(path).name}")
            if stl_failed:
                lines.append("")
                lines.append("Nieudane STL:")
                for mode, err in stl_failed:
                    lines.append(f"- {mode}: {err}")

            lines.append("")
            lines.append("Pliki PNG:")
            if png_ok:
                for path in png_ok:
                    lines.append(f"- OK: PNG/{Path(path).name}")
            if png_failed:
                lines.append("")
                lines.append("Nieudane PNG:")
                for mode, err in png_failed:
                    lines.append(f"- {mode}: {err}")

            lines.append("")
            lines.append("Dodatkowe pliki:")
            if html_path:
                lines.append(f"- Galeria HTML: PNG/{Path(html_path).name}")
            if zip_path:
                lines.append(f"- ZIP galerii: {Path(zip_path).name}")
            if project_path:
                lines.append(f"- Projekt JSON: PROJECT/{Path(project_path).name}")
            if audit_paths:
                lines.append("")
                lines.append("Raporty i dokumentacja projektu:")
                for path in audit_paths:
                    try:
                        lines.append(f"- REPORTS/{Path(path).name}")
                    except Exception:
                        _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

            lines.append("")
            lines.append("Walidacja geometrii:")
            if validation_info:
                counts = validation_info.get("counts", {})
                lines.append(f"- Status: {validation_info.get('status', 'BRAK DANYCH')}")
                lines.append(
                    f"- Wyniki: OK={counts.get('OK', 0)}, "
                    f"UWAGA={counts.get('UWAGA', 0)}, BŁĄD={counts.get('BŁĄD', 0)}"
                )
                lines.append(f"- Aktualna dla projektu: {'TAK' if validation_info.get('current') else 'NIE'}")
                if validation_info.get("created_at"):
                    lines.append(f"- Wykonano: {validation_info.get('created_at')}")
            if validation_paths:
                for path in validation_paths:
                    lines.append(f"- Certyfikat: REPORTS/{Path(path).name}")

            lines.append("")
            lines.append("Uwaga przed drukiem:")
            lines.append("- Sprawdź wymiary w slicerze przed drukiem.")
            lines.append("- Przy obudowach technicznych najpierw drukuj próbkę lub fragment.")
            lines.append("- Zwróć uwagę na tolerancje, orientację druku i podpory.")
            lines.append("- Pliki SCAD są zapisane w folderze SCAD jako materiał techniczny.")
            lines.append("")

            readme_path = Path(package_dir, "README_DRUK.txt")
            self._atomic_write_text_file(readme_path, "\n".join(lines) + "\n")
            return readme_path
        except Exception as e:
            self.write_log(f"UWAGA: nie udało się zapisać README_DRUK.txt: {e}")
            return None
    def _terminate_export_process(self, process):
        """Kończy proces i całe drzewo przez wspólny kontrakt R2.3."""
        if process is None:
            return
        try:
            if process.poll() is None:
                self.scad_process_runner.terminate_process_tree(process)
        except Exception:
            try:
                process.kill()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

    def _request_print_export_cancel(self):
        """Zgłasza anulowanie i bezpiecznie zatrzymuje aktualny proces OpenSCAD."""
        state = getattr(self, "_print_progress_state", None)
        if not state or state.get("cancel_requested"):
            return
        state["cancel_requested"] = True
        try:
            state["cancel_button"].configure(state="disabled", text="Anulowanie...")
            state["activity_var"].set("Zatrzymywanie bieżącego procesu OpenSCAD...")
            state["detail_var"].set("Anulowanie operacji. Trwa bezpieczne kończenie procesu.")
            state["window"].update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        process = state.get("current_process")
        if process is not None and process.poll() is None:
            self._terminate_export_process(process)
        # W1745O7: cache dokładnych STL może renderować dwa procesy równolegle.
        try:
            lock = getattr(self, "_exact_cache_process_lock", None)
            if lock is not None:
                with lock:
                    procs = list(getattr(self, "_exact_cache_processes", set()))
            else:
                procs = list(getattr(self, "_exact_cache_processes", set()))
            for proc in procs:
                try:
                    if proc is not None and proc.poll() is None:
                        self._terminate_export_process(proc)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    def _set_print_progress(self, title=None, detail=None, current=None, total=None):
        """Aktualizuje modalne okno postępu paczki do druku."""
        state = getattr(self, "_print_progress_state", None)
        if not state:
            return
        try:
            if title is not None:
                state["title_var"].set(str(title))
            if detail is not None:
                state["detail_var"].set(str(detail))
            if current is not None and total:
                current_i = max(0, int(current))
                total_i = max(1, int(total))
                state["count_var"].set(f"{current_i}/{total_i}")
                state["bar"].configure(mode="determinate", maximum=total_i, value=current_i)
            elif current is None:
                state["bar"].configure(mode="indeterminate")
                try:
                    state["bar"].start(12)
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            state["window"].update_idletasks()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    def _run_process_with_print_progress(self, cmd, timeout=None, stage_text="OpenSCAD renderuje..."):
        """Uruchamia OpenSCAD przez wspólny tree-safe boundary R2.3."""
        state = getattr(self, "_print_progress_state", None)
        started = time.monotonic()
        holder = {"process": None}

        def cancelled():
            return bool(state and state.get("cancel_requested"))

        def on_start(process):
            holder["process"] = process
            if state:
                state["current_process"] = process

        def on_finish():
            process = holder.get("process")
            if state and state.get("current_process") is process:
                state["current_process"] = None

        def on_poll(_process, process_elapsed):
            total_elapsed = time.monotonic() - (state.get("started", started) if state else started)
            if state:
                try:
                    state["elapsed_var"].set(
                        f"Całość: {int(total_elapsed // 60):02d}:{int(total_elapsed % 60):02d} | "
                        f"Etap: {int(process_elapsed // 60):02d}:{int(process_elapsed % 60):02d}"
                    )
                    state["activity_var"].set(stage_text + (" ." * (int(process_elapsed * 2) % 4)))
                    state["window"].update()
                except self.ui.tk.TclError:
                    pass
            else:
                try:
                    self.update_idletasks()
                except Exception:
                    _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            completed = self.scad_process_runner.run_polled_capture(
                cmd,
                timeout=timeout,
                cancel_requested=cancelled,
                poll_interval=0.10,
                on_start=on_start,
                on_poll=on_poll,
                on_finish=on_finish,
            )
        except ProcessCancelledError as exc:
            raise PrintExportCancelled("Eksport anulowany przez użytkownika") from exc

        if state and state.get("cancel_requested"):
            raise PrintExportCancelled("Eksport anulowany przez użytkownika")
        return completed

    def _open_print_package_progress(self):
        win = self.ui.tk.Toplevel(self)
        win.title("CaseLab 3D — przygotowywanie paczki do druku")
        win.geometry("640x250")
        win.resizable(False, False)
        win.transient(self)
        win.protocol("WM_DELETE_WINDOW", self._request_print_export_cancel)

        title_var = self.ui.tk.StringVar(value="Przygotowywanie paczki do druku")
        detail_var = self.ui.tk.StringVar(value="Inicjalizacja...")
        count_var = self.ui.tk.StringVar(value="0/0")
        elapsed_var = self.ui.tk.StringVar(value="Czas: 00:00")
        activity_var = self.ui.tk.StringVar(value="OpenSCAD zostanie uruchomiony za chwilę...")

        frame = self.ui.ttk.Frame(win, padding=18)
        frame.pack(fill="both", expand=True)
        self.ui.tk.Label(frame, textvariable=title_var, font=("Segoe UI", 13, "bold")).pack(anchor="w")
        self.ui.tk.Label(frame, textvariable=detail_var, wraplength=600, justify="left").pack(anchor="w", pady=(10, 8))
        bar = self.ui.ttk.Progressbar(frame, mode="indeterminate", length=590)
        bar.pack(fill="x", pady=(2, 8))
        bar.start(12)
        line = self.ui.tk.Frame(frame)
        line.pack(fill="x")
        self.ui.tk.Label(line, textvariable=count_var).pack(side="left")
        self.ui.tk.Label(line, textvariable=elapsed_var).pack(side="right")
        self.ui.tk.Label(frame, textvariable=activity_var, foreground="#b56a00").pack(anchor="w", pady=(12, 2))
        self.ui.tk.Label(
            frame,
            text="Program jest zablokowany na czas renderowania. Operację można bezpiecznie anulować.",
            wraplength=600,
            justify="left",
        ).pack(anchor="w", pady=(4, 6))
        cancel_button = self.ui.tk.Button(frame, text="Anuluj", command=self._request_print_export_cancel)
        cancel_button.pack(anchor="e")

        win.update_idletasks()
        try:
            x = self.winfo_rootx() + max(0, (self.winfo_width() - win.winfo_width()) // 2)
            y = self.winfo_rooty() + max(0, (self.winfo_height() - win.winfo_height()) // 2)
            win.geometry(f"+{x}+{y}")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            self.configure(cursor="wait")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        win.grab_set()
        try:
            win.focus_force()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        self._print_progress_state = {
            "window": win,
            "title_var": title_var,
            "detail_var": detail_var,
            "count_var": count_var,
            "elapsed_var": elapsed_var,
            "activity_var": activity_var,
            "bar": bar,
            "cancel_button": cancel_button,
            "cancel_requested": False,
            "current_process": None,
            "started": time.monotonic(),
        }
        return win
    def _close_print_package_progress(self):
        state = getattr(self, "_print_progress_state", None)
        self._print_progress_state = None
        try:
            self.configure(cursor="")
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        if state:
            process = state.get("current_process")
            if process is not None and process.poll() is None:
                self._terminate_export_process(process)
            try:
                state["bar"].stop()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                state["window"].grab_release()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                state["window"].destroy()
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
    def generate_print_package_basic(self):
        """Modalna paczka do druku z paskiem postępu i blokadą pulpitu."""
        if getattr(self, "_print_progress_state", None):
            return
        if not self.ensure_export_preflight("Paczka do druku"):
            return
        if not self.ensure_export_state_unchanged("Paczka do druku"):
            return
        self._active_print_package_staging = None
        self._active_print_package_final = None
        self._open_print_package_progress()
        try:
            self._generate_print_package_basic_impl()
        except PrintExportCancelled:
            staging = getattr(self, "_active_print_package_staging", None)
            final_base = getattr(self, "_active_print_package_final", None)
            cancelled_path = None
            if staging and Path(staging).exists():
                try:
                    cancelled_path = self._unique_package_path(
                        Path(final_base).with_name(Path(final_base).name + "_ANULOWANA")
                    )
                    self.fs.store_text(Path(staging, "PACZKA_ANULOWANA.txt"), "Generowanie paczki zostało anulowane przez użytkownika.\n"
                        "Folder może zawierać wyłącznie pliki utworzone przed anulowaniem.\n", encoding="utf-8")
                    self.fs.replace(staging, cancelled_path)
                    self.write_log(f"INFO: zachowano anulowaną paczkę: {cancelled_path}")
                except Exception as cancel_error:
                    self.write_log(f"UWAGA: nie udało się zabezpieczyć anulowanej paczki: {cancel_error}")
            msg = "Generowanie paczki zostało anulowane."
            if cancelled_path:
                msg += f"\n\nCzęściowe pliki zapisano diagnostycznie w:\n{cancelled_path}"
            self.ui.messagebox.showinfo("Paczka do druku", msg)
        except Exception as e:
            self.log_exception("generate_print_package_basic", e)
            staging = getattr(self, "_active_print_package_staging", None)
            final_base = getattr(self, "_active_print_package_final", None)
            if staging and Path(staging).exists():
                try:
                    interrupted = self._unique_package_path(
                        Path(final_base).with_name(Path(final_base).name + "_PRZERWANA")
                    )
                    self.fs.store_text(Path(staging, "PACZKA_PRZERWANA.txt"), "Generowanie paczki zostało przerwane przez nieoczekiwany błąd.\n"
                        f"Błąd: {e}\n", encoding="utf-8")
                    self.fs.replace(staging, interrupted)
                    self.write_log(f"UWAGA: zachowano przerwaną paczkę diagnostyczną: {interrupted}")
                except Exception as cleanup_error:
                    self.write_log(f"UWAGA: nie udało się zabezpieczyć folderu roboczego paczki: {cleanup_error}")
            self.ui.messagebox.showerror("Paczka do druku", f"Generowanie paczki zostało przerwane.\n\n{e}")
        finally:
            self._active_print_package_staging = None
            self._active_print_package_final = None
            self._close_print_package_progress()
    def _generate_print_package_basic_impl(self):
        """FIX173: generuje kompletny folder projektu do druku.

        Tworzy:
        - STL/
        - PNG/
        - SCAD/
        - PROJECT/
        - galerię HTML w folderze PNG
        - ZIP galerii PNG/HTML
        - README_DRUK.txt
        """
        try:
            self.save_app_config()
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            params = self.read_params()
        except Exception as e:
            self.ui.messagebox.showerror("Paczka do druku", f"Błąd parametrów projektu.\n\n{e}")
            self.write_log(f"BŁĄD paczki do druku - parametry: {e}")
            return

        try:
            self.get_openscad_executable()
        except Exception as e:
            self.ui.messagebox.showwarning(
                "Brak OpenSCAD",
                str(e) + "\n\nPaczka do druku wymaga OpenSCAD do wygenerowania STL i PNG."
            )
            self.write_log(f"UWAGA: paczka do druku bez OpenSCAD niemożliwa: {e}")
            return

        base_name = self.safe_project_file_stem()
        # FIX278W68: mikrosekundy + kontrola istnienia eliminują kolizję nazw.
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        final_package_dir = self._unique_package_path(
            self.get_output_dir() / f"{base_name}_PRINT_PACKAGE_{stamp}"
        )
        # Całość powstaje w osobnym folderze roboczym. Dopiero po zakończeniu
        # folder jest atomowo publikowany jako gotowa albo jawnie niepełna paczka.
        package_dir = self._unique_package_path(
            final_package_dir.with_name(f".{final_package_dir.name}.building_{os.getpid()}")
        )
        self._active_print_package_staging = package_dir
        self._active_print_package_final = final_package_dir
        stl_dir = package_dir / "STL"
        png_dir = package_dir / "PNG"
        scad_dir = package_dir / "SCAD"
        project_dir = package_dir / "PROJECT"
        reports_dir = package_dir / "REPORTS"

        for folder in [stl_dir, png_dir, scad_dir, project_dir, reports_dir]:
            self.fs.ensure_dir(folder, parents=True, exist_ok=True)

        img_w, img_h = self.get_png_preview_imgsize()
        export_log_lines = []

        def package_log(message):
            line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {message}"
            export_log_lines.append(line)
            try:
                self.write_log(message)
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                self.fs.store_text(package_dir / "EXPORT_LOG.txt", "\n".join(export_log_lines) + "\n", encoding="utf-8")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        openscad_timeout_s = 900

        self._set_print_progress(detail="Zapisywanie projektu i raportu audytu...", current=0, total=max(1, len(self.get_print_part_modes(params))))

        # 1. Zapis kompletnego, przenośnego projektu wraz z zasobami.
        # FIX278W55: wcześniejsza paczka zapisywała wyłącznie surowy JSON.
        # Względna ścieżka obrazu PCB mogła wskazywać poza folder paczki,
        # przez co po przeniesieniu PROJECT na inny komputer obraz znikał.
        project_path = project_dir / f"{base_name}.caselab.json"
        try:
            project_data = self.get_clean_project_params()
            project_data["_app_version"] = APP_VERSION
            project_data["_app_version_label"] = APP_VERSION_LABEL
            project_data["_print_package_saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Kopiuje obraz PCB do PROJECT/<nazwa>_assets i przepisuje ścieżkę
            # względem pliku projektu. update_ui=False chroni aktualnie otwarty
            # projekt przed zmianą ścieżki obrazu podczas generowania paczki.
            project_data = self.prepare_project_assets_for_save(
                project_data, project_path, update_ui=False
            )

            # Taki sam bezpieczny zapis jak dla zwykłego projektu i wariantu.
            self._atomic_write_json_file(project_path, project_data)

            asset_note = ""
            if bool(project_data.get("pcb_image_enabled", False)):
                raw_asset = str(project_data.get("pcb_image_path", "") or "").strip()
                if raw_asset:
                    asset_path = (project_path.parent / raw_asset).resolve()
                    if asset_path.exists() and asset_path.is_file():
                        asset_note = f" + zasób PCB: {raw_asset}"
                    else:
                        package_log(
                            "UWAGA: PROJECT zapisano, ale nie znaleziono skopiowanego "
                            f"obrazu PCB: {asset_path}"
                        )
            package_log(f"OK: zapisano przenośny PROJECT: {project_path.name}{asset_note}")
        except Exception as e:
            project_path = None
            package_log(f"UWAGA: paczka do druku - nie udało się zapisać kompletnego PROJECT: {e}")

        # 1B. Raport audytu. Jeśli audyt nie był jeszcze uruchomiony w tej sesji,
        # paczka wykonuje go automatycznie w trybie cichym, bez otwierania popupu.
        audit_paths = []
        audit_text = str(getattr(self, "_last_audit_report_text", "") or "").strip()
        if not audit_text:
            try:
                self.write_log("Paczka do druku: uruchamiam audyt automatycznie do raportu REPORTS.")
                audit_text = str(self.run_project_audit_log(show_popup=False, show_panel=False, force=True) or "").strip()
            except Exception as e:
                self.write_log(f"UWAGA: paczka do druku - automatyczny audyt nieudany: {e}")
                audit_text = str(getattr(self, "_last_audit_report_text", "") or "").strip()
        if audit_text:
            try:
                txt_path, html_report_path = self.write_audit_report_files(audit_text, report_dir=reports_dir, base_name=base_name)
                audit_paths = [p for p in [txt_path, html_report_path] if p]
                if audit_paths:
                    package_log("OK: paczka do druku - dodano raport audytu do folderu REPORTS.")
            except Exception as e:
                package_log(f"UWAGA: paczka do druku - raport audytu nieudany: {e}")
        else:
            try:
                note_path = reports_dir / "BRAK_AUDYTU.txt"
                self.fs.store_text(note_path, "Nie udało się utworzyć automatycznego raportu audytu przed paczką.\n"
                    "Kliknij Audyt ręcznie, sprawdź ostrzeżenia, a potem ponownie utwórz paczkę.\n", encoding="utf-8")
                audit_paths = [note_path]
                package_log("INFO: paczka do druku - brak raportu audytu, dodano notatkę w REPORTS.")
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        # 1C. Dokumentacja wydania: dokładny SHA-256 projektu, walidacja złożenia
        # oraz lista ostrzeżeń potwierdzonych fizycznym wydrukiem.
        documentation_paths = []
        documentation_error = None
        try:
            documentation_paths, release_data, _release_text = self._write_project_release_documentation(
                reports_dir, params=params, base_name=base_name
            )
            audit_paths.extend(documentation_paths)
            package_log(
                f"OK: dokumentacja wydania projektu: {release_data.get('release_status')} "
                f"SHA-256={str(release_data.get('project_sha256', ''))[:16]}..."
            )
        except Exception as e:
            documentation_error = str(e)
            package_log(f"BŁĄD: nie udało się utworzyć dokumentacji wydania: {e}")

        # W640: certyfikat aktualnej walidacji geometrii do paczki do druku.
        validation_paths = []
        validation_info = build_validation_certificate(
            getattr(self, "_last_geometry_validation_cache", None),
            self._print_planner_current_fingerprint(),
            app_version=APP_VERSION_LABEL,
            project_name=base_name,
        )
        try:
            validation_txt = reports_dir / "CERTYFIKAT_WALIDACJI_GEOMETRII.txt"
            validation_json = reports_dir / "CERTYFIKAT_WALIDACJI_GEOMETRII.json"
            self._atomic_write_text_file(validation_txt, validation_info["text"])
            self._atomic_write_json_file(validation_json, validation_info["data"])
            validation_paths = [validation_txt, validation_json]
            package_log(
                f"Walidacja geometrii: {validation_info['status']} "
                f"(OK={validation_info['counts']['OK']}, "
                f"UWAGA={validation_info['counts']['UWAGA']}, "
                f"BŁĄD={validation_info['counts']['BŁĄD']})."
            )
        except Exception as e:
            validation_paths = []
            validation_info = dict(validation_info)
            validation_info["status"] = "BRAK CERTYFIKATU"
            validation_info["package_ready"] = False
            package_log(f"BŁĄD: nie udało się zapisać certyfikatu walidacji geometrii: {e}")

        # 2. Generowanie STL i SCAD.
        stl_ok = []
        stl_verified_items = []
        stl_failed = []
        try:
            part_modes = self.get_print_part_modes(params)
        except Exception:
            part_modes = [("body", "obudowa_dol"), ("lid", "pokrywka")]

        try:
            openscad = self.get_openscad_executable()
        except Exception as e:
            openscad = None
            stl_failed.append(("openscad", str(e)))

        package_log("=== PACZKA DO DRUKU: STL ===")
        package_log("Części STL: " + ", ".join(f"{mode}/{label}" for mode, label in part_modes))
        total_steps = len(part_modes)
        for part_index, (mode, label) in enumerate(part_modes, start=1):
            try:
                scad_code = self.project_controller.generate_scad(params, mode)
                scad_path = scad_dir / f"{base_name}_{label}.scad"
                stl_path = stl_dir / f"{base_name}_{label}.stl"
                self.fs.store_text(scad_path, scad_code, encoding="utf-8")
                package_log(f"SCAD: {mode} -> {scad_path.name}")

                # Z112: half_upper TEST3 w paczce do druku ma być dokładnie tą
                # samą zatwierdzoną bryłą BACK-FLUSH co pojedynczy eksport LID.
                # Kopiujemy STL 1:1 zamiast przepuszczać import przez OpenSCAD.
                _z112_copied_reference = False
                if mode == "half_upper" and approved_test3_half_upper_reference_available(params):
                    _z112_ref = bundled_resource_path("reference_geometry", "TEST3_HALF_UPPER_BACK_FLUSH_Z112.stl")
                    if Path(_z112_ref).is_file():
                        io_fs.copy_metadata(_z112_ref, stl_path)
                        _z112_copied_reference = True
                        package_log(f"Z112 BACK-FLUSH 1:1: {mode} -> {stl_path.name}")

                if _z112_copied_reference:
                    class _Z112CopyResult:
                        returncode = 0
                        stderr = ""
                        stdout = "Z112 exact reference copy"
                    result = _Z112CopyResult()
                else:
                    cmd = [openscad, "-o", str(stl_path), str(scad_path)]
                    self._set_print_progress(detail=f"Renderowanie STL: {label} ({mode})", current=part_index, total=total_steps)
                    result = self._run_process_with_print_progress(
                        cmd,
                        timeout=openscad_timeout_s,
                        stage_text=f"OpenSCAD renderuje STL: {label}"
                    )
                valid_stl, validation_error = self._validate_stl_file(stl_path)
                if result.returncode == 0 and valid_stl:
                    stl_ok.append(stl_path)
                    stl_verified_items.append({"mode": mode, "label": label, "path": str(stl_path)})
                    package_log(f"OK: paczka do druku STL: {mode} -> {stl_path.resolve()}")
                else:
                    err = (result.stderr or result.stdout or validation_error or "OpenSCAD nie utworzył poprawnego STL")[:1200]
                    stl_failed.append((mode, err))
                    package_log(f"BŁĄD: paczka do druku STL {mode}: {err}")
            except subprocess.TimeoutExpired:
                msg = f"OpenSCAD przekroczył limit {openscad_timeout_s} s"
                stl_failed.append((mode, msg))
                package_log(f"BŁĄD: paczka do druku STL {mode}: {msg}")
            except PrintExportCancelled:
                raise
            except Exception as e:
                stl_failed.append((mode, str(e)))
                package_log(f"BŁĄD: paczka do druku STL {mode}: {e}")

        # W650: porównanie STL paczki z dokładnymi STL analizowanymi podczas walidacji.
        stl_provenance = compare_package_stls(
            getattr(self, "_last_geometry_validation_cache", None),
            stl_verified_items,
        )
        validation_info = dict(validation_info)
        validation_info["stl_provenance"] = stl_provenance
        validation_info["package_ready"] = bool(validation_info.get("package_ready")) and bool(stl_provenance.get("ready"))
        validation_info["data"] = dict(validation_info.get("data") or {})
        validation_info["data"]["stl_provenance"] = stl_provenance
        validation_info["data"]["package_ready"] = validation_info["package_ready"]
        provenance_lines = ["", "ZGODNOŚĆ STL PACZKI Z WALIDACJĄ", "-" * 58, f"Status: {stl_provenance.get('status')}"]
        for row in stl_provenance.get("parts") or []:
            provenance_lines.append(
                f"[{row.get('status')}] {row.get('label')} ({row.get('mode')}) — "
                f"geometria walidacji={str(row.get('expected_geometry_sha256') or 'brak')[:16]}..., "
                f"geometria paczki={str(row.get('actual_geometry_sha256') or 'brak')[:16]}..., "
                f"bajty={'TAK' if row.get('raw_bytes_match') else 'NIE'}"
            )
        validation_info["text"] = str(validation_info.get("text") or "").rstrip() + "\n" + "\n".join(provenance_lines) + "\n"
        try:
            if validation_paths:
                self._atomic_write_text_file(validation_paths[0], validation_info["text"])
                self._atomic_write_json_file(validation_paths[1], validation_info["data"])
            package_log(f"Zgodność STL z walidacją: {stl_provenance.get('status')}.")
        except Exception as e:
            validation_info["package_ready"] = False
            package_log(f"BŁĄD: nie udało się uzupełnić certyfikatu o zgodność STL: {e}")

        # 3. Generowanie PNG, z zachowaniem dobrego zestawu z FIX171M.
        if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")):
            png_modes = [("assembly", "calosc"), ("half_lower", "polowka_dolna"), ("half_upper", "polowka_gorna")]
        else:
            png_modes = [("assembly", "calosc"), ("body", "dol"), ("lid", "pokrywka")]
        try:
            if bool(params.get("front_panel_enabled", False)):
                png_modes.append(("panel_front", "panel_przod"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if bool(params.get("back_panel_enabled", False)):
                png_modes.append(("panel_back", "panel_tyl"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if fixed_display_clamp_active(params):
                png_modes.append(("display_clamp", "oslona_wyswietlacza"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if bool(params.get("battery_lipo_enabled", False)) and bool(params.get("battery_lipo_hatch_enabled", False)):
                png_modes.append(("battery_cover", "klapka_baterii"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        png_ok = []
        png_failed = []
        png_total = max(1, len(png_modes) + 2)
        for png_index, (mode, label) in enumerate(png_modes, start=1):
            self._set_print_progress(detail=f"Renderowanie podglądu PNG: {label} ({mode})", current=png_index, total=png_total)
            try:
                scad_code = self.project_controller.generate_scad(params, mode)
                scad_path = scad_dir / f"{base_name}_{label}_png.scad"
                png_path = png_dir / f"{base_name}_{label}_preview.png"
                self.fs.store_text(scad_path, scad_code, encoding="utf-8")

                ok, err = self.run_openscad_png_preview(scad_path, png_path, img_w, img_h)
                if ok:
                    png_ok.append(png_path)
                    package_log(f"OK: paczka do druku PNG: {mode} -> {png_path.resolve()}")
                else:
                    png_failed.append((mode, err))
                    package_log(f"BŁĄD: paczka do druku PNG {mode}: {err}")
            except PrintExportCancelled:
                raise
            except Exception as e:
                png_failed.append((mode, str(e)))
                package_log(f"BŁĄD: paczka do druku PNG {mode}: {e}")

        self._set_print_progress(detail="Renderowanie widoku pokrywki od środka...", current=len(png_modes)+1, total=png_total)

        # 4. Pokrywka od środka przez wrapper SCAD, tak jak w FIX171M.
        try:
            lid_src_scad_path = scad_dir / f"{base_name}_pokrywka_srodek_src.scad"
            self.fs.store_text(lid_src_scad_path, self.project_controller.generate_scad(params, "lid"), encoding="utf-8")

            lid_inside_wrapper_path = scad_dir / f"{base_name}_pokrywka_srodek.scad"
            wrapper_code = (
                "// FIX173: wrapper dla widoku pokrywki od środka\n"
                f"use <{lid_src_scad_path.name}>;\n\n"
                "rotate([180,0,0]) lid();\n"
            )
            self.fs.store_text(lid_inside_wrapper_path, wrapper_code, encoding="utf-8")

            lid_inside_png_path = png_dir / f"{base_name}_pokrywka_srodek_preview.png"
            ok, err = self.run_openscad_png_preview(lid_inside_wrapper_path, lid_inside_png_path, img_w, img_h)
            if ok:
                png_ok.append(lid_inside_png_path)
                package_log(f"OK: paczka do druku PNG: pokrywka_srodek -> {lid_inside_png_path.resolve()}")
            else:
                png_failed.append(("pokrywka_srodek", err))
                package_log(f"BŁĄD: paczka do druku PNG pokrywka_srodek: {err}")
        except PrintExportCancelled:
            # FIX278W71: anulowanie nie może zostać potraktowane jak zwykły błąd PNG.
            # Przerywamy całą paczkę, aby nie uruchamiać galerii, ZIP ani publikacji jako NIEPEŁNA.
            raise
        except Exception as e:
            png_failed.append(("pokrywka_srodek", str(e)))
            package_log(f"BŁĄD: paczka do druku PNG pokrywka_srodek: {e}")

        self._set_print_progress(detail="Renderowanie dodatkowych widoków całej obudowy...", current=len(png_modes)+2, total=png_total)

        # FIX179: dodatkowe widoki całej obudowy z każdej strony także w paczce do druku.
        try:
            side_ok, side_failed = self.generate_assembly_side_png_views(
                params=params,
                output_dir=png_dir,
                base_name=base_name,
                img_w=img_w,
                img_h=img_h,
                scad_dir=scad_dir,
                log_prefix="paczka do druku PNG"
            )
            png_ok.extend(side_ok)
            png_failed.extend(side_failed)
        except PrintExportCancelled:
            # FIX278W71: propagujemy anulowanie z dowolnego dodatkowego widoku bocznego.
            raise
        except Exception as e:
            png_failed.append(("assembly_all_sides", str(e)))
            package_log(f"BŁĄD: paczka do druku PNG assembly_all_sides: {e}")

        self._set_print_progress(detail="Tworzenie galerii HTML i archiwum ZIP...", current=None, total=None)

        # 5. Galeria HTML w folderze PNG.
        html_path = None
        try:
            self.refresh_export_png_list(preferred_path=png_ok[0] if png_ok else None)
            html_path = self.create_png_html_gallery(gallery_dir=png_dir, open_after=False, show_messages=False)
        except Exception as e:
            package_log(f"UWAGA: paczka do druku - galeria HTML nieudana: {e}")

        # 6. ZIP galerii PNG/HTML w katalogu paczki.
        zip_path = None
        zip_error = None
        try:
            zip_path = package_dir / f"{base_name}_PNG_HTML.zip"
            png_files = sorted([p for p in png_dir.glob("*.png") if p.is_file()])
            html_files = sorted([p for p in png_dir.glob("*.html") if p.is_file()])
            file_entries = [(path, path.name) for path in png_files + html_files]
            zip_info = (
                "CaseLab 3D - ZIP galerii PNG/HTML\n"
                f"Projekt: {base_name}\n"
                f"Utworzono: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"PNG: {len(png_files)}\n"
                f"HTML: {len(html_files)}\n"
            )
            self._write_zip_atomic(
                zip_path,
                file_entries,
                [("README_PNG_GALERIA.txt", zip_info)],
            )
        except Exception as e:
            zip_error = str(e)
            zip_path = None
            package_log(f"BŁĄD: paczka do druku - ZIP galerii nieudany: {e}")

        # 7. README główne.
        readme_path = self.write_print_package_readme(
            package_dir=package_dir,
            params=params,
            stl_ok=stl_ok,
            stl_failed=stl_failed,
            png_ok=png_ok,
            png_failed=png_failed,
            html_path=html_path,
            zip_path=zip_path,
            project_path=project_path,
            audit_paths=audit_paths,
            validation_paths=validation_paths,
            validation_info=validation_info,
        )

        # FIX278W75: końcowa kontrola integralności nie ufa wyłącznie listom w pamięci.
        # README i EXPORT_LOG są obowiązkowe, a każdy plik paczki otrzymuje sumę SHA-256.
        export_log_path = package_dir / "EXPORT_LOG.txt"
        package_incomplete = bool(
            stl_failed or png_failed or project_path is None or html_path is None
            or zip_path is None or readme_path is None or documentation_error
            or len(documentation_paths) < 3
            or not bool(validation_info.get("package_ready", False))
            or len(validation_paths) < 2
        )
        integrity_errors = []
        status_path = package_dir / "STATUS_PACZKI.txt"
        verifier_paths = []

        # FIX278W75: status oraz weryfikator są objęte manifestem i mogą być
        # sprawdzone ponownie po skopiowaniu paczki na inny dysk lub komputer.
        try:
            verifier_paths = list(self._write_print_package_verifier(package_dir))
        except Exception as exc:
            integrity_errors.append(f"Nie udało się dodać weryfikatora paczki: {exc}")

        try:
            initial_status = "NIEPEŁNA" if package_incomplete else "GOTOWA"
            self._atomic_write_text_file(
                status_path,
                f"STATUS PACZKI: {initial_status}\n"
                f"Wersja: {APP_VERSION_LABEL}\n"
                f"Utworzono: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Walidacja geometrii: {validation_info.get('status', 'BRAK DANYCH')}\n"
                "Po skopiowaniu na Windows uruchom WERYFIKUJ_PACZKE.bat; na Linux/macOS użyj WERYFIKUJ_PACZKE.py.\n",
            )
        except Exception as exc:
            integrity_errors.append(f"Nie udało się zapisać STATUS_PACZKI.txt: {exc}")

        if package_incomplete:
            try:
                self._atomic_write_text_file(
                    package_dir / "PACZKA_NIEPELNA.txt",
                    "Paczka została utworzona, ale co najmniej jeden etap zakończył się błędem.\n"
                    "Szczegóły znajdują się w EXPORT_LOG.txt i README_DRUK.txt.\n"
                    + (f"Błąd ZIP galerii: {zip_error}\n" if zip_error else "")
                    + (f"Błąd dokumentacji wydania: {documentation_error}\n" if documentation_error else "")
                    + (
                        f"Walidacja geometrii: {validation_info.get('status', 'BRAK DANYCH')}.\n"
                        if not validation_info.get("package_ready", False) else ""
                    ),
                )
            except Exception as exc:
                integrity_errors.append(f"Nie udało się zapisać PACZKA_NIEPELNA.txt: {exc}")

        published_dir = (
            self._unique_package_path(final_package_dir.with_name(final_package_dir.name + "_NIEPELNA"))
            if package_incomplete else final_package_dir
        )

        # Finalny log zapisujemy przed manifestem. Po utworzeniu manifestu żaden plik
        # objęty sumami kontrolnymi nie jest już modyfikowany.
        try:
            final_log_text = "\n".join(export_log_lines) + "\n"
            final_log_text = final_log_text.replace(str(package_dir), str(published_dir))
            final_log_text += (
                f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} "
                f"INFO: przygotowano publikację paczki: {published_dir.resolve()}\n"
            )
            self._atomic_write_text_file(export_log_path, final_log_text)
        except Exception as exc:
            integrity_errors.append(f"Nie udało się zapisać EXPORT_LOG.txt: {exc}")

        mandatory_paths = [readme_path, export_log_path, project_path, html_path, zip_path, status_path] + list(verifier_paths) + list(documentation_paths) + list(validation_paths) + list(stl_ok) + list(png_ok)
        for path in mandatory_paths:
            if path is None:
                continue
            try:
                path = Path(path)
                if not path.exists() or not path.is_file() or path.stat().st_size <= 0:
                    integrity_errors.append(f"Brak albo pusty plik: {path.relative_to(package_dir)}")
            except Exception as exc:
                integrity_errors.append(f"Nie można sprawdzić pliku {path}: {exc}")

        manifest_path = None
        if not integrity_errors:
            try:
                manifest_path, _manifest_entries = self._write_print_package_manifest(package_dir)
            except Exception as exc:
                integrity_errors.append(f"Manifest integralności: {exc}")

        # Jeżeli kontrola integralności wykryła błąd dopiero na końcu, paczka nie może
        # otrzymać nazwy GOTOWA. Aktualizujemy marker, log i manifest już dla NIEPEŁNEJ.
        if integrity_errors:
            package_incomplete = True
            published_dir = self._unique_package_path(
                final_package_dir.with_name(final_package_dir.name + "_NIEPELNA")
            )
            try:
                marker_text = (
                    "Paczka nie przeszła końcowej kontroli integralności.\n"
                    "Nie używaj jej do druku bez ręcznego sprawdzenia.\n\n"
                    + "\n".join(f"- {item}" for item in integrity_errors) + "\n"
                )
                self._atomic_write_text_file(package_dir / "PACZKA_NIEPELNA.txt", marker_text)
                self._atomic_write_text_file(
                    status_path,
                    f"STATUS PACZKI: NIEPEŁNA\nWersja: {APP_VERSION_LABEL}\n"
                    "Powód: paczka nie przeszła końcowej kontroli integralności.\n"
                    "Szczegóły: PACZKA_NIEPELNA.txt oraz EXPORT_LOG.txt\n",
                )
            except Exception:
                _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
            try:
                final_log_text = "\n".join(export_log_lines) + "\n"
                final_log_text += "BŁĄD KONTROLI INTEGRALNOŚCI:\n" + "\n".join(
                    f"- {item}" for item in integrity_errors
                ) + "\n"
                final_log_text = final_log_text.replace(str(package_dir), str(published_dir))
                self._atomic_write_text_file(export_log_path, final_log_text)
                manifest_path, _manifest_entries = self._write_print_package_manifest(package_dir)
            except Exception as exc:
                manifest_path = None
                self.write_log(f"UWAGA: nie udało się odtworzyć manifestu paczki niepełnej: {exc}")

        old_package_dir = package_dir
        self.fs.replace(old_package_dir, published_dir)
        package_dir = published_dir
        self._active_print_package_staging = None

        stl_ok = [self._remap_package_path(p, old_package_dir, package_dir) for p in stl_ok]
        png_ok = [self._remap_package_path(p, old_package_dir, package_dir) for p in png_ok]
        html_path = self._remap_package_path(html_path, old_package_dir, package_dir) if html_path else None
        zip_path = self._remap_package_path(zip_path, old_package_dir, package_dir) if zip_path else None
        project_path = self._remap_package_path(project_path, old_package_dir, package_dir) if project_path else None
        readme_path = self._remap_package_path(readme_path, old_package_dir, package_dir) if readme_path else None
        manifest_path = self._remap_package_path(manifest_path, old_package_dir, package_dir) if manifest_path else None
        status_path = self._remap_package_path(status_path, old_package_dir, package_dir) if status_path else None
        verifier_paths = [self._remap_package_path(p, old_package_dir, package_dir) for p in verifier_paths]
        audit_paths = [self._remap_package_path(p, old_package_dir, package_dir) for p in (audit_paths or [])]
        validation_paths = [self._remap_package_path(p, old_package_dir, package_dir) for p in (validation_paths or [])]

        # 8. Odświeżenie galerii i otwarcie opublikowanego folderu paczki.
        try:
            if png_ok:
                self.refresh_export_png_list(preferred_path=png_ok[0])
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            webbrowser.open(package_dir.resolve().as_uri())
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        package_status = "NIEPEŁNA — sprawdź raport" if package_incomplete else "GOTOWA"
        summary = (
            f"Utworzono paczkę do druku ({package_status}):\n{package_dir.resolve()}\n\n"
            f"STL OK: {len(stl_ok)}"
        )
        if stl_failed:
            summary += f"\nSTL błędy: {len(stl_failed)}"
        summary += f"\nPNG OK: {len(png_ok)}"
        if png_failed:
            summary += f"\nPNG błędy: {len(png_failed)}"
        if project_path:
            summary += "\nPROJECT: OK"
        else:
            summary += "\nPROJECT: BŁĄD"
        if html_path:
            summary += "\nHTML: OK"
        if zip_path:
            summary += "\nZIP PNG/HTML: OK"
        summary += f"\nWALIDACJA 3D: {validation_info.get('status', 'BRAK DANYCH')}"
        if readme_path:
            summary += "\nREADME: OK"
        else:
            summary += "\nREADME: BŁĄD"
        if manifest_path:
            summary += "\nMANIFEST SHA-256: OK\nWeryfikator: WERYFIKUJ_PACZKE.bat"
        else:
            summary += "\nMANIFEST SHA-256: BŁĄD"

        # Zamykamy modalne okno przed komunikatem końcowym, aby nie blokowało self.ui.messagebox.
        self._close_print_package_progress()

        if package_incomplete:
            self.ui.messagebox.showwarning("Paczka do druku", summary)
        else:
            self.ui.messagebox.showinfo("Paczka do druku", summary)
    def get_print_part_modes(self, params):
        """Zwraca listę części, które mają sens jako osobne STL do druku.

        FIX266: w trybie obudowy dzielonej poziomo klasyczne BODY/LID są
        zastępowane dwiema niezależnymi skorupami: half_lower i half_upper.
        """
        if self.is_two_halves_mode(params.get("shell_construction_mode", "klasyczna BODY + LID")):
            parts = [("half_lower", "polowka_dolna"), ("half_upper", "polowka_gorna")]
        else:
            parts = [("body", "obudowa_dol"), ("lid", "pokrywka")]

        try:
            if bool(params.get("front_panel_enabled", False)):
                parts.append(("panel_front", "panel_przod"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            if bool(params.get("back_panel_enabled", False)):
                parts.append(("panel_back", "panel_tyl"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        try:
            if bool(params.get("lid_display_enabled", False)) and not bool(params.get("tilting_display_enabled", False)) and bool(params.get("lid_display_clamp_enabled", False)):
                parts.append(("display_clamp", "oslona_wyswietlacza"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if bool(params.get("battery_lipo_enabled", False)) and bool(params.get("battery_lipo_hatch_enabled", False)):
                parts.append(("battery_cover", "klapka_baterii"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            _shape = str(params.get("case_shape", "prostokątna") or "prostokątna").strip().lower()
            if bool(params.get("tilting_display_enabled", False)) and not _shape.startswith("okr"):
                # A50H10: LID/half_upper jest już na liście głównej. Dodatkowo
                # A50B wymaga osobnej bazy zawiasu; H7/H8 mają bazę integralną z LID.
                parts.append(("tilting_display_panel", "ruchoma_klapka_TFT"))
                _integration = str(params.get("tilting_display_lid_integration_mode", "flush") or "flush").strip().lower()
                if _integration in {"separate_base", "a50b"} or "osobna baza" in _integration:
                    parts.append(("tilting_display_base", "baza_zawiasu_TFT_A50B"))
                # A50F+: ramka dociskowa jest osobną częścią tylko wtedy, gdy tryb mocowania jej wymaga.
                if str(params.get("tilting_display_mount_actual", "retainer")) == "retainer":
                    parts.append(("tilting_display_retainer", "ramka_dociskowa_TFT"))
                parts.append(("tilting_display_pin", "os_zawiasu_TFT"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)
        try:
            if has_lightpipe_instances(params):
                parts.append(("lightpipe_clear", "lightpipe_CLEAR_transparent"))
                parts.append(("lightpipe_holder", "lightpipe_BLACK_holder"))
        except Exception:
            _SWALLOWED.debug("pominięty wyjątek", exc_info=True)

        return parts
    def generate_scad_for_mode(self, params, mode, out_path):
        """Generuje pojedynczy plik SCAD dla danego trybu eksportu."""
        scad_code = self.project_controller.generate_scad(params, mode)
        self.fs.store_text(out_path, scad_code, encoding="utf-8")
        return out_path
    def generate_print_set_scad(self):
        """Generuje komplet osobnych plików SCAD do druku."""
        try:
            params = self.read_params()
        except Exception as e:
            self.ui.messagebox.showerror("Błąd", str(e))
            self.write_log(f"BŁĄD: {e}")
            return None

        base = self.get_base_filename()
        out_dir = self.get_output_dir() / f"{base}_STL_do_druku"
        self.fs.ensure_dir(out_dir, parents=True, exist_ok=True)

        parts = self.get_print_part_modes(params)
        created = []

        try:
            for mode, label in parts:
                out_path = out_dir / f"{base}_{label}.scad"
                self.generate_scad_for_mode(params, mode, out_path)
                created.append((mode, label, out_path))

            self.write_log(f"OK: wygenerowano komplet SCAD do druku: {out_dir.resolve()}")
            for _, _, p in created:
                self.write_log(f"  SCAD: {p.name}")
            return out_dir, created
        except Exception as e:
            self.ui.messagebox.showerror("Błąd generowania SCAD", str(e))
            self.write_log(f"BŁĄD generowania kompletu SCAD: {e}")
            return None
