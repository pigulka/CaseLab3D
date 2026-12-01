@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d %~dp0
set LOG_FILE=openscad_stl_render_log.txt
set "OPENSCAD_EXE=C:\Program Files\OpenSCAD\openscad.com"
set "SCAD_FILE=obudowa_v02.scad"
set "STL_FILE=obudowa_v02.stl"
echo CWD=%CD% > %LOG_FILE%
echo CaseLab 3D FIX238 - eksport STL OpenSCAD >> %LOG_FILE%
echo SCAD=%SCAD_FILE% >> %LOG_FILE%
echo STL=%STL_FILE% >> %LOG_FILE%
echo OPENSCAD=%OPENSCAD_EXE% >> %LOG_FILE%
echo Start: %DATE% %TIME% >> %LOG_FILE%
echo. >> %LOG_FILE%
echo CaseLab 3D - eksport STL
echo Katalog: %CD%
echo SCAD: %SCAD_FILE%
echo STL : %STL_FILE%
echo LOG : %LOG_FILE%

if not exist "%OPENSCAD_EXE%" goto NO_OPENSCAD
if not exist "%SCAD_FILE%" goto NO_SCAD

echo OpenSCAD OK: %OPENSCAD_EXE%
echo SCAD OK: %SCAD_FILE%
echo Czyszczenie nieaktualnych PNG/HTML viewset przed STL...
set "SCAD_STEM=%SCAD_FILE:~0,-5%"
del /q "openscad_viewset_gallery.html" 2>nul
for %%V in (iso front back top right left) do del /q "%SCAD_STEM%_%%V.png" 2>nul
echo STATUS: PNG_VIEWSET_INVALIDATED_BEFORE_STL >> %LOG_FILE%
echo STATUS: START_OPENSCAD_STL >> %LOG_FILE%
echo Render STL moze trwac dluzej niz PNG. Czekaj na linie OK albo BLAD w tym oknie.
echo OpenSCAD STL startuje...
"%OPENSCAD_EXE%" -o "%STL_FILE%" "%SCAD_FILE%" >> %LOG_FILE% 2>>&1
set "OPENSCAD_EXIT=%ERRORLEVEL%"
echo STATUS: OPENSCAD_EXIT=%OPENSCAD_EXIT% >> %LOG_FILE%
echo.
echo OpenSCAD zakonczyl prace. Kod wyjscia: %OPENSCAD_EXIT%
if not "%OPENSCAD_EXIT%"=="0" echo BLAD: OpenSCAD zwrocil kod %OPENSCAD_EXIT%
if not "%OPENSCAD_EXIT%"=="0" echo BLAD eksportu STL - kod %OPENSCAD_EXIT% >> %LOG_FILE%
if exist "%STL_FILE%" echo OK: %STL_FILE%
if exist "%STL_FILE%" echo OK: %STL_FILE% >> %LOG_FILE%
if not exist "%STL_FILE%" echo BLAD: nie powstal plik STL: %STL_FILE%
if not exist "%STL_FILE%" echo BRAK STL: %STL_FILE% >> %LOG_FILE%
for %%A in ("%STL_FILE%") do if exist "%STL_FILE%" echo Rozmiar STL: %%~zA bajtow
for %%A in ("%STL_FILE%") do if exist "%STL_FILE%" echo Rozmiar STL: %%~zA bajtow >> %LOG_FILE%
echo STATUS: KONIEC_STL >> %LOG_FILE%
echo Koniec: %DATE% %TIME% >> %LOG_FILE%
echo.
echo Wynik zapisany w logu:
echo %LOG_FILE%
pause
if exist "%STL_FILE%" exit /b 0
exit /b 3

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
