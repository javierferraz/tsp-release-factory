# Desde S-1711 el instalador Inno de la suite reabre la app tras una instalacion silenciosa
# ([Run] nowait skipifnotsilent). Los smokes la abren y la cierran ellos: esta funcion espera
# un momento a que aparezca, la cierra y devuelve $true. Con un instalador anterior devuelve $false.
function Close-Reopened([string] $exe, [int] $AppearSeconds = 10, [int] $AliveSeconds = 8) {
    $deadline = (Get-Date).AddSeconds($AppearSeconds)
    do {
        $app = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe } | Select-Object -First 1
        if ($app) { break }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $deadline)
    if (-not $app) { return $false }
    # Que acabe de arrancar: cortada a medias podria dejar sus ajustes a medio escribir.
    Start-Sleep -Seconds $AliveSeconds
    & taskkill.exe /PID $app.Id /T *> $null
    [void] $app.WaitForExit(10000)
    Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe } | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    return $true
}
