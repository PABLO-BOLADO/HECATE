# Caminos calientes: inventario, cerrojos y `spawn`

Un *hot path* aquí es el código que se ejecuta por petición o por token, cuyo coste se
multiplica por el tráfico. La regla es simple: en el camino caliente no hay logging verboso,
ni asignaciones evitables, ni cerrojos exclusivos que se puedan evitar.

## 1. Inventario de caminos calientes

| Camino | Frecuencia | Dónde | Presupuesto |
| --- | --- | --- | --- |
| Recepción/reenvío de activaciones | cada petición y cada salto | `mesh-worker-net::worker::handle_forward` | p50 < 1 ms por salto |
| Enrutamiento | cada petición del plano de control | `mesh-router::route_request` | puro, sin E/S |
| `should_throttle` / `enforce` | cada ciclo de telemetría (~1 s) | `mesh-orchestrator::host_guard` | frío de facto |
| `assign_layers` | arranque y cambio de topología | `mesh-scheduler` | frío de facto |
| Framing (`Frame::read_from` / `write_to`) | cada mensaje | `mesh-worker-net::frame` | parte del anterior |

Los dos últimos son «calientes» sólo por nombre: `assign_layers` se ejecuta al arrancar y
`host_guard` una vez por segundo. Se documentan para dejar claro que **no** se optimizan, y
por qué: gastar complejidad ahí no compra nada.

## 2. Cerrojos: inventario y decisión

Todos los cerrojos del workspace, con su justificación. La regla del proyecto: `Arc<Atomic…>`
para contadores, `RwLock` cuando la lectura domina, `Mutex` cuando hay mutación o el crítico
es trivial.

| Cerrojo | Tipo | ¿En el hot path? | Decisión |
| --- | --- | --- | --- |
| `WorkerState::d_model` | `tokio::sync::RwLock` | **sí** | **Optimizado**: era `write()` por petición |
| `DataPlane::channel` | `tokio::sync::RwLock` | **sí** | **Optimizado**: era `Mutex` |
| `Telomerase::channel` | `tokio::sync::RwLock` | sí (ronda de expansión) | **Optimizado**: era `Mutex` |
| `WorkerState::routing` | `tokio::sync::RwLock` | **sí** | **Se mantiene** (ver 2.1) |
| `PeerPool::inner` | `tokio::sync::Mutex` | **sí** | **Se mantiene** (ver 2.2) |
| `HostResourceGuard::state` | `std::sync::Mutex` | no | **Se mantiene** (ver 2.3) |
| `NodeRegistry::nodes` | `std::sync::Mutex` | no | **Se mantiene** (ver 2.4) |
| `WorkerClient::stream` | `tokio::sync::Mutex` | sí (cliente) | **Se mantiene** (ver 2.5) |

Contadores (`served`, `failed`, `in_flight`, `ewma_us`) son `AtomicU64`/`AtomicU32` con
`Ordering::Relaxed`: son telemetría, no sincronización, y no ordenan nada.

### 2.1 `WorkerState::routing` — se mantiene `RwLock`

Se lee en cada salto (`routing.get(&(layer_end + 1))`) y se escribe sólo al reconfigurar la
topología. Es el caso de manual de `RwLock`: la lectura domina por órdenes de magnitud.

No se convierte en un mapa inmutable porque **cambia en caliente**: el crecimiento modular
del clúster añade destinos sin reiniciar el nodo. Sustituirlo por un `arc_swap` eliminaría el
`await`, pero añade una dependencia y un tipo nuevo para ahorrar un `await` sobre un
`RwLock` no contendido; no compensa hoy.

### 2.2 `PeerPool::inner` — se mantiene `Mutex`

`checkout` hace `guard.get_mut(&peer)?.pop()`, y `checkin` hace `entry(peer).or_default()
.push(stream)`: las dos operaciones necesitan `&mut HashMap`, así que un `RwLock` no serviría
(el camino rápido también pediría escritura). El crítico es un `pop`/`push` sobre un `Vec`:
nanosegundos, sin `await` dentro. `Mutex` es la elección correcta.

Lo que **sí** importa aquí es no retenerlo: el intercambio de red ocurre fuera del cerrojo.
Si se moviera dentro, toda la latencia del vecino se serializaría por nodo.

### 2.3 `HostResourceGuard::state` — se mantiene `std::sync::Mutex`

Es `std::sync::Mutex` y no `tokio::sync::Mutex` a propósito: el crítico es leer y escribir un
`struct { throttled: bool, paused: bool }`, sin `await`. Con el `Mutex` asíncrono se pagaría
un registro en el reactor de tokio para una operación de dos bytes.

El cerrojo se envenena si el que lo tiene entra en pánico, y por eso `should_throttle` y
`reset` usan `PoisonError::into_inner()`: un pánico ajeno no puede dejar el guardián
inutilizable, que es justo el fallo que la auditoría de la fase 5 encontró en otra forma.

### 2.4 `NodeRegistry::nodes` — se mantiene `Mutex`

Igual que el anterior: `std::sync::Mutex` sobre un `BTreeMap`, sin `await` dentro, y con
`PoisonError` tratado. No está en ningún camino caliente (se toca al descubrir o podar nodos).

### 2.5 `WorkerClient::stream` — se mantiene `Mutex`

El crítico abarca el intercambio completo con el worker porque la conexión no admite
peticiones cruzadas: dos respuestas en el mismo socket se mezclarían. Es un cerrojo
**funcional**, no un accidente. Un `RwLock` aquí permitiría dos lectores simultáneos sobre el
mismo `TcpStream`, que es exactamente el error que el pool evita al prestar una conexión a un
solo consumidor.

## 3. Optimizaciones aplicadas en la fase 6

### 3.1 `d_model`: fuera el cerrojo exclusivo del camino caliente

**Antes**, en `handle_forward`:

```rust
let d_model = {
    let mut guard = state.d_model.write().await;   // write() en CADA petición
    if *guard == 0 {
        *guard = header.cols.max(1);
    }
    *guard
};
```

El campo se inicializa una vez y a partir de ahí es de sólo lectura. Pero `RwLock` serializa
a los escritores: **todas** las peticiones concurrentes del nodo hacían cola en un cerrojo
exclusivo para leer un `u32` que ya no cambiaba.

**Después**:

```rust
let mut d_model = *state.d_model.read().await;     // lectura compartida
if d_model == 0 {
    let mut guard = state.d_model.write().await;   // sólo la primera vez
    if *guard == 0 {
        *guard = header.cols.max(1);
    }
    d_model = *guard;
}
```

### 3.2 Traza: mover en vez de clonar

```rust
// antes:  let mut trace = header.trace.clone();
// después: let mut trace = header.trace;
```

`header` se consume en la función (`Frame { header, payload } = frame`), así que la copia era
un `Vec<String>` completo —una `String` por nodo visitado— asignado en **cada salto**. El
préstamo lo permite porque `HopHeader` no implementa `Drop`: se mueve un campo y los demás se
siguen leyendo.

### 3.3 Canales gRPC: `Mutex` → `RwLock`

`DataPlane::channel` y `Telomerase::channel` guardan `Option<Cliente>`. El patrón es
asimétrico: casi todas las llamadas sólo leen el cliente ya creado y lo clonan (barato,
multiplexa sobre HTTP/2); sólo la primera —o la primera tras un fallo— lo escribe.

Detalle que importa: el guard de lectura se suelta en su propio bloque **antes** de pedir el
de escritura, porque el `RwLock` de tokio no es reentrante y pedir `write()` teniendo
`read()` en la misma tarea se queda bloqueado para siempre. Y tras tomar el de escritura se
vuelve a comprobar el `Option`, porque otra tarea pudo conectar mientras se cambiaba de
cerrojo.

### 3.4 `const` en lo que se resuelve en compilación

Los umbrales que no dependen del entorno ya eran `const` (`EWMA_ALPHA`, `IDLE_PER_PEER`,
`DEFAULT_CPU_THRESHOLD`, `DEFAULT_MEMORY_THRESHOLD`, `DEFAULT_PAUSE_THRESHOLD`,
`DEFAULT_HYSTERESIS`, `MAX_ACCURACY_LOSS`, `MAX_HOST_LOAD_FOR_ELIGIBILITY`, `INT4_MIN/MAX`,
`DEFAULT_GROUP_SIZE`, `TERNARY_VALUES`). Se revisaron y no quedaba ningún literal mágico
repetido en el camino caliente que mereciera promoción.

Los que **no** se promueven, a propósito:

- `Duration::from_secs(5)` del timeout: es configuración, y `WorkerConfig` ya la expone como
  campo mutable. Un `const` aquí sólo escondería que es un valor por defecto.
- `max_concurrent: 4`, `d_model: Some(24)` del orquestador: son parámetros de arranque que
  dependen de la topología, no constantes del algoritmo.
- El nombre del modelo por defecto: se interpola en telemetría y se puede cambiar por CLI.

### 3.5 Los `tokio::spawn` y su camino de cancelación

Regla: un `spawn` sin cancelación es una fuga. Inventario tras la fase 5:

| Spawn | Cancelación |
| --- | --- |
| `Worker::serve_with_shutdown` (conexiones) | `JoinSet` + `shutdown().await` (corregido en 0.5.1) |
| `Cluster` (una tarea por nodo) | `NodeEntry::task: Option<JoinHandle>` + `abort()` en `stop()` |
| `transport.rs` (eco de test) | `JoinHandle` abortado al final del test |
| `hecate-node bench` (servidor de eco) | abortado explícitamente |

Ninguno queda detachado.

## 4. Medición antes/después

Medido en el equipo de `docs/benchmarks/hardware-real.md`, binario de **release**,
`hecate-node bench --mock --nodes 3 --requests 600 --concurrency 1,8,32`, tres repeticiones
por configuración, con el mismo equipo y de forma consecutiva para reducir la deriva del host.

| Concurrencia | Antes (rps) | Después (rps) | Antes p50 / p95 | Después p50 / p95 |
| --- | --- | --- | --- | --- |
| 1 | 2 536 · 2 483 · 1 940 | 2 228 · 2 171 · 2 313 | 0,374 / 0,562 ms | 0,449 / 0,625 ms |
| 8 | 7 028 · 7 177 · 7 928 | 7 820 · 7 853 · 8 025 | 0,902 / 1,221 ms | 0,904 / 1,245 ms |
| 32 | 10 557 · 11 042 · 10 816 | 11 272 · 11 037 · 11 183 | 2,870 / 3,827 ms | 2,680 / 3,569 ms |

### Conclusión honesta: no hay mejora demostrable

Las diferencias caen **dentro del ruido de ejecución**. En concurrencia 1 la línea base oscila
entre 1 940 y 2 536 rps (±13 %), un rango mayor que la diferencia entre antes y después.

Por qué el benchmark no puede mostrar el cambio:

1. **El plano de datos es simulado e instantáneo.** Sin latencia de cómputo, una petición
   pasa por el cerrojo en nanosegundos y la probabilidad de encontrarlo contendido es baja.
   Con un plano de datos real (decenas de ms por fragmento) el cerrojo se solaparía y la
   serialización sería visible.
2. **El coste dominante es TCP y framing**, no el cerrojo. A 11 000 rps el tiempo se va en
   `read`/`write` de sockets y en la (de)serialización del encabezado.
3. **El `Vec<String>` de la traza** tiene 3 elementos en un pipeline de 3 nodos: moverlo
   ahorra tres asignaciones por salto, que a 11 000 rps no llegan a 1 % del tiempo.

**El cambio se mantiene por corrección estructural, no por un número.** Eliminar una
exclusión mutua innecesaria del camino caliente es correcto aunque hoy no se mida: es un
punto de serialización que crecería con la carga y que no cuesta nada quitar. Lo que **no**
se hará es presentar esta tabla como una mejora de rendimiento: no lo es.

### Cómo habría que medirlo

Para obtener un número que signifique algo, el benchmark necesita un plano de datos con
latencia realista (o un `sleep` inyectado equivalente al cómputo de un fragmento) y medir el
**p99 bajo saturación**, que es donde la serialización se manifiesta. Queda anotado como
trabajo pendiente, no como resultado.

## 5. Guardia: los benchmarks exigen el binario de release

En `debug` el benchmark de cómputo da **0,49 GFLOPS** frente a **34-37 GFLOPS** en release:
70× menos. Ese número no es un detalle de rendimiento, alimenta el `tier` del nodo y la
variante de modelo que el selector le asigna. Un nodo capaz clasificado como `low` recibe una
variante diminuta y el clúster rinde mal por una decisión tomada con un número falso.

Por eso `bench` y `profile` **se niegan** a ejecutarse desde un binario de debug:

```text
$ cargo run -p hecate_node -- bench --mock
error: `bench` mide rendimiento y este binario está compilado en debug
(los GFLOPS salen ~70x por debajo y el tier del nodo queda mal clasificado).
```

`--allow-debug` lo permite si el número no se va a usar para decidir. `scripts/verify.sh`
comprueba que la negativa ocurre de verdad (no basta con que el código exista: se ejecuta y se
verifica el fallo).

## 6. Qué no se ha optimizado, y por qué

- **`route_request`**: es aritmética pura sobre un `BTreeMap` de nodos (unidades). Validar
  los nodos en cada llamada (`node.validate()`) cuesta, pero el grafo cambia en caliente y
  validar en el borde es lo que impide enrutar a un nodo con latencia `NaN`. Se prefiere
  correcto a rápido.
- **Serialización**: se serializa el encabezado a JSON en cada trama. Un formato binario
  ahorraría ancho de banda, pero rompe la legibilidad del protocolo, que es lo que permite
  depurar un pipeline a mano con `nc`. No se cambia sin una alternativa igual de depurable.
- **`payload.to_vec()`** en `handle_forward`: `prost` exige `Vec<u8>` para el mensaje gRPC,
  así que la copia desde `Bytes` es inevitable sin cambiar el `.proto` a `bytes`. Se documenta
  como coste aceptado, no como descuido.
