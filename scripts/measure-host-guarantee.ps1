# HECATE · medición de la garantía de convivencia con el host.
#
# El contrato que se quiere verificar (`docs/data-architecture/host-coexistence.md`):
#
#   * la CPU que consume el enjambre no supera el 30 % del equipo en p50 ni el 50 % en p95;
#   * la memoria que retiene no supera el 30 % de la RAM total del nodo;
#   * la latencia p95 no se degrada más de 2x cuando el host está al 80 %.
#
# El tercer punto es el que casi nunca se mide y el que de verdad rompe una demo: un enjambre
# que va perfecto con el equipo vacío y se arrastra cuando el usuario abre el navegador.
#
# Dos mediciones distintas, a propósito:
#
#   * huella del proceso (CPU/RAM) - se muestrean mientras un clúster de 3 nodos atiende
#     tráfico de forma continua durante toda la ventana (el bench se relanza al terminar);
#   * latencia - una pasada corta del benchmark, que es la que produce la tabla p50/p95/p99.
#
# Uso:
#   pwsh -File scripts/measure-host-guarantee.ps1
#   pwsh -File scripts/measure-host-guarantee.ps1 -Seconds 30 -Out docs/benchmarks/host-guarantee.json
#   pwsh -File scripts/measure-host-guarantee.ps1 -SkipLoad     # sólo la mitad en reposo
#   pwsh -File scripts/measure-host-guarantee.ps1 -Backend llama_cpp -BackendUrl http://127.0.0.1:8080
#
# Con `-Backend mock` (por defecto) se mide el **camino del plano de control** por gRPC. Con un
# motor real se mide el **camino del motor** por HTTP (`bench-engine`). Son dos latencias
# distintas y no se mezclan: la primera dice cuánto le afecta al enjambre la carga del host; la
# segunda, cuánto le afecta al motor. Publicar una como si fuera la otra sería el error que este
# proyecto lleva evitando desde el principio.
#
# Es de Windows porque `Get-Process` es la vía sin dependencias para leer CPU y RSS. En Linux
# el equivalente es `pidstat -p <pid> 1` o `/proc/<pid>/stat`; el método -deltas de tiempo de
# CPU entre muestras- es el mismo.

[CmdletBinding()]
param(
    [int]$Seconds = 20,
    [int]$IntervalMs = 250,
    [string]$Binary = "target/release/hecate-node.exe",
    [string]$Out = "",
    [int]$Requests = 400,
    [int]$Concurrency = 0,
    [ValidateSet("mock", "llama_cpp", "vllm", "mlc")]
    [string]$Backend = "mock",
    [string]$BackendUrl = "http://127.0.0.1:8080",
    [int]$Tokens = 8,
    [int]$Pairs = 1,
    [switch]$SkipLoad
)

$ErrorActionPreference = "Stop"

function Get-TotalRamGb {
    $bytes = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
    return [math]::Round($bytes / 1GB, 2)
}

function Get-Percentile {
    param([double[]]$Values, [double]$Percentile)
    if ($Values.Count -eq 0) { return 0.0 }
    $sorted = @($Values | Sort-Object)
    $rank = [math]::Ceiling(($Percentile / 100.0) * $sorted.Count) - 1
    if ($rank -lt 0) { $rank = 0 }
    return [math]::Round($sorted[$rank], 3)
}

function Get-Stat {
    param([System.Collections.Generic.List[double]]$Values)
    $array = $Values.ToArray()
    return [ordered]@{
        samples = $Values.Count
        p50     = Get-Percentile -Values $array -Percentile 50
        p95     = Get-Percentile -Values $array -Percentile 95
        max     = if ($Values.Count -gt 0) { [math]::Round(($array | Measure-Object -Maximum).Maximum, 3) } else { 0 }
    }
}

# Carga de CPU externa: procesos que giran ocupando un núcleo cada uno. Van aparte para que
# la carga sea real y no contamine las muestras del medidor.
function Start-CpuLoad {
    param([int]$Workers)
    $jobs = @()
    for ($index = 0; $index -lt $Workers; $index++) {
        $jobs += Start-Process -FilePath "powershell" -PassThru -WindowStyle Hidden -ArgumentList @(
            "-NoProfile", "-Command",
            '$end = (Get-Date).AddSeconds(900); while ((Get-Date) -lt $end) { $x = 0.0; for ($i = 0; $i -lt 50000; $i++) { $x += [math]::Sqrt($i) } }'
        )
    }
    return $jobs
}

function Stop-CpuLoad {
    param($Jobs)
    foreach ($job in $Jobs) {
        try { Stop-Process -Id $job.Id -Force -ErrorAction SilentlyContinue } catch { }
    }
}

function Get-HostLoadPercent {
    try {
        $sample = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -ErrorAction Stop |
        Where-Object { $_.Name -eq '_Total' }
        return [double]$sample.PercentProcessorTime
    }
    catch {
        return -1.0
    }
}

# Argumentos del benchmark, según el camino que se quiera medir.
function Get-BenchArguments {
    param([string]$ConcurrencyLevels)
    if ($Backend -eq "mock") {
        return @(
            "bench", "--mock", "--nodes", "3", "--requests", "$Requests",
            "--concurrency", $ConcurrencyLevels
        )
    }
    return @(
        "bench-engine", "--backend", $Backend, "--backend-url", $BackendUrl,
        "--nodes", "1", "--tokens", "$Tokens", "--requests", "$Requests",
        "--concurrency", $ConcurrencyLevels
    )
}

# Huella del proceso: se lanzan pasadas del benchmark de forma continua y se muestrean CPU y
# RSS del proceso HECATE mientras atiende tráfico. Así la ventana cubre uso sostenido y no el
# arranque.
function Measure-Footprint {
    param([string]$Label, [int]$ExternalLoadWorkers)

    $cores = [Environment]::ProcessorCount
    $totalRamGb = Get-TotalRamGb

    $loadJobs = @()
    if ($ExternalLoadWorkers -gt 0) {
        $loadJobs = Start-CpuLoad -Workers $ExternalLoadWorkers
        Start-Sleep -Seconds 4
    }

    $cpuSamples = New-Object System.Collections.Generic.List[double]
    $ramSamples = New-Object System.Collections.Generic.List[double]
    $hostSamples = New-Object System.Collections.Generic.List[double]
    $previousCpu = $null
    $previousAt = $null
    $deadline = (Get-Date).AddSeconds($Seconds)
    $nextHostSample = (Get-Date)
    $process = $null
    $logFile = [System.IO.Path]::GetTempFileName()

    try {
        while ((Get-Date) -lt $deadline) {
            if (-not $process -or $process.HasExited) {
                $arguments = Get-BenchArguments -ConcurrencyLevels "1,8,32"
                $process = Start-Process -FilePath $Binary -ArgumentList $arguments -PassThru `
                    -RedirectStandardOutput $logFile -RedirectStandardError "$logFile.err" `
                    -WindowStyle Hidden
                $previousCpu = $null
                Start-Sleep -Milliseconds 500
                continue
            }

            Start-Sleep -Milliseconds $IntervalMs
            $now = Get-Date
            $proc = Get-Process -Id $process.Id -ErrorAction SilentlyContinue
            if (-not $proc) { continue }

            $cpuSeconds = $proc.TotalProcessorTime.TotalSeconds
            if ($null -ne $previousCpu) {
                $elapsed = ($now - $previousAt).TotalSeconds
                if ($elapsed -gt 0) {
                    $percent = (($cpuSeconds - $previousCpu) / $elapsed / $cores) * 100.0
                    if ($percent -ge 0) { $cpuSamples.Add($percent) }
                    $ramSamples.Add(($proc.WorkingSet64 / 1GB / $totalRamGb) * 100.0)
                }
            }
            $previousCpu = $cpuSeconds
            $previousAt = $now

            # La carga del host se sondea una vez por segundo: consultarla en cada muestra
            # costaría más CPU que la que se está midiendo.
            if ($now -ge $nextHostSample) {
                $hostPercent = Get-HostLoadPercent
                if ($hostPercent -ge 0) { $hostSamples.Add($hostPercent) }
                $nextHostSample = $now.AddSeconds(1)
            }
        }
    }
    finally {
        if ($process -and -not $process.HasExited) {
            try { $process.Kill() } catch { }
        }
        Stop-CpuLoad -Jobs $loadJobs
        Remove-Item $logFile, "$logFile.err" -ErrorAction SilentlyContinue
    }

    return [ordered]@{
        label                 = $Label
        external_load_workers = $ExternalLoadWorkers
        cores                 = $cores
        total_ram_gb          = $totalRamGb
        cpu_percent_of_host   = Get-Stat -Values $cpuSamples
        ram_percent_of_total  = Get-Stat -Values $ramSamples
        host_busy_percent     = Get-Stat -Values $hostSamples
    }
}

# Latencia: una pasada corta del benchmark. Devuelve la tabla por nivel de concurrencia.
function Measure-Latency {
    param([string]$Label, [int]$ExternalLoadWorkers)

    $loadJobs = @()
    if ($ExternalLoadWorkers -gt 0) {
        $loadJobs = Start-CpuLoad -Workers $ExternalLoadWorkers
        Start-Sleep -Seconds 4
    }

    $logFile = [System.IO.Path]::GetTempFileName()
    try {
        $arguments = Get-BenchArguments -ConcurrencyLevels "1,8,32"
        $process = Start-Process -FilePath $Binary -ArgumentList $arguments -PassThru `
            -RedirectStandardOutput $logFile -RedirectStandardError "$logFile.err" `
            -WindowStyle Hidden
        $null = $process.WaitForExit(1800000)
        $stdout = if (Test-Path $logFile) { Get-Content $logFile -Raw } else { "" }
    }
    finally {
        Stop-CpuLoad -Jobs $loadJobs
        Remove-Item $logFile, "$logFile.err" -ErrorAction SilentlyContinue
    }

    $table = [ordered]@{}
    foreach ($line in ($stdout -split "`r?`n")) {
        if ($line -match '^\s*\d+\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(\d+)\s*$') {
            $table["concurrency_$($Matches[1])"] = [ordered]@{
                p50_ms         = [double]$Matches[2]
                p95_ms         = [double]$Matches[3]
                p99_ms         = [double]$Matches[4]
                throughput_rps = [double]$Matches[5]
                errors         = [int]$Matches[6]
            }
        }
    }
    return [ordered]@{
        label                 = $Label
        external_load_workers = $ExternalLoadWorkers
        by_concurrency        = $table
    }
}

if (-not (Test-Path $Binary)) {
    throw "no existe $Binary; compílalo con: cargo build --release -p hecate_node"
}

$cores = [Environment]::ProcessorCount
$totalRamGb = Get-TotalRamGb
Write-Host "HECATE · garantia de convivencia con el host"
Write-Host "  binario:  $Binary"
Write-Host "  nucleos:  $cores"
Write-Host "  RAM:      $totalRamGb GB"
Write-Host "  ventana:  $Seconds s, muestreo cada $IntervalMs ms"
Write-Host "  camino:   $(if ($Backend -eq 'mock') { 'plano de control (gRPC, bench --mock)' } else { "motor $Backend en $BackendUrl (bench-engine)" })"

# ~80 % de los hilos ocupados por la carga externa.
$loadWorkers = [math]::Max(1, [int][math]::Floor($cores * 0.8))

Write-Host "`n[1/4] huella en reposo"
$footprintRest = Measure-Footprint -Label "reposo" -ExternalLoadWorkers 0

Write-Host "[2/4] latencia en reposo"
$latencyRest = Measure-Latency -Label "reposo" -ExternalLoadWorkers 0

$footprintLoad = $null
$latencyLoad = $null
if (-not $SkipLoad) {
    Write-Host "[3/4] huella con el host cargado ($loadWorkers procesos de carga)"
    $footprintLoad = Measure-Footprint -Label "cargado" -ExternalLoadWorkers $loadWorkers

    Write-Host "[4/4] latencia con el host cargado"
    $latencyLoad = Measure-Latency -Label "cargado" -ExternalLoadWorkers $loadWorkers
}

# A/B intercalado. Con `-Pairs` mayor que 1 se alterna el orden en cada par: si la rama que va
# primero siempre sale mejor, el cociente mediría el orden y no la carga. La regla 4 del proyecto
# pide intercalar, y con un motor real que cachea estado entre peticiones no es opcional.
$interleaved = @()
if (-not $SkipLoad -and $Pairs -gt 1) {
    Write-Host "`n[extra] $Pairs pares intercalados (orden alterno)"
    for ($pair = 0; $pair -lt $Pairs; $pair++) {
        $restFirst = ($pair % 2 -eq 0)
        if ($restFirst) {
            $rest = Measure-Latency -Label "reposo" -ExternalLoadWorkers 0
            $load = Measure-Latency -Label "cargado" -ExternalLoadWorkers $loadWorkers
        }
        else {
            $load = Measure-Latency -Label "cargado" -ExternalLoadWorkers $loadWorkers
            $rest = Measure-Latency -Label "reposo" -ExternalLoadWorkers 0
        }
        $row = [ordered]@{ pair = $pair; rest_first = $restFirst; rest = $rest; under_load = $load }
        $interleaved += $row
        Write-Host "  par $($pair + 1)/$Pairs listo (reposo primero: $restFirst)"
    }
}

$result = [ordered]@{
    measured_at                = (Get-Date).ToString("o")
    binary                     = $Binary
    backend                    = $Backend
    backend_url                = if ($Backend -eq "mock") { $null } else { $BackendUrl }
    tokens_per_request         = if ($Backend -eq "mock") { $null } else { $Tokens }
    requests_per_latency_level = $Requests
    footprint                  = [ordered]@{ rest = $footprintRest; under_load = $footprintLoad }
    latency                    = [ordered]@{ rest = $latencyRest; under_load = $latencyLoad }
    interleaved_pairs          = $interleaved
}

$json = $result | ConvertTo-Json -Depth 8
Write-Host "`n$json"

if ($Out -ne "") {
    $directory = Split-Path -Parent $Out
    if ($directory -and -not (Test-Path $directory)) {
        New-Item -ItemType Directory -Path $directory | Out-Null
    }
    $json | Set-Content -Path $Out -Encoding UTF8
    Write-Host "`nguardado en $Out"
}
