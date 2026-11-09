# El instrumento y R38: el control que existe no gobierna esta ronda (N4)

- **Ronda**: 90 · **Fase**: 1 · **Reglas**: R38, R46, R90, R103, R123, R136, R138

## El problema, en una línea

**`check-capacity-delta.py` separa lo que sube por mover un umbral de lo que sube por mejorar el
sistema. No separa lo que sube por arreglar un instrumento. Y esta ronda hace lo segundo.**

## Lo que el script sí gobierna

`scripts/check-capacity-delta.py` publica dos deltas y **solo cuenta el segundo**:

| delta | qué es | ¿cuenta para R38? |
| --- | --- | --- |
| `delta_definicion` | lo que sube por **renegociar un umbral** (ADR 0066) | **no** |
| `delta_sistema` | lo que sube con **los mismos umbrales** que la línea base | **sí** |

Se calcula midiendo la capacidad de hoy **dos veces**: con los umbrales vigentes y con
`--umbrales-base`, y comparando la segunda con `LINEA_BASE = 64,74` (`v4.1.0`).

**Está bien hecho y es exactamente el control que hacía falta en la `v4.0.4`**, cuando 5,54 puntos
entraron por la puerta de atrás de una renegociación. El ADR 0060 lo dejó escrito con esas palabras.

## Lo que el script no ve

El script compara **la cifra de hoy con la cifra de antes**. Si entre las dos lo que cambió es el
**instrumento** con el que se mide un ítem, el delta entra en `delta_sistema` sin que nada lo
distinga.

| cambio | ¿lo separa `delta_definicion`? | ¿debería contar para R38? |
| --- | --- | --- |
| mover un umbral | **sí**, lo separa | no |
| cambiar el juez de un ítem | **no**, entra en `delta_sistema` | **depende**, y hay que decirlo |
| cambiar el banco de un ítem | **no** | **no** (R123: un número que sube al cambiar de banco no sube) |
| cambiar la unidad de medida | **no** | **no**, no se compara |

**El control existe y no gobierna esta ronda.** Es el mismo patrón que la ronda 87 encontró tres veces
en una semana: `entra_en_la_formula` publicado y no leído, una tolerancia once veces mayor que la
deriva que debía cazar, y un campo `condición` de ADR escrito por lo que la propuesta *iba a* producir.
Los tres dejaban la cifra **alta**.

## Por qué pasar al juez vigente NO es «maquillar»

Aquí está la distinción que sostiene toda la ronda:

| | maquillar | corregir |
| --- | --- | --- |
| qué se cambia | el **umbral** o el **banco** hasta que la cifra suba | el **instrumento** que el proyecto ya declaró inservible |
| qué se mide después | otra cosa, y se compara como si fuera la misma | lo mismo, con un instrumento que sí lo mide |
| ¿sube la cifra? | **sí, por definición** | puede subir, bajar o no moverse |
| ¿la decisión depende del resultado? | **sí** | **no**: se aplica el instrumento vigente y se publica lo que dé |

**La prueba de que no es maquillar es que la dirección no está garantizada.** En la ronda 88 el juez
corregido **bajó** una nota de 0,4444 a 0,3750 y se publicó la bajada (R11, ADR 0146). Un instrumento
que solo puede subir no es un instrumento: es un argumento.

Y hay una segunda prueba, más fuerte: **el instrumento vigente es el que R84/R96 ya exigían**. No se
elige ahora para que la cifra suba. Se aplica el que las reglas llevan cinco rondas diciendo que hay
que usar.

## La consecuencia para esta ronda, dicha antes de medir

**Si el bloque 2 mueve la cifra, el delta es `delta_sistema` y contará para R38, con una línea que lo
declare.** No se va a inventar un tercer delta para esconderlo, y tampoco se va a llamar «mejora del
sistema» sin decir que lo que cambió fue el instrumento.

Queda escrito aquí, **antes de medir** (R12), para que no se decida después de ver el número:

| bloque | qué cambia | en qué delta cae | se declara |
| --- | --- | --- | --- |
| 2 · `calidad_del_banco` | el instrumento (juez) | `delta_sistema` | **sí**, con `instrumento_anterior`/`instrumento_nuevo` (R138) |
| 2 · `acierto_del_banco` y los otros 3 | el instrumento (juez) | `delta_sistema` | **sí**, igual |
| 3 · `latencia_p50` y `tokens_por_tarea` | la **medición**, no el instrumento | `delta_sistema` | **sí**, con las 5 corridas y la Δ mínima (R139) |
| 4 · el pool de 2 | el **sistema** | `delta_sistema` | es una mejora real si la ablación degrada |
| 5 · `cobertura_coste` | re-derivación en su banco | `delta_sistema` | sí, sin mezclar denominadores |

## Lo que este documento pide, y a quién

**No pide cambiar `check-capacity-delta.py` en esta ronda.** Cambiar el instrumento que juzga la ronda
mientras la ronda se está midiendo es autocalificarse, y eso es el defecto que R38 existe para
impedir.

**Pide que quede escrito**, y queda: `delta_definicion` cubre umbrales y **no** cubre instrumentos. Si
en una ronda futura el cambio de instrumento se vuelve la palanca principal, hará falta un tercer
delta —`delta_instrumento`— con su ADR. Hoy no se necesita porque el bloque 2 es una corrección
puntual, no una palanca.

## La cifra que sí hay que vigilar

| comprobación | hoy | tras la ronda |
| --- | ---: | ---: |
| capacidad (definición vigente) | 68,92 | ? |
| capacidad (umbrales base) | 62,02 | ? |
| `delta_sistema` | **−2,72** · `cumple: false` | ? |
| R38 (mínimo) | **+2,00** | +2,00, **sin mover** |

**El umbral no se toca.** Si P6 falla, se escribe el ADR de techo estructural (R46) con la tabla de
márgenes y la causa, que es lo que R46 pide y lo que la ronda 88 debía haber hecho.
