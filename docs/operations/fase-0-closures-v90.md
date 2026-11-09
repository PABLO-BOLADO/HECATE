# Acta de la fase 0 · Baseline, la regla y el tablero ordenado (T1–T10)

- **Ronda**: 90
- **Fase**: 0 de 8
- **Tickets**: 10 (T1–T10), todos `cerrado`
- **Estimado**: 7 h · **Real**: 2,5 h (la sesión es más corta porque la mayor parte del trabajo es
  escribir la regla, no medir)

## Lo que se hizo

Abrir la ronda con la cifra delante y **el defecto nombrado con su fichero**, no con una opinión.
La fase no mide nada nuevo: prepara las siete reglas que impiden que el defecto vuelva y deja el
libro de obra que permite reanudar.

## Los artefactos, uno por uno

| ticket | estado | artefacto | qué es | est. h | desvío |
| --- | --- | --- | --- | ---: | ---: |
| **T1** · baseline y siete predicciones | `cerrado` | [`prompt90-baseline.md`](prompt90-baseline.md) | doce cifras, los cuatro hallazgos, P1–P7 escritas antes de medir | 0,75 | −33 % |
| **T2** · R136, ningún instrumento retirado | `cerrado` | [`0174-no-retired-instrument.md`](../adr/0174-no-retired-instrument.md) | el hallazgo, los 0,25 de peso y el campo `fuente_retirada` | 0,50 | 0 % |
| **T3** · R135 y R137, el tablero | `cerrado` | [`0175-board-ordering.md`](../adr/0175-board-ordering.md) | el producto margen × antigüedad y por qué el margen solo falla | 0,50 | 0 % |
| **T4** · R138, la frontera con R14 | `cerrado` | [`0176-instrument-change.md`](../adr/0176-instrument-change.md) | qué es falsación y qué es medición con instrumento roto | 0,50 | 0 % |
| **T5** · R139 y R140 | `cerrado` | [`0177-adaptive-consultation.md`](../adr/0177-adaptive-consultation.md) | latencia con rango y la consulta que decide el tejido | 0,50 | 0 % |
| **T6** · R141, el hardware con cifra | `cerrado` | [`0178-hardware-decision.md`](../adr/0178-hardware-decision.md) | las cuatro tablas y el límite de lo que el hardware no arregla | 0,50 | 0 % |
| **T7** · los cuatro campos por ítem | `cerrado` | [`compute-capacity.py`](../../scripts/compute-capacity.py) | `PROCEDENCIA` con 25 entradas, 7 con `retirada` | 1,50 | 0 % |
| **T8** · siete reglas y la puerta 120 | `cerrado` | [`verify.md`](../verify.md) | `check-rules.py` y `verify.sh` 113 → **120** | 1,50 | 0 % |
| **T9** · libro de obra | `cerrado` | [`ledger.json`](../../rounds/v90/ledger.json) | 78 tickets, 8 fases, `estado-ronda.py` apuntando a v90 | 0,50 | 0 % |
| **T10** · prueba de traspaso | `cerrado` | [`traspaso-v90.md`](traspaso-v90.md) | cortar y reanudar: 0 repetidos, 0 saltados | 0,50 | 0 % |

## Los cinco hallazgos, con su cifra

| hallazgo | qué | cifra |
| --- | --- | --- |
| **H1** | la cabecera de `policies-ab-v39.json` declara el juez de embeddings y tiempos «NO repetida» | 3 ítems, 0,13 de peso |
| **H2** | `intelligence-scaling.json` declara **el mismo juez** | +4 ítems → **0,25 de peso, +9,72 de margen** |
| **H3** | el pool de 2 acierta más y cuesta menos | 63 vs 60 aciertos, **3,93×** menos tokens |
| **N1** | la versatilidad 0,2000 de la ronda 89 **no está cableada** | ítem aporta 0,00 donde el enunciado supone 0,40 |
| **N5** | **las cifras del loro del ADR 0033 no son del juez de embeddings** | son de `MockEvaluator`: 140/140 y `R²` 0,9076; el de embeddings dio **0 de 140** y `R²` 0,0372 |

### N5, y por qué se corrige antes de publicar

El §0.1 del prompt atribuye al juez de embeddings el loro que ganaba 140 de 140 tareas. **El ADR 0033
declara en su cabecera que midió `MockEvaluator`**, y el ADR 0034 publica la tabla de los cuatro
candidatos: `EmbeddingJudge` fue el **mejor** (0 de 140 loros, `R²` 0,0372) y por eso se adoptó en la
ronda 57.

**Se corrigió el ADR 0174 y el motivo de `retirada` en `compute-capacity.py` antes de publicar**, no
después: el commit aún no estaba en `origin`, así que no hace falta errata. Lo que sí queda como
lección es que **la ronda 57 no hizo nada mal** — usó el mejor juez de su tiempo y lo declaró en la
cabecera. Lo que faltaba era **declarar la edad**, que es exactamente lo que añade R137.

**La retirada sigue siendo correcta**, solo que por otra razón: R84 (ronda 82) pide tres componentes y
el coseno tiene una.

## Lo que se arregló del propio instrumento en esta fase

- **La primera versión de R136 acusaba al vecino.** Buscaba `retirada=` desde la clave sin cerrar la
  entrada y encontraba el `retirada=` de la entrada **siguiente**: señaló `streaming_first` y
  `throughput`, que leen de `api-latency.json` y no tienen nada retirado. Se sustituyó por un parser
  que acota la entrada entre `Procedencia(` y `),`.
- **La primera versión de R137 contaba 21 ítems de 25** y no lo decía: el patrón `[a-z_]+` perdía las
  cuatro claves con dígito (`latencia_p50`, `ttft_p50`, `e2e_100`, `e2e_500`). Un check que cuenta de
  menos cierra la puerta antes de mirar.
- **La primera versión de R138 acusó a `capacity-delta-v82.json`**, que llama `instrumento_actual` al
  instrumento nuevo. Se aceptan los dos nombres y se declara aquí, en vez de renombrar un documento
  ya publicado.

**Los tres defectos se encontraron ejecutando las reglas, no leyéndolas.** Es la lección que el
proyecto repite: un check que no se ha visto fallar no se sabe si comprueba algo.

## La puerta

`scripts/verify.sh` pasa de **113 a 120** pasos, y las cuatro constantes viajan juntas:
**120 / 115 / 113 / 107**. Los otros tres números están pendientes de medirse en una corrida parcial
de verdad; hasta entonces son aritmética declarada, no medición, y así se anota.

## Lo que esta fase NO ha movido

**La capacidad sigue en 68,92.** Añadir procedencia a la fórmula no puede mover la cifra: si la
moviera, el campo estaría mal. Está comprobado: `compute-capacity.py --quiet` sigue diciendo 68,92.
