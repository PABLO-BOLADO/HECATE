# El techo · ronda 92

> **R147** (el techo se recalcula cada ronda que mueve un margen) · **R134** (el cuello se nombra con
> su tabla) · **T77** · leído de `compute-capacity.py --json`

## 1 · El techo, y por qué el suelo bajó

| | ronda 91 | **ronda 92** |
| --- | ---: | ---: |
| capacidad | 63,46 | **68,23** |
| margen total (`Σ pesoS × (1 − estado)`) | 36,54 | **31,77** |
| suma | **100,00** | **100,00** |

**El techo no cambió: es 100.** Lo que cambió es **cuánto de ese techo está al alcance sin hardware
ni instrumento roto**: **19,43 puntos**, con los que la capacidad llegaría a **87,66**.

**El suelo subió y el margen bajó**, que es lo correcto: la ronda 92 cobró 4,77 puntos reales y con
ellos se cerró margen. Un techo que no se mueve mientras se cobra margen es la definición de una
fórmula que funciona.

## 2 · El cuello, con su tabla (R134)

Los cinco mayores márgenes **alcanzables** —los que no están bloqueados por hardware, por instrumento
retirado ni por `entra_en_la_formula: false`:

| ítem | margen | peso | antigüedad | qué lo mueve |
| --- | ---: | ---: | ---: | --- |
| `tareas_compuestas_resueltas` | **3,8852** | 0,04 | 12 rondas | **244 generaciones** sobre el banco compuesto (`V90-4`) |
| `capacidad_solo_tejido` | **3,7500** | 0,06 | 3 rondas | más tareas que distingan tejido de célula (`n = 8`, `p = 0,7266`) |
| `calidad_del_banco` | 1,9804 | 0,04 | 33 rondas | la nota del banco; **acaba de bajar** con el contrato |
| `throughput` | 1,9723 | 0,02 | 13 rondas | más tareas/s; hoy 0,55 t/s frente a una meta de 40 |
| `robustez_en_dificil` | 1,8980 | 0,04 | 18 rondas | su fuente tiene 18 rondas |

**El cuello es `tareas_compuestas_resueltas`**: el mayor margen alcanzable, **no bloqueado por
hardware**, y con el precio escrito (244 generaciones). Es el candidato nombrado para la ronda 93.

## 3 · Lo que está bloqueado, con el nombre del bloqueo

| ítem | margen | bloqueo |
| --- | ---: | --- |
| `cobertura_coste` | 4,0000 | **instrumento**: retirado por invertido (R144, ADR 0189) |
| `nodos_fisicos` | 3,3333 | **hardware**: una segunda máquina física (R41, R10) |
| `coherencia` | 3,0000 | **fórmula**: `entra_en_la_formula: false` (R121) |
| `versatilidad` | 2,0000 | **comparabilidad**: el 0,2000 de la ronda 89 es otro banco |

**12,33 puntos de margen que no se pueden cobrar esta ronda**, y ninguno por falta de esfuerzo.

## 4 · Lo que la ronda 92 hizo con el techo

| ítem | margen en la 91 | **margen en la 92** | Δ |
| --- | ---: | ---: | ---: |
| `latencia_p50` | 5,1949 | **0,0000** | **−5,1949** (saturado) |
| `tokens_por_tarea` | 2,2756 | 1,4266 | −0,8490 |
| `throughput` | 1,5300 | 1,9723 | **+0,4423** (su margen **subió** al bajar) |
| `calidad_del_banco` | 1,7422 | 1,9804 | **+0,2382** |
| `acierto_del_banco` | 0,7102 | 1,3000 | **+0,5898** |

**Tres ítems ganaron margen y dos lo perdieron**, y la suma es −4,77: exactamente lo que la capacidad
subió. El techo es coherente consigo mismo.

**`latencia_p50` está saturado**: con `p50 = 987,9 ms` y una meta de `1 430 ms`, el estado es 1,0000
y **no puede dar más**. El ítem de más peso de los seis sale del tablero de palancas.

## 5 · La condición A, sus cuatro partes (R148, T78)

| parte | requisito | valor medido | ¿cumple? |
| --- | --- | --- | :---: |
| capacidad | **≥ 80 %** | **68,23** | **no** (−11,77) |
| motor | **14 de 14** capacidades | 14 de 14 desde la ronda 89 | **sí** |
| transportes | **5** | 5 cableados en `ingress` (R83) | **sí** |
| cascada | operativa | `tests_en_verde` 1,0000 · `e2e_100` 1,0000 · `e2e_500` 1,0000 · `overhead_hecate` 1,0000 | **sí** |

**Condición A: 3 de 4.** La que falta es la capacidad, y por 11,77 puntos. **La decisión de hardware,
por tanto, no la desbloquea esta ronda** — y comprar hardware para subir la capacidad sería hacerlo al
revés: la condición A pide la capacidad **antes** de comprar.

| ítem que mide el pool | estado | margen |
| --- | ---: | ---: |
| `interfaces_de_primera` | **1,0000** | 0,0000 |
| `nodos_fisicos` | **0,3333** (1 de 3) | 3,3333 |
| `supervivencia_al_fallo` | 0,8333 | 0,8333 |
| `ttft_p50` | 0,9286 | 0,3571 |
| `streaming_first` | 0,8844 | 0,2313 |

## 6 · La recomendación de hardware (T79)

**No comprar.** Con la cifra de esta ronda:

- La condición A está en **3 de 4**, y la que falta es justo la capacidad (**68,23 < 80**).
- `nodos_fisicos` vale **0,3333** y su margen son **3,33 puntos**: comprar una máquina los daría,
  pero llevaría la capacidad a **71,56**, todavía **por debajo del 80** que la condición A exige.
- **Ninguno de los dos bloqueos de software más caros** (`tareas_compuestas_resueltas` 3,89 y
  `capacidad_solo_tejido` 3,75) necesita hardware: el primero necesita presupuesto de generación y el
  segundo, más tareas en el banco.

**Comprar antes de cobrar los 7,6 puntos de software que no necesitan máquina sería pagar por el
camino largo.** El ADR 0061 sigue vigente y esta ronda **no lo reabre**.

## 7 · Puntos por dólar (T80)

No se recalcula, y se dice por qué: **no se ha comprado nada y no hay ningún candidato decidido**, así
que un cociente puntos/dólar tendría un denominador inventado. Lo que sí se publica es el numerador
—los **19,43 puntos alcanzables sin gastar un euro**— y la comparación con lo que costaría el
hardware: **3,33 puntos** por una segunda máquina, que es **el 17 % del margen alcanzable sin
comprar nada**.

Con esos dos números, la decisión no depende del precio de la placa.
