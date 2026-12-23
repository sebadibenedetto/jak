@echo off
rem Instalador de desarrollo de Central de Confort (Windows x64).
rem Doble clic o:  install.cmd [-CheckOnly] [-Yes] [-SkipFirmware] [-SkipVerify] [-IncludeOptional] [-Run] [-ForceEnv] [-DevEmail correo]
rem Ver docs\INSTALADOR.md
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\install.ps1" %*
set EXITCODE=%ERRORLEVEL%
if "%~1"=="" pause
exit /b %EXITCODE%
