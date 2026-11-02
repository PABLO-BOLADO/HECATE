#Requires -Version 5.1
<#
.SYNOPSIS
    Prueba de empapado: una peticion cada N segundos durante horas, con una foto del proceso.

.DESCRIPCION
    Lanza un nodo `hecate-node serve` con backend simulado y le manda una peticion cada
    `-IntervalSec` segundos hasta agotar `-Hours`. Cada `-SampleEvery` peticiones anota una
    fila con la hora, el RSS, los descriptores abiertos, las peticiones en vuelo, el total
    del nodo y los percentiles de las latencias medidas.

    La pregunta que responde no es "que latencia tiene" -eso lo hace `bench`- sino "sigue
    teniendo la misma latencia dentro de cuatro horas". Un servidor que filtra un descriptor,
    que no libera una peticion en vuelo o que acumula RSS aparece como una pendiente en las
    columnas RSS o FD mucho antes de que nadie note nada en produccion.

.QUE NO HACE
    **No ejecuta las cuatro horas por su cuenta.** El script *puede*, pero una sesion de
    trabajo no debe quedarse cuatro horas esperando: se lanza a mano, en una maquina que no
    se vaya a suspender, y se lee el CSV al dia siguiente. `-Hours` existe para que el
    operador decida; el valor por omision es el del ticket (4).

.PARAMETER Hours
    Duracion total. 4 por omision.

.PARAMETER IntervalSec
    Segundos entre peticiones. 10 por omision, que son 1440 peticiones en cuatro horas.

.PARAMETER SampleEvery
    Cada cuantas peticiones se escribe una fila del CSV. 100 por omision.

.PARAMETER Port
    Puerto del ingress. 17080 por omision, elegido para no chocar con el 17010 por omision ni
    con los que usan los tests.

.PARAMETER OutDir
    Carpeta donde dejar el CSV y el log del nodo. Por omision, `target/soak` fuera de OneDrive.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/soak-test.ps1 -Hours 4

.EXAMPLE
    # Una smoke de dos minutos que valida el script sin esperar cuatro horas.
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/soak-test.ps1 -Hours 0.03

.NOTES
    Windows y PowerShell a proposito: el proyecto se desarrolla en Windows, `Get-Process`
    da RSS y handles sin dependencias, y el nodo se compila aqui. No hay version bash porque
    `/proc/<pid>/fd` y el RSS de Linux dan las mismas columnas con otro codigo, y mantener
    dos scripts que dicen medir lo mismo es la forma mas rapida de que dejen de medirlo.
#>
[CmdletBinding()]
param(
    [double]$Hours = 4,
    [int]$IntervalSec = 10,
    [int]$SampleEvery = 100,
    [int]$Port = 17080,
    [string]$OutDir = ''
)

$ErrorActionPreference = 'Stop'

$repo = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($OutDir)) {
    # Fuera de OneDrive: el CSV crece y no debe viajar en la sincronizacion.
    #
    # El destino se pregunta a cargo en vez de deducirlo de la ruta del repositorio.
    # La version anterior usaba `Split-Path -Parent $repo`, que da el Escritorio, y el
    # Escritorio esta DENTRO de OneDrive: el comentario decia "fuera" y el codigo
    # escribia dentro. Medido el 2026-10-29: los tres ficheros de la primera prueba
    # (soak-20261029-174211.*) aparecieron en
    # `OneDrive\Escritorio\hecate-target\soak`. `target` ya vive fuera por la union
    # de directorios, asi que colgar el CSV de ahi mantiene una sola regla: lo que se
    # regenera no se sincroniza.
    $OutDir = ''
    try {
        $meta = cargo metadata --no-deps --format-version 1 2>$null | ConvertFrom-Json
        if ($meta -and $meta.target_directory) {
            $OutDir = Join-Path $meta.target_directory 'soak'
        }
    } catch {
        # cargo no esta en el PATH: se cae al target del repositorio, que sigue
        # sirviendo aunque acabe dentro de OneDrive. Mejor un CSV mal ubicado que
        # una prueba que no arranca.
    }
    if ([string]::IsNullOrWhiteSpace($OutDir)) {
        $OutDir = Join-Path $repo 'target\soak'
    }
}
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Force -Path $OutDir | Out-Null }

$bin = Join-Path $repo 'target\debug\hecate-node.exe'
if (-not (Test-Path $bin)) {
    throw "no esta el binario en $bin. Compila antes: cargo build -p hecate_node"
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$csv = Join-Path $OutDir "soak-$stamp.csv"
$nodeLog = Join-Path $OutDir "soak-$stamp.node.log"

$total = [int]($Hours * 3600 / $IntervalSec)
if ($total -lt 1) { throw "-Hours y -IntervalSec dan 0 peticiones: $Hours * 3600 / $IntervalSec" }

Write-Host ("soak: {0:N0} peticiones cada {1}s = {2:N1} h, foto cada {3}" -f $total, $IntervalSec, $Hours, $SampleEvery)
Write-Host "  csv:  $csv"
Write-Host "  log:  $nodeLog"
Write-Host "  bin:  $bin"

# `--no-guard` porque el guardin del host pausaria el nodo si la maquina se pone nerviosa, y
# entonces el soak mediria la carga del escritorio en vez del nodo. `--no-discovery` porque un
# soak no necesita pares y mDNS mete ruido de red en la medicion.
$nodeArgs = @(
    'serve',
    '--node-id', 'soak',
    '--listen', "127.0.0.1:$($Port + 1)",
    '--ingress', "127.0.0.1:$Port",
    '--mock-backend',
    '--no-guard',
    '--no-discovery',
    '--layers', '0-1',
    '--skill', 'soak-model=general'
)

$node = Start-Process -FilePath $bin -ArgumentList $nodeArgs -PassThru `
    -RedirectStandardOutput $nodeLog -RedirectStandardError "$nodeLog.err" -WindowStyle Hidden

function Wait-Ingress {
    param([int]$Port, [int]$TimeoutSec = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2 -UseBasicParsing
            if ($r.StatusCode -eq 200) { return $true }
        } catch {
            Start-Sleep -Milliseconds 250
        }
    }
    return $false
}

try {
    if (-not (Wait-Ingress -Port $Port)) {
        throw "el nodo no contesto /health en 30 s. Mira $nodeLog"
    }

    'sample,timestamp,elapsed_s,requests,rss_mb,handles,in_flight,requests_total,p50_ms,p95_ms,max_ms,errors' |
        Set-Content -Path $csv -Encoding utf8

    $latencias = [System.Collections.Generic.List[double]]::new()
    $errores = 0
    $inicio = Get-Date

    for ($i = 1; $i -le $total; $i++) {
        $t0 = Get-Date
        try {
            $body = @{ prompt = "soak $i"; max_tokens = 8 } | ConvertTo-Json -Compress
            $null = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/v1/completions" `
                -Method Post -Body $body -ContentType 'application/json' `
                -TimeoutSec 30 -UseBasicParsing
        } catch {
            $errores++
        }
        $latencias.Add(((Get-Date) - $t0).TotalMilliseconds)

        if ($i % $SampleEvery -eq 0 -or $i -eq $total) {
            $proc = Get-Process -Id $node.Id -ErrorAction SilentlyContinue
            if (-not $proc) { throw "el nodo murio en la peticion $i. Mira $nodeLog" }

            $metricas = $null
            try {
                $metricas = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/metrics" -TimeoutSec 5
            } catch {
                # Un /v1/metrics que falla es un dato, no un motivo para abortar el soak.
            }

            $ordenadas = $latencias | Sort-Object
            $n = $ordenadas.Count
            $p50 = $ordenadas[[int][Math]::Floor($n * 0.50)]
            $p95 = $ordenadas[[Math]::Min($n - 1, [int][Math]::Floor($n * 0.95))]
            $max = $ordenadas[$n - 1]
            $transcurrido = ((Get-Date) - $inicio).TotalSeconds

            $inFlight = ''
            $reqTotal = ''
            if ($null -ne $metricas) {
                if ($null -ne $metricas.in_flight) { $inFlight = $metricas.in_flight }
                if ($null -ne $metricas.requests_total) { $reqTotal = $metricas.requests_total }
            }

            $fila = '{0},{1:o},{2:N1},{3},{4:N1},{5},{6},{7},{8:N1},{9:N1},{10:N1},{11}' -f `
                ($i / $SampleEvery), $inicio.AddSeconds($transcurrido), $transcurrido, $i,
                ($proc.WorkingSet64 / 1MB), $proc.HandleCount, $inFlight, $reqTotal,
                $p50, $p95, $max, $errores
            $fila | Add-Content -Path $csv -Encoding utf8

            Write-Host ("  [{0,5}/{1}] rss {2,7:N1} MB  fd {3,5}  p50 {4,6:N1}  p95 {5,6:N1} ms  err {6}" -f `
                    $i, $total, ($proc.WorkingSet64 / 1MB), $proc.HandleCount, $p50, $p95, $errores)
        }

        Start-Sleep -Seconds $IntervalSec
    }

    Write-Host ''
    Write-Host "soak terminado: $total peticiones, $errores errores, csv en $csv"
    Write-Host 'Lee la pendiente de rss_mb y de handles. Una recta plana es el resultado bueno;'
    Write-Host 'una recta que sube es una fuga, aunque la latencia aun no se haya enterado.'
} finally {
    if ($node -and -not $node.HasExited) {
        Stop-Process -Id $node.Id -Force -ErrorAction SilentlyContinue
    }
}
