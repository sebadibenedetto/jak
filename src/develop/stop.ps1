<#
.SYNOPSIS
  Detiene cualquier proceso que esté escuchando en los puertos del entorno de desarrollo (8000 y 5173).
  Útil si una sesión anterior quedó colgada.
#>
$ports = @(8000, 5173)
$stopped = 0
foreach ($port in $ports) {
    $owners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
                Select-Object -ExpandProperty OwningProcess -Unique)
    foreach ($owner in $owners) {
        $process = Get-Process -Id $owner -ErrorAction SilentlyContinue
        $name = if ($process) { $process.ProcessName } else { "?" }
        & taskkill.exe /PID $owner /T /F 2>&1 | Out-Null
        Write-Host "  Puerto ${port}: detenido $name (PID $owner)" -ForegroundColor Yellow
        $stopped++
    }
}
if ($stopped -eq 0) { Write-Host "  No había nada corriendo en los puertos $($ports -join ', ')." -ForegroundColor Green }
