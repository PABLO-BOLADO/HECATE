# Latencia entre nodos: qué transporte elige HECATE y por qué

> Documento de investigación aplicada. Cada cifra lleva su procedencia: **[medido aquí]**,
> **[citado]** (viene del informe de investigación del proyecto) o **[sin verificar]**
> (no he podido reproducirla ni contrastarla con la fuente primaria en esta máquina).

## 1. El problema

En un pipeline de inferencia, cada token atraviesa todos los nodos. La red no es "el
cable": está en el camino crítico una vez por tramo. Si un modelo se parte en 4 etapas
y cada salto cuesta 3 ms, se han añadido 9 ms por token a un presupuesto que en una GPU
doméstica ronda los 40–60 ms. El 15–20 % del tiempo se va en mover bytes.

La pregunta correcta no es "¿cuál es el transporte más rápido?" sino **"¿cuánto de mi
presupuesto de latencia puedo gastar en red antes de que la paralelización deje de
compensar?"**.

## 2. Comparativa

| Transporte | RTT típico | Copia | Notas |
| --- | --- | --- | --- |
| gRPC sobre HTTP/2 con sidecar Envoy | ≥ 3× TCP **[citado]** | 2+ | El sidecar añade un salto de proceso y serialización extra |
| gRPC sobre HTTP/2 directo | ~0.5–1 ms LAN | 2 | Lo que usa hoy el plano de datos de HECATE |
| TCP con framing propio | ~0.25 ms loopback, ~0.2–0.8 ms LAN **[medido aquí, loopback]** | 2 | `TCP_NODELAY`, sin handshake por petición |
| QUIC (UDP + TLS 1.3) | ~1 RTT inicial, 0-RTT después | 2 | Multiplexado sin bloqueo de cabeza de línea |
| RDMA / RoCEv2 | 5–10 µs **[citado]** | 0 | *Kernel bypass*, *zero-copy*, requiere NIC RoCE |
| mRPC sobre TCP | 32.8 µs mediana **[citado]** | 2 | RPC de microsegundos: *event loop* por núcleo, sin colas centrales |
| mRPC sobre RDMA | 7.6 µs mediana **[citado]** | 0 | El mismo diseño, otro verbo |
| BURST | 25.2 % de la latencia de TCP **[citado]** | — | Además 12× más rápido estableciendo conexión **[citado]** |

Dos observaciones sobre la tabla:

1. **La diferencia real es de dos órdenes de magnitud**, no de un 30 %. Pasar de TCP a
   RDMA no es una optimización incremental: cambia qué topologías son viables. Un
   pipeline de 8 etapas con 0.25 ms por salto paga 2 ms; con 8 µs paga 0.06 ms.
2. **gRPC es el suelo, no el techo.** El mismo informe señala que un sidecar Envoy más
   que triplica la mediana. HECATE usa gRPC para el plano de datos por su contrato
   tipado, pero eso fija un suelo de milisegundos que conviene tener presente.

## 3. Qué implementa HECATE hoy

`crates/mesh-worker-net/src/transport.rs`:

* `TransportEngine` — trait con `send`/`recv` asíncronos, `backend()`, `expected_rtt()` y
  contadores de tráfico. El orquestador no sabe qué backend hay debajo.
* `TcpEngine` — motor completo: framing `u32` big-endian + payload, `TCP_NODELAY`,
  límite de 64 MiB por trama, exclusión mutua interna para que varias tareas compartan
  el motor sin entrelazar tramas **[medido aquí: 14 tests, incluido uno de 8 emisores
  concurrentes]**.
* `probe_rdma()` — sonda real: en Linux comprueba `/dev/infiniband/uverbs0` y
  `/sys/class/infiniband`; en Windows devuelve `available = false` con el motivo escrito
  en el resultado. No finge.
* `select_backend()` / `open()` — eligen el mejor backend disponible y **devuelven la
  nota de degradación**, para que perder RDMA sea visible en los logs y no silencioso.

## 4. Lo que no está implementado, y por qué

**El camino de datos RoCEv2 no existe en este repositorio.** No es un olvido ni un
`todo!()`: es una decisión que se puede auditar.

* La API de RDMA en Linux es `libibverbs` (`rdma-core`). En Windows no existe; el
  equivalente es NetworkDirect, con otra API y otra NIC.
* Este equipo **[medido aquí]** corre Windows 11, no tiene `/dev/infiniband` y sus
  adaptadores (Intel I219-V y Wi-Fi 7 BE201) **no soportan RoCE**:
  `Get-NetAdapterRdma` no devuelve ningún adaptador.
* Escribir un motor `libibverbs` que no puedo compilar ni ejecutar aquí produciría
  exactamente lo que el proyecto prohíbe: código que parece funcional y no lo es, con
  `cargo build` roto en la máquina del autor.

Por la misma razón **no hay variante `Quic` en el enum**: un valor que siempre devolviera
error sería un stub disfrazado. Añadir QUIC (`quinn`) implica añadir la variante *y* el
motor en el mismo cambio, y arrastra una dependencia nativa (`ring`/`aws-lc`) que exige
toolchain de C.

### La ruta concreta para añadir RoCEv2

1. `crates/mesh-worker-net/Cargo.toml`: dependencia `rdma-core-sys` (o bindings propios),
   detrás de `[features] rocev2 = []`.
2. `RoceV2Engine` en `transport.rs`: abrir *protection domain*, crear *queue pair*,
   registrar memoria (`ibv_reg_mr`) una vez por buffer y reutilizarla — ahí está el
   *zero-copy*: sin `reg_mr` por mensaje, el coste es µs; con él, es ms.
3. Añadir `TransportBackend::RoceV2` a `open_strict` y quitar el `Unsupported`.
4. Añadir un test de integración que sólo corra con `#[cfg(feature = "rocev2")]`.

El trait, la sonda y la selección ya están preparados para ese cambio: el orquestador no
tendría que tocar una línea.

## 5. MPQUIC y enlaces heterogéneos

En un clúster doméstico los enlaces no son equivalentes: un nodo por Wi-Fi, otro por
Ethernet, otro porPLC. gRPC sobre MPQUIC puede conmutar tráfico entre rutas y acercarse
a la latencia de la mejor ruta disponible **[citado]**. Es una técnica de **resiliencia**,
no de latencia mínima: no baja el suelo, evita el acantilado cuando una ruta se degrada.

HECATE no la implementa. Lo que sí hace, y es el mismo objetivo por otra vía, es la
cadena de *failover* de `mesh-router`: si un nodo cae, la petición se reengancha a otra
réplica del mismo modelo antes de degradar.

## 6. Decisión

| Situación | Backend |
| --- | --- |
| NIC RoCE disponible (Linux + rdma-core) | RoCEv2 (pendiente de implementar el motor) |
| Cualquier otra | TCP con framing propio |

Y una regla de diseño que no cambia con el backend: **el coste de red entra en el modelo
de coste del planificador**. `PlanOptions::hop_ms` es el precio de un salto, y
`plan_fine_grained` lo suma por etapa. Un plan que gana por reparto pero pierde por saltos
se rechaza solo.
