@echo off
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion

rem ============================================================
rem  CaseLab3D - budowanie EXE dla aktualnego folderu
rem
rem  Uzycie:
rem  1. Ten BAT trzymaj w folderze z plikiem CaseLab3D_Z160.pyw.
rem  2. Uruchom dwuklikiem.
rem  3. Gotowy EXE bedzie w podfolderze dist.
rem ============================================================

set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"
set "PYTHONUTF8=1"
set "ENTRY=%PROJECT_DIR%CaseLab3D_Z160.pyw"
set "BUILD_DIR=%PROJECT_DIR%_exe_build"
set "BUILD_ENTRY=%BUILD_DIR%\CaseLab3D_Z160.pyw"
set "EXE_NAME=CaseLab3D_Z160"

if not exist "%ENTRY%" (
    echo BLAD: Nie znaleziono pliku:
    echo %ENTRY%
    echo.
    pause
    exit /b 1
)

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY_CMD=py -3"
    goto :python_found
)

where python >nul 2>nul
if %errorlevel%==0 (
    set "PY_CMD=python"
    goto :python_found
)

echo BLAD: Nie znaleziono Pythona.
echo Zainstaluj Python 3 i zaznacz opcje "Add Python to PATH".
echo.
pause
exit /b 1

:python_found
echo Folder: %PROJECT_DIR%
echo Plik:   %ENTRY%
echo Python: %PY_CMD%
echo.

echo Sprawdzam pip...
%PY_CMD% -m pip --version >nul 2>nul
if errorlevel 1 (
    echo Brak pip. Probuje wlaczyc ensurepip...
    %PY_CMD% -m ensurepip --upgrade
)

echo Sprawdzam PyInstaller...
%PY_CMD% -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
    echo Brak PyInstaller. Instaluje...
    %PY_CMD% -m pip install --upgrade pyinstaller
    if errorlevel 1 (
        echo.
        echo BLAD: Nie udalo sie zainstalowac PyInstaller.
        echo Sprobuj recznie:
        echo %PY_CMD% -m ensurepip --upgrade
        echo %PY_CMD% -m pip install --upgrade pyinstaller
        echo.
        pause
        exit /b 1
    )
)

if exist "%BUILD_DIR%" rmdir /S /Q "%BUILD_DIR%"
mkdir "%BUILD_DIR%"

echo Przygotowuje kopie buildowa...
copy /Y "%ENTRY%" "%BUILD_ENTRY%" >nul
if errorlevel 1 (
    echo.
    echo BLAD: Nie udalo sie przygotowac kopii buildowej.
    pause
    exit /b 1
)

echo Sprawdzam skladnie...
%PY_CMD% -m py_compile "%BUILD_ENTRY%"
if errorlevel 1 (
    echo.
    echo BLAD: Plik ma blad skladni. EXE nie zostanie zbudowany.
    pause
    exit /b 1
)

for /f "delims=" %%P in ('%PY_CMD% -c "import sys; print(sys.prefix)"') do set "PY_PREFIX=%%P"
set "PY_LIB=%PY_PREFIX%\Lib"
set "PY_DLLS=%PY_PREFIX%\DLLs"
set "PY_TCL=%PY_PREFIX%\tcl"
set "TCL_VER="
set "TK_VER="

if exist "%PY_TCL%" (
    for /d %%D in ("%PY_TCL%\tcl*") do if not defined TCL_VER set "TCL_VER=%%~fD"
    for /d %%D in ("%PY_TCL%\tk*") do if not defined TK_VER set "TK_VER=%%~fD"
)

set "ADD_ARGS="
if exist "%PY_LIB%\tkinter" set "ADD_ARGS=!ADD_ARGS! --add-data ^"%PY_LIB%\tkinter;_tkinter_lib\tkinter^""
if defined TCL_VER set "ADD_ARGS=!ADD_ARGS! --add-data ^"!TCL_VER!;_tcl_data^""
if defined TK_VER set "ADD_ARGS=!ADD_ARGS! --add-data ^"!TK_VER!;_tk_data^""
if exist "%PY_DLLS%\_tkinter.pyd" set "ADD_ARGS=!ADD_ARGS! --add-binary ^"%PY_DLLS%\_tkinter.pyd;.^""
if exist "%PY_DLLS%\tcl86t.dll" set "ADD_ARGS=!ADD_ARGS! --add-binary ^"%PY_DLLS%\tcl86t.dll;.^""
if exist "%PY_DLLS%\tk86t.dll" set "ADD_ARGS=!ADD_ARGS! --add-binary ^"%PY_DLLS%\tk86t.dll;.^""
if exist "%PROJECT_DIR%presets" set "ADD_ARGS=!ADD_ARGS! --add-data ^"%PROJECT_DIR%presets;presets^""
if exist "%PROJECT_DIR%web" (
    set "BUILD_WEB=%BUILD_DIR%\web"
    if exist "!BUILD_WEB!" rmdir /S /Q "!BUILD_WEB!"
    xcopy "%PROJECT_DIR%web" "!BUILD_WEB!" /E /I /Y >nul
    if exist "!BUILD_WEB!\runtime" rmdir /S /Q "!BUILD_WEB!\runtime"
    set "ADD_ARGS=!ADD_ARGS! --add-data ^"!BUILD_WEB!;web^""
)
if exist "%PROJECT_DIR%templates" set "ADD_ARGS=!ADD_ARGS! --add-data ^"%PROJECT_DIR%templates;templates^""
if exist "%PROJECT_DIR%reference_geometry" set "ADD_ARGS=!ADD_ARGS! --add-data ^"%PROJECT_DIR%reference_geometry;reference_geometry^""
if exist "%PROJECT_DIR%panel_settings" set "ADD_ARGS=!ADD_ARGS! --add-data ^"%PROJECT_DIR%panel_settings;panel_settings^""
if exist "%PROJECT_DIR%panel_elements" set "ADD_ARGS=!ADD_ARGS! --add-data ^"%PROJECT_DIR%panel_elements;panel_elements^""

echo.
echo Buduje EXE...
%PY_CMD% -m PyInstaller ^
  --onefile ^
  --windowed ^
  --name "%EXE_NAME%" ^
  --clean ^
  --noconfirm ^
  --hidden-import tkinter ^
  --hidden-import tkinter.ttk ^
  --collect-submodules caselab_app ^
  --collect-submodules caselab_runtime ^
  --collect-submodules caselab_core ^
  --collect-submodules caselab_geometry ^
  --collect-submodules caselab_ui ^
  --paths "%PROJECT_DIR%" ^
  --distpath "%PROJECT_DIR%dist" ^
  --workpath "%BUILD_DIR%\build" ^
  --specpath "%BUILD_DIR%" ^
  !ADD_ARGS! ^
  "%BUILD_ENTRY%"

if errorlevel 1 (
    echo.
    echo BLAD: PyInstaller nie zbudowal EXE.
    pause
    exit /b 1
)

echo.
echo GOTOWE:
echo %PROJECT_DIR%dist\%EXE_NAME%.exe
echo.
pause
exit /b 0
