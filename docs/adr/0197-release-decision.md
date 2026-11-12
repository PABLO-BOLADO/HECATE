# ADR 0197 · Decisión de release de la ronda 92: `v4.3.10`, no `v4.4.0`

- **Fecha:** 2026-11-12
- **Ronda:** 92
- **Estado:** aceptado
- **Sustituye en su función a:** [ADR 0191](0191-release-decision.md) (ronda 91)

## Contexto

La ronda 92 cerró una divergencia que llevaba cinco rondas dentro del árbol: **el banco de medición
mandaba una instrucción de sistema que el producto no mandaba** (62,12 tokens frente a 20,21, un
factor de 3,07). Todo ítem que depende de la longitud describía un sistema que el operador no podía
ejecutar.

La ronda cableó la instrucción en el binario (R149), la demostró con un test de extremo a extremo que
arranca el producto (R151) y re-midió **juntos** los seis ítems del mismo contrato sobre las **140
tareas** del banco canónico (R152), con el contrato y sin él, en la misma sesión.

## La cifra

| | |
| --- | ---: |
| capacidad al abrir la ronda (release `v4.3.9`) | **63,46** |
| capacidad al cerrarla | **68,23** |
| **Δ frente al release anterior** (R90, R103) | **+4,77** |
| base de R38 | **68,92** |
| **Δ frente a la base de R38** | **−0,69** |
| objetivo de la `v4.4.0` | **70,92** |
| **falta para el objetivo** | **2,69** |

## Decisión

**Se emite `v4.3.10`.** R38 exige **+2,00 sobre 68,92** —es decir **70,92**— y la ronda entrega
**68,23**. No se cumple, y por tanto **no hay minor**.

**El `+4,77` frente al release anterior es real y se publica**, pero R38 no se mide contra el release
anterior: se mide contra la base. Las dos cifras se publican juntas porque **una subida de 4,77 que
deja la cifra por debajo de la base no es un minor**, es una recuperación parcial.

## Por qué la palanca valió 4,77 y no 8,58

El presupuesto de la ronda calculaba **+8,58** para esta palanca. Midió **+4,77**, y la diferencia son
**1,27 puntos que tres ítems restan**:

| ítem | antes | ahora | delta |
| --- | ---: | ---: | ---: |
| `latencia_p50` | 0,13418 | 1,00000 | **+5,195** |
| `tokens_por_tarea` | 0,241468 | 0,52448 | **+0,849** |
| `calidad_del_banco` | 0,564500 | 0,504900 | **−0,238** |
| `acierto_del_banco` | 0,644900 | 0,350000 | **−0,590** |
| `throughput` | 0,235000 | 0,013835 | **−0,442** |
| `cobertura_de_categorias` | 0,857100 | 0,857100 | 0,000 |

**Acortar las respuestas cuesta calidad**, y el presupuesto supuso que no. Sobre **140** tareas la nota
cae 0,0596 y el acierto 0,0643; sobre las **20** de la fase 6 la caída era 0,0041 y **no se veía**.
Un banco de 20 no tiene potencia para ver 0,06 de diferencia (R126 aplicado a la muestra).

**Y el `throughput` no se reproduce**: `api-latency.json` publicaba **9,4 t/s** desde la **ronda 13**;
medido aquí, el producto hace **0,5534 t/s**. Un factor de 17. Su margen **subió** al bajar el estado,
y desde esta ronda R153 impide que el ítem se lea de un artefacto de otra máquina.

## Las siete predicciones, contrastadas

| # | predicción | resultado |
| --- | --- | --- |
| **P1** | ≤ 20 tokens con instrucción | **falsada**: 31,3 en 20 tareas, 28,6 en 140 |
| **P2** | cumplimiento ≥ 85 % | **falsada**: 55 % con el criterio de 12 palabras |
| **P3** | `latencia_p50` ≥ 0,59 | **cumplida**: 1,0000 (987,9 ms) |
| **P4** | `throughput` ≥ 0,47 (el doble) | **falsada en su dirección**: 0,0138 |
| **P5** | `calidad_del_banco` 0,46 ± 0,05 | **falsada**: 0,5049 |
| **P6** | capacidad ≥ 70,92 | **falsada**: 68,23 |
| **P7** | el traspaso repite 0 y salta 0 | **cumplida**: 0 / 0 en las diez fases |

**Dos cumplidas y cinco falsadas**, y las cinco falsadas son la información más útil de la ronda: cada
una dice qué parte del modelo mental era falsa.

## Lo que no se movió, y se declara

- `capacidad_solo_tejido` (0,375000, `p = 0,7266`): **no medible** por R126.
- `tareas_compuestas_resueltas` (0,028689): **244 generaciones**, `V90-4`.
- Los cuatro ejes: **no los mueve el contrato**, porque miden otra cosa sobre sus propios bancos.
- `cobertura_coste` y `coherencia`: **fuera de la fórmula** (R144, R121).

Los dos ítems del banco compuesto conservan su contrato viejo y `examples/capacity-contratos-v92.json`
publica los sub-totales por contrato para que la suma no mezcle dos sistemas a escondidas (R152).

## Consecuencias

1. **`v4.3.10`**, un parche con la cifra publicada. No se etiqueta como menor (R87, R147).
2. **El techo se recalcula**: margen total **31,77**, alcanzable sin hardware **19,43**.
3. **La condición A queda en 3 de 4** y la que falta es la capacidad (**68,23 < 80**): **no se compra
   hardware** (R41, R148, ADR 0061).
4. **El cuello de la ronda 93 es `tareas_compuestas_resueltas`** (margen **3,8852**, no bloqueado por
   hardware, precio **244 generaciones**).
5. **`latencia_p50` está saturado** (1,0000) y sale del tablero de palancas.
6. **R149–R153 quedan vigentes** y las cinco tienen su comprobación en `check-rules.py`.
