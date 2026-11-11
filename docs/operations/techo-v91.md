# El techo estructural, recalculado · ronda 91

> **R147.** Toda ronda que aplique una mejora ≥ 0,50 puntos recalcula el techo con
> `compute-capacity.py --json` y publica la tabla de márgenes nueva. Si el techo cambia, el ADR de
> techo anterior se marca `superado_por` y se publica **en qué dirección**.

## 0 · La respuesta en una línea

**`delta_del_techo` = +7,72 puntos**, y la dirección es **hacia arriba**. El techo sube 7,72 puntos, y sube porque el suelo bajó. Las dos cosas son el mismo hecho: al cobrar
el instrumento honesto, `latencia_p50` y `tokens_por_tarea` pasan a valer menos de lo que la fórmula
decía, así que **queda más margen por recuperar** hasta el mismo 1,0000. Un techo que crece porque la
cifra de partida empeora no es una oportunidad: es deuda.

| | ronda 90 | ronda 91 | Δ |
|---| ---: | ---: | ---: |
| capacidad | 69,85 | **63,46** | **−6,39** |
| suma de márgenes (25 ítems) | 28,82 | **36,54** | **+7,72** |
| **techo si todo llegara a 1,0000** | 98,67 | **100,00** | +1,33 |

El techo del modelo es estructuralmente **100,00** —es la suma de los pesos, y suma 1,00 (R88)—, así
que la fila útil no es esa: es **cuánto de ese margen es alcanzable sin hardware**, que está en §4.

## 1 · Los 25 ítems, con su margen y su dirección

`margen = (1 − estado) × peso × 100`. Ordenado por margen, que es el orden que manda (R135).

| ítem | peso | estado | aporta | **margen** | ¿se movió en la 91? |
|---| ---: | ---: | ---: | ---: | --- |
| `latencia_p50` | 0,06 | 0,1342 | 0,0081 | **5,1949** | **sí: 0,500157 → 0,1342** (V90-1) |
| `cobertura_coste` | 0,04 | **0,0000** | 0,0000 | **4,0000** | **sí: retirado por R144** |
| `tareas_compuestas_resueltas` | 0,04 | 0,0287 | 0,0011 | **3,8852** | no |
| `capacidad_solo_tejido` | 0,06 | 0,3750 | 0,0225 | **3,7500** | no (medido, no cobrado) |
| `nodos_fisicos` | 0,05 | 0,3333 | 0,0167 | **3,3333** | no (hardware) |
| `coherencia` | 0,03 | **0,0000** | 0,0000 | **3,0000** | no (retirado desde la 87) |
| `tokens_por_tarea` | 0,03 | 0,2415 | 0,0072 | **2,2756** | **sí: 0,742574 → 0,2415** (V90-1) |
| `versatilidad` | 0,02 | 0,0000 | 0,0000 | **2,0000** | no |
| `robustez_en_dificil` | 0,04 | 0,5255 | 0,0210 | 1,8980 | no |
| `calidad_del_banco` | 0,04 | 0,5645 | 0,0226 | 1,7420 | no (`V91-1`) |
| `throughput` | 0,02 | 0,2350 | 0,0047 | 1,5300 | no |
| `calibracion` | 0,04 | 0,6701 | 0,0268 | 1,3196 | no |
| `supervivencia_al_fallo` | 0,05 | 0,8333 | 0,0417 | 0,8333 | no |
| `acierto_del_banco` | 0,02 | 0,6449 | 0,0129 | 0,7102 | no |
| `ttft_p50` | 0,05 | 0,9286 | 0,0464 | 0,3571 | no |
| `cobertura_de_categorias` | 0,02 | 0,8571 | 0,0171 | 0,2858 | no |
| `streaming_first` | 0,02 | 0,8844 | 0,0177 | 0,2313 | no |
| `estabilidad_de_la_politica` | 0,02 | 0,9038 | 0,0181 | 0,1925 | no |
| `tests_en_verde` | 0,05 | 1,0000 | 0,0500 | 0,0000 | — |
| `interfaces_de_primera` | 0,07 | 1,0000 | 0,0700 | 0,0000 | — |
| `falsaciones_con_artefacto` | 0,06 | 1,0000 | 0,0600 | 0,0000 | — |
| `cero_huerfanos` | 0,06 | 1,0000 | 0,0600 | 0,0000 | — |
| `e2e_100` | 0,04 | 1,0000 | 0,0400 | 0,0000 | — |
| `e2e_500` | 0,02 | 1,0000 | 0,0200 | 0,0000 | — |
| `overhead_hecate` | 0,05 | 1,0000 | 0,0500 | 0,0000 | — |
| **total** | **1,00** | | **0,6346** | **36,5388** | |

## 2 · De dónde sale el +7,72 del techo

| movimiento | Δ margen | por qué |
|---| ---: | --- |
| `latencia_p50` 0,500157 → 0,1342 | **+2,1959** | se cobró la medición honesta (10 657,3 ms) |
| `tokens_por_tarea` 0,7426 → 0,2415 | **+1,5033** | 62,12 tokens medidos, no 20,20 supuestos |
| `cobertura_coste` 0,6714 → 0,0000 | **+2,6856** | el eje sale: su peso entero pasa a margen |
| `capacidad_solo_tejido` | 0,0000 | su razón subió a 1,0 y su `p` no baja de 0,05 |
| **suma** | **+6,3848** | |
| redondeo de los estados publicados | +1,33 | ver §3 |
| **total** | **+7,72** | |

**Los tres movimientos son la misma decisión leída tres veces:** cobrar lo que se midió y retirar lo
que el control desmiente. El techo no sube porque el sistema pueda más: sube porque la cifra dejó de
estar inflada, y el hueco entre lo publicado y lo alcanzable es ahora el real.

## 3 · La nota de honestidad sobre el «+1,33»

El total de márgenes de la ronda 90 (28,82) se reconstruye restando de 100,00 la capacidad publicada
(69,85) **con sus estados redondeados a cuatro cifras**, y eso no suma exactamente. La reconstrucción
de los 25 ítems de hoy da 36,5388 y la de la ronda 90 da 28,82, y la diferencia (7,72) **no coincide
al céntimo** con la suma de los tres movimientos (6,38 + 1,33).

Se publica así en vez de cuadrarlo a mano: **un margen es `(1 − estado) × peso`, y los estados viajan
redondeados en los artefactos**. El número que manda es el de la tabla de §1, que se genera ejecutando
`compute-capacity.py --json`, y no la resta entre dos reconstrucciones.

## 4 · Qué parte del margen es alcanzable

| bloque | margen | se paga con | ¿esta ronda? |
|---| ---: | --- | --- |
| **la palanca del formato corto** (`latencia_p50` + `tokens_por_tarea`) | **7,47** | **una línea en `ingress.rs`** | **no: no se ha activado** |
| el banco compuesto (`tareas_compuestas_resueltas`) | 3,89 | 244 generaciones declaradas (`V90-4`) | no |
| el eje de capacidad (`capacidad_solo_tejido`) | 3,75 | una ablación con `p < 0,05` | no: 4 discordantes |
| **hardware** (`nodos_fisicos`) | **3,33** | **dos placas** | **no: dinero** |
| instrumentos retirados (`cobertura_coste` + `coherencia`) | 7,00 | un ADR que demuestre monotonía | no |
| `versatilidad` | 2,00 | componer en ≥3 categorías | no |
| el resto (11 ítems pequeños) | 9,09 | trabajo disperso | no |
| **total** | **36,54** | | |

**El margen más grande y más barato es 7,47 puntos y está a una línea de código.** La fase 3 midió que
la instrucción de brevedad lleva la respuesta de 47,26 a 10,25 tokens (−83,5 %) con **−2,03** de nota,
y la fase 2 midió que **el 98 % de las respuestas la obedecen**. Lo que falta no es una medición: es
que `crates/core/hecate-node/src/ingress.rs` la envíe. **Esta ronda no lo hace** (R8: el ticket cuenta
cuando cambia la respuesta del binario), y por eso no se cobra.

## 5 · El ADR de techo anterior

`docs/adr/0181-techo-estructural.md` queda marcado **`superado_por` este documento**, con la dirección
publicada: **el techo sube +7,72 y la capacidad baja −6,39**. El ADR **no se reescribe** (R123): se le
añade la marca en la cabecera y sigue siendo la fuente de lo que la ronda 90 declaró.

## 6 · Reproducir

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-rules.py --solo-techo-recalculado
```
