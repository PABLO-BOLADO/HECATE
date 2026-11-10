# ADR 0183 · El instrumento mide la configuración que el producto ejecuta (R142)

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R142 (nueva), R138, R126, R11
- **Relacionado:** [0097](0097-latency-resolution-ceiling.md) (la resolución de la latencia),
  [0174](0174-no-retired-instrument.md), [0181](0181-techo-estructural.md)

## Contexto

La ronda 90 cargó `latencia_p50` con **91,72 tokens por tarea**, medidos con `max_tokens = 96`, cuando
el producto emite **20,21** (`docs/operations/unidad-de-tokens-v90.md:45`). El cociente es **4,538×**.

Lo que hace este defecto distinto de un error de cálculo es que **el instrumento lo dijo**.
`scripts/measure-latencia-v90.py:160-161` escribe, en el propio artefacto:

> *«`v3.6.0` produjo 23,7 tokens por tarea; aquí `max_tokens = 96` y el modelo llena el tope en las
> tareas abiertas, así que sin esta columna se compararía cuatro veces más trabajo con una.»*

El script **publica la advertencia y la columna que la desmiente**, y el ítem las ignoró. Es la cuarta
instancia de la familia del ADR 0149: un dato que se publica y no gobierna.

## La decisión

> **Toda medición de latencia que alimente un ítem declara dos recuentos de tokens y su cociente. Si el
> cociente sale de la banda `[0,9 · 1,1]`, la medición no puede alimentar el ítem.**

### Las cuatro condiciones

1. **Dos recuentos, siempre.** El artefacto declara `tokens_por_tarea_medidos` **y**
   `tokens_por_tarea_del_producto`, y el cociente entre ellos. No vale uno solo.
2. **La configuración de la medición es la del producto**: mismo `max_tokens`, misma plantilla de chat,
   misma política de entrega. Si se mide otra cosa, se declara y **no se carga**.
3. **El `p50` se publica junto a su descomposición** (`tokens × ms_por_token` más el término fijo, con
   las dos cifras separadas), para que el producto de la aritmética sea visible sin recalcularlo.
4. **Si el cociente es mayor que 2, la medición se escribe `no_comparable`** y el ítem **conserva su
   valor anterior**. Empeorar por medir otro trabajo no es empeorar.

### Por qué una banda y no un umbral

Un umbral («que no pase de 2») admite 1,99, que sigue siendo el doble de trabajo. La banda `[0,9 · 1,1]`
exige que la medición y el producto hagan **el mismo trabajo** dentro del 20 %, que es el margen que la
ronda 90 midió entre corridas idénticas (`rango_pct: 4,75` en `examples/latencia-v90.json`, con
`delta_minima_ms: 461,8`). Un instrumento cuya configuración difiere un 20 % ya está en el orden del
ruido del propio instrumento.

## Lo que este ADR **no** hace

- **No invalida las mediciones anteriores.** `latencia-v90.json` sigue siendo cierto: midió lo que
  midió. Lo que se prohíbe es **cargarlo** en el ítem.
- **No mueve `latencia_p50`.** El valor 0,1472 se queda hasta que la fase 1 mida el producto; el
  reemplazo lo escribe la medición, no este ADR.
- **No afirma que 20,21 sea el número correcto del producto.** Es el que el artefacto declara para
  `qwen2.5-3b`, y la fase 1 comprueba que la política activa sigue siendo esa.

## Consecuencias

- **`examples/latencia-v91.json`** lleva los dos recuentos y el cociente como campos de primera clase.
- **`check-rules.py --solo-instrumento-del-producto`** (paso 121) falla si el cociente sale de banda, y
  se prueba **a la inversa** con un cociente de 1,35 (R1).
- **La ronda 91 no puede publicar un `latencia_p50` nuevo sin este paso en verde.** Si la medición del
  producto sale `no_comparable`, el ítem no se mueve y se dice.

## Verificación

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/latencia-v91.json'));print(d['tokens_por_tarea_medidos'], d['tokens_por_tarea_del_producto'], d['cociente'])"
.venv/Scripts/python.exe scripts/check-rules.py --solo-instrumento-del-producto
```
