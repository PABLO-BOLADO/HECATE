# Fase 8 · techo, hardware y la decisión · cierre de T77–T80

**Ronda 95 · 4 tickets · 0 generaciones.**

La fase recalcula el techo con la cifra de esta ronda, pone los tres números del hardware juntos y
decide. **El dato nuevo de esta ronda es que, por primera vez, una palanca de software supera en
margen a la de hardware.**

## 1 · T77 · El techo, recalculado (R147)

**No se duplica: está publicado en [`techo-v95.md`](techo-v95.md)** y aquí solo se cita con su fuente
(R123: un concepto, una cifra).

| qué | valor | fuente |
| --- | ---: | --- |
| capacidad | **69,27** | `compute-capacity.py` |
| techo | **30,73** | `examples/techo-v95.json` |
| margen bruto | **30,7335** | idem (`coincide_por_construccion: true`) |
| margen no cobrable | **10,3333** | los tres retirados |
| **margen alcanzable** | **20,4002** | idem |

**El techo bajó 0,66 frente al que publicó la ronda 94, y es la primera bajada en cuatro rondas.**
De esos 0,66, **0,09 son la corrección de un desfase** del documento anterior y **0,57 son progreso
real** por medición completa.

## 2 · T78 · Los puntos por dólar, recalculados (R148)

| cifra | valor |
| --- | ---: |
| nodos físicos | **1 de 3** |
| puntos que daría completarlos | **3,3333** |
| coste declarado | **360 USD** (dos nodos) |
| **USD por punto** | **108,00** |
| puntos por dólar | **0,009259** |

$$\frac{360}{3{,}3333} = 108{,}00 \text{ USD/punto}$$

### La comparación con la vía de software, que es el dato nuevo

| vía | margen | coste | ¿medida? |
| --- | ---: | --- | :---: |
| `nodos_fisicos` (hardware) | **3,3333** | **360 USD** + dos máquinas | sí |
| `tareas_compuestas_resueltas` (software) | **3,9836** | **0 generaciones** + una rampa | sí |

$$\Delta = 3{,}9836 - 3{,}3333 = \mathbf{+0{,}6503} \text{ a favor del software}$$

**Y a coste cero.** Durante cuatro rondas el hardware fue «la única ruta medida que alcanza el
minor». Dejó de serlo cuando el eje de capacidad se midió sobre el banco entero, y nadie lo habría
visto sin poner las dos columnas al lado.

**Lo que el margen no dice y el documento sí:** el hardware, además de dar menos puntos, **no
desbloquea lo que dice desbloquear** — ARM64 sigue sin compilar y el laboratorio Docker sigue sin
ejecutarse.

## 3 · T79 · La condición A, con la cifra de esta ronda

| # | condición | valor | ¿cumple? |
| ---: | --- | --- | :---: |
| 1 | **capacidad ≥ 80 %** | **69,27** | **no** (faltan **10,73**) |
| 2 | motor 14 de 14 | 14 de 14 | sí |
| 3 | cinco transportes en `ingress` | 5 | sí |
| 4 | cascada de capacidad | medida | sí |

**3 de 4.** La que falta es la que decide, y **no se cruza comprando**:

| con qué | capacidad | falta para 80 |
| --- | ---: | ---: |
| hoy | 69,27 | **10,73** |
| con los dos nodos | **72,60** | **7,40** |

**Comprar reduce la distancia en 3,33 y la deja en 7,40.** Ninguna palanca medida en cuatro rondas ha
entregado 7,40: el máximo histórico fue **+4,77** (la instrucción cableada de la ronda 92).

### La holgura sobre el minor, que se ha movido sin comprar nada

| ronda | capacidad | holgura sobre 70,92 si se compra | qué la movió |
| --- | ---: | ---: | --- |
| 93 | 69,07 | **1,48** | — |
| 94 | 68,52 | **1,02** | dos instrumentos dejaron de mentir (−0,46) |
| **95** | **69,27** | **1,68** | **una medición se completó (+0,75)** |

**La holgura subió 0,66 sin gastar un euro.** Ese es el argumento más fuerte contra la compra, y la
ronda 94 no podía hacerlo.

## 4 · T80 · ADR 0215 · La decisión

**No comprar hardware en esta ronda**, con tres razones y su cifra:

| # | razón | cifra |
| ---: | --- | --- |
| 1 | **no cumple la condición A** | 72,60 < **80**: faltarían **7,40** incluso comprando |
| 2 | **es la vía de menos margen y más caro** | **108,00 USD/punto** por 3,3333 puntos, frente a **0 USD** por 3,9836 |
| 3 | **no desbloquea lo que dice desbloquear** | ARM64 y el laboratorio Docker siguen bloqueados |

**La razón 1 decide por R148.** El [ADR 0061](../adr/0061-hardware-decision.md) exige las cuatro
condiciones en A a la vez.

**Lo que la decisión NO dice:** no dice que el hardware sea inútil, ni cierra la puerta. Se compra
**por R148** (decisión del titular, condición B), no por R38.

## 5 · El bloqueo, documentado y no simulado (R10)

| qué | estado |
| --- | --- |
| hardware | **bloqueado al 0 %** |
| ARM64 compilado | **no**, nunca |
| laboratorio Docker ejecutado | **no** |
| segunda máquina física | **no** |

**Un nodo emulado no es un nodo.** Contarlo subiría `nodos_fisicos` sin que exista la máquina. El
ítem se queda en **0,3333** (1 de 3) y así se publica.

## 6 · El resumen de los cuatro tickets

| # | estado | artefacto | qué se hizo | cifra |
|---|---|---|---|---|
| **T77** | cerrado | `docs/operations/techo-v95.md` | el techo de esta ronda, citado con fuente | **30,73** |
| **T78** | cerrado | `examples/hardware-decision-v95.json` | los puntos por dólar | **108,00 USD/punto** |
| **T79** | cerrado | `examples/hardware-decision-v95.json` | la condición A con la cifra de hoy | **3 de 4 · faltan 10,73** |
| **T80** | cerrado | `docs/adr/0215-el-hardware-no-se-compra.md` | la ruta, con cifra | **no comprar** |

## 7 · Lo que esta fase deja dicho

1. **Un margen grande no es una palanca barata.** `nodos_fisicos` tenía el tercer margen del tablero
   y era la ruta más cara: 108 USD por punto. **El margen no dice el precio.**
2. **La comparación entre vías hay que hacerla, no suponerla.** El hardware fue «la única ruta
   medida» durante cuatro rondas; dejó de serlo en cuanto se puso la columna al lado.
3. **Comprar para cruzar un umbral no asegura el umbral.** La holgura osciló 1,48 → 1,02 → **1,68**
   sin comprar nada. Un objetivo que se mueve ±0,46 se asegura cobrando margen, no con una compra.
