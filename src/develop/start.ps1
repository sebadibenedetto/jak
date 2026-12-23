<#
.SYNOPSIS
  Levanta el sitio web completo (backend FastAPI + frontend React) para desarrollo.

.DESCRIPTION
  1. Prepara lo que falte: si no están Node, el entorno virtual de Python, los
     node_modules o backend/.env, o si cambiaron requirements*.txt o
     package-lock.json, ejecuta el instalador (installer/install.ps1) sin firmware.
  2. Verifica que los puertos 8000 y 5173 estén libres.
  3. Levanta backend y frontend en segundo plano, mostrando sus logs en ESTA
     consola con prefijos de color, y espera a que ambos respondan.
  4. Ctrl+C o Q detiene ambos procesos (con todos sus hijos). O abre el navegador.

  Modos:
    dev  (por defecto) Vite en :5173 con recarga en caliente + uvicorn --reload en :8000
    prod Compila el frontend y lo sirve el propio backend en :8000 (como en producción)

.EXAMPLE
  develop\start.cmd                       # modo dev con el simulador
  develop\start.cmd -SerialPort COM3      # con el Arduino real
  develop\start.cmd -Mode prod            # build + un solo servidor
  develop\start.cmd -SmokeTest            # levanta, valida y se detiene (CI)
#>
[CmdletBinding()]
param(
    [ValidateSet("dev", "prod")][string]$Mode = "dev",
    [string]$SerialPort = "",   # vacío = lo que diga backend/.env (simulator por defecto)
    [switch]$Force,             # liberar los puertos si están ocupados
    [switch]$NoBrowser,         # no abrir el navegador
    [switch]$SkipSetup,         # no verificar dependencias (arranque más rápido)
    [switch]$SmokeTest          # levantar, probar endpoints y salir con 0/1
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$BackendPort = 8000
$FrontendPort = 5173
$DevelopDir = $PSScriptRoot
$RepoRoot = (Resolve-Path (Join-Path $DevelopDir "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$EnvFile = Join-Path $BackendDir ".env"
$Installer = Join-Path $RepoRoot "installer\install.ps1"
$ViteBin = Join-Path $FrontendDir "node_modules\vite\bin\vite.js"
$StateDir = Join-Path $DevelopDir ".state"
$LogDir = Join-Path $DevelopDir "logs"
$StampFiles = @("backend\requirements.txt", "backend\requirements-dev.txt", "frontend\package-lock.json")

$BackendUrl = "http://127.0.0.1:$BackendPort"
$FrontendUrl = if ($Mode -eq "dev") { "http://localhost:$FrontendPort" } else { $BackendUrl }

# ============================================================================
#  Utilidades
# ============================================================================
function Write-Step([string]$Text) { Write-Host ""; Write-Host "==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "  [OK]    $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "  [AVISO] $Text" -ForegroundColor Yellow }

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = (@($machine, $user, "$env:LOCALAPPDATA\Microsoft\WinGet\Links") | Where-Object { $_ }) -join ";"
}

function Get-DependencyFingerprint {
    $text = ""
    foreach ($relative in $StampFiles) {
        $path = Join-Path $RepoRoot $relative
        if (Test-Path $path) { $text += $relative + "=" + (Get-FileHash $path -Algorithm SHA256).Hash + ";" }
    }
    return $text
}

function Get-EnvValue([string]$Name) {
    if (-not (Test-Path $EnvFile)) { return "" }
    $line = Get-Content $EnvFile -Encoding UTF8 | Where-Object { $_ -match "^\s*$([regex]::Escape($Name))=" } | Select-Object -First 1
    if ($line) { return ($line -split "=", 2)[1].Trim() }
    return ""
}

# ============================================================================
#  1. Preparación (delegada al instalador: una sola fuente de verdad)
# ============================================================================
function Get-SetupReasons {
    $reasons = New-Object System.Collections.Generic.List[string]
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { $reasons.Add("Node.js no encontrado") }
    if (-not (Test-Path $VenvPython)) { $reasons.Add("falta el entorno virtual .venv") }
    if (-not (Test-Path $ViteBin)) { $reasons.Add("faltan los node_modules del frontend") }
    if (-not (Test-Path $EnvFile)) { $reasons.Add("falta backend/.env") }
    $stampPath = Join-Path $StateDir "dependencies.stamp"
    $saved = if (Test-Path $stampPath) { (Get-Content $stampPath -Raw).Trim() } else { "" }
    if ($reasons.Count -eq 0 -and $saved -ne (Get-DependencyFingerprint)) {
        $reasons.Add("cambiaron requirements*.txt o package-lock.json")
    }
    return $reasons
}

function Invoke-Setup {
    Write-Step "Dependencias"
    $reasons = @(Get-SetupReasons)
    if ($reasons.Count -eq 0) { Write-Ok "Todo instalado y al día"; return }
    Write-Warn ("Hace falta preparar el entorno: " + ($reasons -join "; "))
    Write-Host "      Ejecutando installer\install.ps1 -SkipFirmware -SkipVerify -Yes ..." -ForegroundColor Gray
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Installer -SkipFirmware -SkipVerify -Yes
    if ($LASTEXITCODE -ne 0) { throw "El instalador no terminó bien. Revisá installer\install.log" }
    Update-SessionPath
    $remaining = @(Get-SetupReasons | Where-Object { $_ -notlike "cambiaron*" })
    if ($remaining.Count -gt 0) { throw ("Sigue faltando: " + ($remaining -join "; ") + ". Cerrá y abrí la terminal y reintentá.") }
    New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
    Set-Content -Path (Join-Path $StateDir "dependencies.stamp") -Value (Get-DependencyFingerprint) -Encoding ASCII
    Write-Ok "Entorno preparado"
}

# ============================================================================
#  2. Puertos
# ============================================================================
function Stop-ProcessTree([int]$ProcessId) {
    & taskkill.exe /PID $ProcessId /T /F 2>&1 | Out-Null
}

function Assert-PortFree([int]$Port) {
    $owners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
                Select-Object -ExpandProperty OwningProcess -Unique)
    if ($owners.Count -eq 0) { Write-Ok "Puerto $Port libre"; return }
    $names = ($owners | ForEach-Object {
        $process = Get-Process -Id $_ -ErrorAction SilentlyContinue
        if ($process) { "$($process.ProcessName) (PID $_)" } else { "PID $_" }
    }) -join ", "
    if (-not $Force) { throw "El puerto $Port está ocupado por $names. Cerralo, usá develop\stop.cmd o agregá -Force." }
    foreach ($owner in $owners) { Stop-ProcessTree $owner }
    Start-Sleep -Milliseconds 500
    Write-Ok "Puerto $Port liberado ($names)"
}

# ============================================================================
#  3. Procesos y logs
# ============================================================================
function New-LogReader([string]$Path) { return [pscustomobject]@{ Path = $Path; Reader = $null; Partial = "" } }

function Read-NewLines($LogReader) {
    if ($null -eq $LogReader.Reader) {
        if (-not (Test-Path $LogReader.Path)) { return }
        $stream = [System.IO.File]::Open($LogReader.Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
        $LogReader.Reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::UTF8)
    }
    $text = $LogReader.Reader.ReadToEnd()
    if (-not $text) { return }
    $parts = ($LogReader.Partial + $text) -split "`r?`n"
    $LogReader.Partial = $parts[-1]
    if ($parts.Count -gt 1) { $parts[0..($parts.Count - 2)] }
}

function Start-Part([string]$Name, [string]$Color, [string]$Exe, [string[]]$Arguments, [string]$WorkDir) {
    $out = Join-Path $LogDir "$Name.out.log"
    $err = Join-Path $LogDir "$Name.err.log"
    Remove-Item $out, $err -ErrorAction SilentlyContinue
    $argumentLine = ($Arguments | ForEach-Object { if ($_ -match "\s") { '"' + $_ + '"' } else { $_ } }) -join " "
    $process = Start-Process -FilePath $Exe -ArgumentList $argumentLine -WorkingDirectory $WorkDir -WindowStyle Hidden `
                             -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
    $null = $process.Handle  # cachea el handle para poder leer ExitCode al terminar
    Write-Ok "$Name iniciado (PID $($process.Id))"
    return [pscustomobject]@{ Name = $Name; Color = $Color; Process = $process; Logs = @((New-LogReader $out), (New-LogReader $err)) }
}

function Show-Logs($Parts) {
    foreach ($part in $Parts) {
        foreach ($log in $part.Logs) {
            foreach ($line in @(Read-NewLines $log)) {
                if ($line -eq "") { continue }
                Write-Host ("[{0,-5}] " -f $part.Name) -ForegroundColor $part.Color -NoNewline
                Write-Host $line
            }
        }
    }
}

function Assert-Running($Parts) {
    foreach ($part in $Parts) {
        if ($part.Process.HasExited) {
            Show-Logs $Parts
            throw "$($part.Name) se detuvo inesperadamente (código $($part.Process.ExitCode)). Logs en develop\logs\"
        }
    }
}

function Test-Url([string]$Url) {
    try { Invoke-WebRequest $Url -UseBasicParsing -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}

function Wait-Ready($Parts, [hashtable]$Checks, [int]$TimeoutSeconds = 90) {
    $pending = @($Checks.Keys)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ($pending.Count -gt 0) {
        Show-Logs $Parts
        Assert-Running $Parts
        foreach ($name in @($pending)) {
            if (Test-Url $Checks[$name]) { Write-Ok "$name responde en $($Checks[$name])"; $pending = @($pending | Where-Object { $_ -ne $name }) }
        }
        if ((Get-Date) -gt $deadline) { throw "Tiempo de espera agotado: no responde $($pending -join ', ')" }
        Start-Sleep -Milliseconds 300
    }
}

function Stop-Parts($Parts) {
    foreach ($part in $Parts) {
        if (-not $part.Process.HasExited) { Stop-ProcessTree $part.Process.Id }
        foreach ($log in $part.Logs) { if ($log.Reader) { $log.Reader.Dispose() } }
    }
}

# ============================================================================
#  4. Prueba de humo (opcional)
# ============================================================================
function Invoke-SmokeTest([string]$DevEmail) {
    Write-Step "Prueba de humo"
    $session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $body = @{ credential = $DevEmail } | ConvertTo-Json
    $user = Invoke-RestMethod "$FrontendUrl/api/auth/dev" -Method Post -Body $body -ContentType "application/json" -WebSession $session
    Write-Ok "Login de desarrollo como $($user.email) (a través de $FrontendUrl)"
    $status = Invoke-RestMethod "$FrontendUrl/api/status" -WebSession $session
    Write-Ok "Estado del Arduino: conectado=$($status.connected), placa=$($status.board), IR=$($status.ir)"
    $page = Invoke-WebRequest $FrontendUrl -UseBasicParsing
    if ($page.Content -notmatch 'id="root"') { throw "La página principal no contiene la app de React" }
    Write-Ok "La página principal carga la app"
}

# ============================================================================
#  Programa principal
# ============================================================================
Write-Host "Central de Confort - entorno de desarrollo (modo $Mode)" -ForegroundColor White
Update-SessionPath
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

try {
    if (-not $SkipSetup) { Invoke-Setup }
    Write-Step "Puertos"
    Assert-PortFree $BackendPort
    if ($Mode -eq "dev") { Assert-PortFree $FrontendPort }
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

$devEmail = (Get-EnvValue "ALLOWED_EMAILS").Split(",")[0].Trim()
if ((Get-EnvValue "DEV_LOGIN_ENABLED") -ne "true") {
    Write-Warn "DEV_LOGIN_ENABLED no es true en backend/.env: solo vas a poder entrar con Google."
}

# Variables para los procesos hijos (heredan el entorno de esta consola).
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:NO_COLOR = "1"
$env:FORCE_COLOR = "0"
if ($SerialPort) { $env:SERIAL_PORT = $SerialPort }  # tiene prioridad sobre backend/.env
$serialShown = if ($SerialPort) { $SerialPort } else { Get-EnvValue "SERIAL_PORT" }

if ($Mode -eq "prod") {
    Write-Step "Compilando el frontend (npm run build)"
    Push-Location $FrontendDir
    & npm.cmd run build 2>&1 | ForEach-Object { Write-Host "      $_" }
    $buildExit = $LASTEXITCODE
    Pop-Location
    if ($buildExit -ne 0) { Write-Host "  [ERROR] Falló el build del frontend" -ForegroundColor Red; exit 1 }
    Write-Ok "frontend/dist generado (lo sirve el backend)"
}

$parts = New-Object System.Collections.Generic.List[object]
$interactive = $false
$exitCode = 0
try {
    Write-Step "Levantando"
    $backendArgs = @("-m", "uvicorn", "presentation.main:app", "--host", "127.0.0.1", "--port", "$BackendPort")
    if ($Mode -eq "dev") { $backendArgs += "--reload" }
    $parts.Add((Start-Part "back" "Cyan" $VenvPython $backendArgs $BackendDir))
    $checks = @{ "Backend" = "$BackendUrl/api/health" }

    if ($Mode -eq "dev") {
        $node = (Get-Command node).Source
        $parts.Add((Start-Part "front" "Magenta" $node @($ViteBin, "--port", "$FrontendPort", "--strictPort", "--host", "localhost") $FrontendDir))
        $checks["Frontend"] = $FrontendUrl
    }
    Wait-Ready $parts $checks

    if ($SmokeTest) {
        Invoke-SmokeTest $devEmail
        Write-Host ""; Write-Host "Prueba de humo OK." -ForegroundColor Green
        return
    }

    Write-Host ""
    Write-Host "  ============================================================" -ForegroundColor Green
    Write-Host "   Sitio:      $FrontendUrl" -ForegroundColor Green
    Write-Host "   API (docs): $BackendUrl/docs" -ForegroundColor Green
    Write-Host "   Login dev:  $devEmail" -ForegroundColor Green
    Write-Host "   Arduino:    $serialShown" -ForegroundColor Green
    Write-Host "   Teclas:     Q o Ctrl+C = detener  ·  O = abrir navegador" -ForegroundColor Green
    Write-Host "  ============================================================" -ForegroundColor Green
    Write-Host ""
    if (-not $NoBrowser) { Start-Process $FrontendUrl }

    $interactive = -not [Console]::IsInputRedirected
    if ($interactive) { [Console]::TreatControlCAsInput = $true }
    while ($true) {
        Show-Logs $parts
        Assert-Running $parts
        if ($interactive -and [Console]::KeyAvailable) {
            $key = [Console]::ReadKey($true)
            $isCtrlC = ($key.Key -eq [ConsoleKey]::C) -and (($key.Modifiers -band [ConsoleModifiers]::Control) -ne 0)
            if ($isCtrlC -or $key.Key -eq [ConsoleKey]::Q) { break }
            if ($key.Key -eq [ConsoleKey]::O) { Start-Process $FrontendUrl }
        }
        Start-Sleep -Milliseconds 200
    }
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
    $exitCode = 1
} finally {
    if ($interactive) { [Console]::TreatControlCAsInput = $false }
    if ($parts.Count -gt 0) {
        Write-Step "Deteniendo"
        Stop-Parts $parts
        Write-Ok "Backend y frontend detenidos"
    }
}
exit $exitCode
