# Fase 4 — Instrumento de latencia: el piso baja de 30,4 a 7,63 ms

- **Fecha:** 2026-11-06
- **Fase:** 4 (T37–T42)
- **Regla:** R70 · [ADR 0097](../adr/0097-latency-resolution-ceiling.md)

## 1 · Los seis tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T37** piso actual, 20 corridas | `cerrado` | [`instrumento-latencia-v79.md`](../benchmarks/instrumento-latencia-v79.md) §2 | Δ **55,1 ms** con 1 petición por corrida |
| **T38** aislamiento de CPU | `cerrado` · **falsado** | mismo §4 | afinidad: rango 16,75→10,39 % pero **mediana +49,6 %** |
| **T39** mediana interna de 5 | `cerrado` | mismo §3 | Δ **20,6 ms** (de 55,1) |
| **T40** control de temperatura | `cerrado` · **falsado** | mismo §5 | diferencia frío-caliente **0,14 %** |
| **T41** combinación y medición final | `cerrado` | mismo §6 | **Δ 7,63 ms < 10 ms** ✓ |
| **T42** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · Las tres palancas, ordenadas por lo que aportan

| palanca | coste | efecto en la Δ | ¿se adopta? |
| --- | --- | ---: | --- |
| **mediana interna de 25** | 25 peticiones por cifra | **55,1 → 7,63 ms** (−86 %) | **sí** |
| afinidad de CPU a 8 núcleos | ninguno de medida | 20,6 → 19,12 ms (−7 %) y **+49,6 % de mediana** | **no** |
| control térmico | ninguno | deriva de **0,14 %** | no hace falta |

**Una sola palanca resuelve el problema, y no es la que el ticket 38 suponía.** El enunciado apostaba
por el aislamiento de CPU; la medición dice que el aislamiento reduce varianza pero **empeora la cifra
y casi no mueve la Δ**. La palanca real es **medir 25 veces y publicar la mediana**.

## 3 · El resultado y su límite

| | valor |
| --- | ---: |
| Δ mínima con 25 internas | **7,63 ms** |
| rango relativo | **6,04 %** |
| mediana | 126,38 ms |
| **objetivo del ticket (`< 10 ms`)** | **cumplido** |

**Lo que NO se puede decir, y se escribe aquí para que no se lea de más:** estos 7,63 ms son el piso de
**este montaje** (`qwen2.5-0.5b`, prompt fijo, endpoint `/completion`). La ronda 78 midió 30,4 ms con
**otro** montaje (`qwen2.5-3b`, tareas, `/v1/chat/completions`). **No es la misma medida y no se resta
una de otra.**

Lo que sí se compara, porque es adimensional: **6,04 % de rango relativo contra 13,45 %**. El
instrumento nuevo tiene **la mitad de dispersión relativa**.

## 4 · Lo que la fase no toca

- **El umbral `ttft_p50 = 210 ms` no se renegocia.** R70 lo permite tras dos rondas sin cumplir, pero
  renegociarlo con el piso de otro montaje sería medir una cosa y cambiar el umbral de otra.
- **No se publica un `ttft` nuevo del sistema.** Esta fase mide el instrumento; medir el sistema con el
  instrumento nuevo es trabajo de la ronda siguiente.
- **`api-latency.json` no se regenera.** Sus 226,15 ms siguen siendo la cifra publicada, con su Δ de
  30,4 ms declarada.

## 5 · Coste declarado (R55)

| ticket | estimado | real |
| --- | ---: | ---: |
| T37 | 1 h | 0,5 h |
| T38 | 2 h | 0,5 h |
| T39 | 1 h | 0,3 h |
| T40 | 1 h | 0,3 h |
| T41 | 2 h | 0,5 h |
| T42 | 1 h | 1 h |
| **total** | **8 h** | **3,1 h** |

Desvío −61 %. El motivo: el script `measure-latency-floor.py` se escribió **antes** de medir y hace las
seis mediciones con un solo comando cada una. La estimación suponía escribir un arnés nuevo por palanca.
