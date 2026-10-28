<#
.SYNOPSIS
    Saca una carpeta de artefactos de build fuera de OneDrive sin borrar nada.

.DESCRIPTION
    Los artefactos de build (target/, node_modules/, .venv/, dist/...) son
    regenerables, pero OneDrive los sincroniza igual que el codigo: eso satura
    la cola de subida global de la cuenta y retrasa la sincronizacion de todo
    lo demas, incluidos los repositorios.

    Este script los MUEVE (no los borra) a una carpeta local y deja una junction
    de directorio en su lugar. OneDrive ignora el contenido de una junction, asi
    que:
      * el build sigue funcionando igual (cargo/npm/python no notan el cambio);
      * los artefactos dejan de subirse a la nube;
      * no se pierde ni un solo fichero.

    Los datos quedan en C:\Users\josep\Projects\<REPO>\<ruta>, y la ruta original
    del repo queda como junction, de modo que las rutas absolutas que usan los
    scripts del proyecto siguen valiendo.

.PARAMETER Repo
    Nombre del repositorio dentro de OneDrive\Escritorio.

.PARAMETER RelPath
    Ruta relativa dentro del repositorio (p. ej. 'node_modules', 'frontend\node_modules').

.EXAMPLE
    .\Move-ArtifactOutOfOneDrive.ps1 -Repo AUTO_TARDEO -RelPath 'node_modules'
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Repo,
    [Parameter(Mandatory)][string]$RelPath,
    [string]$OneDriveRoot = 'C:\Users\josep\OneDrive\Escritorio',
    [string]$WorkspaceRoot = 'C:\Users\josep\Projects'
)

$ErrorActionPreference = 'Stop'

$src = Join-Path (Join-Path $OneDriveRoot $Repo) $RelPath
$dst = Join-Path (Join-Path $WorkspaceRoot $Repo) $RelPath

function Write-Step($m) { Write-Host "==> $m" -ForegroundColor Cyan }
function Write-Ok($m)   { Write-Host "    [OK]   $m" -ForegroundColor Green }
function Write-Warn($m) { Write-Host "    [AVISO] $m" -ForegroundColor Yellow }
function Write-Bad($m)  { Write-Host "    [ERROR] $m" -ForegroundColor Red }

if (-not (Test-Path -LiteralPath $src)) {
    Write-Warn "$Repo/$RelPath no existe; se omite."
    return
}

# --- 0. Si ya es una junction real, no hay nada que hacer ------------------
$item = Get-Item -LiteralPath $src -Force
if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    if ($item.Target -and (Test-Path -LiteralPath $item.Target)) {
        Write-Ok "$Repo/$RelPath ya es una junction -> $($item.Target)"
        return
    }
    # Un reparse point SIN destino es un placeholder de OneDrive, no una junction.
    Write-Warn "$Repo/$RelPath es un placeholder de OneDrive; se migra igualmente."
}

# --- 1. Mover los datos ----------------------------------------------------
# Mismo volumen => renombrado (no se copian bytes). Con placeholders, robocopy
# hidrata en paralelo (/MT) y es mucho mas rapido que Move-Item secuencial.
Write-Step "Moviendo $Repo/$RelPath fuera de OneDrive"
New-Item -ItemType Directory -Path (Split-Path $dst) -Force | Out-Null

$sw = [Diagnostics.Stopwatch]::StartNew()
if (Test-Path -LiteralPath $dst) {
    # El destino ya existe (migracion parcial previa): se fusiona y se mueve el resto.
    robocopy $src $dst /E /MOVE /COPY:DAT /DCOPY:T /R:2 /W:1 /NFL /NDL /NP /MT:32 | Out-Null
} else {
    robocopy $src $dst /E /MOVE /COPY:DAT /DCOPY:T /R:2 /W:1 /NFL /NDL /NP /MT:32 | Out-Null
}
$sw.Stop()

$copied = (Get-ChildItem $dst -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object).Count
$left = if (Test-Path -LiteralPath $src) {
    (Get-ChildItem $src -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object).Count
} else { 0 }

if ($left -gt 0) {
    Write-Warn "$Repo/$RelPath: quedan $left ficheros sin mover (reintentar)."
    return
}

# --- 2. Esperar a que OneDrive libere la ruta ------------------------------
# OneDrive recrea la carpeta al procesar el borrado; hay que esperar a que quede
# libre antes de montar la junction.
for ($i = 0; $i -lt 40; $i++) {
    if (-not (Test-Path -LiteralPath $src)) { break }
    cmd /c "attrib +P -U `"$src`" /S /D" 2>&1 | Out-Null
    try { Remove-Item -LiteralPath $src -Recurse -Force -ErrorAction Stop } catch { }
    if (Test-Path -LiteralPath $src) { Start-Sleep -Milliseconds 700 }
}

if (Test-Path -LiteralPath $src) {
    Write-Bad "$Repo/$RelPath: OneDrive no libera la ruta; reintentar en unos minutos."
    return
}

# --- 3. Montar la junction --------------------------------------------------
try {
    New-Item -ItemType Junction -Path $src -Target $dst -Force | Out-Null
    Write-Ok ("{0}/{1} -> {2}  ({3:N0} ficheros, {4:N1} s)" -f `
        $Repo, $RelPath, $dst, $copied, $sw.Elapsed.TotalSeconds)
} catch {
    Write-Bad "$Repo/$RelPath: no se pudo montar la junction: $($_.Exception.Message)"
}
