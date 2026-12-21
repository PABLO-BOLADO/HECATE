# Laboratorio Docker — qué está verificado y qué no

El laboratorio vive en [`docker/`](../../docker/README.md). Este documento es su declaración de
honestidad: qué se comprobó, cómo, y qué queda pendiente de ejecutar.

## El hecho que condiciona todo

**Este laboratorio no se ha ejecutado.** La máquina donde se escribió no tiene Docker: se
desinstaló en una fase anterior del proyecto junto con WSL, y reinstalarlo exige reactivar la
característica de virtualización y reiniciar el equipo. Comprobado dos veces: al escribir el
laboratorio, y de nuevo el **2026-10-23** durante la corrección del hallazgo **R3** del audit,
con el mismo resultado:

```text
docker --version          → "docker: NO instalado"
docker compose            → no disponible
Get-Service *docker*      → sin servicios
```

La segunda comprobación importa: una afirmación de «no se puede» que sólo se verificó una vez
es una suposición, no una medición. Volver a comprobarlo es lo que distingue «sigue sin haber
Docker» de «nadie lo intentó después».

Por eso aquí **no hay ninguna cifra de latencia, de throughput ni de tiempo de arranque del
laboratorio**. Inventarlas sería el fallo exacto que el resto de `docs/benchmarks/` existe para
evitar.

## Qué sí está verificado (y con qué método)

Estas comprobaciones se ejecutaron de verdad, en esta máquina, sin Docker:

| Qué | Método | Resultado |
| --- | --- | --- |
| `apply-netem.sh` no tiene errores de sintaxis | `bash -n docker/apply-netem.sh` | código `0` |
| `test-failover.sh` no tiene errores de sintaxis | `bash -n docker/test-failover.sh` | código `0` |
| `docker-compose.yml` es YAML válido y tiene la estructura esperada | `yaml.safe_load` + inspección de servicios, subred y healthchecks | 5 servicios, subred `172.28.44.0/24`, 5 healthchecks |
| Los nombres de servicio del script coinciden con los del compose | lectura cruzada de `docker ps --filter label=com.docker.compose.project` y los servicios declarados | `dp-a`, `dp-b`, `node-a`, `node-b` coinciden |
| Los puertos y rutas del compose coinciden con las banderas reales de los binarios | contraste con `hecate-node --help` y `python -m hecate.dataplane --help` | coinciden |
| Los stubs gRPC de Python viajan en el repositorio | `git ls-files python/hecate/mesh` | 5 ficheros versionados, la imagen no necesita generarlos |
| `protoc` no hace falta en la imagen | lectura de `crates/core/mesh-proto/build.rs` | usa `protoc-bin-vendored` |
| El contexto de build no arrastra 30 GB | medición de `target/` (29,7 GB) y creación de `.dockerignore` | excluido |

## Qué NO está verificado

Nada de esto se puede afirmar hasta que alguien ejecute el laboratorio:

| Qué | Por qué no se puede afirmar |
| --- | --- |
| Que el build de `Dockerfile.node` termina | No se ha construido. Las versiones de `rust:1.88-bookworm` y de las ruedas de PyTorch son las declaradas, no las probadas. |
| Que `Dockerfile.slm` compila llama.cpp | Ídem. Además, fija `LLAMA_CPP_REF=master`, que es una referencia móvil. |
| Que el pipeline arranca y responde | Requiere los contenedores en ejecución. |
| Que `netem` produce la subida de al menos 3 ms | Requiere `tc` real sobre la interfaz del contenedor. |
| Que el failover tarda menos de 8 s | Requiere el fallo real. |
| Que los siete pasos de `test-failover.sh` pasan | No se ha ejecutado ni una vez. |
| Que el modelo Qwen2.5-0.5B arranca en el contenedor | Requiere la descarga y el build. |

## Los siete pasos, y qué demostraría cada uno si se ejecutara

| # | Paso | Qué demuestra | Cómo se sabría que falla |
| --- | --- | --- | --- |
| 1 | Servicios en ejecución | El compose levanta la topología completa | Un servicio en `exited` o un healthcheck que nunca pasa |
| 2 | Red sana responde | El contrato gRPC funciona entre contenedores | `probe` devuelve error o la mediana no se puede calcular |
| 3 | `netem` se nota | La disciplina actúa sobre la ruta real | La subida es menor que `HECATE_MIN_NETEM_RISE_MS` (3 ms por defecto) |
| 4 | Fallo rápido y explícito | Un nodo caído no cuelga la petición | Tarda más de `HECATE_MAX_FAIL_FAST_MS` (8 s) |
| 5 | Recuperación sin reinicios | Basta con arrancar el servicio caído | No responde dentro de `HECATE_RECOVERY_TIMEOUT_S` (25 s) |
| 6 | Partición ≡ caída | El 100 % de pérdida se comporta como un proceso muerto | La petición responde (el `netem` no actúa) o tarda más de 8 s |
| 7 | Vuelta a la línea base | La disciplina se retira de verdad | Deriva mayor que `HECATE_BASE_TOLERANCE_MS` (3 ms) |

Los umbrales están elegidos para no ser frágiles en una máquina compartida **y** para seguir
detectando el problema: un retardo de 5 ms que no se aplica no puede producir una subida de
3 ms, y un cuelgue no se resuelve en 8 s.

## Cómo completar la verificación

En una máquina con Docker:

```bash
docker compose -f docker/docker-compose.yml up -d --build
bash docker/test-failover.sh; echo "salida: $?"
docker compose -f docker/docker-compose.yml down -v
```

Y después, en este documento, sustituir la tabla de «NO verificado» por los resultados reales,
con la fecha, el equipo y la salida literal del script. Lo que **no** hay que hacer es mover
esta tabla a «verificado» sin haber pegado la salida.

## Decisiones de diseño que sí se pueden revisar sin ejecutar

**Por qué una sola imagen para control y datos.** El laboratorio mide comportamiento de un
pipeline completo. Dos imágenes obligarían a mantener dos versiones sincronizadas sin ganar
nada medible, y el punto de fallo más probable de un laboratorio es la desincronización entre
las dos mitades.

**Por qué `tc` dentro del contenedor.** Aplicarlo desde el anfitrión exige `nsenter` con el PID
del contenedor y privilegios sobre el árbol de procesos del sistema. Dentro, el contenedor ya
tiene `NET_ADMIN` sobre su propia interfaz, y no hay forma de degradar por accidente la red del
equipo.

**Por qué una subred fija.** `tc` no entiende de nombres de servicio. Una subred declarada da
IPs predecibles y hace legible el `docker network inspect` cuando algo falla.

**Por qué `slm` está en un perfil aparte.** El modelo real tarda mucho en construirse y no
participa en el enrutado. Ponerlo en el camino crítico del pipeline haría que una caída suya
confundiera los pasos de failover, que es justo lo que la prueba intenta aislar.

**Por qué el `Dockerfile.slm` avisa si falta `MODEL_SHA256`.** La descarga apunta a `main` del
repositorio de HuggingFace, que es una referencia móvil. Se puede fijar con
`--build-arg MODEL_REVISION=<sha>` y verificar con `MODEL_SHA256`; sin el hash, el build es
funcionalmente reproducible pero no byte a byte, y el build lo dice en voz alta en vez de
callarlo.

## Relación con el resto de benchmarks

| Documento | Qué mide | Dónde se midió |
| --- | --- | --- |
| [`hardware-real.md`](hardware-real.md) | Cómputo, memoria, disco, red del equipo | Anfitrión, sin virtualización |
| [`host-guarantee.md`](host-guarantee.md) | Convivencia con el host y degradación de latencia | Anfitrión, con carga externa |
| [`methodology.md`](methodology.md) | Cómo se mide y qué invalida una medición | — |
| `docker-lab.md` (este) | Comportamiento del pipeline bajo red degradada | **Pendiente de ejecutar** |

El laboratorio **no sustituye** a ninguno de los otros. Un resultado de aquí no es comparable
con uno de allí, y mezclarlos en la misma tabla sería el error que
[`methodology.md`](methodology.md) describe.
