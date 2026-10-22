//! Punto de entrada del crate de tests de integración.
//!
//! El crate no exporta biblioteca: existe para que `cargo test --workspace` compile y
//! ejecute los ficheros de `tests/`, que ejercitan el plano de control a través de su
//! API pública (igual que lo haría el orquestador), no de sus detalles internos.

#![deny(missing_docs)]

/// Sin contenido: los tests viven en `tests/`.
#[doc(hidden)]
pub fn crate_marker() {}
