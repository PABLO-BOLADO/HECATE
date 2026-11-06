# Banco ciego 2 · P1: 1 de 59, y el barajado vuelve a empatar

- **Fecha:** 2026-11-06
- **Ticket:** T24
- **Reglas:** R57, R72 · [ADR 0102](../adr/0102-blind-construction.md)
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p1 --volcado examples/emergence-blind-2-v79.json --banco-compuesto examples/banco-ciego-2-v79.json --sufijo v79-ciego-2-p1`

## 1 · El instrumento

| pieza | valor |
| --- | --- |
| banco | [`examples/banco-ciego-2-v79.json`](../../examples/banco-ciego-2-v79.json) |
| `sha256` | `32330d9a91bc811976fc3401ac8aa43471f601745f6049bddc5607667bf422c6` |
| sellado | 15:59:58 del 2026-11-06, **antes** de medir |
| fuente | `temas-b.json`, dominio **tecnología y deporte** (distinto del banco 1) |
| tareas construidas | **98** |
| tareas compuestas reales | **59** (39 descartadas) |
| volcado | `examples/emergence-blind-2-v79.json`, 294 filas, 6 células |

## 2 · El resultado

| métrica | valor |
| --- | ---: |
| tejido resuelve | **1** de 59 |
| mejor célula resuelve | **0** de 59 |
| **solo el tejido resuelve** | **1** |
| `p` | **0,500** |
| control negativo | media 0,15 · **máximo 1** |

**`p = 0,50`.** El banco ciego 2 no confirma, igual que el 1.

## 3 · Por configuración de roles

| configuración | score | resueltas |
| --- | ---: | ---: |
| specialist | **0,0850** | 0 de 59 |
| multipotencial | 0,3736 | 0 de 59 |
| **híbrido** | **0,3929** | **1 de 59** |

El especialista vuelve a valer ~0,085: **una sola célula `Specialist`**, y el banco pide pares de
categorías que casi nunca son su nicho. La degeneración que R76 anunciaba se repite en un banco
distinto.

## 4 · Los dos bancos ciegos, uno al lado del otro

| | ciego 1 | ciego 2 |
| --- | ---: | ---: |
| fuente | vida cotidiana | tecnología y deporte |
| tareas reales | 50 | 59 |
| tejido | 3 | 1 |
| célula | 0 | 0 |
| `p` | 0,125 | **0,500** |
| control negativo | máx **3** | máx **1** |
| **¿el barajado alcanza la señal?** | **sí, 3 = 3** | **sí, 1 = 1** |

**Los dos bancos coinciden en lo único en que podían coincidir sin el efecto: en que el barajado
reproduce el resultado.** Eso no es evidencia de un efecto pequeño; es evidencia de que el
instrumento no distingue.

## 5 · Por qué este banco importa aunque su cifra sea más baja

El banco 1 dio 3 y podía leerse como «hay algo, pero con poca potencia». El banco 2 da **1**, y con
`N = 59` la potencia a `r = 0,08` es 0,53. Un 1 de 59 con un control negativo que también da 1 **no
admite la lectura de «efecto pequeño»**: admite la de «el barajado produce lo mismo».

Es exactamente la distinción que R75 obliga a hacer y que las cuatro rondas anteriores evitaron
publicando solo el banco ampliado.
