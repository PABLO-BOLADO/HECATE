# ADR 0189 · `cobertura_coste` sale de la fórmula: la curva está invertida (V90-3)

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 91 (fase 4)
- **Reglas:** R144, R121, R123, R11, R138
- **Relacionado:** [0185](0185-inverted-axis.md) (la regla), [0149](0149-formula-respects-control.md)
  (el control que no gobierna), [0118](0118-capacity-4-axes.md) (los cuatro ejes)

## Contexto

El ADR 0185 escribió la regla y **no retiró el eje**: mandó medir la curva completa (T45), confirmar
la inversión (T46) y decidir con la cifra delante (T48). Esto es esa decisión.

## La curva completa, medida

`examples/curva-eje-v91.json`, generada por `scripts/measure-curva-eje-v91.py` sobre el banco ciego
ya respondido (`ciego-1-v82.json`) y el pool ya puntuado (`pool-v81.json`). **Cero generaciones**: la
curva se recorre eligiendo cuántas respuestas se componen.

| `k` | resueltas | coste (tokens) | tejido | estado |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 37 | 3 214 | 11,5121 | **0,860460** |
| 2 | 43 | 4 787 | 8,9827 | **0,671403** ← el punto publicado |
| 3 | 43 | 7 461 | 5,7633 | 0,430772 |
| 4 | 43 | 9 787 | 4,3936 | 0,328395 |
| 5 | 43 | 13 024 | 3,3016 | 0,246775 |
| 6 | 45 | 19 301 | 2,3315 | **0,174266** |

Estrictamente decreciente en `k` mientras las resueltas suben de 37 a 45. El script escribe
`invertido: true` y `entra_en_la_formula: false` (§«Que decide» del propio script).

## El detalle que casi deja el eje dentro

El pool **declara 7 celdas** y solo **6 tienen respuesta**. La primera versión del script recorría
`k = 1..7` y la fila `k = 7` repetía exactamente la de `k = 6` —mismos 45 aciertos, mismos 19 301
tokens—. Con eso la monotonía **estricta** fallaba y el eje salía `invertido: false`, es decir
**se quedaba en la fórmula**.

No es un detalle de implementación: es la misma clase de defecto que el ADR 0185 persigue, esta vez
en el medidor. La curva se corta donde el coste deja de crecer, y el artefacto publica
`tamano_declarado_del_pool: 7`, `tamano_efectivo: 6` y el motivo. Un `k` que no añade ni una celda no
es un punto de la curva: es el mismo punto pedido otra vez.

## La decisión

> **`cobertura_coste` no entra en la fórmula.** Su estado medido (0,671403) se conserva publicado, su
> Item sigue visible con estado 0 y el motivo al lado, y **el peso no se redistribuye** (R121).

`examples/eje-cobertura-v91.json` es el artefacto que lo declara; `eje-cobertura-v90.json` queda
marcado `superado_por` (R123) porque sigue siendo la fuente de las cifras de la `v4.3.7` y `v4.3.8`.
`ARTEFACTOS_DE_EJE` apunta al nuevo.

## El precio, publicado (R11)

| | capacidad |
| --- | ---: |
| publicada en la ronda 90 | **69,85** |
| `cobertura_coste` retirado | **−2,6856** |
| después | **67,16** |

De los +0,93 que la ronda 90 se apuntó con este eje, **+0,9215 salieron de este cociente**. Al
retirarlo se va el aporte entero (2,6856), no solo el delta de aquella ronda: el eje llevaba pesando
desde que se recableó.

## Lo que este ADR **no** hace

- **No elige una fórmula mejor.** Elegir el cociente sabiendo qué resultado tiene que dar es el
  defecto que el repositorio ha documentado tres veces.
- **No retira el eje para siempre.** Vuelve en la ronda que demuestre monotonía correcta, con el flag
  escrito por el script.
- **No redistribuye el peso.** Repartirlo subiría la cifra por haber quitado un sumando.

## Verificación

```bash
.venv/Scripts/python.exe scripts/measure-curva-eje-v91.py
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/curva-eje-v91.json'));print(d['invertido'], d['entra_en_la_formula'])"
.venv/Scripts/python.exe scripts/check-rules.py --solo-eje-no-invertido
```
