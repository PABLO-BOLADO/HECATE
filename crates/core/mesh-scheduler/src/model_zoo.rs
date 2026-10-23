//! Catálogo de variantes de modelo adaptadas al hardware.
//!
//! # Qué es una variante
//!
//! Una **variante** es una concreción ejecutable de un modelo para un perfil de hardware:
//! misma tarea, distinta cuantización, anchura o profundidad. El catálogo no dice "usa
//! `ncm-base`"; dice qué combinaciones existen, cuánta memoria pide cada una y qué
//! precisión y latencia se le conocen. La decisión de cuál usar la toma el selector
//! ([`crate::selector`]) con el perfil medido del nodo.
//!
//! ```text
//!   tarea: "chat"
//!     ├── ncm-chat-fp16       16 bits   7.0 GB   acc 0.912  lat 180 ms
//!     ├── ncm-chat-int8        8 bits   3.5 GB   acc 0.905  lat  95 ms
//!     ├── ncm-chat-int4        4 bits   1.8 GB   acc 0.884  lat  61 ms
//!     └── ncm-chat-ternary   1.58 bits  0.7 GB   acc 0.798  lat  44 ms
//! ```
//!
//! El nodo con 6 GB de VRAM y el portátil de 4 GB de RAM reciben **variantes distintas del
//! mismo catálogo**, que es exactamente el objetivo: adaptar el modelo al hardware medido.
//!
//! # La cuantización como dato, no como eslogan
//!
//! [`Quantization`] conoce sus bits por peso, y de ahí sale la huella residente. Los
//! números de precisión del catálogo son **declarados** (proceden de mediciones publicadas
//! o de la campaña del proyecto), no medidos por este crate: por eso el catálogo es un
//! fichero versionado y auditable, no una constante escondida en el código.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::error::ShardingError;
use crate::profile::NodeProfile;

/// Bits por peso de cada cuantización.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Quantization {
    /// Punto flotante de 16 bits. Máxima fidelidad, máxima huella.
    #[serde(rename = "fp16")]
    Fp16,
    /// Enteros de 8 bits con escala por canal.
    #[serde(rename = "int8")]
    Int8,
    /// Enteros de 4 bits con escala por grupo.
    #[serde(rename = "int4")]
    Int4,
    /// Ternario (1.58 bits): pesos en `{-1, 0, +1}`. Huella mínima.
    #[serde(rename = "ternary")]
    Ternary,
}

impl Quantization {
    /// Bits efectivos por peso.
    ///
    /// El ternario vale `log2(3) ≈ 1.585` bits de información por peso aunque en memoria se
    /// empaquete de otra forma; se usa la entropía porque es la magnitud que explica la
    /// pérdida de precisión.
    #[must_use]
    pub fn bits_per_weight(self) -> f64 {
        match self {
            Self::Fp16 => 16.0,
            Self::Int8 => 8.0,
            Self::Int4 => 4.0,
            Self::Ternary => 3.0_f64.log2(),
        }
    }

    /// Bytes por peso, con empaquetado al byte superior.
    #[must_use]
    pub fn bytes_per_weight(self) -> f64 {
        match self {
            Self::Fp16 => 2.0,
            Self::Int8 => 1.0,
            Self::Int4 => 0.5,
            // Tres valores por peso necesitan 2 bits en la práctica.
            Self::Ternary => 0.25,
        }
    }

    /// Compresión frente a `fp16`.
    #[must_use]
    pub fn compression_vs_fp16(self) -> f64 {
        Self::Fp16.bytes_per_weight() / self.bytes_per_weight()
    }

    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Fp16 => "fp16",
            Self::Int8 => "int8",
            Self::Int4 => "int4",
            Self::Ternary => "ternary",
        }
    }

    /// `true` si la cuantización es agresiva (4 bits o menos).
    #[must_use]
    pub fn is_aggressive(self) -> bool {
        self.bits_per_weight() <= 4.0 + f64::EPSILON
    }

    /// Fracción de aceleración del dispositivo de referencia que esta cuantización exige
    /// para ser una elección razonable.
    ///
    /// No es un requisito de memoria —eso lo dice `storage_gb`— sino de **velocidad
    /// realizada**: una variante de 16 bits en un nodo sin acelerador cabe y funciona, pero
    /// es la peor forma de gastar ese nodo. La escala se compara contra
    /// `NodeCapabilityProfile::acceleration_ratio`, que vale `1.0` con GPU, `0.7` con NPU y
    /// `0.35` sin acelerador; los umbrales están elegidos para que cada clase admita
    /// exactamente un escalón más de precisión que la anterior:
    ///
    /// | Cuantización | Demanda | Admisible en |
    /// | --- | --- | --- |
    /// | `Fp16` | `0.90` | GPU |
    /// | `Int8` | `0.50` | GPU, NPU |
    /// | `Int4` | `0.00` | todas |
    /// | `Ternary` | `0.00` | todas |
    ///
    /// Decisión razonada en `docs/adr/0001-acceleration-ratio.md`.
    #[must_use]
    pub const fn acceleration_demand(self) -> f64 {
        match self {
            Self::Fp16 => 0.90,
            Self::Int8 => 0.50,
            // Las dos agresivas son la red de seguridad del enjambre: si un nodo no puede
            // con ellas, no puede con nada, y el problema es de memoria, no de política.
            Self::Int4 | Self::Ternary => 0.0,
        }
    }

    /// `true` si un nodo con esta fracción de aceleración puede elegir esta cuantización.
    ///
    /// El margen de `1e-9` absorbe el redondeo de las constantes de clase, no una holgura
    /// de política: `0.5 >= 0.5` debe ser cierto con los dos números tal y como están
    /// declarados.
    #[must_use]
    pub fn is_admissible_with(self, acceleration_ratio: f64) -> bool {
        acceleration_ratio + 1e-9 >= self.acceleration_demand()
    }

    /// Las cuatro cuantizaciones, de mayor a menor fidelidad.
    #[must_use]
    pub const fn all() -> [Self; 4] {
        [Self::Fp16, Self::Int8, Self::Int4, Self::Ternary]
    }
}

/// Una variante concreta de un modelo.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ModelVariant {
    /// Identificador único dentro del catálogo.
    pub variant_id: String,
    /// Modelo del que deriva (`ncm-base`, `llama-7b`, ...).
    pub base_model: String,
    /// Tarea que resuelve (`chat`, `vision`, `embedding`, ...).
    pub task: String,
    /// Cuantización aplicada.
    pub quantization: Quantization,
    /// Multiplicador de anchura respecto al modelo base.
    pub width_multiplier: f64,
    /// Capas del transformer en esta variante.
    pub depth: u32,
    /// Parámetros de **esta** variante, en millones.
    pub params_millions: f64,
    /// VRAM mínima declarada, en GB (`0` si la variante es sólo CPU).
    pub min_vram_gb: f64,
    /// RAM mínima declarada, en GB.
    pub min_ram_gb: f64,
    /// Latencia de referencia medida en el dispositivo de referencia del catálogo.
    pub reference_latency_ms: f64,
    /// Precisión esperada en `[0, 1]`.
    pub expected_accuracy: f64,
    /// Energía estimada por petición, en julios.
    pub expected_energy_j: f64,
}

impl ModelVariant {
    /// Huella de **solo los códigos** de los pesos, en GB.
    ///
    /// Es la densidad de información: la que sirve para comparar variantes entre sí
    /// (compresión, precisión por GB). No incluye los metadatos del empaquetado, así que
    /// **no sirve para decidir si una variante cabe**: para eso está
    /// [`ModelVariant::storage_gb`].
    #[must_use]
    pub fn resident_gb(&self) -> f64 {
        self.params_millions * 1e6 * self.quantization.bytes_per_weight() / 1e9
    }

    /// Bytes por peso que ocupa la variante, contando los metadatos del empaquetado.
    ///
    /// Un peso cuantizado no está solo: cada grupo de 32 comparte una escala `f32`. Ignorarla
    /// subestimaba la huella un 25 % en `int4` y un 50 % en ternario, y como `fits` decidía
    /// con esa cifra, un nodo podía aceptar una variante que no cabía y quedarse sin memoria
    /// al cargarla.
    #[must_use]
    pub fn storage_bytes_per_weight(&self) -> f64 {
        let codes = self.quantization.bytes_per_weight();
        match self.quantization {
            // 4 bytes de escala por cada grupo de 32 pesos.
            Quantization::Int4 | Quantization::Ternary => codes + 4.0 / 32.0,
            Quantization::Fp16 | Quantization::Int8 => codes,
        }
    }

    /// Huella real en memoria: códigos más escalas de grupo, en GB.
    #[must_use]
    pub fn storage_gb(&self) -> f64 {
        self.params_millions * 1e6 * self.storage_bytes_per_weight() / 1e9
    }

    /// Valida la coherencia de los metadatos.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si falta un identificador, si la precisión
    /// o la latencia están fuera de rango, o si los mínimos declarados no cubren la huella
    /// real de los pesos.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.variant_id.trim().is_empty() {
            return Err(ShardingError::InvalidConfig(
                "la variante necesita un identificador".to_owned(),
            ));
        }
        if self.task.trim().is_empty() {
            return Err(ShardingError::InvalidConfig(format!(
                "la variante {} no declara tarea",
                self.variant_id
            )));
        }
        if !(0.0..=1.0).contains(&self.expected_accuracy) {
            return Err(ShardingError::InvalidConfig(format!(
                "la variante {} tiene precisión {} fuera de [0,1]",
                self.variant_id, self.expected_accuracy
            )));
        }
        if !(self.reference_latency_ms.is_finite() && self.reference_latency_ms > 0.0) {
            return Err(ShardingError::InvalidConfig(format!(
                "la variante {} necesita una latencia de referencia positiva",
                self.variant_id
            )));
        }
        if self.params_millions <= 0.0 || self.width_multiplier <= 0.0 || self.depth == 0 {
            return Err(ShardingError::InvalidConfig(format!(
                "la variante {} tiene parámetros, anchura o profundidad degenerados",
                self.variant_id
            )));
        }
        // El mínimo declarado debe cubrir la huella real (códigos y escalas), no solo los
        // códigos: es la misma cifra con la que se decide si cabe.
        let declared = self.min_vram_gb.max(self.min_ram_gb);
        let resident = self.storage_gb();
        if declared + 0.01 < resident {
            return Err(ShardingError::InvalidConfig(format!(
                "la variante {} declara {declared:.2} GB pero ocupa {resident:.2} GB con metadatos",
                self.variant_id
            )));
        }
        Ok(())
    }

    /// `true` si la variante cabe en el nodo descrito por `profile`.
    ///
    /// Se deja un 10 % de margen: un nodo cuya memoria útil es exactamente la huella del
    /// modelo no puede ejecutarlo (el runtime, el contexto y la fragmentación también
    /// ocupan). Se compara `storage_gb`, no `resident_gb`: cargar un modelo no puede ignorar
    /// los metadatos que tendrá que reservar.
    ///
    /// `min_vram_gb` describe **cuánta memoria** pide la variante, no la obligación de
    /// ejecutarse en GPU. Un nodo sin acelerador la ejecuta en CPU con su RAM, así que ahí el
    /// mínimo se compara contra la RAM disponible. Tratarlo como requisito de VRAM dejaba a
    /// cualquier portátil sin GPU dedicada condenado a la variante ternaria aunque tuviera
    /// memoria de sobra.
    #[must_use]
    pub fn fits(&self, profile: &NodeProfile) -> bool {
        // Misma regla que `fits_measured`: sin acelerador el modelo vive en RAM y comparte
        // espacio con el sistema. Aquí `NodeProfile` sólo conoce la RAM **total**, así que se
        // aplica el mismo criterio conservador (la mitad) que usa `usable_memory_gb()` cuando
        // no hay memoria libre reportada. Tratar el total como disponible hacía que este
        // camino fuese más optimista que el medido y aceptara variantes en nodos que no las
        // aguantarían.
        let usable = if profile.vram_gb > 0.0 {
            profile.vram_gb
        } else {
            profile.ram_gb * 0.5
        };
        if profile.vram_gb > 0.0 {
            if self.min_vram_gb > 0.0 && profile.vram_gb + 1e-9 < self.min_vram_gb {
                return false;
            }
        } else if usable + 1e-9 < self.min_ram_gb {
            return false;
        }
        self.storage_gb() <= usable * 0.9 + 1e-9
    }

    /// `true` si la variante cabe en el nodo según su perfil **medido**.
    ///
    /// Es la comprobación que usa el selector: `usable_memory_gb` distingue VRAM de RAM
    /// libre, de modo que un nodo sin acelerador no se cree con la memoria que el sistema
    /// está usando.
    #[must_use]
    pub fn fits_measured(&self, profile: &mesh_profiler::NodeCapabilityProfile) -> bool {
        let usable = profile.usable_memory_gb();
        if profile.gpu_vram_gb > 0.0 {
            if self.min_vram_gb > 0.0 && profile.gpu_vram_gb + 1e-9 < self.min_vram_gb {
                return false;
            }
        } else if usable + 1e-9 < self.min_ram_gb {
            return false;
        }
        self.storage_gb() <= usable * 0.9 + 1e-9
    }

    /// Relación precisión por GB de huella: la métrica de "cuánto vale lo que ocupa".
    #[must_use]
    pub fn accuracy_density(&self) -> f64 {
        let footprint = self.resident_gb().max(1e-6);
        self.expected_accuracy / footprint
    }
}

/// Dispositivo de referencia del catálogo.
///
/// La latencia de cada variante está medida en este dispositivo; el selector la reescala
/// con el perfil real del nodo. Sin este dato, `reference_latency_ms` sería un número sin
/// unidades.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct ReferenceDevice {
    /// GFLOPS fp32 medidos del dispositivo de referencia.
    pub cpu_gflops: f64,
    /// Ancho de banda de memoria del dispositivo de referencia, en GB/s.
    pub bandwidth_gbps: f64,
}

impl Default for ReferenceDevice {
    fn default() -> Self {
        Self {
            cpu_gflops: 40.0,
            bandwidth_gbps: 20.0,
        }
    }
}

impl ReferenceDevice {
    /// Valida que la referencia sea utilizable.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si algún valor no es positivo y finito.
    pub fn validate(&self) -> Result<(), ShardingError> {
        for (name, value) in [
            ("cpu_gflops", self.cpu_gflops),
            ("bandwidth_gbps", self.bandwidth_gbps),
        ] {
            if !value.is_finite() || value <= 0.0 {
                return Err(ShardingError::InvalidConfig(format!(
                    "el dispositivo de referencia necesita {name} positivo"
                )));
            }
        }
        Ok(())
    }
}

/// Catálogo de variantes disponibles.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ModelZoo {
    /// Nombre del catálogo.
    pub name: String,
    /// Versión del catálogo; se publica con cada decisión para poder reproducirla.
    pub version: String,
    /// Dispositivo en el que se midieron las latencias de referencia.
    pub reference_device: ReferenceDevice,
    /// Variantes registradas.
    pub variants: Vec<ModelVariant>,
}

impl Default for ModelZoo {
    fn default() -> Self {
        Self::hecate_reference()
    }
}

impl ModelZoo {
    /// Catálogo vacío con la referencia por defecto.
    #[must_use]
    pub fn empty(name: impl Into<String>) -> Self {
        Self {
            name: name.into(),
            version: "0".to_owned(),
            reference_device: ReferenceDevice::default(),
            variants: Vec::new(),
        }
    }

    /// Catálogo de referencia del proyecto: cuatro variantes de chat y dos de embeddings.
    ///
    /// Las cifras de precisión son las declaradas en la campaña del proyecto y están
    /// etiquetadas como tales: son el dato más blando del catálogo y el que hay que
    /// reemplazar primero con mediciones propias.
    #[must_use]
    pub fn hecate_reference() -> Self {
        Self {
            name: "hecate-reference".to_owned(),
            version: "1".to_owned(),
            reference_device: ReferenceDevice::default(),
            variants: vec![
                ModelVariant {
                    variant_id: "ncm-chat-fp16".to_owned(),
                    base_model: "ncm-base".to_owned(),
                    task: "chat".to_owned(),
                    quantization: Quantization::Fp16,
                    width_multiplier: 1.0,
                    depth: 24,
                    params_millions: 3_500.0,
                    min_vram_gb: 7.0,
                    min_ram_gb: 8.0,
                    reference_latency_ms: 180.0,
                    expected_accuracy: 0.912,
                    expected_energy_j: 3.4,
                },
                ModelVariant {
                    variant_id: "ncm-chat-int8".to_owned(),
                    base_model: "ncm-base".to_owned(),
                    task: "chat".to_owned(),
                    quantization: Quantization::Int8,
                    width_multiplier: 1.0,
                    depth: 24,
                    params_millions: 3_500.0,
                    min_vram_gb: 3.5,
                    min_ram_gb: 4.5,
                    reference_latency_ms: 95.0,
                    expected_accuracy: 0.905,
                    expected_energy_j: 1.9,
                },
                ModelVariant {
                    variant_id: "ncm-chat-int4".to_owned(),
                    base_model: "ncm-base".to_owned(),
                    task: "chat".to_owned(),
                    quantization: Quantization::Int4,
                    width_multiplier: 1.0,
                    depth: 24,
                    params_millions: 3_500.0,
                    min_vram_gb: 1.8,
                    min_ram_gb: 2.4,
                    reference_latency_ms: 61.0,
                    expected_accuracy: 0.884,
                    expected_energy_j: 1.2,
                },
                ModelVariant {
                    variant_id: "ncm-chat-ternary".to_owned(),
                    base_model: "ncm-base".to_owned(),
                    task: "chat".to_owned(),
                    quantization: Quantization::Ternary,
                    width_multiplier: 0.75,
                    depth: 16,
                    params_millions: 1_200.0,
                    // Sin VRAM: la ternaria es la variante que corre en CPU.
                    min_vram_gb: 0.0,
                    min_ram_gb: 1.0,
                    reference_latency_ms: 44.0,
                    expected_accuracy: 0.798,
                    expected_energy_j: 0.6,
                },
                ModelVariant {
                    variant_id: "ncm-embed-int8".to_owned(),
                    base_model: "ncm-embed".to_owned(),
                    task: "embedding".to_owned(),
                    quantization: Quantization::Int8,
                    width_multiplier: 1.0,
                    depth: 12,
                    params_millions: 600.0,
                    min_vram_gb: 0.0,
                    min_ram_gb: 0.9,
                    reference_latency_ms: 18.0,
                    expected_accuracy: 0.941,
                    expected_energy_j: 0.2,
                },
                ModelVariant {
                    variant_id: "ncm-embed-int4".to_owned(),
                    base_model: "ncm-embed".to_owned(),
                    task: "embedding".to_owned(),
                    quantization: Quantization::Int4,
                    width_multiplier: 1.0,
                    depth: 12,
                    params_millions: 600.0,
                    min_vram_gb: 0.0,
                    min_ram_gb: 0.6,
                    reference_latency_ms: 12.0,
                    expected_accuracy: 0.928,
                    expected_energy_j: 0.12,
                },
            ],
        }
    }

    /// Carga el catálogo desde JSON.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si el JSON no se parsea o si alguna
    /// variante no valida.
    pub fn from_json(raw: &str) -> Result<Self, ShardingError> {
        let zoo: Self = serde_json::from_str(raw)
            .map_err(|error| ShardingError::InvalidConfig(format!("catálogo ilegible: {error}")))?;
        zoo.validate()?;
        Ok(zoo)
    }

    /// Carga el catálogo desde un fichero.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::Unassignable`] si el fichero no se puede leer y
    /// [`ShardingError::InvalidConfig`] si su contenido no valida.
    pub fn from_path(path: impl AsRef<std::path::Path>) -> Result<Self, ShardingError> {
        let path = path.as_ref();
        let raw = std::fs::read_to_string(path).map_err(|error| {
            ShardingError::Unassignable(format!("no se pudo leer {}: {error}", path.display()))
        })?;
        Self::from_json(&raw)
    }

    /// Serializa el catálogo con indentación, para versionarlo.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si la serialización falla (no debería con
    /// estos tipos).
    pub fn to_json(&self) -> Result<String, ShardingError> {
        serde_json::to_string_pretty(self).map_err(|error| {
            ShardingError::InvalidConfig(format!("catálogo no serializable: {error}"))
        })
    }

    /// Registra una variante validando que no haya identificadores duplicados.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si la variante no valida o si ya existe
    /// otra con el mismo `variant_id`.
    pub fn register(&mut self, variant: ModelVariant) -> Result<(), ShardingError> {
        variant.validate()?;
        if self
            .variants
            .iter()
            .any(|existing| existing.variant_id == variant.variant_id)
        {
            return Err(ShardingError::InvalidConfig(format!(
                "ya existe una variante con identificador {}",
                variant.variant_id
            )));
        }
        self.variants.push(variant);
        Ok(())
    }

    /// Valida el catálogo completo.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si está vacío, si la referencia no sirve
    /// o si alguna variante no valida o se repite.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.name.trim().is_empty() {
            return Err(ShardingError::InvalidConfig(
                "el catálogo necesita un nombre".to_owned(),
            ));
        }
        if self.variants.is_empty() {
            return Err(ShardingError::InvalidConfig(
                "el catálogo no tiene variantes".to_owned(),
            ));
        }
        self.reference_device.validate()?;
        let mut seen: BTreeSet<&str> = BTreeSet::new();
        for variant in &self.variants {
            variant.validate()?;
            if !seen.insert(variant.variant_id.as_str()) {
                return Err(ShardingError::InvalidConfig(format!(
                    "identificador de variante duplicado: {}",
                    variant.variant_id
                )));
            }
        }
        Ok(())
    }

    /// Variantes de una tarea, en orden de identificador para que la salida sea estable.
    #[must_use]
    pub fn variants_for_task(&self, task: &str) -> Vec<&ModelVariant> {
        let mut selected: Vec<&ModelVariant> = self
            .variants
            .iter()
            .filter(|variant| variant.task == task)
            .collect();
        selected.sort_by(|left, right| left.variant_id.cmp(&right.variant_id));
        selected
    }

    /// Tareas registradas.
    #[must_use]
    pub fn tasks(&self) -> Vec<String> {
        let mut tasks: Vec<String> = self
            .variants
            .iter()
            .map(|variant| variant.task.clone())
            .collect::<BTreeSet<String>>()
            .into_iter()
            .collect();
        tasks.sort();
        tasks
    }

    /// Variante por identificador.
    #[must_use]
    pub fn by_id(&self, variant_id: &str) -> Option<&ModelVariant> {
        self.variants
            .iter()
            .find(|variant| variant.variant_id == variant_id)
    }

    /// Número de variantes.
    #[must_use]
    pub fn len(&self) -> usize {
        self.variants.len()
    }

    /// `true` si el catálogo está vacío.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.variants.is_empty()
    }

    /// Variantes que caben en el nodo para una tarea.
    #[must_use]
    pub fn feasible(&self, task: &str, profile: &NodeProfile) -> Vec<&ModelVariant> {
        self.variants_for_task(task)
            .into_iter()
            .filter(|variant| variant.fits(profile))
            .collect()
    }

    /// Variantes que caben en el nodo medido para una tarea.
    #[must_use]
    pub fn feasible_measured(
        &self,
        task: &str,
        profile: &mesh_profiler::NodeCapabilityProfile,
    ) -> Vec<&ModelVariant> {
        self.variants_for_task(task)
            .into_iter()
            .filter(|variant| variant.fits_measured(profile))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic,
        clippy::float_cmp
    )]

    use super::*;

    fn workstation() -> NodeProfile {
        NodeProfile::new("geekom", 24.0, 64.0)
    }

    fn laptop() -> NodeProfile {
        NodeProfile::new("t14", 6.0, 16.0)
    }

    fn old_node() -> NodeProfile {
        NodeProfile::new("viejo", 0.0, 4.0)
    }

    #[test]
    fn quantization_knows_its_bit_width() {
        assert_eq!(Quantization::Fp16.bits_per_weight(), 16.0);
        assert_eq!(Quantization::Int8.bits_per_weight(), 8.0);
        assert_eq!(Quantization::Int4.bits_per_weight(), 4.0);
        assert!((Quantization::Ternary.bits_per_weight() - 1.585).abs() < 0.001);
        assert!(Quantization::Int4.is_aggressive());
        assert!(!Quantization::Int8.is_aggressive());
    }

    #[test]
    fn compression_matches_the_byte_width() {
        assert_eq!(Quantization::Fp16.compression_vs_fp16(), 1.0);
        assert_eq!(Quantization::Int8.compression_vs_fp16(), 2.0);
        assert_eq!(Quantization::Int4.compression_vs_fp16(), 4.0);
        assert_eq!(Quantization::Ternary.compression_vs_fp16(), 8.0);
        assert_eq!(Quantization::all().len(), 4);
    }

    #[test]
    fn resident_footprint_follows_quantization() {
        let zoo = ModelZoo::hecate_reference();
        let fp16 = zoo.by_id("ncm-chat-fp16").expect("existe");
        let int4 = zoo.by_id("ncm-chat-int4").expect("existe");
        assert!((fp16.resident_gb() - 7.0).abs() < 0.01);
        assert!((int4.resident_gb() - 1.75).abs() < 0.01);
        assert!(fp16.resident_gb() > int4.resident_gb() * 3.9);
    }

    #[test]
    fn reference_catalog_is_valid() {
        let zoo = ModelZoo::hecate_reference();
        zoo.validate().expect("catálogo válido");
        assert_eq!(zoo.len(), 6);
        assert!(!zoo.is_empty());
        assert_eq!(zoo.tasks(), vec!["chat".to_owned(), "embedding".to_owned()]);
    }

    #[test]
    fn variants_are_ordered_and_filtered_by_task() {
        let zoo = ModelZoo::hecate_reference();
        let chat = zoo.variants_for_task("chat");
        assert_eq!(chat.len(), 4);
        let identifiers: Vec<&str> = chat
            .iter()
            .map(|variant| variant.variant_id.as_str())
            .collect();
        let mut sorted = identifiers.clone();
        sorted.sort_unstable();
        assert_eq!(identifiers, sorted);
        assert_eq!(zoo.variants_for_task("no-existe").len(), 0);
    }

    #[test]
    fn feasibility_separates_the_park() {
        let zoo = ModelZoo::hecate_reference();
        // La workstation con 24 GB de VRAM puede con las cuatro variantes de chat.
        assert_eq!(zoo.feasible("chat", &workstation()).len(), 4);
        // El portátil con 6 GB no puede con fp16 (pide 7 GB de VRAM).
        let laptop_feasible = zoo.feasible("chat", &laptop());
        assert_eq!(laptop_feasible.len(), 3);
        assert!(
            laptop_feasible
                .iter()
                .all(|variant| variant.variant_id != "ncm-chat-fp16")
        );
        // Un nodo sin GPU y 4 GB de RAM sólo puede con la ternaria.
        let old_feasible = zoo.feasible("chat", &old_node());
        assert_eq!(old_feasible.len(), 1);
        assert_eq!(old_feasible[0].variant_id, "ncm-chat-ternary");
    }

    #[test]
    fn json_roundtrip_preserves_the_catalog() {
        let zoo = ModelZoo::hecate_reference();
        let json = zoo.to_json().expect("serializa");
        let restored = ModelZoo::from_json(&json).expect("parsea");
        assert_eq!(zoo, restored);
        assert!(json.contains("\"ternary\""));
    }

    #[test]
    fn json_rejects_invalid_content() {
        assert!(ModelZoo::from_json("{ no es json }").is_err());
        let mut broken = ModelZoo::hecate_reference();
        broken.variants[0].expected_accuracy = 1.5;
        assert!(broken.validate().is_err());
    }

    #[test]
    fn register_rejects_duplicates() {
        let mut zoo = ModelZoo::hecate_reference();
        let duplicate = zoo.by_id("ncm-chat-int8").expect("existe").clone();
        assert!(zoo.register(duplicate.clone()).is_err());
        let mut fresh = ModelZoo::empty("vacio");
        assert!(fresh.register(duplicate).is_ok());
        assert_eq!(fresh.len(), 1);
    }

    #[test]
    fn validation_rejects_degenerate_catalogs() {
        let mut zoo = ModelZoo::hecate_reference();
        zoo.variants.clear();
        assert!(zoo.validate().is_err());
        let mut unnamed = ModelZoo::hecate_reference();
        unnamed.name = " ".to_owned();
        assert!(unnamed.validate().is_err());
        let mut bad_reference = ModelZoo::hecate_reference();
        bad_reference.reference_device.cpu_gflops = 0.0;
        assert!(bad_reference.validate().is_err());
    }

    #[test]
    fn variant_validation_catches_inconsistent_minimums() {
        let mut lying = ModelZoo::hecate_reference().variants[0].clone();
        lying.min_vram_gb = 1.0;
        lying.min_ram_gb = 1.0;
        assert!(
            lying.validate().is_err(),
            "7 GB de pesos no caben en mínimos de 1 GB"
        );
        let mut no_latency = ModelZoo::hecate_reference().variants[0].clone();
        no_latency.reference_latency_ms = 0.0;
        assert!(no_latency.validate().is_err());
        let mut no_depth = ModelZoo::hecate_reference().variants[0].clone();
        no_depth.depth = 0;
        assert!(no_depth.validate().is_err());
    }

    #[test]
    fn accuracy_density_favours_aggressive_quantization() {
        let zoo = ModelZoo::hecate_reference();
        let fp16 = zoo.by_id("ncm-chat-fp16").expect("existe");
        let ternary = zoo.by_id("ncm-chat-ternary").expect("existe");
        assert!(ternary.accuracy_density() > fp16.accuracy_density());
    }

    #[test]
    fn catalog_can_be_loaded_from_a_file() {
        let zoo = ModelZoo::hecate_reference();
        let path = std::env::temp_dir().join("hecate-zoo-test.json");
        std::fs::write(&path, zoo.to_json().expect("serializa")).expect("escribe");
        let loaded = ModelZoo::from_path(&path).expect("carga");
        assert_eq!(loaded, zoo);
        let _ = std::fs::remove_file(&path);
        assert!(ModelZoo::from_path("/ruta/inexistente/zoo.json").is_err());
    }
}
