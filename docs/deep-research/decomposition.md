# Descomposición de modelos: grano fino y sharding de expertos

> Cifras marcadas como **[citado]** provienen del informe de investigación del proyecto;
> **[medido aquí]** significa que se puede reproducir con los comandos de este
> repositorio.

## 1. Por qué cortar por capas no basta

El reparto clásico tiene una unidad indivisible: la capa. Con nodos homogéneos eso no
importa. Con nodos heterogéneos —un portátil con 6 GB de VRAM y una tablet con 2 GB—
aparece un problema silencioso, la **pérdida de cuantización**:

```text
capacidad real de los nodos:  [ 7.32 ]  [ 2.76 ]  [ 0.96 ]   (en capas-equivalentes)
modelo de 12 capas:
  corte por capas  →  7  +  2  +  0  = 9 capas colocadas → 3 capas desbordadas
  corte fino       →  7.32 + 2.76 + 0.96 = 11.04 capas colocadas → ~1 capa desbordada
```

El tercer nodo tiene sitio para casi una capa y no puede usarlo. Con las capas partidas en
cabezas de atención y sub-bloques FFN, sí.

Splitwise formaliza esto: descompone cada capa del transformer en **cabezas de atención y
sub-bloques feed-forward**, lo que expone exponencialmente más opciones de partición, y
usa un controlador (DRL asistido por Lyapunov) para adaptar la partición al ancho de banda
y la carga. Reporta **1.4×–2.8× menos latencia** y **hasta 41 % menos energía** en GPT-2,
LLaMA-7B y LLaMA-13B sobre Jetson Orin NX, Galaxy S23 y Raspberry Pi 5 **[citado]**.

## 2. Qué implementa HECATE

`crates/mesh-scheduler/src/partition.rs`:

| Pieza | Qué hace |
| --- | --- |
| `Granularity` | `Layer`, `Attention`, `AttentionAndFfn` |
| `ModelProfile` | capas, cabezas, sub-bloques FFN, parámetros |
| `SubLayerPartition` | `{node_id, layer, attention_heads: Range, ffn_blocks: Range}` |
| `plan_fine_grained` | evalúa las tres granularidades y devuelve la de menor latencia |
| `lyapunov_stability_check` | la cola no diverge en ninguna etapa |
| `sustainable_rate` | peticiones/s máximas sin divergir |

### Modelo de coste

```text
latencia = Σ w_i · MS_PER_LAYER / throughput_i      cómputo (secuencial en pipeline)
         + desbordamiento · SPILL_MS_PER_LAYER      trabajo que no cabe en memoria
         + saltos · hop_ms                          red entre etapas
         + cortes · SYNC_MS_PER_CUT                 barrera intra-capa
```

Las constantes son explícitas y sustituibles desde `PlanOptions`: `MS_PER_LAYER = 1.5`,
`SPILL_MS_PER_LAYER = 40`, `SYNC_MS_PER_CUT = 0.12`, `ATTENTION_SHARE = 0.35`,
`J_PER_FLOP = 4e-12`. **Están calibradas a mano**, no medidas en este hardware, y así lo
dice el docstring del módulo. Una campaña de medidas puede alimentarlas sin tocar código.

### Por qué no hay DRL

El informe propone un agente DRL. Aquí se evalúan **tres** granularidades y se elige la
mejor: es una búsqueda exhaustiva sobre un espacio de tamaño 3. Un agente entrenado para
elegir entre tres opciones no aporta nada que no aporte el `min` — y añade dos problemas
reales: no es determinista (dos planes idénticos pueden diferir, lo que rompe la
reproducibilidad de los benchmarks) y no es auditable (no se puede explicar por qué eligió
`attention` frente a `attention_and_ffn`).

Donde un controlador adaptativo sí aportaría: cuando la carga y el ancho de banda cambian
**durante** la ejecución y hay que reparticionar sin reiniciar. Eso no está implementado;
el plan es estático y se recalcula en los cambios de membresía (`Swarm::rebuild_state`).

### Lyapunov, en concreto

En una pipeline cada etapa ve **todas** las peticiones, de modo que la cola de la etapa `i`
es estable si `λ < μ_i` con `μ_i = 1000 / latencia_i`. La condición de deriva negativa
`ρ_i = λ/μ_i < 1` se implementa con margen 0.95. Si una sola etapa se satura, el backlog
crece sin cota aunque el resto esté ocioso — es la razón de que el test use un `max`, no
una media.

```bash
# El plan más rápido para la topología de ejemplo, con su test de estabilidad
./target/release/hecate-node fine --topology examples/swarm.json

# Forzar granularidad y ver el coste de cada componente
./target/release/hecate-node fine --topology examples/swarm.json --granularity layer
```

Salida real de la topología de ejemplo (3 nodos, 12 capas):

```text
granularity: attention      intra_layer_cuts: 14     covers_model: true
cost: compute 1.46 ms + network 0.80 ms + sync 1.68 ms + spill 40.0 ms = 43.94 ms
pipeline: [gpu, laptop, mini]        stable: true
```

El desbordamiento domina porque 11.04 capas de capacidad no dan para 12. El planificador
no lo esconde: lo publica como el 91 % del coste. Con `--granularity layer` el
desbordamiento triplica.

## 3. Sharding de expertos: cero tráfico entre nodos

Un modelo MoE no necesita partirse por capas. El tronco es común a todos los tokens; lo
que cambia es qué expertos se activan. La estrategia ganadora es la opuesta a la del
modelo denso:

| Modelo | Estrategia | Tráfico por token |
| --- | --- | --- |
| denso (NCM, LLaMA) | pipeline por capas / sub-bloques | un salto por etapa |
| MoE (Mixtral, Qwen-MoE, OLMoE) | **tronco replicado + expertos repartidos** | **cero** |

Cada nodo ejecuta su propio servidor de inferencia; las sesiones se fijan por *hash*
determinista. Es el diseño validado por Mesh-LLM **[citado]**.

`crates/mesh-scheduler/src/moe.rs`:

```rust
pub fn plan_moe_experts(model: &MoEProfile, nodes: &[NodeProfile], options: MoEOptions)
    -> Result<MoEShardPlan, ShardingError>;
pub fn route_session(session_id: &str, plan: &MoEShardPlan) -> Result<String, ShardingError>;
pub fn stable_hash(value: &str) -> u64;   // FNV-1a 64
```

Decisiones que se pueden auditar en el código:

* **Colocación round-robin, routing por hash.** Son dos problemas distintos. La colocación
  debe quedar equilibrada al experto (342/341/341 en OLMoE sobre 3 nodos **[medido aquí]**);
  el routing de sesiones debe ser estable en el tiempo, que es lo que aporta el hash.
  Usar hash para colocar dejaba 353/328/343: peor reparto por una razón que no aporta nada.
* **Comprobación de memoria antes de planificar.** El tronco se replica, así que cada nodo
  paga `trunk_bytes` completo. Si no cabe, `InsufficientCapacity` con el número exacto. El
  caso Mixtral es el ejemplo honesto: 32 capas × 8 expertos × 1.5 GB son 384 GB de
  expertos; no caben en dos nodos domésticos y el planificador lo dice en vez de generar
  un plan que reviente al cargar **[medido aquí]**.
* **`per_token_cross_node_traffic()` devuelve 0 por construcción**, y sólo es cierto porque
  `validate()` exige que todos los nodos tengan el tronco. El cero no es una promesa: es
  una consecuencia de una invariante comprobada.

```bash
./target/release/hecate-node moe --topology examples/swarm.json --profile olmoe
```

```text
covered_experts: 1024 / 1024     balanced: true     peak_memory: 0.17
per_token_cross_node_traffic_bytes: 0
session_histogram: {gpu: 67, laptop: 68, mini: 65}   (200 sesiones)
```

## 4. El coste de la decisión

Replicar el tronco no es gratis. Con un tronco de 0.9 GB y 4 nodos, se pagan 3.6 GB de
memoria para ahorrar ~0 ms/token de red. Para OLMoE (tronco de 120 MB) el peaje es
ridículo; para un MoE de tronco grande en un clúster de muchos nodos, puede no compensar.

La regla que se desprende: **el sharding de expertos gana cuando el tronco es pequeño
respecto a la suma de expertos** — que es la definición de un MoE. Si el tronco domina, el
modelo se comporta como denso y conviene el pipeline.

## 5. Límites

* El modelo de coste de `partition.rs` no mide este hardware: ordena candidatos, no predice
  milisegundos exactos.
* No hay reparticionado en caliente. Cambiar de granularidad exige recalcular el plan.
* `plan_moe_experts` no modela el coste de *cargar* un experto en frío (arranque del
  servidor de inferencia en cada nodo), sólo el estado estacionario.
* La verificación de "cero tráfico" es estructural (invariante del plan), no una captura de
  red. Una captura sería mejor evidencia; no está hecha.
