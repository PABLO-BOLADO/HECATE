# Las cuatro métricas en la `v3.8.0`: idénticas, y por fin dentro del arnés

> Ticket 4 del prompt 60. Mide `metrica_23_cuatro_metricas_v5`.

## El hueco que este ticket encontró

`metrica_1` a `metrica_4` —cobertura, redundancia, célula débil y especialización— seguían midiendo
con `matriz(...)`, el **juez viejo**. `emergence-four-metrics-v4.md` publicó las cifras con el juez
nuevo, pero **ningún test las recalculaba**: se midieron fuera del arnés.

Eso significa que si una de las cuatro se movía, **nada fallaba**. Ahora está medida dentro del
arnés, y a partir de aquí una regresión tiene dónde romperse.

## La tabla

140 tareas, 6 células, juez `EmbeddingJudge`.

| Métrica | `v3.8.0-rc1` (v4 publicada) | Ahora (recalculada) | Δ | ¿Cumple? |
| --- | ---: | ---: | ---: | --- |
| Cobertura (corte 0,6) | 9 | **9** | **0** | igual |
| **Cobertura (corte 0,7)** | **3** | **3** | **0** | igual |
| Cobertura (corte 0,8) | 3 | **3** | **0** | igual |
| Unión (corte 0,7) | 42 | **42** | 0 | igual |
| Mejor célula (corte 0,7) | 39 | **39** | 0 | igual |
| Células quitables | 5 de 6 | **5 de 6** | 0 | igual |
| Célula débil (nunca gana) | ninguna | **ninguna** | 0 | igual |
| Especialización (`utility_matching`) | — | **−6,43 %** | — | **pierde** |
| Especialización (referencia 0,60) | — | −1,20 % | — | pierde |
| Especialización (referencia 0,90) | — | **+0,00 %** | — | no aporta |

**Las siete primeras filas reproducen la v4 exactamente.** Eso valida la v4 y, más importante,
convierte sus cifras en algo que el repositorio comprueba en cada `verify.sh`.

## Por qué Δ es cero, y por qué no es una excusa

El ticket pide re-medir «con las NCM validadas integradas en el camino (si el Ticket 2 dice que se
suman)». **El ticket 2 dijo que no se suman al score**, así que no hay nada que integrar en la
decisión. Pero conviene ser exacto sobre por qué:

Las dos NCM validadas **no tienen punto de integración en este camino**. No reciben una tarea ni
devuelven una célula: la federada comprime bytes entre nodos y el tokenizador agrupa posiciones para
emitir menos tokens. Ninguna de las cuatro métricas —cobertura, redundancia, célula débil,
especialización— depende de bytes ni de tokens. Depende de **qué célula responde qué**.

Escribir `assert_eq!(x, x)` para «demostrar» el Δ = 0 habría dado un test verde que no comprueba
nada. Se evitó a propósito; el comentario en el código lo deja dicho para que nadie lo añada después
creyendo que falta cobertura.

**Lo que sí se midió (ticket 2):** bytes × 0,3955, tokens × 0,6301, coste 51,89 → 20,52. El efecto
existe, está en la factura, y no en el marcador.

## La política con referencia, como defecto

El ticket pide usarla como política por defecto en las tareas con referencia. Medido:

| Política | Score | Frente a la constante |
| --- | ---: | ---: |
| Constante `qwen2.5-3b` | 0,5645 | — |
| `utility_matching` | 0,5282 | **−6,43 %** |
| Con referencia (umbral 0,60) | 0,5577 | −1,20 % |
| Con referencia (umbral 0,90) | 0,5645 | +0,00 % |

**No mejora la especialización en ningún umbral.** En 0,90 es idéntica a la constante porque nunca
se desvía; en 0,60 se desvía 9 veces y las 9 empeora (0 victorias, 131 empates, 9 derrotas, medido
en el ticket 2).

Y el criterio de detención del ticket dice: «si alguna métrica baja >5 %, se revierte la integración
y se documenta». **`utility_matching` baja un 6,43 %**, que supera el 5 %. La integración que hay
que revertir no es la de las NCM —que no tocan nada— sino la de `utility_matching` como política del
organismo, que es lo que el ADR 0027 conserva. Se documenta aquí; revertirla es una decisión de
arquitectura y no de este ticket.

## El veredicto

**Ninguna de las cuatro métricas emergentes se mueve.** La `v3.8.0` no las mejora ni las empeora:
las deja donde la v4 las dejó, y añade la única cosa que faltaba, que es que estén medidas dentro del
arnés.

La cobertura sigue siendo **3 tareas de 140** (2,1 %), que es un tercio de lo que el ADR 0027
atribuía al tejido. Eso no cambia con este prompt.

## Lo que queda abierto

- **La especialización no tiene intervalo.** El −6,43 % de `utility_matching` aguantó 200
  remuestreos (ticket 3), pero su intervalo de confianza no está calculado.
- **`metrica_1` a `metrica_4` siguen con el juez viejo.** Este test añade la versión nueva, no
  sustituye las viejas. Tener las dos no es un error —permiten comparar—, pero hay que saber cuál se
  cita.
- **La cobertura con 1000 extracciones** no se remuestreó: el ticket 3 lo hizo con el score de las
  políticas, no con las cuatro métricas.
