//! D5: the path of the sidecar is resolved at run time, in a declared order.
//!
//! Before prompt 101-bis the script path was `env!("CARGO_MANIFEST_DIR")/../../../scripts/...`,
//! fixed when the binary was compiled, and the interpreter was `.venv/Scripts/python.exe` —the
//! Windows layout— or a bare `python`. A binary copied to another machine found neither, fell back
//! to Jaccard, and said nothing: two nodes scored the same answer with different judges.
//!
//! The order is now: environment variable, then a relative search from the executable and the
//! working directory, then the compile-time path as a last resort, whose failure is a **counted**
//! fall to Jaccard.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::path::{Path, PathBuf};
use std::time::Duration;

use mesh_quality::embedding_judge_rpc::{
    EmbeddingJudgeClient, EstadoDelSidecar, OrigenDeRuta, PLAZO_DE_ARRANQUE_POR_OMISION,
    PLAZO_POR_OMISION, Plazos, ResolucionDelSidecar, VARIABLE_PLAZO_MS, VARIABLE_PYTHON,
    VARIABLE_SCRIPT,
};

/// A fresh directory for one test.
fn directorio(nombre: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("hecate-bis-ruta-{nombre}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("temporary directory");
    dir
}

/// Lays out `raiz/scripts/embedding_judge_sidecar.py`, as a checkout or an installation has it.
fn instalar_script(raiz: &Path) -> PathBuf {
    let scripts = raiz.join("scripts");
    std::fs::create_dir_all(&scripts).expect("scripts directory");
    let script = scripts.join("embedding_judge_sidecar.py");
    std::fs::write(&script, "# not run by this test\n").expect("script");
    script
}

/// Lays out the virtual environment's interpreter for **this** platform.
fn instalar_venv(raiz: &Path) -> PathBuf {
    let python = if cfg!(windows) {
        raiz.join(".venv").join("Scripts").join("python.exe")
    } else {
        raiz.join(".venv").join("bin").join("python")
    };
    std::fs::create_dir_all(python.parent().expect("parent")).expect("venv directory");
    std::fs::write(&python, "").expect("interpreter placeholder");
    python
}

#[test]
fn los_nombres_de_las_variables_son_los_documentados() {
    // docs/operations/decisiones-v101bis.md names them; a rename has to break here first (T20).
    assert_eq!(VARIABLE_SCRIPT, "HECATE_JUEZ_SCRIPT");
    assert_eq!(VARIABLE_PYTHON, "HECATE_JUEZ_PYTHON");
    assert_eq!(VARIABLE_PLAZO_MS, "HECATE_JUEZ_PLAZO_MS");
}

#[test]
fn la_variable_de_entorno_gana_a_la_busqueda() {
    let raiz = directorio("entorno");
    instalar_script(&raiz);
    instalar_venv(&raiz);
    let resolucion = ResolucionDelSidecar::resolver(
        Some(PathBuf::from("/otro/sitio/sidecar.py")),
        Some(PathBuf::from("/otro/sitio/python")),
        &[raiz],
    );
    assert_eq!(resolucion.script, PathBuf::from("/otro/sitio/sidecar.py"));
    assert_eq!(resolucion.origen_del_script, OrigenDeRuta::Entorno);
    assert_eq!(resolucion.python, PathBuf::from("/otro/sitio/python"));
    assert_eq!(resolucion.origen_del_python, OrigenDeRuta::Entorno);
}

#[test]
fn sin_variable_se_busca_hacia_arriba_desde_el_ejecutable() {
    let raiz = directorio("relativa");
    let script = instalar_script(&raiz);
    let python = instalar_venv(&raiz);
    // Where a copied binary would live: some levels below the root of the installation.
    let ejecutable = raiz.join("target").join("release");
    std::fs::create_dir_all(&ejecutable).expect("directory of the executable");

    let resolucion = ResolucionDelSidecar::resolver(None, None, &[ejecutable]);
    assert_eq!(resolucion.script, script);
    assert_eq!(resolucion.origen_del_script, OrigenDeRuta::BusquedaRelativa);
    assert_eq!(resolucion.python, python);
    assert_eq!(resolucion.origen_del_python, OrigenDeRuta::BusquedaRelativa);
}

#[test]
fn sin_venv_el_interprete_queda_para_el_path_y_se_dice() {
    let raiz = directorio("sin-venv");
    instalar_script(&raiz);
    let resolucion = ResolucionDelSidecar::resolver(None, None, &[raiz]);
    assert_eq!(resolucion.origen_del_script, OrigenDeRuta::BusquedaRelativa);
    assert_eq!(resolucion.origen_del_python, OrigenDeRuta::Path);
    let esperado = if cfg!(windows) { "python" } else { "python3" };
    assert_eq!(resolucion.python, PathBuf::from(esperado));
}

#[test]
fn una_variable_vacia_cuenta_como_ausente() {
    let raiz = directorio("vacia");
    let script = instalar_script(&raiz);
    let resolucion =
        ResolucionDelSidecar::resolver(Some(PathBuf::new()), Some(PathBuf::new()), &[raiz]);
    assert_eq!(resolucion.script, script);
    assert_eq!(resolucion.origen_del_script, OrigenDeRuta::BusquedaRelativa);
    assert_ne!(resolucion.origen_del_python, OrigenDeRuta::Entorno);
}

#[test]
fn si_nada_se_encuentra_queda_la_ruta_de_compilacion_y_su_origen_lo_declara() {
    // The copied binary: nothing around it holds the script.
    let vacio = directorio("copiado");
    let resolucion = ResolucionDelSidecar::resolver(None, None, &[vacio]);
    assert_eq!(resolucion.origen_del_script, OrigenDeRuta::Compilacion);
    assert_eq!(resolucion.origen_del_script.etiqueta(), "compilacion");
    assert!(
        resolucion
            .script
            .ends_with("scripts/embedding_judge_sidecar.py"),
        "{}",
        resolucion.script.display()
    );
}

/// T17. Without the interpreter and without the script the client falls back to Jaccard, and the
/// fall is **counted**: that is the last step of the order.
#[test]
fn sin_ese_venv_el_cliente_cae_a_jaccard_y_cuenta_la_caida() {
    let vacio = directorio("sin-nada");
    let juez = EmbeddingJudgeClient::con_sidecar_y_plazos(
        &vacio.join("scripts").join("embedding_judge_sidecar.py"),
        &vacio.join(".venv").join("Scripts").join("python.exe"),
        Plazos::default(),
    );
    assert_eq!(juez.estado(), EstadoDelSidecar::NoArranco);
    assert_eq!(juez.estado().etiqueta(), "no_arranco");

    let referencia = "el gato duerme en casa";
    let respuesta = "el gato duerme";
    let nota = juez.puntuar_con_referencia(referencia, respuesta);
    let jaccard = mesh_quality::reference::jaccard_con_referencia(referencia, respuesta);
    assert!((nota - jaccard).abs() < 1e-6, "{nota} != {jaccard}");
    assert_eq!(juez.servidas(), 0);
    assert_eq!(juez.caidas(), 1, "the fall is counted, not silent");
    assert_eq!(
        juez.plazos_vencidos(),
        0,
        "nothing timed out: it never started"
    );
}

#[test]
fn los_plazos_ignoran_un_valor_que_no_es_un_entero_positivo() {
    assert_eq!(Plazos::resolver(None, None), Plazos::default());
    assert_eq!(Plazos::default().puntuacion, PLAZO_POR_OMISION);
    assert_eq!(Plazos::default().arranque, PLAZO_DE_ARRANQUE_POR_OMISION);
    let leidos = Plazos::resolver(Some(" 250 "), Some("9000"));
    assert_eq!(leidos.puntuacion, Duration::from_millis(250));
    assert_eq!(leidos.arranque, Duration::from_millis(9_000));
    // Zero would turn every score into a fall; a typo must not be able to do that.
    for malo in ["0", "-5", "abc", "", "1.5"] {
        assert_eq!(
            Plazos::resolver(Some(malo), Some(malo)),
            Plazos::default(),
            "`{malo}` is ignored"
        );
    }
}

#[test]
fn el_plazo_de_un_lote_crece_con_sus_pares() {
    let plazos = Plazos {
        puntuacion: Duration::from_secs(2),
        arranque: Duration::from_secs(1),
    };
    assert_eq!(plazos.de_un_lote(1), Duration::from_secs(2));
    assert_eq!(plazos.de_un_lote(49), Duration::from_secs(2));
    assert_eq!(plazos.de_un_lote(50), Duration::from_secs(4));
    assert_eq!(plazos.de_un_lote(4096), Duration::from_secs(2 * 82));
}
