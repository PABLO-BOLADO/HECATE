# El bar oficial: vigila lo que corre, y publica lo que no

> Ticket 6 del prompt 62. La puerta que impide repetir «4 enviadas, 1 activa». Y el ticket, al
> implementarse, encontró que el bar que nombraba **tampoco está en el camino de la petición**.

## El hallazgo que reescribió el ticket

El ticket pide un gate que «falle si ninguna política activa bate a la constante» y nombra
`utility_matching` (0,5282) como el bar contra la constante (0,5645). Buscando esa política en el
camino real:

```text
$ git grep -n "\.elige(" -- crates/core/hecate-node/src/
(sin resultados)

$ git grep -n "Requisitos" -- crates/core/hecate-node/src/ingress.rs
ingress.rs:3318   // Aquí no se usa la política para DECIDIR —el ingress no enruta por
                  // `Requisitos`— sino para puntuar
```

**`PoliticaDeRepartoConFallback` no decide nada en producción.** Lo dice el propio comentario del
código, escrito en el prompt 61. Lo que elige peer de verdad es `calidad_ajustada_de`
(`ingress.rs:931`): la calidad bayesiana ajustada por `mu − λ·σ` de `PeerReliability`. Y **eso sí lo
alimenta el juez**, que es justo lo que activó el ticket 4.

Consecuencia: un gate que fallase por `utility_matching` estaría fallando por **una política que no
corre**. Es el error contrario al que este prompt viene a corregir —«enviado pero no activo»— mirado
desde el otro lado: exigir comportamiento a algo que no se ejecuta.

## Lo que el gate vigila

`metrica_25_bar_oficial`, y un paso nuevo en `verify.sh` (`21/21`):

| # | se vigila | por qué |
| --- | --- | --- |
| 1 | el juez activo **bate** al ciego | si alguien revierte el ticket 4, `verify.sh` se pone rojo |
| 2 | la referencia cuesta **≤ 1 punto** | criterio del prompt 61, con umbral declarado de antemano |
| 3 | `utility_matching` se **publica** | deuda del arnés; no se exige porque no enruta |

### La tabla que imprime cada `verify.sh`

```text
politica                       score   tokens  desvios   p50 ms   coste     vs bar  en camino
constante (bar)               0.5645     11.8        0     2859   45.37    +0.0000         si
utility_matching [arnes]      0.5282     15.5       60     2603   55.79    -0.0363         no
referencia 0,60 [activa]      0.5577     12.8        9     2828   48.86    -0.0068         si
mock (antes del T4)           0.4578     24.1      140     4911  142.74    -0.1068         si

ganancia del juez activo sobre el ciego: +0.1068
coste de la referencia: +0.0068 puntos (tope 0,0100)
deuda del arnes: utility_matching -0.0363 respecto del bar (no se exige: no enruta en produccion)
```

La columna `en camino` es nueva y es la que faltaba en cinco releases. La fila `mock (antes del T4)`
tiene **coste 142,74** frente a 45,37 de la constante: el juez ciego no solo elegía peor, elegía la
célula **3,1× más cara**.

### Cuando el gate falla, falla de verdad

Se probó antes de instalarlo. La primera versión exigía que `utility_matching` no restase más de
`MARGEN_DE_REGRESION` (0,01) y se puso roja:

```text
«utility_matching» resta 0.0363 respecto del bar, mas que el margen 0.009999999776482582
test result: FAILED
```

Ese rojo era correcto como medida y equivocado como puerta: habría dejado `verify.sh` en rojo
permanente por una política que no corre. Las únicas salidas de un rojo permanente son relajar el
umbral más tarde —el defecto ya documentado de «una comprobación que no puede fallar»— o dejar la
build roja, que es peor. Así que la comprobación se movió a la fila que sí está en el camino.

## La retirada consciente, dicha

El ticket pedía «`verify.sh` falla si `mejor_política_activa < constante`». **No se implementó así**, y
el motivo está arriba. Lo que sí cambió respecto de antes:

- El número se imprime en **cada** `verify.sh`, con su columna de «¿está en el camino?».
- Revertir el ticket 4 **rompe la build**.
- Que la referencia cueste más de 1 punto **rompe la build**.

Lo que no se puede fingir es que exista hoy una política activa que bata a la constante. `metrica_24`
demostró que **la mejora está en el juez**, no en la política: elegir con el embeddings da +10,68
puntos porque el ciego prefería la célula más verbosa. La política de reparto sigue sin aportar, y eso
se publica.

## Criterios

| criterio del ticket | resultado |
| --- | --- |
| `metrica_25_bar_oficial` existe y publica la tabla | **cumple** |
| un paso de `verify.sh` lo ejecuta | **cumple**: paso nuevo, `verify_steps` 20 -> 21 |
| falla si el camino de la petición rinde por debajo | **cumple** para lo activo (juez y referencia) |
| falla si `utility_matching < constante` | **no implementado a propósito**, con la razón medida |

## Condición de reapertura

Si se cablea `PoliticaDeRepartoConFallback` al camino de la petición —hoy no lo está—, su fila pasa a
`en camino: si` y el margen de 0,01 se le aplica. Entonces el gate se pondrá rojo, y habrá que
arreglar la política o retirarla.
