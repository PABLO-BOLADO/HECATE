# Auditoría del código del tejido · qué hay y qué no

- **Fecha:** 2026-11-07
- **Ticket:** T2
- **Reglas:** R7, R77
- **Comando de la búsqueda:** `grep -rln '<patrón>' crates/core/*/src/*.rs`

## 1 · El mapa, con el resultado de cada búsqueda

| capacidad que R77 exige | ¿existe? | evidencia |
| --- | --- | --- |
| state sync entre células | **no** | `grep -rl 'state_sync\|EstadoCelula' crates/` → 0 |
| hypothesis broadcast | **no** | `grep -rl 'hypothesis\|hipotesis\|Pizarra' crates/` → 0 |
| pizarra (*blackboard*) | **no** | `grep -rl 'blackboard\|black_board' crates/` → 0 |
| consensus loop | **no** | `grep -rl 'consensus\|consenso\|votacion' crates/` → 0 |
| self-correction entre pares | **no** | `grep -rl 'self_correct\|revision_por_par\|revisar_respuesta' crates/` → 0 |
| caché KV comprimida | **sí** | `kv_cache.rs`: `quantize`, `dequantize`, `compression_ratio` |
| transporte de baja latencia | **sí** | `transport.rs`, `udp.rs`, `quic.rs`, `movil.rs` |
| descubrimiento de pares | **sí** | `mesh-discovery`, `gossip` |
| enrutado por calidad | **sí** | `ingress.rs:948` → `calidad_ajustada_de` |

**Cinco de cinco capas de R77 ausentes. Cuatro de cuatro infraestructuras de soporte presentes.**

## 2 · Qué es el «tejido» hoy, exactamente

`crates/core/hecate-node/src/ingress.rs` (7 449 líneas) hace, por petición:

1. Lee la petición HTTP.
2. Consulta `PeerReliability::calidad_ajustada_de(peer)` — una estimación bayesiana `mu − λσ` por par.
3. Elige **un** par.
4. Le reenvía la petición completa.
5. Devuelve la respuesta de ese par.

**No hay paso 4-bis.** No hay segunda célula consultada, no hay comparación de respuestas, no hay
votación, no hay revisión. El «tejido» es **un conmutador con memoria de calidad**.

Esto no es un defecto de implementación: es que *nunca se implementó el intersticio*. R82 lo dice
sin rodeos: si la superioridad por coordinación no se manifiesta, es porque **no hay coordinación
que manifestar**.

## 3 · La consecuencia sobre lo medido en la ronda 79

`measure-collective-intelligence.py` construye el tejido en Python: el paso 1 va a la especialista de
su dimensión, el paso 2 a la suya, y las respuestas se **concatenan y puntúan**. Es una composición
honesta de respuestas reales, pero **no es el binario**: no hay comunicación, no hay consenso, no hay
revisión. Mide el techo de la *suma* sin medir nada del *intersticio*.

De ahí que la ronda 79 encontrara `p = 0,125` y `p = 0,500`: **estaba midiendo la única parte que
podía medir, y esa parte tiene un control negativo que la empata** porque componer dos respuestas
buenas no es mejor que elegir la mejor de las dos cuando ninguna de las dos acierta.

## 4 · Lo que hay que construir, y en qué orden

| orden | pieza | por qué antes |
| ---: | --- | --- |
| 1 | `CellBus` con estado + pizarra | sin estado compartido no hay nada que consensuar |
| 2 | consenso con re-evaluación | es lo que **obliga** a consultar a más de una célula (R80) |
| 3 | autocorrección entre pares | es lo que produce capacidad **nueva**, no solo mejor selección |
| 4 | KV compartida | ahorra el prefill repetido; sin lo anterior no hay qué ahorrar |

**Decisión de diseño:** `CellBus` vive en `mesh-worker-net`, no en `hecate-node`. Motivo: el bus es
transporte, y `hecate-node` ya depende de él. Ponerlo en `hecate-node` lo haría inaccesible a los
tests de transporte sin arrastrar el binario entero. Es la misma razón por la que `kv_cache` está
donde está.

## 5 · Lo que esta auditoría **no** concluye

No concluye que el sistema esté mal. Concluye que **mide lo que tiene**: un router con memoria. La
premisa del proyecto —el tejido es superior porque suma y coordina— **no la contradice ninguna
medición de este repositorio**, porque la mitad de la premisa (coordinar) no se ha ejecutado nunca.
