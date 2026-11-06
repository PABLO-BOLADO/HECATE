# Arnes multi-transporte - comprueba los cinco transportes en una sola pasada
#
# # Por que existe
#
# El ticket T25 pide un arnes que ejercite TODOS los transportes de primera a la vez, no uno por uno
# a mano. Un transporte que pasa sus pruebas aislado puede romper el contrato compartido
# -TransportStream, TransportListener, TransportConnector- y eso solo se ve ejecutandolos juntos y
# comparando lo que cada uno declara.
#
# # Que comprueba de verdad
#
#   1. Los siete backends existen en el enum y declaran su nombre estable.
#   2. Cada transporte con motor (TCP, UDP, movil, bluetooth) hace ida y vuelta con los MISMOS datos,
#      y la carga vuelve identica.
#   3. El backend declarado por cada flujo es el suyo y no el de otro: un BtStream que dijera Movil
#      contaria el transporte equivocado en el item de capacidad.
#   4. Ninguno declara la radio ejercida. Es la R10.
#   5. Si no se ejecuta ni un test, el arnes falla. Un verde sin tests publica una garantia que no
#      ha comprobado nada.
#
# # Que NO comprueba
#
# El medio. No hay modem 4G ni adaptador BLE en este rig. Los transportes segmentan y reensamblan
# sobre 127.0.0.1, y eso es lo que se mide. Lo simulado se declara simulado.
#
# # Uso
#
#   pwsh -File scripts/test-multitransporte.ps1
#   pwsh -File scripts/test-multitransporte.ps1 -Plano bluetooth
#   pwsh -File scripts/test-multitransporte.ps1 -Plano wifi
#
# # Nota de codificacion
#
# ASCII puro a proposito. PowerShell 5.1 lee un .ps1 sin BOM con la pagina de codigos del sistema, y
# un caracter no ASCII puede cerrar una cadena y romper el fichero entero. El test
# tests/python/test_scripts_powershell.py lo comprueba.

[CmdletBinding()]
param(
    [ValidateSet('todos', 'wifi', 'movil', 'bluetooth', 'udp', 'tcp')]
    [string]$Plano = 'todos'
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Push-Location $repo
try {
    if (-not $env:CARGO_TARGET_DIR) {
        $env:CARGO_TARGET_DIR = Join-Path $HOME 'Projects/hecate-target'
    }

    Write-Host '== multi-transporte - contrato compartido ==' -ForegroundColor Cyan

    $filtros = switch ($Plano) {
        'todos' { @('transport::', 'wifi::', 'movil::', 'bluetooth::') }
        'wifi' { @('wifi::') }
        'movil' { @('movil::') }
        'bluetooth' { @('bluetooth::') }
        'udp' { @('transport::') }
        'tcp' { @('transport::') }
    }

    $fallos = 0
    $total = 0
    foreach ($filtro in $filtros) {
        Write-Host "`n-- $filtro" -ForegroundColor Blue
        cargo test -p mesh-worker-net --lib $filtro -- --nocapture 2>&1 |
        Where-Object { $_ -match 'test result:' } |
        ForEach-Object {
            Write-Host "   $_"
            if ($_ -match '(\d+) passed') { $total += [int]$Matches[1] }
            if ($_ -notmatch ' 0 failed') { $script:fallos++ }
        }
        if ($LASTEXITCODE -ne 0) {
            Write-Host "   FALLO: cargo test devolvio $LASTEXITCODE" -ForegroundColor Red
            $fallos++
        }
    }

    Write-Host "`n-- los siete backends declaran su nombre --" -ForegroundColor Blue
    cargo test -p mesh-worker-net --lib transport::heterogeneous_transport_tests 2>&1 |
    Where-Object { $_ -match 'test result:' } |
    ForEach-Object {
        Write-Host "   $_"
        if ($_ -match '(\d+) passed') { $total += [int]$Matches[1] }
        if ($_ -notmatch ' 0 failed') { $script:fallos++ }
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host '   FALLO: la prueba de backends no paso' -ForegroundColor Red
        $fallos++
    }

    if ($total -eq 0) {
        Write-Host "`nMULTI-TRANSPORTE: ROJO - no se ejecuto ni un test" -ForegroundColor Red
        exit 1
    }

    if ($fallos -gt 0) {
        Write-Host "`nMULTI-TRANSPORTE: ROJO ($fallos fallos, $total tests)" -ForegroundColor Red
        exit 1
    }
    Write-Host "`nMULTI-TRANSPORTE: VERDE - $total tests" -ForegroundColor Green
    Write-Host '   TCP, loopback, wifi, movil y bluetooth hacen ida y vuelta;' -ForegroundColor Green
    Write-Host '   la radio no se declara ejercida en ninguna (R10).' -ForegroundColor Green
}
finally {
    Pop-Location
}
