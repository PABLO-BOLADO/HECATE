# ADR 0132 · R100 · La verificación ya es factual al 100 %; lo que faltaba es desagregarla por tipo

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R84, R96, R100
- **Refuerza**: [`0128-judge-correction-vs-agreement.md`](0128-judge-correction-vs-agreement.md)
- **Ticket**: T3 de la ronda 84

## 1 · La premisa, y su medición

La ronda 84 declara: «**la síntesis es factual solo para números**; `consenso_numerico` funciona para
números (38,8 %) y `union_corroborada` para no numéricas no compone (30,0 %)».

**Son dos afirmaciones distintas y hay que separarlas:**

| afirmación | veredicto | evidencia |
| --- | --- | --- |
| **el juez** sólo verifica números | **`falsado`** | **100 %** de las 140 tareas se puntúan por una vía que verifica el hecho: 51 exactas, 89 por contención, **0 por coseno** |
| **la agregación** sólo compone números | **`confirmado`** | `consenso_numerico` compone en `matematicas` 18/18 y en `depuracion` **0/4** |

**El juez no es el cuello. La agregación sí, y por el motivo que fija el ADR 0131: agrupa por la última
cifra, así que sólo puede agrupar donde hay cifra.**

## 2 · La medición por tipo, que es lo que R100 aporta

| categoría | tareas | componen | aciertan | % |
| --- | ---: | ---: | ---: | ---: |
| `matematicas` | 20 | 18 | **18** | **100,0 %** |
| `uso_herramientas` | 20 | 9 | 7 | 77,8 % |
| `conocimiento` | 20 | 6 | 4 | 66,7 % |
| `razonamiento` | 20 | 3 | 2 | 66,7 % |
| `codigo` | 20 | 4 | 2 | 50,0 % |
| `creatividad` | 20 | **0** | — | — |
| `depuracion` | 20 | 4 | **0** | **0,0 %** |

**Es la primera desagregación por categoría que el proyecto publica de este eje.** Y dice algo que
ninguna cifra agregada decía: hay **dos categorías donde la composición no acierta nunca** —
`depuracion` y `creatividad` — y una donde no llega a ejecutarse.

## 3 · La regla

**R100 · La verificación y la composición se miden y se publican por tipo de tarea, no sólo en total.**

1. **La verificación del juez se desglosa por vía** (`exacta`, `contencion`, `coseno`, `sin_referencia`)
   y por categoría. Un total del 100 % puede esconder una categoría al 0 %.
2. **La composición se desglosa por categoría** y publica, además del acierto, **cuántas tareas de la
   categoría alcanza a tocar**.
3. **Una categoría con cero composiciones no se cuenta como «no mejora»: se cuenta como «no llega»**, y
   son dos hallazgos distintos con planes distintos.

## 4 · Lo que este ADR prohíbe

- **Prohibido tocar el juez** para «añadir verificación por tipo». Ya verifica el 100 %, y R97 prohíbe
  mover piezas que funcionan antes de cerrar el diagnóstico.
- **Prohibido publicar el acierto de la composición sin el número de tareas que alcanza.** Un 100 % de
  acierto sobre 4 tareas no vale lo mismo que sobre 18.
- **Prohibido tratar `creatividad` como un fallo de la síntesis.** Ahí no hay ni una composición: el
  problema es que no hay nada que agrupar, no que se agrupe mal.
