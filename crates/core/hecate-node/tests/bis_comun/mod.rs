//! Shared plumbing for the tests of prompt 101-bis.
//!
//! `ingress` is a module of the **binary**, not of the library, so nothing here can build an
//! `IngressState` in process or inject an evaluator. Every test drives the real `hecate-node serve`
//! and observes it from outside: over HTTP, and through a fake sidecar that logs every trip.
//!
//! The fake sidecar speaks the binary protocol of `scripts/embedding_judge_sidecar.py` with the
//! Python standard library only. It loads no model and generates nothing.

#![allow(dead_code, clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// Environment variables a node may read to find and bound the judge's sidecar.
///
/// Two implementations of the same seam exist and were written without seeing each other: the
/// reference of prompt 101-bis (`HECATE_JUEZ_*`, now a patch outside this branch) and round
/// 101's (`HECATE_JUDGE_*`). The tests set **both** families, so that they measure whichever
/// implementation the tree under test has. The base commit has neither: there the node ignores
/// all of them, and the tests that need the fake sidecar say so in their failure.
pub const VARIABLE_SCRIPT: &str = "HECATE_JUEZ_SCRIPT";
pub const VARIABLE_PYTHON: &str = "HECATE_JUEZ_PYTHON";
pub const VARIABLE_PLAZO_MS: &str = "HECATE_JUEZ_PLAZO_MS";
/// Round 101's names for the script and the interpreter. It has no variable for the deadline:
/// its read deadline is the constant `PLAZO_LECTURA_S = 30`.
pub const VARIABLE_SCRIPT_101: &str = "HECATE_JUDGE_SIDECAR";
pub const VARIABLE_PYTHON_101: &str = "HECATE_JUDGE_PYTHON";
/// Every variable above, for the code that sets or clears them all.
pub const VARIABLES_DEL_JUEZ: [&str; 5] = [
    VARIABLE_SCRIPT,
    VARIABLE_PYTHON,
    VARIABLE_PLAZO_MS,
    VARIABLE_SCRIPT_101,
    VARIABLE_PYTHON_101,
];

/// Environment variables only the **fake** reads.
pub const FALSO_MODO: &str = "BIS_SIDECAR_MODO";
pub const FALSO_REGISTRO: &str = "BIS_SIDECAR_REGISTRO";

/// The fake sidecar.
///
/// * `BIS_SIDECAR_MODO=mudo` — passes the health check, then never answers a scoring request. It
///   blocks on its own stdin, so it still dies with the node and leaves no orphan behind.
/// * `BIS_SIDECAR_MODO=contesta` — answers every pair with `0.75`.
/// * `BIS_SIDECAR_REGISTRO=<file>` — appends one line per scoring request **received**, before
///   answering or going mute. That file is the trip counter of the tests.
const FALSO: &str = r#"
import os, struct, sys
MODO = os.environ.get("BIS_SIDECAR_MODO", "contesta")
REGISTRO = os.environ.get("BIS_SIDECAR_REGISTRO")
ent, sal = sys.stdin.buffer, sys.stdout.buffer
def leer(n):
    datos = ent.read(n)
    if len(datos) < n:
        sys.exit(0)
    return datos
def contestar(cuerpo):
    sal.write(bytes([0]) + struct.pack(">I", len(cuerpo)) + cuerpo)
    sal.flush()
while True:
    op = leer(1)[0]
    if op == 0:
        break
    if op == 1:
        contestar(b"falso")
    if op == 2:
        n = struct.unpack(">I", leer(4))[0]
        for _ in range(2 * n):
            leer(struct.unpack(">I", leer(4))[0])
        if REGISTRO:
            with open(REGISTRO, "a", encoding="utf-8") as registro:
                registro.write(f"{n}\n")
        if MODO == "mudo":
            ent.read()
            sys.exit(0)
        contestar(struct.pack(">I", n) + b"".join(struct.pack(">d", 0.75) for _ in range(n)))
"#;

/// A fresh temporary directory for one test.
pub fn directorio(nombre: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("hecate-bis-{nombre}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("temporary directory");
    dir
}

/// Writes the fake sidecar into `directorio` and returns its path.
pub fn escribir_falso(directorio: &Path) -> PathBuf {
    let script = directorio.join("sidecar_falso.py");
    std::fs::write(&script, FALSO).expect("write the fake sidecar");
    script
}

/// The interpreter for the fake: `HECATE_JUEZ_PYTHON` if set, otherwise `python` on `PATH`.
///
/// The test **fails** without one instead of skipping (R9): a hang test that silently does not
/// run is the defect R198 exists to prevent.
pub fn python() -> PathBuf {
    let elegido =
        std::env::var_os(VARIABLE_PYTHON).map_or_else(|| PathBuf::from("python"), PathBuf::from);
    let responde = Command::new(&elegido)
        .arg("--version")
        .output()
        .is_ok_and(|salida| salida.status.success());
    assert!(
        responde,
        "this test needs a Python interpreter (standard library only): set {VARIABLE_PYTHON} or \
         put `python` on PATH"
    );
    elegido
}

/// Lines the fake wrote to its log: one per scoring request that reached the sidecar.
pub fn viajes(registro: &Path) -> usize {
    std::fs::read_to_string(registro).map_or(0, |texto| {
        texto.lines().filter(|l| !l.trim().is_empty()).count()
    })
}

/// The environment that points a node at the fake sidecar.
pub fn entorno_del_falso(
    script: &Path,
    modo: &str,
    registro: &Path,
    plazo_ms: u64,
) -> Vec<(String, String)> {
    vec![
        (VARIABLE_SCRIPT.to_owned(), script.display().to_string()),
        (VARIABLE_PYTHON.to_owned(), python().display().to_string()),
        (VARIABLE_SCRIPT_101.to_owned(), script.display().to_string()),
        (
            VARIABLE_PYTHON_101.to_owned(),
            python().display().to_string(),
        ),
        (VARIABLE_PLAZO_MS.to_owned(), plazo_ms.to_string()),
        (FALSO_MODO.to_owned(), modo.to_owned()),
        (FALSO_REGISTRO.to_owned(), registro.display().to_string()),
    ]
}

/// A `hecate-node serve`, killed when the test ends even if it fails.
pub struct Nodo {
    child: Child,
    pub ingress: SocketAddr,
    /// The address the node was told to listen on for the pipeline of earlier phases. A cell
    /// of the tissue declares it and opens nothing there.
    pub listen: SocketAddr,
}

impl Nodo {
    /// Whether the process has ended by itself.
    pub fn ha_salido(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(Some(_)))
    }
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Starts a node on the mock backend with an HTTP ingress.
pub async fn arrancar(
    node_id: &str,
    modelo: &str,
    extra: &[&str],
    entorno: &[(String, String)],
) -> Nodo {
    let mut banderas = vec!["--mock-backend"];
    banderas.extend_from_slice(extra);
    arrancar_sin_motor(node_id, modelo, &banderas, entorno).await
}

/// Starts a node **without** choosing its backend: the caller passes `--backend` in `extra`.
pub async fn arrancar_sin_motor(
    node_id: &str,
    modelo: &str,
    extra: &[&str],
    entorno: &[(String, String)],
) -> Nodo {
    match intentar_arrancar(node_id, modelo, extra, entorno).await {
        Ok(nodo) => nodo,
        Err(motivo) => panic!("the node `{node_id}` did not start: {motivo}"),
    }
}

/// As [`arrancar_sin_motor`], returning what the node wrote on stderr when it refuses to start.
///
/// A node that rejects its own configuration exits with a reason. A test of that refusal needs
/// the reason, not a panic.
pub async fn intentar_arrancar(
    node_id: &str,
    modelo: &str,
    extra: &[&str],
    entorno: &[(String, String)],
) -> Result<Nodo, String> {
    // The address is this helper's choice, so a node that could not open it is started
    // again at another: seen on a board, one start in some thousand found its port taken
    // for an instant (a port given to one test is tried open by the helper of another
    // thread, and a process being started beside it holds a copy of that until it runs).
    // A node that refuses for any other reason is not started again.
    let mut last = String::new();
    for _ in 0..3 {
        match intentar_arrancar_en(node_id, modelo, direccion_libre(), extra, entorno).await {
            Err(why) if why.contains("could not be opened") => last = why,
            other => return other,
        }
    }
    Err(last)
}

/// An address of this machine nobody listens on: where a node of a test is told to open its
/// door, when the test has to know the address before the node starts.
pub fn direccion_libre() -> SocketAddr {
    format!("127.0.0.1:{}", mesh_worker_net::testing::free_port())
        .parse()
        .expect("address")
}

/// As [`intentar_arrancar`], with the door at an address the caller chose: two nodes that
/// name each other as seeds, or a node started again where it was.
pub async fn intentar_arrancar_en(
    node_id: &str,
    modelo: &str,
    ingress: SocketAddr,
    extra: &[&str],
    entorno: &[(String, String)],
) -> Result<Nodo, String> {
    let listen: SocketAddr = direccion_libre();
    let mut comando = Command::new(env!("CARGO_BIN_EXE_hecate-node"));
    comando
        .arg("serve")
        .arg("--node-id")
        .arg(node_id)
        .arg("--model")
        .arg(modelo)
        .arg("--listen")
        .arg(listen.to_string())
        .arg("--ingress")
        .arg(ingress.to_string())
        // No `--layers`: these nodes are cells of the tissue, and a cell starts no worker of
        // the tensor pipeline. A test of that pipeline passes `--layers` in `extra`.
        .arg("--no-guard")
        .arg("--no-discovery")
        .args(extra)
        .stdout(Stdio::null())
        .stderr(Stdio::piped());
    // A node of the test never inherits the developer's judge configuration.
    for variable in VARIABLES_DEL_JUEZ {
        comando.env_remove(variable);
    }
    for (clave, valor) in entorno {
        comando.env(clave, valor);
    }
    // Owned by `Nodo` from the first instant: its `Drop` kills and waits, also if the wait below
    // panics.
    let mut nodo = Nodo {
        child: comando.spawn().expect("start hecate-node serve"),
        ingress,
        listen,
    };
    // stderr is drained on a thread of its own: a node that logs more than a pipe holds would
    // otherwise block on its own log. What it wrote is only read if it never listens.
    let escrito = std::sync::Arc::new(std::sync::Mutex::new(Vec::new()));
    if let Some(mut errores) = nodo.child.stderr.take() {
        let destino = std::sync::Arc::clone(&escrito);
        std::thread::spawn(move || {
            use std::io::Read;
            let mut trozo = [0_u8; 4096];
            while let Ok(leido) = errores.read(&mut trozo) {
                if leido == 0 {
                    break;
                }
                if let Ok(mut guardado) = destino.lock() {
                    guardado.extend_from_slice(&trozo[..leido]);
                }
            }
        });
    }
    for _ in 0..600 {
        // Whether the node is still there is looked at **first**. The door is a port that was
        // free a moment ago, and a node of another test running beside this one can have
        // taken it: a node that refused its flags and exited was then held to have started,
        // because somebody answered at its address (seen once on a slow machine, the whole
        // workspace under test). This narrows it and does not close it: a node still alive
        // at both looks, whose port another **node** took, is still held to have started.
        // Closing that needs the node to say who it is at its door with something of this
        // launch.
        if let Ok(Some(salida)) = nodo.child.try_wait() {
            // Give the reader a moment to take the last lines.
            tokio::time::sleep(Duration::from_millis(100)).await;
            let texto = escrito
                .lock()
                .map(|guardado| String::from_utf8_lossy(&guardado).into_owned())
                .unwrap_or_default();
            return Err(format!("it exited with {salida}: {}", texto.trim()));
        }
        // The door is held open when it **answers a request**, and not when something
        // accepts a connection there. Two things accept one without being the node: on
        // Linux a connect to a free port of the range the system hands out can be given
        // that very port as its own; and another test of this file, looking for a free
        // port, holds a listener for an instant on a port the system may hand out twice
        // while this node has not yet taken it. The helper then returned before the node
        // listened and the first request was refused: 4 runs of 73 on a board, any test.
        let answered = pedir(ingress, "GET", "/health", None, Duration::from_secs(2))
            .await
            .is_some();
        if answered {
            // It answered; if the node went in between, it was not the node that answered.
            if let Ok(Some(salida)) = nodo.child.try_wait() {
                return Err(format!("it exited with {salida} and its door is another's"));
            }
            return Ok(nodo);
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    Err(format!("the ingress {ingress} never accepted a connection"))
}

/// One raw HTTP/1.1 request. `None` when the node did not answer within `plazo`.
///
/// Returning `None` instead of panicking is the point: the tests of this round assert on whether
/// the node **answers at all**.
pub async fn pedir(
    direccion: SocketAddr,
    metodo: &str,
    ruta: &str,
    cuerpo: Option<&str>,
    plazo: Duration,
) -> Option<(u16, String)> {
    let trabajo = async {
        let mut flujo = tokio::net::TcpStream::connect(direccion).await.ok()?;
        let cuerpo = cuerpo.unwrap_or("");
        let peticion = format!(
            "{metodo} {ruta} HTTP/1.1\r\nHost: {direccion}\r\nContent-Length: {}\r\n\
             Content-Type: application/json\r\nConnection: close\r\n\r\n{cuerpo}",
            cuerpo.len()
        );
        flujo.write_all(peticion.as_bytes()).await.ok()?;
        let mut buffer = Vec::new();
        let mut trozo = [0u8; 8192];
        loop {
            let leido = flujo.read(&mut trozo).await.ok()?;
            if leido == 0 {
                break;
            }
            buffer.extend_from_slice(&trozo[..leido]);
        }
        let texto = String::from_utf8_lossy(&buffer).into_owned();
        let (cabeceras, cuerpo) = texto.split_once("\r\n\r\n")?;
        let estado: u16 = cabeceras.split_whitespace().nth(1)?.parse().ok()?;
        Some((estado, cuerpo.to_owned()))
    };
    tokio::time::timeout(plazo, trabajo).await.ok().flatten()
}

/// `POST /v1/completions` with the given JSON body.
pub async fn completar(
    direccion: SocketAddr,
    cuerpo: &serde_json::Value,
    plazo: Duration,
) -> Option<(u16, serde_json::Value)> {
    let (estado, texto) = pedir(
        direccion,
        "POST",
        "/v1/completions",
        Some(&cuerpo.to_string()),
        plazo,
    )
    .await?;
    Some((estado, serde_json::from_str(&texto).unwrap_or_default()))
}

/// `GET /health`, parsed.
pub async fn salud(direccion: SocketAddr, plazo: Duration) -> Option<(u16, serde_json::Value)> {
    let (estado, texto) = pedir(direccion, "GET", "/health", None, plazo).await?;
    Some((estado, serde_json::from_str(&texto).unwrap_or_default()))
}

/// A prompt **of the bank**: the only kind for which the trait looks up a reference and therefore
/// the only kind that reaches the sidecar.
pub fn prompt_del_banco(indice: usize) -> &'static str {
    hecate_node::benchmark_quality::TAREAS[indice].prompt
}

/// What a fake HTTP server saw: `(method, path, body)` of every request, in order of arrival.
pub type Vistas = std::sync::Arc<std::sync::Mutex<Vec<(String, String, String)>>>;

/// A fake HTTP peer or engine: it records every request and answers `200` with one JSON object
/// that satisfies every dialect the node speaks to it (its own ingress, `llama.cpp` and chat).
pub struct ServidorFalso {
    pub direccion: SocketAddr,
    pub vistas: Vistas,
    soltar: tokio::sync::watch::Sender<bool>,
}

impl ServidorFalso {
    /// Lets every held `POST` answer, now and from now on.
    pub fn soltar(&self) {
        let _ = self.soltar.send(true);
    }

    /// Holds every `POST` that arrives from now on, until [`Self::soltar`]: a cell that was
    /// answering and has become slow.
    pub fn retener(&self) {
        let _ = self.soltar.send(false);
    }

    /// The bodies of the `POST`s received on `ruta`.
    pub fn cuerpos(&self, ruta: &str) -> Vec<serde_json::Value> {
        self.vistas
            .lock()
            .expect("lock")
            .iter()
            .filter(|(metodo, camino, _)| metodo == "POST" && camino == ruta)
            .filter_map(|(_, _, cuerpo)| serde_json::from_str(cuerpo).ok())
            .collect()
    }
}

/// Starts the fake. With `retener` every `POST` is held until [`ServidorFalso::soltar`].
pub async fn servidor_falso(nombre: &'static str, retener: bool) -> ServidorFalso {
    servidor_falso_que_contesta(nombre, retener, "ok".to_owned()).await
}

/// As [`servidor_falso`], answering every completion with `texto`: the test chooses what the
/// "peer" said, and therefore what the judge of the node under test has to score.
pub async fn servidor_falso_que_contesta(
    nombre: &'static str,
    retener: bool,
    texto: String,
) -> ServidorFalso {
    servidor_falso_programable(
        retener,
        std::sync::Arc::new(move |_, _| {
            serde_json::json!({
                "status": "ok",
                "content": texto,
                "choices": [{ "message": { "content": texto } }],
                "text": texto,
                "backend": "mock",
                "model_id": "ncm-remoto",
                "served_by": nombre,
                "served_by_local": true,
                "mode": "normal",
                "expert": nombre,
                "estimated_latency_ms": 1.0,
                "latency_ms": 1.0,
                "tokens": 1,
                "forwarded": false,
                "routing_note": "fake",
            })
        }),
    )
    .await
}

/// What a programmable fake answers: a function of the path and the body of the request.
pub type Respondedor = std::sync::Arc<dyn Fn(&str, &str) -> serde_json::Value + Send + Sync>;

/// The fake in its general form: every request is recorded and answered `200` with whatever
/// `respondedor(path, body)` returns. A test that needs the "engine" to say different things to
/// different prompts —different log-probabilities, say— writes that function.
pub async fn servidor_falso_programable(retener: bool, respondedor: Respondedor) -> ServidorFalso {
    let escucha = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind the fake server");
    let direccion = escucha.local_addr().expect("address of the fake server");
    let vistas: Vistas = std::sync::Arc::default();
    let (soltar, suelto) = tokio::sync::watch::channel(!retener);
    let registro = std::sync::Arc::clone(&vistas);
    tokio::spawn(async move {
        loop {
            let Ok((mut flujo, _)) = escucha.accept().await else {
                return;
            };
            let registro = std::sync::Arc::clone(&registro);
            let mut suelto = suelto.clone();
            let respondedor = std::sync::Arc::clone(&respondedor);
            tokio::spawn(async move {
                let mut buffer = Vec::new();
                let mut trozo = [0u8; 8192];
                let (cabeceras, mut cuerpo) = loop {
                    let Ok(leido) = flujo.read(&mut trozo).await else {
                        return;
                    };
                    if leido == 0 {
                        return;
                    }
                    buffer.extend_from_slice(&trozo[..leido]);
                    if let Some(fin) = buffer.windows(4).position(|v| v == b"\r\n\r\n") {
                        let cabeceras = String::from_utf8_lossy(&buffer[..fin]).into_owned();
                        break (cabeceras, buffer[fin + 4..].to_vec());
                    }
                };
                let largo = cabeceras
                    .lines()
                    .filter_map(|linea| linea.split_once(':'))
                    .find(|(clave, _)| clave.eq_ignore_ascii_case("content-length"))
                    .and_then(|(_, valor)| valor.trim().parse::<usize>().ok())
                    .unwrap_or(0);
                while cuerpo.len() < largo {
                    let Ok(leido) = flujo.read(&mut trozo).await else {
                        return;
                    };
                    if leido == 0 {
                        break;
                    }
                    cuerpo.extend_from_slice(&trozo[..leido]);
                }
                let mut primera = cabeceras.lines().next().unwrap_or("").split_whitespace();
                let metodo = primera.next().unwrap_or("").to_owned();
                let ruta = primera.next().unwrap_or("").to_owned();
                let ruta_pedida = ruta.clone();
                let cuerpo_pedido = String::from_utf8_lossy(&cuerpo).into_owned();
                registro
                    .lock()
                    .expect("lock")
                    .push((metodo.clone(), ruta, cuerpo_pedido.clone()));
                if metodo == "POST" {
                    // Held until released. If the node gives up first, the write below fails and
                    // that is fine.
                    let _ = suelto.wait_for(|listo| *listo).await;
                }
                let respuesta = respondedor(&ruta_pedida, &cuerpo_pedido).to_string();
                let crudo = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
                     Connection: close\r\n\r\n{respuesta}",
                    respuesta.len()
                );
                let _ = flujo.write_all(crudo.as_bytes()).await;
                let _ = flujo.shutdown().await;
            });
        }
    });
    ServidorFalso {
        direccion,
        vistas,
        soltar,
    }
}
