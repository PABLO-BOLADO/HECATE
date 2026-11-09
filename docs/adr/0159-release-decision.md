# ADR 0159 · Decisión de release: `v4.3.6`, no `v4.4.0`

- **Estado**: aceptado
- **Fecha**: 2026-11-16
- **Ronda**: 88
- **Reglas**: R38, R28, R11, R122, R124, R126, R127

## Contexto

R38 exige que la capacidad suba **≥+2,00** por release o el release **no se emite como minor**. La
base de esta ronda era **68,92** (`v4.3.5`) y la cifra final es **68,92**. Delta: **0,00**.

`scripts/check-capacity-delta.py --json` lo dice sin que nadie lo interprete:

```json
{"capacidad_vigente": 68.92, "linea_base": 64.74, "delta_sistema": -2.72,
 "delta_definicion": 6.9, "minimo": 2.0, "cumple": false}
```

No hay lectura de la regla que convierta 0,00 en +2,00.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · emitir `v4.4.0` porque «la ronda arregló catorce defectos del proceso» | los catorce defectos son reales y no son capacidad. R38 mide la cifra; ablandarla aquí la deja sin efecto |
| **B** · emitir `v4.4.0` porque «Σ = 1,79 está cerca de 2,00» | 1,79 es el **máximo detectable** sumando un paso de cada eje, no lo logrado. En versatilidad lo logrado es **0,0000** |
| **C** · no emitir release | el trabajo está hecho, publicado y medido; R28 pide emitir con el backlog gestionado |
| **D** · emitir `v4.3.6` (parche) con las tres falsaciones publicadas | **elegida** |

La opción **A** es la trampa de siempre con otra ropa. En la ronda 87 la excusa era «el instrumento
mejoró»; aquí sería «el proceso mejoró». Las dos son ciertas y ninguna es capacidad.

## La decisión

**`v4.3.6`.** Un parche que publica:

1. **Las tres falsaciones**: P2 (composición, `0` victorias y `9` derrotas), P3 (versatilidad,
   `0,0000`) y el criterio de ganancia por categoría (R115, `0` de 3 categorías).
2. **La única predicción cumplida**, P4, con su letra pequeña: el tejido llega a `0,70` en **8 de
   20** tareas, pero **no supera a la mejor célula en ninguna de las 20**.
3. **Las dos definiciones de cobertura** con su diferencia de `0,121` puntos, publicadas las dos.
4. **La resolución de los cuatro ejes** y la resta que ordena la ronda: **Σ = 1,79 < 2,00 = R38**.
5. **Seis reglas nuevas** (R122–R127), pasos 100 a 105 del gate.
6. **Los 360 generaciones ejecutadas** (240 de composición + 120 de creatividad), que la ronda 87
   había diferido dos veces con la misma excusa.

## Los catorce defectos, y por qué se cuentan aquí

Todos se encontraron **ejecutando** el proceso nuevo, no leyéndolo. Los tres primeros habrían
dejado la puerta verde sin verificar nada:

| # | defecto | qué habría dejado pasar |
| --- | --- | --- |
| 1 | `verify.sh` exigía `$gitdir/objects`; un worktree enlazado usa `commondir` | **la puerta se negaba a correr donde R122 la manda**, y culpaba a OneDrive |
| 2 | `check-fase.py` resolvía contra la raíz del repo | **el acta de la Fase 0, entera en verde, salió roja con sus 8 tickets** |
| 3 | `push-lock.sh` borraba un candado **vivo** (ventana entre `mkdir` y `pid`) | dos pushes simultáneos con `cannot lock ref` |
| 4 | el worktree corrió `874 passed, 4 skipped` frente a `878` | `/data/` está en `.gitignore`: la puerta verificaba menos y decía verde |
| 5 | `verify.sh` imprimía `pass` en la rama «hueco declarado» | un hueco declarado se leía como comprobación superada |
| 6 | `regla_127` contaba ` | **` y veía **8 fases donde hay 6** | la regla contaba filas de tabla, no fases |
| 7 | `push-lock.sh -- <cmd>` ejecutaba `git push <cmd>` | `option 'push-option' requires a value` |
| 8 | `.push-lock/` sin ignorar | **el hook se negaba a publicar por su propio candado** |
| 9 | el gate **se callaba al fallar** (`cat` del log abortaba con `set -e`) | 27 minutos repetidos para leer una línea |
| 10–14 | `PYTHON` relativo, `.venv` no heredado, 3 tests con ruta fija, manifiesto del corpus sin regenerar | verdes falsos o rojos sin causa |

La lección que se queda escrita: **un worktree enlazado no hereda nada** — ni `objects`, ni `.venv`,
ni `target`, ni `data/`. Y: **un comprobador que se equivoca siempre en la misma dirección no
comprueba**; los catorce errores iban todos en la dirección de dejar pasar.

## Por qué esto vale más que dos puntos

Por primera vez el proyecto tiene un proceso cuyo **árbol verificado es el commit publicado**
(R122), cuyo **coste por push es una fase y no un ticket** (R127) y cuya **cifra no puede subir
moviendo un umbral** porque cada eje declara por debajo de qué magnitud no afirma nada (R126).

Y por primera vez el sistema **midió lo que llevaba tres rondas prometiendo**: 360 generaciones, con
`--reanudar` y volcado por célula. El resultado fue negativo y se publica. Una ronda que solo
publica cuando gana no mide.

## Consecuencias

- La base de R38 **sigue en 68,92**. La ronda 89 tendrá que subir a **70,92** para emitir un minor.
- El ítem por el que se pretende llegar queda **nombrado**: `tareas_compuestas_resueltas`, margen
  **+3,89**, condición `0,029 → 0,53`. No está bloqueado por hardware ni por ninguna regla.
- El backlog queda gestionado: **4 abiertos** con dueño y fecha de los 15 permitidos, **0 huérfanos**
  sobre 151 tickets auditados.
- Σ resoluciones = **1,79 < 2,00**: un paso mínimo en cada eje **no paga un minor**. Se necesitan dos
  pasos, o un ítem que no sea un eje.

## Lo que no se hace

- **No se renegocia ningún umbral.** Ni R38 en +2,00, ni el `0,70` de correcta, ni el `≥3` con `≥+6`
  de la ganancia por categoría.
- **No se convierte un hueco en un cero.** Los huecos declarados siguen declarados, con su motivo.
- **No se le pide al sistema la etiqueta humana.** `examples/juez-etiquetas-v88.json` tiene 21
  huecos y no 21 ceros (R125).
- **No se reescribe ningún documento fechado.** Este ADR convive con 0151; no lo sustituye.
- **No se emite `v4.4.0`.** La cifra no se movió, y decirlo es el trabajo.

## Los huecos que la ronda 89 hereda, nombrados

| hueco | qué falta | coste |
| --- | --- | --- |
| etiquetas humanas del juez | 21 filas en `examples/juez-etiquetas-v88.json` | ~15 min de una persona |
| calibración del juez (20 % de R84) | instrumento externo | bloqueado, declarado |
| segundo banco de creatividad | sellarlo antes de medir (R72) | construir y sellar |
| segunda célula de la familia 3B | es el cuello: 4 de 6 células por debajo de 0,50 | ronda 89 |
| tercera categoría para R115 | bancos con ≥3 categorías declaradas **antes** del sello | construir el banco |
