# Failover · qué hay hoy en el código y qué no

> Ticket T4 del prompt 71. Documento de estado, no de plan. Cada afirmación lleva su comando.
>
> La pregunta que responde: **¿el failover que el prompt 71 pide ya existe en el camino de la
> petición, o hay que construirlo?** Respuesta corta: hay un mecanismo, no es el que el backlog
> citaba, y no está en el sitio que se creía.

## 1 · `CellFailover` no está en el camino de la petición

```
$ git grep -n "CellFailover" -- crates/
crates/core/hecate-node/tests/four_metrics.rs:43:use mesh_orchestrator::{CellFailover, FALLOS_PARA_CAIDA};
crates/core/hecate-node/tests/four_metrics.rs:1090:        let mut failover = CellFailover::nuevo();
crates/core/mesh-orchestrator/src/cell_failover.rs:63:pub struct CellFailover {
crates/core/mesh-orchestrator/src/lib.rs:30:pub use cell_failover::{CellFailover, FALLOS_PARA_CAIDA, SinAlternativa};
```

Cero coincidencias en `crates/core/hecate-node/src/ingress.rs`. Lo que hace `CellFailover` es elegir
**célula del banco de calidad** cuando la elegida deja de puntuar, sobre un volcado estático. Eso no es
failover de nodos y no toca el camino de la petición.

El backlog heredado lo citaba como si fuera el mecanismo de disponibilidad. No lo es.

## 2 · El mecanismo que sí existe: `PeerReliability`

```
$ git grep -n "PeerReliability" -- crates/core/hecate-node/src/ingress.rs
ingress.rs:631:pub struct PeerReliability {
ingress.rs:1477:    reliability: PeerReliability,
ingress.rs:1890:            reliability: PeerReliability::new(config.peer_failure_threshold),
```

Es un cortacircuitos **por par**, con dos constantes:

| constante | valor | línea |
| --- | --- | --- |
| `PEER_FAILURE_THRESHOLD_DEFAULT` | **3** fallos | 539 |
| `PEER_DEMOTION_COOLDOWN` | **30 s** de espera | 547 |

Y una limitación que decide todo lo demás, escrita en la cabecera del propio fichero (línea 12): el
cliente HTTP de `mesh-worker-net/src/backend/http.rs` trabaja **«sin TLS, sin keep-alive, sin
reintentos»**.

## 3 · Qué implica eso para el RTO

- El cortacircuitos aparta a un par que falla, pero **no reintenta la petición en otro par**. La
  petición que encontró al par caído se pierde.
- El umbral es 3 fallos, así que el par no se aparta hasta el tercero.
- Sin reintentos en el cliente, el nodo no puede recuperar la petición perdida por sí mismo.

Por eso la política que se midió en la vía D es del **cliente**: una ruta recordada, que ante el primer
fallo pasa al par y no vuelve. Con esa política el corte cuesta 1 petición de 70 (1,43 %) y el ingress
del superviviente responde en 45,8 ms.
([`../benchmarks/route-d-v41.md`](../benchmarks/route-d-v41.md).)

**El RTO no lo determina `PeerReliability`.** Lo determina lo que haga el cliente cuando su nodo
desaparece. Poner un reintento en el cliente HTTP del nodo cambiaría eso, y es un cambio de código que
**no se ha hecho**: la vía D se midió sin él.

## 4 · Lo que no existe, y no se va a simular

| lo que el prompt pide | estado en el código |
| --- | --- |
| reintento de la petición en otro par | **no existe** (línea 12: «sin reintentos») |
| failover de nodo en el camino de la petición | **no existe**; `PeerReliability` aparta, no sustituye |
| detección de caída por latencia | no existe; sólo por fallo de conexión |
| consenso sobre quién es el primario | no existe; el primario lo declara la semilla |

La Regla 10 prohíbe simular hardware bloqueado. Aquí no hay hardware bloqueado: hay una capacidad que
**no está escrita**. Se documenta como ausente, que es distinto de bloquearla.
