//! D1 / R198: a sidecar that starts, passes the health check and then never answers.
//!
//! # What this reproduces
//!
//! `EmbeddingJudgeClient` reads the sidecar's reply with a blocking `read_exact` and, before the
//! fix of prompt 101-bis, without any deadline. A sidecar that accepts the request and goes mute
//! therefore kept the caller inside the read **forever**, holding the client's mutex.
//!
//! The first test uses **only the API that existed before the fix** (`con_sidecar` and
//! `puntuar_con_referencia`), so the very same file was run against the old code and seen red: the
//! watchdog fired because the call never came back. With the read deadline it comes back with the
//! Jaccard fallback, and the fall is counted.
//!
//! # Why a fake sidecar written in Python
//!
//! The client launches `<python> <script>`; the real script loads a model, which is exactly what
//! must not be needed to prove a hang. The fake speaks the same binary protocol with the standard
//! library only. No model, no GPU, no generation.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::path::{Path, PathBuf};
use std::sync::mpsc;
use std::time::{Duration, Instant};

use mesh_quality::embedding_judge_rpc::{EmbeddingJudgeClient, EstadoDelSidecar};

/// The fake sidecar. `{MODO}` is baked in because the pre-fix API had no way to pass options.
///
/// "Mute" means blocking on its own stdin: it never answers, and it still dies with its parent
/// (the read ends at end-of-file), so a red run leaves no orphan interpreter behind.
const FALSO: &str = r#"
import struct, sys
MODO = "{MODO}"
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
        if MODO == "mudo_al_arrancar":
            ent.read()
            sys.exit(0)
        contestar(b"falso")
    if op == 2:
        n = struct.unpack(">I", leer(4))[0]
        for _ in range(2 * n):
            leer(struct.unpack(">I", leer(4))[0])
        if MODO == "mudo":
            ent.read()
            sys.exit(0)
        contestar(struct.pack(">I", n) + b"".join(struct.pack(">d", 0.75) for _ in range(n)))
"#;

/// The interpreter for the fake. `HECATE_JUEZ_PYTHON` wins; otherwise the one on `PATH`.
fn python() -> PathBuf {
    let elegido = std::env::var_os("HECATE_JUEZ_PYTHON")
        .map_or_else(|| PathBuf::from("python"), PathBuf::from);
    let responde = std::process::Command::new(&elegido)
        .arg("--version")
        .output()
        .is_ok_and(|salida| salida.status.success());
    assert!(
        responde,
        "this test needs a Python interpreter (standard library only): set HECATE_JUEZ_PYTHON \
         or put `python` on PATH. It is not skipped on purpose (R9)."
    );
    elegido
}

/// Writes the fake with the given mode into a fresh temporary directory.
fn escribir_falso(modo: &str) -> PathBuf {
    let directorio = std::env::temp_dir().join(format!(
        "hecate-bis-sidecar-{modo}-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_or(0, |d| d.as_nanos())
    ));
    std::fs::create_dir_all(&directorio).expect("temporary directory");
    let script = directorio.join("sidecar_falso.py");
    std::fs::write(&script, FALSO.replace("{MODO}", modo)).expect("write the fake sidecar");
    script
}

/// Runs `trabajo` on its own thread and fails if it does not come back within `vigilante`.
///
/// A test that literally hangs proves nothing to a gate: the watchdog turns the hang into a red.
fn con_vigilante<T: Send + 'static>(
    vigilante: Duration,
    trabajo: impl FnOnce() -> T + Send + 'static,
) -> (T, Duration) {
    let (emisor, receptor) = mpsc::channel();
    let inicio = Instant::now();
    std::thread::spawn(move || {
        let _ = emisor.send(trabajo());
    });
    let Ok(valor) = receptor.recv_timeout(vigilante) else {
        panic!(
            "HANG REPRODUCED: the judge did not come back in {} ms with a mute sidecar",
            vigilante.as_millis()
        );
    };
    (valor, inicio.elapsed())
}

fn puntuar_con_mudo(script: &Path, python: &Path) -> (f32, EstadoDelSidecar, u64, u64) {
    let juez = EmbeddingJudgeClient::con_sidecar(script, python);
    assert_eq!(
        juez.estado(),
        EstadoDelSidecar::Disponible,
        "the fake answers the health check: the client must believe it is available"
    );
    let nota = juez.puntuar_con_referencia("el gato duerme en casa", "el gato duerme");
    (nota, juez.estado(), juez.servidas(), juez.caidas())
}

/// T1 + T2. Red before the fix (the watchdog fires), green after.
///
/// The watchdog is 60 s on purpose. Round 101's read deadline is a fixed 30 s; with a watchdog of
/// 30 s this test called that fix a hang, because the fall-back arrives a few milliseconds after
/// the deadline. A watchdog has to be longer than every deadline it may be run against.
#[test]
fn un_sidecar_mudo_no_cuelga_la_puntuacion_y_la_caida_se_cuenta() {
    let python = python();
    let script = escribir_falso("mudo");
    let ((nota, estado, servidas, caidas), tardo) =
        con_vigilante(Duration::from_secs(60), move || {
            puntuar_con_mudo(&script, &python)
        });
    println!("bis: mute sidecar released after {} ms", tardo.as_millis());
    assert_eq!(estado, EstadoDelSidecar::Caido, "it is marked as fallen");
    assert_eq!(servidas, 0, "the mute sidecar served nothing");
    assert_eq!(caidas, 1, "the fall to Jaccard is counted, not silent");
    let jaccard =
        mesh_quality::reference::jaccard_con_referencia("el gato duerme en casa", "el gato duerme");
    assert!(
        (nota - jaccard).abs() < 1e-6,
        "the score is the Jaccard fallback ({jaccard}), got {nota}"
    );
}

/// Control: the same fake, when it does answer, is served by the sidecar. Without this the test
/// above could be green because the fake never worked at all.
#[test]
fn el_mismo_falso_cuando_contesta_sirve_la_nota() {
    let python = python();
    let script = escribir_falso("contesta");
    let ((nota, estado, servidas, caidas), _) = con_vigilante(Duration::from_secs(30), move || {
        puntuar_con_mudo(&script, &python)
    });
    assert_eq!(estado, EstadoDelSidecar::Disponible);
    assert_eq!((servidas, caidas), (1, 0));
    assert!(
        (nota - 0.75).abs() < 1e-6,
        "the fake always answers 0.75: {nota}"
    );
}
