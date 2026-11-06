# Banco ciego 1 · P4 (por paso, eligiendo por confianza)

- **Fecha:** 2026-11-06 · **Ticket:** T47 · **Regla:** R69
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p4 --volcado examples/emergence-blind-1-v79.json --banco-compuesto examples/banco-ciego-1-v79.json --sufijo v79-ciego-1-p4`

## Resultado

| métrica | P1 (referencia) | **P4** |
| --- | ---: | ---: |
| compuestas reales | 50 | 66 |
| tejido resuelve | 3 | **0** |
| mejor célula | 0 | 0 |
| solo el tejido | 3 | **0** |
| `p` | 0,125 | **1,000** |
| score híbrido | 0,4658 | **0,3985** |
| control negativo (máx) | 3 | 0 |

## Veredicto

**P4 da exactamente lo mismo que P2**: 0 de 66, score `0,3985`, control negativo 0.

**Y no es una coincidencia de medición: es que P4 delega en P2.** La única diferencia declarada
—elegir la respuesta por confianza en vez de por orden— **no cambia ni una tarea** en este banco.

**Publicarlo como una formulación distinta sería inflar el recuento de intentos.** Se publica como lo
que es: una segunda etiqueta sobre la misma medida. Que la elección por confianza no mueva nada es, en
sí, un dato: **la `confianza` que `llama-server` devuelve con `logprobs` no ordena las respuestas de
forma distinta al orden de llegada en estas dos tareas por paso.**
