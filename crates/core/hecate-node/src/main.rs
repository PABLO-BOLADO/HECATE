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

// The document `/health` publishes is one `json!` of some ninety entries: more than the
// compiler expands by default.
#![recursion_limit = "256"]

// Instrumento de medida, no código de producción: el conjunto de tareas solo sirve para
// puntuar esas veinte preguntas, así que no puede ser el juez del camino de la petición. Vive en
// `mesh_quality`, fuera de este binario, para que `tests/rust/` pueda usarlo (fila 25); el binario
// no lo importa en ninguna parte salvo en sus propios tests.
mod ask;
mod cableado;
mod chat;
mod check;
mod compute;
mod foresee;
mod gguf;
mod ingress;
mod link;
mod packed;
mod par;
mod tap;
mod teach;
mod tissue_tls;
mod tls;
mod up;

use std::collections::BTreeMap;
use std::net::{IpAddr, Ipv4Addr, SocketAddr};
use std::path::PathBuf;
use std::process::ExitCode;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

use mesh_discovery::gossip::{GossipMessage, GossipPayload, select_peers};
use mesh_discovery::{DiscoveredNode, MdnsDiscovery, NodeRegistry};
use mesh_orchestrator::{
    Cluster, ClusterConfig, ClusterRole, GrpcTelomeraseLink, GuardSupervisor, HecateModeController,
    HostResourceGuard, ModeAdmission, ModeConfig, ModeController, PauseOnlyWorker, PeerHealth,
    SpeculativeConfig, Swarm, SwarmConfig, simulate, telomerase_round, total_variation, worker_for,
};
use mesh_profiler::{HostSampler, ProfileOptions, TierThresholds, profile_node_with};
use mesh_proto::{ForwardRequest, deterministic_activations, encode_activations};
use mesh_router::{NodeId, NodeState, NodeStates, RouteWeights, RoutingRequest, score_route};
use mesh_scheduler::{AssignOptions, LayerRange, NodeCapacity, assign_layers};
use mesh_scheduler::{
    Granularity, MoEOptions, MoEProfile, MoEShardPlan, ModelProfile, ModelZoo, Objective,
    PlanOptions, TaskSpec, distribute_sessions, lyapunov_stability_check, plan_fine_grained,
    plan_moe_experts, select_variant, servable_models, sustainable_rate,
};
use mesh_scheduler::{GrowthAction, NodeProfile, SwarmPlan, growth_decision, plan_swarm_named};
use mesh_scheduler::{HaldaOptions, MS_PER_LAYER, assign_layers_halda, uniform_plan};
use mesh_worker_net::{BackendKind, InferenceBackend, from_kind};
use mesh_worker_net::{DataPlane, Worker, WorkerClient, WorkerConfig};

use crate::ingress::{IngressConfig, IngressState};
use serde::{Deserialize, Serialize};
use tracing::{info, warn};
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

/// The questions of `--taught-questions`: a JSON list of strings, or of objects that carry
/// the question under `question` or `prompt`. A file that cannot be read, is not such a
/// list or holds an entry that is no question is refused: a cell started as if it had been
/// told its taught questions, and holding none, would be asked what it holds and say
/// nothing, silently.
fn taught_questions(path: &str) -> Result<Vec<String>, String> {
    let text = std::fs::read_to_string(path)
        .map_err(|error| format!("--taught-questions {path}: {error}"))?;
    let list: Vec<serde_json::Value> = serde_json::from_str(&text)
        .map_err(|error| format!("--taught-questions {path}: not a JSON list ({error})"))?;
    let questions: Vec<String> = list
        .iter()
        .filter_map(|entry| {
            entry
                .as_str()
                .or_else(|| entry.get("question").and_then(serde_json::Value::as_str))
                .or_else(|| entry.get("prompt").and_then(serde_json::Value::as_str))
        })
        .map(str::trim)
        .filter(|question| !question.is_empty())
        .map(str::to_owned)
        .collect();
    if questions.len() != list.len() || questions.is_empty() {
        return Err(format!(
            "--taught-questions {path}: {} of {} entries are a question",
            questions.len(),
            list.len()
        ));
    }
    Ok(questions)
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

/// `hecate-node goose`: the kernel written in Goose against the rules written in Rust, on
/// this machine.
///
/// # Why it exists
///
/// The kernel is C written by a compiler, and this project ran it on one kind of machine. A
/// node does not use it unless told, because the rules in Rust are faster than reaching it;
/// this command turns it on for one comparison, which says whether it works on this machine
/// and what each of the two takes here. It fails when the two differ, so that a script can
/// ask.
fn goose(args: &[String]) -> CliResult {
    let rounds = match value(args, "--rounds") {
        Some(raw) => raw
            .parse::<u32>()
            .map_err(|_| format!("--rounds has to be a number, not {raw:?}"))?,
        None => 4_000,
    };
    if !hecate_goose::built_in() {
        println!("the Goose kernel is not built into this binary: the rules in Rust are used");
        return Ok(());
    }
    let before = hecate_goose::state();
    hecate_goose::turn(true);
    let state = hecate_goose::state();
    println!(
        "the Goose kernel: built in · without this command it is {} · started for it: {}",
        before.as_str(),
        state.as_str()
    );
    if state != hecate_goose::State::Checked {
        return Err("the kernel did not answer its known questions: it is not used".into());
    }
    let found = mesh_router::goose_conformance::run(rounds);
    println!(
        "{} rounds · {} readings compared · {} declined (a text the kernel does not read; the \
         rule in Rust decides those) · {} different",
        found.rounds,
        found.compared,
        found.declined,
        found.different.len()
    );
    if found.compared > 0 {
        let each = |took: std::time::Duration| took.as_nanos() / u128::from(found.compared);
        println!(
            "a reading: {} ns by the rules in Rust · {} ns through the kernel, its thread included",
            each(found.by_rust),
            each(found.by_kernel)
        );
    }
    for line in &found.different {
        println!("DIFFERENT {line}");
    }
    if !found.different.is_empty() {
        return Err(
            "the kernel and the rules in Rust differ: leave it off (HECATE_GOOSE=off)".into(),
        );
    }
    if found.compared == 0 {
        return Err("nothing was compared".into());
    }
    // Said of this run, not of the one the default was decided on: a build that is not
    // optimised, or another machine, can have the kernel as the faster.
    let faster = if found.by_kernel < found.by_rust {
        "here the kernel was the faster"
    } else {
        "here the rules in Rust were the faster"
    };
    println!("they agree; {faster}. A node uses the rules in Rust unless HECATE_GOOSE=on");
    Ok(())
}

/// What `--version` prints: the version of the tree the binary was built from and what it was
/// built for.
///
/// The guide for a second machine had "`hecate-node --version` answers" as the first thing to
/// see on the board, and the command did not exist: found on 2026-11-24 by rehearsing that
/// guide on one machine. It is the cheapest way to see that a binary built on another machine
/// starts at all, so it reads nothing and opens nothing.
fn version_line() -> String {
    format!(
        "hecate-node {} ({}-{})",
        env!("CARGO_PKG_VERSION"),
        std::env::consts::ARCH,
        std::env::consts::OS
    )
}

/// The commands of the design of earlier phases, in which one model was split in layers
/// across machines. No request to the tissue reaches them (ADR 0282).
const OF_THE_EARLIER_DESIGN: [&str; 12] = [
    "orchestrate",
    "plan",
    "swarm",
    "swarm-sim",
    "swarm-live",
    "fine",
    "halda",
    "speculative",
    "moe",
    "zoo",
    "probe",
    "bench",
];

/// What a command of the earlier design says before it does anything, and nothing for any
/// other command.
///
/// # Why it exists
///
/// Those commands are in the help under a heading that says the tissue does not use them,
/// which only somebody who reads the help sees. Taking a command away breaks whoever calls
/// it, so it is said one major version before: here, each time one is run. It goes to the
/// error stream, because some of them print JSON that another program reads.
fn deprecated_of_the_earlier_design(command: &str) -> Option<String> {
    OF_THE_EARLIER_DESIGN.contains(&command).then(|| {
        format!(
            "hecate-node: `{command}` is of the design of earlier phases, which the tissue \
             does not use. It is deprecated and will be removed in version 5.0."
        )
    })
}

async fn run(args: &[String]) -> CliResult {
    if let Some(said) = args
        .first()
        .and_then(|command| deprecated_of_the_earlier_design(command))
    {
        eprintln!("{said}");
    }
    match args.first().map(String::as_str) {
        Some("--version" | "-V" | "version") => {
            println!("{}", version_line());
            Ok(())
        }
        Some("serve") => serve(&args[1..]).await,
        Some("up") => up::up(&args[1..]).await,
        Some("check") => check::check(&args[1..]).await,
        Some("token") => {
            println!("{}", tissue_tls::a_new_token()?);
            Ok(())
        }
        Some("goose") => goose(&args[1..]),
        Some("ask") => ask::ask(&args[1..]).await,
        Some("tissue") => ask::tissue(&args[1..]).await,
        Some("leave") => ask::leave(&args[1..]).await,
        Some("teach") => teach::teach(&args[1..]).await,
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

USAGE:
  hecate-node <command> [options]

COMMANDS:
  up           Start a whole cell: look at the machine, choose the model that fits, start
               the engine and serve on the network (--models-dir or HECATE_MODELS). With
               --cell segmentation|concept|action, a cell whose model does not write text,
               behind the handlers sidecar; with --cell remote, one whose engine is a
               service somewhere else (a reserve unless told otherwise)
  check        Says, without starting anything, what would stop `up` on this machine: the
               engine, the models, the memory, the doors, and whether the cells it is told
               about answer and say who they are (it takes the options of `up`)
  token        Print a new token for a tissue, made by the machine: give the same one to
               every node (--token or HECATE_TOKEN). Between machines the nodes that
               hold it speak a TLS made from it, with nothing else to set up
  serve        Start a node in front of an engine that is already running (what `up` does
               after it has started the engine)
  ask          Ask the tissue through any of its nodes (--node URL or HECATE_NODE)
  tissue       List what the tissue serves, seen from a node (--catalogue: each cell
               and what was measured of it)
  leave        Tell the cell at --node to leave the tissue: it says so to the other cells,
               which stop asking it at once, and stops. The tissue goes on without it; a
               cell is added by starting it with `up` and the address of any cell
               (--ingress-seed)
  teach        Check the tissue on questions whose answers are known: a file of them, a
               JSON list or one object a line with `question`, `answer` and optionally
               `kind` (--per-kind N: at most N of every kind; --as-written: without the
               words that let a cell work the answer out; --at-once N: N questions
               with the node at a time). What the node then holds
               of each cell is printed; the answers stay in the node that was asked
  profile      Measure this machine and say what each model would do on it
               (--models-dir) before any is loaded
  --version    The version of this binary and what it was built for
  goose        Compare the kernel written in Goose with the rules written in Rust on this
               machine (--rounds N, 4000 unless told): whether it is built in, whether the
               two agree, and what each takes. The node does not use the kernel unless
               HECATE_GOOSE=on: the rules in Rust are the faster of the two
  guard        Say whether the local AI should go on, step down or pause, from the load
               of the host

  Of the design of earlier phases, in which one model was split in layers across machines
  (the tissue does not use them; deprecated, to be removed in version 5.0):
  orchestrate  Start a whole cluster from a JSON file of its topology
  plan         Print how a topology divides the layers
  swarm        Plan N pipelines at once and decide the growth
  swarm-sim    Simulate the life cycle (failures and new nodes) without a network
  swarm-live   The life cycle against real nodes (gRPC profile and telomerase)
  fine         Plan the fine partition (heads and sub-blocks of the FFN)
  halda        Compare the Halda division with the uniform one
  speculative  Sweep the speculative acceptance as the draft diverges
  moe          Divide experts with the trunk replicated
  zoo          Choose the variant of a model for this node
  probe        Ask Describe/Forward of a gRPC data plane
  bench        Measure latency and concurrency of the pipeline (JSON)

OPTIONS OF `up` (everything else is passed on to `serve`):
  --cells <file>          Start every cell a file names, one after the other, as one tissue
                          (docs/operations/cells-file.md); what follows --cells <file>, such
                          as a token or an engine, goes to every cell
  --only <a,b>            With --cells: start only the cells of the file with these names,
                          each at the door it has in the whole file. It is how a cell is
                          added to a tissue that is running
  --without <a,b>         With --cells: start every cell of the file but these
  --models-dir <dir>      Where the .gguf models are (or HECATE_MODELS); the largest that fits
                          in the cell's share of the free memory is served
  --model <name|file>     Serve this model instead of choosing one
  --mmproj <file>         The projector of a vision model (found by itself when it sits next
                          to the model)
  --memory-share <f>      Fraction of the free memory the cell may take (0.5)
  --accelerator <auto|shared|none>
                          What the accelerator is, when the machine is read wrongly:
                          shared (a GPU on the system memory, a Jetson), none (the
                          model runs on the processor). auto asks the machine
  --accelerator-device <name>
                          The one device, by the name the engine lists it under, this
                          cell's model lives on; counted by device. Unsaid: the engine
                          places the model on the devices it sees, as before. Refused
                          with --accelerator shared or none, for a name the engine does
                          not list, and for an engine that cannot be told a device
  --engine <file>         The llama-server binary (or HECATE_LLAMA_SERVER)
  --engine-port <port>    Port of the engine (a free one by default)
  --engine-slots <n>      Answers the engine generates at once, each with the whole context
                          (4; fewer when the model and that many contexts do not fit)
  --engine-cache-mib <n>  Memory of the machine the engine may keep for prompts it has read
                          before (0: none; what is granted is not counted as free)
  --engine-watch off      Do not start the engine again when it has exited or has stopped
                          generating (it is watched, and started again, by default)
  --yield-to-host <f|off> The share of the processor that, taken by processes other than the
                          tissue's, means somebody is using the machine: the tissue is then
                          given one answer at a time (0.30; `off` not to look)
  --draft <auto|none|file>  The small model that drafts for the cell's model (speculative
                          decoding): the smallest of the same series beside it, when it fits
                          (auto), none, or a file
  --learn <file>          The cell learns from this file of its own, round after round, and
                          merges what its peers learnt: adapters cross between the cells, the
                          file does not (--learn-rounds 20, --learn-passes 2)
  --adapter <file>        An adapter the engine applies over the cell's model: what the cell, or
                          the tissue, learnt (scripts/federated-adapters.py writes one)
  --cell npu --model <dir>  A model in OpenVINO form on the neural processor of the machine
                          (--device GPU.0 or CPU for another device): scripts/npu-cell.py
  --cell <kind>           segmentation | concept | action: a model behind the handlers
                          sidecar. remote: a model at a service (with --backend-endpoint,
                          --backend-model and --backend-key-env)
  --python <file>         The Python that runs the sidecar (or HECATE_PYTHON)
  --model-load-minutes <n>
                          How long a cell behind the sidecar may take to load its
                          model before up gives up (30). The cell is not ready, and
                          not in the tissue, until its model is loaded and has run once

OPTIONS OF `ask`:
  --node <url>            Any node of the tissue (or HECATE_NODE)
  --model <name>          Ask for one model instead of the tissue
  --think                 The cells work the question out; the answer is their conclusion
  --stream                Print the answer as it is written
  --image <file>          A picture the question is about (once per picture)
  --want <kind>           The kind of answer wanted: mask | vector | action
  --max-tokens <n>        Upper bound of new tokens
  --timeout-s <s>         How long to wait (300)
  --token <t>             The token of the tissue (or HECATE_TOKEN)
  --json                  Print the whole reply

OPTIONS OF `serve`:
  --node-id <id>          The name of this node (required)
  --ingress <host:port>   Open the door of the cell (POST /v1/completions, /v1/chat/completions)
  --model <name>          The name of the model this cell serves
  --backend <kind>        The engine of the cell: llama_cpp | vllm | mlc | py_torch | remote | mock
                          `remote` is a cell whose model is served by an HTTPS API in the chat
                          dialect of OpenAI: --backend-endpoint https://…/v1, --backend-model
                          <its name at the service> and --backend-key-env <VARIABLE with the key>
  --mock-backend          Short for --backend mock (it generates no real text)
  --backend-endpoint <url> The HTTP address of the engine (each kind has its default)
  --ingress-seed <url>    The address of one cell of the tissue (repeatable). It is asked who
                          it is — name, model, role, what it reads — and what it says holds
  --ingress-seed <id=url[,model][,skill:v][,latencia:ms]>  The older form: what is declared
                          holds until the cell answers. Without a model it receives no
                          forwards; `skill:v` declares that peer's speciality (it wins over
                          `--skill`) and `latencia:ms` its declared latency
  --ingress-max-tokens <n> Ceiling of new tokens the door accepts (512)
  --instruccion-sistema <t> The system text sent to the model before the question. By default
                          the one of the contract (examples/instruccion-sistema.txt). Without
                          one the model continues the text instead of answering
  --sin-instruccion       Send no system message
  --token <secret>        The token of the tissue (or HECATE_TOKEN). With it every route asks
                          for `Authorization: Bearer <secret>` and the node presents it to its
                          peers; `/health` without it only says the node is alive. Without a
                          token the node answers anyone who reaches its port. With one, what
                          crosses to another machine goes over a TLS made from the token, and
                          a caller from another machine is served only over it
  --token-old <secret>    The token the tissue is leaving (or HECATE_TOKEN_OLD), beside
                          --token, the one it is moving to: this node is then known to the
                          nodes that hold either and takes both for the tissue. To change
                          the token without stopping the tissue, start each node again with
                          both, one at a time; when all have been, start each again with
                          --token alone. The old token is shut out when the last one has
  --plain-lan             Keep what crosses between machines in the clear, the token with
                          it, as before 4.17: for a node of an older version in the tissue,
                          or a client on another machine that cannot be given the token
  --read-timeout-ms <ms>  How long a caller has to finish sending its request (15000). A
                          connection that sends nothing stops taking a place when it expires
  --role <r>              The role of this cell in the tissue: `specialist:<niche>` (it only
                          answers tasks of its niche: code, math, creative, or one it names),
                          `multipotential` (any task; the default) or `reserve` (it waits, and
                          comes in when cells are missing or one fails). It travels in every
                          announcement
  --modality <kinds>      What this cell reads besides text: `vision` (several by commas), and
                          what it answers when that is not text: `mask`, `vector`, `action`. A
                          `py_torch` cell declares it by itself from the type of its model. A
                          question with a picture is put only to the cells that declare it; the
                          engine has to be a vision model (llama.cpp with --mmproj)
  --tissue <m>            How a request that names no model is answered. `reconcile` (the
                          default): the cells the question needs propose and, if they disagree,
                          one cell of each family sees what the others concluded and works it
                          out once more. `choose`: on a disagreement the answer is chosen by the
                          record of the cells. `synthesize`: the best placed cell composes one
                          answer from all. `off`: one expert answers, as before the tissue. The
                          cost in generations is in every reply
  --tissue-activate <needed|all>  Which cells are activated: only the ones the question needs
                          (the specialist of its niche, or one of each family of models; the
                          rest wait and come in if the one that answers doubts or they do not
                          agree), or every cell that qualifies (needed)
  --tissue-width <n>      The most cells that propose (no limit by default: it is a budget,
                          not a limit of the tissue)
  --tissue-min-cells <n>  Cells the tissue wants before it leaves the reserve alone (2)
  --tissue-classify <auto|cell|words>  Who says what kind of question it is, when there
                          are specialists: the fastest cell (cell) or a list of keywords
                          (words; auto, the default, is the same)
  --stream-idle-seconds <s>  How long a cell, or a node, that answers piece by piece may say
                          nothing in the middle of its answer before it is taken for lost
                          (no limit by default: only the timeout of the whole answer ends
                          it). The silence before the first piece is never counted
  --niche-covers <words>  What the niche of this specialist covers, in words: a question that
                          uses two of them is of that niche, whoever classifies
  --taught-questions <file>  The questions this cell was taught its facts with: a JSON list
                          of strings, or of objects with `question`. Asked what it holds
                          for a question, the cell is put the taught question that question
                          asks again, word for word. They stay in this node. A question
                          that is one of them whole goes to this cell alone. Started with
                          `up`, a node finds them by itself on its own machine: the file
                          its cell learns from (`--learn`), or `<adapter>.taught.json`
                          beside the adapter it carries; `none` tells it none.
                          EXPERIMENTAL: the rule that finds the taught question failed
                          the cases written against it (report 23.111)
  --taught-match <words|name>  How that taught question is found: `words` (unless told),
                          every word of it that matters is in the question; `name`, its
                          names are (the words with a capital or a figure), which finds
                          it reworded and also takes for it a question that only mentions
                          the name. EXPERIMENTAL (report 23.136)
  --tissue-patience-ms <ms>  The least the tissue waits for the cells that have not answered
                          once a cell has (10000). It waits up to three times what that cell
                          took and never less than this; the answer of a cell with a clearly
                          poorer record than one still to answer does not start the wait
  --tissue-doubt <f>      Confidence under which the answer of a cell asked alone is
                          doubted, and says so (0.718; 0 turns it off)
  --tissue-doubt-asks <held|nobody>  What a doubted answer brings. `held` (the default):
                          the cells that were held are asked too, when at least two more
                          are left to settle it. `nobody`: it goes back marked as doubted
                          and nobody is asked; not yet measured (report 23.88)
  --tissue-weak-voices <count|silent>  Whether a cell checked and established more often
                          wrong than right on a kind of question is a voice when a
                          disagreement on it is settled. `count` (the default): it is.
                          `silent`: it proposes and is no voice where a cell shown able
                          has answered too; not yet measured (report 23.91)
  --tissue-fact-rivals <any|checked>  Who can take a question of a niche of facts from its
                          specialist. `any` (the default): a cell shown better, by what was
                          checked of it anywhere. `checked`: only one checked in that
                          niche; not yet measured (report 23.91)
  --tissue-compute <python>  Where two cells do not come to agree, a cell writes a program
                          and this Python runs it: what it prints picks between their answers.
                          Off unless given. The program may only compute (no files, no network,
                          no processes, five seconds); it is not a sandbox of the system
  --tissue-doubt-share <f>  What share of a cell's answers counts as doubtful: the least sure
                          of its own (0.3). With 0 only the fixed threshold counts
  --tissue-calibration <file>  A curve from a cell's confidence to its probability of being
                          wrong, fitted on checked answers: a cell asked alone also doubts an
                          answer the curve holds more likely wrong than right
  --tissue-slots <n>      Answers this cell generates for the tissue at once, always. Without
                          it: one at a time while its own model is being asked at its own
                          door or somebody is using the machine, and no limit the rest of
                          the time
  --tissue-first <one|needed>  To whom a question is put first. `needed` (the default): to
                          every cell it needs, one of each family of models. `one`: to the one
                          cell best placed for it, by its role and by what was checked of it on
                          that kind of question; the others are held and asked only if that
                          cell says nothing (or doubts, with --tissue-doubt-asks held). One generation where
                          there were several. With --tissue-spread-after, a busy tissue still
                          puts a request to the least busy cell and not to the best placed
  --tissue-relay <on|off>  A question that needs two cells at once. `on`: when the cell that
                          reads the picture a question carries, or the specialist of its
                          niche, was checked and found far poorer at the kind of work asked
                          than a cell that cannot read it, that cell is asked only for what
                          it holds, and that is handed with the question to the cells that
                          do the rest. `off` (the default): a question goes whole to the
                          cells that can take it
  --tissue-spread-after <n>  With more than n requests in hand, each new request goes to ONE
                          cell, by turn: the tissue serves what its cells serve together.
                          Without it every request is put to the cells it needs
  --tissue-share-ms <ms>  How often this cell reads from the others what they learnt of the
                          cells of the tissue (30000; 0 turns it off)
  --tissue-memory <file>  Where the tissue keeps what it learns of its cells (the checked
                          answers of each, and how sure each said it was, as of the last
                          checked answer). Without it a node that restarts knows nothing of
                          them again
  --tissue-record-deviations <f>  How many deviations under its share of right answers a
                          record shows a cell to be (1; from 0 to 3). Experimental: it is
                          there to compare ways of reading a record, and nothing was measured
                          with another figure
  --tissue-record-least <n>  Fewest checked answers that make a record (10; from 1 to 1000).
                          Experimental, as the one above
  --tissue-record-level <near|far>  Which of two cells their records show the same goes
                          first: the one of this network (near, the rule) or the one beyond
                          it (far). Experimental, as the two above
  --tissue-floor <f>      Do not ask a cell that, by what was checked of it, shows under this
                          fraction of the cell that shows most (0 = ask every cell; the default)
  --link <wifi|bluetooth|mobile|lora>  Open the door of this cell over that kind of link too
                          (--link-listen host:port; the ordinary port plus 1000 by default)
  --prefer-link <kind>    Ask the peers that listen on that link through it
  --gossip-ingest         Accept POST /v1/gossip (off by default)
  --gossip-token <t>      Ask for `Authorization: Bearer <t>` on POST /v1/gossip
  --require-signed-gossip Ask for an ed25519 signature on POST /v1/gossip (seed in
                          HECATE_GOSSIP_SEED)
  --gossip-seed-file <f>  Read the signing seed from a file (64 hex) and not the environment
  --gossip-emit           Announce this node to the peers it knows
  --gossip-interval-ms <n> How often it announces itself (5000)
  --gossip-host <ip>      The address published in the announcement (the one of --listen)
  --gossip-fanout <n>     Peers each announcement is passed on to (3 by default; 0 = all)
  --no-discovery          Do not announce the node by mDNS nor look for peers (--no-mdns)
  --discovery-window-ms <n> How long mDNS listens in each cycle (1000)
  --peer-query-fanout <n> Peers asked when an expert is missing (3; 0 = do not ask)
  --peer-failure-threshold <n>  Failures in a row before a peer is no longer called (3; 0 = never)
  --tls-cert <path>       The PEM certificate of the door. With --tls-key it turns TLS 1.2/1.3 on
  --tls-key <path>        The PEM private key (without a passphrase) of that certificate
  --tls-client-ca <path>  The CA in PEM that signs the certificates of callers. The caller has
                          to present one (mutual TLS) and is refused in the handshake otherwise
  --peer-ca <path>        The CA in PEM that signs the certificates of the PEERS. With it this
                          node reaches over https:// a peer whose door serves TLS (declared with
                          an https:// seed, or found out because it answers that it speaks TLS).
                          Without it a peer with TLS is refused, saying why; it is never trusted
                          unverified
  --tap <path>            Keep every question put to a peer in a JSONL file, exported by
                          `GET /v1/tap/export`. Off by default

  Of the single-expert path of before the tissue (`--tissue off`):
  --review                Ask another cell to review an answer with a low signal. Off by
                          default: it costs a generation at the peer and its answer is not
                          used; it is there to be measured, not to serve
  --skill-top-k <n>       Specialists with different models to recruit (1; 8 at most)
  --skill-aggregate <m>   With several specialists: `first` (the fastest, the default),
                          `longest`, `quality` (the highest score) or `vote` (the answer most of
                          them repeat). The last three wait for the slowest of the k
  --routing-policy <p>    How the peers are ordered before one is chosen: `odar` (the default,
                          by `mu - lambda*sigma`) or `thompson` (it samples from `N(mu, sigma)`)
  --cascade-conformal <a> Filter the peers by the calibrated threshold of the conformal cascade
                          (arXiv:2607.25018); `a` is the accepted error, in (0,1)
  --evaluate-quality      Score every answer and publish `quality_score` in the reply

  Of the tensor pipeline of earlier phases (one model split in layers across machines):
  --listen <host:port>    The address of the pipeline worker (127.0.0.1:17010)
  --layers <a-b[,c-d]>    The layers this node runs. With none of --layers, --data-plane,
                          --route or --transport the node is a cell of the tissue and starts
                          no pipeline worker
  --data-plane <url>      The gRPC address of the data plane
  --route <L=host:port>   Where the next layer L is (repeatable; the same L again adds an
                          alternative, tried in the order they are declared)
  --d-model <n>           The dimension of the activations (found out if left out)
  --guard-interval-ms <n> How often the guardian of the host looks (1000)
  --no-guard              Do not look at the load of the host for the pipeline worker
  --enable-telomerase     Start rounds of merging adapters every --telomerase-interval-secs
  --telomerase-interval-secs <n>  Seconds between rounds (60)
  --telomerase-endpoint <url>     This node's own telomerase, if it has one
  --telomerase-merge-node <id>    The node that merges (by default the first that answers)
  --frame-codec <c>       The frame codec of the client of the workers: `json` (default) or
                          `compact`
  --kv-cache-type <t>     The type of KV cache the engine was started with: auto (default),
                          f16, q8_0 or q4_0. It is NOT passed to the engine: it is declared so
                          that the control plane knows how much context fits in the same
                          memory (docs/architecture/backend-flags.md)
  --transport <t>         The transport of the data plane: tcp (default) | quic | udp
  --udp-mtu <m>           The MTU of UDP: red (1200) | lora (255) | bytes
  --udp-ack-ms <n>        How long a UDP datagram waits for its acknowledgement (200)
  --quic-cert <f>         PEM with the chain of the QUIC server (required with quic)
  --quic-key <f>          PEM with the private key of the QUIC server (required with quic)
  --quic-server-name <n>  The name checked against the peer's certificate (localhost)
  --replicated-read-fanout <n>  Remote replicas asked at once on the single-expert path (2; 1
                          turns it off)
  --discovery-wait-ms <n>  How long to wait for an announcement to bring the missing expert
                           before answering 404 (200; 0 turns it off)
  --skill <model=skill>   The skill a model covers (repeatable). Undeclared, the expert is
                          general

OPTIONS OF `orchestrate`:
  --topology <file>       JSON with nodes, layers and gRPC endpoints
  --serve                 Also expose the nodes until Ctrl-C (by default it only prints)

OPTIONS OF `plan`:
  --topology <file>       JSON with the topology

OPTIONS OF `swarm`:
  --topology <file>       JSON with node profiles, layers and the pipelines wanted
  --newcomers <a,b>       Nodes of `newcomers` whose decision is printed

OPTIONS OF `swarm-sim`:
  --topology <file>       JSON with node profiles and nodes that arrive
  --kill <a,b>            Nodes that fall during the simulation
  --pipelines <n>         Pipelines wanted (by default, the topology's)

OPTIONS OF `swarm-live`:
  --topology <file>       JSON with `data_plane` per node and `merge_node`
  --kill <a,b>            Nodes marked as fallen
  --pipelines <n>         Pipelines wanted
  --merge                 Run one round of telomerase against the nodes

OPTIONS OF `fine`:
  --topology <file>         JSON with node profiles and the layers of the model
  --granularity <g>         layer | attention | attention_and_ffn (by default, the best)
  --hop-ms <ms>             Cost of a network hop between stages (0.4)
  --rate <rps>              Requests a second for the stability test (4)

OPTIONS OF `moe`:
  --topology <file>         JSON with node profiles
  --profile <name>          olmoe | mixtral (olmoe by default)
  --overlap <n>             Nodes that host each expert (1)

OPTIONS OF `profile`:
  --node-id <id>            The name of the node (`local` by default)
  --models-dir <dir>        Say what each model there would do on this machine
  --npu-tops <n>            Declared TOPS of the neural processor (they cannot be measured)
  --fast                    Leave out the disk and network benchmarks
  --out <file>              Also save the profile as JSON

OPTIONS OF `zoo`:
  --catalog <file>          JSON catalogue (the reference one by default)
  --task <name>             The task to serve (`chat` by default)
  --objective <obj>         balanced | latency | accuracy | energy
  --profile <file>          A measured profile; left out, the local node is profiled
  --latency-budget <ms>     Hard latency budget
  --min-accuracy <f>        Least accuracy asked for
  --emit                    Print the catalogue as JSON and end

OPTIONS OF `guard`:
  --cpu <0..1>              Simulated load of the system's processor (0.75)
  --mem <0..1>              Simulated use of the system's memory (0.50)
  --process-cpu <0..1>      Processor taken by this process (0)
  --process-ram <0..1>      Memory of this process as a fraction of the total (0)
  --task <name>             The task served (`chat` by default)
  --catalog <file>          JSON catalogue (the reference one by default)
  --vram-gb <n>             Video memory of the simulated node (8)
  --ramp                    Walk a ramp of load and show each decision

OPTIONS OF `bench`:
  --nodes <n>             Nodes of the cluster (3)
  --layers <n>            Layers of the model (12)
  --tokens <n>            Tokens a request (8)
  --d-model <n>           Dimension of the activations (24)
  --requests <n>          Requests per configuration (200)
  --concurrency <n[,m]>   Levels of concurrency to measure (1,8,32)
  --mock                  Use the data plane simulated in Rust (it isolates the control)
  --compute-latency-ms <n>
                          Latency injected per fragment in the mock (0). Without it the mock
                          answers in microseconds and the benchmark measures TCP, not the
                          hot path
  --data-plane <url>      A real gRPC endpoint (when --mock is not used)
  --json                  Print the result as JSON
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

/// Lee la cadena de certificados de un fichero PEM.
///
/// El error nombra la ruta: un `--quic-cert` mal escrito y un PEM corrupto producen mensajes
/// distintos, y confundirlos manda a buscar el problema donde no está.
fn leer_certificados(
    ruta: &str,
) -> Result<Vec<mesh_worker_net::quic::CertificateDer<'static>>, Box<dyn std::error::Error>> {
    let bytes = std::fs::read(ruta).map_err(|error| format!("--quic-cert {ruta}: {error}"))?;
    mesh_worker_net::quic::certificados_desde_pem(&bytes)
        .map_err(|error| format!("--quic-cert {ruta}: {error}").into())
}

/// Lee la clave privada de un fichero PEM.
fn leer_clave(
    ruta: &str,
) -> Result<mesh_worker_net::quic::PrivateKeyDer<'static>, Box<dyn std::error::Error>> {
    let bytes = std::fs::read(ruta).map_err(|error| format!("--quic-key {ruta}: {error}"))?;
    mesh_worker_net::quic::clave_desde_pem(&bytes)
        .map_err(|error| format!("--quic-key {ruta}: {error}").into())
}

/// The token of the tissue: `--token`, or `HECATE_TOKEN` in the environment.
///
/// The environment is read so that the secret does not have to appear in a process listing.
fn tissue_token(args: &[String]) -> Option<String> {
    value(args, "--token")
        .map(str::to_owned)
        .or_else(|| std::env::var("HECATE_TOKEN").ok())
        .filter(|token| !token.trim().is_empty())
}

fn flag(args: &[String], name: &str) -> bool {
    args.iter().any(|arg| arg == name)
}

/// Traduce el nombre de un motor a [`BackendKind`].
///
/// Acepta los alias con y sin guion bajo porque el nombre del enum en Rust
/// (`llama_cpp`) y el del crate (`mesh-worker-net`) no coinciden con cómo se escribe en una
/// consola, y fallar por eso sería una trampa de usabilidad sin beneficio.
fn parse_backend(raw: &str) -> Result<BackendKind, String> {
    match raw.trim().to_lowercase().as_str() {
        "llama_cpp" | "llama-cpp" | "llamacpp" => Ok(BackendKind::LlamaCpp),
        "vllm" => Ok(BackendKind::Vllm),
        "mlc" | "mlc_llm" | "mlc-llm" => Ok(BackendKind::Mlc),
        "remote" | "openai" | "api" => Ok(BackendKind::Remote),
        "py_torch" | "py-torch" | "pytorch" => Ok(BackendKind::PyTorch),
        "mock" => Ok(BackendKind::Mock),
        other => Err(format!(
            "--backend desconocido: {other} (usa llama_cpp, vllm, mlc, py_torch o mock)"
        )),
    }
}

/// Builds the engine of a **remote cell**: a model served by an HTTPS API, as a cell of the
/// tissue.
///
/// ```text
/// hecate-node serve … --backend remote \
///     --backend-endpoint https://api.example.com/v1 \
///     --backend-model some-model --backend-key-env EXAMPLE_API_KEY
/// ```
///
/// * `--backend-endpoint` is required. A base that ends in `/v1` gets the chat path appended.
/// * `--backend-model` is the name the service knows the model by; without it, `--model`.
/// * `--backend-key-env` is the **name** of the environment variable that holds the key. The key
///   is never an argument: an argument is in the process list and in the shell history. If the
///   variable is not set the cell starts and answers every request with that reason, and sends
///   nothing.
///
/// A remote cell is a cell like any other —it has a role, it proposes, it can be the reserve
/// that is called when the local cells cannot settle an answer— and the tissue works without it.
fn remote_cell(
    args: &[String],
    model: &str,
) -> Result<mesh_worker_net::backend::openai::OpenAiCompatible, Box<dyn std::error::Error>> {
    use mesh_worker_net::backend::openai::{CHAT_PATH, Credencial, OpenAiCompatible};

    let endpoint = value(args, "--backend-endpoint").ok_or(
        "a remote cell needs --backend-endpoint https://… (the chat endpoint of the service, or \
         its base ending in /v1)",
    )?;
    let endpoint = endpoint.trim_end_matches('/');
    let url = if endpoint.ends_with("/v1") {
        format!("{endpoint}/chat/completions")
    } else {
        endpoint.to_owned()
    };
    let served = value(args, "--backend-model").unwrap_or(model);
    let key =
        value(args, "--backend-key-env").map_or(Credencial::NoRequerida, Credencial::del_entorno);
    info!(
        endpoint = %url,
        model = served,
        key = key.etiqueta(),
        "remote cell: the engine is an HTTPS API"
    );
    Ok(OpenAiCompatible::new(
        BackendKind::Remote,
        &url,
        CHAT_PATH,
        true,
        served,
        Duration::from_secs(120),
    )?
    .con_credencial(key))
}

/// Endpoint por defecto de cada motor.
///
/// Son los puertos que usan las instalaciones estándar. `Mock` no habla por red, así que su
/// valor sólo tiene que ser un URI válido.
const fn default_backend_endpoint(kind: BackendKind) -> &'static str {
    match kind {
        BackendKind::LlamaCpp => "http://127.0.0.1:8080",
        BackendKind::Vllm | BackendKind::Mlc => "http://127.0.0.1:8000",
        // The sidecar's default port, with the type of model as the path: a concept model is
        // the only handler that takes plain text, which is all a text node can hand it.
        BackendKind::PyTorch => "http://127.0.0.1:8791/LCM",
        // A remote cell has no default: the operator names the service. This value only has to
        // parse, and `serve` refuses to start a remote cell without `--backend-endpoint`.
        BackendKind::Remote => "https://remote.invalid/v1/chat/completions",
        BackendKind::Mock => "http://mock.invalid",
    }
}

/// Par de ingress declarado a mano en la línea de órdenes.
#[derive(Debug)]
struct IngressSeed {
    /// Identificador del par.
    node_id: String,
    /// Host del ingress del par.
    host: String,
    /// Puerto HTTP del ingress del par.
    port: u16,
    /// Whether the seed said `https://`: the peer's ingress serves TLS.
    tls: bool,
    /// Modelo que el par sirve. `None` significa «no se sabe», no «el mío».
    model: Option<String>,
    /// Skill que el operador declara para **este par**. Ver
    /// [`ingress::IngressConfig::peer_skills`]: gana a la del modelo.
    skill: Option<String>,
    /// The role the operator declares for this peer in the tissue. The peer's own announcement
    /// replaces it.
    role: Option<mesh_router::tissue::CellRole>,
    /// What the operator declares this peer reads besides text. The peer's own announcement
    /// replaces it.
    modalities: Option<Vec<String>>,
    /// Latencia declarada del par, en milisegundos. `None` = no se declara nada y el router
    /// aplica [`ingress::UNKNOWN_PEER_LATENCY_MS`], que es lo mismo que hacía antes.
    ///
    /// Es **declarada, no medida**: sirve para montar una flota con latencias distintas a mano y
    /// para que el router tenga por dónde ordenar, no para afirmar cuánto tarda nadie.
    declared_latency_ms: Option<f64>,
}

/// Agregación por omisión cuando contestan varios especialistas.
///
/// **`first`, no `quality`, y es deliberado.** La medición de la `v3.3.0`
/// (`docs/benchmarks/k-comparison.md`) y su repetición con juez de referencia
/// (`docs/benchmarks/k-comparison-reference.md`) dejan dos razones:
///
/// 1. `first` no espera al más lento de los `k`: devuelve en cuanto el primero contesta. Los
///    otros tres agregadores esperan a todos, así que su latencia es la del más lento.
/// 2. El `quality_score` que ordena `quality` sale de un juez de similitud léxica, no de una
///    medida de corrección. Elegir por omisión con esa puntuación convertiría un instrumento en
///    una política sin que nadie lo haya pedido.
///
/// Quien quiera calidad la pide explícitamente: `--skill-aggregate quality`. Lo que **no** es
/// el valor por omisión es `vote`: la fila 24 de `docs/audit/divergences.md` mide que empeora
/// el resultado cuando dos especialistas comparten relleno (0,0476 frente a 0,2522).
fn default_skill_aggregate() -> ingress::SkillAggregation {
    ingress::SkillAggregation::First
}

/// Lee los pares de ingress declarados a mano:
/// `--ingress-seed id=url[,modelo][,skill:valor][,latencia:ms]`.
///
/// mDNS es multicast y en algunas redes (o en un contenedor sin bridge) no funciona. La
/// semilla es la vía explícita para ese caso: el operador declara el par y el nodo no tiene
/// que adivinar nada.
///
/// **El modelo es opcional y no se rellena por defecto.** Rellenarlo con el modelo del nodo
/// local sería inventar un dato: dos nodos pueden servir modelos distintos, y enrutar una
/// petición a un par por un modelo que no sirve produce un 404 en el mejor caso. Una semilla
/// sin modelo se registra como par (sirve para latidos y para el modo) pero **no** es destino
/// de reenvío, y el motivo queda en el log.
///
/// Desde la `v3.4.0` la semilla admite dos campos más, y son la respuesta a la fila 28 de
/// `docs/audit/divergences.md`:
///
/// * `skill:valor` declara la especialidad de **ese par**, no de su modelo. Hasta la `v3.3.0`
///   sólo existía `--skill modelo=skill`, y con él dos pares que sirvieran el mismo modelo no
///   podían tener especialidades distintas.
/// * `latencia:ms` declara su latencia en milisegundos. Antes, un par declarado a mano entraba
///   sin `latency_ms` y el router le aplicaba `UNKNOWN_PEER_LATENCY_MS` a todos, así que una
///   flota heterogénea no se podía montar desde la línea de órdenes.
///
/// **Un campo con `clave:valor` que no sea una de las dos claves conocidas es un error**, no un
/// modelo: aceptarlo como modelo convertiría una errata (`skill=math`, con `=` en vez de `:`)
/// en un par que no enruta nunca, y el síntoma aparecería lejos de la causa.
fn parse_seeds(args: &[String]) -> Result<Vec<IngressSeed>, String> {
    let mut seeds = Vec::new();
    let mut index = 0;
    while index < args.len() {
        if args[index] != "--ingress-seed" {
            index += 1;
            continue;
        }
        let raw = args.get(index + 1).ok_or_else(|| {
            "--ingress-seed necesita id=url[,modelo][,skill:valor][,latencia:ms]".to_owned()
        })?;
        // A seed can be an address and nothing else: the cell is asked who it is
        // (`IngressState::meet`). Until it answers it is known by a name no cell can have.
        let anonymous = raw.starts_with("http://") || raw.starts_with("https://");
        let (node_id, rest) = if anonymous {
            ("", raw.as_str())
        } else {
            raw.split_once('=')
                .ok_or_else(|| format!("--ingress-seed is not valid: {raw} ('=' is missing)"))?
        };
        if node_id.trim().is_empty() && !anonymous {
            return Err(format!("--ingress-seed sin identificador: {raw}"));
        }
        let mut url: Option<&str> = None;
        let mut model: Option<String> = None;
        let mut skill: Option<String> = None;
        let mut role: Option<mesh_router::tissue::CellRole> = None;
        let mut modalities: Option<Vec<String>> = None;
        let mut declared_latency_ms: Option<f64> = None;
        for (posicion, bruto) in rest.split(',').enumerate() {
            let campo = bruto.trim();
            if posicion == 0 {
                if campo.is_empty() {
                    return Err(format!("--ingress-seed sin URL: {raw}"));
                }
                url = Some(campo);
                continue;
            }
            if campo.is_empty() {
                return Err(format!("--ingress-seed con campo vacío: {raw}"));
            }
            let Some((clave, valor)) = campo.split_once(':') else {
                if model.is_some() {
                    return Err(format!("--ingress-seed declara dos modelos: {raw}"));
                }
                model = Some(campo.to_owned());
                continue;
            };
            let (clave, valor) = (clave.trim().to_lowercase(), valor.trim());
            match clave.as_str() {
                "skill" | "habilidad" => {
                    if valor.is_empty() {
                        return Err(format!("--ingress-seed con skill vacía: {raw}"));
                    }
                    skill = Some(valor.to_owned());
                }
                // `role:specialist:code` splits at the first colon only, so the niche survives.
                "role" | "rol" => {
                    role = Some(
                        mesh_router::tissue::CellRole::parse(valor)
                            .map_err(|reason| format!("--ingress-seed {raw}: {reason}"))?,
                    );
                }
                // The fields of a seed are separated by commas, so several kinds are joined
                // with `+`: `modality:vision+audio`.
                "modality" | "modalidad" => {
                    modalities = Some(
                        mesh_router::tissue::parse_modalities(&valor.replace('+', ","))
                            .map_err(|reason| format!("--ingress-seed {raw}: {reason}"))?,
                    );
                }
                "latencia" | "latency" => {
                    let ms: f64 = valor.parse().map_err(|_| {
                        format!(
                            "--ingress-seed con latencia inválida {valor:?}: se espera un número \
                             de milisegundos"
                        )
                    })?;
                    if !ms.is_finite() || ms < 0.0 {
                        return Err(format!(
                            "--ingress-seed con latencia fuera de rango: {valor:?}"
                        ));
                    }
                    declared_latency_ms = Some(ms);
                }
                otra => {
                    return Err(format!(
                        "--ingress-seed con campo desconocido {otra:?} en {raw}: se admiten \
                         `skill:valor`, `role:valor`, `modality:valor` y `latencia:ms`"
                    ));
                }
            }
        }
        let url = url.ok_or_else(|| format!("--ingress-seed sin URL: {raw}"))?;
        // `http://` or `https://`: the scheme of a peer comes from its seed (D3). It used to
        // be refused here because the client could not speak TLS; now it can.
        let endpoint = par::Endpoint::parse(url)
            .map_err(|error| format!("--ingress-seed con URL inválida {url}: {error}"))?;
        seeds.push(IngressSeed {
            node_id: if anonymous {
                format!("unmet@{}:{}", endpoint.host(), endpoint.port())
            } else {
                node_id.trim().to_owned()
            },
            host: endpoint.host().to_owned(),
            port: endpoint.port(),
            tls: endpoint.tls(),
            model,
            skill,
            role,
            modalities,
            declared_latency_ms,
        });
        index += 2;
    }
    Ok(seeds)
}

/// Lee las skills declaradas por modelo: `--skill ncm-code=code`.
///
/// Sin declaración, un experto es de propósito general y atiende cualquier consulta. Declarar
/// una skill lo **restringe** a las consultas clasificadas con esa etiqueta, que es lo que
/// permite que una consulta de código no se quede en un nodo de chat.
///
/// Desde la `v3.4.0` esta declaración **por modelo** convive con la declaración **por par** que
/// admite `--ingress-seed …,skill:valor`, y la del par gana porque es más específica. Esta no se
/// retira: sigue siendo la forma barata de etiquetar un modelo entero, y es la única que el
/// gossip puede transportar (`GossipPayload::with_skill` viaja por modelo, no por nodo).
fn parse_skills(args: &[String]) -> Result<BTreeMap<String, mesh_router::SkillTag>, String> {
    let mut skills = BTreeMap::new();
    let mut index = 0;
    while index < args.len() {
        if args[index] != "--skill" {
            index += 1;
            continue;
        }
        let raw = args
            .get(index + 1)
            .ok_or_else(|| "--skill necesita modelo=skill".to_owned())?;
        let (model, skill) = raw
            .split_once('=')
            .ok_or_else(|| format!("--skill is not valid: {raw} ('=' is missing)"))?;
        let (model, skill) = (model.trim(), skill.trim());
        if model.is_empty() || skill.is_empty() {
            return Err(format!("--skill con campo vacío: {raw}"));
        }
        skills.insert(model.to_owned(), mesh_router::SkillTag::new(skill));
        index += 2;
    }
    Ok(skills)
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
        return Err("no range of layers was given".to_owned());
    }
    Ok(ranges)
}

fn parse_route(args: &[String]) -> Result<mesh_worker_net::RoutingTable, String> {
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
            // Se **acumula** en vez de sustituir: repetir la misma capa es cómo se declara una
            // alternativa (ADR 0022, opción B2). El orden de la línea de órdenes es el orden de
            // intento, y por eso la primera que se escribe es la que se prueba primero.
            let destinos = routing.entry(layer).or_insert_with(Vec::new);
            if !destinos.contains(&address) {
                destinos.push(address);
            }
            index += 2;
            continue;
        }
        index += 1;
    }
    Ok(routing)
}

async fn serve(args: &[String]) -> CliResult {
    let node_id = value(args, "--node-id")
        .ok_or("--node-id is missing")?
        .to_owned();
    let listen: SocketAddr = value(args, "--listen")
        .unwrap_or("127.0.0.1:17010")
        .parse()
        .map_err(|error| format!("--listen inválido: {error}"))?;
    // The layers are those of the tensor pipeline of earlier phases. A cell of the tissue
    // does not run it, and is not asked to declare them (the vision's point 3: the tissue is
    // not a model split across machines).
    let layers = parse_layers(value(args, "--layers").unwrap_or("0-11"))?;
    let routing = parse_route(args)?;
    let data_plane = match value(args, "--data-plane") {
        Some(endpoint) => Some(DataPlane::new(endpoint, Duration::from_secs(5))?),
        None => None,
    };
    let d_model = match value(args, "--d-model") {
        Some(raw) => Some(raw.parse().map_err(|_| "--d-model inválido")?),
        None => None,
    };
    // El controlador de modo nace en `Standalone`: subir a `Cluster` exige una decisión
    // explícita (ver `HecateModeController::enter_cluster`), de modo que el arranque no
    // depende de quién haya respondido antes en la red.
    let mode_controller = HecateModeController::new(ModeConfig {
        role: ClusterRole::Stage,
        min_cluster_peers: mesh_orchestrator::MIN_CLUSTER_PEERS,
    });
    let admission: Arc<dyn mesh_worker_net::ForwardAdmission> =
        Arc::new(ModeAdmission::new(mode_controller.clone()));
    let model = value(args, "--model").unwrap_or("ncm").to_owned();
    let (listener, connector) = transport_of(args, listen)?;
    let config = WorkerConfig {
        node_id: node_id.clone(),
        listen,
        layers,
        routing,
        data_plane,
        model: model.clone(),
        d_model,
        request_timeout: Duration::from_secs(5),
        max_concurrent: 4,
        // El token se toma del entorno antes que de la línea de órdenes: los argumentos
        // quedan en el historial del shell y en la lista de procesos, que en Windows es
        // legible por cualquier usuario local.
        token: std::env::var("HECATE_TOKEN")
            .ok()
            .or_else(|| value(args, "--token").map(ToOwned::to_owned)),
        admission: Some(admission),
        listener,
        connector,
        // El códec viaja al **pool de reenvío**, no al listener: la entrada detecta el códec de
        // cada trama y contesta en el mismo, pero un reenvío hacia el siguiente salto necesita
        // que alguien elija. Antes de esto `--frame-codec` sólo afectaba al cliente de `bench`,
        // así que el flag existía y el enjambre seguía hablando JSON.
        codec: parse_frame_codec(args)?,
        kv_cache_type: parse_kv_cache_type(args)?,
    };
    // The worker is the tensor pipeline of earlier phases: one model split in layers across
    // machines. A cell of the tissue does not run it (the vision's point 3: the tissue is not
    // a model physically split across machines), and every cell used to start one, on a port
    // of its own, for nothing. It starts when the node is told something of a pipeline.
    let pipeline = ["--layers", "--data-plane", "--route", "--transport"]
        .iter()
        .any(|told| value(args, told).is_some());
    let worker = if pipeline {
        Some(Worker::bind(config).await?)
    } else {
        drop(config);
        None
    };
    // Without a worker the address is the one declared: it is still what names this cell among
    // the cells of one machine.
    let address = match worker.as_ref() {
        Some(worker) => worker.local_addr()?,
        None => listen,
    };
    // El guardián del host se engancha **aquí**, en el camino de producción, no en el
    // subcomando `guard` que simula la carga. Hasta la corrección de R1 (audit del
    // 2026-10-23) la política del ADR 0002 se evaluaba sólo en ese subcomando: un nodo al
    // 100 % de CPU seguía aceptando trabajo porque nadie consultaba la decisión.
    let gate = worker.as_ref().map_or_else(
        || Arc::new(mesh_worker_net::ServiceGate::new()),
        mesh_worker_net::Worker::gate,
    );
    // El ingress se enlaza **antes** del descubrimiento: el anuncio tiene que llevar su
    // puerto efectivo, y con `:0` ese puerto sólo se conoce después de reservar el socket.
    let ingress_addr: Option<SocketAddr> = match value(args, "--ingress") {
        Some(raw) => Some(
            raw.parse()
                .map_err(|error| format!("--ingress inválido: {error}"))?,
        ),
        None => None,
    };
    let ingress_listener = match ingress_addr {
        // Which door could not be opened is said: "address already in use" alone left the
        // operator of a machine with several cells to find out which of them it was.
        Some(address) => Some(
            tokio::net::TcpListener::bind(address)
                .await
                .map_err(|error| format!("the door {address} could not be opened: {error}"))?,
        ),
        None => None,
    };
    // Los contadores se crean **antes** del ingress para que la tarea de telomerasa, que arranca
    // después, reciba los mismos átomos que publica `/health`. Declarados dentro del bloque del
    // ingress, el informe y el contador serían dos verdades distintas.
    let telomerase_counters = ingress::TelomeraseCounters::default();
    let ingress_port = match ingress_listener.as_ref() {
        Some(listener) => Some(listener.local_addr()?.port()),
        None => None,
    };
    // Un registro compartido entre el descubrimiento (que lo rellena) y el ingress (que lo
    // lee para construir el registro de expertos). `NodeRegistry` es `Clone` con un `Arc`
    // dentro, así que las dos vistas son la misma.
    let peer_ttl = peer_ttl(args)?;
    let node_registry = NodeRegistry::new(peer_ttl);
    // The role of this cell in the tissue. Parsed here, before anything is bound, so that a
    // typo in `--role` stops the node at start and not at the first request.
    let cell_role = match value(args, "--role") {
        Some(raw) => mesh_router::tissue::CellRole::parse(raw)?,
        None => mesh_router::tissue::CellRole::default(),
    };
    // What this cell reads besides text. Declared, like its role: the node does not look inside
    // its engine, and a cell that claims to read images and does not is found out by its answers.
    let mut cell_modalities = match value(args, "--modality") {
        Some(raw) => mesh_router::tissue::parse_modalities(raw)?,
        None => Vec::new(),
    };
    // A cell behind the handlers sidecar says what it reads and what it answers by the type of
    // its model: that is in its endpoint, and an operator who forgot `--modality` would have a
    // segmentation cell nobody is ever sent a picture for.
    for kind in kinds_of_a_handler_cell(value(args, "--backend"), value(args, "--backend-endpoint"))
    {
        if !cell_modalities.iter().any(|own| own == kind) {
            cell_modalities.push((*kind).to_owned());
        }
    }
    // A cell whose model is a service somewhere else says so (the vision's points 7 and 9: it
    // counts as a cell, and the tissue is not a cloud service): between it and a cell of this
    // network that was checked and found as good, the one of this network is asked first.
    // It is said by itself and not among what the cell reads: it is not a kind of input.
    let cell_beyond = matches!(value(args, "--backend"), Some("remote" | "openai" | "api"))
        || cell_modalities
            .iter()
            .any(|own| own == mesh_router::tissue::BEYOND);
    cell_modalities.retain(|own| own != mesh_router::tissue::BEYOND);
    cell_modalities.sort();
    // Skills declaradas **por par**. Se recogen aquí y viajan al `IngressConfig`, porque el mapa
    // de skills del ingress está indexado por modelo y dos pares con el mismo modelo necesitan
    // etiquetas distintas (fila 28 de `docs/audit/divergences.md`).
    let DeclaredSeeds {
        to_meet: seeds_to_meet,
        skills: peer_skills,
        roles: peer_roles,
        modalities: peer_modalities,
    } = declare_the_seeds(args, &node_registry)?;
    // El descubrimiento se arranca **después** de `bind`: necesita el puerto efectivo, que
    // con `--listen 127.0.0.1:0` sólo se conoce tras reservar el socket.
    // `--no-mdns` es alias de `--no-discovery`: dos nombres para la misma cosa porque
    // «descubrimiento» describe lo que hace el módulo y «mDNS» describe el protocolo, y quien
    // depura en una LAN suele pensar en el segundo.
    let discovery_enabled = !flag(args, "--no-discovery") && !flag(args, "--no-mdns");
    let discovery_window = Duration::from_millis(
        value(args, "--discovery-window-ms")
            .map(|raw| raw.parse().map_err(|_| "--discovery-window-ms inválido"))
            .transpose()?
            .unwrap_or(1_000),
    );
    let stop_discovery = Arc::new(AtomicBool::new(false));
    // El canal de reenvío se crea antes del ingress: el ingress es quien encola los anuncios
    // recibidos y el emisor quien los reenvía. Si el emisor no está activo no hay receptor, y en
    // ese caso el ingress no debe encolar nada — una cola sin lector crece sin fin.
    let gossip_emit_enabled = flag(args, "--gossip-emit") && ingress_port.is_some();
    // La semilla de firma se resuelve **una vez** y se usa en los dos lados: el ingress para
    // verificar y el emisor para firmar. Si se leyera dos veces, un cambio de entorno entre
    // lecturas dejaría al nodo firmando con una clave y comprobando con otra.
    let (gossip_signer, gossip_seed_error) = match value(args, "--gossip-seed-file") {
        // La semilla por fichero existe porque en la línea de órdenes quedaría en el historial
        // del shell y en la lista de procesos, que es el mismo motivo por el que `--token`
        // prefiere el entorno. El fichero permite además probar la firma sin tocar el entorno del
        // proceso, que es global y haría que los tests se pisaran entre sí al correr en paralelo.
        Some(path) => {
            let raw = std::fs::read_to_string(path)
                .map_err(|error| format!("--gossip-seed-file {path}: {error}"))?;
            match mesh_discovery::NodeSigner::from_seed_hex(raw.trim()) {
                Ok(signer) => (Some(signer), None),
                Err(error) => (None, Some(error)),
            }
        }
        None => mesh_discovery::NodeSigner::from_env(),
    };
    if let Some(error) = gossip_seed_error {
        // Una semilla mal puesta es un error de operación: se aborta en lugar de arrancar sin
        // firma creyendo que se tiene. Se distingue de «no configurada», que degrada sin ruido.
        return Err(format!("{}: {error}", mesh_discovery::SEED_ENV).into());
    }
    let gossip_signer = gossip_signer.map(Arc::new);
    if flag(args, "--require-signed-gossip") && gossip_signer.is_none() {
        warn!(
            node = %node_id,
            "--require-signed-gossip sin {}: este nodo rechazará los anuncios sin firma \
             pero tampoco firmará los suyos",
            mesh_discovery::SEED_ENV
        );
    }
    let (gossip_relay_tx, gossip_relay_rx) = tokio::sync::mpsc::unbounded_channel();
    let discovery_task = if discovery_enabled {
        Some(spawn_discovery(DiscoveryConfig {
            node_id: node_id.clone(),
            model: model.clone(),
            worker_port: address.port(),
            ingress_port,
            announce: reachable_from_the_network(ingress_addr),
            // The two flags go together or not at all, so both present means the ingress serves TLS.
            ingress_tls: value(args, "--tls-cert").is_some() && value(args, "--tls-key").is_some(),
            window: discovery_window,
            registry: node_registry.clone(),
            controller: mode_controller.clone(),
            stop: Arc::clone(&stop_discovery),
        })?)
    } else {
        warn!(node = %node_id, "mDNS discovery is off (--no-discovery)");
        None
    };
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
            "discovery": discovery_enabled,
            "discovery_window_ms": discovery_window.as_millis(),
            "ingress": ingress_addr.map(|address| address.to_string()),
            "ingress_port": ingress_port,
            "mode": format!("{:?}", mode_controller.current()),
        })
    );
    // El guardián del host publica la salud en el estado del ingress, y el ingress puede no existir
    // (`--ingress` es opcional). Se declara fuera del `match` para que el guardián la vea; con
    // `None` simplemente no hay `/health` donde publicarla.
    let estado_para_salud;
    let ingress_task = match ingress_listener {
        None => {
            estado_para_salud = None;
            None
        }
        Some(listener) => {
            // Un ingress sin motor no puede atender nada y, si arrancara, el router no
            // tendría experto local que elegir: se falla al arrancar en lugar de aceptar
            // peticiones que siempre darían 404. `--mock-backend` es explícito a propósito:
            // un mock por defecto haría creer que hay un modelo detrás.
            let kind = if flag(args, "--mock-backend") {
                BackendKind::Mock
            } else {
                parse_backend(value(args, "--backend").ok_or(
                    "el ingress necesita un motor: usa --backend <kind> o --mock-backend",
                )?)?
            };
            let endpoint =
                value(args, "--backend-endpoint").unwrap_or_else(|| default_backend_endpoint(kind));
            let backend: Arc<dyn InferenceBackend> = if kind == BackendKind::Remote {
                Arc::new(remote_cell(args, &model)?)
            } else {
                Arc::from(from_kind(kind, endpoint, Duration::from_secs(120))?)
            };
            if kind == BackendKind::Mock {
                warn!(
                    node = %node_id,
                    "the door has a mock engine: it answers fixed text and runs NO model"
                );
            }
            let max_tokens = value(args, "--ingress-max-tokens")
                .map(|raw| {
                    raw.parse::<u32>()
                        .map_err(|_| "--ingress-max-tokens inválido")
                })
                .transpose()?
                .unwrap_or(ingress::MAX_TOKENS_CAP);
            let mut ingress_config = IngressConfig::new(node_id.clone(), model.clone());
            ingress_config.max_tokens_cap = max_tokens;
            // El texto de sistema (R149, T20 y T21).
            //
            // Tres estados y ninguno es ambiguo:
            //
            // * sin bandera            -> la constante del contrato, que es lo que se publica;
            // * `--instruccion-sistema` -> el texto que diga el operador, palabra por palabra;
            // * `--sin-instruccion`     -> `None`, el camino anterior a la ronda 92.
            //
            // Las dos banderas juntas son un error y no una precedencia: quien las escribe a la vez
            // ha entendido mal una de las dos, y elegir por él sería publicar un contrato que
            // nadie pidió. Es el mismo criterio que `--gossip-token` con el gossip apagado.
            let instruccion = match (
                value(args, "--instruccion-sistema"),
                flag(args, "--sin-instruccion"),
            ) {
                (Some(_), true) => {
                    return Err("--instruccion-sistema y --sin-instruccion se contradicen".into());
                }
                (Some(texto), false) => Some(texto.to_owned()),
                (None, true) => None,
                (None, false) => Some(ingress::INSTRUCCION_SISTEMA.to_owned()),
            };
            if instruccion.as_deref().is_some_and(str::is_empty) {
                return Err("--instruccion-sistema no admite un texto vacío".into());
            }
            ingress_config.instruccion_sistema = instruccion;
            ingress_config.skills = parse_skills(args)?;
            // Las skills por par vienen de `--ingress-seed …,skill:valor` y ganan a las del
            // modelo en `build_registry`. Sin esto, dos pares del mismo modelo compartirían
            // etiqueta y no habría forma de declarar una flota especializada.
            ingress_config.peer_skills = peer_skills;
            // The tissue: what this cell is, what its peers were declared to be, and how a
            // request that names no model is answered.
            ingress_config.review = flag(args, "--review");
            if let Some(raw) = value(args, "--read-timeout-ms") {
                let ms: u64 =
                    raw.parse().ok().filter(|ms| *ms > 0).ok_or_else(|| {
                        format!("--read-timeout-ms has to be positive, not {raw:?}")
                    })?;
                ingress_config.read_timeout = Duration::from_millis(ms);
            }
            if let Some(raw) = value(args, "--stream-idle-seconds") {
                let seconds: u64 =
                    raw.parse()
                        .ok()
                        .filter(|seconds| *seconds > 0)
                        .ok_or_else(|| {
                            format!("--stream-idle-seconds has to be positive, not {raw:?}")
                        })?;
                mesh_worker_net::backend::http::set_stream_idle(Some(Duration::from_secs(seconds)));
            }
            ingress_config.role = cell_role.clone();
            ingress_config.niche_covers = value(args, "--niche-covers").map(str::to_owned);
            // `none`: the node is told no taught question, whatever `up` found on the machine.
            if let Some(path) = value(args, "--taught-questions").filter(|path| *path != "none") {
                ingress_config.taught_questions = taught_questions(path)?;
            }
            ingress_config.taught_by_name = match value(args, "--taught-match") {
                None | Some("words") => false,
                Some("name") => true,
                Some(other) => {
                    return Err(format!("--taught-match {other}: it is `words` or `name`").into());
                }
            };
            ingress_config.adapter_dir = value(args, "--adapter-dir").map(PathBuf::from);
            if let Some(path) = value(args, "--tissue-calibration") {
                let text = std::fs::read_to_string(path)
                    .map_err(|error| format!("--tissue-calibration {path}: {error}"))?;
                let curve: mesh_router::CalibradorIsotonico = serde_json::from_str(&text)
                    .map_err(|error| format!("--tissue-calibration {path}: {error}"))?;
                ingress_config.tissue_calibration = Some(curve);
            }
            ingress_config.peer_roles = peer_roles;
            ingress_config.modalities.clone_from(&cell_modalities);
            ingress_config.beyond = cell_beyond;
            ingress_config.peer_modalities = peer_modalities;
            tissue_flags(args, &mut ingress_config)?;
            routing_flags(args, &mut ingress_config)?;
            ingress_config.gossip_ingest = flag(args, "--gossip-ingest");
            ingress_config.gossip_token = value(args, "--gossip-token").map(str::to_owned);
            ingress_config.require_signed_gossip = flag(args, "--require-signed-gossip");
            if ingress_config.require_signed_gossip && gossip_signer.is_none() {
                // Sin semilla no se puede firmar el propio anuncio, y exigir a los demás lo que
                // uno mismo no hace deja el nodo fuera de su propio enjambre en la primera ronda.
                return Err(format!(
                    "--require-signed-gossip necesita {}=(64 hex) para poder firmar los \
                     anuncios propios",
                    mesh_discovery::SEED_ENV
                )
                .into());
            }
            if gossip_emit_enabled {
                ingress_config.gossip_relay = Some(gossip_relay_tx.clone());
            }
            ingress_config.replicated_read_fanout = value(args, "--replicated-read-fanout")
                .map(|raw| {
                    raw.parse::<usize>()
                        .map_err(|_| "--replicated-read-fanout inválido")
                })
                .transpose()?
                .unwrap_or(ingress::REPLICATED_READ_FANOUT);
            // La espera de descubrimiento se lee **aquí** y no al construir `IngressConfig`
            // porque su valor por omisión vive en `ingress.rs`: repetirlo en dos sitios sería la
            // clase de cifra duplicada que este repositorio ya tuvo que arreglar en las métricas.
            ingress_config.discovery_wait = value(args, "--discovery-wait-ms")
                .map(|raw| {
                    raw.parse::<u64>()
                        .map(Duration::from_millis)
                        .map_err(|_| "--discovery-wait-ms inválido")
                })
                .transpose()?
                .unwrap_or(ingress::DISCOVERY_WAIT_DEFAULT);
            // Descubrimiento activo: el ingress necesita saber **qué dirección publicar de sí mismo**
            // cuando le preguntan, y a cuántos pares preguntar cuando es él quien no encuentra a
            // nadie. La primera se toma de `--gossip-host` (o de la interfaz de escucha) y **no**
            // de la dirección del socket entrante: detrás de un NAT la dirección de la petición no
            // es alcanzable desde fuera, y publicarla anunciaría una puerta que no existe.
            ingress_config.advertise_host = value(args, "--gossip-host")
                .map_or_else(|| advertised_host(&address), str::to_owned);
            ingress_config.ingress_port = ingress_port.unwrap_or_default();
            ingress_config.worker_port = address.port();
            expert_flags(args, &mut ingress_config)?;
            // Tap de conocimiento: guarda cada consulta a un par en un JSONL que se puede exportar
            // por `GET /v1/tap/export` y usar para entrenar. Se abre aqui, en el arranque, porque
            // un fallo al abrir tiene que verlo el operador y no la primera peticion.
            if let Some(ruta) = value(args, "--tap") {
                if ruta.trim().is_empty() {
                    return Err("--tap necesita una ruta de fichero".into());
                }
                let tap = tap::TapLog::open(ruta)
                    .map_err(|error| format!("the tap {ruta} could not be opened: {error}"))?;
                info!(
                    node = %node_id,
                    path = %tap.path().display(),
                    "the tap is on: every question put to a peer is kept in a JSONL file"
                );
                ingress_config.tap = Some(std::sync::Arc::new(tap));
            }
            let tls_acceptor = door_tls(args, &node_id)?;
            let tls_enabled = tls_acceptor.is_some();
            ingress_config.tls_enabled = tls_enabled;
            let cliente = peer_client(args, &node_id)?;
            // The token of the tissue: asked of every caller, presented to every peer. One
            // secret shared by the cells is what keeps a host that merely reaches the port from
            // spending their compute. `--gossip-token`, when given, still governs the gossip.
            let token = tissue_token(args);
            if token.is_some() {
                info!(node = %node_id, "every route asks for the token of the tissue (--token)");
            } else {
                warn!(
                    node = %node_id,
                    "no --token: this node answers any host that can reach its ingress"
                );
            }
            ingress_config.api_token.clone_from(&token);
            // While the token is being changed: the one being left, beside the new one.
            let token_old = value(args, TOKEN_OLD_FLAG)
                .map(str::to_owned)
                .or_else(|| std::env::var("HECATE_TOKEN_OLD").ok())
                .filter(|old| {
                    !old.trim().is_empty() && Some(old.trim()) != token.as_deref().map(str::trim)
                });
            if token_old.is_some() {
                if token.is_none() {
                    return Err(
                        "--token-old is the token a tissue is leaving: it goes beside --token, \
                         the one it is moving to"
                            .into(),
                    );
                }
                warn!(
                    node = %node_id,
                    "--token-old: this node takes for the tissue whoever holds the token being \
                     left as well. When every node has been started with both, start each \
                     again with --token alone: the old token is shut out when the last one has"
                );
            }
            ingress_config.token_old.clone_from(&token_old);
            if let Some(token) = token.as_deref().filter(|token| !token.trim().is_empty()) {
                let mark = tissue_tls::mark_of(token)?;
                let leaving = token_old.as_deref().map(tissue_tls::mark_of).transpose()?;
                if let Some(leaving) = leaving.as_deref() {
                    info!(
                        node = %node_id,
                        "token {mark}, and still taking the token being left, {leaving} (both marks are in /health)"
                    );
                } else {
                    info!(node = %node_id, "token {mark} (the same mark is in /health)");
                }
                ingress_config.token_marks = Some((mark, leaving));
            }
            if ingress_config.gossip_token.is_none() {
                ingress_config.gossip_token.clone_from(&token);
            }
            // Between machines the tissue speaks its own TLS, from the token alone, unless
            // the operator brought certificates of his own or asked for the old way.
            let of_the_tissue = tissue_identity(
                args,
                token.as_deref(),
                token_old.as_deref(),
                tls_enabled,
                &node_id,
            )?;
            if let Some(identity) = of_the_tissue.as_ref() {
                tissue_tls::open_the_door_with(identity.acceptor.clone());
            }
            let cliente = cliente
                .con_token(token)
                .con_token_old(token_old)
                .con_tissue(of_the_tissue.map(|identity| identity.client));
            if !par::configurar(cliente) {
                return Err("el cliente de pares ya estaba configurado en este proceso".into());
            }
            ingress_config.telomerase_counters = Some(telomerase_counters.clone());
            say_what_is_open(&ingress_config, &node_id)?;
            let state = Arc::new(IngressState::new(
                ingress_config,
                Some(backend),
                node_registry.clone(),
                mode_controller.clone(),
                Arc::new(ModeAdmission::new(mode_controller.clone())),
            ));
            // El guardián publica la salud en el mismo estado que sirve `/health`. Se guarda aquí
            // porque el `match` de abajo lo consumiría y el guardián arranca después.
            estado_para_salud = Some(Arc::clone(&state));
            meet_the_seeds(&state, seeds_to_meet.clone(), &node_id);
            keep_learning_from_the_others(args, &state, &node_id)?;
            keep_looking_for_the_silent(&state, &node_id, peer_ttl);
            info!(
                node = %node_id,
                port = ingress_port.unwrap_or_default(),
                backend = kind.as_str(),
                tls = tls_enabled,
                "the door is open"
            );
            open_the_links(args, &state, &node_id, ingress_port).await?;
            give_way_to_the_host(args, &state)?;
            Some(tokio::spawn(ingress::serve_with_tls(
                listener,
                Arc::clone(&state),
                std::future::pending::<()>(),
                tls_acceptor,
            )))
        }
    };
    // El emisor sólo tiene sentido con un ingress abierto (es donde se recibe el anuncio) y con
    // un registro que pueda llenarse: se arranca después del ingress para conocer su puerto.
    // What this node says to the others when it stops: made with the emitter, said at the end.
    let mut farewell: Option<GossipEmitConfig> = None;
    let gossip_task = if gossip_emit_enabled {
        let advertised_host =
            value(args, "--gossip-host").map_or_else(|| advertised_host(&address), str::to_owned);
        if advertised_host == "127.0.0.1" {
            warn!(
                node = %node_id,
                "el anuncio de gossip publica 127.0.0.1: ningún par de otra máquina podrá \
                 alcanzar este nodo. Escucha en 0.0.0.0 o usa --gossip-host <ip>"
            );
        }
        let interval = Duration::from_millis(
            value(args, "--gossip-interval-ms")
                .map(|raw| raw.parse().map_err(|_| "--gossip-interval-ms inválido"))
                .transpose()?
                .unwrap_or(5_000),
        );
        let fanout = value(args, "--gossip-fanout")
            .map(|raw| raw.parse::<usize>().map_err(|_| "--gossip-fanout inválido"))
            .transpose()?
            .unwrap_or(DEFAULT_GOSSIP_FANOUT);
        let emit = GossipEmitConfig {
            node_id: node_id.clone(),
            host: advertised_host,
            worker_port: address.port(),
            ingress_port,
            models: vec![model.clone()],
            skills: parse_skills(args)?,
            role: cell_role.clone(),
            modalities: cell_modalities.clone(),
            beyond: cell_beyond,
            born: std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map_or(0, |since| u64::try_from(since.as_millis()).unwrap_or(0)),
            // The announcements carry the gossip token, or the token of the tissue when the
            // gossip has none of its own: a peer that asks for the latter on every route would
            // otherwise turn every announcement away.
            token: value(args, "--gossip-token")
                .map(str::to_owned)
                .or_else(|| tissue_token(args)),
            signer: gossip_signer.clone(),
            interval,
            fanout,
            registry: node_registry.clone(),
            relay: Some(gossip_relay_rx),
            stop: Arc::clone(&stop_discovery),
        };
        farewell = Some(emit.for_the_farewell());
        Some(spawn_gossip_emitter(emit))
    } else {
        if flag(args, "--gossip-emit") {
            warn!(node = %node_id, "--gossip-emit needs --ingress: there is no door to announce");
        }
        None
    };
    let state_for_leaving = estado_para_salud.clone();
    let guard_task = if guard_enabled {
        Some(spawn_host_guard(&node_id, gate, guard_interval, estado_para_salud).await?)
    } else {
        warn!(node = %node_id, "the guardian of the host is off (--no-guard)");
        None
    };
    // # Telomerasa automática
    //
    // El grifo que faltaba. Hasta la `v2.3.0` la única forma de disparar una ronda era
    // `swarm-live --merge`, es decir que una persona se acordara. Con `--enable-telomerase` el
    // nodo la dispara solo cada `--telomerase-interval-secs`.
    //
    // Los participantes salen del registro y no de una lista fija: son los nodos que
    // **anunciaron** tener telomerasa más el propio si `--telomerase-endpoint` lo declara. Un
    // nodo que no anunció telomerasa no participa, que es lo que su anuncio dice.
    let telomerase_task = if flag(args, "--enable-telomerase") {
        let segundos = value(args, "--telomerase-interval-secs")
            .map(|raw| {
                raw.parse::<u64>()
                    .map_err(|_| "--telomerase-interval-secs inválido")
            })
            .transpose()?
            .unwrap_or(60);
        if segundos == 0 {
            return Err(
                "--telomerase-interval-secs 0 no tiene sentido: omite --enable-telomerase".into(),
            );
        }
        let mut endpoints: BTreeMap<String, String> = BTreeMap::new();
        // El propio nodo sólo participa si declara dónde está su telomerasa: el servicio vive en
        // el plano de datos Python y este binario no lo sirve.
        if let Some(endpoint) = value(args, "--telomerase-endpoint") {
            endpoints.insert(node_id.clone(), endpoint.to_owned());
        }
        // Los pares sólo si el operador los nombra. Se evita derivarlos del registro porque el
        // anuncio de gossip dice `has_telomerase` pero **no** en qué puerto está el servicio, y
        // adivinar el puerto a partir del de ingress sería inventar una convención que nadie ha
        // acordado.
        for par in parse_telomerase_peers(args)? {
            endpoints.insert(par.0, par.1);
        }
        Some(spawn_telomerase_scheduler(
            &node_id,
            Duration::from_secs(segundos),
            telomerase_counters.clone(),
            endpoints,
            value(args, "--telomerase-merge-node").map(str::to_owned),
        ))
    } else {
        None
    };
    match worker {
        Some(worker) => {
            worker
                .serve_with_shutdown(async {
                    up::asked_to_stop().await;
                })
                .await?;
        }
        // A cell: it lives until it is stopped.
        None => {
            up::asked_to_stop().await;
        }
    }
    stop_discovery.store(true, Ordering::Relaxed);
    // The others are told before the door closes: from here on they do not ask this cell,
    // where they would have asked it three times in vain before setting it aside.
    if let Some(config) = farewell.as_ref() {
        let (sent, accepted) = say_farewell(config).await;
        info!(node = %node_id, sent, accepted, "this node said it is leaving");
        // What it had in hand when it said so is finished, for ten seconds at most: the
        // others ask it nothing new, and a question cut off here would be a question lost.
        if let Some(state) = state_for_leaving.as_ref() {
            let until = Instant::now() + Duration::from_secs(10);
            while state.has_work_in_hand() && Instant::now() < until {
                tokio::time::sleep(Duration::from_millis(100)).await;
            }
        }
    }
    if let Some(task) = ingress_task {
        task.abort();
    }
    if let Some(task) = gossip_task {
        task.abort();
    }
    if let Some(task) = discovery_task {
        let _ = task.await;
    }
    if let Some(task) = guard_task {
        task.abort();
    }
    if let Some(task) = telomerase_task {
        task.abort();
    }
    Ok(())
}

/// Parámetros del anuncio mDNS y del bucle de latidos.
///
/// Van agrupados en una estructura en lugar de como ocho argumentos sueltos: son un contrato
/// (qué anuncia el nodo) y leerlo de un tirón evita que el orden de los parámetros importe.
struct DiscoveryConfig {
    /// Identificador anunciado.
    node_id: String,
    /// Modelo que se declara servir, para que los pares puedan enrutarle peticiones.
    model: String,
    /// Puerto del worker (protocolo de tramas).
    worker_port: u16,
    /// Puerto del ingress HTTP, si está abierto.
    ingress_port: Option<u16>,
    /// Whether that ingress serves TLS, to announce the scheme with the port.
    ingress_tls: bool,
    /// Whether the node is announced, or only listens ([`reachable_from_the_network`]).
    announce: bool,
    /// Ventana de escucha de cada ciclo de descubrimiento.
    window: Duration,
    /// Registro compartido con el ingress: lo que se descubre se publica ahí.
    registry: NodeRegistry,
    /// Controlador al que se le entregan los latidos.
    controller: HecateModeController,
    /// Bandera de parada cooperativa.
    stop: Arc<AtomicBool>,
}

/// What a cell behind the handlers sidecar reads besides text and what it answers, from the
/// type its endpoint names: a segmentation model reads a picture and answers a mask, an action
/// model reads a picture and answers an action, a concept model answers a vector. Nothing for
/// any other engine, whose cell writes text.
fn kinds_of_a_handler_cell(
    backend: Option<&str>,
    endpoint: Option<&str>,
) -> &'static [&'static str] {
    use mesh_router::tissue::{ACTION, MASK, VECTOR, VISION};
    if !matches!(backend, Some("py_torch" | "py-torch" | "pytorch")) {
        return &[];
    }
    let endpoint = endpoint.unwrap_or_else(|| default_backend_endpoint(BackendKind::PyTorch));
    match endpoint.trim_end_matches('/').rsplit('/').next() {
        Some("SAM") => &[MASK, VISION],
        Some("LAM") => &[ACTION, VISION],
        Some("LCM") => &[VECTOR],
        _ => &[],
    }
}

/// Whether a peer on the network could reach the ingress of this node.
///
/// # The defect it closes
///
/// A node was announced over mDNS whatever its ingress was bound to, with the addresses of
/// every interface of the machine. With the ingress on `127.0.0.1` none of them is an address
/// the node listens on: a second cell on the same machine heard the announcement, took one of
/// those addresses and waited two seconds on it for every request. A node that cannot be
/// reached from the network is not announced on it.
fn reachable_from_the_network(ingress: Option<SocketAddr>) -> bool {
    ingress.is_none_or(|address| !address.ip().is_loopback())
}

/// Anuncia el nodo por mDNS y traduce lo observado en latidos para el controlador.
///
/// `MdnsDiscovery` es **bloqueante** (`std`, no `tokio`): `discover` hace un bucle de
/// recepción de 200 ms con fecha límite. Por eso la tarea va en `spawn_blocking` en lugar de
/// en `tokio::spawn`; bloquear un hilo del executor pararía el nodo entero.
///
/// La política de latidos es deliberadamente simple y explícita:
///
/// * Un nodo observado en la ventana se anuncia como `Healthy`.
/// * Un nodo que estaba y ya no aparece se anuncia como `Unreachable`.
/// * El propio nodo se ignora: un nodo no es su propio par.
///
/// No se inventa nada más: quién entra en clúster lo decide `transition`/`enter_cluster`,
/// no el descubrimiento. Descubrir un par **no** cambia el modo por sí solo.
///
/// El anuncio incluye el puerto del ingress ([`ingress::INGRESS_PORT_KEY`]) y el modelo
/// servido, que es lo que permite a los pares construir su registro de expertos remotos. Sin
/// esos dos datos, un par descubierto no es un destino: sólo se sabría que existe.
///
/// # Errors
///
/// Devuelve error si el identificador o el puerto no son válidos para el anuncio. La falta de
/// mDNS en el equipo **no** es un error: se avisa y el nodo sigue sirviendo en local, que es
/// lo que hace hoy un nodo aislado.
fn spawn_discovery(
    config: DiscoveryConfig,
) -> Result<tokio::task::JoinHandle<()>, Box<dyn std::error::Error>> {
    let DiscoveryConfig {
        node_id,
        model,
        worker_port,
        ingress_port,
        ingress_tls,
        announce,
        window,
        registry,
        controller,
        stop,
    } = config;
    // A node whose ingress serves TLS says so with its port, so that a peer that learns it by
    // discovery builds `https://` and not `http://` (D3).
    let mut extra = BTreeMap::new();
    if ingress_tls {
        extra.insert(ingress::INGRESS_TLS_KEY.to_owned(), 1.0);
    }
    let capacities = match ingress_port {
        Some(port) => ingress::ingress_capacities(port, &extra),
        None => BTreeMap::new(),
    };
    let mut discovery = MdnsDiscovery::new(node_id.clone(), worker_port, capacities, registry)?;
    discovery = discovery.with_local_models(vec![model]);
    let host = IpAddr::V4(Ipv4Addr::UNSPECIFIED);
    let handle = tokio::task::spawn_blocking(move || {
        let started = if announce {
            discovery.start(host)
        } else {
            info!(
                node = %node_id,
                "the ingress is bound to the loopback address: this node listens for others and \
                 is not announced, because nobody on the network could reach it"
            );
            discovery.start_listening()
        };
        if let Err(error) = started {
            warn!(node = %node_id, %error, "mDNS is not available; the node serves locally");
            return;
        }
        let mut observer = controller;
        let mut known: std::collections::BTreeSet<String> = std::collections::BTreeSet::new();
        while !stop.load(Ordering::Relaxed) {
            let Ok(nodes) = discovery.discover(window) else {
                continue;
            };
            let mut seen = std::collections::BTreeSet::new();
            for node in nodes {
                if node.node_id == node_id {
                    continue;
                }
                seen.insert(node.node_id.clone());
                observer.on_heartbeat(NodeId::from(node.node_id), PeerHealth::Healthy);
            }
            for gone in known.difference(&seen) {
                observer.on_heartbeat(NodeId::from(gone.as_str()), PeerHealth::Unreachable);
            }
            known = seen;
        }
        let _ = discovery.stop();
    });
    Ok(handle)
}

/// Códec de trama elegido en `--frame-codec`.
///
/// El valor por omisión es `json` y no `compact` por la misma razón que el transporte UDP no es el
/// de omisión: el formato compacto **no puede representar todo** (`d_model`, textos de más de 255
/// bytes, números fuera de `u16`) y en un enlace de banda ancha los bytes que ahorra no valen nada.
/// Se elige a sabiendas, para un enlace restringido.
///
/// # Sirve para los tres transportes
///
/// Hasta la `v2.2.0` esta función **rechazaba** `compact` con cualquier transporte que no fuera
/// `udp`, porque el framing de TCP y QUIC leía los 8 bytes de prefijo del formato JSON y tomaba los
/// cuatro primeros como longitud: una trama compacta se interpretaba como una longitud de decenas
/// de megabytes y el `recv` se quedaba esperando, sin error. Desde la `v2.3.0` la longitud la
/// escribe el transporte ([`mesh_worker_net::transport::FRAME_LEN_BYTES`]), así que el códec es
/// independiente del cable y la restricción sobra.
/// Interpreta `--telomerase-peer <nodo>=<endpoint>`, que puede repetirse.
///
/// Formato `nodo=endpoint`, con el endpoint como URL (`http://127.0.0.1:50251`). Se exige el
/// nombre del nodo porque la ronda de telomerasa lo usa como identificador en el informe: sin él
/// dos pares serían indistinguibles y el operador no sabría quién cedió su adaptador.
///
/// # Por qué no se derivan los pares del registro de gossip
///
/// `GossipPayload` anuncia `has_telomerase` como un booleano, **sin el puerto** del servicio. El
/// puerto de ingress no sirve: el servicio `Telomerase` vive en el plano de datos, que escucha en
/// otro. Adivinar la relación entre los dos sería inventar una convención que nadie ha acordado y
/// que rompería el día que alguien cambie un despliegue. Un flag explícito dice la verdad; una
/// convención adivinada falla en silencio.
///
/// # Errors
///
/// Devuelve error si una entrada no tiene `=` o si el nombre o el endpoint están vacíos.
fn parse_telomerase_peers(
    args: &[String],
) -> Result<Vec<(String, String)>, Box<dyn std::error::Error>> {
    let mut pares = Vec::new();
    let mut index = 0;
    while index < args.len() {
        if args[index] == "--telomerase-peer" {
            let Some(raw) = args.get(index + 1) else {
                return Err("--telomerase-peer necesita <nodo>=<endpoint>".into());
            };
            let Some((nodo, endpoint)) = raw.split_once('=') else {
                return Err(format!("--telomerase-peer sin `=`: {raw:?}").into());
            };
            if nodo.trim().is_empty() || endpoint.trim().is_empty() {
                return Err(format!("--telomerase-peer con un lado vacío: {raw:?}").into());
            }
            pares.push((nodo.trim().to_owned(), endpoint.trim().to_owned()));
            index += 2;
            continue;
        }
        index += 1;
    }
    Ok(pares)
}

fn parse_frame_codec(
    args: &[String],
) -> Result<mesh_worker_net::frame::Codec, Box<dyn std::error::Error>> {
    match value(args, "--frame-codec") {
        Some(raw) => Ok(mesh_worker_net::frame::Codec::parse(raw)?),
        None => Ok(mesh_worker_net::frame::Codec::Json),
    }
}

/// Lee `--kv-cache-type` y lo traduce al tipo declarable.
///
/// **No se pasa al motor**: el nodo no lanza `llama-server`. Lo que se declara aquí es lo que el
/// operador puso en `--cache-type-k`/`--cache-type-v` al arrancarlo, para que el plano de control
/// sepa cuánto contexto cabe en la misma VRAM. Ver `mesh_worker_net::kv_cache_type`, donde está la
/// comprobación de que `--mla` y `--fp8` no existen en este motor.
fn parse_kv_cache_type(
    args: &[String],
) -> Result<mesh_worker_net::KvCacheType, Box<dyn std::error::Error>> {
    match value(args, "--kv-cache-type") {
        // `None` y `auto` son lo mismo a propósito: no declarar nada y declarar que el motor decide
        // tienen la misma consecuencia, y separarlos obligaría al operador a escribir algo para no
        // cambiar nada.
        None | Some("auto") => Ok(mesh_worker_net::KvCacheType::Auto),
        Some("f16") => Ok(mesh_worker_net::KvCacheType::F16),
        Some("q8_0") => Ok(mesh_worker_net::KvCacheType::Q8_0),
        Some("q4_0") => Ok(mesh_worker_net::KvCacheType::Q4_0),
        Some(otro) => Err(format!(
            "--kv-cache-type desconocido: {otro} (implementados: auto, f16, q8_0, q4_0; son los que \
             acepta llama.cpp en --cache-type-k)"
        )
        .into()),
    }
}

/// The address of this machine on the network it would use to reach others, if it has one.
///
/// A UDP socket is "connected" to an address outside the machine. Connecting a UDP socket sends
/// nothing: it only asks the routing table which local address would be used, and that address
/// is the one a peer on the same network can reach. No packet leaves, and the destination —a
/// documentation address, 192.0.2.1— does not need to exist.
///
/// `None` when the machine has no route (no network), or when the route is loopback.
fn lan_address() -> Option<IpAddr> {
    let socket = std::net::UdpSocket::bind((Ipv4Addr::UNSPECIFIED, 0)).ok()?;
    socket.connect((Ipv4Addr::new(192, 0, 2, 1), 9)).ok()?;
    let address = socket.local_addr().ok()?.ip();
    (!address.is_loopback() && !address.is_unspecified()).then_some(address)
}

/// The address published to the peers, from the one the node listens on.
///
/// A node that listens on a concrete address publishes it. A node that listens on **every**
/// interface (`0.0.0.0`) cannot publish that: a peer that receives `0.0.0.0` has nowhere to
/// call. It used to publish `127.0.0.1` and warn, which made a node started the obvious way
/// —listening on everything— reachable only from its own machine. It now publishes the address
/// of this machine on its network (`lan`), and falls back to loopback only when there is none.
/// `--gossip-host` still overrides all of it.
fn advertised_host_from(listen: &SocketAddr, lan: Option<IpAddr>) -> String {
    if listen.ip().is_unspecified() {
        return lan.map_or_else(|| "127.0.0.1".to_owned(), |address| address.to_string());
    }
    listen.ip().to_string()
}

/// [`advertised_host_from`] with the address of this machine looked up.
fn advertised_host(listen: &SocketAddr) -> String {
    advertised_host_from(listen, lan_address())
}

/// Parámetros del emisor de anuncios por gossip.
///
/// Es el complemento de `POST /v1/gossip`: aquel aplica anuncios, éste los publica. Sin este
/// bucle el descubrimiento dependía de mDNS (que no cruza segmentos) o de semillas escritas a
/// mano, de modo que un nodo nuevo no aparecía solo.
struct GossipEmitConfig {
    /// Identificador del nodo que anuncia.
    node_id: String,
    /// Dirección que se publica para que los pares puedan alcanzar el ingress.
    host: String,
    /// Puerto del worker (protocolo de tramas).
    worker_port: u16,
    /// Puerto del ingress HTTP. Sin él no hay `POST /v1/gossip` al que llamar.
    ingress_port: Option<u16>,
    /// Modelos que este nodo sirve.
    models: Vec<String>,
    /// Skills declaradas por modelo.
    skills: BTreeMap<String, mesh_router::SkillTag>,
    /// The role this cell declares in the tissue. It travels in every announcement.
    role: mesh_router::tissue::CellRole,
    /// What this cell reads besides text. It travels in every announcement.
    modalities: Vec<String>,
    /// Whether this cell's model is a service beyond this network. It travels in every
    /// announcement, by itself.
    beyond: bool,
    /// When this process was born: it travels in every announcement and tells this run of
    /// the cell from the next.
    born: u64,
    /// Token para `Authorization: Bearer`. `None` = sin autenticación en el anuncio.
    token: Option<String>,
    /// Firmante ed25519 del anuncio. `None` = se anuncia sin firmar.
    ///
    /// Una firma prueba **quién firmó** el anuncio, no que el `node_id` sea suyo: ver la
    /// documentación de `mesh_discovery::signing`. Se hereda del mismo `HECATE_GOSSIP_SEED` que
    /// usa el ingress para verificar, de modo que un nodo no puede quedar firmando con una clave
    /// y verificando con otra.
    signer: Option<Arc<mesh_discovery::NodeSigner>>,
    /// Periodo entre rondas.
    interval: Duration,
    /// Vecinos a los que reenviar por ronda. `0` o `usize::MAX` significa «todos los conocidos».
    ///
    /// Por defecto [`DEFAULT_GOSSIP_FANOUT`]: con reenvío, elegir pocos es lo que mantiene el coste
    /// en `O(N · log N)` en vez de `O(N²)`.
    fanout: usize,
    /// Registro compartido: de aquí salen los destinatarios y aquí entran los que llegan.
    registry: NodeRegistry,
    /// Anuncios recibidos que hay que reenviar, puestos aquí por el ingress.
    relay: Option<tokio::sync::mpsc::UnboundedReceiver<GossipMessage>>,
    /// Bandera de parada cooperativa.
    stop: Arc<AtomicBool>,
}

/// Vecinos a los que se reenvía cada anuncio cuando no se dice otra cosa.
///
/// **Por qué 3 y no «todos».** Con fanout = todos, cada nodo habla con todos sus conocidos y el
/// coste por ronda es `O(N²)`; es lo que había y por eso no escalaba. Con 3 y **reenvío**, cada
/// anuncio llega a los vecinos de los vecinos: el número de nodos alcanzados crece de forma
/// exponencial hasta saturar, que es la propiedad que hace útil el gossip.
///
/// **Por qué el reenvío es imprescindible para poder bajar el fanout.** Sin reenvío, bajar el
/// fanout *empeora el descubrimiento*: cada nodo avisa a menos pares y nadie pasa la voz, así que
/// bajar de «todos» a 3 recortaría la cobertura en un factor 3 sin ganar nada. El orden importa.
pub const DEFAULT_GOSSIP_FANOUT: usize = 3;

/// Identificadores de mensajes recordados para no reenviar dos veces el mismo anuncio.
///
/// Un tope y no un crecimiento sin fin: el emisor vive tanto como el nodo y recordar todos los
/// `message_id` de la historia sería una fuga de memoria lenta. Al llegar al tope se vacía, lo que
/// acepta reenviar algún anuncio viejo a cambio de no crecer; el tope de saltos sigue impidiendo
/// los bucles.
const GOSSIP_SEEN_CAPACITY: usize = 4096;

/// Destinatario de un anuncio: identidad para excluir al origen y dirección para llamarle.
struct GossipPeer {
    node_id: String,
    address: String,
}

/// Secuencia monótona del emisor, para que cada anuncio tenga un identificador distinto.
///
/// Se incrementa aunque el contenido no cambie: `message_id` sirve para deduplicar, y reutilizar
/// identificador haría que un receptor que deduplique descartara los anuncios legítimos.
fn next_sequence(counter: &mut u64) -> u64 {
    *counter += 1;
    *counter
}

/// Construye el anuncio de este nodo tal como se publica ahora mismo.
///
/// Se recalcula en cada ronda en vez de guardarse al arrancar: así un cambio de skills o de
/// modelos se propaga en el siguiente periodo sin reiniciar, que es la parte de anti-entropy que
/// este bucle puede cumplir sin reconciliación de vistas.
fn announcement(config: &GossipEmitConfig, sequence: u64, leaving: bool) -> Option<GossipMessage> {
    let ingress_port = config.ingress_port?;
    let mut payload = GossipPayload::announce(
        config.node_id.clone(),
        config.host.clone(),
        ingress_port,
        config.worker_port,
        config.models.clone(),
    );
    for (model, skill) in &config.skills {
        payload = payload.with_skill(model, skill.as_str());
    }
    payload = payload
        .with_role(config.role.as_wire())
        .with_modalities(config.modalities.clone())
        .with_beyond(config.beyond)
        .with_born(config.born);
    if leaving {
        payload = payload.with_leaving();
    }
    // Firmar es lo último: `sign` fija `public_key` en el anuncio, y la clave pública entra en
    // los bytes canónicos. Firmar antes produciría una firma que no verifica ni contra sí misma.
    if let Some(signer) = config.signer.as_deref() {
        signer.sign(&mut payload);
    }
    Some(GossipMessage::new(&config.node_id, sequence, payload))
}

impl GossipEmitConfig {
    /// The same node, for the one message it sends when it stops: to every cell it knows and
    /// with nothing to pass on.
    fn for_the_farewell(&self) -> Self {
        Self {
            node_id: self.node_id.clone(),
            host: self.host.clone(),
            worker_port: self.worker_port,
            ingress_port: self.ingress_port,
            models: self.models.clone(),
            skills: self.skills.clone(),
            role: self.role.clone(),
            modalities: self.modalities.clone(),
            beyond: self.beyond,
            born: self.born,
            token: self.token.clone(),
            signer: self.signer.clone(),
            interval: self.interval,
            fanout: 0,
            registry: self.registry.clone(),
            relay: None,
            stop: Arc::clone(&self.stop),
        }
    }
}

/// Tells every cell this node knows that it is leaving. Returns how many were told and how
/// many took it. A cell that does not answer within two seconds is not waited for: the node
/// is stopping, and that cell will find it gone as it would have before farewells existed.
async fn say_farewell(config: &GossipEmitConfig) -> (usize, usize) {
    // The sequence only has to differ from every one the emitter used: the time does.
    let sequence = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(u64::MAX, |since| {
            u64::try_from(since.as_millis()).unwrap_or(u64::MAX)
        });
    let Some(message) = announcement(config, sequence, true) else {
        return (0, 0);
    };
    let peers = gossip_peers(config);
    deliver(
        config,
        &message,
        &peers,
        false,
        sequence,
        Duration::from_secs(2),
    )
    .await
}

/// Pares alcanzables ahora mismo: los del registro con puerto de ingress válido, sin uno mismo.
fn gossip_peers(config: &GossipEmitConfig) -> Vec<GossipPeer> {
    let Ok(nodes) = config.registry.snapshot() else {
        return Vec::new();
    };
    nodes
        .into_iter()
        .filter(|node| node.node_id != config.node_id)
        .filter_map(|node| {
            let port = node.capacities.get(ingress::INGRESS_PORT_KEY).copied()?;
            if !(1.0..=f64::from(u16::MAX)).contains(&port) {
                return None;
            }
            Some(GossipPeer {
                address: format!("{}:{}", node.host, port as u16),
                node_id: node.node_id,
            })
        })
        .collect()
}

/// Entrega un mensaje a `fanout` pares elegidos al azar, excluyendo al origen.
///
/// Devuelve cuántos envíos se intentaron y cuántos respondieron `2xx`. Los fallos se registran a
/// `debug` y no interrumpen: un par caído no puede detener el descubrimiento del resto, y con un
/// nodo que arranca antes que sus vecinos los primeros intentos fallan por diseño.
async fn deliver(
    config: &GossipEmitConfig,
    message: &GossipMessage,
    peers: &[GossipPeer],
    exclude_origin: bool,
    seed: u64,
    timeout: Duration,
) -> (usize, usize) {
    let Ok(body) = serde_json::to_string(message) else {
        warn!("un anuncio de gossip the answer could not be serialized");
        return (0, 0);
    };
    let candidates: Vec<String> = peers
        .iter()
        .filter(|peer| !exclude_origin || peer.node_id != message.origin)
        .map(|peer| peer.address.clone())
        .collect();
    if candidates.is_empty() {
        return (0, 0);
    }
    let fanout = if config.fanout == 0 || config.fanout == usize::MAX {
        candidates.len()
    } else {
        config.fanout.min(candidates.len())
    };
    let chosen = select_peers(&candidates, "", fanout, seed);

    // The announcement goes to every chosen peer at once, through the client of the peers.
    //
    // # Why
    //
    // It went to one peer after another, with the client of the engines and always as plain
    // HTTP: a peer that serves TLS answered that it speaks TLS and never heard the
    // announcement, and one peer that did not answer held the round for its whole deadline
    // before the next was told. The client of the peers learns the scheme from the peer, keeps
    // the connection and carries the token of the tissue.
    let bearer = config
        .token
        .as_deref()
        .map(|token| format!("Bearer {token}"));
    let body: Arc<str> = Arc::from(body);
    let mut deliveries = tokio::task::JoinSet::new();
    for target in chosen {
        let Some((host, port)) = target.rsplit_once(':') else {
            continue;
        };
        let Ok(endpoint) =
            par::Endpoint::parse(&format!("http://{host}:{port}{}", ingress::GOSSIP_PATH))
        else {
            continue;
        };
        let (body, bearer) = (Arc::clone(&body), bearer.clone());
        deliveries.spawn(async move {
            let headers: Vec<(&str, &str)> = match bearer.as_deref() {
                Some(value) => vec![("Authorization", value)],
                None => Vec::new(),
            };
            match par::post_json_with_headers(&endpoint, &body, &headers, timeout).await {
                Ok(response) if response.is_success() => true,
                Ok(response) => {
                    tracing::debug!(peer = %target, status = response.status, "the peer refused the announcement");
                    false
                }
                Err(error) => {
                    tracing::debug!(peer = %target, %error, "the announcement could not be delivered");
                    false
                }
            }
        });
    }
    let sent = deliveries.len();
    let mut accepted = 0;
    while let Some(delivered) = deliveries.join_next().await {
        if delivered.unwrap_or(false) {
            accepted += 1;
        }
    }
    ingress::count_gossip(sent, accepted);
    (sent, accepted)
}

/// Lanza el emisor de anuncios en su propia tarea hasta que `stop` se active.
///
/// Cada ronda hace dos cosas, y las dos son necesarias para que el gossip sea difusión y no
/// boletín:
///
/// 1. **Publica lo propio** con un `message_id` nuevo.
/// 2. **Reenvía lo ajeno** que el ingress dejó en el canal, con deduplicación por `message_id`.
///    Esto es lo que permite bajar el fanout a [`DEFAULT_GOSSIP_FANOUT`] sin perder cobertura: un
///    nodo que no eligió nadie se entera porque alguien en medio pasó la voz.
fn spawn_gossip_emitter(mut config: GossipEmitConfig) -> tokio::task::JoinHandle<()> {
    tokio::spawn(async move {
        let mut sequence = 0;
        let mut seen: std::collections::BTreeSet<String> = std::collections::BTreeSet::new();
        let node_id = config.node_id.clone();
        let interval = config.interval;
        let stop = Arc::clone(&config.stop);
        info!(node = %node_id, ?interval, "this node announces itself to its peers");
        while !stop.load(Ordering::Relaxed) {
            // Se drena el canal **antes** de publicar: lo recibido es lo que hay que reenviar en
            // esta ronda, y dejarlo para la siguiente sólo añadiría un periodo de retardo.
            let mut relayed: Vec<GossipMessage> = Vec::new();
            if let Some(relay) = config.relay.as_mut() {
                while let Ok(message) = relay.try_recv() {
                    relayed.push(message);
                }
            }
            let peers = gossip_peers(&config);
            let timeout = Duration::from_secs(5);

            let sequence_now = next_sequence(&mut sequence);
            let origen = sequence_now;
            if let Some(propio) = announcement(&config, sequence_now, false) {
                let (sent, accepted) =
                    deliver(&config, &propio, &peers, false, origen, timeout).await;
                if sent > 0 {
                    tracing::debug!(node = %node_id, sent, accepted, "its own announcement");
                }
            }

            for (index, message) in relayed.iter().enumerate() {
                if !seen.insert(message.message_id.clone()) {
                    tracing::debug!(id = %message.message_id, "an announcement already passed on: dropped");
                    continue;
                }
                let rondas = sequence_now.wrapping_add(index as u64);
                let (sent, accepted) =
                    deliver(&config, message, &peers, true, rondas, timeout).await;
                if sent > 0 {
                    tracing::debug!(
                        node = %node_id,
                        origin = %message.origin,
                        hop = message.hop,
                        sent,
                        accepted,
                        "another node's announcement passed on"
                    );
                }
            }
            if seen.len() > GOSSIP_SEEN_CAPACITY {
                seen.clear();
            }

            tokio::time::sleep(interval).await;
        }
    })
}

/// Arranca el guardián del host sobre la compuerta del nodo.
/// Perfila el nodo con la suite rápida (sin benchmarks de disco ni de red: no cambian la
/// decisión y retrasarían el arranque) y lanza el bucle de supervisión en su propia tarea.
///
/// # Errors
///
/// Devuelve un error si el perfilado del nodo falla. Se propaga a propósito: un nodo que no
/// puede medirse tampoco puede decidir cuándo ceder el host, y arrancar sin guardián en
/// silencio sería volver al fallo de R1 por la puerta de atrás.
/// Arranca la tarea que dispara las rondas de telomerasa sin que nadie teclee una bandera.
///
/// # Qué problema resuelve, y qué **no** resuelve
///
/// Hasta la `v2.3.0` la fusión de adaptadores estaba implementada y probada, y **nadie la
/// disparaba**: `hecate-node swarm-live --merge` hacía exactamente una ronda cuando una persona se
/// acordaba de pedirla. Esto abre el grifo.
///
/// Lo que **no** hace, y conviene decirlo antes de que alguien lo lea de más: no anuncia un
/// `model_id` nuevo. El ticket que introdujo esto pedía anunciar `ncm-merged` como modelo
/// enrutable, y eso sería mentir por dos motivos comprobables en este repositorio:
///
/// 1. **Un adaptador no es un modelo.** `merge_messages` exige que todos los payloads declaren el
///    **mismo** `base_model` —los rechaza si difieren— y devuelve un LoRA sobre ese mismo modelo.
///    Lo que se obtiene es el mismo modelo con otra piel, no una entidad nueva.
/// 2. **El backend sirve un modelo fijo.** `OpenAiCompatible` guarda `model: String` y `llama.cpp`
///    carga un GGUF concreto; ninguno puede contestar a un nombre que no cargó. Anunciar
///    `ncm-merged` haría que los pares enrutaran aquí peticiones que este nodo responde con `404`
///    — exactamente el fallo que la `v2.3.0` cerró con la verificación de pares.
///
/// Lo que sí se publica es la **verdad medida**: cuántas rondas corrieron y cuántas produjeron una
/// fusión (`telomerase_rounds`, `telomerase_revision` en `/health`). Un operador puede ver que el
/// enjambre aprendió algo sin que nadie haya inventado un modelo.
///
/// # Por qué los participantes se pasan y no se descubren aquí
///
/// El servicio `Telomerase` vive en el plano de datos Python. La tarea no puede hablar consigo
/// misma: recibe los endpoints ya resueltos. Se resuelven **una vez**, al arrancar, en lugar de
/// releer el registro en cada tic: un par que se anuncia a mitad de vida no trae un servicio de
/// telomerasa nuevo, y releer el registro en cada vuelta abriría una ventana de carrera sobre
/// `NodeRegistry` para no ganar nada.
fn spawn_telomerase_scheduler(
    node_id: &str,
    intervalos: Duration,
    counters: ingress::TelomeraseCounters,
    endpoints: BTreeMap<String, String>,
    merge_node: Option<String>,
) -> tokio::task::JoinHandle<()> {
    let node_id = node_id.to_owned();
    tokio::spawn(async move {
        info!(
            node = %node_id,
            cada_segundos = intervalos.as_secs(),
            participantes = endpoints.len(),
            "automatic telomerase rounds are running"
        );
        // El primer tic de `interval` se dispara de inmediato; se consume para que la primera
        // ronda real llegue al cabo del intervalo. Una ronda instantánea al arrancar subiría
        // `rounds` antes de que nada estuviera listo, y esa cifra dejaría de distinguir «funciona»
        // de «arrancó».
        let mut ticker = tokio::time::interval(intervalos);
        ticker.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
        ticker.tick().await;
        loop {
            ticker.tick().await;
            let mut clientes: BTreeMap<String, mesh_worker_net::Telomerase> = BTreeMap::new();
            for (nodo, endpoint) in &endpoints {
                match mesh_worker_net::Telomerase::new(endpoint.clone(), Duration::from_secs(10)) {
                    Ok(cliente) => {
                        clientes.insert(nodo.clone(), cliente);
                    }
                    Err(error) => {
                        warn!(node = %nodo, %error, "cliente de telomerasa invalido");
                    }
                }
            }
            if clientes.is_empty() {
                // Se anota la ronda igualmente: «corrió y no había nadie» es información distinta
                // de «no corrió», y confundirlas ocultaría un registro vacío.
                counters.anotar_ronda(0);
                tracing::debug!(node = %node_id, "ronda de telomerasa sin participantes");
                continue;
            }
            let participantes: Vec<String> = clientes.keys().cloned().collect();
            let merger = merge_node
                .clone()
                .filter(|nodo| clientes.contains_key(nodo))
                .or_else(|| participantes.first().cloned())
                .unwrap_or_default();
            let enlace = GrpcTelomeraseLink::new(clientes, Some(merger.clone()));
            match telomerase_round(&enlace, &participantes, &merger).await {
                Ok(reporte) if reporte.is_success() => {
                    let contribuyentes = reporte.contributed.len() as u64;
                    counters.anotar_ronda(contribuyentes);
                    info!(
                        node = %node_id,
                        contribuyentes,
                        aplicados = reporte.applied.len(),
                        "ronda de telomerasa completada"
                    );
                }
                Ok(reporte) => {
                    counters.anotar_ronda(0);
                    tracing::debug!(
                        node = %node_id,
                        cedieron = reporte.contributed.len(),
                        aplicados = reporte.applied.len(),
                        "a telomerase round ended without a merged adapter"
                    );
                }
                Err(error) => {
                    counters.anotar_ronda(0);
                    warn!(node = %node_id, %error, "a telomerase round failed");
                }
            }
        }
    })
}

async fn spawn_host_guard(
    node_id: &str,
    gate: std::sync::Arc<mesh_worker_net::ServiceGate>,
    interval: Duration,
    estado: Option<std::sync::Arc<ingress::IngressState>>,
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
    let arranque = std::time::Instant::now();
    let handle = tokio::spawn(async move {
        // El muestreo del guardián **es** el de la salud: se publica aquí y no en un segundo bucle
        // porque dos muestreos del mismo sistema con intervalos distintos acaban discrepando, y
        // entonces `/health` diría una cosa y la decisión de ceder el nodo otra.
        //
        // La temperatura y la VRAM quedan en `None`: `HostMetrics` no las trae y rellenarlas con un
        // valor inventado haría que el plano de control planificara sobre memoria que nadie midió.
        let result = supervisor
            .run(
                || {
                    let metrics = sampler.sample();
                    if let Some(estado) = &estado {
                        estado.publicar_salud(mesh_orchestrator::CellHealth::desde_host_metrics(
                            &metrics,
                            arranque.elapsed().as_secs(),
                        ));
                    }
                    metrics
                },
                interval,
                std::future::pending::<()>(),
            )
            .await;
        if let Err(error) = result {
            warn!(node = %owner, %error, "the guardian of the host stopped");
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
    let path = value(args, "--topology").ok_or("--topology is missing")?;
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
    let path = value(args, "--topology").ok_or("--topology is missing")?;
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
    let path = value(args, "--topology").ok_or("--topology is missing")?;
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
    let path = value(args, "--topology").ok_or("--topology is missing")?;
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
            harness_policy: if profile.harness_policy.is_empty() {
                None
            } else {
                Some(profile.harness_policy)
            },
        });
    }
    Ok(profiles)
}

/// Ciclo de vida contra nodos reales: perfiles por gRPC, plan, y ronda de telomerasa.
async fn swarm_live(args: &[String]) -> CliResult {
    let path = value(args, "--topology").ok_or("--topology is missing")?;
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
    let path = value(args, "--topology").ok_or("--topology is missing")?;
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
            up::asked_to_stop().await;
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
    let path = PathBuf::from(value(args, "--topology").ok_or("--topology is missing")?);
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
    let path = PathBuf::from(value(args, "--topology").ok_or("--topology is missing")?);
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
    let audited = mesh_scheduler::audit(&plan);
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
        // Whether the plan keeps what makes it worth having: the trunk on every node and
        // every expert with an owner, so that no byte crosses between nodes while decoding.
        "audit": {
            "traffic_free": audited.is_traffic_free(),
            "trunk_nodes": audited.trunk_nodes,
            "active_nodes": audited.active_nodes,
            "hosted_experts": audited.hosted_experts,
            "missing_experts": audited.missing_experts,
            "verdict": audited.verdict(),
        },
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
    // With a directory of models: what each of them would do on this machine, foreseen from
    // the profile just measured, before any of them is loaded.
    if let Some(directory) = value(args, "--models-dir")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HECATE_MODELS").map(PathBuf::from))
    {
        let models = up::models_in(&directory);
        let foreseen = foresee::before_loading(&models, &report.profile);
        println!("{}", serde_json::to_string_pretty(&foreseen)?);
    }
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
    let endpoint = value(args, "--data-plane").ok_or("--data-plane is missing")?;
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
        return Err("--compute-latency-ms has to be a number, not negative".into());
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
            let client = WorkerClient::new(head_address, Duration::from_secs(10))
                .with_codec(parse_frame_codec(args)?);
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
        "py_torch" => BackendKind::PyTorch,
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
        return Err("--nodes has to be at least 1".into());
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
            .map_err(|error| format!("the engine could not be built: {error}"))?,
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
        // A connection whose two ends are one address is nobody listening: on Linux a
        // connect to a free port of the range the system hands out can be given that very
        // port as its own and succeed before the server is there.
        let listening = tokio::net::TcpStream::connect(address)
            .await
            .is_ok_and(|door| door.local_addr().ok() != door.peer_addr().ok());
        if listening {
            break;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    Ok(format!("http://127.0.0.1:{port}"))
}

/// What the operator said of the tissue: how a request that names no model is answered, how
/// wide the tissue is, what it remembers and when it doubts. Taken out of `serve` as it was.
fn tissue_flags(args: &[String], config: &mut IngressConfig) -> CliResult {
    config.tissue = match value(args, "--tissue") {
        Some(raw) => ingress::TissueMode::parse(raw)?,
        // The vision's point 5: the tissue is asked as one AI from any node. A node started
        // with `serve` had the tissue off unless told, and a request for `hecate` went to the
        // single-expert router; only `up` turned it on. A node alone is not affected: a
        // tissue of one cell is served by that cell.
        None => ingress::TissueMode::Reconcile,
    };
    if let Some(raw) = value(args, "--tissue-width") {
        let width: usize = raw
            .parse()
            .ok()
            .filter(|width| *width >= 2)
            .ok_or_else(|| format!("--tissue-width has to be 2 or more, not {raw:?}"))?;
        config.tissue_policy.width = Some(width);
    }
    // How a record of checked answers is read, told before any record is.
    {
        let mut reading = mesh_router::tissue::Reading::default();
        if let Some(raw) = value(args, "--tissue-record-deviations") {
            reading.deviations = raw.parse::<f32>().unwrap_or(f32::NAN);
            if !reading.is_sound() {
                return Err(format!(
                    "--tissue-record-deviations has to be a number in [0, 3], not {raw:?}"
                )
                .into());
            }
        }
        if let Some(raw) = value(args, "--tissue-record-least") {
            reading.least = raw.parse::<u32>().unwrap_or(0);
            if !reading.is_sound() {
                return Err(format!(
                    "--tissue-record-least has to be a whole number from 1 to 1000, not {raw:?}"
                )
                .into());
            }
        }
        if let Some(raw) = value(args, "--tissue-record-level") {
            reading.level = mesh_router::tissue::Level::named(raw)
                .ok_or_else(|| format!("--tissue-record-level is near or far, not {raw:?}"))?;
        }
        mesh_router::tissue::read_records_by(reading)?;
    }
    // What the tissue learnt of its cells, kept between runs.
    if let Some(path) = value(args, "--tissue-memory") {
        config.tissue_ledger = Some(Arc::new(ingress::TissueLedger::remembering(
            PathBuf::from(path),
        )?));
    }
    if let Some(raw) = value(args, "--tissue-floor") {
        config.tissue_policy.relative_floor = raw
            .parse::<f32>()
            .ok()
            .filter(|floor| (0.0..=1.0).contains(floor))
            .ok_or_else(|| format!("--tissue-floor has to be in [0, 1], not {raw:?}"))?;
    }
    if let Some(raw) = value(args, "--tissue-first") {
        config.tissue_first_one = match raw {
            "one" => true,
            "needed" => false,
            other => {
                return Err(format!("--tissue-first is one or needed, not {other:?}").into());
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-relay") {
        config.tissue_relay = match raw {
            "on" => true,
            "off" => false,
            other => {
                return Err(format!("--tissue-relay is on or off, not {other:?}").into());
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-spread-after") {
        config.tissue_spread_after = Some(raw.parse::<u64>().map_err(|_| {
            format!("--tissue-spread-after has to be a number of requests, not {raw:?}")
        })?);
    }
    if let Some(raw) = value(args, "--tissue-patience-ms") {
        config.tissue_patience = Duration::from_millis(
            raw.parse::<u64>()
                .ok()
                .filter(|ms| *ms > 0)
                .ok_or_else(|| format!("--tissue-patience-ms has to be positive, not {raw:?}"))?,
        );
    }
    if let Some(python) = value(args, "--tissue-compute") {
        config.tissue_compute = Some(PathBuf::from(python));
    }
    if let Some(raw) = value(args, "--tissue-doubt-asks") {
        config.tissue_doubt_asks_held = match raw {
            "held" => true,
            "nobody" => false,
            other => {
                return Err(format!("--tissue-doubt-asks is held or nobody, not {other:?}").into());
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-weak-voices") {
        config.tissue_weak_voices_count = match raw {
            "count" => true,
            "silent" => false,
            other => {
                return Err(
                    format!("--tissue-weak-voices is count or silent, not {other:?}").into(),
                );
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-fact-rivals") {
        config.tissue_fact_rivals_checked = match raw {
            "any" => false,
            "checked" => true,
            other => {
                return Err(
                    format!("--tissue-fact-rivals is any or checked, not {other:?}").into(),
                );
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-doubt-share") {
        config.tissue_doubt_share = raw
            .parse::<f64>()
            .ok()
            .filter(|share| (0.0..1.0).contains(share))
            .ok_or_else(|| format!("--tissue-doubt-share has to be in [0, 1), not {raw:?}"))?;
    }
    if let Some(raw) = value(args, "--tissue-slots") {
        config.tissue_slots = Some(
            raw.parse::<usize>()
                .ok()
                .filter(|slots| *slots >= 1)
                .ok_or_else(|| format!("--tissue-slots has to be 1 or more, not {raw:?}"))?,
        );
    }
    if let Some(raw) = value(args, "--tissue-doubt") {
        config.tissue_doubt = raw
            .parse::<f64>()
            .ok()
            .filter(|doubt| (0.0..=1.0).contains(doubt))
            .ok_or_else(|| format!("--tissue-doubt has to be in [0, 1], not {raw:?}"))?;
    }
    if let Some(raw) = value(args, "--tissue-classify") {
        config.tissue_classify_by_cell = match raw {
            "cell" => Some(true),
            "words" => Some(false),
            "auto" => None,
            other => {
                return Err(format!(
                    "--tissue-classify takes `auto`, `cell` or `words`, not {other:?}"
                )
                .into());
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-activate") {
        config.tissue_policy.needed_only = match raw {
            "needed" => true,
            "all" => false,
            other => {
                return Err(
                    format!("--tissue-activate takes `needed` or `all`, not {other:?}").into(),
                );
            }
        };
    }
    if let Some(raw) = value(args, "--tissue-min-cells") {
        config.tissue_policy.min_cells = raw
            .parse()
            .map_err(|_| format!("--tissue-min-cells has to be a number, not {raw:?}"))?;
    }
    Ok(())
}

/// How the cells are ordered for a request, and the filter of the cascade. Taken out of
/// `serve` as it was.
fn routing_flags(args: &[String], config: &mut IngressConfig) -> CliResult {
    // Política de orden. `odar` es la de siempre (`mu - lambda*sigma`, determinista);
    // `thompson` muestrea el posterior y explora por construcción. Sin flag, `odar`: es lo
    // que el nodo hacía desde la v3.6.0 y no se cambia por omisión en un parche.
    config.routing_policy = value(args, "--routing-policy")
        .map(ingress::PoliticaDeOrden::parse)
        .transpose()?
        .unwrap_or_default();
    // Filtro conformal sobre la calidad de los pares. `alpha` es el nivel de error que se
    // acepta: 0.10 deja fuera a los pares por debajo del cuantil 90 de la calidad
    // observada, con la garantía de cobertura del paper (arXiv:2607.25018). Sin el flag no
    // se filtra nada y el comportamiento es el de siempre.
    config.cascade_conformal = value(args, "--cascade-conformal")
        .map(|raw| {
            raw.parse::<f32>()
                .map_err(|_| "--cascade-conformal inválido (se espera un número en (0,1))")
        })
        .transpose()?
        .map(|alpha| {
            if alpha > 0.0 && alpha < 1.0 {
                Ok(alpha)
            } else {
                Err(
                    "--cascade-conformal exige un alpha estrictamente entre 0 y 1: con 0 \
                     no queda ninguna célula aceptable y con 1 el filtro no filtra",
                )
            }
        })
        .transpose()?;
    Ok(())
}

/// How many peers are asked for an expert, how many experts of a skill answer and how their
/// answers are combined, and when a peer that fails is set aside. Taken out of `serve` as
/// it was.
fn expert_flags(args: &[String], config: &mut IngressConfig) -> CliResult {
    config.peer_query_fanout = value(args, "--peer-query-fanout")
        .map(|raw| {
            raw.parse::<usize>()
                .map_err(|_| "--peer-query-fanout inválido")
        })
        .transpose()?
        .unwrap_or(ingress::PEER_QUERY_FANOUT);
    // Reclutamiento Skill-MoE: `k` especialistas con modelos distintos, en paralelo.
    // Se acota al techo del crate para que un valor absurdo no se convierta en una
    // negación de servicio que el operador se hace a sí mismo.
    config.skill_top_k = value(args, "--skill-top-k")
        .map(|raw| raw.parse::<usize>().map_err(|_| "--skill-top-k inválido"))
        .transpose()?
        .unwrap_or(ingress::SKILL_TOP_K_DEFAULT)
        .clamp(1, ingress::SKILL_TOP_K_MAX);
    // Qué hacer cuando contestan varios especialistas. `first` es el comportamiento de
    // siempre; `longest` espera a todos y se queda con el texto más largo; `quality`
    // espera a todos y se queda con el que el juez puntúa más alto.
    config.skill_aggregate = match value(args, "--skill-aggregate") {
        Some(raw) => ingress::SkillAggregation::parse(raw)?,
        None => default_skill_aggregate(),
    };
    // La puntuación de calidad viaja en el JSON de respuesta. Se enciende a sabiendas
    // porque cuesta un recorrido del texto por petición, y porque el número que produce
    // el juez de referencia ordena candidatos pero no mide calidad de verdad: el aviso va
    // en el arranque para que nadie lo cite como un resultado.
    config.evaluate_quality = flag(args, "--evaluate-quality");
    // Cortacircuitos por par: tras N fallos consecutivos se deja de llamar a ese par
    // durante un tiempo, en vez de pagar su timeout en cada consulta. `0` lo apaga.
    config.peer_failure_threshold = value(args, "--peer-failure-threshold")
        .map(str::parse::<u32>)
        .transpose()
        .map_err(|error| format!("--peer-failure-threshold inválido: {error}"))?
        .unwrap_or(ingress::PEER_FAILURE_THRESHOLD_DEFAULT);
    Ok(())
}

/// The TLS of the door, when the operator gave a certificate and its key: with a client
/// authority, mutual. `None` is a door in the clear. Taken out of `serve` as it was.
fn door_tls(
    args: &[String],
    node_id: &str,
) -> Result<Option<tokio_rustls::TlsAcceptor>, Box<dyn std::error::Error>> {
    // TLS del ingress. Las dos banderas van juntas o no va ninguna: un certificado sin
    // clave (o al revés) no es una configuración a medias, es un error de tecleo, y
    // arrancar en claro «porque faltaba una» sería lo peor de los dos mundos.
    let tls_cert = value(args, "--tls-cert");
    let tls_key = value(args, "--tls-key");
    let tls_cliente_ca = value(args, "--tls-client-ca");
    let tls_acceptor = match (tls_cert, tls_key) {
        (Some(cert), Some(clave)) => {
            let (acceptor, mtls) = match tls_cliente_ca {
                Some(ca) => (
                    tls::cargar_acceptor_con_cliente(
                        std::path::Path::new(cert),
                        std::path::Path::new(clave),
                        std::path::Path::new(ca),
                    )?,
                    true,
                ),
                None => (
                    tls::cargar_acceptor(std::path::Path::new(cert), std::path::Path::new(clave))?,
                    false,
                ),
            };
            info!(
                node = %node_id,
                cert,
                cliente_ca = tls_cliente_ca.unwrap_or("none"),
                mtls,
                "TLS is on at the door: certificate and key loaded"
            );
            if mtls {
                info!(
                    node = %node_id,
                    "mutual TLS: a caller without a certificate of the CA does not pass the handshake"
                );
            }
            Some(acceptor)
        }
        (None, None) => {
            if tls_cliente_ca.is_some() {
                return Err(
                    "--tls-client-ca sin --tls-cert/--tls-key: el TLS mutuo necesita un \
                     certificado de servidor que ofrecer"
                        .into(),
                );
            }
            None
        }
        (Some(_), None) => {
            return Err("--tls-cert without --tls-key: both are needed".into());
        }
        (None, Some(_)) => {
            return Err("--tls-key without --tls-cert: both are needed".into());
        }
    };
    Ok(tls_acceptor)
}

/// The option that keeps what crosses between machines as it was before the tissue had a
/// TLS of its own: in the clear, the token in every request.
pub const PLAIN_LAN_FLAG: &str = "--plain-lan";

/// The token a tissue is leaving, beside `--token`, while it is changed one node at a time.
pub const TOKEN_OLD_FLAG: &str = "--token-old";

/// What this node speaks to the other machines of its tissue with, when it has a token, the
/// operator named no certificate of his own for the door, and did not ask for the old way.
fn tissue_identity(
    args: &[String],
    token: Option<&str>,
    old: Option<&str>,
    own_certificates: bool,
    node_id: &str,
) -> Result<Option<tissue_tls::Identity>, Box<dyn std::error::Error>> {
    let Some(token) = token.filter(|token| !token.trim().is_empty()) else {
        return Ok(None);
    };
    if own_certificates || value(args, "--peer-ca").is_some() {
        return Ok(None);
    }
    if flag(args, PLAIN_LAN_FLAG) {
        warn!(
            node = %node_id,
            "--plain-lan: what crosses to other machines goes in the clear, the token with it"
        );
        return Ok(None);
    }
    let identity = tissue_tls::while_it_changes(token, old)?;
    info!(
        node = %node_id,
        "between machines this node speaks the tissue's TLS, made from the token: a caller \
         from another machine is served only with a certificate of the tissue; on this \
         machine the door is as it was"
    );
    if tissue_tls::looks_weak(token) {
        warn!(
            node = %node_id,
            "the token is short: whoever reaches this node can try tokens against its \
             certificate at his own pace. `hecate-node token` prints one made to be used"
        );
    }
    Ok(Some(identity))
}

/// The client this node asks its peers with: with `--peer-ca`, one that verifies the peers
/// that serve TLS and presents this node's certificate if it has one. Taken out of `serve`
/// as it was.
fn peer_client(
    args: &[String],
    node_id: &str,
) -> Result<par::ClienteDePares, Box<dyn std::error::Error>> {
    let (tls_cert, tls_key) = (value(args, "--tls-cert"), value(args, "--tls-key"));
    // The authority this node verifies its TLS **peers** with (D3). Without it a peer
    // that serves TLS is refused with that reason; it is never trusted unverified. With
    // a certificate of its own, the node presents it to peers that demand one.
    let cliente = if let Some(autoridad) = value(args, "--peer-ca") {
        let identidad = match (tls_cert, tls_key) {
            (Some(cert), Some(clave)) => {
                Some((std::path::Path::new(cert), std::path::Path::new(clave)))
            }
            _ => None,
        };
        info!(
            node = %node_id,
            autoridad,
            presenta_certificado = identidad.is_some(),
            "peers with TLS are verified against --peer-ca"
        );
        par::ClienteDePares::con_autoridad(std::path::Path::new(autoridad), identidad)?
    } else {
        par::ClienteDePares::default()
    };
    Ok(cliente)
}

/// Says, when the door opens, what the operator should know of how it was configured: a
/// judge that only orders, an aggregation with nobody to aggregate, a gossip route without
/// a token. Taken out of `serve` as it was.
fn say_what_is_open(config: &IngressConfig, node_id: &str) -> CliResult {
    if config.evaluate_quality {
        info!(
            node = %node_id,
            "`quality_score` activo: el juez de referencia premia longitud y cobertura \
             de palabras; ordena candidatos, no mide calidad (docs/targets.md §2.3)"
        );
    }
    if config.skill_aggregate != ingress::SkillAggregation::First && config.skill_top_k < 2 {
        warn!(
            node = %node_id,
            "`--skill-aggregate` sin `--skill-top-k` mayor que 1 no agrega nada: sólo hay \
             un especialista al que preguntar"
        );
    }
    if config.gossip_ingest {
        match config.gossip_token.as_deref() {
            Some(token) if token.trim().is_empty() => {
                return Err("--gossip-token vacío: cierra la ruta o pon un valor".into());
            }
            Some(_) => info!(node = %node_id, "POST /v1/gossip activo con token"),
            None => warn!(
                node = %node_id,
                "POST /v1/gossip activo SIN token: cualquiera que alcance el puerto \
                 puede registrarse como experto. Añade --gossip-token en cualquier red \
                 que no sea de laboratorio"
            ),
        }
    }
    Ok(())
}

/// Asks every seed who it is, again and again with a longer wait, until it says so or says
/// it cannot be used. Taken out of `serve` as it was.
fn meet_the_seeds(state: &Arc<IngressState>, seeds: Vec<(String, String)>, node_id: &str) {
    // Every seed is asked who it is, until it says. A cell that is not up yet is asked
    // again, each time a little later: the order in which cells start does not matter.
    for (declared, base) in seeds {
        let state = Arc::clone(state);
        let own = node_id.to_owned();
        tokio::spawn(async move {
            let mut wait = Duration::from_millis(250);
            loop {
                match state.meet(&declared, &base).await {
                    Ok(cell) => {
                        info!(
                            node = %own, peer = %cell.node, model = %cell.model,
                            address = %base, "a seed said who it is"
                        );
                        return;
                    }
                    Err(reason) if reason.contains("like this one") => {
                        // Said aloud, once: it will not fix itself.
                        warn!(node = %own, address = %base, %reason, "a seed cannot be used");
                        return;
                    }
                    Err(reason) => {
                        tracing::debug!(node = %own, address = %base, %reason, "a seed has not said who it is yet");
                    }
                }
                tokio::time::sleep(wait).await;
                wait = (wait * 2).min(Duration::from_secs(30));
            }
        });
    }
}

/// How long a peer may go unheard before it is asked whether it lives (`--peer-ttl-s`, sixty
/// seconds unless told).
fn peer_ttl(args: &[String]) -> Result<Duration, String> {
    let seconds = value(args, "--peer-ttl-s")
        .map(|raw| {
            raw.parse::<u64>()
                .ok()
                .filter(|seconds| *seconds > 0)
                .ok_or_else(|| format!("--peer-ttl-s has to be a number above zero, not {raw:?}"))
        })
        .transpose()?;
    Ok(seconds.map_or(mesh_discovery::DEFAULT_TTL, Duration::from_secs))
}

/// Four times in every time to live, the cells not heard of are asked whether they live; the
/// ones that do not answer are no longer asked, and the seeds that had gone and answer again
/// are back ([`IngressState::look_for_the_silent`]).
fn keep_looking_for_the_silent(state: &Arc<IngressState>, node_id: &str, ttl: Duration) {
    let state = Arc::clone(state);
    let own = node_id.to_owned();
    let every = (ttl / 4).max(Duration::from_millis(250));
    tokio::spawn(async move {
        loop {
            tokio::time::sleep(every).await;
            let (gone, back) = state.look_for_the_silent().await;
            if !gone.is_empty() || !back.is_empty() {
                info!(node = %own, ?gone, ?back, "the cells of the tissue changed");
            }
        }
    });
}

/// Every `--tissue-share-ms` (thirty seconds by default; 0 turns it off) this cell takes
/// what the other cells learnt of the cells. Taken out of `serve` as it was.
fn keep_learning_from_the_others(
    args: &[String],
    state: &Arc<IngressState>,
    node_id: &str,
) -> CliResult {
    // What the other cells have learnt of the tissue's cells is read from them, again
    // and again: a tissue knows its cells whichever door it is asked through.
    let share_every = value(args, "--tissue-share-ms")
        .map(|raw| {
            raw.parse::<u64>()
                .map_err(|_| format!("--tissue-share-ms has to be a number, not {raw:?}"))
        })
        .transpose()?
        .unwrap_or(30_000);
    if share_every > 0 {
        let state = Arc::clone(state);
        let own = node_id.to_owned();
        tokio::spawn(async move {
            loop {
                tokio::time::sleep(Duration::from_millis(share_every)).await;
                let rows = state.learn_from_the_others().await;
                if rows > 0 {
                    info!(node = %own, rows = rows, "learnt of the cells from the other cells");
                }
            }
        });
    }
    Ok(())
}

/// The share of the processor that, taken by processes other than the tissue's, says
/// somebody is using the machine.
const HOST_IN_USE_ABOVE: f64 = 0.30;

/// How often the machine is looked at.
const HOST_LOOK_EVERY: Duration = Duration::from_secs(2);

/// The beginnings of the names of the tissue's own processes: what is not counted as
/// somebody else using the machine.
const OWN_PROCESSES: [&str; 2] = ["hecate-node", "llama-server"];

/// Looks at the machine every two seconds and tells the door when somebody other than the
/// tissue is using it (`--yield-to-host <share>`, 0.30 by default; `off` not to look).
fn give_way_to_the_host(args: &[String], state: &Arc<IngressState>) -> CliResult {
    let above = match value(args, "--yield-to-host") {
        Some("off") => return Ok(()),
        Some(raw) => raw
            .parse::<f64>()
            .ok()
            .filter(|share| (0.0..=1.0).contains(share))
            .ok_or_else(|| format!("--yield-to-host has to be `off` or in [0, 1], not {raw:?}"))?,
        None => HOST_IN_USE_ABOVE,
    };
    let state = Arc::clone(state);
    std::thread::spawn(move || {
        let mut sampler = HostSampler::new();
        // The first reading counts every process as idle: it is thrown away.
        let _ = sampler.cpu_of_the_others(&OWN_PROCESSES);
        // Two looks in a row: one burst of something else is not somebody using the machine.
        let mut before = false;
        loop {
            std::thread::sleep(HOST_LOOK_EVERY);
            let others = sampler.cpu_of_the_others(&OWN_PROCESSES);
            let now = others > above;
            state.the_machine_was_looked_at(others, now && before);
            before = now;
        }
    });
    Ok(())
}

/// The door of this cell over another kind of link (`--link`), and the link it prefers to
/// ask its peers through (`--prefer-link`). Taken out of `serve` as it was.
async fn open_the_links(
    args: &[String],
    state: &Arc<IngressState>,
    node_id: &str,
    ingress_port: Option<u16>,
) -> CliResult {
    // The door of this cell over another kind of link, and the link it prefers to ask
    // its peers through.
    if let Some(raw) = value(args, "--prefer-link") {
        link::prefer(link::Link::parse(raw)?);
    }
    if let Some(raw) = value(args, "--link") {
        let over = link::Link::parse(raw)?;
        let at: std::net::SocketAddr = match value(args, "--link-listen") {
            Some(address) => address
                .parse()
                .map_err(|_| format!("--link-listen has to be host:port, not {address:?}"))?,
            None => std::net::SocketAddr::from((
                [0, 0, 0, 0],
                ingress_port.unwrap_or(8080).saturating_add(1000),
            )),
        };
        let port = link::serve(over, at, Arc::clone(state)).await?;
        info!(node = %node_id, link = over.name(), port, "the door of this cell is open over a link too");
    }
    Ok(())
}

/// The listener and the connector of the data plane for the transport the operator
/// named (`--transport tcp|quic|udp`). `None` and `None` is TCP, which the worker opens
/// itself. Taken out of `serve` as it was.
type Transport = (
    Option<Arc<dyn mesh_worker_net::TransportListener>>,
    Option<Arc<dyn mesh_worker_net::TransportConnector>>,
);

/// See [`Transport`].
fn transport_of(
    args: &[String],
    listen: SocketAddr,
) -> Result<Transport, Box<dyn std::error::Error>> {
    // El transporte se resuelve **aquí**, en el camino de producción. Desde `v1.7.0` se inyecta un
    // *listener* de flujos; desde `v1.8.0` también el *connector* de salida, de modo que un nodo
    // recibe y reenvía por el mismo transporte.
    //
    // QUIC exige TLS 1.3 —no hay modo sin cifrar—, así que sin certificado no arranca y se dice
    // por qué. Inventar uno al vuelo sería cómodo y peligroso: un nodo que se autofirma no puede
    // ser autenticado por nadie.
    let mut listener: Option<Arc<dyn mesh_worker_net::TransportListener>> = None;
    let mut connector: Option<Arc<dyn mesh_worker_net::TransportConnector>> = None;
    match value(args, "--transport").unwrap_or("tcp") {
        "tcp" => {}
        "quic" => {
            let cert_path = value(args, "--quic-cert")
                .ok_or("--transport quic necesita --quic-cert (PEM con la cadena del servidor)")?;
            let key_path = value(args, "--quic-key")
                .ok_or("--transport quic necesita --quic-key (PEM de la clave privada)")?;
            let chain = leer_certificados(cert_path)?;
            let key = leer_clave(key_path)?;
            let server = mesh_worker_net::quic::server_config(chain.clone(), key)
                .map_err(|error| format!("configuración QUIC: {error}"))?;
            let quic = mesh_worker_net::quic::QuicListener::bind(listen, server)
                .map_err(|error| format!("bind QUIC en {listen}: {error}"))?;
            listener = Some(Arc::new(quic) as Arc<dyn mesh_worker_net::TransportListener>);

            // El conector confía **en el mismo certificado** que sirve este nodo. Es una decisión
            // consciente y limitada: sirve para que un nodo se hable consigo mismo y para
            // laboratorios de un solo certificado. En un clúster real cada nodo debe confiar en la
            // CA que firmó a sus pares, y eso pide una PKI que este repositorio no tiene. Se deja
            // escrito aquí en vez de dejar que parezca una verificación completa.
            let client = mesh_worker_net::quic::client_config(&chain)
                .map_err(|error| format!("configuración QUIC de salida: {error}"))?;
            let saliente = mesh_worker_net::quic::QuicConnector::new(
                "0.0.0.0:0".parse()?,
                client,
                value(args, "--quic-server-name").unwrap_or("localhost"),
            )
            .map_err(|error| format!("conector QUIC: {error}"))?;
            connector = Some(Arc::new(saliente) as Arc<dyn mesh_worker_net::TransportConnector>);
        }
        "udp" => {
            // UDP con fiabilidad propia: 9 bytes de cabecera y sin TLS. **No sustituye a QUIC**
            // —QUIC ya va sobre UDP y ya retransmite— sino que cubre el caso en que el MTU manda:
            // LoRa son 255 bytes por trama y el *handshake* de TLS no cabe en el presupuesto de un
            // ciclo de trabajo regulado al 1 %.
            //
            // Aviso que se imprime siempre: este transporte no cifra ni autentica.
            let mtu = match value(args, "--udp-mtu").unwrap_or("red") {
                "red" => mesh_worker_net::udp::Mtu::Red,
                "lora" => mesh_worker_net::udp::Mtu::LoRa,
                otro => mesh_worker_net::udp::Mtu::Propio(
                    otro.parse()
                        .map_err(|_| format!("--udp-mtu inválido: {otro} (red, lora o bytes)"))?,
                ),
            };
            let escucha = mesh_worker_net::udp::UdpListener::bind(listen, mtu)
                .map_err(|error| format!("bind UDP en {listen}: {error}"))?;
            listener = Some(Arc::new(escucha) as Arc<dyn mesh_worker_net::TransportListener>);
            let saliente = mesh_worker_net::udp::UdpConnector::new(
                mtu,
                std::time::Duration::from_millis(
                    value(args, "--udp-ack-ms")
                        .map(|raw| {
                            raw.parse::<u64>()
                                .map_err(|_| "--udp-ack-ms inválido".to_owned())
                        })
                        .transpose()?
                        .unwrap_or(200),
                ),
                5,
            );
            connector = Some(Arc::new(saliente) as Arc<dyn mesh_worker_net::TransportConnector>);
            tracing::warn!(
                node = %value(args, "--node-id").unwrap_or("hecate-node"),
                "transporte UDP activo: NO cifra ni autentica; úsalo en un segmento de laboratorio \
                 o por encima de una capa que ya cifre"
            );
        }
        otro => {
            return Err(
                format!("--transport desconocido: {otro} (implementados: tcp, quic, udp)").into(),
            );
        }
    }
    Ok((listener, connector))
}

/// What the seeds of the command line declare: where each one is, and what was said of
/// each as a peer.
struct DeclaredSeeds {
    /// Where every seed is (`node`, `scheme://host:port`), to ask each who it is.
    to_meet: Vec<(String, String)>,
    /// The skill declared for a peer.
    skills: BTreeMap<String, mesh_router::SkillTag>,
    /// The role declared for a peer.
    roles: BTreeMap<String, mesh_router::tissue::CellRole>,
    /// What a peer was declared to read besides text.
    modalities: BTreeMap<String, Vec<String>>,
}

/// Puts every seed (`--ingress-seed`) into the registry of peers and collects what was
/// declared of each. Taken out of `serve` as it was.
fn declare_the_seeds(
    args: &[String],
    node_registry: &NodeRegistry,
) -> Result<DeclaredSeeds, Box<dyn std::error::Error>> {
    let mut peer_skills: BTreeMap<String, mesh_router::SkillTag> = BTreeMap::new();
    let mut peer_roles: BTreeMap<String, mesh_router::tissue::CellRole> = BTreeMap::new();
    let mut peer_modalities: BTreeMap<String, Vec<String>> = BTreeMap::new();
    // Where every seed is, to ask each cell who it is once this node can be asked itself.
    let mut seeds_to_meet: Vec<(String, String)> = Vec::new();
    for seed in parse_seeds(args)? {
        seeds_to_meet.push((
            seed.node_id.clone(),
            format!(
                "{}://{}:{}",
                if seed.tls { "https" } else { "http" },
                seed.host,
                seed.port
            ),
        ));
        let mut capacities = BTreeMap::new();
        capacities.insert(ingress::INGRESS_PORT_KEY.to_owned(), f64::from(seed.port));
        if seed.tls {
            capacities.insert(ingress::INGRESS_TLS_KEY.to_owned(), 1.0);
        }
        // La latencia declarada entra por la misma puerta que la de mDNS —el mapa de
        // capacidades—, así que `build_registry` la ve sin una vía nueva y sin saber de dónde
        // vino. Es **declarada**: el registro de expertos la marca como tal y `/health` no la
        // publica como medición.
        if let Some(ms) = seed.declared_latency_ms {
            capacities.insert(ingress::PEER_LATENCY_KEY.to_owned(), ms);
        }
        let mut node = DiscoveredNode::new(seed.node_id.clone(), seed.host, seed.port, capacities);
        "seed".clone_into(&mut node.source);
        node.local_models = seed.model.into_iter().collect();
        node_registry.upsert(node)?;
        if let Some(role) = seed.role {
            peer_roles.insert(seed.node_id.clone(), role);
        }
        if let Some(modalities) = seed.modalities {
            peer_modalities.insert(seed.node_id.clone(), modalities);
        }
        if let Some(skill) = seed.skill {
            peer_skills.insert(seed.node_id, mesh_router::SkillTag::new(skill));
        }
    }
    Ok(DeclaredSeeds {
        to_meet: seeds_to_meet,
        skills: peer_skills,
        roles: peer_roles,
        modalities: peer_modalities,
    })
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
    fn the_commands_of_the_earlier_design_say_they_are_deprecated_and_no_other_does() {
        // The twelve the help lists under the heading of the earlier design, by name: one
        // dropped from the list would otherwise say nothing and no test would see it.
        assert_eq!(
            super::OF_THE_EARLIER_DESIGN,
            [
                "orchestrate",
                "plan",
                "swarm",
                "swarm-sim",
                "swarm-live",
                "fine",
                "halda",
                "speculative",
                "moe",
                "zoo",
                "probe",
                "bench"
            ]
        );
        for command in super::OF_THE_EARLIER_DESIGN {
            let said = super::deprecated_of_the_earlier_design(command)
                .unwrap_or_else(|| panic!("`{command}` SAYS NOTHING"));
            assert!(said.contains(&format!("`{command}`")), "{said}");
            assert!(
                said.contains("deprecated") && said.contains("5.0"),
                "{said}"
            );
        }
        for command in [
            "up",
            "check",
            "token",
            "serve",
            "ask",
            "tissue",
            "leave",
            "teach",
            "profile",
            "goose",
            "guard",
            "bench-engine",
            "--version",
            "--help",
            "swarm-",
            "plans",
            "",
        ] {
            assert_eq!(
                super::deprecated_of_the_earlier_design(command),
                None,
                "`{command}` is of the product and is CALLED DEPRECATED"
            );
        }
    }

    #[test]
    fn a_handler_cell_declares_what_it_reads_and_answers_by_its_type() {
        use mesh_router::tissue::{ACTION, MASK, VECTOR, VISION};
        let nothing: [&str; 0] = [];
        let of = |endpoint: &str| kinds_of_a_handler_cell(Some("py_torch"), Some(endpoint));
        assert_eq!(of("http://127.0.0.1:8791/SAM"), [MASK, VISION]);
        assert_eq!(of("http://127.0.0.1:8791/LAM/"), [ACTION, VISION]);
        assert_eq!(of("http://127.0.0.1:8791/LCM"), [VECTOR]);
        assert_eq!(
            kinds_of_a_handler_cell(Some("py_torch"), None),
            [VECTOR],
            "the default endpoint names the concept type"
        );
        assert_eq!(of("http://127.0.0.1:8791/other"), nothing);
        assert_eq!(
            kinds_of_a_handler_cell(Some("llama_cpp"), Some("http://127.0.0.1:8080/SAM")),
            nothing,
            "an engine that writes text declares nothing, whatever its address ends in"
        );
        assert_eq!(kinds_of_a_handler_cell(None, None), nothing);
    }

    #[test]
    fn a_node_only_the_machine_can_reach_is_not_announced_on_the_network() {
        let at = |raw: &str| Some(raw.parse::<SocketAddr>().expect("address"));
        assert!(!reachable_from_the_network(at("127.0.0.1:8080")));
        assert!(!reachable_from_the_network(at("[::1]:8080")));
        assert!(reachable_from_the_network(at("0.0.0.0:8080")));
        assert!(reachable_from_the_network(at("192.168.1.20:8080")));
        assert!(
            reachable_from_the_network(None),
            "a worker without an ingress is announced as before: its frames port is its own matter"
        );
    }

    #[test]
    fn a_node_that_listens_everywhere_publishes_where_it_can_be_reached() {
        let everywhere: SocketAddr = "0.0.0.0:17010".parse().expect("address");
        let lan: IpAddr = "192.168.1.20".parse().expect("address");
        assert_eq!(
            advertised_host_from(&everywhere, Some(lan)),
            "192.168.1.20",
            "DEFECT REPRODUCED if this is 127.0.0.1: a node on every interface told its peers \
             to call loopback"
        );
        assert_eq!(advertised_host_from(&everywhere, None), "127.0.0.1");
        let fixed: SocketAddr = "10.0.0.7:17010".parse().expect("address");
        assert_eq!(advertised_host_from(&fixed, Some(lan)), "10.0.0.7");
        let local: SocketAddr = "127.0.0.1:17010".parse().expect("address");
        assert_eq!(
            advertised_host_from(&local, Some(lan)),
            "127.0.0.1",
            "a node told to listen on loopback is not published on the network"
        );
        // Whatever the machine has, the lookup never returns an address nobody can call.
        if let Some(found) = lan_address() {
            assert!(!found.is_loopback() && !found.is_unspecified(), "{found}");
        }
    }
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
    fn una_semilla_sin_modelo_no_declara_modelo() {
        // El fallo que esta prueba fija: rellenar el modelo del par con el del nodo local
        // hacía que el router le enrutara peticiones de un modelo que no sirve, y el
        // resultado era un 404 en el par. Un par sin modelo declarado se registra pero no
        // recibe reenvíos.
        let args = vec![
            "--ingress-seed".to_owned(),
            "nodo-b=http://127.0.0.1:18081".to_owned(),
        ];
        let seeds = parse_seeds(&args).expect("semilla válida");
        assert_eq!(seeds.len(), 1);
        assert_eq!(seeds[0].node_id, "nodo-b");
        assert_eq!(seeds[0].host, "127.0.0.1");
        assert_eq!(seeds[0].port, 18081);
        assert_eq!(seeds[0].model, None, "el modelo del par no se inventa");
    }

    #[test]
    fn una_semilla_con_modelo_lo_declara() {
        let args = vec![
            "--ingress-seed".to_owned(),
            "nodo-b=http://127.0.0.1:18081,ncm-code".to_owned(),
        ];
        let seeds = parse_seeds(&args).expect("semilla válida");
        assert_eq!(seeds[0].model.as_deref(), Some("ncm-code"));
    }

    #[test]
    fn una_semilla_mal_formada_se_rechaza() {
        assert!(parse_seeds(&["--ingress-seed".to_owned(), "sin-igual".to_owned()]).is_err());
        assert!(parse_seeds(&["--ingress-seed".to_owned(), "=http://x".to_owned()]).is_err());
        // Until prompt 102-bis an `https://` seed was refused: the client could not speak
        // TLS. It can now, and the seed carries the scheme of the peer (D3).
        let cifrada = parse_seeds(&["--ingress-seed".to_owned(), "a=https://x:8443".to_owned()])
            .expect("una semilla https es valida");
        assert!(cifrada[0].tls);
        assert_eq!((cifrada[0].host.as_str(), cifrada[0].port), ("x", 8443));
        let clara = parse_seeds(&["--ingress-seed".to_owned(), "a=http://x:8080".to_owned()])
            .expect("una semilla http es valida");
        assert!(!clara[0].tls);
        assert!(parse_seeds(&["--ingress-seed".to_owned(), "a=ftp://x".to_owned()]).is_err());
        assert!(parse_seeds(&["--ingress-seed".to_owned()]).is_err());
    }

    /// Atajo de las pruebas de semilla: una sola `--ingress-seed` con ese valor.
    fn semilla(raw: &str) -> Result<IngressSeed, String> {
        let args = vec!["--ingress-seed".to_owned(), raw.to_owned()];
        parse_seeds(&args).map(|mut seeds| seeds.remove(0))
    }

    #[test]
    fn el_agregador_por_omision_es_first_y_no_vote() {
        // Fija la decisión, no el gusto: sin `--skill-aggregate` no se agrega, se devuelve lo
        // primero que llegue. Cambiar esto sin querer cambiaría la latencia de todo el que
        // reclute especialistas, así que el valor vive en una función y aquí se comprueba.
        assert_eq!(default_skill_aggregate(), ingress::SkillAggregation::First);
        assert_ne!(
            default_skill_aggregate(),
            ingress::SkillAggregation::Vote,
            "`vote` está medido como peor que no agregar (divergencias, fila 24)"
        );
    }

    #[test]
    fn una_semilla_admite_skill_y_latencia_en_cualquier_orden() {
        // Los dos campos nuevos de la `v3.4.0`. El orden es libre porque el parser clasifica los
        // campos por clave, no por posición: así una semilla escrita de memoria no falla por un
        // detalle que no significa nada.
        let directa = semilla("nodo-b=http://127.0.0.1:18081,ncm-math,skill:math,latencia:15")
            .expect("semilla con skill y latencia");
        assert_eq!(directa.model.as_deref(), Some("ncm-math"));
        assert_eq!(directa.skill.as_deref(), Some("math"));
        assert_eq!(directa.declared_latency_ms, Some(15.0));

        let invertida = semilla("nodo-b=http://127.0.0.1:18081,latencia:15,skill:math,ncm-math")
            .expect("el orden de los campos no importa");
        assert_eq!(invertida.model.as_deref(), Some("ncm-math"));
        assert_eq!(invertida.skill.as_deref(), Some("math"));
        assert_eq!(invertida.declared_latency_ms, Some(15.0));
    }

    #[test]
    fn una_semilla_sin_skill_ni_latencia_los_deja_vacios_y_no_inventa_cero() {
        // Un cero de latencia declarado significaría «instantáneo», que es una afirmación; `None`
        // significa «no lo sé», que es la verdad. El router aplica `UNKNOWN_PEER_LATENCY_MS`.
        let par = semilla("nodo-b=http://127.0.0.1:18081,ncm-code").expect("semilla");
        assert_eq!(par.skill, None);
        assert_eq!(
            par.declared_latency_ms, None,
            "no se declara latencia por omisión"
        );
    }

    #[test]
    fn una_semilla_admite_latencia_fraccionaria_y_el_alias_en_ingles() {
        let par = semilla("nodo-b=http://127.0.0.1:18081,latency:2.5").expect("semilla");
        assert_eq!(par.declared_latency_ms, Some(2.5));
        assert_eq!(
            par.model, None,
            "una clave conocida no se confunde con el modelo"
        );
    }

    #[test]
    fn una_semilla_con_un_campo_desconocido_se_rechaza_con_su_nombre() {
        // La trampa que esto evita: `skill=math` (con `=` en vez de `:`) se leería como un
        // *modelo* llamado `skill=math`, el par no enrutaría nunca y el síntoma aparecería en un
        // `404` lejos del arranque. Mejor fallar al arrancar y decir qué clave sobra.
        let error = semilla("nodo-b=http://127.0.0.1:18081,ncm-math,skill=math")
            .expect_err("un campo desconocido tiene que fallar");
        assert!(
            error.contains("skill"),
            "el error tiene que nombrar el campo: {error}"
        );

        assert!(semilla("nodo-b=http://127.0.0.1:18081,latencia:mucho").is_err());
        assert!(
            semilla("nodo-b=http://127.0.0.1:18081,latencia:-5").is_err(),
            "una latencia negativa no es una latencia"
        );
        assert!(semilla("nodo-b=http://127.0.0.1:18081,skill:").is_err());
        assert!(
            semilla("nodo-b=http://127.0.0.1:18081,ncm-a,ncm-b").is_err(),
            "dos modelos en la misma semilla es una errata, no una configuración"
        );
        assert!(semilla("nodo-b=http://127.0.0.1:18081,").is_err());
    }

    #[test]
    fn parsea_skills_declaradas() {
        let args = vec![
            "--skill".to_owned(),
            "ncm-code=code".to_owned(),
            "--skill".to_owned(),
            "ncm-chat=chat".to_owned(),
        ];
        let skills = parse_skills(&args).expect("skills válidas");
        assert_eq!(skills.len(), 2);
        assert_eq!(
            skills.get("ncm-code").map(mesh_router::SkillTag::as_str),
            Some("code")
        );
    }

    #[test]
    fn sin_flag_no_hay_skills_declaradas() {
        // Es el caso que garantiza que activar la clasificación no cambia el comportamiento
        // por defecto: sin `--skill`, todo experto es de propósito general.
        assert!(parse_skills(&[]).expect("vacío válido").is_empty());
    }

    #[test]
    fn una_skill_mal_formada_se_rechaza() {
        assert!(parse_skills(&["--skill".to_owned(), "sin-igual".to_owned()]).is_err());
        assert!(parse_skills(&["--skill".to_owned(), "=code".to_owned()]).is_err());
        assert!(parse_skills(&["--skill".to_owned(), "modelo=".to_owned()]).is_err());
        assert!(parse_skills(&["--skill".to_owned()]).is_err());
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
        assert_eq!(table[&7][0].port(), 8001);
        assert!(parse_route(&["--route".to_owned()]).is_err());
        assert!(parse_route(&["--route".to_owned(), "sin-igual".to_owned()]).is_err());
    }

    #[test]
    fn repetir_la_misma_capa_declara_alternativas_en_orden() {
        // La forma de declarar la opción B2 del ADR 0022 desde la línea de órdenes: la primera
        // dirección es la que se prueba primero y las demás son alternativas.
        let args: Vec<String> = vec![
            "--route".to_owned(),
            "12=127.0.0.1:9001".to_owned(),
            "--route".to_owned(),
            "12=127.0.0.1:9002".to_owned(),
            "--route".to_owned(),
            "12=127.0.0.1:9001".to_owned(),
        ];
        let table = parse_route(&args).expect("válido");
        let destinos = &table[&12];
        assert_eq!(destinos.len(), 2, "la repetida no se duplica: {destinos:?}");
        assert_eq!(
            destinos[0].port(),
            9001,
            "el orden de la línea de órdenes manda"
        );
        assert_eq!(destinos[1].port(), 9002);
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
