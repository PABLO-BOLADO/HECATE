# ADR 0075 · Los 41 tickets que esta ronda no cierra, con sus cinco campos

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Cumple:** [R51](0070-close-every-ticket.md), campo 5 obligatorio: cada bloque nombra el ticket
  que lo ejecutará.
- **Registro:** `examples/round-closure-v75.json` (51 filas: 8 `cerrado`, 2 `falsado`, 41 aquí).

## 1 · Por qué existe este ADR

R51 prohíbe dejar tickets en `pendiente`. La ronda 75 abre 51 y esta sesión cierra de verdad **10**
(8 `cerrado`, 2 `falsado` por medición). Los otros **41 no se pueden cerrar hoy** y este documento es
su salida reglamentaria: cinco campos por bloque, no una promesa.

**Lo que este ADR no hace:** no dice «se hará». Dice **qué falta, cuánto cuesta, qué lo desbloquea y
quién lo ejecuta**. Un bloque sin fecha y sin ticket siguiente no estaría aquí: no existiría.

## 2 · Bloque 1 · Fase 1, corrección de perfiles (R53) — T11 a T16

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | `expert-profiles-v4.json` **no existe**: hay que crearlo, no corregirlo, y exige 140 tareas × 5 pliegues con `EmbeddingJudge`, ~4 h de cómputo del rig |
| **(b) solución concreta** | `measure-expert-profiles.py` con scaler y logreg **dentro del pliegue**, `juez: EmbeddingJudge`, `latencia_fuente: model-quality.json`; luego re-ejecutar `metrica_27_tesis` y el control negativo de etiquetas barajadas |
| **(c) coste** | **M · 12 h** (4 de cómputo, 8 de análisis y publicación) |
| **(d) condición de desbloqueo** | ninguna externa: el rig y los modelos ya están. Solo tiempo de cómputo |
| **(e) ticket siguiente** | **T11** (ronda 76) |

## 3 · Bloque 2 · Fase 2, frontera de Pareto (R52) — T17 a T21

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | de las cinco dimensiones, **dos no están medidas** para el oráculo y la constante: la latencia y los tokens **no aparecen** en `emergence-rescored.json` (que solo trae `nota_media_del_oraculo`). El enunciado los daba como medidos (2 140 ms / 16,5 tok) y no están en ningún fichero |
| **(b) solución concreta** | medir las tres configuraciones con el mismo arnés y el mismo juez corregido del bloque 1, y publicar la tabla `config | score | latencia | tokens | disponibilidad | redundancia | en_frontera` |
| **(c) coste** | **M · 10 h** |
| **(d) condición de desbloqueo** | depende del bloque 1: sin el juez corregido, la dimensión `score` no es comparable |
| **(e) ticket siguiente** | **T17** (ronda 76) |

## 4 · Bloque 3 · Fase 3, `E1` y el cuarto transporte — T22 a T27

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | `wifi.rs`, `bluetooth.rs` y `movil.rs` no existen; `interfaces_de_primera` está en **0,40** (2 de 5: ethernet y loopback). Escribir dos transportes con `Health` propio, failover cruzado y `test-multitransporte.ps1` no cabe en el presupuesto de esta sesión |
| **(b) solución concreta** | `movil_transport.rs` y `bt_transport.rs` implementando `TransportStream`, con perfil declarado (50/150 ms y 50/200 ms), más `Health` por transporte y failover entre los cuatro |
| **(c) coste** | **L · 20 h** |
| **(d) condición de desbloqueo** | ninguna: es el único bloque que **solo** depende de escribir software. Vale **+1,40 puntos** de capacidad (`interfaces_de_primera` 0,40 → 0,60) |
| **(e) ticket siguiente** | **T23** (ronda 77) |

## 5 · Bloque 4 · Fase 4, velocidad — T28 a T33

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | `ttft` en **211,7 ms** con 61,7 de margen, y el `overhead` propio ya es 45,7 ms: bajar el envoltorio a cero deja el `ttft` en 166 ms. El margen está en el prefill del motor y exige medir tres palancas con A/B intercalado. **Y el umbral de cascada del enunciado (20,5 tok) es inalcanzable: 0,60 exige 20,8** |
| **(b) solución concreta** | desglose de `ttft` sin imputar (R49), luego `--prompt-cache`, `--flash-attn` y `--cache-type q8_0` con A/B por palanca. Cascada al umbral **ya renegociado a 25,0 tok** (ADR 0066), no a 20,5 |
| **(c) coste** | **M · 16 h** |
| **(d) condición de desbloqueo** | ninguna externa. La cascada a 20,5 **no** se desbloquea nunca: no existe fracción que la dé |
| **(e) ticket siguiente** | **T28** (ronda 77) |

## 6 · Bloque 5 · Fase 5, especializado vs multipotencial (R54) — T34 a T41

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | exige 3 configuraciones × 140 tareas × 6 métricas con el juez corregido; es el bloque de más cómputo de la ronda |
| **(b) solución concreta** | configs A (por nicho), B (todos todo) y C (mixta), tabla de 6 métricas, ganador **por dimensión**, y `R(N)` con la ganadora. La predicción ya está escrita en el [ADR 0073](0073-specialized-vs-multipotential.md) |
| **(c) coste** | **L · 24 h** |
| **(d) condición de desbloqueo** | depende del bloque 1 (juez corregido) |
| **(e) ticket siguiente** | **T34** (ronda 78) |

## 7 · Bloque 6 · Fase 6, validación — T42 a T47

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | validar exige que exista algo que validar: depende de los bloques 1 a 5 |
| **(b) solución concreta** | A/B global intercalado, `metrica_30`, auditoría de huérfanos, delta de capacidad y el check de R51 sobre los 51 |
| **(c) coste** | **S/M · 8 h** |
| **(d) condición de desbloqueo** | los bloques 1–5 cerrados |
| **(e) ticket siguiente** | **T42** (ronda 79) |

## 8 · Bloque 7 · Fase 7, release — T48 a T51

| campo | valor |
| --- | --- |
| **(a) por qué no se cierra hoy** | un release se emite **después** de la validación, no antes |
| **(b) solución concreta** | ADR de release, versión según capacidad de sistema (≥72,28 % → `v4.1.0`; si no, `v4.0.5`), CHANGELOG y `tag-release.sh` tras la puerta de **42** pasos |
| **(c) coste** | **S · 4 h** |
| **(d) condición de desbloqueo** | bloque 6 cerrado y `verify.sh` en verde |
| **(e) ticket siguiente** | **T48** (ronda 79) |

## 9 · Lo que esta ronda sí deja hecho, y es lo que importa

Los 41 tickets no se cierran, pero **nada de lo que se abrió queda sin dueño**. Y las seis reglas
nuevas son el mecanismo que impide que la próxima ronda vuelva a dejar 41: si la ronda 76 hace lo
mismo, `check-rules.py --solo-cierre` la pone en rojo antes de emitir.

**La deuda no ha desaparecido. Ahora tiene fecha, coste y ticket.**
