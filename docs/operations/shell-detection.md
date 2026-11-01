# El stub de WSL: la premisa era falsa y el arreglo propuesto no podia funcionar

> Ticket 3 del prompt 62. La premisa del ticket —«arreglar `count-tests.sh` para que detecte el stub
> y salga con mensaje»— es **falsa**, y se demuestra midiendo: el stub **nunca lee el script**.

## La premisa, comprobada

```text
$ where.exe bash
C:\Users\josep\AppData\Local\Microsoft\WindowsApps\bash.exe      <- el stub de WSL

$ bash prueba.sh
Subsistema de Windows para Linux no tiene distribuciones instaladas. ...
$ echo $LASTEXITCODE
1

$ & 'C:\Program Files\Git\bin\bash.exe' prueba.sh
EL SCRIPT SI SE EJECUTO
```

Con `prueba.sh` conteniendo una sola linea: `echo "EL SCRIPT SI SE EJECUTO"`.

**El stub no ejecuta el script.** Imprime su mensaje, sale con codigo 1 y no abre el fichero. La
consecuencia, que es la que cambia el ticket:

> Ninguna linea de codigo dentro de `count-tests.sh` puede mejorar el mensaje del caso PowerShell,
> porque en ese caso el fichero **no se abre**.

El ticket pide, en su punto 2, «en `scripts/count-tests.sh`, primer paso: detectar el stub y salir con
mensaje explicito». Eso es imposible: si el stub esta interceptando, la deteccion no llega a correr.

## Que si se puede hacer, y se hizo

Tres piezas, cada una donde el codigo **si** se ejecuta.

### 1. Deteccion de entorno en `count-tests.sh` (para WSL real)

```bash
entorno_de_shell() {
    sistema="$(uname -s 2>/dev/null || printf 'desconocido')"
    case "$sistema" in
        MINGW* | MSYS* | CYGWIN*) printf 'git-bash' ;;
        Linux*)  grep -qi microsoft /proc/version && printf 'wsl' || printf 'linux' ;;
        *)       printf 'desconocido' ;;
    esac
}
```

No atrapa al stub —no puede— pero si atrapa el caso que produce **cifras silenciosamente
incorrectas**: WSL real con el venv de Windows al lado, donde las rutas no cuadran y el recuento
saldria mal sin avisar. Ese caso existe y no tenia guardia.

### 2. `scripts/count-tests.ps1`, el envoltorio

Localiza el bash de Git por rutas conocidas, comprueba que responde `MINGW*`/`MSYS*`/`CYGWIN*`, y
delega. Es el arreglo real para quien trabaja desde PowerShell:

```powershell
pwsh -File scripts/count-tests.ps1
```

Medido desde PowerShell:

```text
  . interprete: git-bash
escrito examples/metrics.json
  version               3.8.1
  ...
  quality_bench_tasks   140
```

### 3. El diagnostico en `check_metrics.py`, donde el sintoma aparece

Cuando detecta cifras obsoletas, ahora dice **por que** pueden seguir obsoletas despues de ejecutar
el script:

```text
Deriva de cifras detectada. Corrígela con: bash scripts/count-tests.sh && python scripts/sync_metrics.py

  Pista: si acabas de ejecutarlo y la deriva sigue, no llego a correr.
  En Windows, `bash` desde PowerShell resuelve al stub de WSL
  (%LOCALAPPDATA%\Microsoft\WindowsApps\bash.exe), que sale con codigo 1 y NO abre el
  script. Usa el bash de Git o el envoltorio:
      & 'C:/Program Files/Git/bin/bash.exe' scripts/count-tests.sh
      pwsh -File scripts/count-tests.ps1
```

Sin esa pista, «vuelve a ejecutar el script» invita a ejecutarlo igual, chocar con el mismo stub y
volver a empezar. Nombrando la causa se acorta a cero.

## El test se cayo en la misma trampa, y es la mejor prueba

La primera version de `tests/python/test_count_tests_detection.py` lanzaba
`subprocess.run(["bash", "-c", ...])` a secas. Resultado de los cinco casos parametrizados:

```text
E  - desconocido
E  + Subsistema de Windows para Linux no tiene distribuciones instaladas.
5 failed, 4 passed
```

**Los cinco casos devolvieron el mensaje del stub en lugar de la clasificacion.** El test que existe
para detectar el defecto lo sufrio. Por eso ahora usa `_bash_de_verdad()`, que replica la busqueda del
`.ps1`: rutas conocidas primero, y `shutil.which` solo si su origen no esta bajo `WindowsApps`.

Es la confirmacion mas limpia que se puede pedir de que el defecto no esta en el codigo bajo prueba
sino en **como se invoca el interprete**. Y muerde a cualquiera que escriba `bash` sin mirar, incluido
un test.

## Criterios

| criterio del ticket | resultado |
| --- | --- |
| llamar a `count-tests.sh` desde PowerShell falla con mensaje, no con exit 1 silencioso | **parcial, y se dice**: el stub sale con 1 sin mensaje util, y eso **no se puede arreglar desde el script**. El arreglo es `.ps1`, y el mensaje aparece en `check_metrics.py` |
| deteccion sin dependencias nuevas | **cumple**: `uname` y `case`, mas `shutil` de la biblioteca estandar |
| el diff toca `scripts/count-tests.sh` | **cumple**: 55 lineas de deteccion y comentario |
| 3 casos con test | **cumple**: 9 tests, incluidos los cinco `uname` parametrizados |

## Lo que esta pieza no arregla

Un usuario que escriba `bash scripts/count-tests.sh` en PowerShell seguira viendo el mensaje del
stub. Lo que cambia es que **el fallo ya no es silencioso**: `check_metrics.py` nombra la causa. Y la
invocacion correcta es una linea.
