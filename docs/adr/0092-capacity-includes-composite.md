# ADR 0092 · El banco compuesto entra en la capacidad, con peso 0,04

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R67

## 1 · El defecto, con nombre y línea

Hasta la ronda 77, el ítem `tareas_resueltas` de `scripts/compute-capacity.py` leía:

```python
"tareas_resueltas": (
    metrica["resueltas_mejor_celda"] / metrica["total"],
    "examples/emergence-rescored.json -> metricas['0.7'].resueltas_mejor_celda / total",
)
```

`emergence-rescored.json` es el **banco de 140 tareas de una sola célula**. Ningún ítem de la
fórmula leía el banco compuesto. Consecuencia medida: **todo el trabajo científico de la ronda 77
—48 tickets, 61 tareas compuestas, dos bancos, un paper— valía `0,00` puntos de capacidad, por
construcción.**

Eso no es un incentivo malo; es un incentivo invertido. La fórmula premiaba medir lo que ya se sabía
medir y no premiaba construir el instrumento que mide lo que el producto dice ser.

## 2 · La decisión: dónde entra y de dónde sale el peso

**El ítem nuevo `tareas_compuestas_resueltas` pesa 0,04 y se toma de `tareas_resueltas`, que pasa de
0,06 a 0,02.** La dimensión `Cobertura` sigue valiendo 0,12. La suma de `PESOS` sigue siendo 1,00.

| ítem | antes | después |
| --- | ---: | ---: |
| `calidad_del_banco` | 0,06 | 0,06 |
| `tareas_resueltas` | 0,06 | **0,02** |
| `tareas_compuestas_resueltas` | — | **0,04** |
| **`Cobertura`** | **0,12** | **0,12** |

**Por qué de `tareas_resueltas` y de ningún otro sitio.** Los dos ítems miden la misma cosa
—«cuántas tareas se resuelven»— sobre bancos distintos. Mover peso entre dos medidas de lo mismo no
cambia el peso de ninguna otra dimensión y no favorece a ningún ítem que esté alto.

**Las dos alternativas que se descartaron, y por qué:**

- **Reescalar los 22 ítems por `1 − 0,04`.** Mantiene las proporciones, pero baja todos los ítems un
  4 % y con ello la capacidad ~3 puntos **sin que nada haya empeorado**. Un cambio de escala
  disfrazado de medición es exactamente lo que R11 prohíbe.
- **Quitarle 0,04 a un ítem que vale 1,000** (`tests_en_verde`, `cero_huerfanos`). Baja la cifra
  igual y además crea el incentivo perverso de deshacer el cambio para recuperarla.

## 3 · El valor del ítem, y la regla que lo pondera

`n_tejido / total` del primer banco, multiplicado por la fracción de bancos que confirman:

| pieza | valor en esta ronda |
| --- | --- |
| `7 / 61` | 0,1148 |
| bancos que confirman (`p < 0,05`) | **1 de 2** |
| **valor del ítem** | **0,0574** |

El denominador de la ponderación es **siempre 2**, aunque solo exista un banco. Un efecto medido en
un solo banco **no es un efecto reproducido** (ADR 0091, condición 2).

## 4 · El efecto, medido y publicado antes de implementarlo

El baseline `docs/operations/prompt78-baseline.md` §4.2 calculó a mano, **antes** de tocar el código,
que el reparto daría **−0,00886** y dejaría la capacidad en ≈ **74,63 %**. Implementado, el script
imprime:

```
Cobertura   tareas_resueltas               0.02   0.279   0.0056
Cobertura   tareas_compuestas_resueltas    0.04   0.057   0.0023
CAPACIDAD                                           1.00    0.7463
```

**`74,63 %`. Delta de definición: −0,89 puntos.**

**R67 baja la capacidad, y eso es correcto.** La cifra baja porque la ciencia de la ronda 77 —un
efecto que no se reproduce en un banco independiente— vale menos que los 39 de 140 del banco viejo,
que sí se reproduce en todos los bancos. Si el reparto nuevo hubiera subido la cifra, habría que
sospechar del reparto.

**Consecuencia sobre R38:** el objetivo de la ronda es `≥ 77,52 %` medido con la fórmula nueva, que
arranca en 74,63 %. La ronda tiene que subir **+2,89** puntos, de los cuales **+0,89 son de
definición**. Se publica aquí para que no parezca después una excusa.

## 5 · Lo que este ADR prohíbe

- **Prohibido tocar el 0,04 mientras el banco compuesto no confirme en los dos bancos.** Subirlo
  para compensar la bajada sería renegociar el instrumento por el resultado (R11).
- **Prohibido leer el banco compuesto de un fichero que la ronda no haya medido.** Si falta, se usa
  el último medido y la fuente publicada **nombra el fichero leído**.
- **Prohibido publicar `T` sin las dos condiciones de R68.** Una sola da `p = 0,0078` y la otra
  `p = 0,50`; publicar la primera se llama quedarse con la mitad que gusta.

## Verificación

`python scripts/check-rules.py --solo-capacidad-compuesta`, paso 54 de `verify.sh`.
