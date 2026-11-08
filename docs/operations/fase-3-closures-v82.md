# Cierre de la fase 3 · los cuatro ejes medidos en dos bancos ciegos · T46

> **Qué cierra.** La fase 3 del prompt 82: medir los cuatro ejes de manifestación en **dos bancos
> ciegos** con **un control negativo por eje**. Los doce tickets de medición están cerrados con su
> documento en la ruta que el prompt pedía.

## 1 · Los dieciséis tickets

| ticket | eje | banco | artefacto | estado |
| --- | --- | ---: | --- | --- |
| T31 | capacidad | 1 | [`eje-capacidad-ciego-1-v82.md`](../benchmarks/eje-capacidad-ciego-1-v82.md) | `cerrado` |
| T32 | capacidad | 2 | [`eje-capacidad-ciego-2-v82.md`](../benchmarks/eje-capacidad-ciego-2-v82.md) | `cerrado` |
| T33 | control capacidad | 1 | [`control-negativo-capacidad-v82.md`](../benchmarks/control-negativo-capacidad-v82.md) | `cerrado` |
| T34 | cobertura/coste | 1 | [`eje-cobertura-coste-ciego-1-v82.md`](../benchmarks/eje-cobertura-coste-ciego-1-v82.md) | `cerrado` |
| T35 | cobertura/coste | 2 | [`eje-cobertura-coste-ciego-2-v82.md`](../benchmarks/eje-cobertura-coste-ciego-2-v82.md) | `cerrado` |
| T36 | control cobertura | 1 | [`control-negativo-cobertura-v82.md`](../benchmarks/control-negativo-cobertura-v82.md) | `cerrado` |
| T37 | coherencia | 1 | [`eje-coherencia-ciego-1-v82.md`](../benchmarks/eje-coherencia-ciego-1-v82.md) | `cerrado` |
| T38 | coherencia | 2 | [`eje-coherencia-ciego-2-v82.md`](../benchmarks/eje-coherencia-ciego-2-v82.md) | `cerrado` |
| T39 | control coherencia | 1 | [`control-negativo-coherencia-v82.md`](../benchmarks/control-negativo-coherencia-v82.md) | `cerrado` |
| T40 | versatilidad | 1 | [`eje-versatilidad-ciego-1-v82.md`](../benchmarks/eje-versatilidad-ciego-1-v82.md) | `cerrado` |
| T41 | versatilidad | 2 | [`eje-versatilidad-ciego-2-v82.md`](../benchmarks/eje-versatilidad-ciego-2-v82.md) | `cerrado` |
| T42 | control versatilidad | 1 | [`control-negativo-versatilidad-v82.md`](../benchmarks/control-negativo-versatilidad-v82.md) | `cerrado` |
| T43 | los cuatro juntos | — | [`manifestacion-v82.md`](../benchmarks/manifestacion-v82.md) | `cerrado` |
| T44 | diagnóstico del cuello | — | [`diagnostico-*-v82.md`](diagnostico-capacidad-v82.md) y tres más | `cerrado` |
| T45 | test de cobertura de controles | — | `check-rules.py --solo-control-negativo` | `cerrado` |
| T46 | consolidar la fase | — | este documento | `cerrado` |

## 2 · Las cuatro cifras, en una tabla

| eje | banco 1 (80) | banco 2 (60) | control | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| capacidad | **0,4444** (4 / 5) | **0,5714** (8 / 6) | `efecto real` | `manifiesta parcial` | juez + agregación |
| cobertura/coste | **0,4205** | **0,5207** | `efecto real` | `no manifiesta` | coordinación |
| coherencia | **0,3750** (90 / 240) | **0,3889** (70 / 180) | **`efecto real (negativo)`** | `manifiesta` | — |
| versatilidad | **0,0000** (0 / 2) | **0,0000** (0 / 2) | `fragil` | `no manifiesta` | pool |

## 3 · El criterio del nivel, declarado antes de mirar la cifra

- **`manifiesta`**: los **dos** bancos por encima del empate 0,5, o un eje cuya lectura es la del
  control (coherencia).
- **`manifiesta parcial`**: uno por encima del empate y **la media** por encima de 0,5.
- **`no manifiesta`**: el resto, y siempre el caso de 0 de 2 categorías.

Con los datos de esta ronda: capacidad media **0,5079** → `manifiesta parcial`; cobertura media
**0,4706** → `no manifiesta`. **La diferencia entre los dos ejes no se elige: sale de la aritmética.**

## 4 · El control que hubo que invertir

La versatilidad vale **0,0000**. **Un eje que vale cero no puede caer**, así que un control que
consista en bajar no puede distinguir nada. El control se invierte: `artefacto` solo si el barajado
**sube** más de 0,05; si no, `fragil`. Es el desenlace que se publica.

Y el cuarto desenlace, `efecto real (negativo)`, no estaba en el vocabulario de R75. Hizo falta para un
eje que **manifiesta en contra**: la coherencia real es 0,1458 **peor** que el azar.

## 5 · Lo que la fase 3 **no** resuelve

- **No mejora ningún eje.** Mide. Atacar los cuellos es la fase 4.
- **No da ceguera completa.** Los bancos son ciegos respecto a la **selección**, no respecto a la
  **generación**: las 840 respuestas ya existían. Declarado en el [ADR 0121 §7](../../adr/0121-blind-banks-v82.md).
- **No convierte los dos bancos en independientes en el sentido fuerte.** Comparten generador; lo que
  se demuestra es disyunción (0 tareas, 0 categorías), no independencia de origen.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
.venv/Scripts/python.exe scripts/build-ejes-v82.py
.venv/Scripts/python.exe scripts/build-eje-docs-v82.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```
