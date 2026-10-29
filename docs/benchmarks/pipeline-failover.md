# El pipeline con un nodo caído: lo que se mide y lo que no existe

- **Fecha:** 2026-10-29
- **Versión:** 3.1.0
- **Test:** `crates/core/hecate-node/tests/pipeline.rs::matar_el_nodo_del_medio_corta_la_cadena_pero_los_extremos_siguen_vivos`
- **Subcomando implicado:** `hecate-node serve --layers L-M --route …`

## 1. La premisa del ticket era falsa

El ticket pedía, literalmente:

> matar el nodo 2 y verificar que 1 y 3 siguen respondiendo **con menos capacidad** usando
> `redundancy_map`.

Eso describe un failover **en el salto**: la cabeza detecta que su vecino no está y elige otro.
El salto no tiene nada de eso.

| Qué se creía | Qué hay |
| --- | --- |
| La tabla de reenvío admite alternativas por capa | `worker.rs:88` — `pub routing: BTreeMap<u32, SocketAddr>`: **una** dirección por capa |
| El worker reencamina si el vecino falla | `worker.rs:727` — `routing.get(&(layer_end + 1))` y reenvía a lo que haya; no hay segunda opción que probar |
| Si el envío falla, se reintenta | `worker.rs:741` — el `timeout` devuelve `WorkerError::Peer` y **no hay reintento**: la petición termina en error |
| `redundancy_map` se consulta al reenviar | `redundancy_map` vive en el planificador y el router (`mesh-scheduler/src/plan.rs`, `mesh-router/src/route.rs`), y el worker **nunca lo lee** en el camino de reenvío |

### El failover existe, pero en el otro plano

Esto no es «no hay failover». Es «el failover no está donde el ticket lo pone»:

- `mesh-router/src/route.rs:188` — `failover()` reconstruye la ruta usando `redundancy_map`,
  empalmando sustitutos vivos y, si falta alguna capa, degradando el modelo.
- `mesh-orchestrator/src/lib.rs:677` — `handle_failure` lo invoca desde el bucle de
  monitorización (`monitor_loop` → `monitor_once` → `handle_failure`).
- `mesh-orchestrator/src/lib.rs:478` — `rewire` reconstruye las tablas de reenvío.

Es una acción del **plano de control**, disparada por un sondeo de salud, y **no rescata una
petición ya en vuelo**: cuando el orquestador repara la ruta, la petición que chocó con el nodo
muerto ya recibió su error. La cadena se repara para la siguiente petición, no para la que estaba
dentro.

## 2. Lo que sí se mide

Tres nodos reales —`a` (capas 0-3) → `b` (4-7) → `d` (8-11)—, tres `MockDataPlane` en proceso, y
un `kill` a `b` a mitad del experimento.

| Observación | Valor medido |
| --- | --- |
| Cadena entera, antes del `kill` | traza `["a","b","d"]`, `last_layer = 11` |
| Cadena con `b` muerto | **error**, tres intentos: `2044,5 / 2048,9 / 2050,5 ms` |
| Error devuelto | `nodo remoto a: nodo remoto b: no se pudo abrir un flujo: … (os error 10061)` |
| Proceso `a` tras el fallo | vivo |
| Proceso `d` tras el fallo | vivo |
| `d` preguntado por sus capas (`forward(8, …)`) | `ok`, traza `["d"]`, `last_layer = 11` |

Lectura honesta de la tabla: **el fallo es de la cadena, no de los nodos**. Los procesos siguen
vivos y la cola sigue computando lo suyo; lo que desaparece es la cadena, porque el tramo 4-7 no
tiene sustituto y nadie lo busca.

### Los ~2 s del fallo, y por qué no se explican con el código de este repositorio

Los tres intentos cuestan lo mismo, así que no es el cierre del flujo que el pool tenía abierto
(el primer intento pagaría ese coste y los siguientes no). Tampoco hay nada que espere en el
camino: `pool.rs:123-135` hace **un** intento, `pool.connect` hace **una** conexión, y
`client.rs` no duerme en ninguna rama. El plazo lo pone la pila TCP al abrir un flujo contra un
puerto que ya no escucha, y este documento no lo atribuye a nada más.

Se deja escrito porque importa operativamente: **un salto muerto no falla rápido**. Quien diseñe
un presupuesto de latencia tiene que contar con ~2 s por salto roto, no con un rechazo inmediato.

## 3. Qué NO demuestra esto

- **No demuestra failover.** No lo hay en el salto, y el test falla a propósito si algún día
  aparece: el `match` que espera un `Err` entra en pánico con un mensaje que pide reescribir el
  documento antes de publicarlo. Un test que describe el código de hoy tiene que romperse cuando
  el código cambie.
- **No mide el failover del plano de control.** `route.rs:577` y siguientes ya prueban
  `failover()` con planes reales; este fichero no lo repite.
- **No usa `/health`.** `--listen` es el plano de trabajo (habla el transporte de tramas, no
  HTTP): un `GET /health` ahí devuelve un cierre sin respuesta. El ingress HTTP es `--ingress`,
  otro puerto. La vida de los nodos se comprueba con `Child::try_wait`, que es la medida directa
  y no añade un segundo puerto por nodo a un test que no va de HTTP.

## 4. Qué haría falta para que la afirmación del ticket fuera cierta

Una de las dos, y hay que elegir:

1. **Failover en el salto.** Que `routing` guarde más de un destino por capa y que el worker
   pruebe el siguiente cuando el primero no contesta. Es un cambio de tipo (`BTreeMap<u32,
   SocketAddr>` → algo con alternativas), de protocolo de decisión y de medición: hay que
   definir qué se hace si dos alternativas están vivas y cuál se elige, porque «el siguiente de
   la lista» no es una política.
2. **Declarar que un salto es un punto único de fallo.** Es lo que el código hace hoy. Entonces
   la redundancia se pone **en la cadena** (varias cadenas, o réplicas por tramo elegidas antes
   de empezar), no en el salto, y el documento de redundancia tiene que decirlo.

Lo que no vale es lo de en medio: prometer tolerancia a la caída de un nodo del medio mientras el
reenvío siga teniendo una sola dirección.

## 5. Reproducir

```bash
cargo test -p hecate_node --test pipeline -- --nocapture
```

Imprime la latencia p50 de los dos caminos y la línea del fallo:

```
cadena rota tras matar el nodo del medio: 2044.5 / 2048.9 / 2050.5 ms (intentos sucesivos) · error: …
```
