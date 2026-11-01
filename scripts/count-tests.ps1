#Requires -Version 5.1
<#
.SYNOPSIS
    Envoltorio de `scripts/count-tests.sh` para PowerShell, que localiza el bash de Git.

.DESCRIPTION
    # El problema que resuelve

    En este equipo, `where bash` desde PowerShell devuelve
    `%LOCALAPPDATA%\Microsoft\WindowsApps\bash.exe`, que es el **stub** de WSL. Ese stub imprime
    «Subsistema de Windows para Linux no tiene distribuciones instaladas», **sale con codigo 1** y
    **nunca lee el script**. Comprobado midiendo: un `prueba.sh` que solo escribe una linea no llega
    a ejecutarse.

    La consecuencia es una deriva silenciosa: `bash scripts/count-tests.sh` no actualiza
    `examples/metrics.json`, y `verify.sh` falla despues en el paso de metricas con un mensaje que
    habla de cifras, no de interpretes. Se pierde el rato buscando la causa en el sitio equivocado.

    # Por que un envoltorio y no una comprobacion dentro del .sh

    Porque cuando PowerShell ejecuta el stub, el `.sh` **no se abre**. Ninguna linea de codigo dentro
    de `count-tests.sh` puede mejorar ese mensaje. La unica forma de arreglarlo es no invocar `bash`
    a secas: resolver la ruta buena aqui, en PowerShell, y pasarle el script.

    # Uso

        pwsh -File scripts/count-tests.ps1
        powershell -ExecutionPolicy Bypass -File scripts/count-tests.ps1

    Devuelve el mismo codigo de salida que el script de bash.
#>
[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Resto
)

$ErrorActionPreference = 'Stop'

# Rutas candidatas, en orden de preferencia. La primera es la instalacion por defecto de Git para
# Windows; las demas cubren instalaciones por usuario y scoop/chocolatey.
$candidatos = @(
    'C:\Program Files\Git\bin\bash.exe',
    'C:\Program Files (x86)\Git\bin\bash.exe',
    (Join-Path $env:LOCALAPPDATA 'Programs\Git\bin\bash.exe'),
    (Join-Path $env:USERPROFILE 'scoop\apps\git\current\bin\bash.exe')
)

$bash = $null
foreach ($candidato in $candidatos) {
    if (Test-Path -LiteralPath $candidato -PathType Leaf) {
        $bash = $candidato
        break
    }
}

if (-not $bash) {
    $encontrado = Get-Command bash -ErrorAction SilentlyContinue
    if ($encontrado -and $encontrado.Source -notmatch 'WindowsApps') {
        $bash = $encontrado.Source
    }
}

if (-not $bash) {
    Write-Error @'
No se encuentra el bash de Git.

`bash` en el PATH resuelve al stub de WSL (%LOCALAPPDATA%\Microsoft\WindowsApps\bash.exe), que no
ejecuta scripts. Instala Git para Windows o pasa la ruta explicitamente:

    & 'C:\Program Files\Git\bin\bash.exe' scripts/count-tests.sh
'@
    exit 1
}

# Comprobacion positiva: el interprete elegido tiene que identificarse como Git Bash. Un `bash.exe`
# que no responde a `uname` no sirve, y es mejor saberlo aqui que despues de un recuento a medias.
$sistema = & $bash -c 'uname -s' 2>&1
if ($LASTEXITCODE -ne 0 -or $sistema -notmatch '^(MINGW|MSYS|CYGWIN)') {
    Write-Error "El bash encontrado ($bash) no responde como Git Bash: $sistema"
    exit 1
}

$raiz = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$script = Join-Path $raiz 'scripts/count-tests.sh'

$env:CARGO_TARGET_DIR = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'C:\Users\josep\Projects\hecate-target' }

& $bash $script @Resto
exit $LASTEXITCODE
