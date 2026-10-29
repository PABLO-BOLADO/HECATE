# Auditoría del objetivo inicial

> ¿Se ha desvirtuado HECATE respecto a lo que el autor declaró? Esta es la respuesta, con la
> evidencia de [`lineage.md`](lineage.md) y [`divergences.md`](divergences.md).
>
> **Nada de este documento es una opinión sobre la calidad del trabajo.** 38 507 líneas de
> Rust con clippy pedante limpio, 828 tests, 299 de Python y 22 puertas locales no son un
> accidente: son ingeniería seria. La pregunta aquí es otra — si esa ingeniería construyó el
> producto que se pidió.

---

## 1. ¿Se ha desvirtuado el proyecto?

**Veredicto: Parcialmente.**

No es un «sí» porque nada de lo construido es humo: el transporte funciona, el failover está
medido, el perfilado de hardware es real y la verificación local es de las mejores que se
pueden encontrar en un proyecto de este tamaño. Y no es un «no» porque **el eje que define el
producto no está construido**: la declaración inicial no pedía un enrutador de modelos, pedía
una IA partida por capas que se vuelve más densa al juntar máquinas.

### Por qué no es un «sí»

El proyecto ha cumplido con holgura los tres objetivos que se pueden verificar desde el plano
de control:

1. **Cada hardware con su IA adaptada.** `mesh-profiler` mide GFLOPS, ancho de banda, VRAM y
   disco; `model_zoo` elige variante por perfil; hay tests en Rust y en Python y un fixture
   congelado. Este objetivo está **mejor** de lo que se prometió.
2. **Sin depender de la nube.** 22 puertas ejecutables en local y un hook `pre-push`. No hay
   `.github/` con acciones de test: la afirmación se puede comprobar en un clon sin red.
3. **Auditoría y comprobación total.** Es el eje donde el proyecto superó su propia promesa:
   828 tests, clippy pedante sin avisos fuera de la lista justificada, y —lo más raro—
   publicar las medidas que van **en contra** del propio diseño (QUIC más lento que TCP en
   `v1.7.0`, desmentido en `v1.8.0`).

Además, la honestidad del código es real, no retórica. Los docstrings dicen lo que falta
antes de que un auditor lo pregunte: `FrameProjection` escribe «**No está entrenada**»;
`Ble`/`LoRa` dicen «**No implementado**: sólo declarado» en la misma línea de la declaración;
`classify_skill` avisa de que llamarlo Skill-MoE «sería el tipo de exageración» que el
proyecto evita. Un proyecto que miente no escribe eso.

### Por qué no es un «no»

Porque **lo que el binario hace hoy no es lo que el objetivo describe**, y la diferencia no es
de grado:

- **No hay pesos entrenados.** El fragmento NCM se inicializa con `torch.manual_seed` y se
  congela (`layer_fragment.py:252,257`). No hay ni un `.pt` versionado. La inferencia devuelve
  tensores con la forma correcta y significado nulo.
- **El pipeline por capas no está en el camino de petición.** El planificador sabe repartir
  capas; el ingress no las encadena. La única mención de clúster en `ingress.rs:2947` es
  convertir un enum a la cadena `"Cluster"`.
- **El «tap» no existe**, ni con otro nombre. `git grep -w -i tap` no devuelve nada.
- **Todas las cifras de inferencia publicadas son de un LLM** (`Qwen2.5-0.5B` vía
  `llama.cpp`), no de una NCM. El objetivo decía «no quiere LLM sino NCM».

Y el proyecto lo reconoce en `docs/targets.md` §6: «It does not claim the swarm is more
intelligent than a single node. Today it is **wider**». Esa frase es exactamente la frontera
entre lo construido y lo pedido. El autor pidió densidad; hay anchura.

### La frase que resume el diagnóstico

> Se construyó el **plano de control** de la idea original, con una calidad por encima de la
> media, y se dejó el **plano de datos** en un andamio que se documenta honestamente como
> andamio. El resultado es un sistema real —pero es otro sistema.

---

## 2. Lo que el proyecto SÍ es hoy

Todo con evidencia verificable en el árbol de `v2.4.0`.

| Capacidad | Estado | Evidencia |
| --- | --- | --- |
| Enrutador multi-modelo con descubrimiento | Real | `mesh-discovery`, `mesh-router/src/expert_router.rs`, `GossipMessageKind::PeerQuery` |
| Failover con lectura replicada y cancelación del perdedor | Real y medido | `--replicated-read-fanout`, `POST /v1/cancel`, `docs/benchmarks/` |
| Descubrimiento activo en caliente (preguntar en vez de esperar) | Real, con test de tres procesos | `ingress.rs`, `--discovery-wait-ms`, `docs/adr/` |
| Cuatro transportes, uno de ellos UDP propio con fragmentación | Real; dos declarados como no implementados | `mesh-worker-net/src/{transport,udp,quic}.rs` |
| Códec compacto que cabe en 246 B útiles de LoRa | Real y medido | `frame.rs:1348-1381`, `docs/benchmarks/codec-size.md` |
| Perfilado de hardware y selección de variante por nodo | Real, con fixture congelado | `mesh-profiler/`, `mesh-scheduler/src/{model_zoo,selector}.rs` |
| Crecimiento decidido sin reiniciar | Real como decisión | `growth_decision`, `apply_growth` |
| Ciclo federado completo de adaptadores (extraer, fusionar, aplicar) | Real; sin prueba de mejora | `telomerase.rs:177` + `link.apply(...)`; `v2.4.0` lo automatiza |
| Verificación local de 22 puertas, sin CI en la nube | Real, y es el mejor activo del repo | `scripts/verify.sh`, `Install-Hooks`, ausencia de `.github/` |
| Honestidad medida en el propio código | Real | `FrameProjection`, `Ble`/`LoRa`, `classify_skill`, `docs/targets.md` §6 |

**En una frase:** HECATE es hoy un **enrutador distribuido de modelos con perfilado de
hardware, tolerancia a fallos medida y un ciclo federado de adaptadores**, verificado sin
depender de ningún servicio externo. Eso es un producto coherente; simplemente no es el que
se pidió.

---

## 3. Lo que el proyecto NO es y el autor creía que era

Cinco divergencias que cambian la naturaleza del sistema, no su acabado.

| # | El autor creía que había | Hay | Consecuencia |
| --- | --- | --- | --- |
| 1 | Una NCM entrenada | Un transformer de **pesos aleatorios congelados** | Ninguna respuesta del plano de datos NCM significa nada. La latencia sí es real; la salida no |
| 2 | Una IA partida por capas | Un planificador que **sabe** partirla y un servicio que **no la parte** | Arrancar el binario da un enrutador, no un pipeline |
| 3 | Una IA mayor que hace *tap* a las pequeñas | Una carrera (`--skill-top-k`) y un juez (`quality.rs`) que **eligen** una respuesta | El conocimiento no viaja entre nodos salvo por FedAvg |
| 4 | Un sistema que funciona «infinitamente», 10 000 nodos | «2–100 machines on the same LAN», medido en 3–4 procesos loopback | Sin instrumento para la afirmación de escala |
| 5 | Cifrado y autenticación en el enjambre | Token solo en `POST /v1/gossip`; el **prompt del cliente viaja en claro** | Inservible fuera de una LAN de confianza, y ningún documento operativo lo dice en la puerta de entrada |

La quinta es la única con riesgo de seguridad y no es un matiz: `docs/targets.md` §2.7 la
registra, pero el README no la pone entre las limitaciones honestas.

---

## 4. Lo que se ha abandonado en el camino

No todo abandono es un error: varios están razonados y con ADR. La lista distingue.

| Abandonado | Razón registrada | ¿Bien cerrado? |
| --- | --- | --- |
| **RoCEv2** | No hay NIC RDMA en el equipo de desarrollo | Sí, ADR 0008/0009 con condición de reapertura |
| **`TensorRT-LLM`** | Fuera de alcance | Sí, ADR 0011 |
| **`libp2p`/Kademlia** | 60 líneas propias son auditables | Sí, con ADR |
| **Free-threading de Python** | El intérprete corre con GIL | Sí, ADR 0010, con condición medida |
| **`tc qdisc netem`** | Docker no está instalado en la máquina | Sí, ADR 0009 lo deja explícito |
| **QUIC como transporte por omisión** | Medido más lento en loopback | Sí, y se publicó en contra (`v1.8.0`) |
| **Los cuatro modos del roadmap** | A partir de `v1.0.0` el roadmap deja de mandar | **No.** No hay documento que diga que el plan de fases se abandonó |
| **El pipeline por capas en el camino de servicio** | **Cerrado el 2026-10-29**: existe y está probado a nivel de binario; lo que falta es el codificador/decodificador texto↔activaciones | Sí: `docs/architecture/pipeline.md` y `tests/pipeline.rs` |
| **La NCM como arquitectura del producto** | **Cerrado el 2026-10-29**: ADR 0020 decide renombrar el andamio y aplazar el entrenamiento con tres condiciones medidas | Sí, ADR 0020 |

Las tres últimas filas son el hallazgo importante de esta sección. **Los abandonos técnicos
están perfectamente cerrados; los abandonos de producto no están registrados en ningún
sitio.** Un lector del repositorio puede reconstruir por qué no hay RoCEv2, pero no puede
encontrar el momento en que se decidió que el producto sería un enrutador.

**Corrección del 2026-10-29.** De esas tres, dos ya están cerradas: el pipeline por capas
(`docs/architecture/pipeline.md`, `tests/pipeline.rs`) y la NCM como arquitectura (ADR 0020).
Queda abierta **una**: los cuatro modos del roadmap siguen sin un documento que declare que el
plan de fases se abandonó. Y el hallazgo general se mantiene: los abandonos técnicos están
cerrados y los de producto tardaron tres versiones en estarlo.

---

## 5. Lo que ha crecido MÁS de lo que el autor esperaba

| Dimensión | Magnitud | Lectura |
| --- | --- | --- |
| Rust de producción | **38 507 líneas** | 5,8× el plano de datos entero |
| Rust de tests | 5 906 líneas | Proporción sana respecto al código |
| Python total | 6 649 líneas | De las cuales el transformer NCM son **925 líneas y 5 commits** |
| Crates del plano de control | **9** | Cada uno con responsabilidad clara |
| ADR | **19** | Densidad de decisión documentada alta |
| Puertas de verificación | 22 | Crecieron desde 7 |
| Versiones en 12 días | **30** | Ritmo de release altísimo |
| Documentos bajo `docs/` | 97 | — |

**La asimetría que resume todo:** 38 507 líneas de Rust contra 925 líneas de NCM tocadas
cinco veces, cuatro de ellas en un solo día. El proyecto creció donde el autor sabía medir —
transporte, enrutado, verificación— y se quedó quieto donde estaba el producto. No fue falta
de capacidad: fue que **el plano de control daba satisfacción inmediata y medible, y el plano
de datos exigía entrenar un modelo**.

---

## 6. Recomendación

**Consolidar.**

No **recortar** — sería tirar valor real y medido (failover, transportes, perfilado,
verificación) para volver a un punto que tampoco era el objetivo. No **continuar** — añadir
una capacidad más al plano de control profundiza la ficción: cada pillar nuevo se apoya en
una NCM que no tiene pesos y en una densidad que nadie ha medido.

Consolidar significa tres cosas concretas y en este orden:

### 6.1 Decidir qué es la NCM (bloqueante)

Dos salidas, y las dos son honestas. Elegir una y escribirla como ADR:

- **Entrenarla.** Las seis piezas C1–C6 de `docs/research/01-*.md` §2.4: codebooks de
  distinta granularidad, nested dropout en entrenamiento, encoder o renombre, cabeza de
  predicción por nivel, puente códigos→activaciones (ya existe `FrameProjection`, sin
  entrenar), bucle de generación. Es un proyecto de ML, no de ingeniería de sistemas.
- **Renombrarla.** Si no se va a entrenar, `docs/ncm.md` y el README dejan de describir una
  arquitectura que el código no implementa, y el plano de datos se presenta como lo que es:
  un *andamio de transporte de activaciones con pesos sembrados*, útil para medir latencia y
  contrato, no para responder.

Mientras esa decisión no exista, cada documento nuevo hereda la ambigüedad.

### 6.2 Cerrar la brecha entre «saber repartir» y «repartir» (o declararla)

`plan_swarm` + `forward_levels` existen y no se usan juntos. Hay dos caminos:

- **Conectarlos**: un `serve` que, con un flag, recorra el pipeline por capas. Es la pieza
  que convierte el proyecto en lo que se pidió, y hoy es la deuda más grande.
- **Declararlo**: escribir en el README, en la primera pantalla, que el reparto por capas es
  planificación y no servicio. Es menos ambicioso y cuesta una tarde.

Lo que no es aceptable es el estado actual: el README describe cuatro modos de operación y
uno de ellos («Degraded: splices by layer») describe algo que el código no hace.

### 6.3 Una métrica de calidad de verdad, antes que cualquier capacidad nueva

El juez de `quality.rs` ordena candidatos y está declarado como lo que es. Sirve para
enrutar; no sirve para demostrar nada. Sin un conjunto de tareas con respuestas de
referencia no se puede afirmar —ni negar— que el enjambre sea mejor, que `k > 1` venza a
`k = 1`, que la telomerase mejore a un nodo, ni que un adaptador fusionado valga más que el
original. **Cuatro afirmaciones del producto dependen de esa pieza**, y es la más barata de
todas las pendientes.

### Lo que NO hay que hacer

- No añadir un pilar más (W4) hasta cerrar 6.1 y 6.3.
- No recortar la verificación: 22 puertas y 828 tests son el activo que hace creíble todo lo
  demás.
- No publicar ninguna cifra nueva de «inteligencia» hasta que exista el conjunto de tareas.
  Las de latencia, caudal y bytes son sólidas y se sostienen solas.

---

## 7. Lo que este documento no afirma

- **No afirma que el autor se equivocara al pivotar.** Construir un enrutador distribuido con
  verificación local es una decisión defendible, y describirlo como lo que es —como hace el
  sitio desde `f994557`— es más honesto que seguir llamándolo NCM.
- **No afirma que falte trabajo.** 208 commits en 12 días, 30 versiones, 19 ADR. Lo que falta
  no es esfuerzo, es una decisión de producto registrada.
- **No mide intención.** Un mismo cambio puede ser una desviación o una corrección de rumbo.
  Lo único auditable es lo que el commit y el `CHANGELOG` declaran, y ahí no hay un momento
  en que alguien escriba «el producto es otro».

---

## 8. Estado tras la `v3.1.0` (2026-10-29)

Esta sección se añade porque el documento se escribió contra la `v2.3.0` y varias de sus filas ya
no eran ciertas. Lo que cambió, con su commit:

| Sección | Qué decía | Qué hay hoy |
| --- | --- | --- |
| §3 · el «tap» no existe | Cero apariciones de `tap` en el código | `--tap <ruta>` registra cada consulta a un par en un JSONL y `GET /v1/tap/export` lo publica (`758d653`). La calidad medida **decide el enrutado** (`0c5ccd0`) |
| §4 · el pipeline por capas | Abandonado sin razón registrada | Existe y está probado con tres procesos reales (`tests/pipeline.rs`); falta el códec texto↔activaciones |
| §4 · la NCM como arquitectura | Sustituida sin declarar el cambio | ADR 0020 la renombra como andamio y aplaza el entrenamiento con tres condiciones medidas (`1a42f40`) |
| §2 · TLS | Prompt en claro por la LAN | TLS 1.2/1.3 en todo el ingress (`7bc36ca`), ADR 0021. **Sin autenticación de cliente** |
| §2 · escala | 3-4 procesos en loopback | 10 procesos, 100 peticiones, 100/100, p50 0,88 ms (`bb2591f`) |

Lo que **sigue abierto**, y son las filas que importan más que las cerradas:

1. **El aprendizaje del tap.** El registro existe; mover pesos con él no. Es `W2` de
   `targets.md` §3.
2. **Un salto del pipeline es un punto único de fallo** (`2e661d0`, severidad Alta en
   `divergences.md` fila 22). No se ha arreglado; se ha documentado.
3. **Los cuatro modos del roadmap** siguen sin un documento que declare el abandono del plan de
   fases. Es el único abandono de producto que queda sin cerrar.
4. **La métrica de calidad** tiene banco de 100 tareas y comparación contra el azar, pero el banco
   es propio: el juez se da la razón a sí mismo y no hay correlación con juicio humano.
5. **`k > 1` contra `k = 1`.** Hay cuatro agregadores (`first`, `longest`, `quality`, `vote`) y
   ninguna medición de que reclutar especialistas valga más que quedarse con el mejor.

La lección de la §4 se repite en esta versión y merece decirlo: **veinte versiones después, los
abandonos técnicos siguen cerrándose mejor que los de producto.** Lo que se cerró aquí está
cerrado con evidencia; lo que se prometió y no se hizo está en la lista de arriba, con número de
fila.
