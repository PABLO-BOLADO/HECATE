//! Errores del perfilador.

use thiserror::Error;

/// Error de perfilado, benchmark o clasificación.
#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum ProfilerError {
    /// El perfil no contiene las medidas mínimas para decidir.
    #[error("perfil inválido: {0}")]
    InvalidProfile(String),
    /// Un benchmark no pudo ejecutarse en este entorno.
    #[error("benchmark {benchmark} no ejecutable: {reason}")]
    BenchmarkUnavailable {
        /// Nombre del benchmark.
        benchmark: String,
        /// Motivo legible.
        reason: String,
    },
    /// Fallo de entrada/salida (por ejemplo, el fichero temporal del benchmark de disco).
    #[error("fallo de E/S durante el perfilado: {0}")]
    Io(String),
    /// El histórico de perfiles no permite agrupar.
    #[error("clasificación imposible: {0}")]
    Classification(String),
}
