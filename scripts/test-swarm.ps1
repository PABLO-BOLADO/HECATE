# HECATE · prueba de integración del enjambre heterogéneo.
#
# Comprueba la cadena completa del ingress, extremo a extremo, con **dos procesos reales**:
#
#   1. el nodo A recibe un `POST /v1/completions` pidiendo un modelo que **no** sirve;
#   2. A consulta al `ExpertRouter`, que elige el experto remoto del nodo B;
#   3. A reenvía la petición por HTTP al ingress de B;
#   4. B ejecuta y responde;
#   5. la respuesta que ve el cliente lleva `"forwarded": true` y `"served_by": "nodo-b"`.
#
# Ésta es la propiedad que hace que el clúster sea un clúster y no dos servidores: **el nodo que
# recibe la petición no es el que la atiende**.
#
# Uso:
#   pwsh -File scripts/test-swarm.ps1
#   pwsh -File scripts/test-swarm.ps1 -TimeoutSeconds 30
#
# Código de salida: 0 si todas las comprobaciones pasan, 1 si alguna falla.
#
# Aviso de honestidad: los dos nodos usan `--mock-backend`. Esto verifica **el enrutamiento y el
# transporte**, no la inferencia: el motor mock devuelve texto determinista y no ejecuta un
# modelo. Un test con motor real exige `llama-server` en marcha y se documenta aparte
# (`docs/benchmarks/llama-cpp-setup.md`).

[CmdletBinding()]
param(
    [int]$TimeoutSeconds = 20,
    [int]$PortA = 18080,
    [int]$PortB = 18081,
    [int]$WorkerA = 17410,
    [int]$WorkerB = 17411
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = Split-Path -Parent $PSScriptRoot
# El binario se busca donde `cargo` lo deja, que **no siempre** es `<repo>/target`: el proyecto
# exige `CARGO_TARGET_DIR` fuera del arbol para no llenarlo de artefactos
# (`scripts/verify.sh` lo exporta). Sin esta linea el script fallaba con «falta el binario» en
# cualquier maquina que respetara esa regla, y el mensaje invitaba a compilarlo donde no va.
$destino = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { Join-Path $root 'target' }
$exe = Join-Path $destino 'release\hecate-node.exe'

$checks = 0
$failures = [System.Collections.Generic.List[string]]::new()

function Write-Check {
    param([string]$Name, [bool]$Ok, [string]$Detail = '')

    $script:checks++
    if ($Ok) {
        Write-Host ("  . {0}" -f $Name)
    }
    else {
        $message = if ($Detail) { "$Name - $Detail" } else { $Name }
        Write-Host ("  x {0}" -f $message) -ForegroundColor Red
        $script:failures.Add($message)
    }
}

function Wait-Ingress {
    param([int]$Port)

    $deadline = [DateTime]::UtcNow.AddSeconds($script:TimeoutSeconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        try {
            $client = [System.Net.Sockets.TcpClient]::new()
            $client.Connect('127.0.0.1', $Port)
            $client.Close()
            return $true
        }
        catch {
            Start-Sleep -Milliseconds 100
        }
    }
    return $false
}

function Invoke-Completion {
    param([int]$Port, [hashtable]$Body)

    $json = $Body | ConvertTo-Json -Compress
    $response = Invoke-WebRequest -UseBasicParsing -Method Post `
        -Uri ("http://127.0.0.1:{0}/v1/completions" -f $Port) `
        -ContentType 'application/json' `
        -Body $json `
        -TimeoutSec $TimeoutSeconds
    return $response.Content | ConvertFrom-Json
}

Write-Host ''
Write-Host 'HECATE · prueba de enjambre heterogéneo' -ForegroundColor Cyan
Write-Host ''

if (-not (Test-Path -LiteralPath $exe)) {
    Write-Host ("  x falta el binario: {0}" -f $exe) -ForegroundColor Red
    Write-Host '    ejecuta: cargo build --release -p hecate_node' -ForegroundColor Yellow
    exit 1
}

$processes = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()

try {
    # --- Nodo B: sirve `ncm-code` y no sabe nada de A.
    Write-Host 'arrancando nodo B (ncm-code, ingress en 18081)'
    $nodeB = Start-Process -FilePath $exe -PassThru -NoNewWindow -RedirectStandardOutput 'NUL' `
        -ArgumentList @(
        'serve', '--node-id', 'nodo-b',
        '--layers', '6-11',
        '--listen', ("127.0.0.1:{0}" -f $WorkerB),
        '--model', 'ncm-code',
        '--ingress', ("127.0.0.1:{0}" -f $PortB),
        '--mock-backend',
        # Sin guardián (perfila el host y no aporta a esta prueba) y sin mDNS (multicast no es
        # determinista; aquí se usa una semilla explícita para que el test sea reproducible).
        '--no-guard', '--no-discovery'
    )
    $processes.Add($nodeB)

    # --- Nodo A: sirve `ncm-chat` y conoce a B sólo por la semilla.
    Write-Host 'arrancando nodo A (ncm-chat, ingress en 18080, semilla hacia B)'
    $nodeA = Start-Process -FilePath $exe -PassThru -NoNewWindow -RedirectStandardOutput 'NUL' `
        -ArgumentList @(
        'serve', '--node-id', 'nodo-a',
        '--layers', '0-5',
        '--listen', ("127.0.0.1:{0}" -f $WorkerA),
        '--model', 'ncm-chat',
        '--ingress', ("127.0.0.1:{0}" -f $PortA),
        '--mock-backend',
        '--no-guard', '--no-discovery',
        # El modelo del par se declara **explícitamente**: sin él, el par se registra pero no
        # recibe reenvíos (rellenarlo con el modelo local haría que el router enviara al par
        # peticiones de un modelo que no sirve).
        '--ingress-seed', ("nodo-b=http://127.0.0.1:{0},ncm-code" -f $PortB)
    )
    $processes.Add($nodeA)

    Write-Host ''
    Write-Check 'el ingress de B abre' (Wait-Ingress -Port $PortB)
    Write-Check 'el ingress de A abre' (Wait-Ingress -Port $PortA)

    # --- 1. A atiende lo suyo en local.
    Write-Host ''
    Write-Host 'caso 1 · A pide un modelo que sí sirve'
    $local = Invoke-Completion -Port $PortA -Body @{ prompt = 'hola'; max_tokens = 3 }
    Write-Check 'no se reenvía' ($local.forwarded -eq $false) ("forwarded={0}" -f $local.forwarded)
    Write-Check 'lo atiende A' ($local.served_by -eq 'nodo-a') ("served_by={0}" -f $local.served_by)
    Write-Check 'devuelve texto' ([bool]$local.text) ("text='{0}'" -f $local.text)

    # --- 2. A pide un modelo que sólo tiene B: debe reenviar.
    Write-Host ''
    Write-Host 'caso 2 · A pide un modelo que sólo sirve B'
    $forwarded = Invoke-Completion -Port $PortA -Body @{
        prompt     = 'escribe codigo'
        model_id   = 'ncm-code'
        max_tokens = 3
    }
    Write-Check 'se reenvía' ($forwarded.forwarded -eq $true) ("forwarded={0}" -f $forwarded.forwarded)
    Write-Check 'lo atiende B' ($forwarded.served_by -eq 'nodo-b') ("served_by={0}" -f $forwarded.served_by)
    Write-Check 'el experto es el remoto' ($forwarded.expert -eq 'nodo-b@ncm-code') ("expert={0}" -f $forwarded.expert)
    Write-Check 'devuelve texto' ([bool]$forwarded.text) ("text='{0}'" -f $forwarded.text)

    # --- 3. Un modelo que no existe en ningún nodo falla con 404 y lo dice.
    Write-Host ''
    Write-Host 'caso 3 · un modelo que no existe en ningún nodo'
    $status = 0
    try {
        $null = Invoke-Completion -Port $PortA -Body @{ prompt = 'x'; model_id = 'no-existe' }
    }
    catch {
        $status = [int]$_.Exception.Response.StatusCode
    }
    Write-Check 'devuelve 404' ($status -eq 404) ("status={0}" -f $status)

    # --- 4. Un prompt vacío se rechaza antes de tocar la red.
    Write-Host ''
    Write-Host 'caso 4 · prompt vacío'
    $status = 0
    try {
        $null = Invoke-Completion -Port $PortA -Body @{ prompt = '   ' }
    }
    catch {
        $status = [int]$_.Exception.Response.StatusCode
    }
    Write-Check 'devuelve 400' ($status -eq 400) ("status={0}" -f $status)

    Write-Host ''
    if ($failures.Count -eq 0) {
        Write-Host ("OK: {0} comprobaciones, 0 fallos" -f $checks) -ForegroundColor Green
        Write-Host 'el ingress enruta a expertos locales y remotos con procesos reales' -ForegroundColor Green
        exit 0
    }
    Write-Host ("FALLO: {0} de {1} comprobaciones" -f $failures.Count, $checks) -ForegroundColor Red
    exit 1
}
finally {
    foreach ($process in $processes) {
        if (-not $process.HasExited) {
            try {
                $process.Kill()
                $process.WaitForExit(5000) | Out-Null
            }
            catch {
                Write-Warning ("no se pudo terminar el proceso {0}" -f $process.Id)
            }
        }
        $process.Dispose()
    }
}
