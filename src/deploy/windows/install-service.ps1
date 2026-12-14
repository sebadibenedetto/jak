# =============================================================================
#  Instala el backend como servicio de Windows usando NSSM (https://nssm.cc)
#  y programa el respaldo diario de SQLite. Ejecutar en PowerShell como Administrador:
#     powershell -ExecutionPolicy Bypass -File deploy\windows\install-service.ps1
# =============================================================================
param(
    [string]$ProjectDir = (Resolve-Path "$PSScriptRoot\..\..").Path,
    [string]$BackupDir  = "D:\Respaldos\central-confort",
    [string]$Nssm       = "C:\Tools\nssm\win64\nssm.exe"
)

$ErrorActionPreference = "Stop"
$Backend = Join-Path $ProjectDir "backend"
$Python  = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$Service = "CentralConfort"

if (-not (Test-Path $Nssm))   { throw "No encuentro NSSM en $Nssm. Descargalo y ajustá -Nssm." }
if (-not (Test-Path $Python)) { throw "No encuentro el entorno virtual en $Python." }

# --- Servicio del backend ----------------------------------------------------
& $Nssm install $Service $Python "-m" "uvicorn" "presentation.main:app" "--host" "127.0.0.1" "--port" "8000"
& $Nssm set $Service AppDirectory $Backend
& $Nssm set $Service DisplayName "Central de Confort (backend)"
& $Nssm set $Service Start SERVICE_AUTO_START
& $Nssm set $Service AppExit Default Restart
& $Nssm set $Service AppRestartDelay 5000
New-Item -ItemType Directory -Force -Path "$Backend\logs" | Out-Null
& $Nssm set $Service AppStdout "$Backend\logs\service.log"
& $Nssm set $Service AppStderr "$Backend\logs\service.log"
& $Nssm set $Service AppRotateFiles 1
& $Nssm set $Service AppRotateBytes 5000000
& $Nssm start $Service

# --- Respaldo diario a las 03:30 ---------------------------------------------
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$Action  = New-ScheduledTaskAction -Execute $Python `
           -Argument "scripts\backup_db.py --db data\central.db --dest `"$BackupDir`" --keep 14" `
           -WorkingDirectory $Backend
$Trigger = New-ScheduledTaskTrigger -Daily -At 3:30am
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "CentralConfortBackup" -Action $Action -Trigger $Trigger `
    -Settings $Settings -User "SYSTEM" -RunLevel Highest -Force | Out-Null

Write-Host "Listo: servicio '$Service' instalado y respaldo diario programado en $BackupDir" -ForegroundColor Green
