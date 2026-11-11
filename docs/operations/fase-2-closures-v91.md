# Fase 2 · cierre (ronda 91, T20–T32)

**P1 se cumple, P2 se falsa, y la corrección sube.** La fase que iba a decidir «cuánto escriben y
cuánto necesitan» ha encontrado que **el juez premia escribir aunque acertar empeore**, y que por eso
la nota baja cuando el sistema mejora.

## 1 · Los trece tickets

| # | qué se pidió | qué hay | estado |
| --- | --- | --- | --- |
| T20 | el presupuesto declarado (R124) | `docs/operations/presupuesto-generacion-v91.md` | cerrado |
| T21 | la longitud de la referencia | `examples/verbosidad-analisis-v91.json` | cerrado |
| T22 | la longitud por célula y categoría | ídem | cerrado |
| T23 | dónde está la cifra | ídem | cerrado |
| T24 | el coste por categoría | ídem | cerrado |
| T25 | la correlación nota/tokens | `examples/juez-verbosidad-v91.json` | cerrado |
| T26 | el formato corto, diseñado | `docs/operations/formato-corto-v91.md` §1 | cerrado |
| T27 | 140 generaciones con el formato corto | `examples/verbosidad-corto-v91.json` | cerrado |
| T28 | contraste de P1 | `docs/operations/formato-corto-v91.md` §2 | cerrado |
| T29 | la nota con el formato corto | `examples/verbosidad-v91.json` | cerrado |
| T30 | la tercera variante | `docs/operations/formato-corto-v91.md` §4 | cerrado |
| T31 | `examples/verbosidad-v91.json` con el neto | ídem | cerrado |
| T32 | consolidar la fase | este documento | cerrado |

## 2 · Las tres variantes, medidas

| variante | tokens | nota | **corrección** | razonamiento | cumplimiento |
| --- | ---: | ---: | ---: | ---: | ---: |
| larga | 47,26 | 0,4729 | 0,4000 | 0,5458 | 67 % |
| **corta** | **10,25** | **0,3760** | **0,4179** | 0,3341 | **98 %** |
| corta con razonamiento | 22,36 | 0,4237 | **0,4429** | 0,4045 | 92 % |

420 generaciones, mismas 140 tareas, misma semilla, `temperature = 0`, intercaladas (R3). **18 minutos**
medidos.

## 3 · Las dos predicciones

| | P1 | P2 |
| --- | --- | --- |
| decía | tokens ≤ 14 | nota ≥ 0,5065 |
| falsación | `> 16` | `< 0,48` |
| medido | **10,25** | **0,3760** |
| **veredicto** | **CUMPLE** | **FALSADA** |

**P1 se cumple con margen**: 10,25 contra 14, y frente a los **62,12** tokens del producto medidos en la
fase 1 la caída es del **83,5 %**.

**P2 se falsa**, y el motivo es el hallazgo de la ronda:

$$\text{corrección: } 0{,}4000 \to 0{,}4179 = \mathbf{+0{,}0179} \qquad \text{razonamiento: } 0{,}5458 \to 0{,}3341 = \mathbf{-0{,}2117}$$

**La respuesta corta acierta más y saca menos nota**, porque el juez cobra el peaje de no escribir pasos.

## 4 · El hallazgo: el juez premia escribir, no acertar

Medido sobre las 840 respuestas del volcado con el `TaskJudge` vigente (R138):

| magnitud | Pearson vs tokens | p | lectura |
| --- | ---: | ---: | --- |
| **nota** | +0,1082 | 0,0016 | sube |
| **corrección** | **−0,1305** | 0,0001 | **baja** |
| **razonamiento** | **+0,5118** | ~0 | **sube mucho** |

**El componente de razonamiento (peso 0,40) premia la longitud con una correlación de +0,51, y la
corrección (peso 0,40) la castiga con −0,13.** El signo de la nota lo decide el razonamiento.

**Es el sesgo que la ronda 86 creyó haber cerrado.** El ADR 0113 puso el razonamiento con peso 0,40
para no juzgar solo por acuerdo; lo que se mide hoy es que ese 0,40 premia estructura, y la estructura
se compra escribiendo.

**Y explica el pool de 2, que la ronda 90 midió sin explicar:** subía la nota +0,475 comprando
estructura mientras la corrección caía. El neto de −0,555 no era «calidad comprada con tokens»: era
**el sesgo del juez comprado con tokens**.

## 5 · El neto, con sus tres sumandos

| variante | latencia | tokens | nota | **neto** |
| --- | ---: | ---: | ---: | ---: |
| **corta** | +3,821 | +2,048 | −1,453 | **+4,415** |
| corta con razonamiento | +1,178 | +1,060 | −0,738 | **+1,501** |

**Positivo con los cuatro pesos probados** (0,10 → +4,900 · 0,15 → +4,415 · 0,20 → +3,931 · 0,25 →
+3,447). El signo no depende del peso elegido.

## 6 · Dos cosas que la fase deja dichas antes de la fase 3

### 6.1 · La nota sola no puede decidir el trade

Si la fase 3 decide con la nota, va a rechazar una mejora. **La decisión de T43 tiene que publicar los
tres componentes por separado**, y decir explícitamente cuál sube y cuál baja. Dejarlo escrito aquí,
antes de ver el resultado de la fase 3, es lo que impide que la decisión se adapte al número que salga.

### 6.2 · El óptimo no está en los extremos

$$\text{corrección: } 0{,}4429\ (\text{corta con razonamiento}) > 0{,}4179\ (\text{corta}) > 0{,}4000\ (\text{larga})$$

**La mejor corrección de las tres es la del medio.** La curva de T37 tiene que decidir **en la curva**
(R146), y este punto ya está medido: no es un candidato, es un dato.

## 7 · El presupuesto, declarado y ejecutado

| | declarado | ejecutado |
| --- | ---: | ---: |
| variante larga | 140 | **140** |
| variante corta | 140 | **140** |
| variante corta con razonamiento | 140 | **140** |
| calentamiento | 9 | **9** |
| **total** | **429** | **429** |

**Cero desviación.** Y el acumulado de la ronda queda en **773** generaciones (344 de la fase 1 + 429 de
la fase 2), de las cuales **429 son del banco de 140 tareas**.

## 8 · Lo que la fase NO hace

- **No adopta el formato corto.** Fase 3 (T43), con la curva completa y los tres componentes.
- **No mueve la capacidad.** 69,85 antes y después: el neto **se calcula**, no se cobra.
- **No afirma que la calidad baje.** Baja la nota y **sube la corrección**: no es lo mismo, y
  confundirlos sería el defecto que la ronda 80 pagó.
- **No mide la latencia del formato corto.** Es una estimación con la tasa de la fase 1; se mide en T35.

## 9 · Verificación

```bash
python scripts/estado-ronda.py                        # SIGUIENTE FASE: 3
.venv/Scripts/python.exe scripts/analiza-verbosidad-v91.py   # T21-T25
.venv/Scripts/python.exe scripts/juzga-verbosidad-v91.py     # T25 con el juez
.venv/Scripts/python.exe scripts/puntua-verbosidad-v91.py    # T29 y T31
python scripts/check-constancia.py                    # cerradas [0, 1, 2]
bash scripts/preflight.sh                             # verde
```
