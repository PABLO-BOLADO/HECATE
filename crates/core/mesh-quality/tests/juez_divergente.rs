//! T19: the Jaccard fallback, pinned, so that the divergence between judges is measured against
//! the function a node really falls back to.
//!
//! `scripts/bis-juez-v101bis.py` scores the 840 existing answers with the embedding sidecar and
//! with a Python port of [`mesh_quality::reference::jaccard_con_referencia`], and publishes the
//! difference in `examples/bis-juez-v101bis.json`. This crate has no dependencies and cannot read
//! that JSON, so the two sides are tied by the same three pairs: they are asserted here against
//! the Rust function and in the script (`PARES_FIJOS`) against the port. If either drifts, one of
//! the two goes red.

use mesh_quality::reference::jaccard_con_referencia;

/// `(reference, answer, Jaccard)`. Keep in step with `PARES_FIJOS` in the script.
const PARES_FIJOS: [(&str, &str, f32); 3] = [
    ("el gato duerme en casa", "el gato duerme", 3.0 / 5.0),
    (
        "Paris es la capital de Francia.",
        "La capital de Francia es PARIS",
        1.0,
    ),
    // The underscore is not alphanumeric: `snake_case` is two tokens.
    ("snake_case usa guiones bajos", "snake case", 2.0 / 5.0),
];

#[test]
fn el_jaccard_de_reserva_vale_lo_que_el_guion_supone() {
    for (referencia, respuesta, esperado) in PARES_FIJOS {
        let nota = jaccard_con_referencia(referencia, respuesta);
        assert!(
            (nota - esperado).abs() < 1e-6,
            "`{respuesta}` against `{referencia}`: {nota}, expected {esperado}"
        );
    }
}
