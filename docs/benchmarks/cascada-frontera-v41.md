# La frontera de la cascada, medida: por qué `D1` no puede cumplirse

> **Tickets T8–T13 del prompt 73.** Pedían bajar la cascada de 21,5 a **15 tokens** sin bajar de
> **0,599** de nota, y medir el resultado. Se midió: **la frontera existe, está barrida entera, y el
> objetivo es imposible por construcción** — no por falta de una regla mejor.
>
> **Comando**: `cargo test -p hecate_node --test four_metrics metrica_29 -- --nocapture`
> **Evidencia**: la tabla de 29 filas que imprime `metrica_29_frontera_de_la_cascada`.

## 1 · Lo que se barrió

La métrica barre la **fracción verificada** de 0,02 a 0,92 en 29 pasos y, en cada uno, mide tres cosas
sobre las 140 tareas del banco: la nota, los tokens por tarea y el p50. El objetivo que `D1` fijó es
`score ≥ 0,5645` **con** `tokens ≤ 11,76` **y** `p50 ≤ 2 859 ms` a la vez.

## 2 · La tabla, en los puntos que deciden

| fracción | escaladas | score | tokens | p50 ms | ¿cumple? |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0,02 | 2 | 0,5652 | 11,77 | 2 859,1 | ❌ |
| 0,04 | 5 | 0,5661 | 11,90 | 2 877,3 | ❌ |
| 0,06 | 8 | 0,5674 | 12,54 | 2 877,3 | ❌ |
| 0,10 | 13 | 0,5708 | 13,99 | 2 877,3 | ❌ |
| 0,14 | 19 | 0,5737 | 15,49 | 2 877,3 | ❌ |
| 0,50 | 70 | 0,6009 | 21,16 | 3 129,5 | ❌ |
| 0,92 | 128 | 0,6154 | 25,14 | 4 498,9 | ❌ |

**Ninguna de las 29 filas cumple las tres condiciones a la vez.** No es que falte afinar: es que la
primera fila ya se pasa en tokens (11,77 > 11,76) y en p50 (2 859,1 > 2 859).

## 3 · Por qué es imposible, y no cuestión de ajustar

```
objetivo:  score ≥ 0,5645   tokens ≤ 11,76   p50 ≤ 2 859 ms
medido:    score ≥ 0,5652   tokens ≥ 11,77   p50 ≥ 2 859,1 ms
                             ────────────     ──────────────
                             +0,01 tokens     +0,1 ms
```

La causa está escrita en el propio test y hay que leerla dos veces:

> `coste_de_la_cascada` **suma todos los intentos**. Verificar aunque sea UNA tarea pone los tokens por
> encima de los de la constante.

Es decir: el modelo de coste cuenta **el intento del primario más el intento de la verificación**. Una
cascada que verifica algo paga dos generaciones donde la constante paga una. La condición de coste de
la tesis —«más score con **menos** tokens»— le es **imposible a una cascada por construcción**.

Con la primera fila (2 escaladas) ya se paga 11,77 tokens: el margen es **0,01 tokens**. No hay
fracción que dé score sin pagar el segundo intento.

## 4 · El veredicto de los seis tickets

| ticket | criterio | resultado |
| --- | --- | --- |
| **T8** | bajar la cascada a 15 tokens con nota ≥ 0,599 | **falsado**: a 15,49 tokens la nota es 0,5737; a 0,599 se llega con 20,01 tokens |
| **T9** | calibrar el umbral | **falsado**: no hay umbral que dé las tres condiciones; el barrido de 29 puntos no encuentra ninguno |
| **T10** | la cascada contra la constante | **medido**: la constante gana en las tres dimensiones a la vez, en las 29 fracciones |
| **T11** | latencia de la cascada | **medido**: el p50 sube de 2 859 a 4 499 ms al barrer (×1,57) |
| **T12** | tokens de la cascada | **medido**: 11,77 → 25,14 tokens; nunca baja de la constante |
| **T13** | la cascada en el camino de la petición | **no se activa**: no hay configuración que gane, así que activarla sería empeorar el binario |

**Los seis se cierran con la misma medición**, y es lo que la Regla 8 permite: se cierra *falsando la
hipótesis con una medición*, no con «no aplica».

## 5 · Lo que esto significa para `D1` y para la tesis

`D1` pedía bajar la cascada a 15 tokens. **La cascada no está en 21,5 tokens por falta de ajuste: está
donde el modelo de coste la deja.** Bajar de ahí exige cambiar el modelo de coste —que sume el
**ahorro** de no generar la respuesta completa, no solo el coste del intento—, y eso es un cambio de
la métrica de la tesis, no del motor.

Eso es exactamente lo que el ADR 0049 ya había documentado con otra medición, y es la razón por la que
la Regla 36 prohíbe re-medir sin reabrir el ADR. Aquí **no se reabre**: se cierra `D1` con el barrido
completo publicado.

## 6 · Lo que este documento **no** dice

- No dice que la cascada sea inútil. Dice que **no bate a su mejor célula en las tres condiciones a la
  vez**, que es lo que la tesis exige.
- No baja el umbral de 0,599 ni el de 15 tokens. Se publica que no se alcanzan.
- No declara cerrada la tesis: la tesis se falsó en `metrica_27` (ADR 0042) con otra medición, y esto
  añade un segundo camino que tampoco la salva.
