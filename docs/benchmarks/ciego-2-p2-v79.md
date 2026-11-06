# Banco ciego 2 · P2 (composición por paso)

- **Fecha:** 2026-11-06 · **Ticket:** T44 · **Regla:** R69
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p2 --volcado examples/emergence-blind-2-v79.json --banco-compuesto examples/banco-ciego-2-v79.json --sufijo v79-ciego-2-p2`

## Resultado

| métrica | P1 (referencia) | **P2** |
| --- | ---: | ---: |
| compuestas reales | 59 | **73** |
| tejido resuelve | 1 | **1** |
| mejor célula | 0 | 0 |
| solo el tejido | 1 | **1** |
| `p` | 0,500 | **0,500** |
| score híbrido | 0,3929 | **0,3523** |
| control negativo (máx) | 1 | **1** |

## Veredicto

**Criterio de R69: `score(P2) > score(P1) + 0,03`.** P2 da `0,3523` y P1 `0,3929`: **P2 es peor por
0,0406**. **Hipótesis falsada también en el segundo banco.**

Y el detalle que decide: **P2 no mueve el recuento (1 sigue siendo 1) pero sí el control negativo, que
también llega a 1.** Un cambio de formulación que no separa señal de barajado no ha cambiado el
instrumento, solo el texto.
