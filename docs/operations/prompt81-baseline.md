# Baseline de la ronda 81 · los ocho números

> **Fecha:** 2026-11-07 · **Punto de partida:** `v4.3.0` (`bd7354f`) · **Reglas:** R0, R38, R51,
> R83–R87.
>
> Este documento es la foto **antes de tocar nada**. Cada fila lleva el comando que la produce, por
> el mismo motivo que [`real-progress.md`](real-progress.md): una cifra sin su comando es una
> declaración de intenciones.

## 1 · Los ocho números

| # | número | valor | comando |
| --- | --- | --- | --- |
| 1 | `HEAD` | `bd7354f` | `git log --oneline -1` |
| 2 | `origin/main` | `bd7354f` (**igual**) | `git ls-remote origin refs/heads/main` |
| 3 | tag `v4.3.0` en origin | **`c0176eb` → `bd7354f`** | `git ls-remote --tags origin \| grep v4.3.0` |
| 4 | árbol limpio | **0 entradas** | `git status --porcelain \| wc -l` |
| 5 | puerta | **69/69, `EXIT=0`** | `bash scripts/verify.sh` |
| 6 | capacidad | **74,41 %** | `.venv/Scripts/python.exe scripts/compute-capacity.py --quiet` |
| 7 | R38 contra `v4.1.0` | **+2,76 ≥ +2,00 → cumple** | `scripts/check-capacity-delta.py --json` |
| 8 | inventario de tickets | **151 · 0 huérfanos** | `scripts/audit-tickets.py` |

**El punto 3 estaba pendiente al abrir la ronda.** El push del tag se completó antes de empezar el
trabajo: `c0176eb5…` es el objeto anotado y `bd7354f…` el commit al que apunta. **T8 queda cerrado
por este párrafo**, con la comprobación en el historial del terminal.

```
c0176eb508a14a2639d139a79f87b40e13be4e87        refs/tags/v4.3.0
bd7354fef6cb86bbbf49e3159cb2569fa29bf57d        refs/tags/v4.3.0^{}
```

## 2 · El cierre de la ronda 80, tal como quedó

```
70 tickets · cerrado 62 · propuesta_con_ADR 5 · falsado 3 · prohibidos 0
horas: estimado 126,5 · real 72,4
```

Reconstruible con `.venv/Scripts/python.exe scripts/build-round-closure-v80.py`.

## 3 · Los tres cuellos, con su cifra

El diagnóstico de la ronda 81 **no es una opinión**: es la lectura del eje de capacidad de
[`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md).

| # | cuello | estado en `v4.3.0` | cifra que lo demuestra |
| --- | --- | --- | --- |
| 1 | **raíz** · el bus no está en el camino HTTP | T54 `propuesta_con_ADR` | eje capacidad **0 solo-tejido / 22 solo-router**, `p = 4,77e-07` |
| 2 | **derivado** · pool con **1** `Specialist` | T34/T59 `falsado`, T60 `propuesta_con_ADR` | R76 exige 2; con 1 la matriz A/B/C/D vale 0 por construcción |
| 3 | **derivado** · el juez mide acuerdo, no corrección | — | bancos ciegos **3/50** `p = 0,125` y **1/59** `p = 0,500`, control negativo empatando |

### Por qué el cuello 1 es la raíz y los otros dos son consecuencia

El eje de capacidad dice que **el tejido pierde 0 a 22** contra el router, y el `p = 4,77e-07` dice
que no es ruido. Un sistema que **paga** el coste de cinco capas y **no usa** su capacidad no puede
ganar: consulta tres células, elige por acuerdo y ninguna de esas tres aporta lo que la cuarta
sabría. Eso es un router con sobrecoste.

La lectura correcta **no** es «la premisa falla». La premisa sigue siendo un teorema
([ADR 0111](../../adr/0111-superiority-by-construction.md)). Lo que falla es que **la coordinación
no está en el camino de la petición**: está en un módulo con veinte tests que nadie llama desde
`ingress.rs`. La lección del prompt 62, otra vez, y medida: *un módulo que existe no es un módulo
que activa*.

## 4 · Lo que la ronda 81 se compromete a mover, y cómo se sabrá

| eje | cifra de `v4.3.0` | qué la mueve | criterio de la ronda (R86) |
| --- | --- | --- | --- |
| capacidad | 0 / 22 | bus cableado (R83) + juez multi-componente (R84) + ≥2 `Specialist` (R85) | `solo-tejido > 0` con `p<0,05`, **o** `solo-router < 22` |
| cobertura/coste | 1,2215 vs 9,6079 | el pool nuevo, con la misma fórmula (R79) | mejorar el cociente **o** cuello nombrado |
| coherencia | 0,5000 | el bus reparte de verdad | ≥0,5 en ≥50 % de las tareas |
| versatilidad | 0 de 2 | segundo `Specialist` con nicho distinto | ≥2 categorías **o** ≥2 formatos |

**La capacidad global (74,41 %) no es el eje de esta ronda.** Lo que se mueve aquí es **cuánto se
manifiesta**, no el porcentaje de la fórmula. Si la capacidad global no sube +2,00, **R38 se cumple
igual contra `v4.1.0`** —que es contra quien se mide— y la ronda publica lo que haya movido.

## 5 · Los tres estados de arranque que condicionan el plan

1. **El bus está in-process.** `crates/core/mesh-worker-net/src/cellbus.rs` no conoce ningún socket.
   Cablearlo en `ingress.rs` es posible **sin red nueva**: el ingress ya tiene el pool de pares y el
   bus puede vivir en el `IngressState` como una `Pizarra` compartida.
2. **Los seis GGUF están en disco** (`C:/hecate-engines/models`) y el arnés
   (`scripts/measure-emergence.py`) habla con `llama-server` real. Añadir una séptima célula es
   añadir una tupla a `CELULAS` y volver a medir: **no hay que inventar infraestructura**.
3. **El juez de hoy es de una componente.** `EmbeddingJudge` (coseno contra referencia) y
   `MultiCriteriaJudge` (embedding + nota graduada + castigo por longitud) miden **acuerdo**, no
   corrección. R84 pide tres componentes con pesos declarados.

## 6 · Lo que este baseline **no** dice

- No dice que la premisa sea falsa. Es un teorema (R82, R87).
- No dice que `v4.3.0` estuviera mal cerrada. Bajo R51 estaba bien: 62/5/3 y cero prohibidos.
- No dice que el hardware esté disponible. Sigue al **0 %**.
