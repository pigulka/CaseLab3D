@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
set "APP_FILE=%~dp0CaseLab3D_Z160.pyw"
set "CASELAB_DIAGNOSTIC=1"
set "PYTHONUTF8=1"

if not exist "%APP_FILE%" (
  echo BLAD: Brak glownego pliku programu:
  echo %APP_FILE%
  pause
  exit /b 1
)

where py.exe >nul 2>nul
if not errorlevel 1 (
  py -3 -X utf8 "%APP_FILE%"
  set "EXIT_CODE=!ERRORLEVEL!"
  goto :finished
)

where python.exe >nul 2>nul
if not errorlevel 1 (
  python.exe -X utf8 "%APP_FILE%"
  set "EXIT_CODE=!ERRORLEVEL!"
  goto :finished
)

echo BLAD: Nie znaleziono Pythona 3.
set "EXIT_CODE=1"

:finished
echo.
echo CaseLab3D Z160 - kod zakonczenia: !EXIT_CODE!
if not "!EXIT_CODE!"=="0" echo Sprawdz CaseLab3D_LOG.txt, CaseLab3D_STARTUP_ERROR.txt i CaseLab3D_POMINIETE_WYJATKI.log.
pause
exit /b !EXIT_CODE!
