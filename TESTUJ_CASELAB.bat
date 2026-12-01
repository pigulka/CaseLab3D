@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
echo ============================================================
echo CaseLab 3D Z160 - TEST WYDANIA
echo ============================================================
where python >nul 2>nul
if errorlevel 1 ( echo BLAD: Nie znaleziono python.exe w PATH. & pause & exit /b 1 )
python tools\release_smoke_test.py
if errorlevel 1 goto :fail
echo.
echo OK - test wydania Z160 zakonczony powodzeniem.
pause
exit /b 0
:fail
echo.
echo BLAD - test wydania Z160 nie przeszedl.
pause
exit /b 1
