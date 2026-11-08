# Cierre de la fase 3 · el juez que distingue acuerdo de corrección

> **Reglas:** R84 · [ADR 0113](../adr/0113-multi-component-judge.md) · **Tickets:** T35 a T44 ·
> **Artefacto:** `examples/judge-v81.json`

## Lo que se entregó

| componente | módulo | peso | qué mide |
| --- | --- | --- | --- |
| corrección | `correccion.py` | **0,40** | coincidencia exacta, contención, keywords, y el coseno **declarado** como tal |
| razonamiento | `razonamiento.py` | **0,40** | estructura, resultado al final, consistencia numérica, castigo por muletilla |
| calibración | `calibracion.py` | **0,20** | `1 − ECE` por diez tramos |

**300 notas** con desglose por componente (50 tareas × 6 células). Sin el desglose no se puede auditar
cuál de los tres decidió, y ese es el criterio del ADR.

## El resultado de la comparación, que es el resultado de la fase

| | juez de una componente | juez de tres |
| --- | --- | --- |
| primero | `qwen2.5-3b` | **`llama-3.2-3b`** |
| segundo | `llama-3.2-3b` | `qwen2.5-3b` |

**El ranking cambia.** Eso significa que **el juez anterior era insensible a algo que importa**, y ese
«algo» es la diferencia entre acertar y acertar por la razón correcta: `llama-3.2-3b` razona mejor y
`qwen2.5-3b` acierta más por cobertura. Con una sola componente las dos cosas se promedian y el
desempate acaba siendo el tamaño del modelo.

**Y el cambio de ranking arrastra el pool**: con el juez nuevo, `qwen2.5-3b` conserva el nicho de
conocimiento y `llama-3.2-3b` se queda con matemáticas y código. **Dos `Specialist` donde el juez viejo
veía uno.**

## El ticket falsado

**T42 · calibrar los pesos sobre el resultado.** Se falsó con la razón escrita: los pesos **se declaran
antes de medir** en el ADR. Ajustarlos después de ver el ranking sería elegir el criterio después de ver
el resultado, que es la trampa del denominador aplicada al instrumento. Si una ronda futura quiere
probarlo, calibra sobre 25 tareas de entrenamiento y valida sobre 25 de reserva, y publica el antes y el
después.

## Lo que el juez sigue sin saber

Un verificador formal no existe para las siete categorías del banco. El componente de razonamiento mide
**estructura y consistencia**, no validez lógica. El de corrección, cuando la tarea no trae referencia
ni keywords, **cae al coseno y lo declara en el campo `via`**: una nota por coseno no vale lo mismo que
una por coincidencia exacta, y el artefacto lo dice en cada fila.
