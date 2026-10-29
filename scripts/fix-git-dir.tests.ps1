<#
.SYNOPSIS
    Pruebas de `scripts/fix-git-dir.ps1`.

.DESCRIPTION
    Se escribio como arnes autonomo y no con Pester a proposito. En esta maquina convive
    **Pester 3.4** (el que viene con Windows) con la posibilidad de Pester 5 en otros equipos, y su
    sintaxis no es compatible: `Should Be` frente a `Should -Be`, `BeforeAll` inexistente en la 3,
    etc. Un test que solo corre en una de las dos versiones es un test que se rompe al cambiar de
    maquina, y este repositorio ya tiene bastantes puertas que dependen de la version de una
    herramienta.

    Cada escenario se ejecuta en su propio directorio temporal y con el script en un **proceso
    hijo** (`-File`), no con `&`: asi el `exit` del script no puede llevarse por delante al arnes y
    el codigo de salida se lee de `$LASTEXITCODE` sin ambiguedad.

.EXAMPLE
    pwsh -File scripts/fix-git-dir.tests.ps1
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script = Join-Path $PSScriptRoot 'fix-git-dir.ps1'
$host_exe = (Get-Process -Id $PID).Path
$gitdir_simulado = 'C:/Users/josep/Projects/hecate-git'
$esperado = "gitdir: $gitdir_simulado"

$fallos = 0
$total = 0

function Check([string] $nombre, [bool] $ok, [string] $detalle = '') {
    $script:total++
    if ($ok) {
        Write-Host "  . $nombre" -ForegroundColor Green
    }
    else {
        $script:fallos++
        Write-Host "  x $nombre" -ForegroundColor Red
        if ($detalle) { Write-Host "      $detalle" -ForegroundColor DarkGray }
    }
}

function Nuevo-Escenario([string] $nombre) {
    $dir = Join-Path $env:TEMP "hecate-fixgit-$nombre-$PID"
    if (Test-Path -LiteralPath $dir) { Limpiar $dir }
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    return $dir
}

function Limpiar([string] $dir) {
    # Un `.git` con +r +h +s no se deja borrar sin quitar los atributos primero.
    $puntero = Join-Path $dir '.git'
    if (Test-Path -LiteralPath $puntero) {
        cmd /c "attrib -r -h -s `"$puntero`"" 2>&1 | Out-Null
    }
    Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
}

function Ejecutar([string] $dir, [switch] $Check) {
    $argumentos = @('-NoProfile', '-File', $script, '-RepoPath', $dir, '-GitDir', $gitdir_simulado)
    if ($Check) { $argumentos += '-Check' }
    & $host_exe @argumentos *> $null
    return $LASTEXITCODE
}

Write-Host 'HECATE - pruebas de fix-git-dir.ps1'
Write-Host "  script: $script"
Write-Host "  host:   $host_exe"

# ---------------------------------------------------------------- 1. directorio vacio
$dir = Nuevo-Escenario 'vacio'
New-Item -ItemType Directory -Path (Join-Path $dir '.git') -Force | Out-Null
$codigo = Ejecutar $dir
$puntero = Join-Path $dir '.git'
Check 'un .git directorio vacio se repara' ($codigo -eq 0) "codigo $codigo"
Check '  y queda como fichero' ((Test-Path -LiteralPath $puntero -PathType Leaf)) 'sigue siendo directorio o no existe'
if (Test-Path -LiteralPath $puntero -PathType Leaf) {
    $contenido = (Get-Content -LiteralPath $puntero -Raw).Trim()
    Check '  con el contenido correcto' ($contenido -eq $esperado) "contenido: $contenido"
    $atributos = (cmd /c "attrib `"$puntero`"" 2>&1) -join ' '
    Check '  con atributos R+H+S' ($atributos -match 'SHR|SRH|RSH|RHS|HSR|HRS') "atributos: $atributos"
}
Limpiar $dir

# ---------------------------------------------------------------- 2. directorio con repo real
$dir = Nuevo-Escenario 'real'
$falso = Join-Path $dir '.git'
New-Item -ItemType Directory -Path $falso -Force | Out-Null
Set-Content -LiteralPath (Join-Path $falso 'HEAD') -Value 'ref: refs/heads/main'
New-Item -ItemType Directory -Path (Join-Path $falso 'objects') -Force | Out-Null
$codigo = Ejecutar $dir
Check 'un .git que es un repositorio de verdad NO se toca' ($codigo -ne 0) "codigo $codigo"
Check '  y sigue siendo directorio' ((Test-Path -LiteralPath $falso -PathType Container)) 'se borro un repo real'
Check '  y conserva su HEAD' ((Test-Path -LiteralPath (Join-Path $falso 'HEAD'))) 'perdio el HEAD'
Limpiar $dir

# ---------------------------------------------------------------- 3. contenido equivocado
$dir = Nuevo-Escenario 'malo'
Set-Content -LiteralPath (Join-Path $dir '.git') -Value 'gitdir: C:/otro/sitio' -NoNewline
$codigo = Ejecutar $dir
Check 'un puntero que apunta a otro sitio se corrige' ($codigo -eq 0) "codigo $codigo"
$contenido = (Get-Content -LiteralPath (Join-Path $dir '.git') -Raw).Trim()
Check '  y apunta al gitdir correcto' ($contenido -eq $esperado) "contenido: $contenido"
Limpiar $dir

# ---------------------------------------------------------------- 4. -Check sobre roto
$dir = Nuevo-Escenario 'check-roto'
New-Item -ItemType Directory -Path (Join-Path $dir '.git') -Force | Out-Null
$codigo = Ejecutar $dir -Check
Check '-Check falla con el puntero roto' ($codigo -ne 0) "codigo $codigo"
Check '  y NO repara nada' ((Test-Path -LiteralPath (Join-Path $dir '.git') -PathType Container)) 'reparo cuando solo debia mirar'
Limpiar $dir

# ---------------------------------------------------------------- 5. -Check sobre sano
$dir = Nuevo-Escenario 'check-sano'
Set-Content -LiteralPath (Join-Path $dir '.git') -Value $esperado -NoNewline
cmd /c "attrib +r +h +s `"$(Join-Path $dir '.git')`"" 2>&1 | Out-Null
$codigo = Ejecutar $dir -Check
Check '-Check pasa con el puntero sano' ($codigo -eq 0) "codigo $codigo"
Limpiar $dir

# ---------------------------------------------------------------- 6. idempotencia
$dir = Nuevo-Escenario 'idem'
New-Item -ItemType Directory -Path (Join-Path $dir '.git') -Force | Out-Null
$primero = Ejecutar $dir
$segundo = Ejecutar $dir
Check 'ejecutarlo dos veces no rompe nada' (($primero -eq 0) -and ($segundo -eq 0)) "codigos $primero, $segundo"
$contenido = (Get-Content -LiteralPath (Join-Path $dir '.git') -Raw).Trim()
Check '  y el puntero sigue bien' ($contenido -eq $esperado) "contenido: $contenido"
Limpiar $dir

Write-Host ''
if ($fallos -eq 0) {
    Write-Host "PASS - $total comprobaciones, 0 fallos" -ForegroundColor Green
    exit 0
}
Write-Host "FAIL - $fallos de $total comprobaciones" -ForegroundColor Red
exit 1
