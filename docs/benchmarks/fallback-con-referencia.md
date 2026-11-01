# La política con referencia: +49,9 % del margen, y no por donde se esperaba

> Ticket 6 del prompt 58. **`%_margen_capturado = +49,9 %`** decidiendo con `ReferenceEvaluator`,
> frente a **0,0 %** decidiendo con `MockEvaluator`. Las dos cifras se miden con el **mismo** juez.

## Qué se implementó

`PoliticaDeRepartoConReferencia`, en `crates/core/mesh-router/src/fallback_policy.rs`. No es una
política nueva: es la misma con la pieza que le faltaba, **saber si tiene referencia**.

```rust
let politica = PoliticaDeRepartoConReferencia::nueva("qwen2.5-3b");
let nota = politica.puntuar(referencia, valor);
nota.valor();               // la nota, en [0, 1]
nota.confianza();           // 1,00 con referencia · 0,30 como mucho sin ella
nota.origen();              // OrigenDeNota::Referencia | SinReferencia
nota.sirve_para_desviar();  // sólo si hubo referencia
```

Tres decisiones que están en el tipo para que no se puedan deshacer por descuido:

| Decisión | Por qué |
| --- | --- |
| La confianza viaja **con** la nota, no al lado | Devolver un `f32` y una bandera por separado invita a quedarse con el número y olvidar la bandera, que es exactamente lo que pasó |
| El techo sin referencia es **0,30 y no se puede subir desde fuera** | `con_confianza_sin_referencia(0,99)` devuelve 0,30. Si el techo fuera configurable, el defecto que este tipo corrige reaparecería sin que nadie lo notara |
| `sirve_para_desviar()` es **falso** sin referencia | El techo está por debajo de `UMBRAL_DE_DESVIO_POR_OMISION`; hay un test que fija esa invariante para que las dos ideas no puedan contradecirse |

`elige()` **delega** en `PoliticaDeRepartoConFallback::elige` y devuelve lo mismo. Hay un test que
compara las dos sobre las 4 dimensiones × 5 umbrales: si divergieran, una de las dos estaría
mintiendo sobre lo que hace.

## El protocolo

- **70 tareas** del banco con referencia (selección determinista por identificador, mitad par).
- Cada tarea se predice **dejándola fuera**: la tabla de desvíos se construye con las otras 69.
- **Todas** las políticas se puntúan con `ReferenceEvaluator` (Jaccard contra la respuesta de
  verdad). Sólo cambia la matriz con la que **deciden**, que es la variable del ticket.
- Base = la mejor célula elegida **sin** referencia, puntuada con la referencia. Estado del arte
  honesto de un sistema que no tiene con qué comparar.
- Oráculo = la mejor célula de cada tarea, puntuada con la referencia.

## El resultado

```text
base 0,1498 · oráculo 0,3244 · margen disponible 0,1746

umbral   decide sin ref.  desvíos   decide con ref.  desvíos
0,50          0,1498         0           0,2357         5
0,55          0,1498         0           0,2357         5
0,60          0,1498         0           0,2357         5
0,65          0,1498         0           0,2369         0
0,90          0,1498         0           0,2369         0

sin referencia   nota 0,1498 · captura  +0,0 %
con referencia   nota 0,2369 · captura +49,9 %
```

## De dónde sale el 49,9 %, y de dónde no

**No sale de los desvíos.** Con el umbral por omisión, la política con referencia **no desvía en
ninguna de las 70 tareas** (`desvíos = 0`). Y cuando se baja el umbral hasta que desvía en 5, la nota
**empeora** (0,2369 → 0,2357).

Todo el margen sale de una sola cosa: **elegir qué célula es la constante usando un juez que compara
contra la respuesta correcta**. La matriz ciega elige una constante que, juzgada con la referencia,
vale 0,1498. La matriz con referencia elige otra que vale 0,2369. Sobre un margen de 0,1746, eso es
el 49,9 %.

Esto no contradice el ADR 0031: **lo confirma por otro camino**. Aquel ADR dijo que el fallback no
capturaba margen; este dice que el margen estaba ahí, que lo que fallaba era el instrumento con el
que se elegía el punto de partida. El mecanismo de desvío sigue sin aportar nada — ni con el juez
bueno.

## Lo que este resultado **no** autoriza a decir

1. **No es un número desplegable.** El umbral se elige mirando las 70 tareas, así que `+49,9 %` es
   una **cota superior** de lo alcanzable. Sirve para comparar dos matrices, que es la pregunta del
   ticket, y para nada más.
2. **No dice que el juez con referencia sea mejor en general.** `ReferenceEvaluator` puntúa por
   Jaccard contra **una** respuesta de referencia. Gana a `MockEvaluator` en las tareas donde esa
   referencia es la respuesta correcta, que es como está construido el banco. En producción no hay
   referencia, y por eso el tipo existe: para que el sistema **sepa** que no la tiene.
3. **No absuelve al fallback.** Sigue sin capturar margen por sí mismo. La captura es de la elección
   de la constante.

## El hallazgo incómodo: el umbral de 0,90 nunca se alcanza

Con la matriz de referencia y el umbral por omisión, la política **no desvía nunca**. El umbral pide
`P(Beta(a+1, f+1) > 0,5) > 0,90`, que con el prior uniforme exige al menos **8 victorias sin ninguna
derrota**. Y `registrar_puntuaciones` cuenta un **empate como derrota** —decisión documentada y
deliberada—, pero un Jaccard produce muchísimos empates en `0,0`: dos células que fallan la tarea
sacan las dos cero.

Resultado: la evidencia nunca llega al mínimo, y el desvío nunca se declara. **El cuello de botella
del fallback no es el juez ni el umbral: es que la regla de evidencia trata «no hay información»
como «hay información en contra».**

Esto queda medido y **no se arregla en este ticket**: cambiar el tratamiento del empate cambia el
significado de toda la tabla de evidencia del ADR 0031 y exige su propia medición. Se anota como
condición de reapertura del ADR 0036.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_19 -- --nocapture
cargo test -p mesh_router fallback
```

El primero mide; el segundo comprueba el contrato de confianza (8 tests).
