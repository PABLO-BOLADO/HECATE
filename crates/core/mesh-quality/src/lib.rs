//! `mesh-quality` · el juez de calidad y su banco de pruebas, fuera del binario.
//!
//! # Por qué es un crate y no dos módulos del binario
//!
//! Hasta la `v3.2.0` vivían en `crates/core/hecate-node/src/` como `mod quality` y
//! `#[cfg(test)] mod benchmark_quality`. Ese paquete declara `[[bin]]` y **no** declara `[lib]`,
//! así que nada de fuera podía importarlos: `tests/rust/` no podía puntuar una respuesta con el
//! juez de referencia ni recorrer las cien tareas del banco. La fila 25 de
//! `docs/audit/divergences.md` lo tenía anotado. Un crate de biblioteca lo arregla por
//! construcción, y de paso deja el juez donde le corresponde: al lado de lo que mide, no dentro
//! del ejecutable que lo usa.
//!
//! # Qué cambia, y qué se pierde
//!
//! `benchmark_quality` estaba compilado bajo `cfg(test)` a propósito: si alguien lo llamaba desde
//! producción, no compilaba. Al pasar a biblioteca se compila siempre y esa garantía se cambia
//! por otra más débil pero explícita: **`hecate-node` no declara `mesh_quality::benchmark_quality`
//! en ninguna parte de su código** salvo en sus tests. La puerta ya no la cierra el compilador;
//! la cierra el hecho de que el banco de tareas no tiene sentido en el camino de la petición, y
//! eso está escrito aquí y en el `//!` del propio módulo.
//!
//! La otra consecuencia es de compilación: un crate más son unos segundos más de `cargo build`.
//! Se paga porque el banco son 57 KB de tabla constante que ahora no viajan en el binario.
//!
//! # Qué contiene
//!
//! * [`quality`] — el trait [`QualityEvaluator`](quality::QualityEvaluator) y el
//!   [`MockEvaluator`](quality::MockEvaluator) de referencia. Es el juez que el ingress usa con
//!   `--evaluate-quality`, y **no es una medida de calidad**: ordena candidatos y nada más.
//! * [`benchmark_quality`] — cien tareas con respuesta de referencia, en cinco categorías, y el
//!   evaluador que las puntúa por Jaccard. Es el instrumento que permite preguntar si un juez
//!   ordena mejor que el azar.
//! * [`reference`] — [`ReferenceEvaluator`](reference::ReferenceEvaluator), el juez que puntúa
//!   contra la respuesta de referencia y **dice cuándo no sabe** (`Option<f32>`) en vez de
//!   devolver un `0.0` que se confunde con un cero merecido. Es el que mide el agregador `vote`
//!   en `docs/benchmarks/k-comparison-reference.md`.

#![forbid(unsafe_code)]

pub mod benchmark_quality;
pub mod embedding_judge_rpc;
pub mod quality;
pub mod reference;
pub mod voto;

pub use quality::{MockEvaluator, QualityEvaluator};
pub use reference::ReferenceEvaluator;
