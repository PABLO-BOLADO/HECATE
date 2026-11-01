# Versiones con sufijo: la premisa era falsa, pero había dos defectos reales

> Ticket 2 del prompt 58. **`-rc1` no rompía nada.** Lo que rompía era otra cosa, y el guardián que
> parecía proteger el caso era código muerto.

## La premisa del ticket

El ticket decía:

> `count-tests.sh` exige `^[0-9]+\.[0-9]+\.0$` en la versión derivada; un sufijo `-rc1` rompe la
> cadena de métricas.

**Medido, es falso.** Se ejecutó el `awk` real con cuatro formas de versión:

| Versión en `Cargo.toml` | Derivada | ¿Pasaba el guardián? |
| --- | --- | --- |
| `3.7.0` | `3.8.0` | sí |
| `3.10.0` | `3.11.0` | sí |
| **`3.10.0-rc1`** | **`3.11.0`** | **sí** |
| **`3.10.0-rc.1`** | **falla** | — |
| `3.10.1` | `3.11.0` | sí |

`3.10.0-rc1` **ya funcionaba**. El `awk` parte por puntos y sólo mira los dos primeros campos, así
que el sufijo nunca le llegaba.

La razón de que el ticket creyera lo contrario es el propio guardián: `[[ "$NEXT_VERSION" =~ ^[0-9]+\.[0-9]+\.0$ ]]`
parece que valida algo, y se lee como si fuera a rechazar el sufijo. **Es código muerto**: el `awk`
sólo puede emitir `X.Y.0`, así que esa comprobación no puede fallar nunca. Comprobado con el
barrido de la tabla: no hay ninguna entrada que entre y salga `RECHAZA`.

## Los dos defectos reales

### 1. `-rc.1` sí se rompe, y es la forma que escribe todo el mundo

`3.10.0-rc.1` (con punto) son cuatro campos al partir por `.`, el `awk` sale con 1 y el script muere
con *«no se pudo derivar la siguiente versión»*.

Y `-rc.1` no es un capricho: es la forma que produce Composer, PEP 440 parcialmente, y la que escribe
cualquiera que trate el número de pre-release como un componente más. **El caso que el ticket no
previó es el que falla.**

### 2. Nadie validaba el formato de la versión

`check_versions.py` **no comprueba en ningún sitio** que la versión tenga forma válida. Compara
cadenas entre seis ficheros:

```python
if declared != expected:
    fail(...)  # y nada más
```

Consecuencia: una versión tan inválida como `3.10.0rc1` (sin guion), `3.10` o `v3.10.0` habría
pasado **todas** las puertas mientras los seis ficheros dijeran lo mismo. Seis fuentes que se copian
la una a la otra no son una verificación — la misma lección que el prompt 46 dejó escrita sobre
`NEXT_VERSION`.

## Las correcciones

### En `count-tests.sh`

```bash
BASE_VERSION="${VERSION%%-*}"     # 3.10.0-rc.1 -> 3.10.0
SUFIJO=""
[[ "$VERSION" == *-* ]] && SUFIJO="-${VERSION#*-}"
[[ "$BASE_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
    die "versión de Cargo.toml no válida: '$VERSION' ..."
[[ -z "$SUFIJO" || "$SUFIJO" =~ ^-[A-Za-z0-9][A-Za-z0-9.]*$ ]] ||
    die "sufijo de versión no válido en '$VERSION'"
```

Se separa el sufijo **antes** de derivar, y se valida la **entrada** en vez de la salida. El guardián
muerto se retira.

### En `check_versions.py`

```python
FORMATO_VERSION = re.compile(r"^\d+\.\d+\.\d+(-[A-Za-z0-9][A-Za-z0-9.]*)?$")


def check_formato(version: str) -> bool: ...
```

Primera comprobación de `main()`, antes de comparar nada. Acepta `X.Y.Z` y `X.Y.Z-algo`; rechaza
`3.10`, `3`, `3.10.0.1`, `3.10.0rc1`, `v3.10.0`.

## Los tests

`tests/python/test_version_suffix.py` — 15 tests, y **ejecutan el bloque real del script**:

```python
inicio = texto.index('BASE_VERSION="${VERSION%%-*}"')
final = texto.index('[[ -n "$NEXT_VERSION" ]]')
return texto[inicio : texto.index("\n", final) + 1]
```

Se extraen las líneas del `count-tests.sh` verdadero y se ejecutan con `bash`. Una
reimplementación en Python mediría la reimplementación.

| Test | Qué fija |
| --- | --- |
| `test_la_derivacion_sube_el_componente_menor` ×3 | La política: sube el menor, nunca el parche |
| `test_cualquier_sufijo_se_quita_antes_de_derivar` ×4 | `-rc1`, `-rc.1`, `-alpha`, `-beta.2` |
| `test_una_version_mal_formada_se_rechaza` ×5 | `3.10`, `3`, `3.10.0.1`, `v3.10.0`, vacío |
| `test_el_guard_muerto_ya_no_esta` | Impide reintroducir la comprobación que no puede fallar |
| `test_el_formato_de_version_se_valida_en_check_versions` | El regex de la nueva puerta |
| `test_la_etiqueta_rc_no_se_confunde_con_una_release` | `v3.10.0-rc1` no exige sección propia en el CHANGELOG |

### Una trampa de entorno que costó una ronda

`shutil.which("bash")` en Windows devuelve **el stub de `WindowsApps`**, que intenta lanzar WSL y
falla sin distro. El fallo es **silencioso**: código 1, cero salida, sin mensaje. El test parecía
roto cuando lo que estaba roto era el intérprete elegido. Ahora se prefiere
`C:\Program Files\Git\bin\bash.exe` **antes** que el PATH.

### Otra: los acentos de la consola

La aserción buscaba `"no válida"` en el mensaje y recibía `"no v├ílida"`: la consola es cp1252 y el
mensaje llega transformado. Se cambió a buscar `"X.Y.Z"`, que es ASCII. Una aserción que compara
texto acentuado contra la salida de un subproceso en Windows mide la codificación de la terminal, no
la lógica.

## Lo que esto desbloquea

El ticket 31 del prompt 58 podrá emitir `v3.10.0-rc1` si las fases opcionales no completan, sin
mentir y sin parchear una puerta al final de la sesión — que es exactamente lo que el prompt 57 tuvo
que hacer.

## Reproducir

```bash
.venv/Scripts/python.exe -m pytest tests/python/test_version_suffix.py -q
.venv/Scripts/python.exe scripts/check_versions.py
bash scripts/count-tests.sh
```
