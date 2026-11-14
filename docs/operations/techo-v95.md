# El techo, recalculado · ronda 95

> **`superado_por: docs/operations/techo-v96.md`** (R123, ADR 0154). Este documento es fechado y no
> se reescribe: se lee para saber qué decía la ronda 95, no para saber el techo de hoy. La ronda 96
> **no movió la capacidad** (69,27 → 69,27), así que el techo tampoco: **30,73**, Δ **+0,00**.

> Tickets T69 y T75 del prompt 95 (**R147**: el techo se recalcula cada ronda que mueve un margen;
> **R148**: el hardware se decide con la cifra de esta ronda; **R123**: lo superado se marca y deja
> de leerse). **0 generaciones**: todo sale del JSON de la fórmula.

## 1 · La cifra, y la primera vez que el techo baja

| qué | valor |
| --- | ---: |
| **capacidad vigente** | **69,27** |
| techo (complemento: `100 − capacidad`) | **30,73** |
| margen bruto (suma de `margen` de los 25 ítems) | **30,7335** |
| **margen que no se puede cobrar** | **10,3333** |
| **margen alcanzable** | **20,4002** |

**El margen bruto y el techo coinciden por construcción** (30,7335 ≈ 30,73): la suma de los márgenes
por peso es exactamente lo que falta para 100. Comprobado en el artefacto con
`coincide_por_construccion: true`, no supuesto.

### Lo que no se puede cobrar, y por qué

| ítem | margen | motivo |
| --- | ---: | --- |
| `cobertura_coste` | **4,0000** | **invertida** (R144): `entra_en_la_formula: false`, su curva premia acertar menos |
| `nodos_fisicos` | **3,3333** | **hardware** (R41/R10): no hay segunda máquina |
| `coherencia` | **3,0000** | **retirada** (R121): `entra_en_la_formula: false`, el peso **no se redistribuye** |
| | **10,3333** | los tres juntos |

**30,7335 − 10,3333 = 20,4002** alcanzable. La resta está ejecutada, no estimada.

## 2 · El techo baja, y es la primera vez en cuatro rondas

**El techo es `100 − capacidad`.** No es una magnitud propia: es el complemento.

| ronda | capacidad | techo | qué pasó |
| --- | ---: | ---: | --- |
| 91 | 63,46 | 36,54 | dos fuentes retiradas se cobraron (−6,39) |
| 92 | 68,23 | 31,77 | la instrucción se cableó (+4,77) |
| 93 | 69,07 | 30,93 | la unidad del `throughput` (+0,84) |
| 94 | 68,52 | **31,48** | dos instrumentos dejaron de mentir (−0,46) |
| **95** | **69,27** | **30,73** | **una medición se completó (+0,75)** |

$$\text{techo}_{95} = 100 - 69{,}27 = 30{,}73 \qquad \Delta = 30{,}73 - 31{,}39 = \mathbf{-0{,}66}$$

**Baja 0,66 puntos frente al 31,39 que publicó `techo-v94.md`**, y esa bajada **no es deuda**: es la
primera vez en cuatro rondas que el techo baja, y baja porque la capacidad subió.

**Y sube por la razón más incómoda de todas:** no se cableó nada nuevo. El eje de capacidad se midió
sobre las **140** tareas del banco sellado en vez de sobre 8, y el reparto pasó de 3-5 (parecía que
el tejido perdía) a **11-11** (empata). Los dos sellos son los mismos; lo que cambió es cuánto del
banco se leyó ([ADR 0213](../adr/0213-el-eje-se-cobra-con-el-banco-entero.md)).

**Lo que la bajada del techo NO significa:** no significa que queden 0,66 puntos menos de trabajo.
Significa que el trabajo pendiente se mide contra una cifra que ahora describe el banco entero.
**El techo verdadero de la ronda 94 era 31,48**, no 31,39: 0,09 de la bajada son la corrección de
un desfase, no progreso.

## 3 · La reconciliación con `techo-v94.md` (T69)

`check-constancia.py` sobre la ronda 94 da verde, pero el documento **publicó una cifra que ya no era
la canónica** cuando se cerró la ronda:

| qué | valor |
| --- | ---: |
| capacidad que publicó `techo-v94.md` | **68,61** |
| capacidad canónica de la ronda 94 al cerrar | **68,52** |
| **desfase** | **0,09** |
| techo que publicó | **31,39** |
| **techo verdadero de la ronda 94** | **31,48** |

**Por qué pasó, y no es un fallo de cálculo:** `techo-v94.md` se escribió en la **fase 7** de la
ronda 94. La **fase 8** de esa misma ronda retiró `tareas_compuestas_resueltas` al descubrir que su
instrumento (`acierta()`) no medía lo que decía, y la capacidad bajó 0,09. El techo se calculó antes
del último cambio de la ronda.

**El documento no se reescribe** (es fechado). Se marca `superado_por: docs/operations/techo-v95.md`
y **deja de leerse**, con el desfase declarado en su cabecera. Es el patrón de R123 y del
[ADR 0154](../adr/0154-one-concept-one-number.md).

## 4 · Lo que falta, y para qué

| objetivo | falta |
| --- | ---: |
| base de R38 (68,92) | **0,00** — superada desde la fase 6 |
| objetivo de un minor (70,92) | **1,65** |

**La base de R38 está cubierta.** El objetivo de un minor **no**: faltan 1,65 puntos.

## 5 · Los dos ítems nombrados del minor (T70, T71) — y el hallazgo

La ronda 94 nombró dos ítems del minor. Al abrirlos en esta ronda, **los dos tienen la fuente
retirada**:

| ítem | peso | estado | margen | `fuente_retirada` | ¿puede el solo? |
| --- | ---: | ---: | ---: | :---: | :---: |
| `tokens_por_tarea` | 0,03 | 0,3803 | **1,8590** | **sí** (ADR 0097) | **no** |
| `calidad_del_banco` | 0,04 | 0,5082 | **1,9672** | **sí** (R84/R96) | **no** |
| | | **suma** | **3,8262** | | |

**Los dos suman 3,8262 y lo que falta es 1,65, así que la aritmética dice que llegarían.** Y la
aritmética no basta: `fuente_retirada: true` significa que **el margen existe en la fórmula pero no
en el instrumento**. El juez que los mide está retirado (mide coseno, que es acuerdo y no corrección)
y el artefacto de tokens dice «NO repetida» — otro pool, otra política y otro juez.

> **Nombrar un ítem para el minor sin comprobar que su fuente sigue viva es la deuda del traspaso.**
> La ronda 94 los nombró mirando el margen; el margen se calcula con el peso y el estado, y el
> estado sale de un artefacto cuya fuente ya estaba retirada entonces.

**Lo que sí puede solo, y no está bloqueado por hardware:**

| ítem | margen | estado hoy | estado que necesitaría para +1,65 |
| --- | ---: | ---: | ---: |
| `capacidad_solo_tejido` | **3,0000** | 0,5000 | **0,7750** |
| `tareas_compuestas_resueltas` | **3,9836** | 0,0041 | **0,4166** |

El segundo es el que la ronda 94 nombró como «la palanca del minor» y **no está bloqueado por
hardware** (R10 no aplica). Su condición **sí** exige una rampa ejecutada, y por eso T76 la declara
`propuesta_con_ADR` en vez de escribirla con el margen (R162).

## 6 · El hueco de la calibración (T72)

| qué | valor |
| --- | ---: |
| `calibracion` · peso | 0,04 |
| estado | 0,6701 |
| margen | 1,3196 |
| **cota del hueco en la fórmula** | **0,2** |
| **cota del hueco en puntos** | **0,8** |

El componente `calibracion` del juez llega `None`, y su 20 % se reparte 0,5/0,5 entre `correccion` y
`razonamiento`. **La nota efectiva es `(c + r) / 2`, no la del juez.**

$$\text{cota} = 0{,}2 \times 0{,}04 \times 100 = \mathbf{0{,}8} \text{ puntos}$$

**Es una cota y no un número, y la diferencia importa:** la cota es el máximo que puede mover el
término ausente (si su valor medido fuera 1,0 y el repartido 0,0). **Sin medirla no se sabe el
signo del error.** Cerrarlo exige una rampa, no un cableado, y por eso queda
`propuesta_con_ADR` con su comando literal (R124).

## 7 · Las palancas (T75, R150/R151)

| id | qué | estado | puntos |
| --- | --- | --- | ---: |
| **V95-1** | el formato F3 sobre las 140 | medida y no cableada | **−0,219340** |
| **V95-2** | el eje de capacidad con el banco entero | **cableada** | **+0,75** |
| **V95-3** | las 20 etiquetas humanas de `creatividad` | medida y no cableada | — |
| **V95-4** | el hueco de la calibración | medida y no cableada | — |

**V95-1 no se cablea porque su neto es negativo** (R164). **V95-3 no se puede cablear porque la
etiqueta la pone una persona** (R125): la hoja está sellada (`sha256 a1ff3099…`) y el ingestor
rechaza las 20 filas sin `persona`. **V95-4 no es un cableado: es una medición que falta.**

### Lo que no es una palanca

| idea | puntos | por qué no |
| --- | ---: | --- |
| cobrar el mínimo de las dos mediciones del eje | −0,75 | el ADR 0211 §4 decidió cobrar el nivel; el borrador se conserva en el ADR 0213 §2 |
| adoptar el 0,2000 de versatilidad de la ronda 89 | +0,40 | sube al cambiar de banco, y un número que sube al cambiar de banco no es un número que sube |

## 8 · El comando

```bash
python scripts/palancas-v95.py             # techo-v95.json, palancas-v95.json, minor-v95.json
python scripts/compute-capacity.py --json  # el margen por ítem que alimenta todo esto
```
