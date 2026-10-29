<#
.SYNOPSIS
    Repara el puntero `.git` del repositorio HECATE cuando OneDrive lo reemplaza.

.DESCRIPTION
    El árbol de trabajo vive en OneDrive y el repositorio real vive fuera, en
    `C:\Users\josep\Projects\hecate-git`. El enlace entre los dos es un fichero `.git` de 42 bytes
    con una sola línea:

        gitdir: C:/Users/josep/Projects/hecate-git

    OneDrive ha sustituido ese fichero por un **directorio vacío** tres veces. Cuando eso pasa,
    `git` responde `fatal: not a git repository` y parece que se ha perdido todo. No se pierde
    nada: el repositorio real sigue intacto y lo único roto es el puntero.

    Este script lo recrea.

    # Por qué no basta con `attrib +r`

    Se midió: un fichero con `+r +h +s` **rechaza** que se sobrescriba su contenido
    (`UnauthorizedAccessException`) pero **se puede borrar** sin quitar el atributo, porque el
    atributo de sólo lectura no participa en el borrado en NTFS. OneDrive reemplaza borrando y
    creando, así que el blindaje reduce el riesgo de corrupción en sitio y no elimina el de
    reemplazo. Lo que hace recuperable el fallo es este script más la comprobación previa de
    `verify.sh`.

.PARAMETER RepoPath
    Ruta del árbol de trabajo. Por omisión, el padre del directorio del script (es decir, la raíz
    del repositorio cuando el script vive en `scripts/`).

.PARAMETER GitDir
    Ruta del repositorio real. Por omisión, `C:/Users/josep/Projects/hecate-git`.

.PARAMETER Check
    Sólo verifica. No repara nada y devuelve código de salida distinto de cero si el puntero no
    está sano. Es el modo que usa `scripts/verify.sh` y el que se lanza en la verificación final.

.EXAMPLE
    pwsh -File scripts/fix-git-dir.ps1

.EXAMPLE
    pwsh -File scripts/fix-git-dir.ps1 -Check
    if ($LASTEXITCODE -ne 0) { 'el puntero .git esta roto' }

.NOTES
    El script **nunca** borra un directorio `.git` que contenga un repositorio de verdad. Si
    encuentra `HEAD` y `objects` dentro, se detiene: eso sería un clon normal, y borrarlo sí
    perdería trabajo.
#>
[CmdletBinding()]
param(
    [string] $RepoPath,
    [string] $GitDir = 'C:/Users/josep/Projects/hecate-git',
    [switch] $Check
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# El árbol por omisión es el padre de `scripts/`, que es donde vive este fichero.
if (-not $RepoPath) {
    $RepoPath = Split-Path -Parent $PSScriptRoot
}
$pointer = Join-Path $RepoPath '.git'
$expected = "gitdir: $GitDir"

function Write-Paso([string] $mensaje) {
    Write-Host "  $mensaje"
}

function Fail([string] $mensaje) {
    Write-Host "  x $mensaje" -ForegroundColor Red
    exit 1
}

Write-Host 'HECATE - puntero .git'
Write-Host "  arbol:  $RepoPath"
Write-Host "  gitdir: $GitDir"

# ------------------------------------------------------------------ ya esta sano
if ((Test-Path -LiteralPath $pointer -PathType Leaf)) {
    $actual = (Get-Content -LiteralPath $pointer -Raw).Trim()
    if ($actual -ne $expected) {
        if ($Check) {
            Fail "`.git` es un fichero pero apunta a '$actual' en vez de '$expected'"
        }
        Write-Paso "reescribiendo el puntero: apuntaba a '$actual'"
        # Hay que quitar el atributo de solo lectura antes de poder reescribir el contenido.
        cmd /c "attrib -r `"$pointer`"" 2>&1 | Out-Null
        Set-Content -LiteralPath $pointer -Value $expected -Encoding ascii -NoNewline
    }
    $atributos = (cmd /c "attrib `"$pointer`"" 2>&1) -join ' '
    if ($atributos -notmatch 'SHR|SRH|RSH|RHS|HSR|HRS') {
        if ($Check) {
            Fail '`.git` no tiene los atributos R+H+S; ejecuta este script sin -Check'
        }
        Write-Paso 'aplicando atributos R+H+S'
        cmd /c "attrib +r +h +s `"$pointer`"" 2>&1 | Out-Null
    }
    $tamano = (Get-Item -LiteralPath $pointer -Force).Length
    Write-Paso "sano: fichero de $tamano bytes con los atributos puestos"
    exit 0
}

# ------------------------------------------------------------------ directorio (el fallo)
if (Test-Path -LiteralPath $pointer -PathType Container) {
    # Antes de borrar nada: comprobar que no es un repositorio de verdad. Un `.git` que contiene
    # `HEAD` y `objects` es un clon normal y borrarlo perderia el trabajo.
    $tieneHead = Test-Path -LiteralPath (Join-Path $pointer 'HEAD')
    $tieneObjetos = Test-Path -LiteralPath (Join-Path $pointer 'objects')
    if ($tieneHead -and $tieneObjetos) {
        Fail ('.git es un directorio y contiene un repositorio de verdad (HEAD + objects). ' +
            'NO se toca: eso no es el fallo de OneDrive, es otro clon. Revisalo a mano.')
    }
    if ($Check) {
        Fail '`.git` es un DIRECTORIO (OneDrive lo reemplazo). Ejecuta este script sin -Check.'
    }
    Write-Paso '`.git` es un directorio y no contiene un repositorio: es el fallo de OneDrive'
    # Puede tener atributos que impidan borrarlo; se quitan primero.
    cmd /c "attrib -r -h -s `"$pointer`"" 2>&1 | Out-Null
    Remove-Item -LiteralPath $pointer -Recurse -Force
    Write-Paso 'directorio vacio eliminado'
    Set-Content -LiteralPath $pointer -Value $expected -Encoding ascii -NoNewline
    cmd /c "attrib +r +h +s `"$pointer`"" 2>&1 | Out-Null
    Write-Paso 'puntero recreado y blindado'
    Write-Host '  . reparado. El repositorio real nunca se toco.'
    exit 0
}

# ------------------------------------------------------------------ no existe
if ($Check) {
    Fail "no existe '$pointer'; ejecuta este script sin -Check para crearlo"
}
Write-Paso 'no habia puntero: creandolo'
Set-Content -LiteralPath $pointer -Value $expected -Encoding ascii -NoNewline
cmd /c "attrib +r +h +s `"$pointer`"" 2>&1 | Out-Null
Write-Paso 'puntero creado y blindado'
exit 0
