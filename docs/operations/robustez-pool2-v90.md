# La robustez del pool de 2: qué cuesta que caiga una célula (v90 · T47)

> **Artefacto de T47.** Un pool de dos células es más frágil que uno de seis por construcción: si
> cae una, el pool pierde la mitad. Este documento mide **cuánto** cuesta cada caída en vez de
> suponerlo, y comprueba que hay reservas suficientes.
>
> Cero generaciones nuevas (R124): el fallo se **simula** sobre el volcado, quitando la célula caída
> y metiendo la siguiente del orden. R10: lo simulado se declara como simulado.

## 1 · El pool sano

| | |
| --- | --- |
| activas | `llama-3.2-3b` + `qwen2.5-3b` |
| resueltas | **63** / 140 |
| tokens | **8 615** |

## 2 · Qué pasa si cae una

| cae | entra | resueltas | Δ | tokens | Δ tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| `llama-3.2-3b` | `qwen2.5-0.5b` | 58 | **−5** | 7 273 | −1 342 |
| `qwen2.5-3b` | `qwen2.5-0.5b` | 50 | **−13** | 10 230 | **+1 615** |
| **las dos** | las dos siguientes | 39 | **−24** | — | — |

## 3 · Las dos caídas no cuestan lo mismo, y el orden no lo predecía

`llama-3.2-3b` acierta **59** tareas sola; `qwen2.5-3b` acierta **58**. Por aciertos en solitario son
casi indistinguibles. Sin embargo:

- perder `llama-3.2-3b` cuesta **5** tareas y **ahorra** 1 342 tokens;
- perder `qwen2.5-3b` cuesta **13** tareas y **gasta** 1 615 tokens más.

**Los aciertos en solitario no predicen la contribución al pool.** `qwen2.5-3b` es más crítico porque
**corrige** a la otra en tareas donde `llama` se equivoca: entra en la verificación cruzada como el
contradictor que descarta la respuesta mala. Perderla no solo quita una respuesta, quita el
**contraste**.

Es el mismo hallazgo que el marginal de T40 por otra vía, y refuerza la decisión de conservar seis
células con roles `Reserve` (T46): las reservas no están para acertar, están para **contradecir**.

## 4 · Lo que el pool tolera, y lo que no

| escenario | resueltas | % del sano |
| --- | ---: | ---: |
| sano | 63 | 100 % |
| una caída (la cara: `llama`) | 58 | 92,1 % |
| una caída (la crítica: `qwen2.5-3b`) | 50 | 79,4 % |
| las dos activas | 39 | 61,9 % |
| **una sola célula, la mejor** | 59 | 93,7 % |

La última fila es la que hay que mirar: **el pool de dos, con su célula crítica caída (50), rinde
peor que una sola célula sin pool (59)**. Un pool de dos sin redundancia es *peor* que no tener pool
cuando falla la célula que contrasta.

De ahí que la política de T46 sea **activas dos, reservas cuatro** y no «activas dos y ya».

## 5 · La política de reserva

| rol | células | cuándo entran |
| --- | --- | --- |
| `activa` | `llama-3.2-3b`, `qwen2.5-3b` | siempre |
| `reserva_primera` | `qwen2.5-0.5b` | cuando cae una activa |
| `reserva_de_contraste` | `qwen2.5-coder-0.5b` | cuando caen las dos, para conservar el contraste |
| `reserva_de_contraste` | `smollm2-360m` | ídem |
| `retirada` | `smollm2-135m` | no entra: arrastra en las dos columnas y aporta el 31 % del gasto |

`smollm2-135m` se queda en el inventario pero **no entra como reserva**. No se borra del sistema (R82
prohíbe retirar por la vía rápida); se documenta que su rol es `retirada` y por qué.

## 6 · Lo que este documento no prueba

- **No prueba que el fallo real se comporte así.** Se simula quitando la célula del volcado; un fallo
  real puede devolver basura en vez de nada, y eso no está medido. Se declara simulado (R10).
- **No mide la latencia del failover**, que es un cambio de configuración en caliente y no se ha
  ejercitado contra `llama-server`.
- **No mide** qué pasa si caen tres: con dos reservas de contraste el pool queda en una célula, y una
  célula no compone (R95).

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py   # T39, T41, T44, T48
```

El reparto por caídas de este documento sale de `examples/pool-v90.json` → `robustez`.
