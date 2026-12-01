@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

title CaseLab 3D Web Local Z160 - port 8820+
cls
echo ================================================================
echo CaseLab 3D Web Local Z160
echo Lokalny serwer podgladu WebGL i Mini3D
echo Adres preferowany: http://127.0.0.1:8820/?build=Z160
echo Po sprawdzeniu portow 8820-8829 system wybierze dowolny wolny port.
echo Otworz dokladny adres wypisany przez serwer ponizej.
echo Zatrzymanie serwera: Ctrl+C
echo ================================================================
echo.

if not exist "caselab_web_server.py" (
  echo BLAD: Brak pliku caselab_web_server.py w folderze:
  echo %CD%
  pause
  exit /b 1
)

where py >nul 2>nul
if not errorlevel 1 (
  py -3 caselab_web_server.py
  set "RC=!ERRORLEVEL!"
  goto :finished
)

where python >nul 2>nul
if not errorlevel 1 (
  python caselab_web_server.py
  set "RC=!ERRORLEVEL!"
  goto :finished
)

echo BLAD: Nie znaleziono Pythona 3 w PATH.
echo Zainstaluj Python 3 i zaznacz opcje Add Python to PATH.
pause
exit /b 1

:finished
if not "%RC%"=="0" (
  echo.
  echo Serwer zakonczyl prace z kodem %RC%.
  echo Sprawdz komunikat bledu powyzej i ustawienia zapory dla Pythona.
  pause
)
exit /b %RC%
