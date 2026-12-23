@echo off
rem Levanta el sitio completo (backend + frontend) para desarrollo. Ver develop\README.md
rem Opciones: -Mode dev^|prod  -SerialPort COM3  -Force  -NoBrowser  -SkipSetup  -SmokeTest
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
set EXITCODE=%ERRORLEVEL%
if not "%EXITCODE%"=="0" if "%~1"=="" pause
exit /b %EXITCODE%
