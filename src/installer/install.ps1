<#
.SYNOPSIS
  Instalador para desarrolladores de "Central de Confort y Salud Ambiental".

.DESCRIPTION
  1. Verifica las herramientas del manifiesto (dependencies.json) y, si faltan o
     son viejas, las instala con winget.
  2. Crea el entorno virtual de Python e instala los requirements.
  3. Instala las dependencias de Node (npm ci / npm install).
  4. (Opcional) Instala el core AVR y las librerías de Arduino y compila el firmware.
  5. Genera backend/.env para desarrollo (simulador + login sin Google).
  6. (Opcional) Corre tests y build para validar la instalación.

  Es idempotente: se puede ejecutar las veces que quieras; solo hace lo que falta.

.EXAMPLE
  .\install.cmd                      # instalación completa interactiva
  .\install.cmd -CheckOnly           # solo diagnostica, no instala nada
  .\install.cmd -SkipFirmware -Yes   # sin Arduino y sin preguntas
  .\install.cmd -Run                 # instala y levanta backend + frontend
#>
[CmdletBinding()]
param(
    [switch]$CheckOnly,        # solo informar el estado, sin instalar
    [switch]$Yes,              # no preguntar: instalar todo lo que falte
    [switch]$SkipFirmware,     # no instalar Arduino CLI / core / librerías
    [switch]$SkipVerify,       # no correr pytest ni el build del frontend
    [switch]$IncludeOptional,  # instalar también herramientas y librerías opcionales
    [switch]$Run,              # al terminar, levantar la aplicación
    [switch]$ForceEnv,         # regenerar backend/.env aunque exista
    [string]$DevEmail = "dev@localhost.test"
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$InstallerDir = $PSScriptRoot
$RepoRoot = (Resolve-Path (Join-Path $InstallerDir "..")).Path
$Manifest = Get-Content (Join-Path $InstallerDir "dependencies.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$LogFile = Join-Path $InstallerDir "install.log"
$Summary = New-Object System.Collections.Generic.List[object]

# ============================================================================
#  Utilidades de salida
# ============================================================================
function Write-Log([string]$Text) {
    Add-Content -Path $LogFile -Value ("[{0:HH:mm:ss}] {1}" -f (Get-Date), $Text) -Encoding UTF8
}
function Write-Step([string]$Text) { Write-Host ""; Write-Host "==> $Text" -ForegroundColor Cyan; Write-Log "== $Text" }
function Write-Ok([string]$Text) { Write-Host "  [OK]    $Text" -ForegroundColor Green; Write-Log "OK $Text" }
function Write-Warn([string]$Text) { Write-Host "  [AVISO] $Text" -ForegroundColor Yellow; Write-Log "WARN $Text" }
function Write-Fail([string]$Text) { Write-Host "  [ERROR] $Text" -ForegroundColor Red; Write-Log "ERR $Text" }
function Add-Result([string]$Item, [string]$State, [string]$Detail) {
    $Summary.Add([pscustomobject]@{ Componente = $Item; Estado = $State; Detalle = $Detail })
}

function Confirm-Action([string]$Question) {
    if ($Yes) { return $true }
    $answer = Read-Host "  $Question [S/n]"
    return ($answer -eq "" -or $answer -match "^(s|si|sí|y|yes)$")
}

function Expand-Template([string]$Text) {
    $expanded = [Environment]::ExpandEnvironmentVariables($Text)
    return $expanded.Replace("{VENV_PYTHON}", (Get-VenvPython)).Replace("{REPO}", $RepoRoot)
}

# Ejecuta un comando externo mostrando la salida y falla si el código de salida no es 0.
function Invoke-External([string]$Exe, [string[]]$Arguments, [string]$WorkDir = $RepoRoot) {
    Write-Log ("RUN {0} {1} (en {2})" -f $Exe, ($Arguments -join " "), $WorkDir)
    Push-Location $WorkDir
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object { $line = "$_"; Write-Host "      $line"; Write-Log "    $line" }
        if ($LASTEXITCODE -ne 0) { throw "'$Exe $($Arguments -join ' ')' terminó con código $LASTEXITCODE" }
    } finally {
        Pop-Location
    }
}

# Después de instalar con winget, el PATH de esta consola no se actualiza solo.
function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = (@($machine, $user, "$env:LOCALAPPDATA\Microsoft\WinGet\Links") | Where-Object { $_ }) -join ";"
}

function Test-VersionAtLeast([string]$Actual, [string]$Minimum) {
    try { return ([version]$Actual) -ge ([version]$Minimum) } catch { return $false }
}

# ============================================================================
#  Detección de herramientas
# ============================================================================
function Find-Tool($Tool) {
    $candidates = New-Object System.Collections.Generic.List[object]
    foreach ($probe in $Tool.probes) { $candidates.Add(@{ Exe = $probe.exe; Args = @($probe.args) }) }
    if ($Tool.PSObject.Properties.Name -contains "fallbackPaths") {
        $firstArgs = @($Tool.probes[0].args)
        foreach ($path in $Tool.fallbackPaths) { $candidates.Add(@{ Exe = (Expand-Template $path); Args = $firstArgs }) }
    }
    foreach ($candidate in $candidates) {
        $command = Get-Command $candidate.Exe -ErrorAction SilentlyContinue
        if (-not $command) { continue }
        # El alias "python" de la Microsoft Store abre la tienda en lugar de Python: lo descartamos.
        if ($command.Source -like "*\WindowsApps\python*.exe" -and (Get-Item $command.Source).Length -eq 0) { continue }
        try {
            $output = (& $command.Source @($candidate.Args) 2>&1 | Out-String)
        } catch { continue }
        $match = [regex]::Match($output, $Tool.versionRegex)
        if ($match.Success) {
            return [pscustomobject]@{ Path = $command.Source; Version = $match.Groups[1].Value }
        }
    }
    return $null
}

function Install-WithWinget($Tool) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget no está disponible. Instalá 'App Installer' desde Microsoft Store o instalá $($Tool.name) a mano: $($Tool.manualUrl)"
    }
    Write-Host "      Instalando $($Tool.name) con winget ($($Tool.wingetId))..." -ForegroundColor Gray
    $arguments = @("install", "--id", $Tool.wingetId, "--exact", "--silent",
                   "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity")
    & winget @arguments 2>&1 | ForEach-Object { Write-Log "    $_" }
    # -1978335189 = "ya instalado / sin actualización disponible": no es un error para nosotros.
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne -1978335189) {
        throw "winget devolvió el código $LASTEXITCODE al instalar $($Tool.name). Ver $LogFile"
    }
    Update-SessionPath
}

function Ensure-Tools {
    Write-Step "Herramientas del sistema"
    foreach ($tool in $Manifest.tools) {
        if ($tool.group -eq "firmware" -and $SkipFirmware) { Add-Result $tool.name "omitido" "-SkipFirmware"; continue }
        if (-not $tool.required -and -not $IncludeOptional) {
            $found = Find-Tool $tool
            if ($found) { Write-Ok "$($tool.name) $($found.Version) (opcional)"; Add-Result $tool.name "OK" $found.Version }
            else { Write-Warn "$($tool.name) no encontrado (opcional; usá -IncludeOptional para instalarlo)"; Add-Result $tool.name "opcional" "no instalado" }
            continue
        }

        $found = Find-Tool $tool
        if ($found -and (Test-VersionAtLeast $found.Version $tool.minVersion)) {
            Write-Ok "$($tool.name) $($found.Version)  ($($found.Path))"
            Add-Result $tool.name "OK" $found.Version
            continue
        }
        $reason = if ($found) { "versión $($found.Version) < $($tool.minVersion)" } else { "no encontrado" }
        if ($CheckOnly) { Write-Fail "$($tool.name): $reason"; Add-Result $tool.name "FALTA" $reason; continue }
        if (-not (Confirm-Action "$($tool.name): $reason. ¿Instalarlo con winget?")) {
            Write-Fail "$($tool.name): $reason (instalación rechazada)"; Add-Result $tool.name "FALTA" $reason; continue
        }
        Install-WithWinget $tool
        $found = Find-Tool $tool
        if ($found -and (Test-VersionAtLeast $found.Version $tool.minVersion)) {
            Write-Ok "$($tool.name) $($found.Version) instalado"
            Add-Result $tool.name "instalado" $found.Version
        } else {
            Write-Fail "$($tool.name) se instaló pero no aparece en el PATH. Cerrá y abrí la terminal y volvé a correr el instalador."
            Add-Result $tool.name "FALTA" "reiniciar terminal"
        }
    }
}

function Get-ToolPath([string]$Name) {
    $tool = $Manifest.tools | Where-Object { $_.name -eq $Name } | Select-Object -First 1
    if (-not $tool) { return $null }
    $found = Find-Tool $tool
    if ($found) { return $found.Path }
    return $null
}

# ============================================================================
#  Python: entorno virtual + requirements
# ============================================================================
function Get-VenvPython { return (Join-Path $RepoRoot (Join-Path $Manifest.python.venv "Scripts\python.exe")) }

function Ensure-PythonEnv {
    Write-Step "Entorno virtual de Python"
    $venvPython = Get-VenvPython
    if (Test-Path $venvPython) {
        Write-Ok "Entorno virtual existente: $($Manifest.python.venv)"
    } elseif ($CheckOnly) {
        Write-Fail "No existe el entorno virtual $($Manifest.python.venv)"; Add-Result "Entorno Python" "FALTA" "venv"; return
    } else {
        $python = Get-ToolPath "Python"
        if (-not $python) { throw "Python no está disponible: no se puede crear el entorno virtual." }
        $pythonArgs = @()
        if ((Split-Path $python -Leaf) -eq "py.exe") { $pythonArgs = @("-3") }
        Invoke-External $python ($pythonArgs + @("-m", "venv", $Manifest.python.venv))
        Write-Ok "Entorno virtual creado"
    }

    if ($CheckOnly) {
        & $venvPython -c "import fastapi, serial, pytest" 2>$null
        if ($LASTEXITCODE -eq 0) { Write-Ok "Paquetes de Python presentes"; Add-Result "Paquetes Python" "OK" "" }
        else { Write-Fail "Faltan paquetes de Python"; Add-Result "Paquetes Python" "FALTA" "pip install" }
        return
    }
    Invoke-External $venvPython @("-m", "pip", "install", "--quiet", "--upgrade", "pip")
    foreach ($requirements in $Manifest.python.requirements) {
        Invoke-External $venvPython @("-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", $requirements)
        Write-Ok "pip install -r $requirements"
    }
    Add-Result "Paquetes Python" "OK" (($Manifest.python.requirements) -join ", ")
}

# ============================================================================
#  Node: dependencias de cada proyecto
# ============================================================================
function Ensure-NodeProjects {
    Write-Step "Dependencias de Node"
    foreach ($project in $Manifest.node.projects) {
        $projectDir = Join-Path $RepoRoot $project
        $hasModules = Test-Path (Join-Path $projectDir "node_modules")
        if ($CheckOnly) {
            if ($hasModules) { Write-Ok "$project/node_modules presente"; Add-Result "npm ($project)" "OK" "" }
            else { Write-Fail "$project/node_modules no existe"; Add-Result "npm ($project)" "FALTA" "npm install" }
            continue
        }
        # npm ci reproduce exactamente package-lock.json; si no hay lock, npm install.
        $verb = if (Test-Path (Join-Path $projectDir "package-lock.json")) { "ci" } else { "install" }
        Invoke-External "npm.cmd" @($verb, "--no-audit", "--no-fund", "--loglevel=error") $projectDir
        Write-Ok "npm $verb en $project"
        Add-Result "npm ($project)" "OK" "npm $verb"
    }
}

# ============================================================================
#  Arduino: core, librerías y compilación de prueba
# ============================================================================
function Ensure-Arduino {
    if ($SkipFirmware) { return }
    Write-Step "Toolchain de Arduino"
    $cli = Get-ToolPath "Arduino CLI"
    if (-not $cli) { Write-Warn "Arduino CLI no disponible: se omite el firmware"; Add-Result "Firmware" "omitido" "sin arduino-cli"; return }
    $arduino = $Manifest.arduino

    $installedCores = (& $cli core list 2>$null | Out-String)
    $installedLibs = (& $cli lib list 2>$null | Out-String)
    $libraries = @($arduino.libraries)
    if ($IncludeOptional) { $libraries += @($arduino.optionalLibraries) }

    if ($CheckOnly) {
        foreach ($core in $arduino.cores) {
            if ($installedCores -match [regex]::Escape($core)) { Write-Ok "Core $core" } else { Write-Fail "Falta el core $core" }
        }
        foreach ($library in $libraries) {
            $libraryPattern = [regex]::Escape($library)
            if ($installedLibs -match $libraryPattern) { Write-Ok "Librería $library" } else { Write-Fail "Falta la librería $library" }
        }
        return
    }

    Invoke-External $cli @("core", "update-index")
    foreach ($core in $arduino.cores) {
        if ($installedCores -match [regex]::Escape($core)) { Write-Ok "Core $core ya instalado" }
        else { Invoke-External $cli @("core", "install", $core); Write-Ok "Core $core instalado" }
    }
    foreach ($library in $libraries) {
        if ($installedLibs -match [regex]::Escape($library)) { Write-Ok "Librería $library ya instalada" }
        else { Invoke-External $cli @("lib", "install", $library); Write-Ok "Librería $library instalada" }
    }
    Add-Result "Arduino (core + librerías)" "OK" (($libraries) -join ", ")

    if (-not $SkipVerify) {
        foreach ($board in $arduino.verifyBoards) {
            Invoke-External $cli @("compile", "--fqbn", $board, $arduino.verifySketch)
            Write-Ok "Firmware compila para $board"
        }
        Add-Result "Compilación del firmware" "OK" (($arduino.verifyBoards) -join ", ")
    }
}

# ============================================================================
#  backend/.env para desarrollo
# ============================================================================
function New-RandomSecret {
    $bytes = New-Object byte[] 48
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return ([Convert]::ToBase64String($bytes) -replace "[+/=]", "x")
}

function Ensure-EnvFile {
    Write-Step "Configuración (backend/.env)"
    $target = Join-Path $RepoRoot $Manifest.env.target
    if ((Test-Path $target) -and -not $ForceEnv) {
        Write-Ok "$($Manifest.env.target) ya existe (no se modifica; usá -ForceEnv para regenerarlo)"
        Add-Result ".env" "OK" "existente"
        return
    }
    if ($CheckOnly) { Write-Fail "No existe $($Manifest.env.target)"; Add-Result ".env" "FALTA" ""; return }

    $lines = Get-Content (Join-Path $RepoRoot $Manifest.env.template) -Encoding UTF8
    $secret = New-RandomSecret
    foreach ($property in $Manifest.env.overrides.PSObject.Properties) {
        $value = $property.Value.Replace("{DEV_EMAIL}", $DevEmail).Replace("{RANDOM_SECRET}", $secret)
        $pattern = "^\s*" + [regex]::Escape($property.Name) + "="
        $replaced = $false
        $lines = $lines | ForEach-Object {
            if ($_ -match $pattern) { $replaced = $true; "$($property.Name)=$value" } else { $_ }
        }
        if (-not $replaced) { $lines += "$($property.Name)=$value" }
    }
    # UTF-8 sin BOM: python-dotenv lee mal el BOM en la primera variable.
    [System.IO.File]::WriteAllLines($target, [string[]]$lines, (New-Object System.Text.UTF8Encoding($false)))
    Write-Ok "Generado $($Manifest.env.target) (simulador, login de desarrollo con $DevEmail)"
    Add-Result ".env" "generado" "SERIAL_PORT=simulator"
}

# ============================================================================
#  Verificación y arranque
# ============================================================================
function Invoke-Verification {
    if ($SkipVerify -or $CheckOnly) { return }
    Write-Step "Verificación"
    foreach ($check in $Manifest.verify) {
        try {
            $arguments = @($check.args | ForEach-Object { Expand-Template $_ })
            Invoke-External (Expand-Template $check.command) $arguments (Join-Path $RepoRoot $check.workdir)
            Write-Ok $check.name
            Add-Result $check.name "OK" ""
        } catch {
            Write-Fail "$($check.name): $($_.Exception.Message)"
            Add-Result $check.name "FALLÓ" "ver install.log"
        }
    }
}

function Start-App {
    Write-Step "Levantando la aplicación"
    foreach ($part in @("backend", "frontend")) {
        $config = $Manifest.run.$part
        $arguments = @($config.args | ForEach-Object { Expand-Template $_ })
        $commandLine = "& '{0}' {1}" -f (Expand-Template $config.command), (($arguments | ForEach-Object { "'$_'" }) -join " ")
        $title = "`$Host.UI.RawUI.WindowTitle = 'Central de Confort - $part'"
        Start-Process powershell.exe -WorkingDirectory (Join-Path $RepoRoot $config.workdir) `
            -ArgumentList @("-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "$title; $commandLine")
        Write-Ok "$part iniciado en una ventana nueva"
    }
    $health = $Manifest.run.backend.healthUrl
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try { Invoke-RestMethod $health -TimeoutSec 2 | Out-Null; Write-Ok "Backend responde en $health"; break }
        catch { Start-Sleep -Seconds 1 }
    }
    Start-Sleep -Seconds 3
    Start-Process $Manifest.run.frontend.url
    Write-Host ""
    Write-Host "  Abrí $($Manifest.run.frontend.url) e ingresá con el email de desarrollo: $DevEmail" -ForegroundColor Green
}

# ============================================================================
#  Programa principal
# ============================================================================
Set-Content -Path $LogFile -Value "Instalación iniciada $(Get-Date -Format s)" -Encoding UTF8
Write-Host "Central de Confort - instalador de desarrollo" -ForegroundColor White
Write-Host "Repositorio: $RepoRoot"
if ($CheckOnly) { Write-Host "Modo diagnóstico: no se instala nada." -ForegroundColor Yellow }

$exitCode = 0
try {
    Update-SessionPath
    Ensure-Tools
    Ensure-PythonEnv
    Ensure-NodeProjects
    Ensure-Arduino
    Ensure-EnvFile
    Invoke-Verification
} catch {
    Write-Fail $_.Exception.Message
    Add-Result "Instalación" "INTERRUMPIDA" $_.Exception.Message
    $exitCode = 1
}

Write-Step "Resumen"
$Summary | Format-Table -AutoSize | Out-String | Write-Host
$failed = @($Summary | Where-Object { $_.Estado -in @("FALTA", "FALLÓ", "INTERRUMPIDA") })
if ($failed.Count -gt 0) {
    $exitCode = 1
    Write-Host "Hay componentes pendientes. Detalle completo en: $LogFile" -ForegroundColor Yellow
} else {
    Write-Host "Todo listo." -ForegroundColor Green
    Write-Host "  Levantar la app:  installer\run.cmd   (o  .\install.cmd -Run)"
}

if ($Run -and $exitCode -eq 0 -and -not $CheckOnly) { Start-App }
exit $exitCode
