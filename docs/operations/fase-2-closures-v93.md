# Cierre de la fase 2 · ronda 93

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **Fase:** 2 · **Tickets:** T18–T26
- **Regla:** R155 · **ADR:** [0200](../adr/0200-meta-units.md) · **Predicción:** P1

## 1 · Qué se cierra

El ítem `throughput` dividía **tareas/s** entre una meta de 40 **tokens/s**. No es un error de
redondeo: es un cociente entre magnitudes distintas, y llevaba cinco rondas dentro de la fórmula
puntuando el **0,07 %** de un sistema que estaba al **43 %** de su meta.

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T18** | cerrado | [compute-capacity.py](../../scripts/compute-capacity.py) | la constante pasa a `META_THROUGHPUT_TOKENS_S` |
| **T19** | cerrado | [compute-capacity.py](../../scripts/compute-capacity.py) | el estado con la misma unidad arriba y abajo |
| **T20** | cerrado | [throughput-v93.json](../../examples/throughput-v93.json) | el factor 31,25 recalculado desde el artefacto |
| **T21** | cerrado | [throughput-v93.json](../../examples/throughput-v93.json) | 17,2259 es una corrida; 17,2919 es el agregado |
| **T22** | cerrado | [throughput-v93.json](../../examples/throughput-v93.json) | el campo `unidad` en los 25 ítems de `--json` |
| **T23** | cerrado | [throughput-v93.json](../../examples/throughput-v93.json) | la conversión completa, publicada |
| **T24** | cerrado | [throughput-v93.json](../../examples/throughput-v93.json) | P1 contrastada contra 0,4323 ± 0,02 |
| **T25** | cerrado | [throughput-v93.json](../../examples/throughput-v93.json) | la capacidad con la unidad corregida |
| **T26** | cerrado | [0200-meta-units.md](../adr/0200-meta-units.md) | el ADR cerrado con la cifra publicada |

## 2 · La cifra

| | valor |
| --- | ---: |
| estado cargado (unidades mezcladas) | 0,013835 |
| estado correcto (tokens/s ÷ tokens/s) | **0,432297** |
| Δ = (0,432297 − 0,013835) × 0,02 × 100 | **+0,8369** |
| capacidad al abrir la fase | 68,23 |
| **capacidad al cerrarla** | **69,07** |

**P1 se cumple**: la predicción era 0,4323 ± 0,02 y el valor es 0,432297. No hay otro factor
escondido: el cociente cierra con el factor de 31,3 tokens por tarea que el propio artefacto publica
(626 tokens / 20 muestras).

## 3 · 17,2259 no era el número

El prompt citaba `17,2259` como «lo que mide el artefacto». Al abrirlo, `17,2259` es **la corrida 1 de
cinco**; el agregado que el artefacto declara es **17,2919** (1000 × Σtokens / Σms sobre las 20
muestras). Se usa el agregado, porque es lo que el artefacto sostiene y porque elegir una corrida
después de ver las cinco es el defecto de la ronda 80 en su forma más pequeña.

La diferencia entre las dos lecturas es **0,0017 puntos de capacidad**: no cambia ninguna decisión, y
por eso se publica en vez de ignorarse.

## 4 · Lo que la subida es, y lo que no es

No viene de que el sistema haya mejorado. Viene de que **el instrumento dejó de dividir peras entre
manzanas**. Es la misma clase de corrección que la ronda 87 hizo con los ejes, con la misma
consecuencia: se publica la subida entera con su causa al lado, no se reparte en cuatro mejoras.

## 5 · El `unidad` de cada ítem

`compute-capacity.py --json` publica ahora `unidad` en los **25** ítems. Tres faltaban al escribir el
mapa (`streaming_first`, `calibracion`, `robustez_en_dificil`): un mapa incompleto **no falla**,
devuelve `desconocida`, y los cazó el paso 134 antes del push. Se añadieron.

## 6 · Un defecto de la propia regla, encontrado al documentar

R155 buscaba el identificador viejo con un `in texto` sobre el fichero entero. Al escribir el
comentario que **explica** el defecto —y que lo nombra con su nombre viejo— la regla se puso en rojo:
castigaba documentar el error. Ahora quita las líneas de comentario y el texto entre backticks antes de
buscar, y se probó a la inversa renombrando la constante **en código**: verde con el nombre bueno,
**rojo** con el viejo, verde al restaurar.

Una regla que se pone roja cuando explicas el defecto enseña a no explicarlo, que es exactamente lo
contrario de lo que este repositorio quiere.

## 7 · Presupuesto ejecutado

**0 de 419.** La fase corrige código y lee artefactos existentes: no genera una sola respuesta.

## 8 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet
.venv/Scripts/python.exe scripts/build-unidad-throughput-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 2
.venv/Scripts/python.exe scripts/check-rules.py --solo-meta-con-unidad
```
