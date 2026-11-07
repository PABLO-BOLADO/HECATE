# Fase 3 — Medición holística: un eje manifiesta, tres tienen cuello

- **Fecha:** 2026-11-07
- **Fase:** 3 (T37–T48)
- **Reglas:** R78, R79, R80, R81 · [ADR 0109](../adr/0109-holistic-intelligence.md)

## 1 · Los doce tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T37** definir los 4 ejes | `cerrado` | [`inteligencia-holistica-v80.md`](../benchmarks/inteligencia-holistica-v80.md) | 4 métricas, 2 inmunes al umbral |
| **T38** implementar el medidor | `cerrado` | [`measure-holistic-intelligence.py`](../../scripts/measure-holistic-intelligence.py) | cero inferencia nueva |
| **T39** eje de capacidad | `cerrado` | [`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md) | 0 vs 22, `p = 4,77e-07` |
| **T40** eje de cobertura | `cerrado` | [`cobertura-v80.md`](../benchmarks/cobertura-v80.md) | **1,2215** vs 9,6079 tareas/1 000 tok |
| **T41** eje de coherencia | `cerrado` | [`coherencia-v80.md`](../benchmarks/coherencia-v80.md) | **0,5000** vs 0,1667 |
| **T42** eje de versatilidad | `cerrado` | [`versatilidad-v80.md`](../benchmarks/versatilidad-v80.md) | **0** categorías de 2 |
| **T43** banco ciego #1 | `cerrado` | [`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md) | tejido 3/50, célula 0, `p = 0,125` |
| **T44** banco ciego #2 | `cerrado` | ídem | tejido 1/59, célula 0, `p = 0,500` |
| **T45** control negativo | `cerrado` | ídem | empata: **3** y **1** |
| **T46** tareas ganadoras | `cerrado` | ídem | 4 tareas, todas de composición |
| **T47** veredicto por eje | `cerrado` | ídem | 1 manifiesta, 1 parcial, 2 no |
| **T48** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · El resultado de la fase

| eje | nivel | cuello |
| --- | --- | --- |
| capacidad | `manifiesta parcial` | **juez** |
| cobertura | `no manifiesta` | **coordinación** |
| coherencia | **`manifiesta`** | — |
| versatilidad | `no manifiesta` | **pool** |

## 3 · El error de métrica que se corrigió a mitad

La primera versión del eje de cobertura dividía los tokens **de las tareas resueltas**, no los de
todas. Daba **«el tejido gana»** (43,80 contra 104,08) y era **falso**: premiaba fallar barato.

Con el denominador correcto el resultado se invierte: **1,2215 contra 9,6079**, el router gana 7,87×.
**La corrección se publica** en [`cobertura-v80.md`](../benchmarks/cobertura-v80.md) §1 con las dos
versiones y el motivo.

## 4 · Lo que la fase dice de la ronda

**Un eje manifiesta.** No es poco: la coherencia pasa de 0,167 —router— a 0,5 —tejido— y eso no lo
puede producir un juez generoso, porque es aritmética del sistema.

**Tres no manifiestan, y cada uno con nombre.** Un eje sin cifra sería una opinión; un eje con cuello
es un plan.
