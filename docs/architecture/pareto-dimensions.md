# Las cinco dimensiones de la frontera de Pareto

> Ronda 75, ticket **T17**. Regla **R52** del [ADR 0071](../adr/0071-thesis-interstice-sum.md).
> Medición: [`pareto-frontier-v75.md`](../benchmarks/pareto-frontier-v75.md).

## 1 · Por qué cinco y no tres

El [ADR 0042](../adr/0042-thesis-v39.md) falsó la tesis con **tres** condiciones simultáneas: nota
mayor, tokens no mayores, latencia no mayor. Con tres ejes se quedaban fuera la **disponibilidad** y
la **redundancia**, que son justo lo que un tejido compra al repartir el trabajo entre varias
células. Sin ellas, «multipotencial» y «especializado» empatan siempre, y el
[ADR 0073](../adr/0073-specialized-vs-multipotential.md) no se podría resolver.

**Más dimensiones hacen la frontera más grande, no más pequeña.** Por eso la frontera no publica un
ganador: publica una posición.

## 2 · Las cinco, con su sentido, su fuente y su umbral

| # | dimensión | sentido | fuente | umbral |
| ---: | --- | --- | --- | --- |
| 1 | `nota` | **más es mejor** | `EmbeddingJudge` · `sentence-transformers/all-MiniLM-L6-v2` sobre las 840 respuestas de `examples/emergence-raw-v2.json` | 0,70 para contar una tarea como resuelta |
| 2 | `latencia_p50_ms` | **menos es mejor** | `examples/model-quality.json`, la latencia que **enruta** (una sola fuente, T12) | ninguna: se compara, no se aprueba |
| 3 | `tokens` | **menos es mejor** | los `tokens` por respuesta del propio volcado | ninguno: ídem |
| 4 | `cobertura` | **más es mejor** | tareas con `nota ≥ 0,70` servidas por la configuración, sobre 140 | máximo teórico 140 |
| 5 | `redundancia` | **más es mejor** | media por tarea de cuántas células de la red de la configuración resuelven esa tarea | máximo teórico 6 (el pool) |

**Ninguna se estima.** Las cinco salen de ficheros medidos, y el artefacto declara para cada una de
dónde viene en los campos `fuente_*` de
[`examples/pareto-frontier-v75.json`](../../examples/pareto-frontier-v75.json).

## 3 · La definición de «en la frontera», sin ambigüedad

Un punto `p` está **en la frontera** si no existe otro punto `q` tal que:

- `q` sea **al menos tan bueno como `p` en las cinco**, y
- `q` sea **estrictamente mejor que `p` en al menos una**.

El sentido de cada dimensión no se adivina por el nombre: lo declara la tabla `DIMENSIONES_PARETO`
del instrumento, con un booleano por eje. Un `tokens` que se maximizara por error daría una frontera
plausible y completamente falsa, y el código no lo detectaría.

**Estar en la frontera no es ganar.** Significa que no se puede mejorar en un eje sin empeorar otro.
Un punto con cobertura **cero** puede estar en la frontera —y de hecho el organismo lo está— y eso no
lo convierte en una configuración desplegable.

## 4 · Las dos lecturas obligatorias

| lectura | qué incluye | para qué sirve |
| --- | --- | --- |
| **con oráculo** | las 9 configuraciones, incluida la que elige la mejor célula **tarea a tarea mirando la respuesta** | cota superior; dice cuánto margen queda |
| **sin oráculo** | las 8 desplegables | la que dice algo del producto |

El oráculo no es una configuración de despliegue: nadie sabe de antemano qué célula contesta mejor una
tarea concreta. Publicar sólo la primera sería publicar una frontera que ningún despliegue alcanza;
publicar sólo la segunda escondería cuánto margen queda. Se publican las dos, con su cuenta al lado
—**5 de 9 · 5 de 8**— y la columna `desplegable` a `—` en la fila del oráculo.

## 5 · Lo que la frontera **no** decide

- **No decide la tesis.** Eso lo hace el IC95 del delta por tarea
  ([`thesis-v75.md`](../benchmarks/thesis-v75.md)): −0,1605, [−0,1993, −0,1251].
- **No decide qué desplegar** entre dos puntos que están los dos en la frontera. Eso es una decisión
  de política —cuánto se paga por cuánto se compra— y va escrita en
  [`specialized-or-multipotential.md`](specialized-or-multipotential.md).
- **No es una propiedad del organismo.** Es una propiedad del **pool**. Añadir un modelo que gane en
  las cinco dimensiones a la vez saca media tabla de la frontera sin que nada se haya roto.

## 6 · Cómo se recalcula

```bash
python scripts/measure-pareto-v75.py     # ~3 min, escribe los dos artefactos
```

El instrumento escribe `examples/pareto-frontier-v75.json` y
`examples/specialized-vs-multipotential-v75.json`, y de ahí salen todas las tablas de los informes.
**Ninguna tabla de este repositorio se escribe a mano:** si una cifra de un `.md` no aparece en su
`.json`, es que alguien la copió.
