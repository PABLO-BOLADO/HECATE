# El orden de las células cambia, y cambia la primera (T25)

- **Ronda**: 90 · **Fase**: 2 · **Reglas**: R96, R123, R136

## Las dos columnas, mismo denominador

**140 tareas, las 7 categorías.** Solo cambia el instrumento.

| puesto | con embeddings (retirado) | con 3 componentes (vigente) |
| ---: | --- | --- |
| 1 | `qwen2.5-3b` 0,5645 | **`llama-3.2-3b` 0,6180** ← cambia |
| 2 | `llama-3.2-3b` 0,4578 | **`qwen2.5-3b` 0,5265** ← cambia |
| 3 | `qwen2.5-coder-0.5b` 0,4109 | **`qwen2.5-0.5b` 0,4890** ← cambia |
| 4 | `qwen2.5-0.5b` 0,4015 | **`qwen2.5-coder-0.5b` 0,4638** ← cambia |
| 5 | `smollm2-360m` 0,3748 | `smollm2-360m` 0,4382 |
| 6 | `smollm2-135m` 0,2860 | `smollm2-135m` 0,3443 |

**Cuatro de seis puestos cambian.** Es el mismo patrón que la fase 1 encontró con las notas de
`pool-v81`, pero ahora medido sobre el denominador correcto.

## El criterio del T25, cumplido

> **Criterio**: si `llama-3.2-3b` cambia de puesto, la política activa elegida por el juez viejo
> **está mal elegida**.

`llama-3.2-3b` pasa de **2.º a 1.º**. El criterio se cumple.

**Y con más fuerza que un cambio de puesto:** la política activa (`constante_qwen2.5-3b`) **pierde en
6 de 7 categorías** contra `llama-3.2-3b`, y solo gana `razonamiento` por 0,0265. Detalle en
[`notas-v90.md`](notas-v90.md).

## Qué significa «mal elegida», con precisión

| lectura | ¿es lo que pasó? |
| --- | --- |
| el juez viejo era un fraude | **no**: el ADR 0034 lo midió como el mejor de cuatro en su momento |
| la célula elegida es mala | **no**: `qwen2.5-3b` es segunda del pool y la mejor en razonamiento |
| **la elección se hizo con una vara que ordena por parecido** | **sí** |

`qwen2.5-3b` gana con el juez de coseno porque **sus respuestas se parecen más a las referencias**.
No porque sean más correctas: su corrección (0,6106) es **menor** que la de `llama-3.2-3b` (0,6642), y
su razonamiento (0,3634) es el segundo peor del pool.

**El coseno premia parecido; la corrección premia acierto.** Cuando el banco tiene referencias cortas
(`«4»`, `«París»`), «parecerse» y «acertar» se separan mucho más de lo que parece.

## Lo que esta ronda NO hace con este dato

**No cambia la política activa.** Sería la tentación obvia: si `llama-3.2-3b` es mejor en 6 de 7
categorías, cambiar el sistema a esa célula y `calidad_del_banco` subiría de 0,5265 a 0,6180
(**+0,37 puntos**).

Y no se hace por tres razones, en orden de peso:

1. **Es un cambio de SISTEMA, no de instrumento.** R138 exige publicarlos por separado. Meterlo en el
   mismo movimiento que la corrección del juez haría imposible saber cuál de los dos movió la cifra.
2. **La célula que corre cambia latencia y tokens.** `llama-3.2-3b` gasta **41,3 tokens/tarea** frente
   a 20,2 de `qwen2.5-3b` (`policies-ab-v39.json`), y su `p50` es **4 910,7 ms** frente a 2 859,1.
   Adoptarla **empeora dos ítems** —`tokens_por_tarea` y `latencia_p50`, 0,09 de peso— y eso hay que
   medirlo, no suponerlo.
3. **La política de la ronda es la consulta adaptativa (fase 4), no la sustitución de la constante.**
   Consultar 2 células y elegir por tarea ataca la causa; cambiar una constante por otra mueve el
   problema.

**Se anota como la decisión que la fase 5 tiene delante**, con su cifra a favor (+0,37) y su cifra en
contra (dos ítems de eficiencia).
