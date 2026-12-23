@echo off
rem Levanta backend (simulador) + frontend en dos ventanas, sin reinstalar nada.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run.ps1" %*
