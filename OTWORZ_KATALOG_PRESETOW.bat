@echo off
setlocal
set "CATALOG_DIR=%~dp0Preset_Katalog"
set "INDEX_HTML=%CATALOG_DIR%\index.html"
if exist "%INDEX_HTML%" (
    start "" "%INDEX_HTML%"
) else (
    start "" "%CATALOG_DIR%"
)
endlocal
