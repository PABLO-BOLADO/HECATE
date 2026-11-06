# Banco ciego 1 · P2 (composición por paso)

- **Fecha:** 2026-11-06 · **Ticket:** T43 · **Regla:** R69
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p2 --volcado examples/emergence-blind-1-v79.json --banco-compuesto examples/banco-ciego-1-v79.json --sufijo v79-ciego-1-p2`

## Resultado

| métrica | P1 (referencia) | **P2** |
| --- | ---: | ---: |
| compuestas reales | 50 | **66** |
| tejido resuelve | 3 | **0** |
| mejor célula | 0 | 0 |
| solo el tejido | 3 | **0** |
| `p` | 0,125 | **1,000** |
| score híbrido | 0,4658 | **0,3985** |
| control negativo (máx) | 3 | 0 |

## Veredicto

**Criterio de R69: `score(P2) > score(P1) + 0,03`.** P2 da `0,3985` y P1 `0,4658`: **P2 es peor por
0,0673**, no mejor. **Hipótesis falsada.**

P2 conserva más tareas como compuestas (66 contra 50) y aun así resuelve **cero**. Es decir: al
descartar menos tareas fáciles, el conjunto se llena de tareas donde el tejido tampoco llega.
