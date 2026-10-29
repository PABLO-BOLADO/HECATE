//! La regla que decide cuándo dos respuestas son **el mismo voto**.
//!
//! # Por qué vive aquí y no en el ingress
//!
//! Nació en `hecate-node/src/ingress.rs`, al lado de [`SkillAggregation::Vote`], que es quien la
//! usa. Se movió a esta biblioteca cuando el banco de tareas dejó de estar dentro del binario: la
//! medición de `--skill-top-k` (ver `docs/benchmarks/k-comparison.md`) necesita aplicar **la misma
//! regla** que el ingress, y una copia en cada crate dejaría de ser la misma regla en cuanto una
//! de las dos cambiara. Dejarla en el binario habría obligado a duplicarla, y una prueba que
//! duplica lo que mide no prueba nada.
//!
//! El ingress la reexporta como `ingress::normalizar_voto`, así que allí se sigue leyendo igual.
//!
//! # Qué NO hace, y se declara
//!
//! No quita acentos ni resuelve sinónimos: `4` y `cuatro` son votos **distintos**. Un normalizador
//! que supiera que dos textos dicen lo mismo sería un juez, y un voto que consulta al juez no es un
//! voto: es una elección disfrazada de consenso.

/// Normaliza un texto para contarlo como voto.
///
/// Minúsculas, espacios colapsados a uno y puntuación final fuera. La puntuación de en medio no se
/// toca: `a, b.` queda en `a, b`, porque una coma interna puede separar dos datos que importan.
#[must_use]
pub fn normalizar(texto: &str) -> String {
    let colapsado = texto.split_whitespace().collect::<Vec<_>>().join(" ");
    let recortado =
        colapsado.trim_end_matches(['.', ',', ';', ':', '!', '?', '"', '\'', '»', ')', ']', '}']);
    recortado.to_lowercase()
}

#[cfg(test)]
mod tests {
    use super::normalizar;

    #[test]
    fn junta_lo_mismo_y_separa_lo_que_no_lo_es() {
        // Puntuación final, mayúsculas y espacios de más: la misma respuesta.
        assert_eq!(normalizar("  4.  "), normalizar("4"));
        assert_eq!(normalizar("Son   CUATRO"), normalizar("son cuatro"));
        assert_eq!(normalizar("«no»"), normalizar("«no"));
        // Y lo que no es lo mismo, no se junta. `4` y `cuatro` dicen lo mismo y no votan igual: es
        // la limitación declarada del normalizador, no un descuido.
        assert_ne!(normalizar("4"), normalizar("cuatro"));
        // La puntuación de en medio no se toca: sólo se recorta el final.
        assert_eq!(normalizar("a, b."), "a, b");
    }
}
