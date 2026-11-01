# El fallback: qué captura y qué no

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - el **margen de +0,1240** sobre la constante. El margen real es **+0,0509**, porque la constante correcta es `qwen2.5-3b` y no `llama-3.2-3b`; ver `docs/benchmarks/policy-confidence-intervals-v2.md`.
>
> `docs/benchmarks/fallback-final.md`


> **Este documento cierra los tickets 2 a 6 del prompt 54.** El resultado es el que menos gusta y el
> que más información da: **`%_margen_capturado = 0,0 %`**. Ninguna política implementable bate a la
> célula constante fuera de muestra.
>
> Medido con `cargo test -p hecate_node --test four_metrics metrica_1{1,2,3,5,6,7} -- --nocapture`.
> Fuente: `examples/emergence-raw-v2.json`, 840 respuestas, 140 tareas × 6 células. Ningún modelo se
> vuelve a llamar.

---

## 1 · La política que no puede restar (ticket 2)

`PoliticaDeRepartoConFallback` en `crates/core/mesh-router/src/fallback_policy.rs`.

Empieza en la mejor célula y **sólo** se aparta si una tabla de desvíos tiene evidencia medida. Con la
tabla vacía:

| Comprobación | Resultado |
| --- | --- |
| Suma de puntuaciones de la política | **idéntica** a la de la constante (`assert_eq!`, no tolerancia) |
| Desvíos ejecutados | **0** |
| Valor | 0,5918 = 0,5918 |

No es una aspiración: es un test. Si alguien introduce un desempate o un redondeo que desvíe una sola
tarea, falla.

La probabilidad de que un desvío gane se calcula con una identidad exacta que evita integrar una Beta:
`P(Beta(a,b) > 0,5) = P(Binomial(a+b−1, 0,5) ≤ a−1)`. Comprobada contra los casos de libro
(`Beta(1,1) → 0,5`; `Beta(3,1) → 0,875`).

## 2 · Validación cruzada de la tabla binaria (ticket 3)

7 folds estratificados por categoría real. Tabla construida **sin** el fold evaluado.

| Modo | score_cv | Desvíos |
| --- | --- | --- |
| Binario (enfrentamientos discordantes, Beta > 0,90) | 0,5918 | **0** |
| Clopper–Pearson (cota inferior > 0,5) | 0,5918 | **0** |
| Delta medio con IC bootstrap | 0,5918 | **0** |
| Constante | 0,5918 | — |

**Cero desvíos en los tres modos.** Las cifras idénticas **no significan empate**: significan que la
política no se movió ni una vez.

## 3 · Por qué cero: el diagnóstico

| Dimensión dominante | Tareas | Mejor alternativa (delta **en muestra**) |
| --- | --- | --- |
| razonamiento | 80 (57,1 %) | `qwen2.5-3b` **−0,1058** |
| código | 19 (13,6 %) | `qwen2.5-3b` **+0,0228** |
| depuración | 20 (14,3 %) | `qwen2.5-coder-0.5b` **+0,0417** |
| uso de herramientas | 21 (15,0 %) | `qwen2.5-3b` **−0,0579** |

Los deltas positivos existen pero son de **dos a cuatro centésimas** sobre 19–20 tareas: su intervalo
cubre el cero con cualquier garantía razonable. **No hay señal a nivel de dimensión.**

Y el margen del oráculo no está ahí: **se concentra en 38 de 140 tareas con un margen medio de
0,4569** en esas tareas. No es «el defecto falla en depuración», es «el defecto falla en tareas
concretas que no se distinguen por categoría».

## 4 · El disparador por confianza (ticket 5)

`PoliticaDeRepartoConFallback` responde siempre con el defecto salvo cuando su confianza baja de `τ`,
elegido por validación cruzada.

| Política | score |
| --- | --- |
| Constante | 0,5918 |
| Cascada por confianza (CV) | **0,5918** |
| Oráculo | 0,7158 |

Los siete folds eligieron `τ = 0,479`, el umbral que **no desvía nunca**: desviar empeoraba en
entrenamiento. Comparar confianzas crudas **entre modelos distintos no es válido** (cada uno tiene su
calibración), así que escalar a la «más confiada» no es escalar a la mejor.

### La confianza separa, pero poco

| Grupo | n | Confianza media | p25 – p75 |
| --- | --- | --- | --- |
| Donde alguna célula gana | 38 | **0,7589** | 0,697 – 0,866 |
| Donde la constante ya es la mejor | 102 | **0,8234** | 0,751 – 0,912 |

La dirección es la correcta (el defecto está menos seguro cuando hay margen) pero **los rangos
intercuartílicos se solapan casi por completo**, así que ningún umbral los separa.

### La cota superior: curva de lift

Desviar en las `k` tareas menos confiadas y elegir **el oráculo de cada tarea** es un techo que
ninguna política real puede superar:

| k | % tareas | score | % del margen |
| --- | --- | --- | --- |
| 7 | 5 % | 0,6006 | 7,1 % |
| 28 | 20 % | 0,6221 | 24,5 % |
| **56** | **40 %** | **0,6509** | **47,7 %** |
| 84 | 60 % | 0,6623 | 56,9 % |
| 140 | 100 % | 0,7158 | 100 % |

**Con presupuesto del 40 % de desvíos, el máximo teórico es 47,7 % del margen — y eso eligiendo la
respuesta correcta.** La confianza ordena algo (7,1 % del margen con el 5 % de desvíos frente al 5 %
que daría el azar), pero la ordenación aporta poco más que el azar, y el techo se alcanza sólo con
información que en producción no existe.

## 5 · La síntesis (ticket 6)

Usar cada pieza para lo que sirve: **la confianza decide cuándo** (ordena), **la tabla por dimensión
decide a quién** (tiene evidencia medida).

| Política | score |
| --- | --- |
| Constante | **0,5918** |
| **Síntesis (validación cruzada)** | **0,5843** |
| Oráculo | 0,7158 |

Desvió en **22 de 140 tareas (15,7 %)** y **empeoró** 0,0075.

## Conclusión

| Medida | Valor |
| --- | --- |
| `score_medio_constante` | **0,5918** |
| `score_medio_fallback` | **0,5843** (la mejor política que se movió) |
| `%_margen_capturado` | **0,0 %** (la política desplegada es la constante: no moverse captura 0, moverse captura menos) |
| Cota superior con alternativa oráculo y 40 % de desvíos | 47,7 % |

**El margen de +0,1240 es real y no es capturable con estas seis células, este juez y estas señales.**
El límite práctico no está en la política, está en que el juez de contención de palabras clave premia
respuestas largas, y una respuesta larga tiene más palabras clave *y* más confianza: la señal mide
verborrea y la calidad se mide con la misma vara. Cambiar el juez es el primer trabajo de la v3.7.1, y
es la condición de reapertura que el ADR 0031 registra.
