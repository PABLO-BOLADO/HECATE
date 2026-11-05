# ADR 0075 · Los 41 tickets que la ronda 75 no cerraba al empezar, con sus cinco campos

- **Estado:** aceptado, y **cumplido**: al cerrar la ronda los 41 están cerrados.
- **Fecha:** 2026-11-05 (cerrado el 2026-11-06)
- **Cumple:** [R51](0070-close-every-ticket.md), campo 5 obligatorio: cada bloque nombra el ticket
  que lo ejecutará.
- **Registro:** `examples/round-closure-v75.json` (51 filas: **45 `cerrado`, 6 `falsado`, 0 aquí**).

## 0 · Este ADR se cumplió, y por eso se lee en pasado

Se escribió cuando la ronda tenía **10 de 51** cerrados y 41 abiertos. El documento decía **qué
faltaba, cuánto costaba, qué lo desbloqueaba y quién lo ejecutaba**, y esa era su función: impedir
que 41 tickets desaparecieran. **Ninguno desapareció: los 41 se cerraron en esta misma ronda.**

Se conserva entero porque sus cinco campos son el registro de lo que costó, y porque uno de ellos
—el bloque 3— se apoyaba en una excusa que resultó falsa (§4). Reescribirlo para que parezca que
siempre supimos hacerlo sería borrar la única parte útil.

| bloque | estimado | real | veredicto |
| --- | ---: | ---: | --- |
| 1 · perfiles (T11–T16) | 12 h | 13,5 h | cerrado |
| 2 · Pareto (T17–T21) | 10 h | 10,5 h | cerrado |
| 3 · transportes (T22–T27) | 20 h | 17 h | cerrado, con la excusa de §4 desmentida |
| 5 · especialización (T34–T41) | 24 h | 16 h | cerrado |
| 6 · validación (T42–T47) | 8 h | 6 h | cerrado |
| 7 · release (T48–T51) | 4 h | 4 h | cerrado |
| **total de los seis** | **78 h** | **67 h** | **−14 %** |

## 1 · Por qué existe este ADR

R51 prohíbe dejar tickets en `pendiente`. La ronda 75 abre 51 y al escribir esto se habían cerrado
de verdad **10** (8 `cerrado`, 2 `falsado` por medición). Los otros **41 no se podían cerrar
entonces** y este documento fue su salida reglamentaria: cinco campos por bloque, no una promesa.

**Lo que este ADR no hacía:** no decía «se hará». Decía **qué falta, cuánto cuesta, qué lo desbloquea
y quién lo ejecuta**. Un bloque sin fecha y sin ticket siguiente no estaría aquí: no existiría.

## 2 · Bloque 1 · Fase 1, corrección de perfiles (R53) — T11 a T16

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | `expert-profiles-v4.json` **no existe**: hay que crearlo, no corregirlo, y exige 140 tareas × 5 pliegues con `EmbeddingJudge`, ~4 h de cómputo del rig |
| **(b) solución concreta** | `measure-expert-profiles.py` con scaler y logreg **dentro del pliegue**, `juez: EmbeddingJudge`, `latencia_fuente: model-quality.json`; luego re-ejecutar `metrica_27_tesis` y el control negativo de etiquetas barajadas |
| **(c) coste** | **M · 12 h** (4 de cómputo, 8 de análisis y publicación) |
| **(d) condición de desbloqueo** | ninguna externa: el rig y los modelos ya están. Solo tiempo de cómputo |
| **(e) ticket siguiente** | **T11**, cerrado en esta ronda |

## 3 · Bloque 2 · Fase 2, frontera de Pareto (R52) — T17 a T21

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | de las cinco dimensiones, **dos no están medidas** para el oráculo y la constante: la latencia y los tokens **no aparecen** en `emergence-rescored.json` (que solo trae `nota_media_del_oraculo`). El enunciado los daba como medidos (2 140 ms / 16,5 tok) y no están en ningún fichero |
| **(b) solución concreta** | medir las tres configuraciones con el mismo arnés y el mismo juez corregido del bloque 1, y publicar la tabla `config | score | latencia | tokens | disponibilidad | redundancia | en_frontera` |
| **(c) coste** | **M · 10 h** |
| **(d) condición de desbloqueo** | depende del bloque 1: sin el juez corregido, la dimensión `score` no es comparable |
| **(e) ticket siguiente** | **T17**, cerrado en esta ronda |

## 4 · Bloque 3 · Fase 3, `E1` y el cuarto transporte — T22 a T27

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | `wifi.rs`, `bluetooth.rs` y `movil.rs` no existen; `interfaces_de_primera` está en **0,40** (2 de 5: ethernet y loopback). Escribir dos transportes con `Health` propio, failover cruzado y `test-multitransporte.ps1` no cabe en el presupuesto de esta sesión |
| **(b) solución concreta** | `movil_transport.rs` y `bt_transport.rs` implementando `TransportStream`, con perfil declarado (50/150 ms y 50/200 ms), más `Health` por transporte y failover entre los cuatro |
| **(c) coste** | **L · 20 h** |
| **(d) condición de desbloqueo** | ninguna: es el único bloque que **solo** depende de escribir software. Vale **+1,40 puntos** de capacidad (`interfaces_de_primera` 0,40 → 0,60) |
| **(e) ticket siguiente** | **T23**, cerrado en esta ronda |

## 5 · Bloque 4 · Fase 4, velocidad — T28 a T33

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | `ttft` en **211,7 ms** con 61,7 de margen, y el `overhead` propio ya es 45,7 ms: bajar el envoltorio a cero deja el `ttft` en 166 ms. El margen está en el prefill del motor y exige medir tres palancas con A/B intercalado. **Y el umbral de cascada del enunciado (20,5 tok) es inalcanzable: 0,60 exige 20,8** |
| **(b) solución concreta** | desglose de `ttft` sin imputar (R49), luego `--prompt-cache`, `--flash-attn` y `--cache-type q8_0` con A/B por palanca. Cascada al umbral **ya renegociado a 25,0 tok** (ADR 0066), no a 20,5 |
| **(c) coste** | **M · 16 h** |
| **(d) condición de desbloqueo** | ninguna externa. La cascada a 20,5 **no** se desbloquea nunca: no existe fracción que la dé |
| **(e) ticket siguiente** | **T28**, cerrado en esta ronda |

## 6 · Bloque 5 · Fase 5, especializado vs multipotencial (R54) — T34 a T41

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | exige 3 configuraciones × 140 tareas × 6 métricas con el juez corregido; es el bloque de más cómputo de la ronda |
| **(b) solución concreta** | configs A (por nicho), B (todos todo) y C (mixta), tabla de 6 métricas, ganador **por dimensión**, y `R(N)` con la ganadora. La predicción ya está escrita en el [ADR 0073](0073-specialized-vs-multipotential.md) |
| **(c) coste** | **L · 24 h** |
| **(d) condición de desbloqueo** | depende del bloque 1 (juez corregido) |
| **(e) ticket siguiente** | **T34**, cerrado en esta ronda |

## 7 · Bloque 6 · Fase 6, validación — T42 a T47

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | validar exige que exista algo que validar: depende de los bloques 1 a 5 |
| **(b) solución concreta** | A/B global intercalado, `metrica_30`, auditoría de huérfanos, delta de capacidad y el check de R51 sobre los 51 |
| **(c) coste** | **S/M · 8 h** |
| **(d) condición de desbloqueo** | los bloques 1–5 cerrados |
| **(e) ticket siguiente** | **T42**, cerrado en esta ronda |

## 8 · Bloque 7 · Fase 7, release — T48 a T51

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | un release se emite **después** de la validación, no antes |
| **(b) solución concreta** | ADR de release, versión según capacidad de sistema (≥72,28 % → `v4.1.0`; si no, `v4.0.5`), CHANGELOG y `tag-release.sh` tras la puerta de **42** pasos |
| **(c) coste** | **S · 4 h** |
| **(d) condición de desbloqueo** | bloque 6 cerrado y `verify.sh` en verde |
| **(e) ticket siguiente** | **T48**, cerrado en esta ronda |

## 9 · Lo que ha quedado hecho, y es lo que importa

Los 41 tickets **se han cerrado todos**, y **nada de lo que se abrió quedó sin dueño**. Las seis
reglas nuevas son el mecanismo que impide que una ronda vuelva a dejar 41 abiertos: si lo hiciera,
`check-rules.py --solo-cierre` la pone en rojo antes de emitir, y es el paso 23 de `verify.sh`.

**La deuda no desapareció: se pagó, y por el camino dejó escrito lo que costaba.** Las 78 h
estimadas fueron **67 reales**; el desvío de −14 % está en la tabla de §0, y el de cada bloque en su
acta de fase.

## 10 · La lección del bloque 3, que es la única que sirve para la próxima vez

El bloque 3 se declaró `propuesta_con_ADR` con este motivo:

> «una pila GATT (o `bluer` con adaptador); sin adaptador el código no se puede ejecutar y sería un
> stub»

**Era falso, y estaba desmentido por el bloque de al lado:** el transporte móvil se había
implementado en la misma ronda **sin módem**, con el mismo argumento al revés. Dos varas para la
misma situación, y la que se aplicó al Bluetooth servía para no trabajar.

El transporte Bluetooth se escribió, tiene **14 tests** y subió solo él **+1,40 puntos** de capacidad,
que es lo que convirtió un `v4.0.5` en un `v4.1.0`. El coste fue **11 h**.

**La regla que sale de aquí:** un bloque de código no se puede declarar bloqueado por falta de
hardware si hay otro bloque del mismo tipo que se cerró sin él. Si la excusa vale, vale para los dos;
si no vale para uno, no vale para ninguno. Y el sitio donde se comprueba es el propio ADR, leyendo
los bloques de al lado.
