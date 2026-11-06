# Banco ciego 1 · P3 (primera frase de cada paso)

- **Fecha:** 2026-11-06 · **Ticket:** T45 · **Regla:** R69
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p3 --volcado examples/emergence-blind-1-v79.json --banco-compuesto examples/banco-ciego-1-v79.json --sufijo v79-ciego-1-p3`

## Resultado

| métrica | P1 (referencia) | **P3** |
| --- | ---: | ---: |
| compuestas reales | 50 | 48 |
| tejido resuelve | 3 | **3** |
| mejor célula | 0 | 0 |
| solo el tejido | 3 | **3** |
| `p` | 0,125 | **0,125** |
| score híbrido | 0,4658 | **0,4670** |
| control negativo (máx) | 3 | **3** |

## Veredicto

**P3 empata con P1**: `0,4670` contra `0,4658`, una diferencia de **+0,0012**, muy por debajo del
`+0,03` que R69 exige. Y **`p = 0,125` en las dos**: la formulación no cambia la significación.

**El detalle que impide leerlo como mejora:** P3 recorta el texto a la primera frase de cada paso, lo
que debería *quitar* información. Aun así el score **sube 0,0012** — porque recorta también el ruido
que el juez penalizaba. Eso es una propiedad del juez, no de la composición.
