@echo off
rem Najprostszy launcher CaseLab 3D. Wlasciwa logika wykrywania Pythona jest w URUCHOM_CASELAB.bat.
call "%~dp0URUCHOM_CASELAB.bat"
exit /b %ERRORLEVEL%
