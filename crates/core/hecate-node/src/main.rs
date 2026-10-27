//! `hecate-node` · CLI del plano de control.
//!
//! Subcomandos:
//!
//! * `serve` — arranca un nodo (plano de control en Rust + plano de datos gRPC).
//! * `orchestrate` — levanta un clúster completo desde un fichero JSON.
//! * `plan` — imprime el plan de reparto de una topología (sin levantar nada).
//! * `swarm` — planifica N pipelines concurrentes y decide el crecimiento.
//! * `probe` — consulta `Describe`/`Forward` de un plano de datos gRPC.
//! * `bench` — mide latencia y concurrencia del pipeline y emite JSON.

use std::collections::BTreeMap;
use std::net::SocketAddr;
use std::path::PathBuf;
use std::process::ExitCode;
use std::time::{Duration, Instant};

use mesh_orchestrator::{
    Cluster, ClusterConfig, GrpcTelomeraseLink, GuardSupervisor, HostResourceGuard,
    PauseOnlyWorker, SpeculativeConfig, Swarm, SwarmConfig, simulate, telomerase_round,
    total_variation, worker_for,
};
use mesh_profiler::{HostSampler, ProfileOptions, TierThresholds, profile_node_with};
use mesh_proto::{ForwardRequest, deterministic_activations, encode_activations};
use mesh_router::{NodeState, NodeStates, RouteWeights, RoutingRequest, score_route};
use mesh_scheduler::{AssignOptions, LayerRange, NodeCapacity, assign_layers};
use mesh_scheduler::{
    Granularity, MoEOptions, MoEProfile, MoEShardPlan, ModelProfile, ModelZoo, Objective,
    PlanOptions, TaskSpec, distribute_sessions, lyapunov_stability_check, plan_fine_grained,
    plan_moe_experts, select_variant, servable_models, sustainable_rate,
};
use mesh_scheduler::{GrowthAction, NodeProfile, SwarmPlan, growth_decision, plan_swarm_named};
use mesh_scheduler::{HaldaOptions, MS_PER_LAYER, assign_layers_halda, uniform_plan};
use mesh_worker_net::{DataPlane, Worker, WorkerClient, WorkerConfig};
use serde::{Deserialize, Serialize};
use tracing::warn;
use tracing_subscriber::EnvFilter;

type CliResult = Result<(), Box<dyn std::error::Error>>;

/// Comprueba que un subcomando de medición corre desde un binario de release.
///
/// Los benchmarks de HECATE miden cómputo, ancho de banda, disco y red, y sus resultados
/// alimentan decisiones reales: el `tier` del nodo y la variante de modelo que el selector
/// le asigna. En `debug` el mismo benchmark da ~70x menos GFLOPS (0,49 frente a 34-37) porque
/// el optimizador está desactivado, de modo que un nodo capaz se clasificaría como `low` y
/// recibiría una variante diminuta.
///
/// Medir en debug no es un error de compilación: es un error silencioso que se descubre
/// cuando el clúster rinde mal. Por eso el binario se niega, y `scripts/verify.sh`
/// comprueba que se niega.
fn require_release(command: &str, args: &[String]) -> CliResult {
    let allowed = args.iter().any(|arg| arg == "--allow-debug");
    if cfg!(debug_assertions) && !allowed {
        return Err(format!(
            "`{command}` mide rendimiento y este binario está compilado en debug \
             (los GFLOPS salen ~70x por debajo y el tier del nodo queda mal clasificado).\n\
             compila con --release:\n\
             \u{20}   cargo run --release -p hecate_node -- {command}\n\
             o pásale --allow-debug si sabes que el número no te sirve para decidir."
        )
        .into());
    }
    Ok(())
}

#[tokio::main]
async fn main() -> ExitCode {
    let filter = EnvFilter::try_from_default_env()
        .unwrap_or_else(|_| EnvFilter::new("info,mesh_worker_net=info,mesh_orchestrator=info"));
    tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_target(false)
        .init();

    let args: Vec<String> = std::env::args().skip(1).collect();
    match run(&args).await {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("error: {error}");
            ExitCode::FAILURE
        }
    }
}

async fn run(args: &[String]) -> CliResult {
    match args.first().map(String::as_str) {
        Some("serve") => serve(&args[1..]).await,
        Some("orchestrate") => orchestrate(&args[1..]).await,
        Some("plan") => plan(&args[1..]),
        Some("swarm") => swarm(&args[1..]),
        Some("swarm-sim") => swarm_simulate(&args[1..]),
        Some("swarm-live") => swarm_live(&args[1..]).await,
        Some("fine") => fine(&args[1..]),
        Some("halda") => halda_cmd(&args[1..]),
        Some("speculative") => speculative_cmd(&args[1..]),
        Some("moe") => moe(&args[1..]),
        Some("profile") => {
            require_release("profile", &args[1..])?;
            profile_node_cmd(&args[1..]).await
        }
        Some("zoo") => zoo_cmd(&args[1..]).await,
        Some("guard") => guard_cmd(&args[1..]),
        Some("probe") => probe(&args[1..]).await,
        Some("bench") => {
            require_release("bench", &args[1..])?;
            bench(&args[1..]).await
        }
        Some("bench-engine") => {
            require_release("bench-engine", &args[1..])?;
            bench_engine(&args[1..]).await
        }
        Some("--help" | "-h" | "help") | None => {
            print_help();
            Ok(())
        }
        Some(other) => Err(format!("subcomando desconocido: {other} (usa --help)").into()),
    }
}

fn print_help() {
    println!(
        "hecate-node {version}

USO:
  hecate-node <subcomando> [opciones]

SUBCOMANDOS:
  serve        Arranca un nodo del pipeline (control en Rust, datos por gRPC)
  orchestrate  Levanta un clúster completo desde un fichero JSON de topología
  plan         Imprime el plan de reparto de una topología
  swarm        Planifica N pipelines concurrentes y decide el crecimiento
  swarm-sim    Simula el ciclo de vida (caídas + nodos nuevos) sin red
  swarm-live   Ciclo de vida contra nodos reales (perfil gRPC + telomerasa)
  fine         Planifica la partición de grano fino (cabezas + sub-bloques FFN)
  halda        Compara el reparto Halda con el uniforme (A/B intercalado)
  speculative  Barre la aceptación especulativa según diverge el borrador
  moe          Reparte expertos con el tronco replicado (cero tráfico por token)
  profile      Perfila el nodo local (benchmark real) y clasifica su tier
  zoo          Selecciona la variante de modelo que corresponde a este nodo
  guard        Decide si la IA local debe continuar, degradarse o pausarse
  probe        Consulta Describe/Forward de un plano de datos gRPC
  bench        Mide latencia y concurrencia del pipeline (emite JSON)

OPCIONES DE `serve`:
  --node-id <id>          Identificador del nodo (obligatorio)
  --listen <host:port>    Dirección de escucha (por defecto 127.0.0.1:17010)
  --layers <a-b[,c-d]>    Fragmentos que ejecuta el nodo (obligatorio)
  --data-plane <url>      Endpoint gRPC del plano de datos
  --route <L=host:port>   Destino para la capa siguiente L (repetible)
  --model <nombre>        Nombre del modelo para telemetría
  --d-model <n>           Dimensión de activaciones (se descubre si se omite)
  --guard-interval-ms <n> Cada cuánto evalúa el guardián del host (por defecto 1000)
  --no-guard              No evalúa la carga del host (el nodo nunca cede el equipo)

OPCIONES DE `orchestrate`:
  --topology <fichero>    JSON con nodos, capas y endpoints gRPC
  --serve                 Además expone los nodos hasta Ctrl-C (por defecto solo imprime)

OPCIONES DE `plan`:
  --topology <fichero>    JSON con la topología

OPCIONES DE `swarm`:
  --topology <fichero>    JSON con perfiles de nodo, capas y pipelines objetivo
  --newcomers <a,b>       Nodos de `newcomers` de los que se imprime la decisión

OPCIONES DE `swarm-sim`:
  --topology <fichero>    JSON con perfiles de nodo y nodos que llegan
  --kill <a,b>            Nodos que se caen durante la simulación
  --pipelines <n>         Pipelines objetivo (por defecto, el de la topología)

OPCIONES DE `swarm-live`:
  --topology <fichero>    JSON con `data_plane` por nodo y `merge_node`
  --kill <a,b>            Nodos que se marcan caídos
  --pipelines <n>         Pipelines objetivo
  --merge                 Ejecuta una ronda de telomerasa contra los nodos

OPCIONES DE `fine`:
  --topology <fichero>      JSON con perfiles de nodo y capas del modelo
  --granularity <g>         layer | attention | attention_and_ffn (por defecto, la mejor)
  --hop-ms <ms>             Coste de un salto de red entre etapas (por defecto 0.4)
  --rate <rps>              Peticiones por segundo para el test de estabilidad (4)

OPCIONES DE `moe`:
  --topology <fichero>      JSON con perfiles de nodo
  --profile <nombre>        olmoe | mixtral (por defecto olmoe)
  --overlap <n>             Nodos que alojan cada experto (por defecto 1)

OPCIONES DE `profile`:
  --node-id <id>            Identificador del nodo (por defecto `local`)
  --npu-tops <n>            TOPS de NPU declarados (no son medibles)
  --fast                    Omite los benchmarks de disco y red
  --out <fichero>           Guarda el perfil en JSON además de imprimirlo

OPCIONES DE `zoo`:
  --catalog <fichero>       Catálogo JSON (por defecto, el de referencia)
  --task <nombre>           Tarea a servir (por defecto `chat`)
  --objective <obj>         balanced | latency | accuracy | energy
  --profile <fichero>       Perfil medido; si se omite, se perfila el nodo local
  --latency-budget <ms>     Presupuesto duro de latencia
  --min-accuracy <f>        Precisión mínima exigida
  --emit                    Imprime el catálogo en JSON y termina

OPCIONES DE `guard`:
  --cpu <0..1>              Carga de CPU del sistema simulada (por defecto 0.75)
  --mem <0..1>              Uso de memoria del sistema simulado (por defecto 0.50)
  --process-cpu <0..1>      CPU consumida por este proceso (por defecto 0)
  --process-ram <0..1>      Memoria de este proceso como fracción del total (por defecto 0)
  --task <nombre>           Tarea servida (por defecto `chat`)
  --catalog <fichero>       Catálogo JSON (por defecto, el de referencia)
  --vram-gb <n>             VRAM del nodo simulado (por defecto 8)
  --ramp                    Recorre una rampa de carga y muestra cada decisión

OPCIONES DE `bench`:
  --nodes <n>             Número de nodos del clúster (por defecto 3)
  --layers <n>            Capas del modelo (por defecto 12)
  --tokens <n>            Tokens por petición (por defecto 8)
  --d-model <n>           Dimensión de activaciones (por defecto 24)
  --requests <n>          Peticiones por configuración (por defecto 200)
  --concurrency <n[,m]>   Niveles de concurrencia a medir (por defecto 1,8,32)
  --mock                  Usa el plano de datos simulado en Rust (aisla el control)
  --compute-latency-ms <n>
                          Latencia inyectada por fragmento en el mock (por defecto 0).
                          Sin ella el mock responde en microsegundos y el benchmark mide
                          TCP, no el camino caliente.
  --data-plane <url>      Endpoint gRPC real (si no se usa --mock)
  --json                  Emite el resultado como JSON
",
        version = env!("CARGO_PKG_VERSION")
    );
}

fn value<'a>(args: &'a [String], flag: &str) -> Option<&'a str> {
    args.iter()
        .position(|arg| arg == flag)
        .and_then(|index| args.get(index + 1))
        .map(String::as_str)
}

fn flag(args: &[String], name: &str) -> bool {
    args.iter().any(|arg| arg == name)
}

fn parse_layers(raw: &str) -> Result<Vec<LayerRange>, String> {
    let mut ranges = Vec::new();
    for chunk in raw.split(',') {
        let chunk = chunk.trim();
        if chunk.is_empty() {
            continue;
        }
        let (first, last) = match chunk.split_once('-') {
            Some((first, last)) => (first, last),
            None => (chunk, chunk),
        };
        let first: u32 = first
            .trim()
            .parse()
            .map_err(|_| format!("rango de capas inválido: {chunk} (formato: primera-última)"))?;
        let last: u32 = last
            .trim()
            .parse()
            .map_err(|_| format!("rango de capas inválido: {chunk} (formato: primera-última)"))?;
        ranges.push(LayerRange::new(first, last).map_err(|error| error.to_string())?);
    }
    if ranges.is_empty() {
        return Err("no se especificó ningún rango de capas".to_owned());
    }
    Ok(ranges)
}

fn parse_route(args: &[String]) -> Result<BTreeMap<u32, SocketAddr>, String> {
    let mut routing = BTreeMap::new();
    let mut index = 0;
    while index < args.len() {
        if args[index] == "--route" {
            let raw = args
                .get(index + 1)
                .ok_or_else(|| "--route necesita L=host:port".to_owned())?;
            let (layer, address) = raw
                .split_once('=')
                .ok_or_else(|| format!("--route inválido: {raw} (formato L=host:port)"))?;
            let layer: u32 = layer
                .trim()
                .parse()
                .map_err(|_| format!("capa inválida en --route: {layer}"))?;
            let address: SocketAddr = address
                .trim()
                .parse()
                .map_err(|_| format!("dirección inválida en --route: {address}"))?;
            routing.insert(layer, address);
            index += 2;
            continue;
        }
        index += 1;
    }
    Ok(routing)
}

async fn serve(args: &[String]) -> CliResult {
    let node_id = value(args, "--node-id")
        .ok_or("falta --node-id")?
        .to_owned();
    let listen: SocketAddr = value(args, "--listen")
        .unwrap_or("127.0.0.1:17010")
        .parse()
        .map_err(|error| format!("--listen inválido: {error}"))?;
    let layers = parse_layers(value(args, "--layers").ok_or("falta --layers")?)?;
    let routing = parse_route(args)?;
    let data_plane = match value(args, "--data-plane") {
        Some(endpoint) => Some(DataPlane::new(endpoint, Duration::from_secs(5))?),
        None => None,
    };
    let d_model = match value(args, "--d-model") {
        Some(raw) => Some(raw.parse().map_err(|_| "--d-model inválido")?),
        None => None,
    };
    let config = WorkerConfig {
        node_id: node_id.clone(),
        listen,
        layers,
        routing,
        data_plane,
        model: value(args, "--model").unwrap_or("ncm").to_owned(),
        d_model,
        request_timeout: Duration::from_secs(5),
        max_concurrent: 4,
        // El token se toma del entorno antes que de la línea de órdenes: los argumentos
        // quedan en el historial del shell y en la lista de procesos, que en Windows es
        // legible por cualquier usuario local.
        token: std::env::var("HECATE_TOKEN")
            .ok()
            .or_else(|| value(args, "--token").map(ToOwned::to_owned)),
    };
    let worker = Worker::bind(config).await?;
    let address = worker.local_addr()?;
    // El guardián del host se engancha **aquí**, en el camino de producción, no en el
    // subcomando `guard` que simula la carga. Hasta la corrección de R1 (audit del
    // 2026-10-23) la política del ADR 0002 se evaluaba sólo en ese subcomando: un nodo al
    // 100 % de CPU seguía aceptando trabajo porque nadie consultaba la decisión.
    let gate = worker.gate();
    let guard_enabled = !flag(args, "--no-guard");
    let guard_interval = Duration::from_millis(
        value(args, "--guard-interval-ms")
            .map(|raw| raw.parse().map_err(|_| "--guard-interval-ms inválido"))
            .transpose()?
            .unwrap_or(1_000),
    );
    println!(
        "{}",
        serde_json::json!({
            "node_id": node_id,
            "listen": address.to_string(),
            "guard": guard_enabled,
            "guard_interval_ms": guard_interval.as_millis(),
        })
    );
    let guard_task = if guard_enabled {
        Some(spawn_host_guard(&node_id, gate, guard_interval).await?)
    } else {
        warn!(node = %node_id, "guardián del host desactivado por --no-guard");
        None
    };
    worker
        .serve_with_shutdown(async {
            let _ = tokio::signal::ctrl_c().await;
        })
        .await?;
    if let Some(task) = guard_task {
        task.abort();
    }
    Ok(())
}

/// Arranca el guardián del host sobre la compuerta del nodo.
///
/// Perfila el nodo con la suite rápida (sin benchmarks de disco ni de red: no cambian la
/// decisión y retrasarían el arranque) y lanza el bucle de supervisión en su propia tarea.
///
/// # Errors
///
/// Devuelve un error si el perfilado del nodo falla. Se propaga a propósito: un nodo que no
/// puede medirse tampoco puede decidir cuándo ceder el host, y arrancar sin guardián en
/// silencio sería volver al fallo de R1 por la puerta de atrás.
async fn spawn_host_guard(
    node_id: &str,
    gate: std::sync::Arc<mesh_worker_net::ServiceGate>,
    interval: Duration,
) -> Result<tokio::task::JoinHandle<()>, Box<dyn std::error::Error>> {
    let options = ProfileOptions::new(node_id.to_owned()).with_slow_benchmarks(false);
    let report = profile_node_with(options).await?;
    let profile = report.profile;
    let mut supervisor = GuardSupervisor::new(
        HostResourceGuard::default(),
        PauseOnlyWorker::new(profile),
        gate,
    );
    let mut sampler = HostSampler::new();
    let owner = node_id.to_owned();
    let handle = tokio::spawn(async move {
        let result = supervisor
            .run(|| sampler.sample(), interval, std::future::pending::<()>())
            .await;
        if let Err(error) = result {
            warn!(node = %owner, %error, "el guardián del host se detuvo");
        }
    });
    Ok(handle)
}

/// Topología en JSON para `orchestrate` y `plan`.
#[derive(Debug, Clone, Deserialize, Serialize)]
struct Topology {
    total_layers: u32,
    nodes: Vec<NodeCapacity>,
    #[serde(default)]
    data_plane: BTreeMap<String, String>,
    #[serde(default)]
    shared_data_plane: Option<String>,
    #[serde(default)]
    head_ratio: Option<f64>,
    #[serde(default)]
    base_port: Option<u16>,
}

fn load_topology(path: &PathBuf) -> Result<Topology, Box<dyn std::error::Error>> {
    let raw = std::fs::read_to_string(path)?;
    Ok(serde_json::from_str(&raw)?)
}

fn plan(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("falta --topology")?;
    let topology = load_topology(&PathBuf::from(path))?;
    let options = AssignOptions {
        replicate_head_ratio: topology.head_ratio.unwrap_or(0.25),
        ..AssignOptions::default()
    };
    let plan = assign_layers(&topology.nodes, topology.total_layers, options)?;
    let states: NodeStates = topology
        .nodes
        .iter()
        .map(|node| {
            (
                node.node_id.clone(),
                NodeState::new(node.node_id.clone(), plan.ranges_of(&node.node_id).to_vec())
                    .with_latency_ms(node.latency_ms)
                    .with_capacity_score(plan.scores[&node.node_id]),
            )
        })
        .collect();
    let route = score_route(
        RoutingRequest::default(),
        &states,
        RouteWeights::default(),
        "ncm",
    )?;
    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "plan": plan.summary(),
            "route": route,
        }))?
    );
    Ok(())
}

/// Compara el reparto Halda contra el reparto uniforme sobre una topología.
///
/// # A/B **intercalado**, y por qué
///
/// Cada ronda ejecuta los dos planificadores en orden alterno (uniforme→Halda, luego
/// Halda→uniforme). Medir primero todas las rondas de A y después todas las de B deja que
/// cualquier deriva del equipo —frecuencia del procesador, contención, caché caliente— se
/// cargue entera a uno de los dos. Alternando, la deriva se reparte.
///
/// # Qué es medida y qué es predicción
///
/// El **TPOT** sale del modelo de coste de `mesh-scheduler`: es una predicción, no una
/// medición, y así se etiqueta en la salida. Lo que sí se mide es el tiempo de planificación
/// (pared) y el reparto de capas, que son propiedades reales del código.
fn halda_cmd(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("falta --topology")?;
    let topology = load_swarm_topology(&PathBuf::from(path))?;
    let jitter_ms = number(args, "--jitter-ms")?.unwrap_or(0.0);
    let compute_ms = number(args, "--compute-latency-ms")?.unwrap_or(MS_PER_LAYER);
    let rounds = number(args, "--rounds")?.unwrap_or(5.0).max(1.0) as usize;

    let model = ModelProfile::ncm(topology.model_layers);
    let options = HaldaOptions {
        network_jitter_ms: jitter_ms,
        compute_latency_ms: compute_ms,
        ..HaldaOptions::default()
    };

    let mut uniform_tpot = Vec::with_capacity(rounds);
    let mut halda_tpot = Vec::with_capacity(rounds);
    let mut uniform_us = Vec::with_capacity(rounds);
    let mut halda_us = Vec::with_capacity(rounds);
    let mut uniform_seen = None;
    let mut halda_seen = None;

    for round in 0..rounds {
        if round % 2 == 0 {
            let started = Instant::now();
            let plan = uniform_plan(&topology.nodes, &model, options)?;
            uniform_us.push(started.elapsed().as_secs_f64() * 1e6);
            uniform_tpot.push(plan.predicted_tpot_ms);
            uniform_seen = Some(plan);
            let started = Instant::now();
            let plan = assign_layers_halda(&topology.nodes, &model, options)?;
            halda_us.push(started.elapsed().as_secs_f64() * 1e6);
            halda_tpot.push(plan.predicted_tpot_ms);
            halda_seen = Some(plan);
        } else {
            let started = Instant::now();
            let plan = assign_layers_halda(&topology.nodes, &model, options)?;
            halda_us.push(started.elapsed().as_secs_f64() * 1e6);
            halda_tpot.push(plan.predicted_tpot_ms);
            halda_seen = Some(plan);
            let started = Instant::now();
            let plan = uniform_plan(&topology.nodes, &model, options)?;
            uniform_us.push(started.elapsed().as_secs_f64() * 1e6);
            uniform_tpot.push(plan.predicted_tpot_ms);
            uniform_seen = Some(plan);
        }
    }

    let uniform_plan = uniform_seen.ok_or("sin plan uniforme")?;
    let halda_plan = halda_seen.ok_or("sin plan Halda")?;
    let uniform_median = median(&mut uniform_tpot);
    let halda_median = median(&mut halda_tpot);

    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "model": model.model_id,
            "layers": model.layers,
            "rounds": rounds,
            "compute_latency_ms": compute_ms,
            "jitter_ms": jitter_ms,
            "tpot": "predicho por el modelo de coste, no medido en hardware",
            "uniform": {
                "predicted_tpot_ms": round3(uniform_median),
                "planner_us": round3(median(&mut uniform_us)),
                "pipeline": uniform_plan.pipeline(),
                "slices": uniform_plan.slices,
            },
            "halda": {
                "predicted_tpot_ms": round3(halda_median),
                "planner_us": round3(median(&mut halda_us)),
                "pipeline": halda_plan.pipeline(),
                "slices": halda_plan.slices,
            },
            "improvement": {
                "ratio": round3(uniform_median / halda_median),
                "saved_ms": round3(uniform_median - halda_median),
            },
        }))?
    );
    Ok(())
}

/// Mediana de una muestra, ordenándola en el sitio.
fn median(samples: &mut [f64]) -> f64 {
    if samples.is_empty() {
        return 0.0;
    }
    samples.sort_by(f64::total_cmp);
    percentile(samples, 0.5)
}

/// Lee un número de la línea de órdenes, distinguiendo «ausente» de «inválido».
fn number(args: &[String], flag: &str) -> Result<Option<f64>, Box<dyn std::error::Error>> {
    match value(args, flag) {
        None => Ok(None),
        Some(raw) => raw
            .parse::<f64>()
            .map(Some)
            .map_err(|_| format!("{flag} inválido: {raw}").into()),
    }
}

/// Barrido de decodificación especulativa: qué aceptación se obtiene según se parezca el
/// borrador al objetivo.
///
/// # Por qué un barrido y no un número
///
/// «Tasa de acierto > 60 %» no es una propiedad del algoritmo: es una propiedad del **par de
/// modelos**. Un borrador que es el objetivo acepta el 100 %; uno aleatorio acepta lo que
/// marque el tamaño del vocabulario. Publicar un solo número sin decir a qué distancia está el
/// borrador sería vender una cifra que se puede fabricar eligiendo el par.
///
/// # Qué se mide y qué se predice
///
/// Se **mide** la aceptación: es la frecuencia con la que el muestreo por rechazo acepta un
/// token propuesto. Se **predice** la ganancia de latencia a partir de `tokens_per_pass`, y así
/// se etiqueta: sin dos modelos cargados no hay forma honesta de medir tokens por segundo.
fn speculative_cmd(args: &[String]) -> CliResult {
    let rounds = number(args, "--rounds")?.unwrap_or(5_000.0).max(1.0) as u32;
    let draft_tokens = number(args, "--draft-tokens")?.unwrap_or(4.0).max(1.0) as u32;
    let vocab = 64_usize;

    // Objetivo: una distribución con cola larga, como la de un modelo entrenado. El borrador se
    // obtiene mezclándola con la uniforme en proporción a su divergencia: `0,0` = copia exacta.
    let mut target = Vec::with_capacity(vocab);
    let mut weight = 1.0_f64;
    for _ in 0..vocab {
        target.push(weight);
        weight *= 0.93;
    }
    let total: f64 = target.iter().sum();
    for value in &mut target {
        *value /= total;
    }

    let mut rows = Vec::new();
    for divergence in [0.02_f64, 0.05, 0.10, 0.20, 0.40, 0.80] {
        let uniform = 1.0 / vocab as f64;
        let draft: Vec<f64> = target
            .iter()
            .map(|probability| (1.0 - divergence) * probability + divergence * uniform)
            .collect();
        let report = simulate(
            &target,
            &draft,
            SpeculativeConfig {
                draft_tokens,
                seed: 0x5EED_1234_ABCD_0001,
            },
            rounds,
        );
        rows.push(serde_json::json!({
            "divergence": divergence,
            "total_variation": round3(total_variation(&target, &draft)),
            "observed_acceptance": round3(report.observed),
            "expected_acceptance": round3(report.expected),
            "tokens_per_pass": round3(report.tokens_per_pass),
        }));
    }

    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "vocab": vocab,
            "rounds": rounds,
            "draft_tokens": draft_tokens,
            "acceptance": "medida",
            "latency_gain": "predicha a partir de tokens_per_pass, no medida",
            "sweep": rows,
        }))?
    );
    Ok(())
}

/// Topología del enjambre: perfiles de nodo, capas y pipelines objetivo.
#[derive(Debug, Clone, Deserialize, Serialize)]
struct SwarmTopology {
    /// Capas del modelo que se despliega.
    model_layers: u32,
    /// Copias completas del modelo que se quieren mantener.
    target_pipelines: usize,
    /// Modelo desplegado; por defecto `ncm-base`.
    #[serde(default)]
    model_id: Option<String>,
    /// Nodos que forman el enjambre.
    nodes: Vec<NodeProfile>,
    /// Nodos que se incorporan después; de cada uno se imprime la decisión.
    #[serde(default)]
    newcomers: Vec<NodeProfile>,
    /// Endpoint gRPC del plano de datos de cada nodo (para `swarm-live`).
    #[serde(default)]
    data_plane: BTreeMap<String, String>,
    /// Nodo que ejerce de fusionador de telomerasa.
    #[serde(default)]
    merge_node: Option<String>,
}

fn load_swarm_topology(path: &PathBuf) -> Result<SwarmTopology, Box<dyn std::error::Error>> {
    let raw = std::fs::read_to_string(path)?;
    Ok(serde_json::from_str(&raw)?)
}

/// Resumen serializable del plan de enjambre, sin el detalle capa a capa.
fn swarm_summary(plan: &SwarmPlan) -> serde_json::Value {
    serde_json::json!({
        "model_id": plan.model_id,
        "model_layers": plan.model_layers,
        "requested_pipelines": plan.requested_pipelines,
        "saturated": plan.saturated,
        "pipeline_count": plan.pipeline_count(),
        "min_replicas": plan.min_replicas(),
        "mean_replicas": plan.mean_replicas(),
        "uncovered_layers": plan.uncovered_layers().len(),
        "pipelines": plan.pipelines.iter().map(|pipeline| serde_json::json!({
            "pipeline_id": pipeline.pipeline_id,
            "replica": pipeline.replica,
            "hops": pipeline.hops(),
            "score": pipeline.score,
            "stages": pipeline.stages.iter().map(|stage| serde_json::json!({
                "node_id": stage.node_id,
                "first": stage.first_layer(),
                "last": stage.last_layer(),
            })).collect::<Vec<_>>(),
        })).collect::<Vec<_>>(),
        "deployments": plan.deployments,
    })
}

fn swarm(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("falta --topology")?;
    let topology = load_swarm_topology(&PathBuf::from(path))?;
    let model_id = topology.model_id.clone().unwrap_or_default();
    let model_id = if model_id.is_empty() {
        mesh_scheduler::DEFAULT_MODEL_ID
    } else {
        &model_id
    };
    let plan = plan_swarm_named(
        &topology.nodes,
        topology.model_layers,
        topology.target_pipelines,
        model_id,
    )?;

    let only: Option<Vec<String>> = value(args, "--newcomers").map(|raw| {
        raw.split(',')
            .map(|item| item.trim().to_owned())
            .filter(|item| !item.is_empty())
            .collect()
    });

    let mut decisions: Vec<serde_json::Value> = Vec::new();
    for newcomer in &topology.newcomers {
        if let Some(filter) = only.as_ref()
            && !filter.iter().any(|name| name == &newcomer.node_id)
        {
            continue;
        }
        let action: GrowthAction = growth_decision(newcomer, &plan)?;
        decisions.push(serde_json::json!({
            "node_id": newcomer.node_id,
            "kind": action.kind(),
            "reason": action.reason(),
            "action": action,
        }));
    }

    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "swarm": swarm_summary(&plan),
            "growth": decisions,
        }))?
    );
    Ok(())
}

/// Resultado de simular el ciclo de vida del enjambre sin abrir un socket.
fn swarm_lifecycle(
    topology: &SwarmTopology,
    killed: &[String],
    target: usize,
) -> serde_json::Value {
    let model_id = topology
        .model_id
        .clone()
        .unwrap_or_else(|| mesh_scheduler::DEFAULT_MODEL_ID.to_owned());
    let config = SwarmConfig::new(topology.model_layers, target).with_model_id(model_id);
    let profiles = topology.nodes.clone();

    let mut steps: Vec<serde_json::Value> = Vec::new();
    let mut swarm = match Swarm::new(profiles, config) {
        Ok(swarm) => swarm,
        Err(error) => {
            return serde_json::json!({ "error": error.to_string() });
        }
    };
    steps.push(serde_json::json!({
        "step": "start",
        "status": swarm.status(),
        "route": swarm.route(RoutingRequest::default()).ok(),
    }));

    for node_id in killed {
        match swarm.mark_down(node_id) {
            Ok(route) => steps.push(serde_json::json!({
                "step": "failover",
                "node_id": node_id,
                "route": route,
                "status": swarm.status(),
            })),
            Err(error) => steps.push(serde_json::json!({
                "step": "failover",
                "node_id": node_id,
                "error": error.to_string(),
                "status": swarm.status(),
            })),
        }
    }

    for newcomer in &topology.newcomers {
        match swarm.add_node(newcomer) {
            Ok(action) => steps.push(serde_json::json!({
                "step": "growth",
                "node_id": newcomer.node_id,
                "kind": action.kind(),
                "action": action,
                "status": swarm.status(),
            })),
            Err(error) => steps.push(serde_json::json!({
                "step": "growth",
                "node_id": newcomer.node_id,
                "error": error.to_string(),
            })),
        }
    }

    serde_json::json!({
        "steps": steps,
        "final": swarm.status(),
        "plan_valid": swarm.plan().validate().is_ok(),
        "growth_log": swarm.growth_log(),
    })
}

fn swarm_simulate(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("falta --topology")?;
    let topology = load_swarm_topology(&PathBuf::from(path))?;
    let target = value(args, "--pipelines")
        .and_then(|raw| raw.parse::<usize>().ok())
        .unwrap_or(topology.target_pipelines.max(1));
    let killed: Vec<String> = value(args, "--kill")
        .unwrap_or("")
        .split(',')
        .map(|item| item.trim().to_owned())
        .filter(|item| !item.is_empty())
        .collect();

    println!(
        "{}",
        serde_json::to_string_pretty(&swarm_lifecycle(&topology, &killed, target))?
    );
    Ok(())
}

/// Descubre el perfil real de cada nodo preguntándoselo a su plano de datos.
async fn discover_profiles(
    endpoints: &BTreeMap<String, String>,
) -> Result<Vec<NodeProfile>, Box<dyn std::error::Error>> {
    let mut profiles = Vec::with_capacity(endpoints.len());
    for (node_id, endpoint) in endpoints {
        let plane = DataPlane::new(endpoint, Duration::from_secs(5))?;
        let profile = plane.profile().await?;
        profiles.push(NodeProfile {
            node_id: node_id.clone(),
            vram_gb: profile.vram_gb,
            ram_gb: profile.ram_gb,
            npu_tops: profile.npu_tops,
            latency_ms: if profile.latency_ms > 0.0 {
                profile.latency_ms
            } else {
                1.0
            },
            has_telomerase: profile.has_telomerase,
            local_models: profile.local_models,
        });
    }
    Ok(profiles)
}

/// Ciclo de vida contra nodos reales: perfiles por gRPC, plan, y ronda de telomerasa.
async fn swarm_live(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("falta --topology")?;
    let topology = load_swarm_topology(&PathBuf::from(path))?;
    if topology.data_plane.is_empty() {
        return Err("la topología no declara `data_plane` por nodo".into());
    }
    let target = value(args, "--pipelines")
        .and_then(|raw| raw.parse::<usize>().ok())
        .unwrap_or(topology.target_pipelines.max(1));

    let mut profiles = discover_profiles(&topology.data_plane).await?;
    // Los nodos declarados en la topología mandan sobre lo que diga el perfil remoto
    // (permite simular hardware distinto sin reiniciar el plano de datos).
    for declared in &topology.nodes {
        if let Some(profile) = profiles
            .iter_mut()
            .find(|profile| profile.node_id == declared.node_id)
        {
            *profile = declared.clone();
        }
    }

    let model_id = topology
        .model_id
        .clone()
        .unwrap_or_else(|| mesh_scheduler::DEFAULT_MODEL_ID.to_owned());
    let config = SwarmConfig::new(topology.model_layers, target).with_model_id(model_id);
    let mut swarm = Swarm::new(profiles, config)?;
    let mut steps: Vec<serde_json::Value> = vec![serde_json::json!({
        "step": "start",
        "status": swarm.status(),
        "route": swarm.route(RoutingRequest::default()).ok(),
    })];

    let killed: Vec<String> = value(args, "--kill")
        .unwrap_or("")
        .split(',')
        .map(|item| item.trim().to_owned())
        .filter(|item| !item.is_empty())
        .collect();
    for node_id in &killed {
        match swarm.mark_down(node_id) {
            Ok(route) => steps.push(serde_json::json!({
                "step": "failover",
                "node_id": node_id,
                "route": route,
                "status": swarm.status(),
            })),
            Err(error) => steps.push(serde_json::json!({
                "step": "failover",
                "node_id": node_id,
                "error": error.to_string(),
            })),
        }
    }

    for newcomer in &topology.newcomers {
        match swarm.add_node(newcomer) {
            Ok(action) => steps.push(serde_json::json!({
                "step": "growth",
                "node_id": newcomer.node_id,
                "kind": action.kind(),
                "status": swarm.status(),
            })),
            Err(error) => steps.push(serde_json::json!({
                "step": "growth",
                "node_id": newcomer.node_id,
                "error": error.to_string(),
            })),
        }
    }

    let mut merge: Option<serde_json::Value> = None;
    if flag(args, "--merge") {
        let participants: Vec<String> = topology
            .data_plane
            .keys()
            .filter(|node_id| !killed.contains(node_id))
            .cloned()
            .collect();
        if let Some(result) = run_telomerase_round(&topology, &participants).await {
            merge = Some(result);
        }
    }

    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "profiles": swarm.profiles().values().collect::<Vec<_>>(),
            "swarm": swarm_summary(swarm.plan()),
            "steps": steps,
            "final": swarm.status(),
            "telomerase": merge,
        }))?
    );
    Ok(())
}

/// Ejecuta una ronda de telomerasa contra los planos de datos reales.
async fn run_telomerase_round(
    topology: &SwarmTopology,
    participants: &[String],
) -> Option<serde_json::Value> {
    let mut clients: BTreeMap<String, mesh_worker_net::Telomerase> = BTreeMap::new();
    for node_id in participants {
        let Some(endpoint) = topology.data_plane.get(node_id) else {
            continue;
        };
        match mesh_worker_net::Telomerase::new(endpoint.clone(), Duration::from_secs(10)) {
            Ok(client) => {
                clients.insert(node_id.clone(), client);
            }
            Err(error) => warn!(node = %node_id, %error, "cliente de telomerasa inválido"),
        }
    }
    if clients.is_empty() {
        return None;
    }
    let merger = topology
        .merge_node
        .clone()
        .filter(|node| clients.contains_key(node))
        .or_else(|| clients.keys().next().cloned());
    let link = GrpcTelomeraseLink::new(clients, merger);

    match telomerase_round(&link, participants, link.merger().unwrap_or_default()).await {
        Ok(report) => serde_json::to_value(report).ok(),
        Err(error) => Some(serde_json::json!({ "error": error.to_string() })),
    }
}

async fn orchestrate(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("falta --topology")?;
    let topology = load_topology(&PathBuf::from(path))?;
    let mut config = ClusterConfig::new(topology.nodes.clone(), topology.total_layers)?;
    if let Some(endpoint) = topology.shared_data_plane.clone() {
        config = config.with_shared_data_plane(endpoint);
    }
    config = config.with_data_plane_map(topology.data_plane.clone());
    if let Some(ratio) = topology.head_ratio {
        config = config.with_head_ratio(ratio);
    }
    if let Some(port) = topology.base_port {
        config = config.with_base_port(port);
    }

    let mut cluster = Cluster::start(config).await?;
    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "state": cluster.state(),
            "model": cluster.model(),
            "route": cluster.route(),
            "nodes": cluster.status().nodes,
            "addresses": cluster.status().nodes.iter()
                .filter_map(|node| cluster.address_of(node).map(|addr| (node.clone(), addr.to_string())))
                .collect::<BTreeMap<_, _>>(),
        }))?
    );

    if flag(args, "--serve") {
        let shutdown = async {
            let _ = tokio::signal::ctrl_c().await;
        };
        if let Err(error) = cluster.monitor_loop(shutdown).await {
            warn!(%error, "monitor terminado con error");
        }
    }
    cluster.shutdown();
    Ok(())
}

/// Planificador de grano fino: parte cabezas de atención y sub-bloques FFN.
fn fine(args: &[String]) -> CliResult {
    let path = PathBuf::from(value(args, "--topology").ok_or("falta --topology")?);
    let topology = load_swarm_topology(&path)?;

    let mut options = PlanOptions::default();
    if let Some(raw) = value(args, "--hop-ms") {
        options.hop_ms = raw
            .parse::<f64>()
            .map_err(|_| format!("--hop-ms inválido: {raw}"))?;
    }
    if let Some(raw) = value(args, "--rate") {
        options.request_rate_rps = raw
            .parse::<f64>()
            .map_err(|_| format!("--rate inválido: {raw}"))?;
    }
    if let Some(raw) = value(args, "--granularity") {
        options.force_granularity = Some(match raw {
            "layer" | "capa" => Granularity::Layer,
            "attention" | "atencion" => Granularity::Attention,
            "attention_and_ffn" | "ffn" | "fino" => Granularity::AttentionAndFfn,
            other => return Err(format!("granularidad desconocida: {other}").into()),
        });
    }

    let model = ModelProfile::ncm(topology.model_layers);
    let plan = plan_fine_grained(&topology.nodes, &model, options)?;
    let report = serde_json::json!({
        "model": plan.model_id,
        "granularity": plan.granularity,
        "partitions": plan.partitions.len(),
        "intra_layer_cuts": plan.intra_layer_cuts,
        "covers_model": plan.covers_model(&model),
        "cost": plan.cost,
        "load": plan.load,
        "utilization": plan.utilization,
        "stable": lyapunov_stability_check(&plan),
        "sustainable_rate_rps": sustainable_rate(&plan),
        "pipeline": plan.pipeline(),
        "bottleneck": plan.bottleneck().map(|(node, utilization)| serde_json::json!({
            "node": node,
            "utilization": utilization,
        })),
    });
    println!("{}", serde_json::to_string_pretty(&report)?);
    Ok(())
}

/// Reparto de expertos MoE con el tronco replicado en cada nodo.
fn moe(args: &[String]) -> CliResult {
    let path = PathBuf::from(value(args, "--topology").ok_or("falta --topology")?);
    let topology = load_swarm_topology(&path)?;

    let model = match value(args, "--profile").unwrap_or("olmoe") {
        "olmoe" => MoEProfile::olmoe(),
        "mixtral" => MoEProfile::mixtral(),
        other => return Err(format!("perfil desconocido: {other} (olmoe | mixtral)").into()),
    };
    let overlap = match value(args, "--overlap") {
        Some(raw) => raw
            .parse::<u32>()
            .map_err(|_| format!("--overlap inválido: {raw}"))?,
        None => 1,
    };
    // Si el reparto no cabe en memoria, `plan_moe_experts` devuelve el motivo y se
    // propaga: es mejor fallar aquí que generar un plan que reviente al cargar.
    let plan = plan_moe_experts(
        &model,
        &topology.nodes,
        MoEOptions::default().with_overlap(overlap),
    )?;

    let sessions: Vec<String> = (0..200).map(|index| format!("session-{index}")).collect();
    let histogram = distribute_sessions(sessions.iter().map(String::as_str), &plan);
    let report = serde_json::json!({
        "model": plan.model_id,
        "overlap": plan.overlap,
        "nodes": plan.nodes,
        "covered_experts": plan.covered_experts,
        "total_experts": plan.total_experts,
        "balanced": plan.balanced,
        "peak_memory_utilization": plan.peak_memory_utilization(),
        "per_token_cross_node_traffic_bytes": MoEShardPlan::per_token_cross_node_traffic(),
        "session_histogram": histogram,
    });
    println!("{}", serde_json::to_string_pretty(&report)?);
    Ok(())
}

/// Perfila el nodo local con benchmarks reales y clasifica su tier.
async fn profile_node_cmd(args: &[String]) -> CliResult {
    let node_id = value(args, "--node-id").unwrap_or("local");
    let mut options = ProfileOptions::new(node_id);
    if let Some(raw) = value(args, "--npu-tops") {
        options = options.with_npu_tops(
            raw.parse::<f64>()
                .map_err(|_| format!("--npu-tops inválido: {raw}"))?,
        );
    }
    if flag(args, "--fast") {
        options = options.with_slow_benchmarks(false);
    }
    let report = profile_node_with(options).await?;
    let json = serde_json::to_string_pretty(&report)?;
    if let Some(path) = value(args, "--out") {
        std::fs::write(path, &json)?;
        // El perfil se escribe para que el selector pueda reutilizarlo sin volver a medir.
        println!("perfil escrito en {path}");
    }
    println!("{json}");
    Ok(())
}

/// Carga un catálogo o usa el de referencia.
fn load_zoo(args: &[String]) -> Result<ModelZoo, Box<dyn std::error::Error>> {
    match value(args, "--catalog") {
        Some(path) => Ok(ModelZoo::from_path(path)?),
        None => Ok(ModelZoo::hecate_reference()),
    }
}

/// Selecciona la variante que corresponde a este nodo (o a un perfil dado).
async fn zoo_cmd(args: &[String]) -> CliResult {
    let zoo = load_zoo(args)?;
    if flag(args, "--emit") {
        println!("{}", zoo.to_json()?);
        return Ok(());
    }

    let profile = match value(args, "--profile") {
        Some(path) => {
            let raw = std::fs::read_to_string(path)?;
            serde_json::from_str::<mesh_profiler::NodeCapabilityProfile>(&raw)?
        }
        None => {
            profile_node_with(
                ProfileOptions::new(value(args, "--node-id").unwrap_or("local"))
                    .with_slow_benchmarks(false),
            )
            .await?
            .profile
        }
    };

    let mut task = TaskSpec::new(value(args, "--task").unwrap_or("chat"));
    task.objective = match value(args, "--objective").unwrap_or("balanced") {
        "balanced" => Objective::Balanced,
        "latency" => Objective::Latency,
        "accuracy" => Objective::Accuracy,
        "energy" => Objective::Energy,
        other => return Err(format!("objetivo desconocido: {other}").into()),
    };
    if let Some(raw) = value(args, "--latency-budget") {
        task = task.with_latency_budget(
            raw.parse::<f64>()
                .map_err(|_| format!("--latency-budget inválido: {raw}"))?,
        );
    }
    if let Some(raw) = value(args, "--min-accuracy") {
        task = task.with_min_accuracy(
            raw.parse::<f64>()
                .map_err(|_| format!("--min-accuracy inválido: {raw}"))?,
        );
    }

    let outcome = select_variant(&profile, &task, &zoo);
    let report = match outcome {
        Ok(selection) => serde_json::json!({
            "node_id": profile.node_id,
            "tier": mesh_profiler::classify_tier(&profile, TierThresholds::default()).ok(),
            "capability_score": profile.capability_score(),
            "usable_memory_gb": profile.usable_memory_gb(),
            "selection": selection,
            "servable_models": servable_models(&profile, &zoo),
        }),
        Err(error) => serde_json::json!({
            "node_id": profile.node_id,
            "tier": mesh_profiler::classify_tier(&profile, TierThresholds::default()).ok(),
            "capability_score": profile.capability_score(),
            "usable_memory_gb": profile.usable_memory_gb(),
            "error": error.to_string(),
            "catalog": zoo.name,
        }),
    };
    println!("{}", serde_json::to_string_pretty(&report)?);
    Ok(())
}

/// Decide si la IA local debe continuar, degradarse o pausarse, y muestra el resultado.
fn guard_cmd(args: &[String]) -> CliResult {
    let zoo = load_zoo(args)?;
    let task = value(args, "--task").unwrap_or("chat").to_owned();
    let vram = match value(args, "--vram-gb") {
        Some(raw) => raw
            .parse::<f64>()
            .map_err(|_| format!("--vram-gb inválido: {raw}"))?,
        None => 8.0,
    };

    let profile = mesh_profiler::NodeCapabilityProfile {
        node_id: "simulado".to_owned(),
        cpu_cores: 8,
        cpu_ghz: 3.0,
        cpu_gflops: 60.0,
        ram_gb: 32.0,
        ram_available_gb: 20.0,
        memory_bandwidth_gbps: 25.0,
        gpu_vram_gb: vram,
        gpu_name: None,
        npu_tops: 0.0,
        disk_type: mesh_profiler::StorageKind::Ssd,
        disk_read_mbps: 2000.0,
        network_latency_ms: 0.4,
        current_load: 0.0,
        sources: std::collections::BTreeMap::new(),
        profiled_unix_ms: mesh_profiler::unix_millis(),
    };
    let mut worker = worker_for(profile, &zoo, &task)?;
    let guard = HostResourceGuard::default();

    let steps: Vec<(f64, f64)> = if flag(args, "--ramp") {
        vec![
            (0.20, 0.30),
            (0.75, 0.50),
            (0.85, 0.60),
            (0.95, 0.70),
            (0.30, 0.30),
        ]
    } else {
        let cpu = match value(args, "--cpu") {
            Some(raw) => raw
                .parse::<f64>()
                .map_err(|_| format!("--cpu inválido: {raw}"))?,
            None => 0.75,
        };
        let memory = match value(args, "--mem") {
            Some(raw) => raw
                .parse::<f64>()
                .map_err(|_| format!("--mem inválido: {raw}"))?,
            None => 0.50,
        };
        vec![(cpu, memory)]
    };

    let mut history = Vec::new();
    let process_cpu = match value(args, "--process-cpu") {
        Some(raw) => raw
            .parse::<f64>()
            .map_err(|_| format!("--process-cpu inválido: {raw}"))?,
        None => 0.0,
    };
    let process_ram = match value(args, "--process-ram") {
        Some(raw) => raw
            .parse::<f64>()
            .map_err(|_| format!("--process-ram inválido: {raw}"))?,
        None => 0.0,
    };
    for (cpu, memory) in steps {
        let metrics =
            mesh_profiler::HostMetrics::new(cpu, memory).with_process(process_cpu, process_ram);
        let report = guard.enforce(&mut worker, &metrics)?;
        history.push(serde_json::json!({
            "cpu": cpu,
            "memory": memory,
            "process_cpu": process_cpu,
            "process_ram": process_ram,
            "action": report.action,
            "changed": report.changed,
            "active_variant": report.active_variant,
            "paused": worker.is_paused(),
        }));
    }

    let output = serde_json::json!({
        "node_id": "simulado",
        "task": task,
        "policy": {
            "cpu_threshold": guard.cpu_threshold,
            "memory_threshold": guard.memory_threshold,
            "pause_threshold": guard.pause_threshold,
            "memory_pause_threshold": guard.memory_pause_threshold,
            "process_cpu_threshold": guard.process_cpu_threshold,
            "hysteresis": guard.hysteresis,
        },
        "steps": history,
        "transitions": worker.transitions(),
    });
    println!("{}", serde_json::to_string_pretty(&output)?);
    Ok(())
}

async fn probe(args: &[String]) -> CliResult {
    let endpoint = value(args, "--data-plane").ok_or("falta --data-plane")?;
    let plane = DataPlane::new(endpoint, Duration::from_secs(5))?;
    let descriptor = plane.describe().await?;
    let health = plane.health().await?;
    let (bytes, rows, cols) =
        encode_activations(&deterministic_activations(1, descriptor.d_model))?;
    let first_layer = descriptor
        .layers
        .iter()
        .map(|range| range.first)
        .min()
        .ok_or("el plano de datos no declara capas")?;
    let response = plane
        .forward(ForwardRequest {
            request_id: "probe".to_owned(),
            layer_start: first_layer,
            token_count: rows,
            d_model: cols,
            activations: bytes,
            want_trace: true,
        })
        .await?;
    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "describe": {
                "node_id": descriptor.node_id,
                "model": descriptor.model,
                "d_model": descriptor.d_model,
                "device": descriptor.device,
                "layers": descriptor.layers,
            },
            "health": {
                "alive": health.alive,
                "load": health.load,
                "latency_ms": health.latency_ms,
                "served_requests": health.served_requests,
            },
            "forward": {
                "layer_end": response.layer_end,
                "bytes": response.activations.len(),
                "trace": response.trace,
            }
        }))?
    );
    Ok(())
}

/// Resultado de una configuración de benchmark.
#[derive(Debug, Clone, Serialize)]
struct BenchResult {
    nodes: usize,
    concurrency: usize,
    requests: usize,
    data_plane: String,
    p50_ms: f64,
    p95_ms: f64,
    p99_ms: f64,
    mean_ms: f64,
    throughput_rps: f64,
    errors: usize,
}

fn percentile(sorted: &[f64], fraction: f64) -> f64 {
    if sorted.is_empty() {
        return 0.0;
    }
    let index = ((sorted.len() - 1) as f64 * fraction).round() as usize;
    sorted[index.min(sorted.len() - 1)]
}

async fn bench(args: &[String]) -> CliResult {
    let node_count: usize = value(args, "--nodes")
        .unwrap_or("3")
        .parse()
        .map_err(|_| "--nodes inválido")?;
    let total_layers: u32 = value(args, "--layers")
        .unwrap_or("12")
        .parse()
        .map_err(|_| "--layers inválido")?;
    let tokens: u32 = value(args, "--tokens")
        .unwrap_or("8")
        .parse()
        .map_err(|_| "--tokens inválido")?;
    let d_model: u32 = value(args, "--d-model")
        .unwrap_or("24")
        .parse()
        .map_err(|_| "--d-model inválido")?;
    let requests: usize = value(args, "--requests")
        .unwrap_or("200")
        .parse()
        .map_err(|_| "--requests inválido")?;
    let levels: Vec<usize> = value(args, "--concurrency")
        .unwrap_or("1,8,32")
        .split(',')
        .map(|raw| raw.trim().parse().map_err(|_| "--concurrency inválido"))
        .collect::<Result<_, _>>()?;
    let use_mock = flag(args, "--mock");
    let real_endpoint = value(args, "--data-plane").map(ToOwned::to_owned);
    if !use_mock && real_endpoint.is_none() {
        return Err("indica --mock o --data-plane <url>".into());
    }
    // Latencia de cómputo por fragmento. Sin ella el mock responde en microsegundos y el
    // benchmark mide TCP, no el camino caliente: con 0 ms ninguna optimización de cerrojos
    // puede notarse porque el cerrojo nunca se solapa entre peticiones.
    let compute_ms: f64 = value(args, "--compute-latency-ms")
        .unwrap_or("0")
        .parse()
        .map_err(|_| "--compute-latency-ms inválido")?;
    if !compute_ms.is_finite() || compute_ms < 0.0 {
        return Err("--compute-latency-ms debe ser un número no negativo".into());
    }
    let compute_latency = Duration::from_secs_f64(compute_ms / 1000.0);

    let capacities = bench_nodes(node_count);
    let probe_plan = assign_layers(&capacities, total_layers, AssignOptions::default())?;

    // Un plano de datos simulado por nodo, cada uno con el fragmento del plan.
    let mut endpoints: BTreeMap<String, String> = BTreeMap::new();
    let mut mocks = Vec::new();
    if use_mock {
        for node in &capacities {
            let ranges = probe_plan.ranges_of(&node.node_id).to_vec();
            let endpoint = spawn_mock(&node.node_id, &ranges, compute_latency).await?;
            endpoints.insert(node.node_id.clone(), endpoint.clone());
            mocks.push(endpoint);
        }
    } else if let Some(endpoint) = real_endpoint.clone() {
        for node in &capacities {
            endpoints.insert(node.node_id.clone(), endpoint.clone());
        }
    }

    let mut config = ClusterConfig::new(capacities.clone(), total_layers)?
        .with_head_ratio(0.25)
        .with_health_interval(Duration::from_millis(500))
        .with_failure_threshold(3);
    config = if use_mock {
        config.with_data_plane_map(endpoints)
    } else {
        config.with_shared_data_plane(real_endpoint.unwrap_or_default())
    };

    let mut cluster = Cluster::start(config).await?;
    let head = cluster
        .route()
        .and_then(|route| route.head().map(ToOwned::to_owned))
        .ok_or("sin ruta activa")?;
    let head_address = cluster.address_of(&head).ok_or("cabeza sin dirección")?;
    let (bytes, rows, cols) = encode_activations(&deterministic_activations(tokens, d_model))?;
    let mut results = Vec::new();

    for concurrency in levels {
        let workers = concurrency.max(1);
        // Calentamiento: 10 peticiones descartadas antes de medir.
        for _ in 0..10 {
            let _ = cluster.forward(bytes.clone(), rows, cols).await;
        }
        let started = Instant::now();
        let base = requests / workers;
        let extra = requests % workers;
        let mut handles = Vec::with_capacity(workers);
        for index in 0..workers {
            let batch = base + usize::from(index < extra);
            if batch == 0 {
                continue;
            }
            let client = WorkerClient::new(head_address, Duration::from_secs(10));
            let payload = bytes.clone();
            handles.push(tokio::spawn(async move {
                let mut local = Vec::with_capacity(batch);
                let mut failures = 0_usize;
                for _ in 0..batch {
                    let start = Instant::now();
                    match client.forward(None, 0, payload.clone(), rows, cols).await {
                        Ok(_) => {
                            local.push(start.elapsed().as_secs_f64() * 1000.0);
                        }
                        Err(_) => failures += 1,
                    }
                }
                (local, failures)
            }));
        }
        let mut samples: Vec<f64> = Vec::with_capacity(requests);
        let mut errors = 0_usize;
        for handle in handles {
            let (local, failures) = handle.await?;
            samples.extend(local);
            errors += failures;
        }
        let elapsed = started.elapsed().as_secs_f64();
        samples.sort_by(f64::total_cmp);
        let mean = if samples.is_empty() {
            0.0
        } else {
            samples.iter().sum::<f64>() / samples.len() as f64
        };
        results.push(BenchResult {
            nodes: node_count,
            concurrency,
            requests,
            data_plane: if use_mock {
                "rust-mock".to_owned()
            } else {
                "python-grpc".to_owned()
            },
            p50_ms: round3(percentile(&samples, 0.50)),
            p95_ms: round3(percentile(&samples, 0.95)),
            p99_ms: round3(percentile(&samples, 0.99)),
            mean_ms: round3(mean),
            throughput_rps: round3(if elapsed > 0.0 {
                samples.len() as f64 / elapsed
            } else {
                0.0
            }),
            errors,
        });
    }
    cluster.shutdown();
    drop(mocks);

    if flag(args, "--json") {
        println!("{}", serde_json::to_string_pretty(&results)?);
    } else {
        println!(
            "{:>6} {:>12} {:>9} {:>9} {:>9} {:>12} {:>7}",
            "nodes", "concurrency", "p50 ms", "p95 ms", "p99 ms", "thrpt rps", "errors"
        );
        for row in &results {
            println!(
                "{:>6} {:>12} {:>9.3} {:>9.3} {:>9.3} {:>12.1} {:>7}",
                row.nodes,
                row.concurrency,
                row.p50_ms,
                row.p95_ms,
                row.p99_ms,
                row.throughput_rps,
                row.errors
            );
        }
    }
    Ok(())
}

/// Mide la ruta **del motor**: un pipeline de N etapas hablando `InferenceBackend`.
///
/// # Por qué es un subcomando aparte de `bench`
///
/// Porque mide otra cosa. `bench` recorre el camino del plano de control hacia el plano de datos
/// por gRPC; aquí no hay gRPC: cada etapa habla por HTTP con un motor. Mezclarlos en un mismo
/// comando sería publicar dos latencias distintas bajo el mismo nombre.
///
/// Sirve para lo que `bench --mock` no puede: decir cuánto pesa el motor frente al plano de
/// control, y si la garantía de convivencia con el host se sostiene cuando la latencia la domina
/// el motor y no el enjambre.
async fn bench_engine(args: &[String]) -> CliResult {
    use mesh_worker_net::{
        BackendKind, CompletionRequest, InferenceBackend, MockBackend, from_kind,
    };

    let kind_name = value(args, "--backend").unwrap_or("llama_cpp");
    let kind = match kind_name {
        "mock" => BackendKind::Mock,
        "llama_cpp" => BackendKind::LlamaCpp,
        "vllm" => BackendKind::Vllm,
        "mlc" => BackendKind::Mlc,
        other => return Err(format!("--backend desconocido: {other}").into()),
    };
    let url = value(args, "--backend-url")
        .unwrap_or("http://127.0.0.1:8080")
        .to_owned();
    let stages: usize = value(args, "--nodes")
        .unwrap_or("1")
        .parse()
        .map_err(|_| "--nodes inválido")?;
    if stages == 0 {
        return Err("--nodes debe ser al menos 1".into());
    }
    let tokens: u32 = value(args, "--tokens")
        .unwrap_or("16")
        .parse()
        .map_err(|_| "--tokens inválido")?;
    let requests: usize = value(args, "--requests")
        .unwrap_or("30")
        .parse()
        .map_err(|_| "--requests inválido")?;
    let levels: Vec<usize> = value(args, "--concurrency")
        .unwrap_or("1,8,32")
        .split(',')
        .map(|raw| raw.trim().parse().map_err(|_| "--concurrency inválido"))
        .collect::<Result<_, _>>()?;
    let timeout_ms: u64 = value(args, "--timeout-ms")
        .unwrap_or("120000")
        .parse()
        .map_err(|_| "--timeout-ms inválido")?;
    let timeout = Duration::from_millis(timeout_ms);

    // Un motor por etapa. Con `mock` se declara una latencia por token para que el pipeline
    // tenga un coste comparable: sin ella, el motor en memoria responde en microsegundos y la
    // comparación contra un motor real mediría la diferencia entre dormir y no dormir.
    let mock_ms: f64 = value(args, "--mock-latency-ms")
        .unwrap_or("2")
        .parse()
        .map_err(|_| "--mock-latency-ms inválido")?;
    let backends: std::sync::Arc<Vec<Box<dyn InferenceBackend>>> = std::sync::Arc::new(
        (0..stages)
            .map(|_| {
                if kind == BackendKind::Mock {
                    Ok(Box::new(
                        MockBackend::new("mock")
                            .with_latency(Duration::from_secs_f64(mock_ms / 1000.0)),
                    ) as Box<dyn InferenceBackend>)
                } else {
                    from_kind(kind, &url, timeout)
                }
            })
            .collect::<Result<Vec<_>, _>>()
            .map_err(|error| format!("no se pudo construir el motor: {error}"))?,
    );

    // Comprobación de salud previa: si el motor no responde, es mejor decirlo aquí que
    // publicar una tabla de errores.
    backends[0]
        .health()
        .await
        .map_err(|error| format!("el motor {} no responde en {url}: {error}", kind.as_str()))?;

    let mut results = Vec::new();
    // Sal de la ejecución: entra en cada prompt para que dos pasadas del mismo benchmark no
    // compartan prefijo. Sin ella, la caché de prompt del motor hace que la segunda rama de un
    // A/B sea más rápida por construcción y el cociente cargado/reposo salga por debajo de 1.
    let run_salt = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_nanos());
    for concurrency in levels {
        let workers = concurrency.max(1);
        let base = requests / workers;
        let extra = requests % workers;
        let started = Instant::now();
        let mut handles = Vec::with_capacity(workers);
        for index in 0..workers {
            let batch = base + usize::from(index < extra);
            if batch == 0 {
                continue;
            }
            let stages_ref = std::sync::Arc::clone(&backends);
            handles.push(tokio::spawn(async move {
                let mut local = Vec::with_capacity(batch);
                let mut failures = 0_usize;
                for index in 0..batch {
                    let start = Instant::now();
                    // Prompt distinto por petición. `llama-server` cachea el prefijo del prompt
                    // (`kv_unified`), así que repetir la misma cadena hace que la segunda
                    // medición de un A/B sea más rápida **independientemente de la carga**, y el
                    // cociente cargado/reposo sale < 1 sin que signifique nada. Un contador
                    // invalida la caché y deja las dos ramas en igualdad.
                    let mut current =
                        format!("Peticion {run_salt}-{index}. Escribe una lista de tres colores:");
                    let mut ok = true;
                    for stage in stages_ref.iter() {
                        if let Ok(response) = stage
                            .complete(CompletionRequest::greedy(current.clone(), tokens))
                            .await
                        {
                            current = response.text;
                        } else {
                            ok = false;
                            break;
                        }
                    }
                    if ok {
                        local.push(start.elapsed().as_secs_f64() * 1000.0);
                    } else {
                        failures += 1;
                    }
                }
                (local, failures)
            }));
        }
        let mut samples: Vec<f64> = Vec::with_capacity(requests);
        let mut errors = 0_usize;
        for handle in handles {
            let (local, failures) = handle.await?;
            samples.extend(local);
            errors += failures;
        }
        let elapsed = started.elapsed().as_secs_f64();
        samples.sort_by(f64::total_cmp);
        let mean = if samples.is_empty() {
            0.0
        } else {
            samples.iter().sum::<f64>() / samples.len() as f64
        };
        results.push(BenchResult {
            nodes: stages,
            concurrency,
            requests,
            data_plane: format!("engine:{}", kind.as_str()),
            p50_ms: round3(percentile(&samples, 0.50)),
            p95_ms: round3(percentile(&samples, 0.95)),
            p99_ms: round3(percentile(&samples, 0.99)),
            mean_ms: round3(mean),
            throughput_rps: round3(if elapsed > 0.0 {
                samples.len() as f64 / elapsed
            } else {
                0.0
            }),
            errors,
        });
    }

    if flag(args, "--json") {
        println!("{}", serde_json::to_string_pretty(&results)?);
    } else {
        println!(
            "{:>6} {:>12} {:>9} {:>9} {:>9} {:>12} {:>7}",
            "nodes", "concurrency", "p50 ms", "p95 ms", "p99 ms", "thrpt rps", "errors"
        );
        for row in &results {
            println!(
                "{:>6} {:>12} {:>9.3} {:>9.3} {:>9.3} {:>12.1} {:>7}",
                row.nodes,
                row.concurrency,
                row.p50_ms,
                row.p95_ms,
                row.p99_ms,
                row.throughput_rps,
                row.errors
            );
        }
    }
    Ok(())
}

fn round3(value: f64) -> f64 {
    (value * 1000.0).round() / 1000.0
}

/// Topología sintética para el benchmark: GPU, NPU y portátil escalados a `n` nodos.
fn bench_nodes(count: usize) -> Vec<NodeCapacity> {
    let mut nodes = vec![
        NodeCapacity::new("gpu", 6.0, 32.0).with_latency_ms(1.0),
        NodeCapacity::new("mini", 0.0, 16.0)
            .with_npu(8.0)
            .with_latency_ms(2.0),
        NodeCapacity::new("laptop", 1.0, 8.0)
            .with_npu(2.0)
            .with_latency_ms(3.0),
    ];
    nodes.truncate(count.max(1));
    while nodes.len() < count.max(1) {
        let index = nodes.len();
        nodes.push(
            NodeCapacity::new(format!("extra-{index}"), 1.0, 8.0)
                .with_npu(1.0)
                .with_latency_ms(4.0),
        );
    }
    nodes
}

async fn spawn_mock(
    node_id: &str,
    layers: &[LayerRange],
    compute_latency: Duration,
) -> Result<String, Box<dyn std::error::Error>> {
    use mesh_proto::DataPlaneServer;
    use mesh_worker_net::MockDataPlane;
    use tonic::transport::Server;

    let port = mesh_worker_net::testing::free_port();
    let service = MockDataPlane::new(
        node_id,
        "ncm",
        layers
            .iter()
            .map(|range| mesh_proto::LayerRange {
                first: range.first,
                last: range.last,
            })
            .collect(),
    )
    .with_compute_latency(compute_latency);
    let address: SocketAddr = format!("127.0.0.1:{port}").parse()?;
    tokio::spawn(async move {
        let _ = Server::builder()
            .add_service(DataPlaneServer::new(service))
            .serve(address)
            .await;
    });
    for _ in 0..200 {
        if tokio::net::TcpStream::connect(address).await.is_ok() {
            break;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    Ok(format!("http://127.0.0.1:{port}"))
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;
    #[test]
    fn parses_layer_ranges() {
        let ranges = parse_layers("0-3,4-7,9").expect("válido");
        assert_eq!(ranges.len(), 3);
        assert_eq!(ranges[2], LayerRange { first: 9, last: 9 });
        assert!(parse_layers("").is_err());
        assert!(parse_layers("5-1").is_err());
        assert!(parse_layers("abc").is_err());
    }

    #[test]
    fn parses_routing_table() {
        let args: Vec<String> = vec![
            "--route".to_owned(),
            "7=127.0.0.1:8001".to_owned(),
            "--route".to_owned(),
            "10=127.0.0.1:8002".to_owned(),
        ];
        let table = parse_route(&args).expect("válido");
        assert_eq!(table.len(), 2);
        assert_eq!(table[&7].port(), 8001);
        assert!(parse_route(&["--route".to_owned()]).is_err());
        assert!(parse_route(&["--route".to_owned(), "sin-igual".to_owned()]).is_err());
    }

    #[test]
    fn percentiles_are_bounded() {
        let values = vec![1.0, 2.0, 3.0, 4.0, 5.0];
        assert!((percentile(&values, 0.0) - 1.0).abs() < f64::EPSILON);
        assert!((percentile(&values, 1.0) - 5.0).abs() < f64::EPSILON);
        assert!((percentile(&values, 0.5) - 3.0).abs() < f64::EPSILON);
        assert!(percentile(&[], 0.5).abs() < f64::EPSILON);
    }

    #[test]
    fn bench_nodes_scales() {
        assert_eq!(bench_nodes(2).len(), 2);
        assert_eq!(bench_nodes(5).len(), 5);
        assert_eq!(bench_nodes(0).len(), 1);
        assert_eq!(bench_nodes(3)[0].node_id, "gpu");
    }

    #[test]
    fn topology_parses_json() {
        let raw = r#"{
            "total_layers": 12,
            "nodes": [
                {"node_id": "a", "vram_gb": 6.0, "ram_gb": 32.0},
                {"node_id": "b", "vram_gb": 0.0, "ram_gb": 16.0, "npu_tops": 8.0}
            ],
            "data_plane": {"a": "http://127.0.0.1:1", "b": "http://127.0.0.1:2"}
        }"#;
        let topology: Topology = serde_json::from_str(raw).expect("topología válida");
        assert_eq!(topology.total_layers, 12);
        assert_eq!(topology.nodes.len(), 2);
        assert_eq!(topology.data_plane.len(), 2);
        assert!(topology.shared_data_plane.is_none());
    }
}
