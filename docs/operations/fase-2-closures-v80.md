# Fase 2 — Pool: no se arregla, se mide su aprovechamiento

- **Fecha:** 2026-11-07
- **Fase:** 2 (T29–T36)
- **Reglas:** R64, R71, R76, R80, R82 · [ADR 0105](../adr/0105-pool-specialists.md)

## 1 · Los ocho tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T29** análisis del pool | `cerrado` | [`pool-v80.md`](../benchmarks/pool-v80.md) | **1 Specialist** de 6 |
| **T30** candidatos a `codigo` | `cerrado` | ídem §3 | 0 cumplen R71 |
| **T31** marginal del primero | `propuesta_con_ADR` | ídem §6 | falta modelo en disco |
| **T32** candidatos a `herramientas` | `cerrado` | ídem §3 | el nicho ya es de `qwen2.5-3b` |
| **T33** marginal del segundo | `propuesta_con_ADR` | ídem §6 | ídem |
| **T34** pool final | `propuesta_con_ADR` | ídem §2 | **1 Specialist**, matriz no medida |
| **T35** validación banco #2 | `falsado` con motivo | ídem §5 | el pool **no cambió**, y se dice |
| **T36** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · La decisión de la fase

**No se añade ninguna célula.** Las tres razones, medidas:

1. **Ningún candidato cumple R71**: `qwen2.5-coder-0.5b` da **−0,0395** en `codigo` (3.º), y
   `llama-3.2-3b` da **+0,0019** con el IC cruzando cero.
2. **Una célula sin nicho empeora la coherencia**: el denominador sube de 6 a 7 y el numerador no.
3. **No hay modelo candidato en disco**: los 6 GGUF ya están en el arnés.

**Lo que sí cambia es cuántas se consultan**, y eso es lo que mueve la coherencia de 0,167 a 0,5.

## 3 · El resultado que la fase entrega

| configuración | consultadas | coherencia | nivel R80 |
| --- | ---: | ---: | --- |
| router | 1 | 0,1667 | router |
| composición | 2 | 0,3333 | parcial |
| **consenso** | **3** | **0,5000** | **manifiesta** |

## 4 · Lo que la fase **no** consigue

**La versatilidad sigue en 0 categorías ganadas.** Con un solo especialista, el consenso solo puede
promediar cinco células que no ganan en nada. El cuello es el pool, y está declarado.

**Y no se finge que el pool sea el problema único**: en `matematicas` el tejido saca 0,30 frente a
0,80 de la mejor célula, lo que dice que el medoide **arrastra hacia abajo** cuando una célula es muy
superior. Ese es el cuello de coordinación, no el de pool.
