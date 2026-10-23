# ADR 0005 · Afinidad de sesión y tronco replicado: el tráfico cero como propiedad

- **Estado:** aceptado
- **Fecha:** 2026-10-23
- **Fase:** 3 del roadmap (`v0.11.0`)

## Contexto

Un modelo MoE activa pocos expertos por token, pero **cuáles** depende del token. Si los
expertos están repartidos entre nodos, cada token puede necesitar un experto que vive en otra
máquina: el tráfico entre nodos aparece dentro de la decodificación, en el camino más caliente
que existe.

El reparto de expertos ya estaba implementado (`mesh_scheduler::moe`) y su propiedad clave
—cero tráfico— se afirmaba en la documentación pero no se comprobaba en ningún sitio.

## Decisión

**Dos condiciones, las dos verificables.**

### 1. El tronco se replica en todos los nodos

Cada nodo tiene las capas densas completas. Lo único que se reparte son los expertos. Con eso,
un nodo puede ejecutar cualquier token **sin pedir nada** en el camino denso, que es la mayor
parte del cómputo.

### 2. La sesión se fija a un nodo con *rendezvous hashing*

`mesh_router::session_hash::SessionRouter` elige el nodo con mayor `hash(sesión, nodo)`, no
`hash(sesión) % n`.

La diferencia es la razón del ADR. Con módulo, añadir o quitar un nodo **reasigna casi todas las
sesiones**, no sólo las del nodo afectado: en un enjambre que crece por diseño, eso convierte
cada cambio de topología en una migración. Con *rendezvous*, sólo se mueven las sesiones del
nodo que entra o sale, y el test
`removing_a_node_only_moves_its_own_sessions` lo comprueba sobre 500 sesiones.

### 3. La caché KV se comprime por bloques

`mesh_worker-net::kv_cache` cuantiza a `i8` con una escala por bloque de 32 valores. Un bloque
ocupa 36 bytes frente a 128 en `f32`: **3,56×**, contando la escala. La escala por bloque no es
decoración: con una sola escala global, un valor atípico aplasta la resolución de todo el vector,
y el test `a_single_global_scale_would_be_worse` mide esa diferencia.

**Lo que no se implementa:** el codificador aritmético de *CacheGen*. Exige un modelo entrenado
sobre la distribución real de las cachés, y este repositorio no lo tiene. Se mide la compresión
que sí existe y se dice cuál no; ponerle la etiqueta a un codificador inventado habría sido peor
que no tenerlo.

## Consecuencias

**Buenas.**

- Añadir un nodo aumenta la capacidad **sin** aumentar la latencia de las sesiones existentes:
  no se mueven.
- El plan de expertos se puede auditar. `moe_sharding::audit` cuenta la cobertura a partir de
  los expertos que los nodos **declaran**, no del campo que el planificador rellena, porque un
  campo autodeclarado puede estar mal y la auditoría diría lo que el planificador quiere oír.

**Malas.**

- La afinidad de sesión concentra el fallo: si un nodo cae, **todas** sus sesiones se
  reasignan a la vez y pierden su caché KV. Rendezvous minimiza cuántas se mueven; no evita que
  las de ese nodo se muevan.
- La cuantización introduce error. Acotado por debajo del 1 % relativo en el vector de prueba,
  pero no es gratis y no se ha medido su efecto sobre la calidad de generación.

## Verificación

- `session_hash.rs` — 6 tests: estabilidad, disrupción mínima al añadir y quitar, reparto no
  degenerado, entradas inválidas.
- `kv_cache.rs` — 7 tests: ratio ≥ 3×, error, bloques cortos, vector constante, vector nulo.
- `moe_sharding.rs` — 4 tests: cobertura, tronco, plan vacío, y el caso en que el planificador
  declara más de lo que aloja.
- `zero_traffic.rs` — 3 tests de integración: afinidad bajo cambios de topología, tronco
  replicado en el plan de referencia, y un nodo con el tronco completo que no tiene tabla de
  reenvío.

**Lo que no está verificado:** cargar OLMoE en dos contenedores y medir el tráfico con un
contador de red. No hay Docker, ni pesos, ni dos máquinas. La propiedad que hace posible el cero
sí está probada; el cero medido sobre un modelo real, no.
