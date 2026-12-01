@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d %~dp0
set LOG_FILE=openscad_png_viewset_render_log.txt
set "OPENSCAD_EXE=C:\Program Files\OpenSCAD\openscad.com"
set "SCAD_FILE=obudowa_v02.scad"
echo CWD=%CD% > %LOG_FILE%
echo CaseLab 3D FIX238 - zestaw widokow PNG >> %LOG_FILE%
echo SCAD=%SCAD_FILE% >> %LOG_FILE%
echo OPENSCAD=%OPENSCAD_EXE% >> %LOG_FILE%
echo Start: %DATE% %TIME% >> %LOG_FILE%
echo. >> %LOG_FILE%
echo CaseLab 3D - render widokow PNG
echo Katalog: %CD%
echo SCAD: %SCAD_FILE%
echo LOG : %LOG_FILE%

if not exist "%OPENSCAD_EXE%" goto NO_OPENSCAD
if not exist "%SCAD_FILE%" goto NO_SCAD

echo OpenSCAD OK: %OPENSCAD_EXE%
echo SCAD OK: %SCAD_FILE%
echo Czyszczenie starych PNG/HTML viewset...
del /q "openscad_viewset_gallery.html" 2>nul
set "SCAD_STEM=%SCAD_FILE:~0,-5%"
for %%V in (iso front back top right left) do del /q "%SCAD_STEM%_%%V.png" 2>nul

echo Render: iso
echo ===== Render: iso ===== >> %LOG_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter --camera=0,0,0,60,0,35,260 -o "obudowa_v02_iso.png" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania: iso
if errorlevel 1 echo BLAD renderowania: iso >> %LOG_FILE%
if exist "obudowa_v02_iso.png" echo OK: obudowa_v02_iso.png >> %LOG_FILE%
if not exist "obudowa_v02_iso.png" echo BRAK PNG: obudowa_v02_iso.png >> %LOG_FILE%

echo Render: front
echo ===== Render: front ===== >> %LOG_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter --camera=0,0,0,90,0,0,260 -o "obudowa_v02_front.png" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania: front
if errorlevel 1 echo BLAD renderowania: front >> %LOG_FILE%
if exist "obudowa_v02_front.png" echo OK: obudowa_v02_front.png >> %LOG_FILE%
if not exist "obudowa_v02_front.png" echo BRAK PNG: obudowa_v02_front.png >> %LOG_FILE%

echo Render: back
echo ===== Render: back ===== >> %LOG_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter --camera=0,0,0,90,0,180,260 -o "obudowa_v02_back.png" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania: back
if errorlevel 1 echo BLAD renderowania: back >> %LOG_FILE%
if exist "obudowa_v02_back.png" echo OK: obudowa_v02_back.png >> %LOG_FILE%
if not exist "obudowa_v02_back.png" echo BRAK PNG: obudowa_v02_back.png >> %LOG_FILE%

echo Render: top
echo ===== Render: top ===== >> %LOG_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter --camera=0,0,0,0,0,0,260 -o "obudowa_v02_top.png" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania: top
if errorlevel 1 echo BLAD renderowania: top >> %LOG_FILE%
if exist "obudowa_v02_top.png" echo OK: obudowa_v02_top.png >> %LOG_FILE%
if not exist "obudowa_v02_top.png" echo BRAK PNG: obudowa_v02_top.png >> %LOG_FILE%

echo Render: right
echo ===== Render: right ===== >> %LOG_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter --camera=0,0,0,90,0,90,260 -o "obudowa_v02_right.png" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania: right
if errorlevel 1 echo BLAD renderowania: right >> %LOG_FILE%
if exist "obudowa_v02_right.png" echo OK: obudowa_v02_right.png >> %LOG_FILE%
if not exist "obudowa_v02_right.png" echo BRAK PNG: obudowa_v02_right.png >> %LOG_FILE%

echo Render: left
echo ===== Render: left ===== >> %LOG_FILE%
"%OPENSCAD_EXE%" --imgsize=1400,1000 --projection=ortho --viewall --autocenter --camera=0,0,0,90,0,-90,260 -o "obudowa_v02_left.png" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
if errorlevel 1 echo BLAD renderowania: left
if errorlevel 1 echo BLAD renderowania: left >> %LOG_FILE%
if exist "obudowa_v02_left.png" echo OK: obudowa_v02_left.png >> %LOG_FILE%
if not exist "obudowa_v02_left.png" echo BRAK PNG: obudowa_v02_left.png >> %LOG_FILE%

echo.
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
