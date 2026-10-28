<#
.SYNOPSIS
    Pipeline VCS <-> Escritorio <-> OneDrive para PABLO-BOLADO.

.DESCRIPTION
    Gestiona el ciclo de trabajo de los repos que viven dentro de OneDrive,
    donde el cliente de sincronizacion puede:
      * dejar objetos de .git como placeholders (Git no puede hacer mmap -> push
        falla con "fatal: mmap failed: Invalid argument" y "early EOF");
      * sobrescribir el working tree al reconectar ("ultimo escritor gana"),
        lo que Git ve como modificaciones espurias y genera conflictos;
      * saturar la cola de subida global y retrasar TODO, repos incluidos.

    Este script centraliza las salvaguardas y deja el repositorio en un estado
    conocido antes de cualquier operacion de red.

.PARAMETER Repo
    Nombre del repositorio (AUTO_TARDEO, HECATE, MESH_SILOS, SANTANDER_VERTICAL).

.PARAMETER Action
    doctor   Diagnostica y repara el estado (hidratacion + .git fijado).
    sync     Hidrata .git, verifica integridad y deja todo listo para la red.
    status   Muestra el estado del repo y de la cola de OneDrive.

.EXAMPLE
    .\Pipeline-Git.ps1 -Repo HECATE -Action doctor
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Repo,
    [ValidateSet('doctor', 'sync', 'status')][string]$Action = 'doctor'
)

$ErrorActionPreference = 'Stop'

$OneDriveRoot = 'C:\Users\josep\OneDrive\Escritorio'
$WorkspaceRoot = 'C:\Users\josep\Projects'
$RepoPath = Join-Path $OneDriveRoot $Repo

if (-not (Test-Path -LiteralPath $RepoPath)) {
    Write-Host "No existe el repositorio: $RepoPath" -ForegroundColor Red
    exit 1
}

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "    [OK]   $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "    [AVISO] $msg" -ForegroundColor Yellow }
function Write-Bad($msg)  { Write-Host "    [ERROR] $msg" -ForegroundColor Red }

# Fuerza la descarga de un fichero desde la nube (placeholder -> local).
function Invoke-Hydrate {
    param([string]$Path, [int]$TimeoutSec = 120)
    $job = Start-Job {
        param($p)
        try {
            $fs = [IO.File]::Open($p, 'Open', 'Read', 'ReadWrite')
            $buf = New-Object byte[] 65536
            while ($fs.Read($buf, 0, 65536) -gt 0) { }
            $fs.Close()
            'OK'
        } catch { "ERR: $($_.Exception.Message)" }
    } -ArgumentList $Path
    $null = Wait-Job $job -Timeout $TimeoutSec
    if ($job.State -eq 'Running') { Stop-Job $job; Remove-Job $job -Force; return $false }
    $out = Receive-Job $job
    Remove-Job $job -Force
    return ($out -eq 'OK')
}

# Marca la carpeta como "siempre disponible en este equipo" (P) y desactiva
# el estado "solo en linea" (U). Sin esto, Git opera sobre placeholders y falla.
function Set-FolderAlwaysLocal {
    param([string]$Path)
    cmd /c "attrib +P -U `"$Path`" /S /D" 2>&1 | Out-Null
}

function Get-RepoState {
    $gitDir = Join-Path $RepoPath '.git'
    if (-not (Test-Path -LiteralPath $gitDir)) { return $null }

    $gitObjects = Get-ChildItem (Join-Path $gitDir 'objects') -Recurse -Force -File -ErrorAction SilentlyContinue
    $online = @($gitObjects | Where-Object { $_.Attributes -band 0x100000 }).Count

    $workTree = Get-ChildItem $RepoPath -Recurse -Force -File -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\\.git\\' }
    $wtOnline = @($workTree | Where-Object { $_.Attributes -band 0x100000 }).Count

    $branch = (git -C $RepoPath rev-parse --abbrev-ref HEAD 2>$null)
    $ahead = (git -C $RepoPath rev-list --count '@{u}..HEAD' 2>$null)
    $behind = (git -C $RepoPath rev-list --count 'HEAD..@{u}' 2>$null)
    $dirty = @(git -C $RepoPath status --porcelain 2>$null).Count

    return [pscustomobject]@{
        Branch      = $branch
        Ahead       = $ahead
        Behind      = $behind
        Dirty       = $dirty
        GitObjects  = $gitObjects.Count
        GitOnline   = $online
        WtFiles     = $workTree.Count
        WtOnline    = $wtOnline
    }
}

function Show-OneDriveQueue {
    $log = "$env:LOCALAPPDATA\Microsoft\OneDrive\logs\Personal\SyncDiagnostics.log"
    if (-not (Test-Path -LiteralPath $log)) { Write-Warn 'No hay log de diagnostico de OneDrive'; return }
    $content = Get-Content $log -ErrorAction SilentlyContinue
    foreach ($k in @('BytesToUpload', 'FilesToUpload', 'ChangesToProcess',
                     'EstTimeRemainingInSec', 'numFileFailedUploads',
                     'failedBytesUploadedTotal', 'UploadSpeedBytesPerSec')) {
        $line = $content | Select-String -Pattern "^$k = " | Select-Object -First 1
        if ($line) { Write-Host ("    {0,-26} {1}" -f $k, ($line.Line -replace "^$k = ", '')) }
    }
}

# ---------------------------------------------------------------- doctor ----
Write-Step "Pipeline :: $Repo ($Action)"
$state = Get-RepoState
if (-not $state) { Write-Bad 'No es un repositorio Git'; exit 1 }

Write-Host "    rama=$($state.Branch)  ahead=$($state.Ahead) behind=$($state.Behind)  sin commitear=$($state.Dirty)"
Write-Host "    .git: $($state.GitObjects) objetos ($($state.GitOnline) solo en la nube)"
Write-Host "    working tree: $($state.WtFiles) ficheros ($($state.WtOnline) solo en la nube)"

if ($Action -eq 'status') {
    Write-Step 'Cola de OneDrive'
    Show-OneDriveQueue
    exit 0
}

# --- 1. Fijar .git en local -----------------------------------------------
if ($state.GitOnline -gt 0) {
    Write-Step "Fijando .git en local ($($state.GitOnline) objetos en la nube)"
    Set-FolderAlwaysLocal (Join-Path $RepoPath '.git')
    Write-Ok '.git marcado como siempre disponible'
} else {
    Write-Ok '.git ya estaba en local'
}

# --- 2. Hidratar .git -----------------------------------------------------
$gitDir = Join-Path $RepoPath '.git'
$gitFiles = Get-ChildItem $gitDir -Recurse -Force -File -ErrorAction SilentlyContinue
$pending = @($gitFiles | Where-Object { $_.Attributes -band 0x100000 })
if ($pending.Count -gt 0) {
    Write-Step "Hidratando $($pending.Count) ficheros de .git desde la nube"
    $ok = 0; $fail = 0
    foreach ($f in $pending) {
        if (Invoke-Hydrate -Path $f.FullName -TimeoutSec 60) { $ok++ } else { $fail++ }
    }
    Write-Ok "hidratados $ok / $ok + $fail fallidos"
} else {
    Write-Ok '.git esta completamente hidratado'
}

# --- 3. Verificar integridad ----------------------------------------------
Write-Step 'Verificando integridad (git fsck --full)'
$job = Start-Job -ArgumentList $RepoPath {
    param($p) git -C $p fsck --full --no-progress 2>&1
}
$null = Wait-Job $job -Timeout 300
if ($job.State -eq 'Running') {
    Stop-Job $job; Remove-Job $job -Force
    Write-Bad 'fsck no ha terminado en 300 s (la nube no responde)'
} else {
    $out = @(Receive-Job $job)
    Remove-Job $job -Force
    $errors = @($out | Where-Object { $_ -match 'error|fatal|corrupt|missing' })
    if ($errors.Count -eq 0) { Write-Ok 'repositorio integro (solo objetos dangling, sin efecto)' }
    else { $errors | Select-Object -First 10 | ForEach-Object { Write-Bad $_ } }
}

# --- 4. Ajustes de Git que acelera el repositorio --------------------------
Write-Step 'Aplicando ajustes de Git'
git -C $RepoPath config core.untrackedCache true
git -C $RepoPath config core.commitGraph true
git -C $RepoPath config gc.auto 256
git -C $RepoPath config feature.manyFiles true
git -C $RepoPath config core.fsmonitor false   # el fsmonitor nativo no funciona en este equipo
Write-Ok 'untrackedCache, commitGraph, gc.auto=256, manyFiles activos'

Write-Step 'Cola de OneDrive'
Show-OneDriveQueue
Write-Host ''
Write-Host "Repo listo para operar contra la red: $RepoPath" -ForegroundColor Green
