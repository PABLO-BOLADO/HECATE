# Auditoría de seguridad de la red

## El estado de partida

El protocolo del pipeline hablaba TCP **sin ninguna autenticación**. `HopHeader` no tenía
credencial alguna y `handle_connection` despachaba por `op` directamente. Cualquiera que
alcanzara el puerto podía:

| Operación | Qué revelaba o permitía |
| --- | --- |
| `Health` | estado vivo, carga, variante activa, peticiones servidas y fallidas |
| `Describe` | **topología completa**: qué capas sirve el nodo, `d_model`, siguiente salto |
| `Forward` | **consumir capacidad de cómputo** del nodo, sin límite |
| `Shutdown` | cerrar la conexión del cliente (no el nodo, pero confirma el protocolo) |

En un único equipo con `127.0.0.1` esto es discutible. En cuanto el enjambre cruza una LAN
—que es el caso de uso: Geekom + dos ThinkPad—, cualquier proceso de la red puede enumerar la
topología y usar los nodos como granja de cálculo. `Describe` es el peor: entrega el mapa.

**No se encontró ninguna verificación de origen, ni lista de pares permitidos, ni TLS.**

---

## La corrección: token compartido del enjambre

### Dónde viaja

En **cada trama**, no en un saludo inicial:

```rust
pub struct HopHeader {
    …
    /// Token compartido del enjambre.
    ///
    /// Viaja en cada trama, no sólo en el saludo: una trama se atiende o se rechaza por sí
    /// sola, así que la comprobación no puede depender del estado de la conexión. Un worker
    /// con token configurado descarta cualquier trama que no lo traiga.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub auth: Option<String>,
}
```

En un handshake por conexión la comprobación dependería de estado mutable por socket, y
cualquier trama leída fuera de orden podría saltársela. Con el token en cada trama no hay
estado del que depender. `skip_serializing_if` mantiene el formato anterior intacto cuando no
hay token: los despliegues locales existentes siguen funcionando sin cambios.

### Dónde se comprueba

En `handle_connection`, **antes del despacho y antes de tocar estado**:

```rust
let request_id = frame.header.request_id.clone();
// El token se comprueba antes de tocar el estado y antes de responder cualquier otra
// cosa: una trama sin token no debe poder sondear qué capas sirve un nodo ni cuánta
// carga lleva. La respuesta de error no revela nada más que el rechazo.
if let Some(expected) = state.token.as_deref() {
    let presented = frame.header.auth.as_deref().unwrap_or("");
    if !constant_time_eq(presented.as_bytes(), expected.as_bytes()) {
        state.failed.fetch_add(1, Ordering::Relaxed);
        warn!(%peer, node = %state.node_id, "trama rechazada: token de enjambre inválido");
        let rejection = Frame::new(HopHeader::error(request_id, TOKEN_REJECTION), Vec::new());
        rejection.write_to(&mut stream).await?;
        return Ok(());
    }
}
```

Un único punto de control cubre las cuatro operaciones, incluidas las que se añadan en el
futuro: no hay forma de despachar sin pasar por ahí.

### Comparación en tiempo constante

```rust
fn constant_time_eq(left: &[u8], right: &[u8]) -> bool {
    if left.len() != right.len() {
        return false;
    }
    let mut difference = 0_u8;
    for (a, b) in left.iter().zip(right) {
        difference |= a ^ b;
    }
    difference == 0
}
```

`==` sobre cadenas termina en el primer byte distinto. Medir la respuesta permitiría adivinar
el token byte a byte. Aquí se recorre siempre la misma longitud.

### Lo que el rechazo **no** hace

Ni `Health` ni `Describe` responden con metadatos: el nodo contesta `Op::Error` con
`TOKEN_REJECTION` y cierra. El test lo comprueba campo a campo (`node_id`, `layers`,
`served_requests`, `d_model` todos ausentes), porque un rechazo que filtra la topología no es
un rechazo.

La conexión **se cierra** tras rechazar (EOF verificado): un sondeo masivo no puede acumular
descriptores.

### Propagación

| Componente | Qué hace |
| --- | --- |
| `WorkerConfig::with_token` | el nodo exige token |
| `WorkerClient::with_token` | **inyecta** el token en `call`, no en cada constructor de cabecera — así no se olvida al añadir operaciones |
| `ClusterConfig::with_token` / `with_token(token)` | lo propaga a todos los nodos del clúster |
| `hecate-node serve` | lo lee de **`HECATE_TOKEN`** antes que de `--token` |
| `MdnsDiscovery` | anuncia `auth=1`/`auth=0` |
| `DiscoveredNode::requires_auth` | el orquestador sabe que debe presentar credenciales |

### Por qué el discovery anuncia la necesidad y no el token

El enunciado pedía un token «precompartido en el discovery». Se implementó **anunciando que
hace falta**, no el secreto:

> mDNS es multicast y cualquiera en la LAN puede leerlo. Publicar el token equivaldría a no
> tener autenticación, sólo a tenerla con más pasos.

El token se precomparte fuera de banda: variable de entorno `HECATE_TOKEN` o fichero de
configuración. `--token` existe pero está en segundo lugar, porque los argumentos quedan en el
historial del shell y en la lista de procesos —que en Windows es legible por cualquier usuario
local—.

---

## Las pruebas

`crates/mesh-worker-net/tests/network_auth.rs` — 8 tests, todos en verde:

| Test | Qué fija |
| --- | --- |
| `a_worker_without_a_token_answers_as_before` | sin token, comportamiento idéntico al anterior (no se rompe lo que ya funcionaba) |
| `a_frame_without_the_token_is_rejected` | rechazo + **cero metadatos filtrados** |
| `a_wrong_token_is_rejected_like_a_missing_one` | `""`, un byte distinto, mayúsculas, `"x"` — los cuatro rechazados con el mismo mensaje |
| `the_right_token_opens_the_node` | el token correcto funciona |
| `every_operation_is_behind_the_token` | `Health`, `Describe` y `Shutdown` también están detrás |
| `a_client_with_the_token_talks_to_a_protected_worker` | `WorkerClient` con token ↔ worker con token |
| `a_client_without_the_token_is_told_why` | el error del cliente dice «token de enjambre inválido» |
| `the_rejection_closes_the_connection_after_answering` | EOF tras el rechazo |

Prueba negativa incluida: el worker **sin** token sigue respondiendo, para que el cambio no
rompa despliegues de un solo equipo.

---

## Lo que este token **no** resuelve

Es importante no vender más de lo que hay:

1. **No hay cifrado.** El token y las activaciones viajan en claro. Quien pueda leer el tráfico
   de la LAN lee el token y lo reutiliza. Esto no es TLS y no sustituye a TLS.
2. **El token es único y estático.** Comprometido una vez, comprometido para todo el enjambre
   hasta que se rote a mano. No hay rotación, ni caducidad, ni revocación individual.
3. **No hay identidad por nodo.** Cualquier portador del token es «el enjambre»: no se puede
   distinguir al Geekom del ThinkPad, ni auditar quién pidió qué.
4. **No hay anti-replay.** Una trama capturada se puede reenviar.
5. **Sin token, el nodo está abierto.** El valor por defecto sigue siendo `None`. Es cómodo para
   desarrollo y peligroso en red; el modo seguro depende de que alguien configure la variable.
   Un despliegue en LAN sin `HECATE_TOKEN` no está protegido y **no avisa de ello**.

### Recomendación, por orden de valor

1. **Exigir token cuando la dirección de escucha no es loopback.** Es una comprobación de tres
   líneas en `WorkerConfig::new` o en `serve`, y convierte el olvido en un error de arranque en
   vez de en una brecha silenciosa. Es la corrección con mejor relación coste/riesgo.
2. TLS (o `rustls` sobre el mismo framing) si el enjambre sale alguna vez de una LAN de
   confianza.
3. Rotación de token con solapamiento (aceptar el viejo y el nuevo durante una ventana).
4. Identidad por nodo con el mismo token como secreto de enrolamiento.

Nada de esto se ha implementado: son funciones nuevas, y esta fase es de auditoría.

---

## Nota sobre el resto de la superficie de red

- `127.0.0.1:8123` / puertos de worker: se comprobó con `Get-NetTCPConnection` que las
  instancias locales escuchan **sólo en loopback**, no en `0.0.0.0`.
- `mesh-discovery` no tiene entrada de datos propia: sólo publica y navega mDNS.
- `bench` levanta servidores de eco efímeros en `127.0.0.1:0`, abortados al terminar.
- No se encontró ningún `unwrap()` sobre entrada de red en el camino de `handle_connection`:
  una trama malformada devuelve `WorkerError`, no un pánico.
