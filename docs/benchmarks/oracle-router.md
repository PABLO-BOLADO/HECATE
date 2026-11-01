# Router oráculo: el techo absoluto del banco

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - el **margen de +0,1240** sobre la constante. El margen real es **+0,0509**, porque la constante correcta es `qwen2.5-3b` y no `llama-3.2-3b`; ver `docs/benchmarks/policy-confidence-intervals-v2.md`.
>
> `docs/benchmarks/oracle-router.md`


> **Este documento responde a una pregunta que ningún release había respondido:** si el router
> supiera qué célula contesta mejor cada tarea, ¿cuánto ganaría? Hasta ahora sólo se había medido el
> techo con **requisitos oráculo** —saber qué pide la tarea— que daba 37,5 %, igual que la célula
> constante. Eso dejaba abierta la duda de si el techo era del banco o de la política.
>
> Medido con `cargo test -p hecate_node --test four_metrics metrica_7 -- --nocapture`.
> Oráculo = elegir por tarea la célula con mayor puntuación. Información perfecta sobre la respuesta.

---

## El número

| Política | Puntuación media (140 tareas) | Diferencia con la constante |
| --- | --- | --- |
| Siempre `llama-3.2-3b` | 0,5918 | — |
| Router actual (utilidad) | 0,4926 | −0,0992 |
| **Oráculo (mejor célula por tarea)** | **0,7158** | **+0,1240** |

## Conclusión obligatoria

**El oráculo SÍ supera a la mejor célula constante, por +0,1240 de puntuación media. El techo NO es
estructural del banco.**

La regla del ticket 3 era: si el margen supera 0,05, hay margen real y el router es el problema. El
margen es **0,1240**, más del doble del umbral. Por tanto:

- **Hay 38 tareas de 140 donde alguna célula bate a `llama-3.2-3b`.**
- **El router actual captura −80 % de ese margen**, es decir, lo destruye.
- La conclusión «el techo del 37,5 % es del banco» **es falsa**, y este documento la retira antes de
  que llegue a un ADR.

---

## Una trampa que este documento evita

Si el oráculo se midiera con la vara de la métrica 4 —precisión sobre tareas con mejor célula
**clara** (Δ ≥ 0,1)— saldría **40/40 = 100 %**, porque el oráculo por definición elige la mejor. Ese
100 % **no se puede comparar con el 37,5 %** y publicarlo al lado sería un error de categoría: son
dos instrumentos distintos midiendo dos cosas distintas.

Por eso la cifra principal aquí es la **puntuación media sobre las 140 tareas**, y la precisión se
imprime marcada como tautológica. La comparación válida es:

| Instrumento | Cifra constante | Cifra oráculo | Lectura |
| --- | --- | --- | --- |
| Precisión sobre mejor clara (métrica 4) | 37,5 % | 100 % (**tautológico**) | no comparable |
| Puntuación media sobre 140 (métrica 7) | 0,5918 | **0,7158** | **margen +0,1240 real** |

---

## Reparto de las elecciones del oráculo

| Célula | Tareas en que es la mejor |
| --- | --- |
| `qwen2.5-0.5b` | 72 |
| `qwen2.5-3b` | 26 |
| `qwen2.5-coder-0.5b` | 20 |
| `llama-3.2-3b` | 15 |
| `smollm2-360m` | 6 |
| `smollm2-135m` | 1 |

**Este reparto no se debe leer como «la célula pequeña es la mejor».** En 96 de las 140 tareas el
máximo está **empatado** entre varias células, y el orden de `sort_by` es estable, así que en los
empates gana la primera del fichero —`qwen2.5-0.5b`. La puntuación media del oráculo **no se ve
afectada** por los empates (las células empatadas puntúan igual), pero el reparto de elecciones sí, y
por eso se advierte aquí en lugar de dejar que alguien lo cite como descubrimiento.

---

## Qué implica, y qué no

**Sí implica:**

1. La política es el cuello de botella, no el banco. Hay margen medido de +0,1240 que un router
   podría capturar.
2. `arXiv:2610.31428` explica por qué el clasificador actual lo destruye: un predictor sólo bate al
   baseline si añade capacidad significativa frente al candidato, y ~600 palabras no la añaden.
3. El candidato natural para capturarlo es la **confianza** (`confidence-auc.md`: AUC intra-tarea
   0,757), pero ver `confidence-router.md`: al simularla, **no captura el margen**.

**No implica:**

- Que exista una política sencilla que llegue al 0,7158. El oráculo usa información que en producción
  no se tiene: la respuesta correcta.
- Que el margen sea alcanzable con el **juez actual**. Buena parte del +0,1240 puede ser el juez
  premiando respuestas largas, no respuestas correctas. Es la limitación que más pesa y la que v3.7.0
  debe atacar primero.

## Estado

| Ticket 7 (aceptar el techo si el oráculo lo confirma) | **NO APLICA** |
| --- | --- |
| Condición | `score_medio_oráculo ≤ score_medio_constante + 0,05` |
| Realidad | 0,7158 > 0,5918 + 0,05 = 0,6418 |
| Consecuencia | El ADR 0029 debe registrar que el techo **no** es del banco, y la condición de reapertura no es «añadir banco», es **mejorar el juez y la política** |
