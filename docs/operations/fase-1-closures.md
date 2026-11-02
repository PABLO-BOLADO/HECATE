# Prompt 69 · Fase 1 — los cierres del código que existía

> Tickets 4 a 11. La promesa de la fase: **cerrar lo que ya tiene código y no está medido**. El
> resultado es distinto del que el prompt esperaba y conviene decirlo antes de la tabla: **seis de los
> siete nombres no existían**, y eso no es un fallo de esta sesión — es lo que la Regla 14 (leer antes
> de codificar) encuentra cuando se aplica de verdad.

## La tabla

| ticket | qué pedía | acción | resultado | estado |
| --- | --- | --- | --- | --- |
| **T4** | `CascadaLazy` (según el prompt, «P64 T7, P65 T24») | `git grep -i` del identificador | **0 coincidencias**; P64 T7 es *Conformal Cascade*, P65 no tiene T24, el ticket real es `P68-24` | **eliminado** (ADR 0049) |
| **T5** | `CascadaProbabilistica` («P64 T10») | `git grep` | **0 coincidencias**; P64 T10 es *R2-Pareto*, el real es `P67-10` | **eliminado** (ADR 0049) |
| **T6** | `VerificationCache` («P67 T23») | `git grep` | **0 coincidencias**; P67 T23 es *plan de adquisición* | **eliminado** (ADR 0049) |
| **T7** | `EarlyExitConfianza` («P64 T6, P65 T26») | `git grep` | **0 coincidencias**; P64 T6 es *matriz de prioridad*, P65 no tiene T26 | **eliminado** (ADR 0049) |
| **T8** | `ParetoPolicy` («P64 T15») | `git grep` | **0 coincidencias**; P64 T15 es *KVTC* | **eliminado** (ADR 0049) |
| **T9** | `ODAR-TS`: medir Thompson contra ODAR | fila nueva de **bandido** en `metrica_27_tesis` | **TS = 0,4789**, −8,57 pts y +39,2 % de tokens, 54 desvíos | **cerrado con medición** |
| **T10** | `Speculative-NCM` («P64 T24») | `git grep` + `ls-files` | `speculative.rs` **existe**, pero sin borrador NCM; P64 T24 es *test plan de placas* | **eliminado** (ADR 0048) |

## T9: el único que tenía algo que cerrar, y lo que se midió

El prompt decía «`TS` sí existe, pero no se midió el delta de score». Es exacto, y era la única fila
de la fase con un hueco real: `--routing-policy thompson` está en producción detrás de un flag desde el
prompt 66 y **nunca se había medido**. Una capacidad enviada y no medida es exactamente lo que prohíbe
la Regla 8.

Lo que se añadió no es un test nuevo sino una **fila** en la métrica de la tesis: `evaluar_bandido`
muestrea el posterior de cada célula antes de ver la nota y lo actualiza después. Con eso, la tabla de
`metrica_27_tesis` pasa a tener las cinco políticas de verdad: constante, `ODAR`, `ODAR-TS`,
`utility_matching` y oráculo.

| política | score | tokens | desvíos |
| --- | ---: | ---: | ---: |
| constante | 0,5645 | 11,8 | 0 |
| `ODAR` | 0,5645 | 11,8 | 0 |
| **`ODAR-TS`** | **0,4789** | **16,4** | **54** |
| `utility_matching` | 0,5282 | 15,5 | 60 |
| oráculo | 0,6154 | 16,5 | 75 |

**La exploración no tiene premio cuando la mejor célula es la misma en las 140 tareas.** 54 tareas
contestadas por una célula peor y sus tokens, sin nada que aprender. Detalle en
[`thompson-vs-odar.md`](../benchmarks/thompson-vs-odar.md).

## Lo que la fase deja

- **1 cerrado con medición** (`T9`), **6 eliminados con ADR**.
- **0 líneas de código nuevas** para los seis eliminados: no había nada que activar.
- **Una fila más en el instrumento**, con una aserción que impide publicar en el futuro una fila de
  Thompson que en realidad no muestrea.
