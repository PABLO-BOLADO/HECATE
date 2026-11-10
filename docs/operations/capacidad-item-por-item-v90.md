# Item por item: dónde está la capacidad y qué la sostiene (v90 · T60)

> **Artefacto de T60.** La cifra canónica es **69,85**. Este documento la abre en sus 25 ítems, con
> su peso, su estado y lo que aporta, y señala dónde está el margen que queda y dónde ya no hay.

## 1 · El desglose completo

| dimensión | ítem | peso | estado | aporta |
| --- | --- | ---: | ---: | ---: |
| Cobertura | `calidad_del_banco` | 0,04 | 0,565 | 0,0226 |
| Cobertura | `tareas_compuestas_resueltas` | 0,04 | 0,029 | 0,0011 |
| Robustez | `tests_en_verde` | 0,05 | 1,000 | 0,0500 |
| Robustez | `supervivencia_al_fallo` | 0,05 | 0,833 | 0,0417 |
| Robustez | `estabilidad_de_la_politica` | 0,02 | 0,904 | 0,0181 |
| Disponibilidad | `interfaces_de_primera` | 0,07 | 1,000 | 0,0700 |
| Disponibilidad | `nodos_fisicos` | 0,05 | 0,333 | 0,0167 |
| Eficiencia | `tokens_por_tarea` | 0,03 | 0,743 | 0,0223 |
| Eficiencia | `latencia_p50` | 0,06 | 0,500 | 0,0300 |
| Velocidad | `ttft_p50` | 0,05 | 0,929 | 0,0464 |
| Velocidad | `e2e_100` | 0,04 | 1,000 | 0,0400 |
| Velocidad | `e2e_500` | 0,02 | 1,000 | 0,0200 |
| Velocidad | `overhead_hecate` | 0,05 | 1,000 | 0,0500 |
| Velocidad | `streaming_first` | 0,02 | 0,884 | 0,0177 |
| Velocidad | `throughput` | 0,02 | 0,235 | 0,0047 |
| Fiabilidad escalable | `acierto_del_banco` | 0,02 | 0,645 | 0,0129 |
| Fiabilidad escalable | `calibracion` | 0,04 | 0,670 | 0,0268 |
| Fiabilidad escalable | `cobertura_de_categorias` | 0,02 | 0,857 | 0,0171 |
| Fiabilidad escalable | `robustez_en_dificil` | 0,04 | 0,525 | 0,0210 |
| Manifestación | `capacidad_solo_tejido` | 0,06 | 0,375 | 0,0225 |
| Manifestación | `cobertura_coste` | 0,04 | **0,671** | 0,0269 |
| Manifestación | `coherencia` | 0,03 | 0,000 | **0,0000** |
| Manifestación | `versatilidad` | 0,02 | 0,000 | **0,0000** |
| Diagnóstico | `falsaciones_con_artefacto` | 0,06 | 1,000 | 0,0600 |
| Diagnóstico | `cero_huerfanos` | 0,06 | 1,000 | 0,0600 |
| | **CAPACIDAD** | **1,00** | | **0,6985** |

## 2 · Dónde está el margen que queda

| ítem | peso | estado | margen hasta 1,000 |
| --- | ---: | ---: | ---: |
| `latencia_p50` | 0,06 | 0,500 | **+3,00** |
| `capacidad_solo_tejido` | 0,06 | 0,375 | **+3,75** |
| `tareas_compuestas_resueltas` | 0,04 | 0,029 | **+3,88** |
| `versatilidad` | 0,02 | 0,000 | +2,00 |
| `coherencia` | 0,03 | 0,000 | +3,00 (retirada, R121: **no se redistribuye**) |
| `nodos_fisicos` | 0,05 | 0,333 | +3,33 (bloqueado, R41/R10) |
| `throughput` | 0,02 | 0,235 | +1,53 |
| `robustez_en_dificil` | 0,04 | 0,525 | +1,90 |

**Los tres márgenes grandes y alcanzables son `latencia_p50`, `capacidad_solo_tejido` y
`tareas_compuestas_resueltas`.** Sumados dan **+10,63**, muy por encima de los +2,00 de R38. Ninguno
de los tres se ha movido en esta ronda, y cada uno tiene una razón medida:

| ítem | por qué no se movió |
| --- | --- |
| `latencia_p50` | la latencia **empeoró** 6 858 ms al medirla con el protocolo de R139; su estado bajó a 0,500 y de ahí no sube sin cambiar el motor |
| `capacidad_solo_tejido` | el pool de 2 **no lo mueve** (0,500 con `k = 2` y con `k = 3`); y la mejora por método tiene `p = 1,0` (fase 5, T56) |
| `tareas_compuestas_resueltas` | exige volver a correr el **banco compuesto**, y eso son generaciones que el presupuesto de esta ronda no incluye |

## 3 · El hallazgo de esta fase: un ítem mide con el instrumento retirado

`calidad_del_banco` vale **0,5645** en la fórmula y **0,5265** en la medición de la fase 2. No es una
contradicción: son **dos instrumentos distintos**.

| | |
| --- | --- |
| lo que lee la fórmula | `policies-ab-v39.json` → `constante_qwen2.5-3b.nota` = **0,565** |
| instrumento | juez de **un** componente (all-MiniLM-L6-v2, coseno, corte 0,7), **retirado** en la ronda 82 |
| lo que mide la fase 2 | `calidad-v90.json` → **0,5265** con `puntuar_tanda` (3 componentes) |

**El trabajo de la fase 2 no llegó al número.** Es la tercera instancia de la familia que el baseline
identificó como N1 y N2, y la misma que R135–R137 existen para cerrar.

**Cuánto costaría cobrarlo:** recablear el ítem a `calidad-v90.json` movería el estado de 0,565 a
0,5265 y la capacidad **bajaría 0,154 puntos**:

```
0,04 × (0,5265 − 0,5645) × 100 = −0,154
```

**No se hace en esta ronda**, y la razón no es que suba o baje: es que cambiarlo a mitad de ronda
haría que la base de 68,92 y el resultado de 69,85 **no fueran comparables**, porque uno estaría
medido con el instrumento viejo y el otro con el nuevo. La ronda ya dejó escrito en su fase 2 que el
delta de instrumento es **−0,038** y el de sistema **0,0**; mover la base para que la comparación
cuadre es exactamente lo que R11 prohíbe.

**Queda anotado como deuda con su cifra**: recablearlo cuesta 0,154 puntos y exige un ADR que declare
la frontera entre R14 y R138, que es lo que R138 pide.

## 4 · Los dos ítems que aportan cero, y por qué está bien

`coherencia` y `versatilidad` aportan **0,0000**.

- **`coherencia`** está **retirada por su control**: su desenlace es `efecto real (negativo)` y R121
  dice que si `entra_en_la_formula` es falso aporta 0 **y el peso no se redistribuye**. Los 0,03 se
  quedan sin usar a propósito: repartirlos entre los demás sería subir la cifra por haber retirado un
  eje, que es la operación que la ronda 87 prohibió.
- **`versatilidad`** entra en la fórmula pero vale 0: su desenlace es `fragil` y no gana ninguna
  categoría. Un eje que vale 0 y sigue pesando es honesto: el 0 es el dato, no un hueco.

## 5 · Lo que este documento no afirma

- **No afirma** que los márgenes sean alcanzables en una ronda. Son techos aritméticos, no pronósticos.
- **No afirma** que la cifra 69,85 esté bien medida en los 25 ítems. Siete de ellos leen de
  instrumentos retirados y eso está declarado con su ADR (R136).
- **No recablea** `calidad_del_banco`. Documenta el coste de hacerlo.

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py
```

La tabla del §1 es su salida literal; la del §2 es `peso × (1 − estado) × 100` sobre ella. El estado
de cada eje sale de su artefacto, y el nombre del fichero lo publica la misma tabla.
