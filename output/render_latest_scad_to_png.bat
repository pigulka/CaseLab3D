@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d %~dp0
set LOG_FILE=openscad_png_single_render_log.txt
set "OPENSCAD_EXE=C:\Program Files\OpenSCAD\openscad.com"
set "SCAD_FILE=obudowa_v02.scad"
set "PNG_FILE=obudowa_v02_openscad_preview.png"
echo CWD=%CD% > %LOG_FILE%
echo CaseLab 3D FIX238 - pojedynczy PNG OpenSCAD >> %LOG_FILE%
echo SCAD=%SCAD_FILE% >> %LOG_FILE%
echo PNG=%PNG_FILE% >> %LOG_FILE%
echo OPENSCAD=%OPENSCAD_EXE% >> %LOG_FILE%
echo Start: %DATE% %TIME% >> %LOG_FILE%
echo. >> %LOG_FILE%
echo CaseLab 3D - render pojedynczego PNG
echo Katalog: %CD%
echo SCAD: %SCAD_FILE%
echo PNG : %PNG_FILE%
echo LOG : %LOG_FILE%

if not exist "%OPENSCAD_EXE%" goto NO_OPENSCAD
if not exist "%SCAD_FILE%" goto NO_SCAD

echo OpenSCAD OK: %OPENSCAD_EXE%
echo SCAD OK: %SCAD_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter -o "%PNG_FILE%" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania PNG >> %LOG_FILE%
if exist "%PNG_FILE%" echo OK: %PNG_FILE% >> %LOG_FILE%
if not exist "%PNG_FILE%" echo BRAK PNG: %PNG_FILE% >> %LOG_FILE%
echo Koniec: %DATE% %TIME% >> %LOG_FILE%
echo Gotowe. Sprawdz PNG i log:
echo %LOG_FILE%
pause
exit /b 0

:NO_OPENSCAD
echo.
echo BLAD: nie znaleziono openscad.exe:
echo %OPENSCAD_EXE%
echo BLAD: nie znaleziono openscad.exe: %OPENSCAD_EXE% >> %LOG_FILE%
pause
exit /b 1

:NO_SCAD
echo.
echo BLAD: nie znaleziono pliku SCAD:
echo %SCAD_FILE%
echo BLAD: nie znaleziono pliku SCAD: %SCAD_FILE% >> %LOG_FILE%
pause
exit /b 2
