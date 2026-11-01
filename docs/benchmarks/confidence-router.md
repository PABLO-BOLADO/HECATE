# ¿Una política por confianza captura el margen del oráculo?

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - el **margen de +0,1240** sobre la constante. El margen real es **+0,0509**, porque la constante correcta es `qwen2.5-3b` y no `llama-3.2-3b`; ver `docs/benchmarks/policy-confidence-intervals-v2.md`.
>
> `docs/benchmarks/confidence-router.md`


> **Este documento decide si el ticket 5 se implementa.** El número 2 (`confidence-auc.md`) midió que
> la confianza separa células dentro de una misma tarea (AUC intra-tarea **0,757**). El número 3
> (`oracle-router.md`) midió que hay **+0,1240** de margen capturable. Este documento une los dos:
> simula la política y mide cuánto margen captura de verdad.
>
> Medido con `cargo test -p hecate_node --test four_metrics metrica_8 -- --nocapture`.
> La política «confianza» elige, por tarea, la célula con mayor `exp(media logprob)`.

---

## La tabla completa

| Política | Puntuación media | Clava/140 | Precisión sobre mejor clara |
| --- | --- | --- | --- |
| Oráculo | 0,7158 | 140 | 40/40 (100,0 %) |
| **Siempre `llama-3.2-3b`** | **0,5918** | 102 | 15/40 (**37,5 %**) |
| Azar entre las dos mejores | 0,5696 | 94 | 11/40 (27,5 %) |
| **Confianza** | **0,5521** | 96 | 10/40 (**25,0 %**) |
| Router actual (utilidad) | 0,4926 | 82 | 6/40 (15,0 %) |
| Utilidad, reserva = mejor media | 0,4926 | 82 | 6/40 (15,0 %) |

Como control del instrumento, esta tabla **reproduce el 37,5 % (15/40) y el 15,0 % (6/40)** de la
métrica 4 y de v3.6.0. El arnés es el mismo; lo que cambia es que ahora tiene rivales.

---

## El criterio del ticket se cumple. El criterio del proyecto, no

**Criterio del ticket** — «superar a `utility_matching` en al menos 10 puntos de especialización»:

| Medida | Diferencia | ¿Cumple? |
| --- | --- | --- |
| Precisión sobre mejor clara | **+10,0 puntos** (15,0 % → 25,0 %) | **SÍ, justo en el límite** |
| Puntuación media | +0,0595 | **SÍ** |

**Criterio del proyecto** — «una política sólo se despliega si bate a la mejor alternativa trivial»:

| Comparación | Resultado |
| --- | --- |
| Confianza (0,5521) vs constante (0,5918) | **NO** — pierde por 0,0397 |
| Confianza (0,5521) vs azar-2 (0,5696) | **NO** — pierde por 0,0175 |
| Margen del oráculo capturado | **−32 %** (negativo) |

## Decisión: **NO SE IMPLEMENTA**

La confianza gana al router actual por 10 puntos exactos de precisión —el mínimo que el ticket
exige— y **sigue perdiendo contra las dos alternativas triviales**. Implementarla sería cambiar un
router malo por otro menos malo que **continúa rindiendo por debajo de no enrutar**.

La regla que se aplica aquí no es la del ticket, es la del proyecto: **superar al peor candidato no
es superar.** El criterio se escribió comparando contra el router porque se asumía que el router era
la referencia; la medición del ticket 1 demostró que la referencia correcta es 0,5918, no 0,4926.

---

## Una hipótesis que se probó y se falsificó

**Hipótesis:** el defecto del router está en la reserva de `elige()`, que cae a **la célula más
barata** cuando ninguna supera el suelo de calidad. Con células de 135 M a 3 B, la más barata es la
menos capaz, así que el defecto estaría ahí y arreglarlo costaría una línea.

**Prueba:** fila «utilidad, reserva = mejor media» — la misma política, cambiando sólo la reserva por
la mejor célula por media.

**Resultado: 0,4926, idéntico hasta el cuarto decimal.** La reserva **no se ejecuta nunca**:
`repartir_con_politica` siempre devuelve `Some`, así que el fallback de `elige` es **código muerto**.
La hipótesis era razonable y es falsa. El defecto está en la selección, no en la reserva.

---

## Qué queda para v3.7.0

1. **El juez primero.** Con contención de palabras clave, una respuesta larga sube puntuación *y*
   confianza. Parte del AUC de 0,757 y del margen de +0,1240 puede ser verborrea. Ninguna política
   nueva se puede evaluar con honestidad sobre este juez.
2. **Después, la política.** El oráculo demuestra que hay +0,1240 disponibles; ninguna de las cuatro
   políticas probadas captura nada. La quinta debe medirse con el juez nuevo.
3. **`elige()` tiene código muerto** en su reserva. No es urgente, pero es deuda técnica con nombre.
