# Por qué el reparto elige peor que el azar: auditoría de tres hipótesis

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/audit/routing-failure-analysis.md`


> Ticket 1 del prompt 51. Instrumento: `crates/core/hecate-node/tests/routing_audit.rs`. Datos:
> `examples/emergence-raw-v2.json` (840 respuestas reales, 140 tareas × 6 células) y
> `examples/expert-profiles-v3.json` (los cuatro valores de perfil por célula que **consume** el
> reparto). **Este documento no corrige nada: sólo diagnostica.**

## El hecho que hay que explicar

`docs/benchmarks/specialization.md` mide que la política de utilidad acierta la mejor célula de cada
tarea en **15,0 %** de los casos con mejor clara, cuando:

- el azar acertaría **16,7 %** (1 de 6),
- usar siempre la misma célula acierta **37,5 %**.

La política es **peor que no decidir**. Eso admite tres explicaciones y llevan a correcciones
opuestas: si el problema es el juez, corregir el router es tirar el trabajo.

## Las tres hipótesis, con números

| Hipótesis | Qué se midió | Resultado |
| --- | --- | --- |
| **A · perfiles ruidosos** | correlación perfil-real y acierto de orden | **corr 0,387** · acierto **37,5 %** · **5 pruebas por dimensión** |
| **B · requisitos mal predichos** | ¿`Requisitos::estimar` detecta la dimensión real? | cobertura **65,0 %** · exactitud **58,6 %** |
| **C · juez con varianza alta** | ¿hay mejor célula que elegir? | **89,3 %** de tareas con mejor clara (Δ ≥ 0,1) |

### A · El perfil tiene poca información, y está medido con cinco pruebas

Correlación entre el valor de perfil de una célula y su nota real en las tareas de esa dimensión:

| dimensión | tareas | correlación perfil-real | acierta el orden | azar |
| --- | --- | --- | --- | --- |
| razonamiento | 80 | **0,448** | 45,5 % | 16,7 % |
| código | 20 | **0,051** | 33,3 % | 16,7 % |
| depuración | 20 | 0,360 | 22,2 % | 16,7 % |
| uso_herramientas | 20 | 0,533 | 33,3 % | 16,7 % |
| **media** | 140 | **0,387** | **37,5 %** | 16,7 % |

La correlación de código es **0,051**: el perfil de código no dice nada sobre quién programa mejor.
Y el motivo está en cómo se mide: **cada dimensión del perfil se midió con 5 pruebas**
(`tareas_por_dimension: 5` en el fichero de perfiles). Con cinco observaciones, el error estándar de
una media ronda **0,22** — dos células que midan 0,40 y 0,58 son **indistinguibles**.

### B · El vocabulario de las palabras clave no es el del banco

Esta es la parte que no admite discusión. Cobertura por dimensión, contra la categoría real que el
banco ya etiqueta a mano:

| dimensión | tareas | la detecta | exacta (sólo esa) | dimensiones exigidas |
| --- | --- | --- | --- | --- |
| razonamiento | 80 | **100,0 %** | 100,0 % | 1,00 |
| código | 20 | **10,0 %** | 10,0 % | 1,00 |
| depuración | 20 | **45,0 %** | 0,0 % | 1,45 |
| uso_herramientas | 20 | **0,0 %** | 0,0 % | 1,00 |

**`uso_herramientas` se detecta el 0 % de las veces. `código`, el 10 %.** El agregado del 65 % de
cobertura es un espejismo estadístico: 80 de las 140 tareas son de razonamiento, y razonamiento se
detecta siempre. Descontándolo, la cobertura es **11 de 60 (18,3 %)**.

La causa es literal: la lista de palabras clave y los enunciados del banco no comparten vocabulario.

```text
c01: «Escribe un bucle for en Python del 0 al 9»
     claves de código: codigo, código, funcion, función, script, programa
     -> ninguna aparece. La tarea no se reconoce como de código.

h01: «Cuanto es 17 por 23 mas 8? Usa la calculadora.»
     claves de herramientas: json, formato, herramienta, schema, exacto, devuelve solo
     -> ninguna aparece. Cae en el valor por omisión: razonamiento 0,30.
```

«Python», «Rust», «bucle», «calculadora», «constante», «define» — las palabras que de verdad
identifican estas tareas — no están en ninguna lista.

### C · El juez sí distingue, y no es la causa

| | valor |
| --- | --- |
| Δ entre la mejor y la peor célula de una tarea | media **0,619**, mediana 0,500 |
| ruido del juez (1 / nº de palabras clave) | media **0,598** |
| tareas donde el Δ no supera el ruido | 61,4 % |
| **tareas con mejor clara (Δ ≥ 0,1)** | **89,3 %** |

Hay ruido, y es real: en el 61,4 % de las tareas la diferencia entre la mejor y la peor célula es del
orden de una palabra clave. Pero **el 89,3 % de las tareas tiene una mejor célula con margen
suficiente**, y sobre las 40 que la métrica 4 considera «con mejor clara» hay algo que elegir y se
elige mal. **Hipótesis C descartada como causa dominante.**

## El dato que decide qué se puede arreglar: el techo

Antes de proponer una corrección se midió **cuánto se ganaría** con requisitos perfectos. Se le da a
la política la dimensión **real** de la tarea (la etiqueta del banco), saltándose por completo la
hipótesis B:

| escenario | aciertos |
| --- | --- |
| política actual | 6 de 40 → **15,0 %** |
| **con requisitos ORÁCULO** | 15 de 40 → **37,5 %** |
| eligiendo por `perfil[dimensión real]` | 15 de 40 → **37,5 %** |
| *línea base: siempre la misma célula* | 15 de 40 → **37,5 %** |

Y no es el coste: con peso de calidad 0,7, 0,9 y 1,0 el resultado es **37,5 % en los tres casos**.

**Con requisitos perfectos, la especialización sube de 15 % a 37,5 % y ahí se queda.** Es decir:

> Arreglar B lleva la política de *peor que el azar* a *exactamente igual que no decidir*. Para
> pasar del 37,5 % hace falta información que un perfil de cuatro constantes por célula no puede
> dar, por mucha precisión que se le ponga a los requisitos.

## Conclusión, con el número

**Hay dos causas, no una, y son de naturaleza distinta:**

1. **B es un defecto real y corregible.** El vocabulario de `Requisitos::estimar` no coincide con el
   del banco: `uso_herramientas` al 0 %, `código` al 10 %. **Corregirlo duplica la especialización
   (15 % → 37,5 %) y termina con la anomalía de rendir por debajo del azar.** Es un arreglo de
   vocabulario, no de arquitectura.
2. **A es el techo duro.** Cuatro constantes por célula, medidas con **5 pruebas cada una**, no
   pueden pasar del 37,5 %. Alcanzar el 70 % que el ticket pide exige **calidad estimada por tarea**,
   no por célula. Eso **no es una pieza de routing**: es un órgano de medición distinto, y se
   reporta como tal en el ADR 0028 en vez de construirlo de tapadillo.

**C no es la causa.** El juez tiene ruido pero distingue en el 89,3 % de las tareas, así que cambiar
el juez no arreglaría nada y no se propone.

## Qué se corrige en el ticket 2, y qué no

Se corrige **B**: el clasificador de requisitos. Es lo que el ticket llama la rama B y es la única
de las tres que ataca un defecto real dentro del alcance («no se añade una séptima pieza de routing:
se repara lo que ya existe»).

**No se promete el 70 %.** La medición de arriba dice que no se puede llegar con lo que hay, y
prometerlo sería escribir una conclusión que los datos contradicen. El objetivo realista y verificable
de este prompt es **15 % → 37,5 %**, más el cambio de rol de la célula débil, que ataca la otra
métrica fallida por un camino distinto.

## Reproducir

```bash
cargo test -p hecate_node --test routing_audit -- --nocapture
```
