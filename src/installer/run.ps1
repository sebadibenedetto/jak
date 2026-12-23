<#
.SYNOPSIS
  Levanta backend y frontend en ventanas separadas usando la configuración de dependencies.json.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Manifest = Get-Content (Join-Path $PSScriptRoot "dependencies.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$VenvPython = Join-Path $RepoRoot (Join-Path $Manifest.python.venv "Scripts\python.exe")

if (-not (Test-Path $VenvPython)) {
    Write-Host "No está instalado el entorno. Ejecutá primero install.cmd" -ForegroundColor Red
    exit 1
}

foreach ($part in @("backend", "frontend")) {
    $config = $Manifest.run.$part
    $command = $config.command.Replace("{VENV_PYTHON}", $VenvPython)
    $arguments = @($config.args | ForEach-Object { $_.Replace("{VENV_PYTHON}", $VenvPython) })
    $commandLine = "& '{0}' {1}" -f $command, (($arguments | ForEach-Object { "'$_'" }) -join " ")
    $title = "`$Host.UI.RawUI.WindowTitle = 'Central de Confort - $part'"
    Start-Process powershell.exe -WorkingDirectory (Join-Path $RepoRoot $config.workdir) `
        -ArgumentList @("-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "$title; $commandLine")
    Write-Host "  $part iniciado" -ForegroundColor Green
}

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    try { Invoke-RestMethod $Manifest.run.backend.healthUrl -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep -Seconds 1 }
}
Start-Sleep -Seconds 3
Start-Process $Manifest.run.frontend.url
Write-Host "  App: $($Manifest.run.frontend.url)  ·  API: http://127.0.0.1:8000/docs" -ForegroundColor Cyan
