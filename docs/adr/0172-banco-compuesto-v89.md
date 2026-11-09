# ADR 0172 · La verificación no se reproduce en los cuatro bancos: P4 falsada

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R14, R73, R91, R106, R108, R126, R133

## Contexto

La fase 2 midió la verificación cruzada sobre 100 tareas de un solo volcado y concluyó `fragil`: la
ablación que decide —quitar el verificador— no degrada.

La fase 4 la mide **donde el ítem la necesita**: sobre los **cuatro bancos compuestos** que deciden
`confirman / 4` en la capacidad. Es la otra mitad del ítem, y sin ella la ronda solo habría mirado un
banco.

**Cero generaciones nuevas:** las piezas de los cuatro bancos existen en volcados ya publicados, con
cobertura **39/39, 35/35, 49/49 y 49/49**. El script aborta si falta una pieza.

## Lo que se midió

| banco | tareas | `seleccion` | `consenso` | **`verificacion`** | tejido publicado |
| --- | ---: | ---: | ---: | ---: | ---: |
| `v78-p1` | 61 | 6 | 6 | **8** | 7 |
| `v78-val-p1` | 49 | 1 | 0 | **1** | 1 |
| `ciego-1` | 50 | 3 | 3 | **4** | 3 |
| `ciego-2` | 59 | 3 | 1 | **2** | 1 |
| **total** | **219** | **13** | **10** | **15** | **12** |

**La verificación gana a la selección en 3 bancos de 4** (+2, 0, +1, −1), **bate al consenso en los
cuatro** y **no queda por debajo del tejido publicado en ninguno**.

Con el test de signos sobre pares discordantes —el mismo método con el que el banco calculó su `p`:

| banco | a favor | en contra | discordantes | `p` dos colas | ¿confirma? |
| --- | ---: | ---: | ---: | ---: | --- |
| `v78-p1` | 2 | 0 | 2 | 0,5000 | **no** |
| `v78-val-p1` | 0 | 0 | 0 | 1,0000 | no |
| `ciego-1` | 1 | 0 | 1 | 1,0000 | **no** |
| `ciego-2` | 0 | 1 | 1 | 1,0000 | **no** |

**0 de 4 confirman.**

## La decisión

**P4 se declara falsada y la ruta C no llega a R38 por esta vía.** No se adopta la verificación como
palanca del ítem; el ítem se queda en **1 de 4** confirmaciones.

**El valor del ítem sí sube**, de `0,028689` a `0,032787`, porque la base pasa de `7/61` a `8/61`. Es
real y es pequeño: en puntos de capacidad, prácticamente nulo.

**Y la rampa se publica al lado** (R133): con una confirmación, para llegar a `0,53` haría falta una
base de **2,12**, imposible. La condición del ADR 0159 sigue siendo imposible con 1 o 2 bancos.

## Por qué 3 de 4 no es un efecto

Porque **la potencia es nula**. Con **dos pares discordantes** en el mejor banco, `p` bilateral es
`0,5000`: exactamente la diferencia que la ronda 88 publicó y **desestimó bien**.

R73 exige calcular la potencia **antes** de concluir. Aquí:

| banco | discordantes | `P(X ≥ a_favor)` bajo H0 |
| --- | ---: | ---: |
| `v78-p1` | 2 | 0,25 para 2 de 2 |
| `ciego-1` | 1 | 0,50 para 1 de 1 |

**Con un par discordante no se puede afirmar nada.** Declarar «el efecto se reproduce» con `1/1`
sería el defecto que R73 y el §11 del encargo prohíben expresamente: reclamar como victoria una
diferencia con `p = 0,50`.

## Lo que **no** se hace

1. **No se sustituye el `p` publicado del banco.** El del banco mide el tejido de la ronda 78 con la
   nota del juez; el de esta fase mide la verificación de la ronda 89 con aciertos. Son dos
   estadísticos distintos y se publican los dos. Cambiar el publicado sería reescribir la historia del
   ítem para que la cifra suba.
2. **No se mueve el umbral de `confirma`** de `p < 0,05`. Ni se cuenta `p` de una cola para que pase.
3. **No se re-mide** la composición por pasos (falsada dos veces, R14, R112). Esto es otra capacidad.
4. **No se declara `propuesta_con_ADR`** para tener una salida cómoda. La fase se cierra
   `falsado` con su tabla (R108), que es el estado que la evidencia sostiene.

## Consecuencias

- **La release de esta ronda es `v4.3.7`, no `v4.4.0`.** R38 pide `+2,00` y la ruta C se queda en
  `1,7910` con un ítem que no se mueve. Se decide formalmente en la fase 5 (ADR de release).
- `examples/banco-compuesto-v89.json` es el artefacto canónico: por banco, las tres políticas, las
  dos columnas de R95, el test de signos y la rampa del ítem.
- **La ronda 90 hereda una pregunta concreta y medible:** qué hace falta para que el efecto se
  reproduzca en dos bancos. Con 1 o 2 pares discordantes por banco, la respuesta es **más tareas por
  banco**, no otra pasada sobre las mismas.
- **La verificación se queda en el código.** Bate al consenso en los cuatro bancos y no empeora en
  ninguno. Lo que no se declara es que sea palanca del ítem.

## Lo que no cambia

- **R38 sigue en `+2,00`.** Ningún umbral se mueve.
- **R82 sigue vigente**: la superioridad es un teorema; se mide cuánto se manifiesta, y hoy se
  manifiesta en `8/61` del banco base.
- **El ítem sigue pagando `confirman / 4`**, que es su fórmula desde la ronda 78. No se cambia la
  fórmula para que la cifra suba.
