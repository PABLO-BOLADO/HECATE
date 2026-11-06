# Banco ciego 2 · P3 (primera frase de cada paso)

- **Fecha:** 2026-11-06 · **Ticket:** T46 · **Regla:** R69
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p3 --volcado examples/emergence-blind-2-v79.json --banco-compuesto examples/banco-ciego-2-v79.json --sufijo v79-ciego-2-p3`

## Resultado

| métrica | P1 (referencia) | **P3** |
| --- | ---: | ---: |
| compuestas reales | 59 | 59 |
| tejido resuelve | 1 | **1** |
| mejor célula | 0 | 0 |
| solo el tejido | 1 | **1** |
| `p` | 0,500 | **0,500** |
| score híbrido | 0,3929 | **0,3981** |
| control negativo (máx) | 1 | **1** |

## Veredicto

**P3 sube 0,0052** sobre P1 — otra vez por debajo de 0,03, y otra vez **con el mismo recuento (1) y el
mismo control negativo (1)**.

**Los dos bancos coinciden en la misma forma:** P3 mejora el score entre 0,001 y 0,005 sin mover el
recuento ni la significación. Una formulación que solo mueve la cuarta cifra decimal del score no es
una formulación nueva; es la misma con menos ruido.
