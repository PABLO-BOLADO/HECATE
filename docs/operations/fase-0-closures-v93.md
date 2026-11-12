# Cierre de la fase 0 · ronda 93

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **Fase:** 0 · **Tickets:** T1–T9
- **Base:** `v4.3.10` (`8d2e898`) · **Puerta:** 137 pasos

## 1 · Qué se cierra

La fase 0 no mide el sistema: **declara las condiciones para que las otras nueve puedan medir**. Cinco
reglas nuevas, cuatro ADR, un libro de obra y una prueba de traspaso.

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T1** | cerrado | [prompt93-baseline.md](prompt93-baseline.md) | baseline físico, las doce cifras y las tres hipótesis |
| **T2** | cerrado | [prompt93-baseline.md](prompt93-baseline.md) | las siete predicciones escritas **antes** de medir |
| **T3** | cerrado | [0198-errata-0197.md](../adr/0198-errata-0197.md) | la errata del ADR 0197 y el precio de haber publicado la conclusión rota |
| **T4** | cerrado | [0199-contract-three-params.md](../adr/0199-contract-three-params.md) | el contrato tiene tres parámetros y los tres se verifican |
| **T5** | cerrado | [0200-meta-units.md](../adr/0200-meta-units.md) | la meta declara su unidad |
| **T6** | cerrado | [0201-truncated-arm.md](../adr/0201-truncated-arm.md) + [0202-budget-priority.md](../adr/0202-budget-priority.md) | el brazo truncado y el presupuesto repartido |
| **T7** | cerrado | [check-rules.py](../../scripts/check-rules.py) + [verify.sh](../../scripts/verify.sh) + [verify.md](../verify.md) | R154–R158 en la puerta: 132 → **137** pasos |
| **T8** | cerrado | [ledger.json](../../rounds/v93/ledger.json) + [presupuesto-v93.md](presupuesto-v93.md) | libro de obra de la ronda y presupuesto repartido |
| **T9** | cerrado | [traspaso-v93.md](traspaso-v93.md) + [traspaso-v93.py](../../scripts/traspaso-v93.py) | traspaso probado cortando y reabriendo |

## 2 · Las cinco reglas, y que sepan fallar

R154 a R158 son incondicionales y usan el diseño de dos ramas: mientras el artefacto no existe la
regla **declara el hueco con su comando** en vez de ponerse verde regalado; en cuanto aparece, se
vuelve estricta sola.

Cada una se probó **a la inversa** (R1) con un artefacto deliberadamente roto: el contrato con una
huella que no es sha256, el documento de truncamiento sin la dirección del sesgo, el presupuesto que
suma 800 y la errata sin precio. **Las cuatro se pusieron en rojo.** El procedimiento está en
`/c/tmp/inversa-93.py` y se repite entero; la salida fue:

```
contrato-tres-parametros     -> ROJO (bien)
brazo-no-truncado            -> ROJO (bien)
presupuesto-repartido        -> ROJO (bien)
conclusion-reabierta         -> ROJO (bien)
```

R155 no se puede probar a la inversa sin romper `compute-capacity.py` —lo que vigila es el nombre de
una constante del propio código—, así que se probó en la dirección que sí se puede: hoy **declara el
hueco** porque `META_THROUGHPUT_T_S` sigue llamándose así. Se vuelve estricta sola en la fase 2.

Un detalle que costó una corrección: R156 se conformaba al principio con que el documento **mencionara**
`truncadas`, `dirección del sesgo` y `comparable`. Eso es un verde que no compara nada —prosa con las
palabras dentro— y se endureció para exigir **filas con `n` y `truncadas` numéricos**, con la
comprobación de que truncadas nunca supera `n`. Se encontró porque el documento del presupuesto, escrito
antes, habría pasado la regla sin publicar un solo recuento.

## 3 · Los cuatro números de la puerta

**137 / 132 / 130 / 125.** El cuarto **se deriva** (`137 − 5 − 7`), no se escribe: el §6 del prompt 93
dice 124 y la resta da 125. Es la **cuarta ronda con el mismo error en el mismo número**, y por eso el
comentario de `verify.sh` lo dice con esas palabras en vez de corregirlo en silencio.

Verificado ejecutando la puerta en el modo más barato: `SKIP_RUST=1 SKIP_PYTHON=1` anuncia y ejecuta
**125**.

## 4 · La cifra de partida

| | |
| --- | ---: |
| capacidad al abrir la ronda (`v4.3.10`) | **68,23** |
| base de R38 | 68,92 |
| objetivo de la `v4.4.0` | 70,92 |
| falta para el objetivo | **2,69** |

Ninguna cifra de esta fase mueve la capacidad: la fase 0 **no mide el sistema**. Lo que se corrige aquí
—la unidad del `throughput`, el truncamiento, el reparto del presupuesto— es lo que hace que las fases
2, 3 y 5 puedan medirlo sin mentir.

## 5 · El libro de obra

`rounds/v93/ledger.json`: **84 tickets** en 10 fases, las tres cuentas de R132 cuadrando
(84 = 84 = 84), y el reparto contado por rangos `[9, 8, 9, 9, 8, 10, 8, 8, 8, 7]`.

Las cabeceras del §6 del prompt suman 84 pero dicen 8 en la fase 3 y 8 en la fase 9, cuando sus rangos
dan 9 y 7. Los dos errores se compensan y el total es correcto; el libro cuenta **los rangos**, porque
lo que manda es el libro (R129) y no la cabecera. La nota queda escrita en el propio libro.

## 6 · Presupuesto ejecutado en esta fase

**0 de 419.** La fase 0 lee del árbol, escribe ADR y corre la puerta: no genera una sola respuesta del
modelo. Está declarado como cero explícito en `docs/operations/presupuesto-v93.md`, no omitido.

## 7 · Lo que esta fase deja abierto, dicho

1. **`docs/operations/truncamiento-v93.md` no existe.** Es de la fase 3, cuando haya recuento. R156
   declara el hueco con su comando, y eso es legal (R51). Lo que no sería legal es repetirlo tres rondas.
2. **`examples/contrato-generacion-v93.json` no existe.** Fase 1. R154 declara el hueco.
3. **`docs/operations/presupuesto-v93.md` §5 tiene el gasto real solo de la fase 0.** Se actualiza al
   cerrar cada fase, no al final.
4. **`RONDA_ACTUAL = 90` en `compute-capacity.py`** sigue sin corregir: se corrige en la fase 7 con su
   medición, porque cambia `antiguedad` y eso mueve el tablero.

## 8 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/check-fase.py 0
.venv/Scripts/python.exe scripts/check-rules.py
bash scripts/preflight.sh
```
