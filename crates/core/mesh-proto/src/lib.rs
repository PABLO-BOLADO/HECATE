//! Tipos generados y utilidades de codificación de activaciones del contrato gRPC.
//!
//! Este crate es la **frontera** entre el plano de control (Rust) y el plano de datos
//! (Python + PyTorch). Contiene:
//!
//! * Los mensajes y servicios generados desde `proto/hecate/mesh/v1/dataplane.proto`.
//! * [`ActivationBuffer`], el formato binario en el que viajan las activaciones:
//!   `float32` little-endian, orden de filas, sin cabecera.
//!
//! Codificar las activaciones como `bytes` en lugar de `repeated float` no es un
//! detalle: protobuf codifica cada `float` de un `repeated` como etiqueta + 4 bytes,
//! mientras que el `bytes` crudo son 4 bytes por elemento. Para una activación
//! `512 x 1024` eso son 2 MiB frente a 2.5 MiB, y además evita recorrer y validar
//! elemento a elemento en ambos extremos.

#![deny(missing_docs)]

/// Mensajes y stubs generados desde el `.proto` compartido.
///
/// El código generado por `tonic-prost-build` no lleva docstrings de Rust; la
/// documentación de cada mensaje vive en el `.proto`, que es la fuente de verdad. El
/// módulo silencia `missing_docs` en lugar de duplicar la documentación a mano, y
/// desactiva los lints de Clippy porque no controlamos ese código: exigirle nuestros
/// lints obligaría a parchear la salida del generador.
pub mod v1 {
    #![allow(missing_docs, clippy::all, clippy::pedantic)]
    tonic::include_proto!("hecate.mesh.v1");

    /// Cliente gRPC del plano de datos (Python + PyTorch).
    pub use data_plane_client::DataPlaneClient;
    /// Servidor gRPC del plano de datos (usado por el plano de datos y por los mocks).
    pub use data_plane_server::{DataPlane, DataPlaneServer};
    /// Cliente gRPC de la telomerasa (integración de IAs locales).
    pub use telomerase_client::TelomeraseClient;
    /// Servidor gRPC de la telomerasa.
    pub use telomerase_server::{Telomerase, TelomeraseServer};
}

pub use v1::{
    AdapterPayload, AdapterTensor, ApplyRequest, ApplyResponse, DataPlane, DataPlaneClient,
    DataPlaneServer, DescribeRequest, DescribeResponse, ExtractRequest, ForwardRequest,
    ForwardResponse, HealthRequest, HealthResponse, LayerRange, MergeRequest, NodeProfile,
    ProfileRequest, StatsRequest, Telomerase, TelomeraseClient, TelomeraseServer, TelomeraseStats,
};

use thiserror::Error;

pub mod interfaces;

pub use interfaces::{
    ClaseDeInterfaz, InterfacesDelNodo, InterfazDelNodo, PERFIL_BLUETOOTH, PERFIL_ETHERNET,
    PERFIL_MOVIL, PERFIL_WIFI, PerfilDeTransporte, Procedencia,
};

/// Bytes por elemento de activación (`f32`).
pub const ELEMENT_BYTES: usize = 4;

/// Límite de elementos por mensaje (8 Mi elementos = 32 MiB de payload).
///
/// Corta mensajes corruptos antes de reservar memoria y mantiene acotada la peor
/// asignación posible en el nodo receptor.
pub const MAX_ELEMENTS: usize = 8 * 1024 * 1024;

/// Error de codificación o decodificación de activaciones.
#[derive(Debug, Error)]
pub enum ActivationError {
    /// El número de filas o columnas es cero, o la matriz es irregular.
    #[error("forma inválida: {rows}x{cols}")]
    InvalidShape {
        /// Filas recibidas.
        rows: u32,
        /// Columnas recibidas.
        cols: u32,
    },
    /// La forma declarada excede [`MAX_ELEMENTS`].
    #[error("forma demasiado grande: {rows}x{cols} supera el límite de {MAX_ELEMENTS} elementos")]
    TooLarge {
        /// Filas declaradas.
        rows: u32,
        /// Columnas declaradas.
        cols: u32,
    },
    /// El payload no mide `rows * cols * 4` bytes.
    #[error("payload de {actual} bytes incompatible con {rows}x{cols} f32 ({expected} bytes)")]
    LengthMismatch {
        /// Bytes recibidos.
        actual: usize,
        /// Bytes esperados.
        expected: usize,
        /// Filas declaradas.
        rows: u32,
        /// Columnas declaradas.
        cols: u32,
    },
}

/// Vista validada sobre un buffer de activaciones `f32` little-endian.
///
/// No copia: el worker puede validar el payload y reenviarlo tal cual, que es
/// exactamente lo que hace en cada salto del pipeline.
#[derive(Debug, Clone, Copy)]
pub struct ActivationBuffer<'a> {
    bytes: &'a [u8],
    rows: u32,
    cols: u32,
}

impl<'a> ActivationBuffer<'a> {
    /// Valida un payload contra su forma declarada.
    ///
    /// # Errors
    /// Devuelve [`ActivationError`] si la forma es degenerada, demasiado grande o si el
    /// tamaño del payload no coincide exactamente.
    pub fn new(bytes: &'a [u8], rows: u32, cols: u32) -> Result<Self, ActivationError> {
        if rows == 0 || cols == 0 {
            return Err(ActivationError::InvalidShape { rows, cols });
        }
        let elements = (rows as usize) * (cols as usize);
        if elements > MAX_ELEMENTS {
            return Err(ActivationError::TooLarge { rows, cols });
        }
        let expected = elements * ELEMENT_BYTES;
        if bytes.len() != expected {
            return Err(ActivationError::LengthMismatch {
                actual: bytes.len(),
                expected,
                rows,
                cols,
            });
        }
        Ok(Self { bytes, rows, cols })
    }

    /// Filas (tokens) del buffer.
    #[must_use]
    pub const fn rows(&self) -> u32 {
        self.rows
    }

    /// Columnas (`d_model`) del buffer.
    #[must_use]
    pub const fn cols(&self) -> u32 {
        self.cols
    }

    /// Bytes crudos del buffer.
    #[must_use]
    pub const fn bytes(&self) -> &'a [u8] {
        self.bytes
    }

    /// Elementos totales del buffer.
    #[must_use]
    pub const fn len(&self) -> usize {
        self.rows as usize * self.cols as usize
    }

    /// Indica si el buffer no contiene elementos (imposible tras validar).
    #[must_use]
    pub const fn is_empty(&self) -> bool {
        self.len() == 0
    }

    /// Reconstruye el vector de valores `f32`.
    #[must_use]
    pub fn to_vec(self) -> Vec<f32> {
        self.bytes
            .as_chunks::<ELEMENT_BYTES>()
            .0
            .iter()
            .map(|chunk| f32::from_le_bytes(*chunk))
            .collect()
    }

    /// Reconstruye la matriz `rows x cols` de valores `f32`.
    #[must_use]
    pub fn to_matrix(self) -> Vec<Vec<f32>> {
        let cols = self.cols as usize;
        self.to_vec().chunks(cols).map(<[f32]>::to_vec).collect()
    }
}

/// Empaqueta una matriz de activaciones en el formato binario del contrato.
///
/// # Errors
/// Devuelve [`ActivationError`] si la matriz está vacía, es irregular o excede
/// [`MAX_ELEMENTS`].
pub fn encode_activations(matrix: &[Vec<f32>]) -> Result<(Vec<u8>, u32, u32), ActivationError> {
    let rows = matrix.len();
    let cols = matrix.first().map_or(0, Vec::len);
    if rows == 0 || cols == 0 || matrix.iter().any(|row| row.len() != cols) {
        return Err(ActivationError::InvalidShape {
            rows: u32::try_from(rows).unwrap_or(u32::MAX),
            cols: u32::try_from(cols).unwrap_or(u32::MAX),
        });
    }
    let rows_u32 = u32::try_from(rows).map_err(|_| ActivationError::TooLarge {
        rows: u32::MAX,
        cols: u32::try_from(cols).unwrap_or(u32::MAX),
    })?;
    let cols_u32 = u32::try_from(cols).map_err(|_| ActivationError::TooLarge {
        rows: rows_u32,
        cols: u32::MAX,
    })?;
    if rows * cols > MAX_ELEMENTS {
        return Err(ActivationError::TooLarge {
            rows: rows_u32,
            cols: cols_u32,
        });
    }
    let mut bytes = Vec::with_capacity(rows * cols * ELEMENT_BYTES);
    for value in matrix.iter().flatten() {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    Ok((bytes, rows_u32, cols_u32))
}

/// Construye una matriz determinista de activaciones `rows x cols`.
///
/// Se usa en tests y en el benchmark de latencia para que ambos planos midan
/// exactamente la misma carga.
#[must_use]
pub fn deterministic_activations(rows: u32, cols: u32) -> Vec<Vec<f32>> {
    (0..rows)
        .map(|token| {
            (0..cols)
                .map(|channel| {
                    let seed = (u64::from(token) + 1) * (u64::from(channel) + 1) % 7;
                    seed as f32 / 7.0
                })
                .collect()
        })
        .collect()
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;

    #[test]
    fn roundtrip_matrix() {
        let matrix = vec![vec![1.0_f32, -2.5, 3.25], vec![0.0, 0.5, -0.75]];
        let (bytes, rows, cols) = encode_activations(&matrix).expect("codifica");
        assert_eq!((rows, cols), (2, 3));
        assert_eq!(bytes.len(), 24);
        let buffer = ActivationBuffer::new(&bytes, rows, cols).expect("valida");
        assert_eq!(buffer.to_matrix(), matrix);
        assert_eq!(buffer.rows(), 2);
        assert_eq!(buffer.cols(), 3);
        assert_eq!(buffer.bytes().len(), 24);
        assert_eq!(buffer.len(), 6);
        assert!(!buffer.is_empty());
    }

    #[test]
    fn rejects_bad_shapes() {
        assert!(matches!(
            ActivationBuffer::new(&[], 0, 4),
            Err(ActivationError::InvalidShape { .. })
        ));
        assert!(matches!(
            ActivationBuffer::new(&[0; 8], 128, 1024),
            Err(ActivationError::LengthMismatch { .. })
        ));
        assert!(matches!(
            encode_activations(&[]),
            Err(ActivationError::InvalidShape { .. })
        ));
        assert!(matches!(
            encode_activations(&[vec![1.0, 2.0], vec![3.0]]),
            Err(ActivationError::InvalidShape { .. })
        ));
        assert!(matches!(
            encode_activations(&[vec![]]),
            Err(ActivationError::InvalidShape { .. })
        ));
    }

    #[test]
    fn rejects_oversized_shapes() {
        let bytes = vec![0_u8; 16];
        let oversized = u32::try_from(MAX_ELEMENTS).expect("cabe en u32") / 2;
        assert!(matches!(
            ActivationBuffer::new(&bytes, oversized, 4),
            Err(ActivationError::TooLarge { .. })
        ));
    }

    #[test]
    fn decodes_little_endian() {
        let mut bytes = Vec::new();
        for value in [1.0_f32, 2.0_f32] {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        let buffer = ActivationBuffer::new(&bytes, 1, 2).expect("valida");
        assert_eq!(buffer.to_vec(), vec![1.0, 2.0]);
    }

    #[test]
    fn deterministic_activations_are_stable() {
        let first = deterministic_activations(3, 4);
        let second = deterministic_activations(3, 4);
        assert_eq!(first, second);
        assert_eq!(first.len(), 3);
        assert_eq!(first[0].len(), 4);
    }

    #[test]
    fn error_messages_are_descriptive() {
        let err = ActivationBuffer::new(&[0; 4], 2, 2).expect_err("falla");
        assert!(err.to_string().contains("16 bytes"));
        let err = encode_activations(&[vec![1.0], vec![1.0, 2.0]]).expect_err("falla");
        assert!(err.to_string().contains("forma inválida"));
    }
}
