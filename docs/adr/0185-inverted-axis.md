# ADR 0185 · Un eje que premia acertar menos está invertido, y sale de la fórmula (R144)

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R144 (nueva), R121, R126, R123
- **Relacionado:** [0118](0118-capacity-4-axes.md) (los cuatro ejes),
  [0122](0122-negative-control-v82.md) (los controles), [0181](0181-techo-estructural.md)

## Contexto

`cobertura_coste` se recableó en la ronda 90 y su curva, medida en el mismo banco y la misma ronda, es
**estrictamente decreciente en `k`** mientras las resueltas **suben**:

| `k` | resueltas | tokens | estado |
| ---: | ---: | ---: | ---: |
| 1 | 37 | 3 214 | **0,860460** |
| 2 | 43 | 4 787 | **0,671403** ← el publicado |
| 3 | 43 | 7 461 | **0,430772** |
| 6 | 45 | 19 301 | **0,174266** |

**La métrica sube al consultar menos.** Y de esa curva salieron **+0,92 de los +0,93** de la ronda 90:
`(0,671403 − 0,441031) × 0,04 × 100 = +0,9215`.

### El agravante: el punto de operación se eligió en la misma ronda

Publicar `k = 2` en vez de `k = 1` **bajó** el valor: con `k = 1` habría sido 0,860460, y el aporte
habría sido **+1,6777**, un 76 % más. Que el punto de operación se eligiera donde el número saliera
razonable es exactamente el defecto del ADR 0066 con otro traje: **el denominador elegido después de
ver el numerador**.

No hace falta suponer mala fe para que el defecto sea real: basta con que **la elección y la medida
hayan ocurrido en el mismo acto**, porque entonces nada la puede auditar.

## La decisión

> **Todo eje publica la curva completa en la variable que declara gobernar. Si `estado(k)` baja
> mientras `resueltas(k)` sube, el eje se marca `invertido` y no entra en la fórmula.**

### Las cuatro condiciones

1. **La curva entera, con `k` de 1 al tamaño del pool**: `k | resueltas | coste | estado`. Un solo punto
   no es una curva y no permite la comprobación.
2. **`invertido` lo escribe el script de medición**, no un humano. Es un campo del artefacto, como
   `entra_en_la_formula`, y el gate lee el campo.
3. **Un eje `invertido` no entra en la fórmula** y R121 se aplica igual: **el peso no se redistribuye**.
   Quitarlo baja la cifra, que es lo correcto cuando lo que se quita está mal medido.
4. **La corrección no puede ser cambiar el denominador después de ver el numerador.** Si se cambia, se
   declara en el ADR **antes** de medir y **se publican las dos curvas**. Y puede volver: el eje vuelve
   en la ronda que demuestre la monotonía correcta, escribiendo el flag desde el script.

### Por qué la regla es de monotonía y no de fórmula

Se podría intentar arreglar `cobertura_coste` con una fórmula mejor. Eso sería diseñar el instrumento
**sabiendo qué resultado tiene que dar**, que es el defecto que el repositorio ha documentado tres
veces. La regla de monotonía, en cambio, se comprueba con **cualquier** fórmula: es una propiedad de la
curva observada, no del cociente elegido. Un eje que empeora al acertar más está mal por definición,
con independencia de cómo se calcule.

## Lo que este ADR **no** hace

- **No elige la fórmula nueva.** Eso es T48, con su ADR y con las dos curvas delante.
- **No retira el eje hoy.** Lo marca: la fase 4 mide la curva completa (T45), confirma la inversión
  (T46) y decide con la cifra (T48).
- **No copia la tabla del prompt.** El baseline (§4) encontró que **dos de sus celdas no coinciden con
  el artefacto**: `k = 2` es 0,671403 y no 0,5789; `k = 3` es 0,430772 y no 0,5000. La conclusión no
  cambia; los números se toman del artefacto.

## Consecuencias

- **`examples/curva-eje-v91.json`** con la curva por `k` y el campo `invertido`.
- **`check-rules.py --solo-eje-no-invertido`** (paso 123): falla si un eje con `invertido: true` tiene
  `entra_en_la_formula: true`. Se prueba a la inversa con un artefacto que marca las dos cosas.
- **La capacidad puede bajar** al aplicar esto, y se publica la bajada (R11). Si baja 0,92, la ronda
  empieza en **68,93** y no en 69,85. Eso es el precio de que la cifra signifique algo.

## Verificación

```bash
.venv/Scripts/python.exe /c/tmp/h3-curva.py
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/curva-eje-v91.json'));print(d['invertido'], d['entra_en_la_formula'])"
.venv/Scripts/python.exe scripts/check-rules.py --solo-eje-no-invertido
```
