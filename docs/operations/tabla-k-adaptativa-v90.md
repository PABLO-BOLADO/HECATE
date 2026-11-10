# La tabla de `k` con la política adaptativa, y su reparto (v90 · T43)

> **Artefacto de T43.** T39 midió la tabla con `k` **fijo**. Este documento pone al lado la fila de
> la política adaptativa —la que decidió T41— con las mismas columnas, y publica **cuántas veces
> consultó cada tamaño**.

## 1 · La tabla, con la fila nueva

| política | resueltas | tokens | tokens / resuelta | componen |
| --- | ---: | ---: | ---: | ---: |
| `k = 1` fijo | 59 | 5 786 | 98,1 | 0 |
| `k = 2` fijo | 63 | 8 615 | 136,7 | 8 |
| `k = 3` fijo | 57 | 13 059 | 229,1 | 29 |
| `k = 6` fijo | 53 | 33 854 | 638,8 | 36 |
| **adaptativa (umbral 0,87)** | **64** | **7 990** | **124,8** | 8 |

La fila adaptativa resuelve **más que cualquier `k` fijo** y gasta **menos que `k = 2` fijo**. Es la
primera fila del repo que mejora las dos columnas a la vez, y por eso el resto del documento es sobre
todo una precaución: **cuánto de esa mejora es de la función**.

## 2 · Cuántas veces consultó cada tamaño

| `k` consultado | tareas | % |
| ---: | ---: | ---: |
| 1 | 49 | 35,0 % |
| 2 | 91 | 65,0 % |

La política **no es `k = 2` disfrazado**: en 49 de 140 tareas se queda en una célula. Tampoco llega
nunca a tres, porque el techo de la función es dos.

## 3 · La comparación honesta, con las dos direcciones

| contra | Δ resueltas | Δ tokens | Δ % |
| --- | ---: | ---: | ---: |
| `k = 3` fijo (el listón que nombra R140) | **+7** | **−5 069** | **−38,8 %** |
| `k = 2` fijo (el techo de la función) | **+1** | **−625** | **−7,3 %** |

**La primera fila no mide la adaptatividad.** `k = 2` fijo también bate a `k = 3` fijo en las dos
columnas (+6 resueltas, −4 444 tokens). Cualquier política que consulte dos células gana contra el
listón de R140, y el mérito es del **tamaño del pool**. Ese mérito es real y se publica en T40; lo
que no se puede hacer es cobrarlo dos veces.

**La segunda fila sí mide la adaptatividad**, y su resultado se parte:

- **+1 tarea** sobre 140 es **exactamente la resolución declarada**. No se afirma como mejora (R126).
- **−7,3 % de tokens** son 625 tokens, muy por encima de la resolución de 1 token. **Sí se afirma.**

## 4 · El reparto por peldaños (T44)

| peldaño | Δ resueltas | Δ tokens |
| --- | ---: | ---: |
| pool de 6 → pool de 2 | **+10** | **−25 239** |
| pool de 2 → función | **+1** | **−625** |

De las **11** tareas que el conjunto gana sobre el pool de seis, **10 son del tamaño del pool y 1 de
la función**. En tokens: de los **25 864** que se ahorran, **25 239 (97,6 %) son del pool** y **625
(2,4 %) de la función**.

Es la respuesta a la pregunta que el §4 del prompt no separaba: **el pool de dos es la mejora; la
adaptatividad es un ajuste del 2 % sobre esa mejora.**

## 5 · Lo que esta tabla NO afirma

- **No afirma** que la adaptatividad mejore la calidad. Las resueltas suben **una** tarea, que es la
  resolución. La única dirección afirmable es el coste.
- **No afirma** que `k = 2` fijo sea peor política. Empata en resueltas dentro de la resolución y
  cuesta un 7,3 % más: en un sistema donde el coste no importe, `k = 2` fijo es más simple y no peor.
- **No afirma** que la política escale a otros bancos. El umbral 0,87 se identificó con estas 140
  tareas y su intersección de dos mitades; no hay una tercera mitad.

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py
```
