@echo off
rem Detiene lo que haya quedado corriendo en los puertos 8000 y 5173.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1"
