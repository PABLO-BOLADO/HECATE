# A/B intercalado de lo que ya funciona: nada se suma al score, y `utility_matching` pierde

> Ticket 2 del prompt 60. Mide `metrica_21_ab_intercalado_de_politicas`. Cierra un hueco que el
> proyecto arrastraba: **`utility_matching` nunca se había medido**, sólo acotado.

## La tabla

140 tareas, 6 células, 840 respuestas ya volcadas, juez `EmbeddingJudge`. `coste` = tokens × (1 + p50 × 10⁻³).

| Política | Score | Tokens | Desvíos | p50 | p95 | Coste |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Constante `qwen2.5-3b`** | **0,5645** | **11,8** | 0 | 2859 ms | 12 296 ms | **45,37** |
| `utility_matching` | **0,5282** | 15,5 | 60 | **2603 ms** | **10 459 ms** | 55,79 |
| Oráculo | 0,6154 | 16,5 | 75 | 2141 ms | 13 271 ms | 51,89 |
| Con referencia (umbral 0,60) | 0,5577 | 12,8 | 9 | 2828 ms | 11 444 ms | 48,86 |
| Con referencia (umbral 0,90) | 0,5645 | 11,8 | 0 | 2859 ms | 12 296 ms | 45,37 |

## El hueco que se cierra: `utility_matching` = 0,5282

`docs/benchmarks/policy-confidence-intervals-v2.md` publicaba:

```text
| `utility_matching` | — | cota: entre 0,2860 y 0,6154 |
```

El guión no era un olvido: es que nadie lo había medido. **Ahora está medido: 0,5282.** Cae dentro
de la cota, que era lo único que se sabía.

Y el resultado es **negativo**, por partida triple contra la constante:

| | `utility_matching` | Constante | Δ |
| --- | ---: | ---: | ---: |
| Score | 0,5282 | **0,5645** | **−6,43 %** |
| Tokens | 15,5 | **11,8** | +31,4 % |
| p50 | **2603 ms** | 2859 ms | −8,9 % (lo único que gana) |

**`utility_matching` es un 6,43 % peor en calidad y gasta un 31 % más de tokens**, a cambio de un 9 %
menos de latencia mediana. Ese cambio no compensa: el coste combinado sube de 45,37 a 55,79.

Esto importa porque el **ADR 0027 conserva `Utilidad` como la política del organismo**. La medición
dice que esa política rinde menos que no enrutar y quedarse con `qwen2.5-3b`. No se retira aquí —eso
sería una decisión de arquitectura, no de este ticket— pero queda medido y con nombre.

## El intercalado: cero efecto de orden, y se comprueba

```text
orden: directo 0,5282 · inverso 0,5282 · discrepancia 0,00e0
```

La regla del maestro pide dos sesiones por tarea, la mitad empezando por una política y la otra mitad
por la otra. Sobre un volcado **estático** las políticas no aprenden del orden, así que las dos
sesiones dan la misma media. El test lo **comprueba** y falla si dejan de coincidir.

Por eso lo que el intercalado compra aquí no es control de orden, es **comparación por pares**:

```text
comparar dos medias marginales   →  arrastra la varianza entre tareas
comparar la diferencia por tarea →  esa varianza se cancela
```

Es más potente y es lo que la tabla de abajo usa.

## Por pares contra la constante

| Política | Gana | Empata | Pierde | Diferencia media |
| --- | ---: | ---: | ---: | ---: |
| `utility_matching` | 20 | 81 | **39** | **−0,0363** |
| Oráculo | 70 | 70 | 0 | +0,0509 |
| Con referencia (0,60) | **0** | 131 | 9 | −0,0068 |
| Con referencia (0,90) | 0 | 140 | 0 | +0,0000 |

Dos lecturas que la media sola escondía:

1. **`utility_matching` pierde más que gana**: 20 victorias contra 39 derrotas. No es que empate
   mucho y pierda poco; es que cuando se desvía de la constante (60 de 140 tareas) lo hace mal más
   veces que bien.
2. **La política con referencia nunca gana una tarea**: 0 victorias, 131 empates, 9 derrotas en el
   umbral 0,60. Sobre esto no hay nada que discutir: no puede ser mejor que la constante por
   construcción, porque cuando se desvía es porque la evidencia le dijo que sí y la evidencia se
   equivocó. En el umbral 0,90 no se desvía nunca y reproduce la constante exactamente (140 empates,
   coste idéntico 45,37).

## El criterio de detención, aplicado

La regla del ticket: «si el score de una combinación baja >5 % frente al mejor individual, no se
combinan».

| Combinación | Δ frente al mejor individual | ¿Se combina? |
| --- | ---: | --- |
| Constante + `utility_matching` | **−6,43 %** | **no** |
| Constante + referencia (0,60) | −1,19 % | dentro del 5 %, pero **gana 0 tareas** |
| Constante + referencia (0,90) | 0,00 % | indistinguible: no aporta |
| Constante + oráculo | +9,02 % | el oráculo no es una política, es una cota |

**Ninguna combinación sube el score.** Lo único que sube es el oráculo, que exige saber de antemano
cuál es la mejor célula para cada tarea.

## Las dos NCM: sólo bajan el coste, y una premisa era falsa

El ticket pedía usarlas «como post-procesadores del contexto». Medido:

| NCM | Dominio medido | Cifra | ¿Aplicable al banco? |
| --- | --- | ---: | --- |
| Federada | `examples/ncm-test-manifest.txt` (**prosa**) | 60,45 % de bytes | **sí**, mismo dominio |
| Tokenizador | `examples/ncm-code-manifest.txt` (**código**) | 40,31 % | **no sin medir** |

**La premisa era falsa**: el −40,31 % del prompt 59 se midió sobre código. Aplicarlo a la prosa del
banco sería extrapolar de dominio. Medido sobre el manifiesto de prosa da **−36,99 %**
(55 362 → 34 884 grupos, variante estricta). Ése es el número que se usa, y sale de una medición
nueva, no de una analogía.

Con las dos aplicadas al oráculo:

```text
score 0,6154  ->  0,6154        (sin cambio: son sin pérdida y no eligen célula)
bytes de contexto  × 0,3955
tokens             × 0,6301
coste          51,89 -> 20,52   (−60,5 %)
```

**Las NCM no se suman al score. Se suman al coste.** No eligen célula, no reescriben respuestas y
son reversibles sin pérdida, así que su efecto sobre la calidad es cero por construcción. Presentarlas
como una mejora de calidad habría sido el error fácil de este ticket; el test comprueba que su efecto
está en tokens y coste, y no en la puntuación.

## Veredicto

**El score no se suma; el coste sí baja.** De las cuatro políticas, sólo el oráculo mejora a la
constante, y el oráculo no es una política. La política con referencia empata con la constante en el
umbral 0,90 y pierde cuando se atreve a desviarse. `utility_matching`, que es la que el organismo
conserva, **rinde un 6,43 % por debajo de no enrutar**.

Las dos NCM validadas siguen valiendo lo que valían —compresión real y sin pérdida— pero valen en la
factura, no en el marcador.

## Lo que este ticket deja abierto

- **Por qué `utility_matching` pierde.** No se diagnosticó: se midió. El candidato obvio es que sus
  perfiles por dimensión (`expert-profiles-v3.json`) se construyeron con el juez viejo, pero eso es
  una hipótesis y no se comprobó.
- **Un A/B intercalado de verdad** exigiría que las políticas aprendieran del orden (una sesión
  cerrada por tarea). Sobre un volcado estático no se puede: no hay nada que aprender después de
  responder.
- **La latencia del federado.** El coste baja un 60 %, pero el receptor paga 596 decodificaciones
  autoregresivas por paquete (medido en el ticket 7 del prompt 59, no en CPU). Un coste que baja en
  bytes y sube en segundos no es una victoria sin más.
