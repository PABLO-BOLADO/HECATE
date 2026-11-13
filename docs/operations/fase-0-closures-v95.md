# Cierre de la fase 0 · la base, la puerta y el contador

> **Ronda 95** · fase 0 · tickets **T1–T8** · 8 de 8 cerrados · **0 generaciones** · preflight
> medido en **3,2 s**.
>
> Artefactos: [`prompt95-baseline.md`](prompt95-baseline.md) ·
> [`desacuerdo-p95.md`](desacuerdo-p95.md) · [`reglas-p95.md`](reglas-p95.md) ·
> [`rounds/v95/ledger.json`](../../rounds/v95/ledger.json) · [ADR 0208](../adr/0208-la-nota-se-paga-en-estructura.md).

## 1 · Los ocho tickets

| ticket | estado | artefacto | qué | evidencia |
| --- | --- | --- | --- | --- |
| **T1** | cerrado | [`prompt95-baseline.md`](prompt95-baseline.md) | baseline con las doce cifras | las 17 filas cuadran, **0 discrepancias** |
| **T2** | cerrado | [`prompt95-baseline.md`](prompt95-baseline.md) | los tres hechos, con su comando | H1 **0,7366** · H2 **208/438** · H3 **0,5082** |
| **T3** | cerrado | [`ledger.json`](../../rounds/v95/ledger.json) | el ledger | 10 fases · 86 tickets · 0 hechos |
| **T4** | cerrado | [`reglas-p95.md`](reglas-p95.md) | las reglas, contrastadas | 125 números · **9 solo en prosa** · 19 omitidas, añadidas |
| **T5** | cerrado | [`prompt95-baseline.md`](prompt95-baseline.md) | las siete predicciones, selladas | `sha256 114010fe…` sin la sección del sello |
| **T6** | cerrado | [`fase-0-closures-v95.md`](fase-0-closures-v95.md) | preflight cronometrado y sabiendo fallar | **3,2 s** en verde; **2 rojos** vistos |
| **T7** | cerrado | [`cuenta-reglas.py`](../../scripts/cuenta-reglas.py) | el contador de reglas | **110 → 111 → 110**; duplicado → **`rc=1`** |
| **T8** | cerrado | [`0208-la-nota-se-paga-en-estructura.md`](../adr/0208-la-nota-se-paga-en-estructura.md) | ADR 0208 · la tesis | cinco secciones + fila en el índice (197 → **198**) |

## 2 · Lo que la fase encontró, y no estaba en el prompt

### 2.1 · Una cifra del prompt no cuadraba con el árbol (T1)

`capacidad_solo_tejido` pesa **0,06**, no 0,03. El prompt lo copió de
`resolucion-ejes-v94.md` §3, que **se contradice con su propio §2** («3,75 puntos de margen», que
exige peso 0,06). Documentado entero en [`desacuerdo-p95.md`](desacuerdo-p95.md) con sus tres
consecuencias aritméticas. **La que cambia el titular:** la suma honesta pasa de **70,90** a
**71,571**, así que **el mejor caso sí cruza** 70,92 (con +0,65). Y una frase del prompt deja de ser
cierta: **dos pasos mínimos en cada eje suman 2,30 y sí pagarían el minor**, no 1,55.

### 2.2 · Nueve reglas que el prompt enumera no tienen comprobación (T4)

| clase | cuántas |
| --- | ---: |
| números de regla distintos en el árbol | **125** |
| enumeradas en el §3 del prompt | **120** |
| **de esas, con control en la puerta** | **111** |
| **de esas, solo en prosa (ADR), sin control** | **9** |
| omitidas por el prompt, añadidas aquí | **19** |

**Las nueve sin control: R12, R42, R99, R100, R101, R102, R103, R104, R108.** R145 dice que una
regla que no gobierna se ejecuta o se retira; estas nueve gobiernan por prosa. **Quedan como deuda
con dueño en el traspaso**, no se arreglan aquí: esta ronda tiene presupuesto de generación, no de
ingeniería de controles.

**El prompt dice «162 reglas». El árbol tiene 125 números.** No se inventan 37: se publica la
diferencia, que es lo que R133 pide.

### 2.3 · El comando del ledger no existe, por segunda ronda (T3)

El §5 y el T3 mandan `estado-ronda.py --iniciar 95 --fases 10 --tickets 86` y `--hecho`. **Ese
script es de solo lectura** y su `main()` solo mira `--ronda` y `--json`; ya quedó anotado en
`rounds/v94/ledger.json` (`nota_hallazgo_ledger`). El libro se escribe con
[`scripts/inicia-ledger-v95.py`](../../scripts/inicia-ledger-v95.py), **que se deja en el árbol**
porque es la segunda vez (R21, R145).

## 3 · El preflight sabe fallar (T6)

**Cronometrado: `preflight en verde en 3239 ms`**, contra el criterio de **< 90 s**. Sobra un factor
de **27**.

**Y se ha visto rojo dos veces, sin provocarlo:**

| rojo | qué cazó | línea |
| --- | --- | --- |
| 1 | un script nuevo sin formatear | `1 file would be reformatted, 1215 files already formatted` |
| 2 | `B905 zip() without an explicit strict=` | `--> scripts\cuenta-reglas.py:95:34` |

**Un control que no se ha visto fallar no es un control** (la lección de la ronda 87). Aquí no hubo
que romper `ruff` a propósito: los dos rojos los produjo el trabajo real de la fase.

## 4 · El contador de reglas (T7)

El prompt pide añadir una comprobación de prueba y ver que el número sube. **El contador que manda
no es el de pasos de la puerta: es el de banderas `--solo-*` del registro.**

| estado | banderas | comprobaciones | `regla_con_hueco` |
| --- | ---: | ---: | ---: |
| antes | **110** | **110** | 42 |
| con `--solo-sonda-t7` | **111** | **111** | 42 |
| restaurado | **110** | **110** | 42 |
| **con `--solo-cifra-unica` duplicada** | **111** | **110** | 42 · **`rc=1`** |

**El último caso es el defecto de la ronda 94 reproducido:** una bandera duplicada **sube el número
de banderas y no sube el de comprobaciones**, porque el diccionario se queda con la última. El
script lo caza, dice cuál es y sale en rojo. **Un cero que parece un dato** es justo lo que esto
evita.

## 5 · El sello de las predicciones

`docs/operations/prompt95-baseline.md` se sella con
`sha256` **`114010fede3d3acf4055437a579a01a9523a762e199dea645986c40ca246881d`**, calculado **sin la
sección del sello** y recalculable con:

```bash
sed '/^## 8 · El sello/,$d' docs/operations/prompt95-baseline.md | sha256sum
```

**Antes de la primera generación**, que es lo que R72 exige. Las siete predicciones están escritas
con su criterio de falsación y **no se reescriben después de ver el número** (R14).

## 6 · Lo que la fase 1 tiene en la mano

Con las 140 respuestas **ya en disco** y **0 generaciones**:

- **el 73,66 % del gasto vive en `codigo` y `depuracion`** (40 de 140 tareas);
- **`matematicas` saca 0,7122 con 14,20 tokens** y `depuracion` 0,6415 con 112,00: **8,76×** de nota
  por token;
- la instrucción del producto compra `correccion` **+0,0544** y vende `razonamiento` **−0,2469**;
- el brazo sin instrucción **trunca el 85,71 %** y no es comparable (R156).

**Falta saber dónde exactamente se van los tokens dentro de la respuesta** (preámbulo, bloque de
código, repetición), que es T10, y **cuánta nota vive después de la primera frase**, que es T11.
