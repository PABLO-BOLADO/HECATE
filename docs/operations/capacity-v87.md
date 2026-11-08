# La capacidad de la ronda 87: 70,47 → **68,92**, en dos actos

> Cifra canónica: **68,92** (`docs/operations/real-progress.md`). Base de R38 de aquí en adelante.
> El umbral **no** se mueve: sigue en **+2,00**.

## El cuadro

| acto | regla | qué cambió | aporte antes | aporte después | Δ |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | **R121** | `coherencia` retirada por su control negativo | 1,1250 | 0,0000 | **−1,125** |
| 2 | **R118** | `capacidad_solo_tejido` re-medida: 0,4444 → 0,3750 | 2,6667 | 2,2500 | **−0,417** |
| | | **neto** | | | **−1,542** |

70,47 − 1,542 = **68,93**, que el script imprime como **68.92** por el redondeo binario del tercer
decimal. La cifra publicada es la que imprime el script: **68,92**.

## Acto 1 · R121, la fórmula deja de pagar por un eje retirado

`coherencia` mide **0,375** con su control en `efecto real (negativo)`: peor que el azar (0,5208). Su
artefacto lleva `entra_en_la_formula: false` desde la ronda 82 y la fórmula **leía solo `estado`**.
Aportaba 1,125 puntos. Deja de aportarlos.

**El peso no se redistribuye.** Repartir 0,03 entre los otros tres ejes subiría la cifra por haber
quitado un sumando. El hueco se queda hueco.

## Acto 2 · R118, el eje de capacidad medido con el juez que dice la verdad

El eje valía 0,4444 (4 de 9 tareas discordantes) medido con el juez **anterior**, el que leía el
último número de la respuesta. Con el juez corregido vale **0,3750** (3 de 8). El juez nuevo es más
estricto y el eje baja.

Esto **no** es un retroceso del sistema: es el mismo sistema medido con un instrumento que ya no
sobreestima. Si el juez viejo aprobaba una tarea que el nuevo suspende, la tarea nunca estuvo
resuelta; lo que estaba resuelto era el criterio.

## Las tres cifras del delta, cada una con su pregunta

| delta | valor | pregunta que responde |
| --- | ---: | --- |
| contra `v4.1.0` (umbrales base) | **−2,31** | ¿el sistema puede hoy lo que podía en `v4.1.0`? **No** |
| de definición (R67/R113) | **+6,91** | ¿cuánto de la cifra es renegociación y no capacidad? **6,91** |
| contra el release anterior (`v4.3.4`, 70,47) | **−1,55** | ¿la ronda ha movido capacidad? **No, la ha medido mejor** |

**Ninguna de las tres se retracta.** Las tres dicen «no cumple» y las tres se publican con su
pregunta al lado, porque cada una mide algo distinto y esconder la que no conviene es el modo en que
un instrumento se convierte en propaganda.

## La decisión de release

R38 exige **+2,00** sobre la base y hay **−1,55**. El release de la ronda es **`v4.3.5`**, no
`v4.4.0`. Es la consecuencia mecánica de la regla, no una elección.

## Lo que esta bajada demuestra

Una métrica que nunca ha bajado por un defecto propio no ha demostrado que pueda bajar por un
defecto propio. Las dos bajadas de esta ronda son de **instrumento**:

- R121 quitó un sumando que el propio sistema había declarado inválido y que se seguía pagando.
- R118 cambió la regla con la que se decide si una respuesta está bien.

Ningún ticket de la ronda 87 ha empeorado el binario. Lo que ha cambiado es **qué se cuenta y con
qué se mide**, y eso —en este proyecto— vale más que dos puntos de cifra.
