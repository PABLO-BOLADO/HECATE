# La tabla por `k`: cuántas células se consultan, con el coste al lado (v90 · T39)

> **Artefacto de T39.** La curva del pool se midió en la ronda 89 con **seis** células y una sola
> pregunta: *cuánto aporta cada una*. Esta tabla responde a la pregunta que faltaba: **cuántas**.
>
> Cero generaciones nuevas (R124). Todo sale de `examples/emergence-raw-v2.json`, que guarda las
> **840 respuestas** (140 tareas × 6 células) con su confianza declarada y sus tokens.

## 1 · Antes de la tabla: el comparador se reproduce

Un tabla por `k` construida con un comparador distinto del que midió el pool no sería comparable con
nada. Así que lo primero que hace el medidor no es medir: es **recalcular el pool de seis** y exigir
que coincida con lo que la ronda 89 publicó.

| campo de `pool_completo` | publicado (r89) | recalculado (v90) | |
| --- | ---: | ---: | --- |
| `seleccion` | 60 | 60 | ✔ |
| `verificacion` | 53 | 53 | ✔ |
| `tokens` | 33 854 | 33 854 | ✔ |

Los tres coinciden al entero. Si no coincidieran, el medidor **se para** en vez de publicar una
tabla que no se puede comparar.

## 2 · La tabla

`resueltas` cuenta las tareas cuya respuesta **compuesta** pasa el comparador, con
`verificacion_cruzada` como método (ADR 0167). `tokens` es lo que **consumen** las células
consultadas, incluidas las respuestas que se descartan. Orden de consulta: el ranking por aciertos en
solitario de la ronda 89 (`llama-3.2-3b`, `qwen2.5-3b`, `qwen2.5-0.5b`, `qwen2.5-coder-0.5b`,
`smollm2-360m`, `smollm2-135m`).

| `k` | resueltas | tokens | tokens / resuelta | componen |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 59 | 5 786 | 98,1 | 0 |
| **2** | **63** | **8 615** | **136,7** | 8 |
| 3 | 57 | 13 059 | 229,1 | 29 |
| 4 | 57 | 17 353 | 304,4 | 32 |
| 5 | 58 | 23 236 | 400,6 | 31 |
| 6 | 53 | 33 854 | 638,8 | 36 |

## 3 · Lo que la tabla dice, y lo que no

**Dice** que el máximo está en **dos** células y que a partir de ahí la curva **baja**: 63 resueltas
con dos, 57 con tres, 53 con seis. La tercera célula cuesta **4 444 tokens más** y devuelve **seis
tareas menos**.

**Dice** también que `componen` sube monótonamente mientras las resueltas bajan: de 8 a 36. Es la
trampa que esta ronda documenta en otros dos sitios (P3 y el `componen` de la célula de 1,5 B).
**Componer no es acertar**, y aquí se ve en la misma tabla: el pool que más compone es el que menos
resuelve.

**No dice** que dos células sean la política. Es una constante: `k = 2` para todas las tareas. La
política es lo que mide T41–T44, y su listón es exactamente esta fila.

## 4 · La resolución de la tabla (R126)

| magnitud | resolución | por qué |
| --- | --- | --- |
| `resueltas` | **1 tarea** | recuento sobre 140; una diferencia de 1 está en el borde |
| `tokens` | **1 token** | recuento exacto, no una media |
| `k` | **1 célula** | la tabla recorre todos los valores enteros de 1 a 6 |

Con `n = 140`, la diferencia entre `k = 2` (63) y `k = 3` (57) son **6 tareas** y sí está por encima
de la resolución. La diferencia entre `k = 3` (57) y `k = 4` (57) es **cero** y no se afirma nada
sobre ella.

## 5 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py
```

Escribe `examples/consulta-adaptativa-v90.json` y, antes de escribir nada, comprueba los tres campos
del pool de seis.
