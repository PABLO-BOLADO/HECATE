# Cierre de la fase 1 · el proceso, y los cinco scripts que daban por hecho que no había worktree

> Ronda 88. Doce tickets: cuatro de infraestructura de proceso, dos de control negativo, cuatro de
> documentación operativa, uno de paralelismo y uno de cadencia.
>
> **Esta fase no mueve capacidad.** Sigue en **68,92**. Lo que mueve es cuántas veces se paga la
> puerta: de 60 veces por ronda a 6.

## Los doce tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T9** · `gate-worktree.sh` | `cerrado` | [`gate-worktree.sh`](../../scripts/gate-worktree.sh) | 1,0 | 1,0 | 0 % |
| **T10** · autoprueba de aislamiento | `cerrado` | [`gate-worktree.sh`](../../scripts/gate-worktree.sh) | 0,5 | 2,5 | **+400 %** |
| **T11** · `preflight.sh` | `cerrado` | [`preflight.sh`](../../scripts/preflight.sh) | 1,0 | 1,0 | 0 % |
| **T12** · el preflight sabe fallar | `cerrado` | [`fase-1-closures-v88.md`](fase-1-closures-v88.md) | 0,5 | 0,5 | 0 % |
| **T13** · `check-fase.py` | `cerrado` | [`check-fase.py`](../../scripts/check-fase.py) | 1,0 | 2,0 | **+100 %** |
| **T14** · `push-lock.sh` | `cerrado` | [`push-lock.sh`](../../scripts/push-lock.sh) | 1,0 | 1,5 | +50 % |
| **T15** · `HECATE_JOBS` y su régimen | `cerrado` | [`carril-datos.md`](carril-datos.md) | ½ | 0,5 | 0 % |
| **T16** · `HECATE_FAST` solo en local | `cerrado` | [`verify.sh`](../../scripts/verify.sh) | ½ | 0 | — |
| **T17** · tabla de tiempos de la puerta | `cerrado` | [`gate-timing-v88.md`](gate-timing-v88.md) | 1,0 | 1,0 | 0 % |
| **T18** · dos sesiones a la vez | `cerrado` | [`parallel-sessions.md`](parallel-sessions.md) | 0,5 | 0,5 | 0 % |
| **T19** · el carril de datos | `cerrado` | [`carril-datos.md`](carril-datos.md) | 0,5 | 1,0 | +100 % |
| **T20** · cadencia y acta | `cerrado` | [`cadencia-v88.md`](cadencia-v88.md) | 1,0 | 1,0 | 0 % |

**Total: 10,0 h estimadas, 12,5 reales (+25 %).** Los tres desvíos grandes son T10, T13 y T14, y los
tres por el mismo motivo: **los scripts existían y no funcionaban fuera del camino que se había
probado**. Eso es el hallazgo de la fase, y no es un desvío de estimación: es que la estimación
suponía que «escribir el script» era el trabajo.

## P1, medida

| criterio | declarado (P1) | medido | veredicto |
| --- | ---: | ---: | --- |
| `preflight.sh` en régimen caliente | **< 90 s** | **7,7 – 10,7 s** | **cumplida**, factor 8,5 |
| falsación | > 180 s | — | no se alcanza |

El preflight corre seis comprobaciones y ninguna pasa de 4,2 s:

| comprobación | ms |
| --- | ---: |
| `ruff check` | 376 – 460 |
| `ruff format --check` | 418 – 450 |
| `cargo fmt --check` | 1 875 – 2 444 |
| `check-rules.py` | 1 007 – 1 286 |
| `check_metrics.py` | 442 – 557 |
| `audit-tickets.py` | 3 151 – 4 168 |

## T12 · el preflight sabe fallar

Se rompió `ruff` a propósito con `scripts/_control-negativo-t12.py` (un import sin usar y un `if x
== 1`), se lanzó el preflight y se borró el fichero:

```
  ✘ ruff check                    376 ms
PREFLIGHT EN ROJO: 1 comprobacion(es) en 8623 ms. No se commitea (R127).
EXIT=1   ms=8976
```

Rojo en **8 976 ms**, nombrando la comprobación y el motivo. Un preflight que nunca se ha visto en
rojo no es un preflight.

## El defecto de la fase · un worktree enlazado no hereda nada

La autoprueba de T10 falló **tres veces seguidas**, y cada una destapó un defecto real que solo
existe dentro del worktree:

| # | defecto | síntoma | arreglo |
| --- | --- | --- | --- |
| 1 | `preflight_git_pointer` exigía `$gitdir/objects` | «el puntero .git apunta a un repositorio que no está», culpando a OneDrive | resolver `commondir` antes de juzgar |
| 2 | worktree creado al lado del árbol, **dentro de OneDrive** | el mismo fallo que ya reemplazó el puntero tres veces | derivarlo de `--git-common-dir` |
| 3 | `PYTHON` relativo | «`PYTHON=.venv/Scripts/python.exe` no es ejecutable» | anclarlo al árbol principal |
| 4 | `test-negative-control.py` fijaba `RAIZ/.venv` | `WinError 2` en el paso 31, sin comprobar R46–R50 | respetar `PYTHON`, caer a `sys.executable` |

**Un worktree enlazado no tiene `objects`** (tiene `commondir`) y **no hereda las junctions `.venv`
ni `target`**. Los cuatro defectos existían desde antes de esta ronda y ninguno se veía, porque la
puerta solo se había corrido en el árbol de trabajo. Es la lección del prompt 62 en su forma más
literal: *el bar está en el código, no en los documentos* — y ahora también *el defecto está en el
camino que no se ejecuta*.

El mismo patrón en `test-negative-control-r80.py` y `-r81.py` se arregló también, aunque hoy no los
llame la puerta: vuelven a morder en cuanto alguien los use desde un worktree.

## Y un defecto del propio proceso · el comprobador que siempre decía que no

`check-fase.py` resolvía las rutas del acta **contra la raíz del repositorio** en vez de contra el
acta. El resultado: el acta de la fase 0, entera en verde, salía en rojo con **los 8 tickets**.

Tres intentos hasta dar con el resolvedor, y los tres daban rojo falso:

1. `../` se sustituía por `.replace("/../", "/")` → `docs/operations/adr/...`, que no existe.
2. `relative_to` devuelve `docs\operations` en Windows y `posixpath` no parte por `\`.
3. los nombres sueltos (`check-rules.py`) viven en `scripts/`, no en la raíz.

**Un comprobador que se equivoca siempre en la misma dirección no comprueba: enseña a ignorarlo.**
Ahora resuelve contra el acta y admite las ubicaciones conocidas del proyecto — no una búsqueda
libre, porque un `verify.sh` encontrado en `target/` no es el `verify.sh`.

Probado en los dos sentidos:

```
# acta buena
fase 0: 8 tickets · {'cerrado': 8}
  ok T1 ... ok T8
cada ticket de la fase tiene su artefacto en la ruta pedida      EXIT=0

# T2 citando un ADR renombrado
  x T2 · ADR R122: cerrado pero faltan ['adr/0153-inventado.md']
1 ticket(s) no cumplen: la fase no se empuja (R127)              EXIT=1
```

## T14 · el candado, y la carrera que tenía dentro

```
A ocupa 6 s → B intenta → B espera (pid 62032) x2 → B entra → EXIT=0
```

B **espera**, no falla. Es lo que hay que probar, porque un segundo push que falla se reintenta a
mano sin volver a pasar la puerta, y ese es el atajo que R109 prohíbe.

Pero la primera versión tenía una carrera: entre `mkdir` y escribir el `pid` hay una ventana en la
que el segundo proceso lee el candado como huérfano y **lo borra**, dejando a los dos publicando a la
vez. Ahora un `pid` ausente no es prueba de nada; diez segundos de `pid` ausente sí.

## T13 y el mensaje verde que afirmaba más de lo comprobado

El diseño de dos ramas (ronda 76) deja el paso en verde cuando el artefacto no existe **pero el
hueco está declarado con su comando**. El check hacía lo correcto; el mensaje no:

```
✔ presupuesto declarado con generaciones, celulas, estimado y real
```

…cuando no había presupuesto. El operador lee el verde, no las tres líneas de arriba. `verify.sh`
ahora lee la rama que el check tomó (`hueco declarado`) y elige `pass` o `warn`:

```
! R124 declarada con su comando: NO hay presupuesto con numeros todavia
```

Cinco de los seis pasos nuevos usan hoy la rama de hueco, y el verde lo dice.

## Y una cifra inventada dentro del check que cuenta fases

`regla_127` contaba filas `| **` para decidir si el documento de cadencia tiene seis fases. El
documento tiene **8** filas así (`| **total** |`, `| **coste de proceso** |`). Pasaba (8 ≥ 6) y
anunciaba «8 fases con hora de push» en un documento con 6. Corregido a `| **Fase`; medido: 8 antes,
6 después, y rojo cuando se quita la negrita.

## Lo que queda declarado con su comando, no cerrado

| hueco | dónde se declara | comando |
| --- | --- | --- |
| las 360 generaciones | `check-rules.py --solo-presupuesto-generacion` | `.venv/Scripts/python.exe scripts/measure-emergence.py --banco examples/banco-matematicas-v87.json --reanudar` |
| la hoja ciega del juez | `check-rules.py --solo-etiqueta-humana` | `.venv/Scripts/python.exe scripts/auditar-juez.py --etiquetas examples/juez-etiquetas-v88.json` |
| la resolución de los ejes en los artefactos | `check-rules.py --solo-resolucion-eje` | `python -c "print(1/8*0.06*100, 0.441031/43*0.04*100, 0.5*0.02*100)"` |

Los tres son fases 2, 4 y 5. **La fase 2 no empieza hasta que esta esté cerrada**: lanzar 360
generaciones con la puerta de 30 min por commit es cómo se pierde una ronda.
