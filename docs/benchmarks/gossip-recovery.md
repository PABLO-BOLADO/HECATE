# Un par que vuelve con otra dirección: reencuentro por gossip

- **Fecha:** 2026-10-29
- **Versión:** 3.3.0
- **Test:** `crates/core/hecate-node/tests/gossip_recovery.rs::un_par_que_vuelve_con_otra_direccion_es_reencontrado_por_gossip`
- **Máquina:** una, loopback, binario de depuración

## 1. Por qué este documento existe

El gossip estaba probado como **registro**: un anuncio mete un nodo en el registro. No estaba
probado como **actualización**, y ese es el caso que se da de verdad: un contenedor que se
reprograma, un proceso que se reinicia con `:0`, una máquina que cambia de IP en DHCP. Todos
conservan el `node_id` y estrenan dirección.

La pregunta concreta: si `nodo-b` estaba en el registro apuntando al puerto 51234 y muere, y luego
vuelve en el 51890, ¿la cabeza **reemplaza** la entrada o se queda con la dirección muerta hasta que
el TTL la borre? La segunda respuesta también acaba funcionando, pero con un hueco de minutos que el
operador no ve.

## 2. Qué hace el test

1. Levanta **A** (`nodo-a`, modelo `ncm-chat`) con `--gossip-ingest`.
2. Levanta **B** (`nodo-b`, modelo `ncm-math`) con `--gossip-emit --gossip-ingest`, anunciándose a A.
   A **no** tiene ninguna semilla de B: la única vía por la que A puede saber de B es el anuncio.
3. Pide `ncm-math` a A y exige que conteste B (`served_by == "nodo-b"`, `forwarded: true`).
4. **Mata B.** Sus dos puertos dejan de escuchar.
5. Levanta **B′** con el **mismo** `node_id`, **puertos nuevos**, anunciándose a A.
6. Pide `ncm-math` otra vez y espera a que vuelva a contestar B.

El paso 6 **prueba por sí solo** que A aprendió la dirección nueva: el puerto viejo está muerto, así
que una respuesta correcta no puede venir de la entrada antigua del registro.

## 3. Lo medido

| Métrica | Valor |
| --- | --- |
| Nodos | 3 procesos: A, B (muere) y B′ |
| Reencuentro | **20 ms** desde que B′ escuchaba, con un intervalo de anuncio de 200 ms |
| Duración del test | **1,6 s** (arrancar tres procesos incluidos) |
| Repeticiones | 3 ejecuciones seguidas, idénticas en resultado y en tiempo |

**Veinte milisegundos con un anuncio cada doscientos** significa que el reencuentro ocurrió en el
primer anuncio que llegó después de que A estuviera escuchando, no en el segundo ni en el tercero. La
entrada vieja se reemplaza; no se espera a que caduque.

## 4. Dos desviaciones del ticket, y por qué

- **El intervalo de gossip es de 200 ms, no de 5 s.** El ticket decía «espera 30 segundos (el
  intervalo de gossip por defecto)». El valor por defecto real es **5000 ms** (`--gossip-interval-ms`,
  `main.rs:186`), no 30 s: la premisa del ticket era falsa. El test usa 200 ms para no tardar medio
  minuto en algo que se mide igual, y la espera se hace **sondeando**, no durmiendo: en cuanto A
  aprende, el test sigue. El mecanismo probado es el mismo; lo único que cambia es cuánto se espera.
- **`--peer-failure-threshold 0`.** Con el umbral por omisión (3), tres peticiones fallidas seguidas
  apartan al par durante `PEER_DEMOTION_COOLDOWN` (30 s) y el test mediría el **cortacircuitos** en
  vez del gossip. Con `0` el cortacircuitos queda desactivado y lo que se mide es sólo el
  reencuentro. El cortacircuitos tiene sus propias pruebas en `ingress.rs`.

## 5. Lo que este documento NO afirma

- **No mide una partición de red.** Matar el proceso no es lo mismo que perder paquetes: aquí el
  camino de vuelta es el mismo desde el primer instante. Un caso con `iptables` o `netem` de por
  medio es otra prueba, y la del laboratorio Docker existe aparte
  (`docs/benchmarks/netem.md`, `docs/benchmarks/udp-loss.md`).
- **No mide difusión a más de un salto.** Son dos nodos hablando directamente. El reenvío de
  anuncios entre nodos existe (`gossip_relay`) y tiene su propia prueba, pero no es lo que mide
  esto.
- **No mide cuánto tarda el TTL en borrar un nodo caído.** Se mide el reemplazo, que es el camino
  bueno. Cuánto tarda el camino malo —el nodo que **no** vuelve— es una pregunta distinta y no está
  contestada aquí.
- **No mide nada con carga.** Ninguna petición coincide con el anuncio salvo las del propio test.

## 6. Reproducir

```bash
cargo test -p hecate_node --test gossip_recovery -- --nocapture
```

```
gossip · reencuentro en 20 ms desde que B′ escuchaba (intervalo 200 ms)
```
