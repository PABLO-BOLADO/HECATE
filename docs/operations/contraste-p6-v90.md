# Contraste de P6: la ronda no llega a R38, y el número lo dice (v90 · T61)

> **Artefacto de T61.** P6 es **la predicción que decide la ronda** y se escribió en el baseline antes
> de medir. Aquí se contrasta, y el resultado no es el que el enunciado esperaba.

## 1 · La predicción, literal

| | |
| --- | --- |
| **P6** | con A + B, la capacidad sube **≥ +1,50** |
| criterio de falsación | **< +0,50** → R38 no se cumple y el **ADR de techo estructural** se escribe |

## 2 · Lo medido

| | capacidad |
| --- | ---: |
| base de la ronda (`v4.3.7`, commit `be4845b`) | **68,92** |
| medida al cerrar la fase 5 | **69,85** |
| **Δ de la ronda** | **+0,93** |

## 3 · El veredicto, en las dos direcciones

| umbral | valor | ¿se alcanza? |
| --- | ---: | :---: |
| P6 pedía | ≥ +1,50 | **no**: faltan 0,57 |
| R38 exige | ≥ +2,00 | **no**: faltan 1,07 |
| criterio de falsación | < +0,50 | **no se cumple**: +0,93 está por encima |

**P6 se falsa**: la ronda no llega a +1,50. Pero **no cae por debajo de +0,50**, así que el criterio de
falsación literal **no se dispara**.

## 4 · Y aun así el ADR de techo estructural se escribe, porque R38 es la regla

El criterio de P6 dice «< +0,50 → se escribe el ADR». Leído al pie de la letra, con +0,93 no habría que
escribirlo. **Eso sería usar el criterio para no escribir lo que R38 ya obliga.**

R38 es inequívoca: **capacidad ≥ +2,00 o no hay minor**. La ronda no ha llegado. Por tanto:

- **no se emite `v4.4.0`**;
- **se escribe el ADR de techo estructural** (ADR 0181), que es lo que R46 pide cuando la rampa se
  agota;
- **R38 no se mueve**: sigue en +2,00.

El criterio de P6 se escribió para el caso de que la ronda se quedara **corta de forma catastrófica**.
Que se quede corta de forma moderada no lo desactiva: lo hace menos urgente, no menos obligatorio.

## 5 · De dónde salieron los +0,93 y de dónde no

| fase | lo que intentó | Δ aplicado | Δ medido y no aplicado |
| --- | --- | ---: | ---: |
| 1–3 | re-medir con los instrumentos correctos | **0,00** | −3,02 |
| 4 | el pool de 2 y la consulta adaptativa | **0,00** | — |
| 5 | recablear `cobertura_coste` con denominador que reproduce | **+0,92** | — |
| 6 | auditar fuentes, contrastar P6, publicar los ejes | **0,00** | — |
| | **base 68,92 → medida 69,85** | **+0,93** | |

Las columnas cuadran ahora porque están separadas. La primera versión de esta tabla sumaba el −3,02 a
la cifra como si se hubiera cobrado y daba −2,10, que no cuadra con la cifra publicada; la explicación
que se escribió entonces —que el punto de partida de la fórmula había cambiado al recablear
`tests_en_verde` y `supervivencia_al_fallo` en la fase 0— era falsa: la fase 0 solo añadió metadatos de
`Procedencia` y esos dos ítems valían 1,000 y 0,833 antes y después.

**La cifra que cuenta es +0,93, y viene entera de `cobertura_coste` (+0,9215).** Presentar −2,10 como
resultado de la ronda sería mezclar una atribución con una diferencia, que es lo que el §10 del prompt
prohíbe — y presentar −3,02 como una bajada ya pagada sería algo peor: cobrar una corrección que no se
ha hecho.

## 6 · Lo que la ronda sí consiguió, aunque no sea la cifra

| hallazgo | efecto |
| --- | --- |
| tres ítems se re-midieron con el instrumento correcto | bajada de 3,02, publicada (R11) |
| `cobertura_coste` recableado y con el denominador que **reproduce** | +0,92 |
| la curva del pool, medida a cuatro tamaños | `cobertura_coste` prefiere `k = 1`; documentado |
| el pool de 2 con ablación por peldaños | +10 resueltas y −25 239 tokens por el **tamaño**, no por la función |
| el ítem compuesto, diagnosticado | exige generaciones; declarado |
| `calidad_del_banco` midiendo con instrumento retirado | identificado, con su coste (−0,154) |

Ninguno de ellos es una cifra que suba. Todos son defectos que dejan de mentir, y eso es lo que la
ronda 87 empezó.

## 7 · Lo que la ronda **no** va a hacer

- **No baja R38 a +0,93.** Un umbral que se mueve para que la cifra lo alcance deja de ser un umbral.
- **No emite `v4.4.0`.** La emisión es `v4.3.8` si el backlog está gestionado (R28), y la decisión
  está en ADR 0182.
- **No declara `artefacto` el tejido.** R82 lo prohíbe: la superioridad es por construcción; lo que
  se mide es cuánto se manifiesta, y lo medido es 0,375 en capacidad con `p = 0,7266`.

## 8 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py       # 69.85
git show be4845b:examples/metrics.json                      # la base
```
