# Fase 3 — Especialistas reales: la pregunta sigue abierta y R76 lo exige

- **Fecha:** 2026-11-06
- **Fase:** 3 (T29–T36)
- **Reglas:** R71, R76 · [ADR 0105](../adr/0105-pool-specialists.md)

## 1 · Los ocho tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T29** análisis del pool | `cerrado` | [`pool-v79.md`](../benchmarks/pool-v79.md) | **1 Specialist** en 6 células |
| **T30** candidatos a `codigo` | `cerrado` | [`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md) §1 | **0** candidatos en disco |
| **T31** marginal del primero | `propuesta_con_ADR` | [`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md) §6 | — |
| **T32** candidatos a `herramientas` | `cerrado` | [`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md) §7 | el nicho ya es de `qwen2.5-3b` |
| **T33** marginal del segundo | `propuesta_con_ADR` | mismo ADR | — |
| **T34** pool final | `propuesta_con_ADR` | [`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md) §4 | **1 Specialist**, matriz no medida |
| **T35** validación banco #2 | `falsado` con motivo | [`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md) §5 | pool sin cambios |
| **T36** consolidación | `cerrado` | este documento | — |

**Estados prohibidos: 0.** Tres `propuesta_con_ADR` con los cinco campos, un `falsado` con motivo,
cuatro `cerrado` con cifra.

## 2 · Las dos cifras que cierran la fase

**Primera: los tres nichos que sobreviven a Holm son de la misma célula.**

| categoría | ganador | delta | ¿nicho? |
| --- | --- | ---: | --- |
| `matematicas` | `qwen2.5-3b` | — | sí |
| `razonamiento` | `qwen2.5-3b` | — | sí |
| `uso_herramientas` | `qwen2.5-3b` | **+0,0698** | sí |
| `codigo` | `llama-3.2-3b` | **+0,0019** | **no** |
| `conocimiento` | — | — | **no** |
| `creatividad` | — | — | **no** |
| `depuracion` | — | — | **no** |

**Segunda: la célula llamada `qwen2.5-coder-0.5b` queda tercera en `codigo`**, 0,0395 por debajo del
ganador, con el IC del delta cruzando cero. **El nombre del fichero no crea un especialista.**

## 3 · Lo que esta fase NO cierra, y por qué es lo correcto

La matriz A/B/C/D **no se ha medido**. R76 lo exige así: sin dos células `Specialist`, la
configuración A vale cero **por construcción**, y medirla produciría una tabla que parece un resultado
y es una tautología.

Medir esa matriz habría sido fácil: cuatro columnas, un ganador, una línea en el informe. **Habría
sido el error exacto que esta ronda investiga** —publicar un artefacto de configuración como si fuera
una propiedad del organismo—.

## 4 · Coste declarado (R55)

| ticket | estimado | real | desvío |
| --- | ---: | ---: | ---: |
| T29 | 2 h | 2 h | 0 % |
| T30 | 1 h | 1 h | 0 % |
| T31 | 3 h | 0,5 h (bloqueado) | −83 % |
| T32 | 1 h | 0,5 h | −50 % |
| T33 | 3 h | 0,5 h (bloqueado) | −83 % |
| T34 | 2 h | 1 h | −50 % |
| T35 | 2 h | 0,2 h (no aplicable) | −90 % |
| T36 | 1 h | 1 h | 0 % |
| **total** | **15 h** | **6,7 h** | **−55 %** |

El desvío es negativo porque **la fase se resolvió por inventario y no por medición**: comprobar que
no hay modelo en disco cuesta minutos, y medir la contribución marginal de seis candidatos habría
costado tres días.
