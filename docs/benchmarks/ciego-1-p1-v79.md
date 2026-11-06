# Banco ciego 1 · P1: 3 de 50, y el control negativo empata

- **Fecha:** 2026-11-06
- **Tickets:** T23
- **Reglas:** R57, R72 · [ADR 0102](../adr/0102-blind-construction.md)
- **Reproducir:** `python scripts/measure-collective-intelligence.py --formulacion p1 --volcado examples/emergence-blind-1-v79.json --banco-compuesto examples/banco-ciego-1-v79.json --sufijo v79-ciego-1-p1`

## 1 · El instrumento

| pieza | valor |
| --- | --- |
| banco | [`examples/banco-ciego-1-v79.json`](../../examples/banco-ciego-1-v79.json) |
| `sha256` | `69c880a43eee88ab125f32681b3e6b8f72760e2a55047116f5e61eaf89fc61a3` |
| sellado | 15:59:58 del 2026-11-06, **antes** de medir |
| tareas construidas | **98** |
| tareas compuestas reales | **50** (48 descartadas porque una célula sola las resuelve) |
| volcado de respuestas | `examples/emergence-blind-1-v79.json`, 294 filas, 6 células |
| juez | `EmbeddingJudge` · `sentence-transformers/all-MiniLM-L6-v2` |
| umbral de banda | 0,60 |

## 2 · El resultado

| métrica | valor |
| --- | ---: |
| tejido resuelve | **3** de 50 |
| mejor célula resuelve | **0** de 50 |
| **solo el tejido resuelve** | **3** |
| `p` (pares discordantes) | **0,125** |
| control negativo | media 1,5 · **máximo 3** |

**Umbral de R57: `p < 0,05`.** El resultado es `p = 0,125`. **No confirma.**

Y el detalle que remata la lectura: **el control negativo —barajar `requires`— alcanza 3, exactamente
el valor real.** Un instrumento cuyo barajado produce el mismo recuento que la señal no está midiendo
la señal.

## 3 · Por configuración de roles

| configuración | score | resueltas |
| --- | ---: | ---: |
| specialist | **0,0894** | 0 de 50 |
| multipotencial | 0,4415 | 0 de 50 |
| **híbrido** | **0,4658** | **3 de 50** |

El especialista vale 0,0894 porque **solo hay un `Specialist`** y las tareas del banco ciego piden
pares de categorías que casi nunca son `matematicas`+`razonamiento`. Es exactamente la degeneración
que anunciaba R76, confirmada en un banco que no existía cuando se escribió la regla.

## 4 · Comparación con el banco ampliado, sobre la misma formulación

| banco | construido | tareas reales | tejido | célula | `p` | control |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ampliado (v77) | **antes** de saber que el efecto existía | 61 | 7 | 0 | **0,0078** | 3 |
| ciego 1 (v79) | **después**, desde fuente neutral | 50 | 3 | 0 | **0,125** | **3** |

**La diferencia no se explica por el tamaño**, y conviene decirlo con la cuenta hecha: con la tasa del
banco ampliado (`r = 0,1148`), la probabilidad de observar **`≤ 3` aciertos en 50 tareas** es
**`0,159`**. Es decir, **este banco ciego por sí solo NO excluye la tasa del ampliado**: un 3 de 50
es un resultado perfectamente compatible con una tasa del 11,5 %.

Eso es importante y se publica antes de que nadie lo señale: **lo que este banco aporta no es una
tasa distinta, es la ausencia de significación (`p = 0,125`) y un control negativo que empata con la
señal (3 contra 3).** Un banco de 50 tareas tenía potencia 0,31 a `r = 0,08` y 0,63 a `r = 0,1148`
([`banco-v79-potencia.md`](banco-v79-potencia.md)), así que **tampoco podía distinguir mucho más**.

**La conclusión que sí se sostiene:** el efecto no aparece donde se predijo que aparecería, y el
barajado lo reproduce. Lo que no se sostiene es decir que este banco demuestra que la tasa es menor.

## 5 · Lo que este documento NO puede decidir solo

R75 pide dos bancos ciegos. Este es uno. **El veredicto se escribe en
[`veredicto-v79.md`](veredicto-v79.md)**, con los dos. Escribirlo aquí sería elegir el resultado
después de ver un solo banco, que es el error que la ronda investiga.
