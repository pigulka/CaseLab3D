@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
set "APP_FILE=%~dp0CaseLab3D_Z160.pyw"
set "PYTHONUTF8=1"

if not exist "%APP_FILE%" (
  echo BLAD: Brak glownego pliku programu:
  echo %APP_FILE%
  pause
  exit /b 1
)

rem 1) Python Launcher: ustal odpowiadajacy mu pythonw.exe.
where py.exe >nul 2>nul
if not errorlevel 1 (
  set "PYEXE="
  for /f "usebackq delims=" %%P in (`py -3 -c "import sys; print(sys.executable)" 2^>nul`) do set "PYEXE=%%P"
  if defined PYEXE (
    set "PYWEXE=!PYEXE:python.exe=pythonw.exe!"
    if exist "!PYWEXE!" (
      start "CaseLab 3D Z160" /D "%~dp0" "!PYWEXE!" "%APP_FILE%"
      exit /b 0
    )
  )
)

rem 2) Klasyczny pythonw.exe z PATH.
where pythonw.exe >nul 2>nul
if not errorlevel 1 (
  start "CaseLab 3D Z160" /D "%~dp0" pythonw.exe "%APP_FILE%"
  exit /b 0
)

rem 3) Awaryjnie uruchom w konsoli, aby komunikat bledu byl widoczny.
where python.exe >nul 2>nul
if not errorlevel 1 (
  echo UWAGA: Nie znaleziono pythonw.exe. Uruchamiam przez python.exe.
  python.exe -X utf8 "%APP_FILE%"
  set "RC=!ERRORLEVEL!"
  if not "!RC!"=="0" pause
  exit /b !RC!
)

echo BLAD: Nie znaleziono Pythona 3.
echo Zainstaluj Python 3 i zaznacz opcje Add Python to PATH.
pause
exit /b 1
