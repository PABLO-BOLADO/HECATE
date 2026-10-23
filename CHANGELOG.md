# Historial de cambios

Todos los cambios relevantes de este proyecto se documentan aquí.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el
versionado sigue [SemVer](https://semver.org/lang/es/). La versión se declara **una sola
vez**, en `[workspace.package] version` de `Cargo.toml`; `pyproject.toml` la lee de ahí y
`scripts/check_versions.py` comprueba que este fichero y `CITATION.cff` no se queden atrás.

## [Unreleased]

## [0.7.0] - 2026-10-22

Fase de endurecimiento y medición. **No se añade ninguna capacidad de IA.** Se cierran deudas
de la fase 6, se verifica con propiedades invariantes y se documenta lo que no se pudo medir.

### Corregido

- **Un nodo sin GPU dedicada sólo podía ejecutar ternario.** its trataba min_vram_gb como
  requisito de VRAM, así que un portátil con gpu_vram_gb = 0.0 rechazaba int8, int4 y fp16
  aunque tuviera 48 GB de RAM libre. Ahora, sin acelerador, el mínimo se compara contra la RAM.
- **La huella declarada ignoraba las escalas de grupo.** esident_gb cuenta sólo los códigos;
  cada grupo de 32 pesos lleva además una escala f32. La variante int4 declaraba 1,75 GB y
  ocupa 2,19 GB (**+25 %**); la ternaria declaraba 0,30 GB y ocupa 0,45 GB (**+50 %**). Como
  its decidía con esa cifra, un nodo con 2,3 GB de VRAM aceptaba int4 y se quedaba sin
  memoria al cargarla. its usa ahora storage_gb; esident_gb se conserva como densidad
  de información para comparar variantes.
- Cinco hallazgos de uff --select ALL corregidos en el código (no suprimidos): 	ry/except
  dentro de un bucle, docstring no imperativo, import local, anotación numérica redundante y
  aserción compuesta.

### Añadido

- ench --compute-latency-ms N: latencia de cómputo inyectada en el plano de datos simulado.
  Sin ella el mock responde en microsegundos y el benchmark mide TCP, no el camino caliente.
- Pruebas basadas en propiedades: proptest (8 propiedades de scheduler y router) y
  hypothesis (9 propiedades de cuantización). Encontraron los dos defectos de huella
  descritos arriba y dos invariantes mal planteadas en los propios tests.
- Fuzz determinista de 60 s sobre framing y bucle de conexión (just fuzz): 2,3 millones de
  casos de bytes basura y 10 500 conexiones sin pánico ni bloqueo.
- just pedantic: clippy::pedantic con la lista de excepciones justificada una a una en
  Cargo.toml. Fuera de esa lista no queda ni un aviso.
- just check incluye ahora check_hosting_links.py --offline (enlaces internos, sin red).
- docs/portability.md, scripts/simulate_portability.py, scripts/compare_footprint.py.
- docs/benchmarks/methodology.md reescrito: qué se mide, con qué, cuántas veces y **qué no**.

### Medido

Con el binario de release, en el equipo de docs/benchmarks/hardware-real.md.

- **A/B de las optimizaciones de la fase 6, con 5 ms de cómputo inyectado y mediciones
  intercaladas** (5 pares A/B a concurrencia 32): sin optimizar **613,8 rps**, optimizado
  **614,2 rps**. Diferencia **+0,07 %**, dentro del ruido. Conclusión: el cerrojo no está
  contendido; las optimizaciones se mantienen por corrección estructural, no por rendimiento.
- Lección metodológica: la comparación secuencial de la fase 6 («681 → 627 rps») medía deriva
  térmica del equipo, no el cambio. Intercalar A/B eliminó la diferencia.
- Pipeline con 5 ms por fragmento: p50 ≈ 49,9 ms, ~615 rps a concurrencia 32, 0 errores.
- Fuzz: 2,3 M casos de framing, 10 500 conexiones basura, el worker sigue sirviendo.

### No medido (y por qué)

- **Los tres nodos del plan siguen sin perfilar**: no hay acceso de red a Geekom, T14 ni el
  ThinkPad antiguo. Sus perfiles son **declarados**, no medidos, y así están marcados en
  docs/portability.md y en llms.txt.
- La garantía del 30 % de CPU/RAM sólo está verificada en este equipo.
- La garantía de latencia bajo carga **sigue sin cumplirse** (2,31× frente a 2×); no se ha
  retocado el umbral para que pasara.

### Defectos conocidos abiertos

- **El selector no penaliza la falta de acelerador.** cceleration_ratio vale 1,0 sin GPU y
  el dispositivo de referencia del catálogo sí tiene acelerador, así que un nodo de 64 GB sin
  GPU recibe la misma variante (p16) que uno con dos RTX 3080. Cambia las decisiones de
  todas las máquinas: merece un ADR, no un parche al final de esta fase.

### Cambiado

- **El repositorio canónico pasa a la organización `PABLO-BOLADO`.** La cuenta personal
  `PABLO-BOLADO` quedó marcada (*flagged*) por el antispam de GitHub y devuelve `404` a
  cualquier visitante sin sesión, aunque el dueño lo vea público. El repositorio se replicó en
  `github.com/PABLO-BOLADO/HECATE` con los 24 commits y las etiquetas `v0.3.0`–`v0.6.0`, y todas
  las URL publicadas —sitio, `Cargo.toml`, `pyproject.toml`, `CITATION.cff`,
  `.well-known/ai.txt` y `llms.txt`— apuntan ya al owner nuevo.
- **Se retira Codeberg de la estrategia de alojamiento.** Nunca se usó: no había cuenta ni
  remoto. La propuesta de `docs/hosting.md` de la 0.6.0 se sustituye por la migración a la
  organización, y los metadatos dejan de anunciar un espejo que no existía.

### Conocido y no bloqueante

- **La visibilidad anónima sigue devolviendo `404`.** GitHub rechazó la transferencia del
  repositorio (`422 · Repository transfers not available for this account`), así que el
  contenido se replicó con `git push` en un repositorio nuevo de la organización. Aun así,
  `github.com/PABLO-BOLADO/HECATE` y la propia página de la organización devuelven `404` a
  visitantes sin sesión, mientras la API los describe como públicos: la marca que afecta a la
  cuenta viaja también a su namespace. **Con sesión iniciada todo funciona** —crear
  repositorios, `push`, etiquetas, issues—, así que no bloquea el desarrollo; solo limita la
  audiencia. Para recuperar esa visibilidad hay que apelar en
  `Account Questions → Appeal a flagged account`. El detalle y las comprobaciones están en
  `docs/hosting.md`.

## [0.6.0] - 2026-10-22

Fase de consolidación: **no se añade ninguna capacidad de IA**. Se formaliza el control de
versiones, se limpia el camino caliente y se prepara el repositorio para ser descubrible.

### Añadido

- `justfile` como superficie única de tareas (`just check`, `just audit`, `just doctor`).
  Se escribe para PowerShell y sh, porque en Windows no hay `sh` en el PATH.
- `CONTRIBUTING.md`: política de ramas, Conventional Commits y flujo de PR.
- `docs/scm.md`: segmentación `crates/core` / `crates/experimental` y criterios de promoción.
- `docs/performance/hot-paths.md`: inventario de caminos calientes y justificación de cada
  cerrojo que se conserva.
- `docs/hosting.md`: estrategia de alojamiento con Codeberg como fuente canónica.
- `llms.txt`, `.well-known/ai.txt` y `CITATION.cff` para visibilidad y citación.
- `scripts/check_versions.py`, `scripts/check-scaffolding.sh`, `scripts/check-llms-txt.sh`
  y `scripts/check_hosting_links.py`.
- `crates/experimental/` como destino documentado de los crates no promovidos.
- `bench` y `profile` se niegan a ejecutarse desde un binario de debug (`--allow-debug`
  lo permite explícitamente).

### Cambiado

- **Estructura del workspace**: los ocho crates se mueven a `crates/core/` con `git mv`,
  conservando su historial.
- **Versión única**: `pyproject.toml` deja de declarar la versión y la lee de `Cargo.toml`
  con la fuente `regex` de hatchling (el equivalente a `version-source` de maturin). Se
  descarta maturin porque no hay extensiones PyO3: el plano de datos es Python puro.
- **`mesh-proto/build.rs`** busca `proto/hecate.proto` subiendo directorios en vez de
  subir un número fijo de niveles; antes, mover el crate rompía la compilación.
- **Hot path de reenvío**: `d_model` ya no coge cerrojo exclusivo en cada petición y la
  traza del encabezado se mueve en lugar de clonarse.
- **Canales gRPC** de `DataPlane` y `Telomerase`: `Mutex` → `RwLock` con camino rápido de
  lectura compartida.
- `.gitattributes` corregido: sus reglas de `linguist-generated` apuntaban a una ruta que
  ya no existe desde que el paquete vive en `python/hecate/`.

### Corregido

- El `HostResourceGuard` podía dejar un worker en `Paused` indefinidamente (ver 0.5.1).

### Medido

- Pipeline de 3 nodos: p50 0,39 / 0,89 / 2,68 ms a concurrencia 1 / 8 / 32; sin errores.
- Huella del plano de control: CPU p50 8,1 % del equipo, RAM 0,02 %.
- **La garantía de latencia bajo carga del host no se cumple**: 2,31× a concurrencia 32
  frente al objetivo de 2×. Documentado en `docs/benchmarks/host-guarantee.md`.
- Las optimizaciones del camino caliente **no muestran mejora medible** en el benchmark
  con plano de datos simulado (las diferencias caen dentro del ruido). Se mantienen por
  corrección estructural, no por un número.

## [0.5.1] - 2026-10-22

Auditoría de fiabilidad. Sólo correcciones; ninguna función nueva.

### Corregido

- **Fuga de conexiones** en `Worker::serve_with_shutdown`: cada conexión se lanzaba con
  `tokio::spawn` y el `JoinHandle` se descartaba, así que al detener el worker los sockets
  seguían abiertos, el cliente no recibía EOF y el `Arc<WorkerState>` no se liberaba
  mientras el log decía «worker detenido». Ahora se rastrean en un `JoinSet` y se abortan
  con `shutdown().await`.
- **`Paused` permanente**: la salida de la pausa usaba el umbral de degradación menos el
  margen (0,60) en vez del de pausa menos el margen (0,82), y como un worker pausado no
  expone variante activa, `enforce` lo volvía a pausar. Un host estabilizado al 65 % dejaba
  la IA detenida indefinidamente.
- **Protocolo sin autenticación**: cualquiera con acceso al puerto podía leer la topología
  (`Describe`) y consumir cómputo (`Forward`). Se añade un token de enjambre por trama,
  con comparación en tiempo constante y rechazo que no filtra metadatos.
- **`DeviceAwareModelZoo.load_variant`** no comprobaba el catálogo y construía un módulo a
  partir de metadatos sin validar; ahora falla con un mensaje que lista las variantes
  disponibles.

### Añadido

- `docs/audit/` (concurrencia, cuantización, seguridad de red), `docs/incidents/git-authorship.md`
  y `docs/benchmarks/hardware-real.md` + `host-guarantee.md`.
- Fixture de paridad de cuantización Rust↔Python y comprobación de deriva en `verify.sh`.

## [0.5.0] - 2026-10-22

### Añadido

- `mesh-profiler`: perfilado real del nodo (GFLOPS, ancho de banda, disco, red) con
  procedencia declarada por campo y clasificación en tiers.
- `mesh-scheduler`: model zoo con catálogo versionado y selector device-aware.
- `mesh-orchestrator::host_guard`: cesión de recursos al host con histéresis, degradación
  escalonada y pausa.
- `hecate-node zoo` y `hecate-node guard`.

## [0.4.0] - 2026-10-21

### Añadido

- Transporte con pool de pares y `TCP_NODELAY`.
- Partición de grano fino (cabezas de atención y sub-bloques FFN).
- Reparto de expertos MoE con el tronco replicado.
- Crecimiento modular del clúster y JWPL (JEV).

## [0.3.0] - 2026-10-20

### Añadido

- Telomerasa: expansión por LoRA y fusión federada de adaptadores.
- Crecimiento coordinado con la ronda de telomerasa en el orquestador.
- Documentación de arquitectura, protocolo de crecimiento y enrutamiento.

## [0.2.0] - 2026-10-19

### Añadido

- Enrutamiento multi-modelo, failover por réplicas y ciclo de vida de nodos.
- Layout del enjambre y `plan_swarm`.

## [0.1.0] - 2026-10-18

### Añadido

- Arquitectura híbrida Rust + Tokio / Python + PyTorch sobre gRPC.
- Estructura inicial del repositorio con verificación local.


