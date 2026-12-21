# Cierre de la fase 9 · ronda 93

- **Ronda:** 93 · **Fase:** 9 · **Tickets:** T78–T84
- **Presupuesto:** **0 generaciones** declaradas · **0 ejecutadas**. La fase lee artefactos ya medidos.
- **Reglas:** R38, R147, R148 · **ADR:** [0203](../adr/0203-release-decision.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T78** | cerrado | [techo-v93.md](techo-v93.md) | el techo recalculado: **30,93**, y **20,5952** alcanzable |
| **T79** | cerrado | [techo-v93.md](techo-v93.md) | la condición A en **3 de 4**; la que falta es la capacidad (10,93) |
| **T80** | cerrado | [techo-v93.md](techo-v93.md) | **no comprar**: tres razones con cifra, y la 1 decide por R148 |
| **T81** | cerrado | [techo-v93.md](techo-v93.md) | puntos por dólar **108,00 USD**; el `throughput` costó **0 generaciones** |
| **T82** | cerrado | [capacity-delta-v93.json](../../examples/capacity-delta-v93.json) | R38 contra la base **68,92**: **+0,15**, no cumple |
| **T83** | cerrado | [0203-release-decision.md](../adr/0203-release-decision.md) | **`v4.3.11`**, con las siete predicciones contrastadas |
| **T84** | cerrado | [prompt93-final.md](prompt93-final.md) | el bloque de cierre, la cascada, la versión y el tag |

## 2 · El techo, y la resta que sí está ejecutada (T78)

| qué | valor |
| --- | ---: |
| capacidad vigente | **69,07** |
| techo (`100 − capacidad`) | **30,93** |
| margen bruto (suma de los 25 ítems) | **30,9285** |
| margen que no se puede cobrar | **10,3333** |
| **margen alcanzable** | **20,5952** |

**El margen bruto coincide con el techo por construcción**, y se comprobó en vez de suponerlo: la suma
de los 25 márgenes por peso da 30,9285 y el complemento de la capacidad da 30,93. Si los dos números
no coincidieran, uno de los dos estaría calculado con otra fórmula.

**La versión anterior de este documento publicaba 9,02 y 21,91.** Era una estimación, no una resta: el
margen real de `cobertura_coste` es **4,00**, no 2,6896, porque su estado es 0,0000 y su peso 0,04. La
diferencia de **1,31 puntos** se corrige aquí y el comando que la produce queda escrito en §8 del
techo (`/c/tmp/verifica-techo.py`, sobre el `--json`). **Corregir a la baja una cifra que se había
publicado alta es exactamente lo que R11 pide.**

## 3 · La condición A, sin cambiarla de sitio (T79)

El [ADR 0061](../adr/0061-hardware-deferred.md) exige **cuatro condiciones en A a la vez**:

| # | condición | valor | ¿cumple? |
| ---: | --- | --- | --- |
| 1 | capacidad ≥ **80 %** | **69,07** | **no** (faltan 10,93) |
| 2 | motor 14 de 14 | 14 de 14 | sí |
| 3 | cinco transportes en `ingresos` | 5 | sí |
| 4 | cascada de capacidad | medida | sí |

**3 de 4, y la que falta es la que decide.** La ronda sube la cifra 0,84 y la distancia baja de 11,77 a
**10,93**: se acerca, no llega. `estado-ronda.py` la reporta igual en la fase siguiente sin tocar el
umbral, que es lo que R38 prohíbe mover.

## 4 · La recomendación y su precio (T80 y T81)

| qué | valor |
| --- | ---: |
| `nodos_fisicos` margen | **3,3333** puntos |
| coste declarado | **360 USD** |
| **dólares por punto** | **108,00 USD** |
| ¿llega a R38? | **sí**: 69,07 + 3,33 = **72,40** ≥ 70,92 |
| ¿llega a la condición 1? | **no**: 72,40 < 80 |

**La recomendación es no comprar**, y no porque el hardware no sirva: porque **no abre la puerta que
dice abrir**. Pagar 360 USD para llegar a 72,40 compra el objetivo del minor y **no** la condición A, y
deja intacto el motivo por el que el hardware está bloqueado al 0 % —ARM64 sin compilar, laboratorio
Docker sin ejecutar—.

**El contraste de precio es la cifra que ordena el backlog**: un punto por hardware cuesta **108 USD**;
la unidad del `throughput` de esta ronda costó **0 generaciones** y movió **+0,8369**.

## 5 · R38, con las dos cifras delante (T82)

| | |
| --- | ---: |
| capacidad al abrir (release `v4.3.10`) | 68,23 |
| capacidad al cerrar | **69,07** |
| Δ frente al release anterior | **+0,84** |
| base de R38 | **68,92** |
| **Δ frente a la base de R38** | **+0,15** |
| objetivo de la `v4.4.0` | 70,92 |
| **falta** | **1,85** |

**El `+0,84` y el `+0,15` se publican juntos** por el mismo motivo que la ronda 92: R38 no se mide
contra el release anterior, se mide contra la base. Y hay una diferencia con la ronda 92 que sí importa:
**esta es la primera vez desde la ronda 87 que la cifra queda por encima de la base de R38**.

`check-capacity-delta.py` publica además el delta de **sistema** con los umbrales de `v4.1.0`
(**−2,58**) frente al de **definición** (**+6,91**). Los dos se publican y **solo el primero cuenta**
para R38; el segundo es la renegociación del ADR 0066 y no es una mejora del binario.

## 6 · El release (T83)

**`v4.3.11`, no `v4.4.0`.** R38 exige **+2,00 sobre 68,92 = 70,92**; la ronda entrega **69,07**. El
[ADR 0203](../adr/0203-release-decision.md) lo firma con las siete predicciones contrastadas:
**P1 ✔ · P2 ✗ · P3 ✔ · P4 ✗ · P5 ✗ · P6 ✗ · P7 pendiente**, cuatro falsadas y publicadas.

**La ronda entrega tres cosas al árbol**, y ninguna es un número de capacidad: el contrato cableado y
gobernando (los tres parámetros en un artefacto sellado, el arnés obedeciéndolo), el truncamiento a
**0,00 %**, y el `throughput` con **unidad** (0,013835 → 0,432297).

## 7 · Lo que la fase 9 deja escrito para la ronda 94

1. **La condición escrita del ítem nombrado ya no es creíble.** `tareas_compuestas_resueltas` declara
   `0,029 → 0,53` y la rampa mide que eso exige **32,3 de 61** tareas resueltas con hoy 7. La ronda 94
   abre con la obligación de **reescribir la condición con la rampa medida** o nombrar otro ítem (R124).
2. **El margen alcanzable es 20,60 y la palanca medida más potente dio 0,84.** El hueco entre esos dos
   números no es un defecto de la fórmula: es que **no hay una palanca de 10 puntos en el tablero**.
3. **El hardware sigue bloqueado al 0 %** y comprarlo no desbloquea ARM64 (R10: se documenta, no se
   simula).
