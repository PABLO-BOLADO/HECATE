//! Pesos de la puntuación de capacidad.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::error::ShardingError;

/// Pesos por defecto: `VRAM*2 + RAM*0.5 + NPU*1.5` con penalización de latencia.
///
/// La VRAM pesa el doble que la RAM porque en una NCM es el recurso escaso: los
/// expertos y el contexto compiten por ella, mientras que la RAM del sistema es
/// abundante en los equipos domésticos.
pub const DEFAULT_WEIGHTS: CapacityWeights = CapacityWeights {
    vram: 2.0,
    ram: 0.5,
    npu: 1.5,
    latency: 0.25,
};

/// Pesos relativos de la puntuación de capacidad.
///
/// Se normalizan antes de usarse, de modo que solo importan sus proporciones. Los
/// cuatro campos deben ser no negativos y sumar más de cero.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct CapacityWeights {
    /// Peso de la VRAM.
    pub vram: f64,
    /// Peso de la RAM del sistema.
    pub ram: f64,
    /// Peso de la NPU (TOPS).
    pub npu: f64,
    /// Peso de la penalización por latencia declarada.
    pub latency: f64,
}

impl Default for CapacityWeights {
    fn default() -> Self {
        DEFAULT_WEIGHTS
    }
}

impl CapacityWeights {
    /// Alias constante de [`DEFAULT_WEIGHTS`] para usarlo en contextos `const`.
    pub const DEFAULT: Self = DEFAULT_WEIGHTS;

    /// Normaliza los pesos para que sumen 1.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::InvalidWeights`] si algún peso es negativo o si la
    /// suma no es estrictamente positiva.
    pub fn normalized(self) -> Result<Self, ShardingError> {
        let values = [self.vram, self.ram, self.npu, self.latency];
        if values
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
        {
            return Err(ShardingError::InvalidWeights(
                "los pesos deben ser finitos y no negativos".to_owned(),
            ));
        }
        let total: f64 = values.iter().sum();
        if total <= 0.0 {
            return Err(ShardingError::InvalidWeights(
                "la suma de los pesos debe ser positiva".to_owned(),
            ));
        }
        Ok(Self {
            vram: self.vram / total,
            ram: self.ram / total,
            npu: self.npu / total,
            latency: self.latency / total,
        })
    }

    /// Convierte los pesos en un mapa para publicarlos en telemetría.
    #[must_use]
    pub fn as_map(self) -> BTreeMap<String, f64> {
        BTreeMap::from([
            ("latency".to_owned(), self.latency),
            ("npu".to_owned(), self.npu),
            ("ram".to_owned(), self.ram),
            ("vram".to_owned(), self.vram),
        ])
    }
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
    fn normalization_sums_to_one() {
        let weights = CapacityWeights::default().normalized().expect("válidos");
        let total = weights.vram + weights.ram + weights.npu + weights.latency;
        assert!((total - 1.0).abs() < 1e-12);
        assert!(weights.vram > weights.ram);
    }

    #[test]
    fn rejects_negative_or_zero_weights() {
        let negative = CapacityWeights {
            vram: -1.0,
            ..CapacityWeights::default()
        };
        assert!(negative.normalized().is_err());
        let zero = CapacityWeights {
            vram: 0.0,
            ram: 0.0,
            npu: 0.0,
            latency: 0.0,
        };
        assert!(zero.normalized().is_err());
    }

    #[test]
    fn map_contains_every_axis() {
        let map = CapacityWeights::default().as_map();
        assert_eq!(map.len(), 4);
        assert!((map["vram"] - 2.0).abs() < f64::EPSILON);
    }
}
