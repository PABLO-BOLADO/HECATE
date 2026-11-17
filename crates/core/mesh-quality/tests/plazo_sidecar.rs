//! D1: the two deadlines of the reference fix (start-up and scoring), tested apart.
//!
//! These tests use the API the reference implementation of prompt 101-bis added (`Plazos`,
//! `con_sidecar_y_plazos`, `plazos_vencidos`), so they do not compile against the code before it.
//! The test that reproduces the hang with the old API alone is `sidecar_mudo.rs`.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::path::PathBuf;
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

/// The other place where a mute sidecar hung the client: the health check of the start-up.
#[test]
fn un_sidecar_mudo_al_arrancar_no_cuelga_la_construccion() {
    use mesh_quality::embedding_judge_rpc::Plazos;

    let python = python();
    let script = escribir_falso("mudo_al_arrancar");
    let plazos = Plazos {
        puntuacion: Duration::from_millis(500),
        arranque: Duration::from_millis(1_500),
    };
    let ((estado, nota, caidas), tardo) = con_vigilante(Duration::from_secs(30), move || {
        let juez = EmbeddingJudgeClient::con_sidecar_y_plazos(&script, &python, plazos);
        let nota = juez.puntuar_con_referencia("el gato duerme en casa", "el gato duerme");
        (juez.estado(), nota, juez.caidas())
    });
    println!(
        "bis: sidecar mute at start-up released after {} ms",
        tardo.as_millis()
    );
    assert_eq!(estado, EstadoDelSidecar::NoArranco);
    assert_eq!(caidas, 1);
    assert!(nota > 0.0, "Jaccard still scores: {nota}");
    assert!(
        tardo >= Duration::from_millis(1_500),
        "it waited for the start-up deadline: {} ms",
        tardo.as_millis()
    );
}

/// The deadline expiring is counted apart from a broken pipe: the operator can tell a mute
/// sidecar from a dead one.
#[test]
fn el_plazo_vencido_se_cuenta_aparte() {
    use mesh_quality::embedding_judge_rpc::Plazos;

    let python = python();
    let script = escribir_falso("mudo");
    let plazos = Plazos {
        puntuacion: Duration::from_millis(400),
        arranque: Duration::from_secs(30),
    };
    let ((vencidos, caidas, lote), tardo) = con_vigilante(Duration::from_secs(30), move || {
        let juez = EmbeddingJudgeClient::con_sidecar_y_plazos(&script, &python, plazos);
        let _ = juez.puntuar_con_referencia("uno dos tres", "uno dos");
        // The batch path after the fall: no sidecar, no second wait.
        let lote = juez.puntuar_lote(&[("uno dos".to_owned(), "uno dos tres".to_owned())]);
        (juez.plazos_vencidos(), juez.caidas(), lote)
    });
    assert_eq!(vencidos, 1);
    assert_eq!(caidas, 2, "the single score and the batch pair both fell");
    assert_eq!(lote.len(), 1);
    assert!(
        tardo < Duration::from_secs(10),
        "one deadline, not one per call: {} ms",
        tardo.as_millis()
    );
}
