# Banco ciego 2 · P4 (por paso, eligiendo por confianza)

- **Fecha:** 2026-11-06 · **Ticket:** T48 · **Regla:** R69
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p4 --volcado examples/emergence-blind-2-v79.json --banco-compuesto examples/banco-ciego-2-v79.json --sufijo v79-ciego-2-p4`

## Resultado

| métrica | P1 (referencia) | **P4** |
| --- | ---: | ---: |
| compuestas reales | 59 | 73 |
| tejido resuelve | 1 | **0** |
| mejor célula | 0 | 0 |
| solo el tejido | 1 | **0** |
| `p` | 0,500 | **1,000** |
| score híbrido | 0,3929 | **0,3523** |
| control negativo (máx) | 1 | **1** |

## Veredicto

Mismo patrón que en el banco 1: **P4 = P2** en score (0,3523) y en tareas reales (73).

**Pero aquí hay un detalle único en toda la ronda:** el valor real es **0** y el control negativo
alcanza **1**. Es la única medición de las ocho en la que **el barajado supera al tejido**.

Eso no es un fallo del barajado: es la prueba más limpia de que el recuento está en el nivel del azar.
Cuando el barajado gana, no hay nada que el barajado esté destruyendo.
