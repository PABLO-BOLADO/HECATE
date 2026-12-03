# Medir en dos máquinas físicas

## Estado de ejecución

| | |
| --- | --- |
| **Última revisión** | 2026-10-29 (`v3.4.0`) |
| **Ejecutado** | Simulación local con tres procesos y latencias declaradas distintas: [`benchmarks/two-machines-simulated.md`](../benchmarks/two-machines-simulated.md) |
| **No ejecutado** | En dos máquinas físicas. Requiere acceso a hardware que este entorno no tiene |
| **Bloqueo resuelto en la `v3.4.0`** | La fila 28 de [`audit/divergences.md`](../audit/divergences.md): `--ingress-seed` ya admite `skill:valor` y `latencia:ms`, así que una flota heterogénea se puede montar desde la línea de órdenes |
| **Bloqueo que sigue** | No hay una segunda máquina. Todo lo de este documento que dependa de **dos kernels** sigue sin medir |

La simulación local demuestra la **topología**: que la especialidad declarada decide el destino y
que la latencia declarada desempata entre pares. **No** demuestra nada de lo que depende de la red,
y por eso el documento sigue abierto.

---

Documento de preparación. **La medición en dos máquinas físicas no se ha ejecutado.** Todo lo
medido del proyecto sigue siendo loopback: procesos, mismo kernel, cero cable. Este documento es lo
que hay que hacer el día que haya dos máquinas, con los comandos escritos y las trampas conocidas
por delante.

Lo que **sí** está verificado en loopback y por tanto no hay que redescubrir: el descubrimiento por
gossip, el reenvío entre ingress, el cortacircuitos por par, el pipeline por capas
(`tests/pipeline.rs`), mTLS y el tap. Lo que **no** está verificado es nada que dependa de dos
kernels distintos.

Lo que añadió la `v3.4.0` y ya está probado en un host: **declarar por par su especialidad y su
latencia** (`--ingress-seed id=url[,modelo][,skill:valor][,latencia:ms]`) y que el enrutado las
respete. Ver [`benchmarks/two-machines-simulated.md`](../benchmarks/two-machines-simulated.md).

## 1. Requisitos

| Pieza | Mínimo | Por qué |
| --- | --- | --- |
| Dos máquinas en la **misma LAN** | Sin NAT entre ellas | El descubrimiento publica una IP y el reenvío la usa tal cual. Con NAT, el par anunciado es inalcanzable |
| Rust 1.89 o superior | `rust-version` del workspace | Compilar `hecate-node` en ambas |
| Python 3.10 o superior | Solo para `pytest` y la telomerasa | Si solo se mide el plano de control, no hace falta |
| Puertos libres | `17010/tcp` (datos) y `8080/tcp` (ingress) en cada una | Se pueden cambiar, el documento los usa como referencia |
| Reloj razonablemente sincronizado | — | Las latencias se miden con relojes distintos; ver §6 |

Un tercer equipo es opcional y sirve para una cosa: hacer de cliente. Medir desde una de las dos
máquinas mete su propia carga en la medida.

## 2. Antes de arrancar

```bash
git clone https://github.com/PABLO-BOLADO/HECATE.git && cd HECATE
cargo build --release --bin hecate-node
# solo si se va a usar pytest o la telomerasa:
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
```

Comprobar en cada máquina que el puerto de datos se puede abrir **en la interfaz correcta**, no en
loopback:

```bash
ip -4 addr show scope global | grep inet     # Linux
ipconfig                                     # Windows
```

Anotad las dos IPs. En el resto del documento: `<IP-A>` y `<IP-B>`.

> **Trampa número uno.** `--listen 127.0.0.1:17010` es el valor por omisión y **no es alcanzable
> desde la otra máquina**. Hay que pasar `--listen 0.0.0.0:17010`. Si el puerto queda en loopback,
> el descubrimiento funcionará —el anuncio lleva la IP de `--gossip-host`— y cada reenvío fallará
> con `connection refused`, que parece un problema de firewall y no lo es.

## 3. Arrancar los dos nodos

Nodo A, en la máquina A:

```bash
./target/release/hecate-node serve \
  --node-id nodo-a \
  --model ncm-chat \
  --listen 0.0.0.0:17010 \
  --ingress 0.0.0.0:8080 \
  --layers 0-11 \
  --route 12=<IP-B>:17010 \
  --mock-backend \
  --no-guard \
  --gossip-host <IP-A> \
  --gossip-emit \
  --gossip-ingest \
  --gossip-token 'un-token-que-no-sea-este' \
  --tap /tmp/nodo-a-tap.jsonl
```

Nodo B, en la máquina B:

```bash
./target/release/hecate-node serve \
  --node-id nodo-b \
  --model ncm-chat \
  --listen 0.0.0.0:17010 \
  --ingress 0.0.0.0:8080 \
  --layers 12-23 \
  --mock-backend \
  --no-guard \
  --gossip-host <IP-B> \
  --gossip-emit \
  --gossip-ingest \
  --gossip-token 'un-token-que-no-sea-este' \
  --tap /tmp/nodo-b-tap.jsonl
```

Por qué cada bandera, en una línea cada una:

- `--listen 0.0.0.0:17010` — sin esto no hay plano de datos alcanzable (§2).
- `--layers 0-11` / `--layers 12-23` — el reparto. A ejecuta la primera mitad, B la segunda.
- `--route 12=<IP-B>:17010` — **esto es lo que hace que haya pipeline.** Sin `--route`, el nodo A
  sirve su tramo y no sabe a quién pasarle las activaciones.
- `--gossip-host <IP-real>` — la dirección que se publica en el anuncio. Si se omite, se publica la
  de `--listen`; si esa es `127.0.0.1`, el propio nodo avisa con un `warn` en el arranque.
- `--gossip-emit` y `--gossip-ingest` — uno anuncia, el otro acepta anuncios. **Hacen falta los
  dos, en los dos nodos**, o el descubrimiento es de una sola dirección.
- `--gossip-token` — el ingest acepta `POST /v1/gossip` sin autenticación si no se pone, y avisa.
  En una LAN de laboratorio es tolerable; en cualquier otra red, no.
- `--mock-backend` — no hay modelo real en ninguna de las dos máquinas. Lo que se mide es el
  transporte y el camino de control, **no** la calidad ni la velocidad de un LLM.
- `--no-guard` — el guardián de host cedería recursos por carga de CPU y ensuciaría la medida.
- `--tap` — guarda cada consulta a un par. Sin esto no se puede decir después qué se preguntó.

Para exigir identidad de cliente además de cifrado (opcional, ver `SECURITY.md`), añadir a los dos
nodos `--tls-cert`, `--tls-key` y `--tls-client-ca`, y generar los certificados con la CA que
corresponda. **No se ha probado en dos máquinas**; en loopback está en `tests/tls.rs`.

### 3.bis Declarar a un par sin descubrimiento (`v3.4.0`)

Si el mDNS no funciona en la red, o si lo que se quiere es una **flota heterogénea** sin depender de
que cada nodo anuncie lo suyo, cada vecino se declara a mano:

```bash
--ingress-seed nodo-b=http://<IP-B>:8080,ncm-code,skill:code,latencia:12
```

Los cuatro campos, y qué hace cada uno:

| Campo | Obligatorio | Para qué |
| --- | --- | --- |
| `id` | sí | Identificador del par. Es la clave con la que `/health` publica su skill |
| `url` | sí | Host y puerto **del ingress** (el HTTP), no del plano de datos |
| `modelo` | no | Lo que el par sirve. Sin esto el par se registra pero **no recibe reenvíos** |
| `skill:valor` | no | Su especialidad. **Gana** a la que `--skill modelo=valor` declare para su modelo |
| `latencia:ms` | no | Su latencia **declarada**. Es lo que el router usa para ordenar entre pares |

Dos advertencias que cuestan una tarde cada una:

> **La latencia es declarada, no medida.** Nadie la comprueba; el router la usa tal cual. Sirve para
> montar una flota con latencias distintas a mano, no para afirmar cuánto tarda nadie.

> **Un experto local sin skill gana todo lo que pueda atender.** Si la cabeza tiene motor y su modelo
> no declara especialidad, es de propósito general, casa con cualquier consulta y gana por
> `LOCAL_PREFERENCE_MS = 0`. Para que un par reciba consultas hay que restringir también el local,
> con `--skill <modelo-local>=<algo>`. Lo midió
> [`benchmarks/two-machines-simulated.md`](../benchmarks/two-machines-simulated.md) en su primera
> versión: sin eso, las tres tandas se quedaron en la cabeza.

Un campo con `clave:valor` que no sea `skill` ni `latencia` **es un error de arranque**, no un
modelo: una errata como `skill=math` (con `=` en vez de `:`) se leería como un par que sirve un modelo
llamado `skill=math` y no enrutaría nunca.

## 4. Verificar el descubrimiento

En cualquiera de las dos, contra el ingress del **otro** nodo:

```bash
curl -s http://<IP-B>:8080/health | python -m json.tool
```

Qué mirar, y qué significa cada cosa:

| Campo | Qué debería verse | Qué significa si no |
| --- | --- | --- |
| `alive` | `true` | El nodo no está sirviendo |
| `mode` | `Standalone` al principio, `Cluster` cuando hay pares | Si sigue en `Standalone` con dos nodos vivos, el descubrimiento no ha llegado |
| `skills` | El modelo que declara cada nodo | Vacío = el nodo no anuncia nada que cubra |
| `peers_degraded` | `{}` | Con entradas, el nodo ha dejado de llamar a esos pares tras N fallos |
| `peer_quality` | Vacío o con notas | Es la EWMA de calidad; **no mide nada si no hay `--evaluate-quality`** |
| `discovery_waits` / `discovery_rescued` | Sube con peticiones que llegan antes que el anuncio | Si `rescued` es 0 y `waits` alto, se está esperando de más |
| `peer_queries_sent` / `answered` | Ambos suben | `sent` sin `answered` = el fan-out pregunta y nadie contesta |

Prueba directa del ingest, para separar «no anuncia» de «no acepta»:

```bash
curl -s -X POST http://<IP-A>:8080/v1/gossip \
  -H 'Authorization: Bearer un-token-que-no-sea-este' \
  -H 'Content-Type: application/json' \
  -d '{"node_id":"prueba","address":"<IP-B>","port":17010,"models":["ncm-chat"]}' \
  -w '\n%{http_code}\n'
```

Un `401` significa token distinto; un `200` y `skills` sin cambiar en `/health` significa que el
registro lo rechazó por otra razón y hay que leer el log del nodo A.

> **Trampa número dos.** El token tiene que ser el **mismo** en los dos nodos. Con tokens distintos
> el síntoma es silencioso desde un lado: el que emite ve el `401` en su log, no en el otro `health`.

## 5. Verificar el pipeline

```bash
curl -s -X POST http://<IP-A>:8080/v1/completions \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"dos mas dos","model_id":"ncm-chat"}' \
  | python -m json.tool
```

Qué mirar en la respuesta:

- `forwarded: true` — la petición **salió** del nodo A. Si es `false` y el nodo B está vivo, el
  reenvío no está ocurriendo y lo que se está midiendo no es un pipeline.
- `routing_note` — dice a quién se reenvió. Debe nombrar al nodo B.
- `served_by` — quién contestó de verdad.
- `spread` / capas en la nota, si aparecen: confirman que el tramo lo ejecutó el nodo esperado.

La prueba que de verdad importa es el tap de los dos lados:

```bash
curl -s 'http://<IP-B>:8080/v1/tap/export?limit=5' | python -m json.tool
```

Con `--tap` encendido en B, cada petición que A le reenvió **tiene** que aparecer ahí con
`source_node: "nodo-a"`. Si el tap de B está vacío y el de A no, la petición se quedó en A.

## 6. Verificar el fallover, y saber qué esperar

```bash
# 1. Con los dos vivos, una petición tiene que ir y volver.
# 2. Matar el nodo B (Ctrl-C en su terminal, o kill <pid>).
# 3. Volver a pedir, cronometrando:
time curl -s -X POST http://<IP-A>:8080/v1/completions \
  -H 'Content-Type: application/json' -d '{"prompt":"hola","model_id":"ncm-chat"}'
```

**Lo que va a pasar hoy, y conviene decirlo antes de medirlo:** la petición **falla**. Un salto del
pipeline es un punto único de fallo ([ADR 0022](../adr/0022-pipeline-failover.md), fila 22 de
`divergences.md`, severidad alta). La tabla de reenvío tiene una dirección por capa y no hay
reintento; el plazo hasta el error lo pone la pila TCP al conectar contra un puerto que ya no
escucha, y en loopback se midió en ~2 s
([`benchmarks/pipeline-failover.md`](../benchmarks/pipeline-failover.md)).

Lo que hay que medir, entonces, no es «¿se recupera la petición?» —no se recupera— sino **cuánto
tarda en fallar** y **cuándo vuelve a funcionar la siguiente**:

```bash
# Tras matar B, ¿qué dice A de sus pares?
curl -s http://<IP-A>:8080/health | python -c 'import json,sys; d=json.load(sys.stdin); print(d["mode"], d["peers_degraded"])'
```

`peers_degraded` debe nombrar al nodo B con un contador que sube hasta
`peer_failure_threshold`. Eso es el cortacircuitos: A deja de pagar el plazo en cada petición.
Y si B vuelve a arrancar, un acierto lo devuelve a la lista
(`registrar_exito`), así que el cortacircuitos se cierra solo.

Volver a arrancar B y repetir la petición: debe funcionar otra vez **sin reiniciar A**, porque el
`failover()` del plano de control ya reparó la ruta.

## 7. Qué medir

| Métrica | Cómo | Dónde se publica |
| --- | --- | --- |
| **Latencia p50 / p95** | `hecate-node bench --nodes 2 --layers 12 --requests 200 --concurrency 1,8 --compute-latency-ms 5 --json` | JSON de `bench` |
| **Caudal** | El mismo `bench` a concurrencia fija; peticiones por segundo del JSON | JSON de `bench` |
| **Tasa de éxito** | Peticiones con `200` sobre total; el propio `bench` la cuenta, y el tap la confirma | `bench` + `--tap` |
| **Latencia del salto** | Diferencia entre `latency_ms` de A y de B para la misma petición | `routing_note` y el tap de los dos |
| **Tiempo hasta el error** | `time curl` con B muerto (§6) | Medida manual |

`--compute-latency-ms` no es opcional en esta medición: sin latencia inyectada el mock responde en
microsegundos y lo que sale es el coste de TCP, no el camino caliente. Es el mismo aviso que da la
ayuda del subcomando.

Y una advertencia sobre relojes: `latency_ms` de cada nodo se mide con **su** reloj. Si las dos
máquinas no están sincronizadas, restar marcas de tiempo de una y otra no da nada. Mientras no haya
NTP fiable, medir la latencia del salto **desde el cliente** restando el tiempo de ida y vuelta de
una petición local, no restando `timestamp` entre ficheros de tap.

## 8. Plantilla de resultados

Rellenar una tabla por escenario. No borrar las filas vacías: que quede claro qué falta.

### 8.1 Sano, dos máquinas

| Escenario | Conc. | Peticiones | p50 (ms) | p95 (ms) | Caudal (req/s) | Éxito |
| --- | --- | --- | --- | --- | --- | --- |
| loopback, referencia | 1 | 200 | 0,88 | 15,68 | — | 100/100 |
| dos máquinas, `--mock-backend` | 1 | 200 | | | | |
| dos máquinas, `--mock-backend` | 8 | 200 | | | | |

La fila de loopback es de [`benchmarks/scale-10.md`](../benchmarks/scale-10.md) y **no es
comparable** con las otras dos: allí son diez procesos en un kernel, aquí dos máquinas con un cable
en medio. Se deja para que el contraste sea explícito y no para restarlo.

### 8.2 Un nodo caído

| Medida | Valor | Notas |
| --- | --- | --- |
| Tiempo hasta el error, tras matar B | | Debe rondar el plazo de conexión, no colgarse |
| `peers_degraded` tras 3 fallos | | Debe nombrar a B |
| Peticiones siguientes, con B caído | | Deben fallar rápido, sin pagar el plazo entero |
| Recuperación al volver a arrancar B | | Sin reiniciar A |

### 8.3 Con mTLS (opcional)

| Caso | Esperado | Medido |
| --- | --- | --- |
| Cliente sin certificado | Sin respuesta (TLS 1.3 deja completar el `connect`, el rechazo llega al pedir) | |
| Cliente con certificado de la CA | `200` en `/health` | |
| Latencia p50 con mTLS | Anotar el coste del handshake; es por conexión, no por petición | |

## 9. Lo que este documento no promete

- **No se ha ejecutado.** Ninguno de los comandos de arriba se ha corrido en dos máquinas, y por eso
  el documento dice qué esperar en cada paso en vez de dar resultados.
- **No mide un modelo.** `--mock-backend` sirve texto falso. Todo lo que salga de aquí es transporte
  y plano de control. La calidad de lo que el enjambre responde sigue sin instrumento
  ([`targets.md`](../targets.md) §2.3).
- **No arregla el SPOF.** Si al matar B la cadena se rompe, es la fila 22, no un fallo de la
  medición. La implementación de la opción B2 del ADR 0022 es lo que lo arreglaría.
- **No dice si el enjambre es mejor que un nodo.** Eso es [`benchmarks/k-comparison.md`](../benchmarks/k-comparison.md),
  y su conclusión es que depende de la agregación y no del número de nodos.
