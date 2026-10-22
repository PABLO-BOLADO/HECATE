//! Perfil de hardware de un nodo del enjambre.
//!
//! El [`NodeProfile`] es la entrada de [`crate::plan_swarm`] y de
//! [`crate::growth_decision`]: sin perfiles fiables el planificador reparte capas a
//! ciegas y el protocolo de crecimiento elige mal dónde expandir.
//!
//! La puntuación de extensión sigue el marco de **FSENNL** (*Federated Self-Expanding
//! Neural Network Learning*): una combinación lineal de la capacidad del dispositivo
//! menos su coste de acceso. FSENNL la usa junto con la información de Fisher de los
//! parámetros para decidir *cuándo* y *dónde* expandir; aquí se usa la parte de
//! dispositivo, que es la que el plano de control puede observar sin tocar los tensores.

use serde::{Deserialize, Serialize};

use crate::{capacity::NodeCapacity, error::ShardingError, weights::CapacityWeights};

/// Peso de la VRAM en la puntuación de extensión.
pub const EXTENSION_W_VRAM: f64 = 1.0;

/// Peso de la NPU en la puntuación de extensión.
///
/// La NPU pesa más que la VRAM porque un nodo con NPU puede ejecutar fragmentos
/// completos sin competir por el bus de memoria de la GPU.
pub const EXTENSION_W_NPU: f64 = 1.5;

/// Penalización por milisegundo de latencia declarada.
pub const EXTENSION_W_LATENCY: f64 = 0.05;

/// Peso de la RAM del sistema (donde viven los expertos NCM).
pub const EXTENSION_W_RAM: f64 = 0.25;

/// Pesos de la puntuación de extensión.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct ExtensionWeights {
    /// Peso de la VRAM.
    pub vram: f64,
    /// Peso de la RAM.
    pub ram: f64,
    /// Peso de la NPU.
    pub npu: f64,
    /// Penalización por milisegundo de latencia.
    pub latency: f64,
    /// Umbral a partir del cual el nodo puede albergar un tramo nuevo.
    pub extend_threshold: f64,
    /// Capas nuevas que aporta cada GB de VRAM al extender la profundidad.
    pub layers_per_vram_gb: f64,
}

impl Default for ExtensionWeights {
    fn default() -> Self {
        Self {
            vram: EXTENSION_W_VRAM,
            ram: EXTENSION_W_RAM,
            npu: EXTENSION_W_NPU,
            latency: EXTENSION_W_LATENCY,
            extend_threshold: 6.0,
            layers_per_vram_gb: 1.0,
        }
    }
}

impl ExtensionWeights {
    /// Valida que los pesos sean finitos, no negativos y que el umbral lo sea.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::InvalidWeights`] si algún valor no es finito o es
    /// negativo.
    pub fn validate(self) -> Result<Self, ShardingError> {
        let values = [
            self.vram,
            self.ram,
            self.npu,
            self.latency,
            self.extend_threshold,
            self.layers_per_vram_gb,
        ];
        if values
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
        {
            return Err(ShardingError::InvalidWeights(
                "los pesos de extensión deben ser finitos y no negativos".to_owned(),
            ));
        }
        if self.vram == 0.0 && self.ram == 0.0 && self.npu == 0.0 {
            return Err(ShardingError::InvalidWeights(
                "al menos uno de vram, ram o npu debe ser positivo".to_owned(),
            ));
        }
        Ok(self)
    }
}

const fn default_latency_ms() -> f64 {
    1.0
}

/// Perfil declarado por un nodo: hardware, telomerasa y modelos locales.
///
/// Todos los campos numéricos son no negativos y `latency_ms` debe ser estrictamente
/// positivo (un nodo sin latencia declarada no existe). La validación se hace en
/// [`NodeProfile::validate`] para poder informar del campo exacto al deserializar.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NodeProfile {
    /// Identificador estable y único dentro del enjambre.
    pub node_id: String,
    /// VRAM utilizable en gigabytes.
    pub vram_gb: f64,
    /// RAM del sistema en gigabytes.
    pub ram_gb: f64,
    /// Potencia de la NPU en TOPS (0 si no hay NPU).
    #[serde(default)]
    pub npu_tops: f64,
    /// Latencia base medida hacia el nodo, en milisegundos.
    #[serde(default = "default_latency_ms")]
    pub latency_ms: f64,
    /// `true` si el nodo puede ceder carga neuronal por `Telomerase`.
    #[serde(default)]
    pub has_telomerase: bool,
    /// Modelos locales que el nodo sabe ejecutar por su cuenta.
    #[serde(default)]
    pub local_models: Vec<String>,
}

impl NodeProfile {
    /// Crea un perfil con NPU, telomerasa y modelos locales vacíos.
    #[must_use]
    pub fn new(node_id: impl Into<String>, vram_gb: f64, ram_gb: f64) -> Self {
        Self {
            node_id: node_id.into(),
            vram_gb,
            ram_gb,
            npu_tops: 0.0,
            latency_ms: default_latency_ms(),
            has_telomerase: false,
            local_models: Vec::new(),
        }
    }

    /// Añade NPU declarada.
    #[must_use]
    pub const fn with_npu(mut self, npu_tops: f64) -> Self {
        self.npu_tops = npu_tops;
        self
    }

    /// Fija la latencia base declarada.
    #[must_use]
    pub const fn with_latency_ms(mut self, latency_ms: f64) -> Self {
        self.latency_ms = latency_ms;
        self
    }

    /// Marca el nodo como capaz de ceder carga neuronal.
    #[must_use]
    pub const fn with_telomerase(mut self, has_telomerase: bool) -> Self {
        self.has_telomerase = has_telomerase;
        self
    }

    /// Registra el modelo local que ejecuta el nodo (IA autónoma).
    #[must_use]
    pub fn with_local_model(mut self, model_id: impl Into<String>) -> Self {
        self.local_models.push(model_id.into());
        self
    }

    /// Valida los rangos de todos los campos.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::NoNodes`] si el identificador está vacío y
    /// [`ShardingError::InvalidWeights`] si algún valor está fuera de rango.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.node_id.is_empty() {
            return Err(ShardingError::NoNodes);
        }
        let axes = [
            ("vram_gb", self.vram_gb),
            ("ram_gb", self.ram_gb),
            ("npu_tops", self.npu_tops),
            ("latency_ms", self.latency_ms),
        ];
        for (name, value) in axes {
            if !value.is_finite() || value < 0.0 {
                return Err(ShardingError::InvalidWeights(format!(
                    "{}: {name} debe ser finito y no negativo ({value})",
                    self.node_id
                )));
            }
        }
        if self.latency_ms <= 0.0 {
            return Err(ShardingError::InvalidWeights(format!(
                "{}: latency_ms debe ser positivo ({})",
                self.node_id, self.latency_ms
            )));
        }
        if self.local_models.iter().any(String::is_empty) {
            return Err(ShardingError::InvalidWeights(format!(
                "{}: local_models no puede contener identificadores vacíos",
                self.node_id
            )));
        }
        Ok(())
    }

    /// Puntuación de extensión inspirada en FSENNL.
    ///
    /// ```text
    /// score = w_vram·vram + w_ram·ram + w_npu·npu - w_latency·latency_ms
    /// ```
    ///
    /// Se recalcula en el plano de control en lugar de confiar en el valor que anuncia
    /// el nodo: un nodo puede mentir (o estar desactualizado) y el crecimiento no debe
    /// depender de una cifra que no se puede auditar.
    ///
    /// # Errors
    /// Propaga los errores de [`NodeProfile::validate`] y de [`ExtensionWeights::validate`].
    pub fn extension_score(&self, weights: ExtensionWeights) -> Result<f64, ShardingError> {
        self.validate()?;
        let weights = weights.validate()?;
        Ok(self.score_with(weights))
    }

    /// Puntuación de extensión sin validar (uso interno tras validar en lote).
    pub(crate) fn score_with(&self, weights: ExtensionWeights) -> f64 {
        weights.vram * self.vram_gb + weights.ram * self.ram_gb + weights.npu * self.npu_tops
            - weights.latency * self.latency_ms
    }

    /// Indica si el nodo supera el umbral para albergar un tramo nuevo.
    ///
    /// # Errors
    /// Propaga los errores de validación.
    pub fn can_extend_depth(&self, weights: ExtensionWeights) -> Result<bool, ShardingError> {
        Ok(self.extension_score(weights)? >= weights.extend_threshold)
    }

    /// `true` si el nodo tiene una IA local propia capaz de aportar carga neuronal.
    #[must_use]
    pub fn has_local_intelligence(&self) -> bool {
        self.has_telomerase && !self.local_models.is_empty()
    }

    /// Convierte el perfil en la capacidad que consume el planificador de capas.
    ///
    /// La carga instantánea y la dirección de red no forman parte del perfil estático:
    /// las rellena el orquestador con la telemetría del nodo.
    #[must_use]
    pub fn to_capacity(&self) -> NodeCapacity {
        NodeCapacity::new(self.node_id.clone(), self.vram_gb, self.ram_gb)
            .with_npu(self.npu_tops)
            .with_latency_ms(self.latency_ms)
    }

    /// Construye un perfil desde la capacidad declarada por un nodo.
    #[must_use]
    pub fn from_capacity(capacity: &NodeCapacity) -> Self {
        Self {
            node_id: capacity.node_id.clone(),
            vram_gb: capacity.vram_gb,
            ram_gb: capacity.ram_gb,
            npu_tops: capacity.npu_tops,
            latency_ms: capacity.latency_ms,
            has_telomerase: false,
            local_models: Vec::new(),
        }
    }

    /// Capacidad de reparto equivalente, con los pesos de capacidad dados.
    ///
    /// # Errors
    /// Propaga los errores de validación de ambos.
    pub fn capacity_score(&self, weights: CapacityWeights) -> Result<f64, ShardingError> {
        self.to_capacity().capacity_score(weights)
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;

    #[test]
    fn builder_sets_safe_defaults() {
        let profile = NodeProfile::new("n1", 6.0, 32.0);
        assert_eq!(profile.node_id, "n1");
        assert_eq!(profile.latency_ms, 1.0);
        assert!(!profile.has_telomerase);
        assert_eq!(profile.local_models.len(), 0);
        assert!(!profile.has_local_intelligence());
        assert!(profile.validate().is_ok());
    }

    #[test]
    fn score_rewards_capacity_and_punishes_latency() {
        let weights = ExtensionWeights::default();
        let fast = NodeProfile::new("fast", 6.0, 32.0).with_latency_ms(1.0);
        let slow = NodeProfile::new("slow", 6.0, 32.0).with_latency_ms(40.0);
        assert!(fast.extension_score(weights).unwrap() > slow.extension_score(weights).unwrap());

        let npu = NodeProfile::new("npu", 0.0, 16.0).with_npu(8.0);
        assert!(npu.extension_score(weights).unwrap() > 0.0);
    }

    #[test]
    fn score_is_deterministic_and_linear() {
        let weights = ExtensionWeights::default();
        let profile = NodeProfile::new("p", 4.0, 16.0)
            .with_npu(2.0)
            .with_latency_ms(3.0);
        let expected =
            weights.vram * 4.0 + weights.ram * 16.0 + weights.npu * 2.0 - weights.latency * 3.0;
        assert_eq!(profile.extension_score(weights).unwrap(), expected);
        assert_eq!(
            profile.extension_score(weights).unwrap(),
            profile.extension_score(weights).unwrap()
        );
    }

    #[test]
    fn validation_rejects_bad_values() {
        let mut profile = NodeProfile::new("p", 1.0, 1.0);
        profile.latency_ms = 0.0;
        assert!(profile.validate().is_err());

        let mut profile = NodeProfile::new("p", -1.0, 1.0);
        profile.node_id = "p".to_owned();
        assert!(profile.validate().is_err());

        let mut profile = NodeProfile::new("", 1.0, 1.0);
        profile.vram_gb = 1.0;
        assert!(matches!(profile.validate(), Err(ShardingError::NoNodes)));
    }

    #[test]
    fn local_intelligence_requires_both_flags() {
        let model_only = NodeProfile::new("a", 1.0, 8.0).with_local_model("ncm-tiny");
        assert!(!model_only.has_local_intelligence());

        let telomerase_only = NodeProfile::new("b", 1.0, 8.0).with_telomerase(true);
        assert!(!telomerase_only.has_local_intelligence());

        let both = NodeProfile::new("c", 1.0, 8.0)
            .with_telomerase(true)
            .with_local_model("ncm-tiny");
        assert!(both.has_local_intelligence());
    }

    #[test]
    fn extension_threshold_is_honoured() {
        let weights = ExtensionWeights::default();
        let weak = NodeProfile::new("weak", 0.0, 0.5).with_latency_ms(50.0);
        assert!(!weak.can_extend_depth(weights).unwrap());

        let strong = NodeProfile::new("strong", 24.0, 64.0).with_npu(16.0);
        assert!(strong.can_extend_depth(weights).unwrap());
    }

    #[test]
    fn capacity_conversion_roundtrips() {
        let profile = NodeProfile::new("p", 6.0, 32.0)
            .with_npu(8.0)
            .with_latency_ms(4.0);
        let capacity = profile.to_capacity();
        let back = NodeProfile::from_capacity(&capacity);
        assert_eq!(back.node_id, profile.node_id);
        assert_eq!(back.vram_gb, profile.vram_gb);
        assert_eq!(back.npu_tops, profile.npu_tops);
        assert!(!back.has_telomerase);
    }
}
