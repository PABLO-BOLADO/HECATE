# Cinco hipótesis del no-efecto, cada una con umbral y criterio de falsación

- **Fecha:** 2026-11-06
- **Ticket:** T14 · Fase 1
- **Regla:** R12 · [ADR 0104](../adr/0104-fragile-or-artifact.md)

## 1 · Por qué cinco y no una

El efecto de banda 0,60 aparece en el banco ampliado y no en validación. Hay cinco explicaciones
compatibles con los datos, y **cada una predice algo distinto**. Elegir una sin medirla sería
sustituir un resultado por una opinión. La tabla fija el umbral **antes** de medir.

## 2 · Las cinco

| # | hipótesis | predicción medible | umbral de falsación | coste |
| --- | --- | --- | --- | --- |
| **H1** | **Sesgo de construcción**: el banco de 61 se generó con «aspecto parecido» al de 40 | los pares del 61 contienen los del 40 | **contención ≥ 90 %** de los pares | S |
| **H2** | **Baja potencia**: 40 y 49 tareas no distinguen efecto de ruido | la potencia a `r = 0,08` es `> 0,80` | **potencia ≥ 0,80** con el tamaño observado | S |
| **H3** | **El pool no tiene material compositivo**: ninguna formulación salva un pool sin especialistas | P2 mejora P1 sobre las mismas tareas | **`score(P2) > score(P1) + 0,03`** | M |
| **H4** | **Composición real pero no medida**: la concatenación (P1) destruye el efecto | existe alguna formulación con `p < 0,05` en banco ciego | **`p < 0,05` en los dos bancos ciegos** | L |
| **H5** | **El juez no captura composición**: `EmbeddingJudge` a 0,60 mide paráfrasis, no composición | el control negativo (barajar `requires`) **no** baja el resultado | **el barajado baja `p` a `> 0,05`** | M |

## 3 · Qué predice cada una, y qué la separa de las demás

**H1 y H2 son excluyentes para explicar la falta de reproducción.** Si H1 es cierta, los bancos no
son independientes y el efecto nunca se replicó. Si H2 es cierta, los bancos son independientes y el
fallo es de tamaño muestral. Los dos pueden ser ciertos a la vez, y entonces la respuesta es «las dos
cosas», que es distinto de cualquiera de las dos por separado.

**H3 y H4 son excluyentes entre sí.** Si el pool no tiene material compositivo (H3), ninguna
formulación puede ganar: componer textos que no componen sigue sin componer. Si la composición es
real (H4), alguna formulación tiene que ganar en banco ciego. **P2 contra P1 sobre las mismas tareas
separa las dos**: P2 ya midió peor que P1 (`0,4061` contra `0,4590` en las mismas 61 tareas), lo que
es evidencia a favor de H3 y en contra de H4.

**H5 es ortogonal.** Puede ser cierta con cualquiera de las otras cuatro. Si el juez mide paráfrasis,
todo el resto de la tabla mide la cosa equivocada, y el control negativo es lo que lo detecta.

## 4 · El orden de ataque, por coste

| orden | hipótesis | por qué primero |
| ---: | --- | --- |
| 1 | **H1** | ya está medida: `analyze-bank-genealogy.py`, coste cero |
| 2 | **H2** | ya está medida: `statistical-power.py`, coste cero |
| 3 | **H5** | `measure-collective-intelligence.py` ya baraja `requires`; coste bajo |
| 4 | **H3** | P2 contra P1 ya está medido sobre las mismas 61 tareas |
| 5 | **H4** | exige bancos ciegos: es la Fase 2, coste alto |

**Tres de las cinco ya tienen cifra.** Eso es el objeto de T15: no hay que medir nada nuevo para
descartar el terreno, solo leer lo que ya está medido con el criterio que se acaba de fijar.

## 5 · Lo que queda prohibido

- **No se re-mide** lo ya falsado (R14). El banco de 61 y el de 49 no se vuelven a medir.
- **No se cambia un umbral** después de ver la cifra. Los cinco umbrales de la tabla §2 se fijan aquí.
- **No se declara «frontera»** como resultado (R59, R75). O `p < 0,05` en los dos bancos ciegos, o no.
