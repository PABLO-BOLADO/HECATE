# Auditoría de concurrencia y fugas de recursos

Alcance: `mesh-worker-net`, `mesh_orchestrator`, `host_guard`. Se revisó cada `tokio::spawn`,
cada `Arc<Mutex<…>>` y cada `JoinHandle` del plano de control, buscando dos cosas: que toda
tarea tenga un camino de cancelación y que ningún recurso sobreviva al componente que lo creó.

**Resultado: dos defectos reales encontrados y corregidos, uno de ellos una fuga de sockets en
producción.** El resto del inventario es correcto.

---

## 1. Fuga de conexiones en `Worker::serve_with_shutdown` (corregida)

### El defecto

```rust
// antes
loop {
    tokio::select! {
        () = &mut shutdown => break,
        accepted = self.listener.accept() => {
            let (stream, peer) = accepted?;
            let state = Arc::clone(&self.state);
            tokio::spawn(async move {           // ← el JoinHandle se descarta
                let _ = handle_connection(stream, peer, state).await;
            });
        }
    }
}
info!(node = %node_id, "worker detenido");
Ok(())
```

`tokio::spawn` devuelve un `JoinHandle`. Al descartarlo, la tarea queda **detachada**: nadie
puede esperarla ni abortarla. Consecuencias al detener el worker:

- el `TcpStream` de cada conexión viva sigue abierto y el cliente no recibe EOF;
- el `Arc<WorkerState>` no se libera (cada tarea retiene una copia);
- la función devuelve `Ok(())` y registra «worker detenido» **mientras las tareas siguen
  corriendo**. El log miente.

En un reinicio de nodo esto se convierte en sockets huérfanos que el sistema no cierra hasta
que el cliente se cansa, y en un `WorkerState` que sobrevive a su dueño.

### La corrección

```rust
let mut connections: tokio::task::JoinSet<()> = tokio::task::JoinSet::new();
loop {
    tokio::select! {
        () = &mut shutdown => break,
        accepted = self.listener.accept() => {
            let (stream, peer) = accepted.map_err(|source| io_error("accept", source))?;
            let state = Arc::clone(&self.state);
            connections.spawn(async move {
                if let Err(error) = handle_connection(stream, peer, state).await {
                    debug!(%peer, %error, "conexión terminada");
                }
            });
        }
        // Recoge las conexiones que terminan solas para no acumular handles de tareas
        // ya finalizadas durante una sesión larga.
        Some(_) = connections.join_next(), if !connections.is_empty() => {}
    }
}
let abandoned = connections.len();
connections.shutdown().await;         // aborta y espera: los sockets se cierran de verdad
if abandoned > 0 {
    warn!(node = %node_id, abandoned, "conexiones cortadas al detener el worker");
}
```

`JoinSet::shutdown` aborta todas las tareas y **espera a que terminen**, así que al volver de
`serve_with_shutdown` ninguna conexión sigue viva. La rama `join_next` evita que un servidor de
larga duración acumule handles de tareas ya finalizadas.

### La prueba de que el test detecta el fallo

`crates/mesh-worker-net/tests/concurrency.rs::shutdown_cancels_open_connections` abre 8
conexiones, detiene el worker y exige que cada socket devuelva EOF en menos de 2 s.

Se comprobó en las dos direcciones:

```
# con el código original
test shutdown_cancels_open_connections ... FAILED
  la conexión 0 siguió abierta tras el shutdown

# con la corrección
test shutdown_cancels_open_connections ... ok
```

Un test de regresión que no falla con el código defectuoso no es un test de regresión. Este
falla.

> Nota de método: la primera comprobación dio un falso verde porque `Copy-Item` conservó la
> marca de tiempo antigua del fichero y cargo reutilizó el binario ya compilado. Un
> `LastWriteTime = Get-Date` forzó la recompilación y el fallo apareció. Si un test de
> regresión no falla al revertir el arreglo, hay que sospechar del caché antes que del test.

---

## 2. Un worker podía quedarse en `Paused` indefinidamente (corregido)

El requisito era explícito: *«verifica que el `HostResourceGuard` no puede dejar un worker en
estado `Paused` permanentemente»*. **Sí podía.**

### El defecto

`should_throttle` usaba un único umbral de recuperación para los dos estados degradados:

```rust
let resume_below = (self.cpu_threshold - self.hysteresis).max(0.0);  // 0.70 - 0.10 = 0.60
```

Salir de `Paused` exigía bajar del **umbral de degradación**, no del de pausa. Con la política
por defecto, un host estabilizado entre 0.60 y 0.70 mantenía el estado degradado, y ahí se
sumaba el segundo problema: `NodeWorker::active_variant()` devuelve `None` mientras está
pausado, así que `enforce` entraba en la rama *«no hay variante activa que degradar»* y volvía
a pausar. Bucle cerrado:

```
host al 65 %  →  throttled=true (sigue > 0.60)  →  Downgrade
             →  active_variant() = None (pausado)  →  pause("no hay variante activa")
             →  host al 65 %  →  …
```

Un host al 65 % no es un host crítico (`pause_threshold` es 0.92). La IA se quedaba apagada
para siempre sin que nada estuviera en peligro.

### La corrección, en dos partes

**a) La pausa tiene su propio escalón de recuperación.** `GuardState` distingue `paused` de
`throttled`, y el umbral de salida depende del estado:

```rust
let resume_below = if state.paused {
    (self.pause_threshold - self.hysteresis).max(self.cpu_threshold)   // 0.82
} else {
    (self.cpu_threshold - self.hysteresis).max(0.0)                    // 0.60
};
```

Queda una escalera de dos peldaños: de `Paused` se sale bajando de 0.82, y de degradado se
sale bajando de 0.60. Antes los dos peldaños estaban colapsados en el más bajo.

**b) Un worker pausado se reanuda antes de concluir que no hay nada que degradar.**

```rust
ThrottleAction::Downgrade { .. } => {
    // Un worker pausado no expone variante activa, pero puede tener una cargada
    // esperando. Reanudar antes de decidir evita el bucle "pausado → no hay nada
    // que degradar → pausado".
    if worker.active_variant().is_none() {
        worker.resume()?;
    }
    let Some(active) = worker.active_variant().cloned() else { /* pausa legítima */ };
    …
```

**c) Pausar cuando no queda variante más ligera ya no es automático.** Si la decisión viene
del margen de histéresis y la carga está por debajo del umbral de degradación, el nodo ya está
cediendo todo lo que puede y detenerlo no protege a nadie:

```rust
let load = metrics.effective_load();
if load < self.cpu_threshold {
    return Ok(EnforcementReport {
        action: ThrottleAction::Downgrade {
            from: active.variant_id.clone(),
            to: active.variant_id.clone(),
            reason: format!("carga del host {load:.2} por debajo de {:.2}: \
                             {} ya es la variante más ligera que cabe, se mantiene",
                            self.cpu_threshold, active.variant_id),
        },
        changed: false,
        active_variant: Some(active.variant_id.clone()),
    });
}
```

La pausa por falta de variante más ligera **sigue existiendo** cuando la carga es realmente
alta (`>= cpu_threshold`), que es el caso que protegía el comportamiento original. El test
`a_load_ramp_only_moves_downhill` —que exige pausar al 86 %— sigue pasando.

### Las pruebas

| Test | Qué fija |
| --- | --- |
| `host_guard::tests::a_paused_worker_recovers_on_a_host_that_is_merely_busy` | rampa hasta pausar, después 65 % → el worker **sirve** otra vez |
| `host_guard::tests::pause_never_outlives_a_non_critical_host` | 200 evaluaciones seguidas al 65 % → **200/200 sirviendo** |
| `host_guard::tests::a_full_ramp_reaches_pause_and_recovers` | (ya existía) la rampa sigue pausando y recuperando |

El test nuevo **falló** con el código anterior en el `assert!(worker.is_paused())` invertido
del paso al 65 %, y pasa con la corrección. Los 66 tests de `mesh_orchestrator` siguen verdes.

---

## 3. Inventario de `spawn`, `Mutex` y `Arc` — lo que se revisó y está bien

### Tareas

| Ubicación | Qué hace | ¿Tiene cancelación? |
| --- | --- | --- |
| `mesh-orchestrator::Cluster` | un task por nodo | **sí** — `NodeEntry.task: Option<JoinHandle>` y `stop()` hace `abort()` |
| `mesh-worker-net::worker` | conexiones del listener | **sí** (tras la corrección) — `JoinSet::shutdown` |
| `mesh-worker-net::transport` | `spawn` de eco en tests | **sí** — `JoinHandle` abortado al final del test |
| `hecate-node::bench` | servidor de eco | **sí** — abortado explícitamente |

No se encontró ninguna otra tarea lanzada y olvidada.

### Cerrojos

- Cada operación toma **un** mutex y lo suelta antes de la siguiente. No hay dos cerrojos
  anidados en ningún camino, así que no puede haber orden de adquisición invertido.
- `PeerPool` usa `Arc<Mutex<HashMap<…>>>`; `send` hace checkout, intercambio y checkin, y abre
  conexión nueva si la reutilizada falla. La prueba
  `peer_pool_releases_every_socket_on_clear` confirma que `clear()` suelta todos los sockets.
- `WorkerState` usa `RwLock` para `routing` y `d_model`, y atómicos para los contadores. Los
  atómicos son `Relaxed` a propósito: son telemetría, no sincronización.
- `HostResourceGuard` **no puede envenenarse de forma permanente**: usa
  `PoisonError::into_inner()` en `should_throttle` y `reset`, así que un pánico con el cerrojo
  tomado no deja el guardián inutilizable.

### `Arc` y ciclos

`WorkerState` no guarda referencias a `Worker` ni a `PeerPool` de vuelta; `PeerPool` no conoce
a `WorkerState`. No hay ciclos de `Arc`, así que no hay memoria que sólo se libere al terminar
el proceso.

---

## 4. Un fallo de concurrencia en la propia prueba (documentado por honestidad)

El primer test de apagado usaba `Notify::notify_waiters()` para disparar el `shutdown`. Ese
método **sólo despierta a who ya está esperando**: si la notificación llega antes de que la
tarea del worker alcance el `notified().await`, se pierde y el worker nunca se detiene. El test
pasaba por casualidad según el orden de arranque.

Se cambió a `notify_one()`, que **almacena un permiso** y por tanto no depende del instante.
Es exactamente el tipo de carrera que esta auditoría busca en el código: apareció en el código
de prueba, que es donde es más fácil que pase inadvertida.

---

## Estado

| Elemento | Estado |
| --- | --- |
| `shutdown_cancels_open_connections` | ✅ pasa · ❌ con el código anterior (verificado) |
| `shutdown_without_connections_is_immediate` | ✅ |
| `completed_connections_do_not_accumulate_handles` | ✅ |
| `peer_pool_releases_every_socket_on_clear` | ✅ |
| `concurrent_forwards_do_not_deadlock` | ✅ |
| `free_addr_is_actually_free` | ✅ |
| `a_paused_worker_recovers_on_a_host_that_is_merely_busy` | ✅ · ❌ con el código anterior |
| `pause_never_outlives_a_non_critical_host` | ✅ |
| `cargo test --workspace` | 404 tests, 0 fallos |
| `cargo clippy --workspace --all-targets` | limpio |

Pendiente y fuera de alcance de esta auditoría: el listener no limita cuántas conexiones
acepta (`max_concurrent` cuenta peticiones, no conexiones). Un cliente que abra conexiones y no
hable retiene un socket y una tarea hasta que salte el timeout de lectura. Se anota como deuda
en `docs/benchmarks/host-guarantee.md`.
