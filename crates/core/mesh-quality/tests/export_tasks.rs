//! Exporta las 140 tareas del banco a `examples/judge-tasks.json` para poder medirlas desde Python.
//!
//! # Por que existe
//!
//! Los jueces que se comparan en la fase 1 del prompt 57 —el de embeddings, el graduado y el
//! multicriterio— son codigo de Python, porque necesitan `transformers` y algebra. Pero el banco
//! de tareas vive en Rust, y reescribir 140 tareas a mano en Python seria una segunda copia que
//! diverge a la primera edicion.
//!
//! Exportar es la unica forma de que las dos mitades midan **lo mismo**. Si el banco cambia, este
//! test reemite el fichero y el test de Python (`tests/python/test_judge_tasks.py`) comprueba que
//! sigue teniendo 140 tareas.
//!
//! # Por que se activa con una variable de entorno
//!
//! Un test que escribe en el repositorio ensucia el arbol durante `verify.sh`, y este proyecto
//! tiene una regla vieja: nada en el arbol de trabajo cambia por correr las puertas. Se emite solo
//! cuando alguien lo pide:
//!
//! ```text
//! HECATE_EMIT_TASKS=1 cargo test -p mesh_quality --test export_tasks
//! ```
//!
//! Sin la variable el test comprueba lo unico que puede comprobar sin `serde`: que el numero de
//! tareas es el esperado y que ninguna esta vacia.

use std::fmt::Write as _;
use std::path::PathBuf;

use mesh_quality::benchmark_quality::TAREAS;

/// Ruta del artefacto, relativa al manifiesto del crate.
fn ruta_del_artefacto() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/judge-tasks.json")
}

/// Escapa una cadena para meterla en un literal JSON.
///
/// No se usa `serde` a proposito: este crate no tiene dependencias y anadir `serde` para emitir un
/// fichero obligaria a compilarlo a todo el que quiera reutilizar el trait del juez.
fn escapar(texto: &str) -> String {
    let mut salida = String::with_capacity(texto.len() + 8);
    for caracter in texto.chars() {
        match caracter {
            '"' => salida.push_str("\\\""),
            '\\' => salida.push_str("\\\\"),
            '\n' => salida.push_str("\\n"),
            '\r' => salida.push_str("\\r"),
            '\t' => salida.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let _ = write!(salida, "\\u{:04x}", c as u32);
            }
            c => salida.push(c),
        }
    }
    salida
}

/// Serializa el banco completo.
fn serializar() -> String {
    let mut salida = String::from(
        "{\n  \"generado_por\": \"crates/core/mesh-quality/tests/export_tasks.rs\",\n",
    );
    let _ = writeln!(salida, "  \"total\": {},", TAREAS.len());
    salida.push_str("  \"tareas\": [\n");

    for (indice, tarea) in TAREAS.iter().enumerate() {
        let keywords: Vec<String> = tarea
            .keywords
            .iter()
            .map(|k| format!("\"{}\"", escapar(k)))
            .collect();
        let herramienta = match tarea.herramienta {
            Some(nombre) => format!("\"{}\"", escapar(nombre)),
            None => "null".to_string(),
        };

        let _ = writeln!(
            salida,
            "    {{\"id\": \"{}\", \"categoria\": \"{}\", \"prompt\": \"{}\", \"referencia\": \"{}\", \"keywords\": [{}], \"herramienta\": {}}}{}",
            escapar(tarea.id),
            tarea.categoria.as_str(),
            escapar(tarea.prompt),
            escapar(tarea.referencia),
            keywords.join(", "),
            herramienta,
            if indice + 1 == TAREAS.len() { "" } else { "," }
        );
    }

    salida.push_str("  ]\n}\n");
    salida
}

#[test]
fn el_banco_se_puede_serializar_sin_perder_ninguna_tarea() {
    let json = serializar();

    // Comprobaciones que no necesitan un parser: cada tarea produce exactamente una linea de
    // objeto, y ninguna quedo vacia.
    let lineas_de_tarea = json
        .lines()
        .filter(|linea| linea.trim_start().starts_with("{\"id\""))
        .count();
    assert_eq!(
        lineas_de_tarea,
        TAREAS.len(),
        "se serializaron {lineas_de_tarea} tareas de {}",
        TAREAS.len()
    );

    for tarea in &TAREAS {
        assert!(
            !tarea.prompt.is_empty(),
            "la tarea {} no tiene enunciado",
            tarea.id
        );
        assert!(
            !tarea.referencia.is_empty(),
            "la tarea {} no tiene referencia",
            tarea.id
        );
        assert!(
            !tarea.keywords.is_empty(),
            "la tarea {} no declara palabras clave",
            tarea.id
        );
    }

    // Los ids tienen que ser unicos: son la clave con la que se cruzan los resultados de los
    // cuatro jueces, y un id repetido emparejaria dos tareas distintas en silencio.
    let mut ids: Vec<&str> = TAREAS.iter().map(|t| t.id).collect();
    ids.sort_unstable();
    let antes = ids.len();
    ids.dedup();
    assert_eq!(antes, ids.len(), "hay ids repetidos en el banco");

    if std::env::var("HECATE_EMIT_TASKS").as_deref() == Ok("1") {
        let ruta = ruta_del_artefacto();
        std::fs::write(&ruta, json).expect("no se pudo escribir examples/judge-tasks.json");
        println!("escrito {}", ruta.display());
    }
}
