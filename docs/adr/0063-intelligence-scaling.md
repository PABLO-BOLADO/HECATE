# ADR 0063 · La inteligencia se mide en cuatro componentes, y `N` son células, no placas

- **Fecha:** 2026-11-04
- **Estado:** Aceptado
- **Implementa:** Regla 40 (la inteligencia escala con N)
- **Relacionado:** [0042](0042-thesis-v39.md), [0059](0059-capacity-metric.md), [0061](0061-hardware-deferred.md)

## Contexto

La tesis del proyecto —«el organismo supera a su mejor célula»— **se falsó con una medición** (ADR 0042):
`utility_matching` perdía 6,4 % pagando un 32 % más de tokens, y `ODAR` elegía la misma célula en las
140 tareas. El margen disponible era **+0,0509** y estaba fuera del alcance de cualquier señal anterior
a la respuesta.

Eso dejó al proyecto sin una afirmación central que medir. Esta ronda la sustituye por otra, que es
**más débil y por eso comprobable**:

> **La inteligencia del sistema crece al añadirle células.**

No dice que el organismo gane a su mejor célula en la misma tarea. Dice que un sistema con más modelos
disponibles resuelve **más cosas en conjunto** que uno con menos. Es una afirmación distinta, nunca
medida aquí, y no la contradice el ADR 0042: se puede perder en 140 tareas y aun así cubrir más
categorías con tres modelos que con uno.

## Corrección 1 · `N` cuenta células, no placas

El enunciado dice «escala con N nodos». En este rig **no se puede medir con nodos físicos**: dos placas
está diferido por el ADR 0061. Lo que sí se puede medir es `N` = **número de células (modelos) a las que
el organismo puede enrutar**, todas en un nodo.

Se declara explícitamente porque cambia lo que la afirmación significa:

| lectura | qué probaría | ¿medible hoy? |
| --- | --- | --- |
| `N` = placas físicas | el reparto de cómputo entre máquinas añade inteligencia | **no**: hardware diferido |
| `N` = células | tener más modelos entre los que elegir añade inteligencia | **sí**, con los 6 GGUF en disco |

El documento publicará siempre `N = células`, y nunca se llamará «escalado de nodos» a lo que es
escalado de células. Confundirlos sería vender hardware sin comprarlo.

**Consecuencia declarada:** esta formulación no prueba que HECATE escale con más máquinas. Prueba que
escala con más modelos. Lo primero sigue sin medir y así se dirá mientras el ADR 0061 esté vigente.

## Decisión · Cuatro componentes, pesos fijados ANTES de medir

```text
I(N) = 0,40 · Acierto  +  0,20 · Calibración  +  0,20 · Cobertura  +  0,20 · Robustez
```

| componente | peso | cómo se mide | por qué ese peso |
| --- | ---: | --- | --- |
| **Acierto** | 0,40 | nota media del banco contra referencia | es lo que el usuario nota |
| **Calibración** | 0,20 | `1 − ECE` (expected calibration error, 10 bins) | un sistema que dice «seguro» y falla no sirve aunque acierte |
| **Cobertura** | 0,20 | fracción de las 8 categorías con nota ≥ umbral | **aquí es donde `N` debería notarse más** |
| **Robustez** | 0,20 | acierto en el quintil más difícil del banco | mide lo que el acierto medio esconde |

### Por qué la cobertura pesa lo que pesa

Es el componente donde añadir células tiene efecto **mecánico y verificable**. Medido en el prompt 50:
la **unión** de las 6 células resuelve **78 tareas** frente a **61** de la mejor célula sola — **+17**
(+12,1 %). Con `utility_matching`, el tejido resolvía 78 y el enrutado solo aprovechaba 54.

Es decir: **la capacidad de cubrir ya existe y el enrutado no la usa.** Si `I(2) > I(1)`, la explicación
más probable no será que el router se ha vuelto listo, sino que por fin aprovecha la unión. Este ADR lo
dice por adelantado para que nadie lo presente como un hallazgo.

### El riesgo que este ADR tiene que cerrar: ganar por la ponderación

Con cuatro componentes y pesos elegidos por quien mide, es fácil que `I(N)` suba porque el peso está
donde la mejora ocurrió. El ADR 0059 ya se comió ese defecto una vez (una cifra que solo se podía mover
en la dirección que interesaba).

Tres cierres:

1. **Los pesos se fijan aquí, y no se tocan después de ver los resultados.** Cambiarlos exigiría un ADR
   nuevo que explique por qué.
2. **Se publican siempre los cuatro componentes por separado**, no solo `I`. Si `I(2) > I(1)` pero el
   acierto bajó, se ve en la tabla el mismo día.
3. **Control negativo obligatorio:** `I` calculado con las mismas respuestas y las **células barajadas**
   entre tareas no debe superar a `I` real. Si lo supera, el instrumento mide ruido. (El mismo truco que
   se usó para falsar el juez de longitud.)

## Criterio de aceptación

Con IC95 por bootstrap (5 repeticiones, 2 000 remuestreos):

```text
I(2) > I(1) + 0,05      y      I(3) > I(2) + 0,03
```

y los intervalos de confianza **no se solapan**. Un `I(2)` mayor que `I(1)` con intervalos solapados no
es escalado: es una diferencia que el instrumento no distingue.

### Advertencia aritmética sobre el umbral de 0,05

El margen oráculo medido en el banco de 140 tareas es **+0,0509** en **acierto puro**. Como el acierto
pesa 0,40, su contribución máxima a `I` es:

```text
0,0509 × 0,40 = 0,0204
```

**Con solo el acierto, el umbral de 0,05 es inalcanzable incluso con un oráculo.** Para pasar de 0,05
tienen que moverse además calibración, cobertura o robustez. El umbral no está mal puesto: está puesto
para que el escalado tenga que ser **multidimensional**. Pero hay que saber que un router perfecto por
acierto, solo, **no** lo consigue.

## Alternativas consideradas y descartadas

| alternativa | por qué no |
| --- | --- |
| **Reintentar la tesis original (organismo > mejor célula)** | Ya falsada con medición (ADR 0042). R14 prohíbe re-medir lo falsado sin condición nueva. La condición nueva es la de aquí: 500 tareas y 4 componentes, no 140 y uno |
| **Usar solo el acierto** | Es el tribunal que ya falló, y no es lo que el usuario percibe como «más inteligente» |
| **Medir `I` con 140 tareas** | El quintil más difícil de 140 son 28 tareas: el IC95 sería más ancho que el efecto buscado |
| **Ponderar por coste (tokens)** | Convierte `I` en una métrica de eficiencia, que ya existe como `tokens_por_tarea` en la capacidad. Duplicarla aquí escondería el efecto |
| **Llamar «nodos» a las células** | Sería vender hardware diferido como si estuviera medido. Se llama células |

## Verificación

1. `scripts/measure-intelligence-scaling.py` produce `examples/intelligence-scaling.json` con
   `I`, los cuatro componentes, el IC95 y las 5 configuraciones.
2. `verify.sh` paso 29 falla si falta el JSON, le falta un componente o le falta el IC.
3. `compute-capacity.py` lee ese JSON para la dimensión `inteligencia`.
4. El control negativo de células barajadas está implementado y probado.

## Consecuencias

- La dimensión `inteligencia` empieza en **0** en la métrica (el JSON no existe), lo que **hace bajar
  la capacidad publicada** en T5. Se publica la bajada.
- Si `I(3) ≤ I(2)`, **`v4.2.0` no se emite**: queda `v4.1.0`, y se publica la cifra. Una tesis que no
  escala se declara, no se maquilla.
- El banco crece de 140 a 500 tareas. Eso invalida la comparación con las notas históricas de 140: las
  nuevas cifras se publican con el banco nuevo y **no se comparan** con las viejas.
