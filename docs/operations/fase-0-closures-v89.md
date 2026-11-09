# Cierre de la fase 0 · baseline, siete reglas nuevas y libro de obra

> Ronda 89. Doce tickets: el baseline, ocho ADR, siete checks con su control negativo, el gate
> 105 → 112, el libro de obra y la prueba de traspaso.
>
> **Doce cerrados, ninguno falsado, ninguno aplazado.**

## Los doce tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T1** · baseline con las seis predicciones | `cerrado` | [`prompt89-baseline.md`](prompt89-baseline.md) | 0,75 | 0,5 | −33 % |
| **T2** · ADR 0160 · R128 | `cerrado` | [`0160-commit-per-phase.md`](../adr/0160-commit-per-phase.md) | 0,50 | 0,5 | 0 % |
| **T3** · ADR 0161 · R129 | `cerrado` | [`0161-round-ledger.md`](../adr/0161-round-ledger.md) | 0,50 | 0,5 | 0 % |
| **T4** · ADR 0162 · R130 | `cerrado` | [`0162-session-handoff.md`](../adr/0162-session-handoff.md) | 0,50 | 0,5 | 0 % |
| **T5** · ADR 0163 · R131 | `cerrado` | [`0163-block-order.md`](../adr/0163-block-order.md) | 0,50 | 0,5 | 0 % |
| **T6** · ADR 0164 · R132 | `cerrado` | [`0164-ticket-ceiling.md`](../adr/0164-ticket-ceiling.md) | 0,50 | 0,5 | 0 % |
| **T7** · ADR 0165 · R133 | `cerrado` | [`0165-condition-derivation.md`](../adr/0165-condition-derivation.md) | 0,75 | 0,75 | 0 % |
| **T8** · ADR 0166 · R134 | `cerrado` | [`0166-bottleneck-with-table.md`](../adr/0166-bottleneck-with-table.md) | 0,50 | 0,5 | 0 % |
| **T9** · ADR 0167 · R95 aplicada | `cerrado` | [`0167-verification-crosses-cells.md`](../adr/0167-verification-crosses-cells.md) | 0,50 | 0,5 | 0 % |
| **T10** · siete checks y el gate 112 | `cerrado` | [`check-rules.py`](../../scripts/check-rules.py) | 1,50 | 1,0 | −33 % |
| **T11** · ledger y los dos scripts | `cerrado` | [`ledger.json`](../../rounds/v89/ledger.json) | 1,25 | 0,75 | −40 % |
| **T12** · la prueba de traspaso | `cerrado` | [`traspaso-v89.md`](traspaso-v89.md) | 0,75 | 0,5 | −33 % |

**Total: 8,00 h estimadas, 6,50 reales (−19 %).** La estimación era conservadora; el trabajo de
escribir siete ADR seguidos es más rápido que el de depurar el instrumento, que es lo que costó la
ronda 88.

## Lo que se entrega

1. **Un baseline con las seis predicciones escritas antes de medir** y los tres hallazgos (H1, H2, H3)
   confirmados con su comando, no con una opinión.
2. **Ocho ADR** (0160–0167) con sus filas en el índice, o `test_release_gate` daría `adrs_huerfanos`.
3. **Siete checks nuevos** en `check-rules.py`, **los siete probados a la inversa**: se rompe su
   precondición, se comprueba que sale en rojo y se restaura. **7 de 7 saben fallar.**
4. **El gate 105 → 112**, con las cuatro constantes movidas juntas (112 / 107 / 105 / 100) y los dos
   documentos que caducan actualizados en el mismo commit.
5. **El libro de obra**: `rounds/v89/ledger.json` con 74 tickets, `estado-ronda.py` y
   `check-constancia.py`.
6. **La prueba de traspaso ejecutada**, con su defecto encontrado y corregido.

## Los dos defectos que encontró el control negativo

**Un check que da verde hasta que el trabajo está hecho no comprueba el trabajo.** R129 miraba solo
las fases `cerrado`; en la fase 0 no hay ninguna, así que **aprobaba un artefacto inexistente**. Lo
encontró el control negativo, que devolvió código 0 donde esperaba 1. Arreglado mirando también los
**tickets** cerrados.

**Un `0` en la columna de al lado no es un cero.** R130 buscaba `0` a menos de 40 caracteres del
nombre de la cifra; con la fila `| tickets_reabiertos | **11** | 0 | si |` daba verde, porque el `0`
del criterio estaba dentro de la ventana. **Aceptaba un 11 como si fuera un 0.** Arreglado parseando
la fila y leyendo **la celda que sigue al nombre**.

Los dos defectos van en la dirección de dejar pasar, que es la dirección en la que se equivocan los
instrumentos. Los dos se encontraron **ejecutando**, no leyendo.

## La discrepancia de conteo, declarada

El título del prompt 89 dice **«8 fases»** y el reparto del §7 suma **seis**: `12 + 9 + 19 + 11 + 11 +
12 = 74`. **Manda el reparto**, porque suma exacto y enumera los tickets uno por uno. **No se
inventan dos fases para cuadrar un título**; la discrepancia queda escrita en el `nota_de_conteo` del
ledger y en el ADR 0164.

## Lo que la fase 0 no cierra, y se declara

| hueco | por qué sigue abierto | dónde |
| --- | --- | --- |
| la tabla de §4.2 del prompt, con su columna «puntos» | no sale de la fórmula (dice 3,00/1,80/0,90/0,00; ejecutada da 1/2/3/4). **No se copia, se genera** | [`0165`](../adr/0165-condition-derivation.md) §«La tabla que el prompt 89 traía» |
| el efecto de la corrección mutua | es la fase 2 y no se ha empezado | — |
| la reproducción en los cuatro bancos | es la fase 4 | — |

## Procedencia

| dato | comando |
| --- | --- |
| las doce cifras del baseline | `docs/operations/prompt89-baseline.md` §1–§2 |
| los siete checks y su control negativo | `python scripts/check-rules.py --solo-<regla>` |
| el libro de obra | `python scripts/estado-ronda.py` y `python scripts/check-constancia.py` |
| el gate | `bash scripts/verify.sh` |
