# El banco de 49: la única tarea que gana, y por qué ganar por redondeo no es ganar

- **Fecha:** 2026-11-06
- **Ticket:** T13 · Fase 1
- **Regla:** R74 · [ADR 0102](../adr/0102-blind-construction.md)
- **Reproducir:** `python scripts/analyze-bank-genealogy.py`

## 1 · Qué se buscaba

El banco de validación de 49 tareas da `1/49` con `p = 0,50`: una sola tarea donde el tejido supera
a la mejor célula. Si el efecto fuera real, aquí debería haber unas siete. La pregunta de este
ticket: **¿qué tienen en común las tareas que sí cumplen `célula_sola_puede = false` y aun así no
ganan?**

## 2 · La única ganadora

| tarea | tejido | mejor célula | margen | orígenes |
| --- | ---: | ---: | ---: | --- |
| **X-018** | 0,6083 | 0,5954 | **+0,0129** | `r09` + `c09` |

Y las cinco mejores del tejido, para ver la forma de la distribución:

| tarea | tejido | orígenes |
| --- | ---: | --- |
| X-018 | 0,6083 | `r09`, `c09` |
| X-013 | 0,5609 | `m09`, `c09` |
| X-024 | 0,5514 | `h10`, `c10` |
| X-008 | 0,5467 | `d09`, `c09` |
| X-006 | 0,5455 | `d07`, `c07` |

## 3 · El hallazgo incómodo: la ganadora gana por 0,0129

El margen de X-018 es **+0,0129 sobre un umbral de 0,60**. No es una victoria holgada: es una tarea
que cruza el umbral con el tejido (0,6083) y no lo cruza con la mejor célula (0,5954), con una
distancia de trece milésimas.

Compárese con los márgenes del banco ampliado:

| banco | tarea | margen |
| --- | --- | ---: |
| ampliado | X-047 | +0,2545 |
| ampliado | X-039 | +0,1671 |
| ampliado | X-045 | +0,1362 |
| ampliado | X-021 | +0,0901 |
| ampliado | X-075 | +0,0846 |
| ampliado | X-057 | +0,0808 |
| **ampliado** | **X-063** | **+0,0176** |
| **validación** | **X-018** | **+0,0129** |

En el banco ampliado, seis de las siete ganadoras ganan por más de ocho centésimas y **una gana por
0,0176**. En validación, la única ganadora gana por 0,0129. **Las dos victorias más débiles del
proyecto son, precisamente, la séptima del ampliado y la única de validación.**

## 4 · La lectura

Un margen de una centésima sobre un juez de embeddings no distingue «el tejido compuso» de «el juez
redondeó distinto». La tarea X-063 del ampliado gana `0,6099` contra `0,5923`; X-018 gana `0,6083`
contra `0,5954`. Las dos cruzan el umbral por la mínima.

**Si se quitan esas dos victorias marginales, la cuenta queda: ampliado `6` de 61, validación `0` de
49.** El efecto no depende de una tarea en el ampliado, pero en validación **sí**: la única victoria
es la más frágil de todas.

## 5 · Lo que este ticket NO puede decidir

No puede decidir si el efecto es artefacto, porque el banco de 49 **no es independiente**: comparte
las 35 tareas de origen con el de 68 (ver [`sesgo-61-v79.md`](sesgo-61-v79.md)) y usa los números de
tarea 7–11, que el ampliado no toca. Es un banco distinto, pero medido sobre la misma fuente
`judge-tasks.json` y construido **después** de conocer el resultado del ampliado.

Eso lo decide la Fase 2, con bancos ciegos. Este ticket solo aporta la forma del fallo: **cuando el
efecto no aparece, no es porque falten tareas, es porque los márgenes son de centésimas.**
