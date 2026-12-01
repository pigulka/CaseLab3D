@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo CaseLab 3D - R1.5 FINALNA BRAMKA
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo BLAD: Nie znaleziono Python w PATH.
    echo.
    pause
    exit /b 1
)

echo [1/9] R1.5 ReactiveUiBridge boundary...
python -m unittest tools.test_r1_reactive_ui_bridge_boundary
if errorlevel 1 goto :fail

echo.
echo [2/9] R1.5 ReactiveUiBridge Safety-Net...
python -m unittest tools.test_r1_reactive_ui_bridge_contract
if errorlevel 1 goto :fail

echo.
echo [3/9] R1.4 AsyncExporter Safety-Net...
python tools\test_r1_async_exporter_event_loop_contract.py
if errorlevel 1 goto :fail

echo.
echo [4/9] R1.4 AsyncExporter boundary...
python tools\test_r1_async_exporter_boundary.py
if errorlevel 1 goto :fail

echo.
echo [5/9] Z135 AsyncExporter + lifecycle regression...
python tools\test_z135_integrity.py
if errorlevel 1 goto :fail

echo.
echo [6/9] R1.3 PreviewScheduler Safety-Net...
python tools\test_r1_preview_scheduler_contract.py
if errorlevel 1 goto :fail

echo.
echo [7/9] R1.3 PreviewScheduler boundary...
python tools\test_r1_preview_scheduler_boundary.py
if errorlevel 1 goto :fail

echo.
echo [8/9] R1 core architecture boundary...
python tools\test_r1_core_architecture_boundary.py
if errorlevel 1 goto :fail

echo.
echo [9/9] Pelny TESTUJ_CASELAB.bat...
echo.

if not exist "TESTUJ_CASELAB.bat" (
    echo BLAD: Brak TESTUJ_CASELAB.bat
    goto :fail
)

if not exist "caselab3d_config.json" (
    echo BLAD: Brak caselab3d_config.json
    goto :fail
)

set "OPENSCAD_DIR=C:\Program Files\OpenSCAD"
if exist "%OPENSCAD_DIR%\openscad.exe" (
    set "PATH=%OPENSCAD_DIR%;%PATH%"
)

set "BACKUP=caselab3d_config.R1_5_BACKUP.json"

if exist "%BACKUP%" (
    echo BLAD: Istnieje juz %BACKUP%.
    echo To moze byc pozostalosci po przerwanym tescie.
    echo Nie nadpisuje go automatycznie.
    goto :fail
)

copy /y "caselab3d_config.json" "%BACKUP%" >nul
if errorlevel 1 goto :fail

python -c "import json,pathlib; p=pathlib.Path('caselab3d_config.json'); d=json.loads(p.read_text(encoding='utf-8')); d['output_dir']='output'; p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')"
if errorlevel 1 (
    copy /y "%BACKUP%" "caselab3d_config.json" >nul
    del /q "%BACKUP%" >nul 2>nul
    goto :fail
)

call "TESTUJ_CASELAB.bat"
set "ERR=%ERRORLEVEL%"

copy /y "%BACKUP%" "caselab3d_config.json" >nul
if errorlevel 1 (
    echo.
    echo UWAGA: Nie udalo sie automatycznie przywrocic konfiguracji.
    echo Kopia pozostala jako %BACKUP%
    echo.
    pause
    exit /b 2
)

del /q "%BACKUP%" >nul 2>nul

if not "%ERR%"=="0" goto :fail

echo.
echo ============================================================
echo WYNIK R1.5: PASS
echo - ReactiveUiBridge boundary PASS
echo - ReactiveUiBridge Safety-Net PASS
echo - AsyncExporter Safety-Net PASS
echo - AsyncExporter boundary PASS
echo - Z135 regression PASS
echo - PreviewScheduler Safety-Net PASS
echo - PreviewScheduler boundary PASS
echo - caselab_core boundary PASS
echo - pelny TESTUJ_CASELAB.bat PASS
echo ============================================================
echo.
pause
exit /b 0

:fail
echo.
echo ============================================================
echo WYNIK R1.5: FAIL
echo Zatrzymujemy etap. Nie wykonuj dalszych zmian.
echo ============================================================
echo.
pause
exit /b 1
