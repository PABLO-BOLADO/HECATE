//! Compresión de la caché KV: cuantización por bloques, medida y no supuesta.
//!
//! # El problema
//!
//! La caché KV crece con el contexto y se guarda por capa y por cabeza. En un nodo que sirve
//! varias sesiones es, muy a menudo, lo que llena la VRAM antes que los pesos. Comprimirla es
//! la forma más barata de sostener más contexto.
//!
//! # Lo que se hace aquí
//!
//! Cuantización **simétrica por bloques** al estilo de *PiKV*: el vector se parte en bloques de
//! `block` valores, cada bloque guarda un `f32` de escala y sus valores como `i8`. Un bloque de
//! 32 valores ocupa 32 + 4 = 36 bytes frente a los 128 de `f32`.
//!
//! La escala por bloque es lo que hace que funcione: con una sola escala global, un valor
//! atípico aplasta la resolución de todo el vector. Es el mismo motivo por el que la
//! cuantización de pesos usa grupos.
//!
//! # Lo que **no** se hace, y por qué se dice
//!
//! *CacheGen* comprime el flujo resultante con un codificador aritmético entrenado sobre la
//! distribución real de las cachés. Eso exige un modelo entrenado y pesos que este repositorio
//! no tiene; inventar un codificador y llamarlo CacheGen sería ponerle una etiqueta a algo que
//! no lo es. Aquí se mide lo que sí está implementado: **cuánto se comprime y cuánto se
//! distorsiona**, con las dos cifras salidas del búfer codificado, no de una fórmula.

use serde::{Deserialize, Serialize};

/// Tamaño de bloque por defecto: 32 valores comparten una escala.
pub const DEFAULT_BLOCK: usize = 32;

/// Bloque cuantizado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct QuantizedBlock {
    /// Escala del bloque: `max(|v|) / 127`.
    pub scale: f32,
    /// Valores cuantizados.
    pub values: Vec<i8>,
}

/// Vector KV cuantizado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct QuantizedKv {
    /// Bloques en orden.
    pub blocks: Vec<QuantizedBlock>,
    /// Longitud original en elementos.
    pub len: usize,
}

impl QuantizedKv {
    /// Bytes que ocupa la representación cuantizada, contando la escala de cada bloque.
    #[must_use]
    pub fn encoded_bytes(&self) -> usize {
        self.blocks
            .iter()
            .map(|block| block.values.len() + std::mem::size_of::<f32>())
            .sum()
    }

    /// Bytes que ocuparía el original en `f32`.
    #[must_use]
    pub const fn original_bytes(&self) -> usize {
        self.len * std::mem::size_of::<f32>()
    }

    /// Factor de compresión frente a `f32`.
    #[must_use]
    pub fn compression_ratio(&self) -> f64 {
        let encoded = self.encoded_bytes();
        if encoded == 0 {
            return 1.0;
        }
        self.original_bytes() as f64 / encoded as f64
    }
}

/// Cuantiza un vector a `i8` por bloques.
///
/// # Panics
/// No entra en pánico con `block == 0`: se usa [`DEFAULT_BLOCK`]. Un bloque de tamaño cero no
/// tiene sentido y rechazarlo obligaría a que cada llamador validara lo que aquí es obvio.
#[must_use]
pub fn quantize(values: &[f32], block: usize) -> QuantizedKv {
    let block = if block == 0 { DEFAULT_BLOCK } else { block };
    let blocks = values
        .chunks(block)
        .map(|chunk| {
            let peak = chunk
                .iter()
                .fold(0.0_f32, |peak, value| peak.max(value.abs()));
            let scale = if peak > 0.0 { peak / 127.0 } else { 1.0 };
            let quantized = chunk
                .iter()
                .map(|value| {
                    let scaled = value / scale;
                    // Redondeo al entero más cercano y saturación a `i8`; sin la saturación, un
                    // valor igual al pico se sale por el redondeo.
                    let rounded = scaled.round().clamp(-127.0, 127.0);
                    rounded as i8
                })
                .collect();
            QuantizedBlock {
                scale,
                values: quantized,
            }
        })
        .collect();
    QuantizedKv {
        blocks,
        len: values.len(),
    }
}

/// Reconstruye el vector a partir de su forma cuantizada.
#[must_use]
pub fn dequantize(quantized: &QuantizedKv) -> Vec<f32> {
    let mut out = Vec::with_capacity(quantized.len);
    for block in &quantized.blocks {
        for value in &block.values {
            out.push(f32::from(*value) * block.scale);
        }
    }
    out
}

/// Error de reconstrucción de una cuantización.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct ReconstructionError {
    /// Error absoluto máximo entre el original y el reconstruido.
    pub max_abs: f32,
    /// Raíz del error cuadrático medio.
    pub rmse: f32,
    /// Error relativo del RMSE frente al pico del original.
    pub relative: f32,
}

/// Mide cuánto se ha perdido al cuantizar.
#[must_use]
pub fn reconstruction_error(original: &[f32], quantized: &QuantizedKv) -> ReconstructionError {
    let restored = dequantize(quantized);
    if original.len() != restored.len() || original.is_empty() {
        return ReconstructionError {
            max_abs: 0.0,
            rmse: 0.0,
            relative: 0.0,
        };
    }
    let mut max_abs = 0.0_f32;
    let mut squared = 0.0_f64;
    for (before, after) in original.iter().zip(&restored) {
        let difference = (before - after).abs();
        max_abs = max_abs.max(difference);
        squared += f64::from(difference) * f64::from(difference);
    }
    let rmse = (squared / original.len() as f64).sqrt() as f32;
    let peak = original
        .iter()
        .fold(0.0_f32, |peak, value| peak.max(value.abs()));
    ReconstructionError {
        max_abs,
        rmse,
        relative: if peak > 0.0 { rmse / peak } else { 0.0 },
    }
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::float_cmp,
        clippy::cast_precision_loss
    )]

    use super::*;

    /// Vector parecido a una caché real: valores en `[-1, 1]` con un pico aislado.
    fn kv_vector(len: usize) -> Vec<f32> {
        (0..len)
            .map(|index| {
                let position = index as f32;
                let baseline = (position * 0.37).sin() * 0.5;
                if index % 97 == 0 {
                    baseline + 0.9
                } else {
                    baseline
                }
            })
            .collect()
    }

    #[test]
    fn a_block_of_32_compresses_more_than_three_times() {
        // Criterio de salida de la fase: ≥ 3× de compresión. Se calcula sobre el búfer
        // codificado —32 bytes de valores más 4 de escala por bloque— y no con una fórmula.
        let values = kv_vector(1_024);
        let quantized = quantize(&values, DEFAULT_BLOCK);
        let ratio = quantized.compression_ratio();
        assert!(ratio >= 3.0, "compresión insuficiente: {ratio:.3}×");
        assert_eq!(quantized.original_bytes(), 1_024 * 4);
        assert_eq!(quantized.encoded_bytes(), 32 * (32 + 4));
    }

    #[test]
    fn the_error_stays_below_one_percent_of_the_peak() {
        let values = kv_vector(1_024);
        let quantized = quantize(&values, DEFAULT_BLOCK);
        let error = reconstruction_error(&values, &quantized);
        assert!(
            error.relative < 0.01,
            "error relativo {:.5} demasiado alto",
            error.relative
        );
        assert!(error.max_abs < 0.01, "error máximo {:.5}", error.max_abs);
    }

    #[test]
    fn a_constant_vector_round_trips_exactly() {
        let values = vec![0.25_f32; 64];
        let quantized = quantize(&values, DEFAULT_BLOCK);
        let restored = dequantize(&quantized);
        for value in restored {
            assert!((value - 0.25).abs() < 1e-6);
        }
    }

    #[test]
    fn a_zero_vector_does_not_divide_by_zero() {
        let values = vec![0.0_f32; 32];
        let quantized = quantize(&values, DEFAULT_BLOCK);
        assert!(dequantize(&quantized).iter().all(|value| *value == 0.0));
        // 32 valores de 1 byte más la escala de 4: 128 / 36. La escala ocupa, y contarla es lo
        // que hace que esta cifra no sea la de un folleto.
        assert!(
            (quantized.compression_ratio() - 128.0 / 36.0).abs() < 1e-9,
            "{}",
            quantized.compression_ratio()
        );
    }

    #[test]
    fn the_last_block_may_be_short() {
        let values = kv_vector(70);
        let quantized = quantize(&values, DEFAULT_BLOCK);
        assert_eq!(quantized.blocks.len(), 3);
        assert_eq!(quantized.blocks[2].values.len(), 6);
        assert_eq!(dequantize(&quantized).len(), 70);
    }

    #[test]
    fn a_zero_block_size_falls_back_to_the_default() {
        let values = kv_vector(32);
        let quantized = quantize(&values, 0);
        assert_eq!(quantized.blocks.len(), 1);
    }

    #[test]
    fn a_single_global_scale_would_be_worse() {
        // Justifica la escala por bloque: con bloques más grandes el error crece.
        let values = kv_vector(1_024);
        let fine = reconstruction_error(&values, &quantize(&values, 16));
        let coarse = reconstruction_error(&values, &quantize(&values, 1_024));
        assert!(
            fine.max_abs <= coarse.max_abs,
            "la escala por bloque no debería empeorar el error: {:.5} frente a {:.5}",
            fine.max_abs,
            coarse.max_abs
        );
    }
}
