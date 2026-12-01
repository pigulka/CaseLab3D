@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"

echo ============================================================
echo CaseLab 3D - R1.6 FINALNA BRAMKA
echo ============================================================
echo.

set "FAIL=0"
set "CONFIG=caselab3d_config.json"
set "BACKUP=caselab3d_config.R1_6_BACKUP.json"

if exist "C:\Program Files\OpenSCAD\openscad.exe" (
    set "PATH=C:\Program Files\OpenSCAD;%PATH%"
)

if not exist "%CONFIG%" (
    echo BLAD: brak %CONFIG%
    set "FAIL=1"
    goto :finish
)

if exist "%BACKUP%" (
    echo BLAD: istnieje %BACKUP%
    echo Usun lub zweryfikuj pozostaly backup przed ponownym uruchomieniem.
    set "FAIL=1"
    goto :finish
)

copy /y "%CONFIG%" "%BACKUP%" >nul
if errorlevel 1 (
    echo BLAD: nie udalo sie utworzyc backupu konfiguracji.
    set "FAIL=1"
    goto :finish
)

python -c "import json; p=r'%CONFIG%'; d=json.load(open(p,encoding='utf-8')); d['output_dir']='output'; json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=2)"
if errorlevel 1 (
    echo BLAD: nie udalo sie ustawic tymczasowego output_dir=output.
    set "FAIL=1"
    goto :restore
)

echo [1/10] R1.6 Transaction status Safety-Net...
python -m unittest tools.test_r1_transaction_status_notification_contract
if errorlevel 1 goto :test_fail

echo.
echo [2/10] R1.6 Transaction layer AST boundary...
python -m unittest tools.test_r1_transaction_layer_ast_boundary
if errorlevel 1 goto :test_fail

echo.
echo [3/10] R1.5 ReactiveUiBridge boundary...
python -m unittest tools.test_r1_reactive_ui_bridge_boundary
if errorlevel 1 goto :test_fail

echo.
echo [4/10] R1.5 ReactiveUiBridge Safety-Net...
python -m unittest tools.test_r1_reactive_ui_bridge_contract
if errorlevel 1 goto :test_fail

echo.
echo [5/10] R1.4 AsyncExporter Safety-Net...
python tools\test_r1_async_exporter_event_loop_contract.py
if errorlevel 1 goto :test_fail

echo.
echo [6/10] R1.4 AsyncExporter boundary...
python tools\test_r1_async_exporter_boundary.py
if errorlevel 1 goto :test_fail

echo.
echo [7/10] Z135 AsyncExporter + lifecycle regression...
python tools\test_z135_integrity.py
if errorlevel 1 goto :test_fail

echo.
echo [8/10] R1.3 PreviewScheduler Safety-Net + boundary...
python tools\test_r1_preview_scheduler_contract.py
if errorlevel 1 goto :test_fail
python tools\test_r1_preview_scheduler_boundary.py
if errorlevel 1 goto :test_fail

echo.
echo [9/10] R1 core architecture boundary...
python tools\test_r1_core_architecture_boundary.py
if errorlevel 1 goto :test_fail

echo.
echo [10/10] Pelny TESTUJ_CASELAB.bat...
call TESTUJ_CASELAB.bat
if errorlevel 1 goto :test_fail

goto :restore_success

:test_fail
set "FAIL=1"
goto :restore

:restore_success
set "FAIL=0"

:restore
if exist "%BACKUP%" (
    copy /y "%BACKUP%" "%CONFIG%" >nul
    if errorlevel 1 (
        echo.
        echo UWAGA: nie udalo sie przywrocic oryginalnej konfiguracji.
        echo Backup pozostaje jako: %BACKUP%
        set "FAIL=1"
        goto :finish
    )
    del /q "%BACKUP%" >nul 2>&1
)

:finish
echo.
echo ============================================================
if "%FAIL%"=="0" (
    echo WYNIK R1.6: PASS
    echo - Transaction status Safety-Net PASS
    echo - Transaction layer AST boundary PASS
    echo - ReactiveUiBridge boundary PASS
    echo - ReactiveUiBridge Safety-Net PASS
    echo - AsyncExporter Safety-Net PASS
    echo - AsyncExporter boundary PASS
    echo - Z135 regression PASS
    echo - PreviewScheduler Safety-Net PASS
    echo - PreviewScheduler boundary PASS
    echo - caselab_core boundary PASS
    echo - pelny TESTUJ_CASELAB.bat PASS
) else (
    echo WYNIK R1.6: FAIL
    echo Zatrzymano na pierwszej nieudanej bramce.
)
echo ============================================================
echo.

pause
exit /b %FAIL%
