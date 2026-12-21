# Cierre de la fase 7 · ronda 93

- **Ronda:** 93 · **Fase:** 7 · **Tickets:** T62–T69
- **Presupuesto:** **0 generaciones** declaradas · **0 ejecutadas**. Todo se recalcula desde el árbol.
- **Reglas:** R92, R121, R135, R137, R144, R147 · **ADR:** [0189](../adr/0189-cobertura-coste-correction.md) · [0200](../adr/0200-meta-units.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T62** | cerrado | [compute-capacity.py](../../scripts/compute-capacity.py) | `unidad` en 25 de 25 y `contrato_de_generacion` en el `--json` |
| **T63** | cerrado | [tablero-v93.md](tablero-v93.md) | la capacidad, ítem por ítem |
| **T64** | falsado | [tablero-v93.md](tablero-v93.md) | **P6**: 69,07 < 70,92 |
| **T65** | cerrado | [manifestacion-v93.md](../benchmarks/manifestacion-v93.md) | los cuatro ejes con nivel, cuello y resolución |
| **T66** | cerrado | [manifestacion-v93.md](../benchmarks/manifestacion-v93.md) | el control negativo, re-hecho: **4 de 4 coinciden** |
| **T67** | propuesta_con_ADR | [manifestacion-v93.md](../benchmarks/manifestacion-v93.md) | `cobertura_coste` no vuelve sin **480 generaciones** |
| **T68** | cerrado | [tablero-v93.md](tablero-v93.md) | el tablero, ordenado por margen × antigüedad |
| **T69** | cerrado | [fase-7-closures-v93.md](fase-7-closures-v93.md) | el cierre de la fase |

## 2 · Las dos correcciones del instrumento (T62)

### `unidad` por ítem (R155) — ya estaba, se comprueba

**25 de 25 ítems declaran su unidad.** El `--json` publica `unidad` desde la fase 2. Comprobado ahora:
`sin_unidad = 0`.

### `contrato_de_generacion` en el `--json` — **faltaba, y se añade**

El JSON no decía **con qué contrato** se obtuvieron los seis ítems del banco. Ahora lo publica, leído
del fichero del contrato (una sola fuente):

```json
"contrato_de_generacion": {
  "fichero": "contrato-generacion-v93.json",
  "instruccion": "Responde de forma breve y directa.",
  "max_tokens": 512,
  "plantilla": "completion-crudo",
  "sha256_conjunto": "8e8674e0419f2673f97617b64829b590406187d94c6baecc7d742438aa8e444f"
}
```

Si el fichero no existe, devuelve `None` y **no** `{}`: un contrato vacío y la ausencia de contrato son
dos cosas distintas.

### La deuda que apareció al mirar: `RONDA_ACTUAL` llevaba 3 rondas de retraso

Estaba en **90** con la ronda en curso siendo la **93**. En la dirección que **oculta** fuentes viejas:
un ítem medido en la ronda 87 declaraba `antiguedad = 3` —justo por debajo del umbral de `stale`, que
es 3— cuando llevaba **6**. Corregido a **93**.

**La cifra no se mueve** (69,07 antes y después): `antiguedad` y `stale` solo alimentan
`margen_por_antiguedad`, que ordena el tablero. Lo que cambia es que ahora **19 de 25 ítems salen
`stale`**, con antigüedades de hasta **42 rondas** (`tokens_por_tarea` y `latencia_p50`, ambas de la
ronda 51).

**Eso es un hallazgo grande y se publica:** el instrumento declara que **19 de sus 25 fuentes están por
debajo del umbral de antigüedad que él mismo fija**. La cifra de 69,07 se apoya en 6 fuentes frescas.

## 3 · La capacidad, ítem por ítem (T63)

| dimensión | ítem | peso | estado | aporta |
| --- | --- | ---: | ---: | ---: |
| Cobertura | `calidad_del_banco` | 0,04 | 0,505 | 0,0202 |
| Cobertura | `tareas_compuestas_resueltas` | 0,04 | 0,029 | 0,0011 |
| Robustez | `tests_en_verde` | 0,05 | 1,000 | 0,0500 |
| Robustez | `supervivencia_al_fallo` | 0,05 | 0,833 | 0,0417 |
| Robustez | `estabilidad_de_la_politica` | 0,02 | 0,904 | 0,0181 |
| Disponibilidad | `interfaces_de_primera` | 0,07 | 1,000 | 0,0700 |
| Disponibilidad | `nodos_fisicos` | 0,05 | 0,333 | 0,0167 |
| Eficiencia | `tokens_por_tarea` | 0,03 | 0,524 | 0,0157 |
| Eficiencia | `latencia_p50` | 0,06 | **1,000** | 0,0600 |
| Velocidad | `ttft_p50` | 0,05 | 0,929 | 0,0464 |
| Velocidad | `e2e_100` | 0,04 | 1,000 | 0,0400 |
| Velocidad | `e2e_500` | 0,02 | 1,000 | 0,0200 |
| Velocidad | `overhead_hecate` | 0,05 | 1,000 | 0,0500 |
| Velocidad | `streaming_first` | 0,02 | 0,884 | 0,0177 |
| Velocidad | **`throughput`** | 0,02 | **0,432** | 0,0086 |
| Fiabilidad | `acierto_del_banco` | 0,02 | 0,350 | 0,0070 |
| Fiabilidad | `calibracion` | 0,04 | 0,670 | 0,0268 |
| Fiabilidad | `cobertura_de_categorias` | 0,02 | 0,857 | 0,0171 |
| Fiabilidad | `robustez_en_dificil` | 0,04 | 0,525 | 0,0210 |
| Manifestación | `capacidad_solo_tejido` | 0,06 | 0,375 | 0,0225 |
| Manifestación | `cobertura_coste` | 0,04 | **0,000** | **0,0000** |
| Manifestación | `coherencia` | 0,03 | **0,000** | **0,0000** |
| Manifestación | `versatilidad` | 0,02 | **0,000** | **0,0000** |
| Diagnóstico | `falsaciones_con_artefacto` | 0,06 | 1,000 | 0,0600 |
| Diagnóstico | `cero_huerfanos` | 0,06 | 1,000 | 0,0600 |
| | | **1,00** | | **0,6907** |

**Tres ítems aportan 0,0000 y su peso no se redistribuye** (R121, R144). Los tres son ejes de
Manifestación: es donde el tejido tendría que demostrar la inteligencia colectiva, y es donde la cifra
no cobra nada.

## 4 · P6 · falsada (T64)

| lectura | valor | veredicto |
| --- | ---: | --- |
| capacidad vigente | **69,07** | — |
| objetivo | **70,92** | falta **1,85** |
| Δ sobre la base 68,92 | **+0,15** | R38 pide +2,00 → **no cumple** |
| Δ sobre 64,74 con umbrales base (R90) | **−2,58** | **no cumple** |

**Las dos lecturas dicen que no.** P6 pedía `≥ 70,92` y la ronda acaba en **69,07**: **falsada**, y el
techo se actualiza (R147).

**Lo único que movió la cifra fue la unidad del `throughput`** (+0,8369). El contrato nuevo no movió
ningún ítem porque sus dos predicciones se falsaron y **no se recableó** (R152).

## 5 · Los cuatro ejes (T65) y sus controles (T66)

| eje | estado | resolución | control | ¿entra? |
| --- | ---: | ---: | --- | --- |
| capacidad | 0,3750 (3 de 8, `p = 0,7266`) | **0,7500** | `efecto real` | sí, **no medible** |
| cobertura/coste | 0,6714 | — | `efecto real` | **no** (R144, invertido) |
| coherencia | 0,3750 | — | `efecto real (negativo)` | **no** (R121) |
| versatilidad | 0,0000 | **1,0000** | `frágil` | sí |

$$\sum \text{resolución} = 0{,}7500 + 0 + 0 + 1{,}0000 = \mathbf{1{,}7500} < \mathbf{2{,}00} = R38$$

**Los cuatro controles coinciden con el desenlace que la fórmula aplica.** Ninguno gobierna en contra de
su medida.

## 6 · Los 0,40 de versatilidad que el prompt daba por cobrados

La §2.3 del prompt declara `versatilidad = 0,2000`. **La fórmula lee 0,0000**, y el artefacto con
0,2000 lo dice de sí mismo:

```
"no_adoptado": true,
"no_adoptado_motivo": "cambio de banco: ... Un numero que sube al cambiar de banco
                       no es un numero que sube.",
"precio_de_adoptarlo": 0.4
```

**No es una deuda: es una decisión con su motivo escrito.** Adoptarlo daría +0,40 puntos a cambio de
cambiar el banco de un eje. **No se adopta**, y los 0,40 que el prompt contaba **no están** en 69,07.

## 7 · `cobertura_coste` no vuelve (T67)

- **Qué falta:** la curva de `cobertura_coste` con el contrato de 512.
- **Comando literal:** `.venv/Scripts/python.exe scripts/measure-ejes-v82.py --salida=v93`
- **Precio:** **480 generaciones** (las mismas 80 tareas × 6 celdas que `capacidad_solo_tejido`).
- **Criterio de cierre:** monotonía estricta en `k = 1..6`. Si se corrige, se reabre el ADR 0189.

**Lo que sí se decidió:** meterlo sin corregir la monotonía subiría la cifra **2,69 puntos** por un eje
que premia acertar menos. No se hace.

## 8 · El tablero, ordenado (T68)

Las cuatro primeras filas por margen × antigüedad suman **13,97** y **ninguna se puede cobrar esta
ronda**: la 1 necesita 798 generaciones, la 2 necesita 480 y un cambio de régimen, la 3 es hardware y la
4 está retirada. Está en [tablero-v93.md](tablero-v93.md).

## 9 · Presupuesto ejecutado

**0 de 0.** La fase entera lee del árbol: el `--json` de la capacidad, los cuatro artefactos de eje y la
rampa de la fase 6.

## 10 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/check-fase.py 7
```
