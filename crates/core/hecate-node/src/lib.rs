//! `hecate_node` · lo que este paquete expone **fuera** de su binario.
//!
//! El binario es el que hace el trabajo (`serve`, `orchestrate`, `plan`, `swarm`, `probe`,
//! `bench`), y su código no se publica: `main.rs` es un `[[bin]]` y nada de lo que declara es
//! visible desde otro crate. Hasta la `v3.2.0` eso valía también para el juez de calidad y el
//! banco de tareas, y por eso `tests/rust/` no podía puntuar una respuesta con el juez de
//! referencia. La fila 25 de `docs/audit/divergences.md` lo tenía anotado.
//!
//! Esta biblioteca existe para reexportar lo que sí tiene sentido compartir. Tres líneas y ninguna
//! lógica: si algún día crece, es señal de que hay código de producción viviendo en el sitio
//! equivocado.
//!
//! # Por qué reexportar en vez de mover aquí todo el binario
//!
//! Convertir `ingress`, `tap` y `tls` en módulos de biblioteca obligaría a que el binario fuese un
//! envoltorio de tres líneas sobre `hecate_node::main`, y eso no arregla nada que esté roto: el
//! binario se prueba con sus propios `#[cfg(test)]` y con `crates/core/hecate-node/tests/`, que ya
//! arrancan procesos de verdad. Lo único que no se podía probar desde fuera era el juez, y ahora
//! se puede.
//!
//! # Qué se expone
//!
//! * [`quality`] — el trait `QualityEvaluator` y el `MockEvaluator` de referencia.
//! * [`benchmark_quality`] — cien tareas con respuesta de referencia y el evaluador por Jaccard.
//! * [`QualityEvaluator`] — el trait suelto, para no obligar a escribir la ruta completa.

#![forbid(unsafe_code)]

pub use mesh_quality::benchmark_quality;
pub use mesh_quality::quality;
pub use mesh_quality::quality::QualityEvaluator;
