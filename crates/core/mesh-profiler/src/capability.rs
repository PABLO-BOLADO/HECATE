//! Perfil de capacidad de un nodo y clasificación por tiers.
//!
//! # El principio: medir, no asumir
//!
//! Ningún campo de [`NodeCapabilityProfile`] se rellena con un valor "típico" de una
//! marca de portátil. Cada uno viene de un benchmark ejecutado en ese nodo concreto, y
//! [`FieldSource`] registra **de dónde salió cada número**:
//!
//! * [`FieldSource::Measured`] — lo midió un benchmark de este crate.
//! * [`FieldSource::Detected`] — lo reportó el sistema operativo o el driver (RAM total,
//!   nombre de la GPU, tipo de disco).
//! * [`FieldSource::Declared`] — lo declaró el operador en la configuración del nodo
//!   (por ejemplo, los TOPS de una NPU, que ninguna API portable expone).
//! * [`FieldSource::Absent`] — no se pudo obtener; el campo vale cero y **no se inventa**.
//!
//! La distinción importa: un TOPS de NPU declarado no es lo mismo que un GFLOPS medido, y
//! quien lea el perfil debe poder distinguirlos sin confiar en la buena fe del formateador.
//!
//! # Clasificación
//!
//! [`classify_tier`] usa umbrales sobre una puntuación escalar: es determinista y
//! explicable, y sirve cuando hay pocos nodos. [`classify_tier_from_history`] usa K-Means
//! sobre el histórico de perfiles (el enfoque de ASA para IoT heterogéneo): los tiers
//! salen de los datos y se recolocan solos cuando entra hardware nuevo. Las dos funciones
//! comparten la misma puntuación de capacidad, así que un tier por umbrales y un tier por
//! clúster son comparables.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::error::ProfilerError;

/// Número de features del vector de capacidad (sin la latencia, que entra con signo
/// negativo en la puntuación).
pub const FEATURE_COUNT: usize = 5;

/// Valores de referencia para normalizar la puntuación: un nodo que los alcance vale 1.0
/// en cada componente.
///
/// Orden: GFLOPS fp32, ancho de banda GB/s, VRAM GB, RAM GB, TOPS de NPU.
pub const CAPABILITY_REFERENCE: [f64; FEATURE_COUNT] = [100.0, 50.0, 8.0, 16.0, 10.0];

/// Peso de cada componente en la puntuación de capacidad.
///
/// La VRAM y la NPU pesan más porque son lo que decide si un modelo entra o no; la RAM
/// pesa menos porque un nodo con poca RAM y buena GPU sigue sirviendo variantes pequeñas.
pub const CAPABILITY_WEIGHTS: [f64; FEATURE_COUNT] = [1.0, 0.8, 1.5, 0.5, 1.5];

/// Peso de la latencia de red en la puntuación (penaliza, no premia).
pub const LATENCY_WEIGHT: f64 = 0.3;

/// Escala de la latencia para la penalización, en milisegundos.
///
/// La latencia entra como `LATENCY_WEIGHT · ln(1 + ms / LATENCY_SCALE_MS)`: a 1 ms el
/// castigo es despreciable, a 10 ms ronda 0.2 puntos y a 100 ms llega a 0.72. Sin esta
/// escala, un nodo modesto con 2 ms de red quedaba con puntuación negativa y el tier se
/// volvía ilegible.
pub const LATENCY_SCALE_MS: f64 = 10.0;

/// Fracción de aceleración del dispositivo de referencia que aporta una GPU.
///
/// La referencia del catálogo se midió en una máquina con GPU, así que una GPU define la
/// clase completa. Decisión razonada en `docs/adr/0001-acceleration-ratio.md`.
pub const REFERENCE_CLASS: f64 = 1.0;

/// Fracción de aceleración que aporta una NPU cuando no hay GPU.
///
/// Es una **decisión de política, no una medida**: separa la clase «acelerador de propósito
/// específico» de la clase CPU sin atribuirle una velocidad que no se ha medido.
pub const NPU_CLASS: f64 = 0.70;

/// Fracción de aceleración de un nodo sin GPU ni NPU.
///
/// Vale menos que `1.0` porque la latencia de referencia del catálogo se midió **con**
/// acelerador: comparar una medida de GPU contra un rendimiento de CPU como si fueran la
/// misma clase de máquina es exactamente el error que corrigió el ADR 0001.
pub const CPU_ONLY_CLASS: f64 = 0.35;

/// Origen de un campo del perfil.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FieldSource {
    /// Medido por un benchmark de este crate.
    Measured,
    /// Reportado por el sistema operativo o el driver.
    Detected,
    /// Declarado por el operador; no verificado.
    Declared,
    /// No disponible.
    Absent,
}

impl FieldSource {
    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Measured => "measured",
            Self::Detected => "detected",
            Self::Declared => "declared",
            Self::Absent => "absent",
        }
    }

    /// `true` si el valor procede de una medición real.
    #[must_use]
    pub const fn is_trustworthy(self) -> bool {
        matches!(self, Self::Measured | Self::Detected)
    }
}

/// Tipo de almacenamiento, según lo reportado por el sistema.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StorageKind {
    /// Unidad de estado sólido.
    Ssd,
    /// Disco mecánico.
    Hdd,
    /// El sistema no lo distingue.
    Unknown,
}

impl StorageKind {
    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Ssd => "ssd",
            Self::Hdd => "hdd",
            Self::Unknown => "unknown",
        }
    }

    /// Penalización de latencia al cargar pesos desde este medio, en milisegundos por GB.
    ///
    /// Un SSD NVMe sostiene del orden de 2 GB/s (≈ 0.5 ms/GB); un disco mecánico, unos
    /// 120 MB/s (≈ 8 ms/GB). Se usa para estimar el arranque en frío de una variante.
    #[must_use]
    pub const fn cold_load_ms_per_gb(self) -> f64 {
        match self {
            Self::Ssd => 0.6,
            Self::Hdd => 9.0,
            Self::Unknown => 4.0,
        }
    }
}

/// Tier de capacidad de un nodo.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CapabilityTier {
    /// Hardware antiguo o muy limitado: sólo variantes pequeñas y agresivamente
    /// cuantizadas.
    Low,
    /// Hardware de gama media: variantes intermedias.
    Mid,
    /// Hardware con acelerador dedicado: puede alojar las variantes mayores.
    High,
}

impl CapabilityTier {
    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Low => "low",
            Self::Mid => "mid",
            Self::High => "high",
        }
    }

    /// Tope de huella de memoria que un nodo de este tier debería pedir, en GB.
    ///
    /// No es un límite duro del selector (que decide con el perfil completo): es una guía
    /// para descartar variantes absurdas antes de puntuarlas.
    #[must_use]
    pub const fn max_footprint_gb(self) -> f64 {
        match self {
            Self::Low => 2.0,
            Self::Mid => 8.0,
            Self::High => 48.0,
        }
    }

    /// Las tres variantes, de menor a mayor.
    #[must_use]
    pub const fn all() -> [Self; 3] {
        [Self::Low, Self::Mid, Self::High]
    }
}

/// Umbrales de la clasificación escalar.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct TierThresholds {
    /// Puntuación a partir de la cual el nodo es [`CapabilityTier::High`].
    pub high: f64,
    /// Puntuación a partir de la cual el nodo es [`CapabilityTier::Mid`]; por debajo,
    /// [`CapabilityTier::Low`].
    pub low: f64,
}

impl Default for TierThresholds {
    fn default() -> Self {
        Self {
            high: 6.0,
            low: 1.8,
        }
    }
}

impl TierThresholds {
    /// Valida que los umbrales estén ordenados y sean finitos.
    ///
    /// # Errors
    ///
    /// Devuelve [`ProfilerError::InvalidProfile`] si `low >= high` o alguno no es finito.
    pub fn validate(&self) -> Result<(), ProfilerError> {
        if !self.high.is_finite() || !self.low.is_finite() {
            return Err(ProfilerError::InvalidProfile(
                "los umbrales de tier deben ser finitos".to_owned(),
            ));
        }
        if self.low >= self.high {
            return Err(ProfilerError::InvalidProfile(format!(
                "el umbral bajo ({}) debe ser menor que el alto ({})",
                self.low, self.high
            )));
        }
        Ok(())
    }
}

/// Perfil de capacidad de un nodo heterogéneo.
///
/// Todos los campos numéricos son no negativos. Un acelerador ausente vale `0.0` y queda
/// con [`FieldSource::Absent`]: es la diferencia entre "no tiene GPU" y "no se miró".
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct NodeCapabilityProfile {
    /// Identificador del nodo en la malla.
    pub node_id: String,
    /// Núcleos lógicos disponibles.
    pub cpu_cores: u32,
    /// Frecuencia nominal del primer núcleo, en GHz.
    pub cpu_ghz: f64,
    /// Rendimiento medido en una multiplicación de matrices fp32, en GFLOPS.
    pub cpu_gflops: f64,
    /// Memoria total del sistema, en GB.
    pub ram_gb: f64,
    /// Memoria disponible en el momento del perfilado, en GB.
    pub ram_available_gb: f64,
    /// Ancho de banda de memoria medido, en GB/s.
    pub memory_bandwidth_gbps: f64,
    /// VRAM del acelerador detectado, en GB (`0.0` si no hay ninguno).
    pub gpu_vram_gb: f64,
    /// Nombre del acelerador detectado.
    pub gpu_name: Option<String>,
    /// TOPS de la NPU. Sólo se rellena si el operador lo declara.
    pub npu_tops: f64,
    /// Tipo de almacenamiento.
    pub disk_type: StorageKind,
    /// Lectura secuencial medida, en MB/s.
    pub disk_read_mbps: f64,
    /// Latencia de red de ida y vuelta medida contra el bucle local, en ms.
    pub network_latency_ms: f64,
    /// Contención observada del host en `[0, 1]`: `0` es un nodo ocioso.
    pub current_load: f64,
    /// Origen de cada campo, por nombre.
    pub sources: BTreeMap<String, FieldSource>,
    /// Marca de tiempo del perfilado (ms desde la época Unix).
    pub profiled_unix_ms: u64,
}

impl NodeCapabilityProfile {
    /// Perfil vacío con todo a cero y todos los campos marcados como ausentes.
    #[must_use]
    pub fn empty(node_id: impl Into<String>) -> Self {
        let mut sources = BTreeMap::new();
        for field in [
            "cpu_cores",
            "cpu_ghz",
            "cpu_gflops",
            "ram_gb",
            "ram_available_gb",
            "memory_bandwidth_gbps",
            "gpu_vram_gb",
            "npu_tops",
            "disk_type",
            "disk_read_mbps",
            "network_latency_ms",
            "current_load",
        ] {
            sources.insert(field.to_owned(), FieldSource::Absent);
        }
        Self {
            node_id: node_id.into(),
            cpu_cores: 0,
            cpu_ghz: 0.0,
            cpu_gflops: 0.0,
            ram_gb: 0.0,
            ram_available_gb: 0.0,
            memory_bandwidth_gbps: 0.0,
            gpu_vram_gb: 0.0,
            gpu_name: None,
            npu_tops: 0.0,
            disk_type: StorageKind::Unknown,
            disk_read_mbps: 0.0,
            network_latency_ms: 0.0,
            current_load: 0.0,
            sources,
            profiled_unix_ms: 0,
        }
    }

    /// Declara los TOPS de NPU (no medibles de forma portable).
    #[must_use]
    pub fn with_declared_npu(mut self, npu_tops: f64) -> Self {
        self.npu_tops = npu_tops;
        self.sources
            .insert("npu_tops".to_owned(), FieldSource::Declared);
        self
    }

    /// Marca el origen de un campo concreto.
    pub fn set_source(&mut self, field: &str, source: FieldSource) {
        self.sources.insert(field.to_owned(), source);
    }

    /// Origen registrado para un campo.
    #[must_use]
    pub fn source(&self, field: &str) -> FieldSource {
        self.sources
            .get(field)
            .copied()
            .unwrap_or(FieldSource::Absent)
    }

    /// Valida que el perfil pueda usarse para decidir.
    ///
    /// # Errors
    ///
    /// Devuelve [`ProfilerError::InvalidProfile`] si falta el identificador, si algún
    /// campo es negativo o no finito, o si no hay ninguna capacidad medida.
    pub fn validate(&self) -> Result<(), ProfilerError> {
        if self.node_id.trim().is_empty() {
            return Err(ProfilerError::InvalidProfile(
                "el perfil necesita un identificador de nodo".to_owned(),
            ));
        }
        for (name, value) in self.numeric_fields() {
            if !value.is_finite() || value < 0.0 {
                return Err(ProfilerError::InvalidProfile(format!(
                    "{name} debe ser finito y no negativo, vale {value}"
                )));
            }
        }
        if self.cpu_gflops <= 0.0 && self.gpu_vram_gb <= 0.0 && self.npu_tops <= 0.0 {
            return Err(ProfilerError::InvalidProfile(
                "el perfil no tiene ninguna capacidad de cómputo medida".to_owned(),
            ));
        }
        Ok(())
    }

    fn numeric_fields(&self) -> [(&'static str, f64); 10] {
        [
            ("cpu_ghz", self.cpu_ghz),
            ("cpu_gflops", self.cpu_gflops),
            ("ram_gb", self.ram_gb),
            ("ram_available_gb", self.ram_available_gb),
            ("memory_bandwidth_gbps", self.memory_bandwidth_gbps),
            ("gpu_vram_gb", self.gpu_vram_gb),
            ("npu_tops", self.npu_tops),
            ("disk_read_mbps", self.disk_read_mbps),
            ("network_latency_ms", self.network_latency_ms),
            ("current_load", self.current_load),
        ]
    }

    /// Vector de features para agrupar: cómputo, memoria, aceleradores.
    #[must_use]
    pub fn feature_vector(&self) -> Vec<f64> {
        vec![
            self.cpu_gflops,
            self.memory_bandwidth_gbps,
            self.gpu_vram_gb,
            self.ram_gb,
            self.npu_tops,
        ]
    }

    /// Puntuación escalar de capacidad.
    ///
    /// Suma cada componente ponderada por su referencia y resta una penalización
    /// logarítmica por latencia de red. La latencia entra con signo negativo porque un nodo
    /// lento en red encarece **todos** los tramos del pipeline, pero con peso logarítmico
    /// para que 100 ms no anulen una GPU buena.
    #[must_use]
    pub fn capability_score(&self) -> f64 {
        let features = self.feature_vector();
        let mut score = 0.0;
        for index in 0..FEATURE_COUNT {
            score += CAPABILITY_WEIGHTS[index] * (features[index] / CAPABILITY_REFERENCE[index]);
        }
        score - LATENCY_WEIGHT * (1.0 + self.network_latency_ms / LATENCY_SCALE_MS).ln()
    }

    /// `true` si hay algún acelerador utilizable (GPU con VRAM o NPU).
    #[must_use]
    pub fn is_accelerated(&self) -> bool {
        self.gpu_vram_gb > 0.0 || self.npu_tops > 0.0
    }

    /// Memoria total aprovechable para pesos: VRAM primero y, si no hay acelerador,
    /// memoria del sistema.
    ///
    /// Es la magnitud que usa la selección de variantes para decidir si un modelo entra.
    #[must_use]
    pub fn usable_memory_gb(&self) -> f64 {
        if self.gpu_vram_gb > 0.0 {
            self.gpu_vram_gb
        } else if self.ram_available_gb > 0.0 {
            // Sin acelerador el modelo vive en RAM y comparte espacio con el sistema: se
            // ofrece la parte libre, no el total.
            self.ram_available_gb
        } else {
            // Si el sistema no reportó memoria libre, se asume la mitad del total y se
            // deja constancia de que es una estimación, no una medida.
            self.ram_gb * 0.5
        }
    }

    /// Presión de memoria del nodo en `[0, 1]` (`1` es memoria llena).
    #[must_use]
    pub fn memory_pressure(&self) -> f64 {
        if self.ram_gb <= 0.0 {
            return 0.0;
        }
        ((self.ram_gb - self.ram_available_gb) / self.ram_gb).clamp(0.0, 1.0)
    }

    /// Fracción de la aceleración del **dispositivo de referencia** que este nodo puede usar.
    ///
    /// No es "cuánto más rápido que una CPU": es "qué parte del acelerador de referencia
    /// tiene este nodo". El catálogo declara la latencia de cada variante medida en esa
    /// referencia, que tiene GPU; comparar una latencia medida en GPU contra un rendimiento
    /// de CPU como si fueran la misma clase de máquina es el error que este ratio evita.
    ///
    /// Toma exactamente tres valores —`1.0` con GPU, `0.7` con NPU, `0.35` sin acelerador—
    /// y la decisión está razonada en `docs/adr/0001-acceleration-ratio.md`. Son **valores
    /// de política, no medidas**: separan tres clases, no predicen milisegundos.
    #[must_use]
    pub fn acceleration_ratio(&self) -> f64 {
        if self.gpu_vram_gb > 0.0 {
            REFERENCE_CLASS
        } else if self.npu_tops > 0.0 {
            NPU_CLASS
        } else {
            CPU_ONLY_CLASS
        }
    }

    /// Ganancia de velocidad atribuida a la VRAM del acelerador, sin clase de nodo.
    ///
    /// Es la parte **física** del multiplicador de latencia: de `1×` sin GPU a `~12×` con
    /// 24 GB, con saturación, porque más VRAM no acelera indefinidamente la misma capa. El
    /// perfil no transporta un GFLOPS de GPU medido, así que se deriva de la VRAM; es una
    /// aproximación declarada como tal y sustituible cuando se mida.
    ///
    /// Se combina con [`Self::acceleration_ratio`] en la predicción de latencia. Están
    /// separadas a propósito: ésta ordena dos GPU distintas entre sí, y el ratio ordena
    /// GPU contra NPU contra CPU. Mezclarlas en un solo número impediría cambiar una
    /// política sin mover la otra.
    #[must_use]
    pub fn accelerator_speedup(&self) -> f64 {
        if self.gpu_vram_gb <= 0.0 {
            return 1.0;
        }
        1.0 + 11.0 * (self.gpu_vram_gb / (self.gpu_vram_gb + 8.0))
    }
}

impl Default for NodeCapabilityProfile {
    fn default() -> Self {
        Self::empty("unnamed")
    }
}

/// Clasifica el nodo por umbrales sobre su puntuación de capacidad.
///
/// # Errors
///
/// Devuelve [`ProfilerError::InvalidProfile`] si el perfil o los umbrales no son válidos.
pub fn classify_tier(
    profile: &NodeCapabilityProfile,
    thresholds: TierThresholds,
) -> Result<CapabilityTier, ProfilerError> {
    thresholds.validate()?;
    profile.validate()?;
    Ok(tier_for_score(profile.capability_score(), thresholds))
}

fn tier_for_score(score: f64, thresholds: TierThresholds) -> CapabilityTier {
    if score >= thresholds.high {
        CapabilityTier::High
    } else if score >= thresholds.low {
        CapabilityTier::Mid
    } else {
        CapabilityTier::Low
    }
}

/// Resultado de un agrupamiento K-Means.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct KMeansOutcome {
    /// Centroides finales.
    pub centroids: Vec<Vec<f64>>,
    /// Clúster asignado a cada punto, en el orden de entrada.
    pub assignments: Vec<usize>,
    /// Suma de distancias al cuadrado al centroide propio.
    pub inertia: f64,
    /// Iteraciones ejecutadas hasta converger.
    pub iterations: usize,
}

/// K-Means con inicialización por punto más lejano.
///
/// Se eligió el punto más lejano (y no `k-means++` aleatorio) por determinismo: dos
/// ejecuciones con el mismo histórico producen el mismo agrupamiento, lo que permite
/// publicar y reproducir el resultado.
///
/// # Errors
///
/// Devuelve [`ProfilerError::Classification`] si no hay puntos, si `k` es cero o mayor que
/// el número de puntos, o si las dimensiones no coinciden.
pub fn kmeans(
    points: &[Vec<f64>],
    k: usize,
    max_iterations: usize,
) -> Result<KMeansOutcome, ProfilerError> {
    if points.is_empty() {
        return Err(ProfilerError::Classification(
            "no hay puntos que agrupar".to_owned(),
        ));
    }
    if k == 0 || k > points.len() {
        return Err(ProfilerError::Classification(format!(
            "k={k} no es válido para {} puntos",
            points.len()
        )));
    }
    let dimension = points[0].len();
    if points.iter().any(|point| point.len() != dimension) {
        return Err(ProfilerError::Classification(
            "los puntos no tienen la misma dimensión".to_owned(),
        ));
    }
    if dimension == 0 {
        return Err(ProfilerError::Classification(
            "los puntos no tienen dimensiones".to_owned(),
        ));
    }

    let mut centroids: Vec<Vec<f64>> = Vec::with_capacity(k);
    // Semilla 0: el punto de mayor norma (el "más capaz").
    let mut first = 0_usize;
    let mut best_norm = f64::NEG_INFINITY;
    for (index, point) in points.iter().enumerate() {
        let norm = point.iter().map(|value| value * value).sum::<f64>();
        if norm > best_norm {
            best_norm = norm;
            first = index;
        }
    }
    centroids.push(points[first].clone());
    while centroids.len() < k {
        let mut farthest = 0_usize;
        let mut best_distance = f64::NEG_INFINITY;
        for (index, point) in points.iter().enumerate() {
            let distance = centroids
                .iter()
                .map(|centroid| squared_distance(point, centroid))
                .fold(f64::INFINITY, f64::min);
            if distance > best_distance {
                best_distance = distance;
                farthest = index;
            }
        }
        centroids.push(points[farthest].clone());
    }

    let mut assignments = vec![0_usize; points.len()];
    let mut iterations = 0_usize;
    for _ in 0..max_iterations {
        iterations += 1;
        let mut changed = false;
        for (index, point) in points.iter().enumerate() {
            let mut closest = 0_usize;
            let mut best = f64::INFINITY;
            for (cluster, centroid) in centroids.iter().enumerate() {
                let distance = squared_distance(point, centroid);
                if distance < best {
                    best = distance;
                    closest = cluster;
                }
            }
            if assignments[index] != closest {
                assignments[index] = closest;
                changed = true;
            }
        }
        let mut sums = vec![vec![0.0_f64; dimension]; k];
        let mut counts = vec![0_usize; k];
        for (index, point) in points.iter().enumerate() {
            let cluster = assignments[index];
            counts[cluster] += 1;
            for (slot, value) in sums[cluster].iter_mut().zip(point.iter()) {
                *slot += value;
            }
        }
        for (cluster, sum) in sums.iter().enumerate() {
            if counts[cluster] > 0 {
                for (slot, value) in centroids[cluster].iter_mut().zip(sum.iter()) {
                    *slot = value / counts[cluster] as f64;
                }
            }
        }
        if !changed {
            break;
        }
    }

    let inertia = points
        .iter()
        .enumerate()
        .map(|(index, point)| squared_distance(point, &centroids[assignments[index]]))
        .sum();

    Ok(KMeansOutcome {
        centroids,
        assignments,
        inertia,
        iterations,
    })
}

fn squared_distance(left: &[f64], right: &[f64]) -> f64 {
    left.iter()
        .zip(right.iter())
        .map(|(a, b)| (a - b) * (a - b))
        .sum()
}

/// Clasifica el nodo agrupando su perfil con el histórico (enfoque de ASA).
///
/// A diferencia de [`classify_tier`], aquí los tiers **no** están fijados de antemano: los
/// define la distribución real del parque de nodos. Un clúster entero de portátiles
/// antiguos tendrá igualmente un tier `High` (el mejor de los suyos), que es justo lo que
/// se quiere: la etiqueta es relativa al parque, no a un ideal absoluto.
///
/// # Errors
///
/// Devuelve [`ProfilerError::InvalidProfile`] si el perfil no es válido o
/// [`ProfilerError::Classification`] si no hay histórico suficiente (se necesitan al menos
/// tres puntos para tres clusters).
pub fn classify_tier_from_history(
    profile: &NodeCapabilityProfile,
    history: &[NodeCapabilityProfile],
) -> Result<CapabilityTier, ProfilerError> {
    profile.validate()?;
    let mut points: Vec<Vec<f64>> = history
        .iter()
        .filter(|entry| entry.validate().is_ok())
        .map(NodeCapabilityProfile::feature_vector)
        .collect();
    if points.len() < 2 {
        return Err(ProfilerError::Classification(
            "se necesitan al menos dos perfiles históricos válidos para agrupar".to_owned(),
        ));
    }
    points.push(profile.feature_vector());
    let target_index = points.len() - 1;
    let clusters = points.len().min(3);
    let outcome = kmeans(&points, clusters, 64)?;

    // Ordena los centroides por capacidad y asigna tiers de menor a mayor.
    let mut ranked: Vec<(usize, f64)> = outcome
        .centroids
        .iter()
        .enumerate()
        .map(|(index, centroid)| (index, centroid_score(centroid)))
        .collect();
    ranked.sort_by(|left, right| left.1.total_cmp(&right.1));
    let mut tier_of_cluster = vec![CapabilityTier::Low; outcome.centroids.len()];
    for (position, (cluster, _)) in ranked.iter().enumerate() {
        tier_of_cluster[*cluster] = match position {
            0 => CapabilityTier::Low,
            position if position == ranked.len() - 1 => CapabilityTier::High,
            _ => CapabilityTier::Mid,
        };
    }
    Ok(tier_of_cluster[outcome.assignments[target_index]])
}

fn centroid_score(centroid: &[f64]) -> f64 {
    let mut score = 0.0;
    for index in 0..FEATURE_COUNT.min(centroid.len()) {
        score += CAPABILITY_WEIGHTS[index] * (centroid[index] / CAPABILITY_REFERENCE[index]);
    }
    score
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

    fn workstation() -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: "geekom".to_owned(),
            cpu_cores: 16,
            cpu_ghz: 4.2,
            cpu_gflops: 180.0,
            ram_gb: 64.0,
            ram_available_gb: 48.0,
            memory_bandwidth_gbps: 60.0,
            gpu_vram_gb: 24.0,
            gpu_name: Some("RTX 3080".to_owned()),
            npu_tops: 0.0,
            disk_type: StorageKind::Ssd,
            disk_read_mbps: 3200.0,
            network_latency_ms: 0.15,
            current_load: 0.1,
            sources: BTreeMap::new(),
            profiled_unix_ms: 1,
        }
    }

    fn thinkpad() -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: "t14".to_owned(),
            cpu_cores: 8,
            cpu_ghz: 2.6,
            cpu_gflops: 42.0,
            ram_gb: 16.0,
            ram_available_gb: 9.0,
            memory_bandwidth_gbps: 22.0,
            gpu_vram_gb: 4.0,
            gpu_name: Some("Radeon 680M".to_owned()),
            npu_tops: 0.0,
            disk_type: StorageKind::Ssd,
            disk_read_mbps: 1900.0,
            network_latency_ms: 0.4,
            current_load: 0.2,
            sources: BTreeMap::new(),
            profiled_unix_ms: 1,
        }
    }

    fn old_laptop() -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: "viejo".to_owned(),
            cpu_cores: 2,
            cpu_ghz: 1.6,
            cpu_gflops: 6.0,
            ram_gb: 4.0,
            ram_available_gb: 1.2,
            memory_bandwidth_gbps: 7.0,
            gpu_vram_gb: 0.0,
            gpu_name: None,
            npu_tops: 0.0,
            disk_type: StorageKind::Hdd,
            disk_read_mbps: 110.0,
            network_latency_ms: 1.8,
            current_load: 0.35,
            sources: BTreeMap::new(),
            profiled_unix_ms: 1,
        }
    }

    #[test]
    fn empty_profile_marks_everything_absent() {
        let profile = NodeCapabilityProfile::empty("x");
        assert_eq!(profile.source("cpu_gflops"), FieldSource::Absent);
        assert_eq!(profile.source("npu_tops"), FieldSource::Absent);
        assert!(profile.capability_score() <= 0.0);
        assert!(
            profile.validate().is_err(),
            "un perfil a cero no sirve para decidir"
        );
    }

    #[test]
    fn capacity_score_orders_the_cluster() {
        let workstation_score = workstation().capability_score();
        let thinkpad_score = thinkpad().capability_score();
        let old_score = old_laptop().capability_score();
        assert!(workstation_score > thinkpad_score);
        assert!(thinkpad_score > old_score);
        assert!(old_score > 0.0);
    }

    #[test]
    fn thresholds_classify_the_three_nodes_as_expected() {
        let thresholds = TierThresholds::default();
        assert_eq!(
            classify_tier(&workstation(), thresholds).expect("clasifica"),
            CapabilityTier::High
        );
        assert_eq!(
            classify_tier(&thinkpad(), thresholds).expect("clasifica"),
            CapabilityTier::Mid
        );
        assert_eq!(
            classify_tier(&old_laptop(), thresholds).expect("clasifica"),
            CapabilityTier::Low
        );
    }

    #[test]
    fn latency_penalty_is_logarithmic_not_disqualifying() {
        let mut fast = workstation();
        let mut slow = workstation();
        slow.network_latency_ms = 100.0;
        let drop = fast.capability_score() - slow.capability_score();
        assert!(drop > 0.0, "la latencia debe penalizar");
        assert!(
            drop < 2.5,
            "una penalización lineal anularía el nodo; la caída fue {drop}"
        );
        // Un nodo con GPU sigue siendo mejor que uno sin ella aunque tenga 100 ms.
        assert!(slow.capability_score() > old_laptop().capability_score());
        fast.node_id = "fast".to_owned();
    }

    #[test]
    fn validation_rejects_negative_and_non_finite_values() {
        let mut broken = workstation();
        broken.ram_gb = -1.0;
        assert!(broken.validate().is_err());
        let mut infinite = workstation();
        infinite.cpu_gflops = f64::INFINITY;
        assert!(infinite.validate().is_err());
        let mut anonymous = workstation();
        anonymous.node_id = "  ".to_owned();
        assert!(anonymous.validate().is_err());
    }

    #[test]
    fn validation_requires_some_compute_capacity() {
        let mut inert = NodeCapabilityProfile::empty("inerte");
        inert.cpu_gflops = 0.0;
        inert.gpu_vram_gb = 0.0;
        inert.npu_tops = 0.0;
        assert!(inert.validate().is_err());
        // Con NPU declarada ya hay capacidad declarada.
        let declared = inert.with_declared_npu(5.0);
        assert!(declared.validate().is_ok());
        assert_eq!(declared.source("npu_tops"), FieldSource::Declared);
    }

    #[test]
    fn usable_memory_prefers_vram_and_falls_back_to_free_ram() {
        assert_eq!(workstation().usable_memory_gb(), 24.0);
        // Sin GPU se ofrece la RAM libre; si no hay dato, la mitad del total.
        let mut ram_only = old_laptop();
        ram_only.ram_available_gb = 1.2;
        assert_eq!(ram_only.usable_memory_gb(), 1.2);
        ram_only.ram_available_gb = 0.0;
        assert_eq!(ram_only.usable_memory_gb(), 2.0);
    }

    #[test]
    fn memory_pressure_is_a_bounded_ratio() {
        assert!((workstation().memory_pressure() - 0.25).abs() < 1e-9);
        let mut full = workstation();
        full.ram_available_gb = 0.0;
        assert_eq!(full.memory_pressure(), 1.0);
        let mut empty = NodeCapabilityProfile::empty("x");
        empty.ram_gb = 0.0;
        assert_eq!(empty.memory_pressure(), 0.0);
    }

    #[test]
    fn acceleration_ratio_has_three_classes() {
        // Con GPU el nodo pertenece a la clase del dispositivo de referencia.
        assert_eq!(workstation().acceleration_ratio(), REFERENCE_CLASS);
        assert_eq!(thinkpad().acceleration_ratio(), REFERENCE_CLASS);
        // Sin GPU ni NPU es la clase CPU: menos de la referencia, no igual.
        assert_eq!(old_laptop().acceleration_ratio(), CPU_ONLY_CLASS);
        // Con NPU declarada y sin GPU, la clase intermedia.
        let npu_only = old_laptop().with_declared_npu(11.0);
        assert_eq!(npu_only.acceleration_ratio(), NPU_CLASS);
        // La clase depende de que el acelerador exista, no de su tamaño: una GPU modesta
        // sigue siendo referencia, y su tamaño lo cobra `accelerator_speedup`.
        let mut tiny = old_laptop();
        tiny.gpu_vram_gb = 0.5;
        assert_eq!(tiny.acceleration_ratio(), REFERENCE_CLASS);
        // Y el orden es estricto: CPU < NPU < GPU. Es lo que hace monótono el techo de
        // cuantización del selector. Se compara lo que devuelven los perfiles, no las
        // constantes, para que el test siga teniendo sentido si algún día el ratio deja de
        // ser una constante y pasa a medirse.
        let cpu_class = old_laptop().acceleration_ratio();
        let npu_class = npu_only.acceleration_ratio();
        let gpu_class = workstation().acceleration_ratio();
        assert!(
            cpu_class < npu_class,
            "{cpu_class} debería ser menor que {npu_class}"
        );
        assert!(
            npu_class < gpu_class,
            "{npu_class} debería ser menor que {gpu_class}"
        );
    }

    #[test]
    fn accelerator_speedup_saturates_with_vram() {
        assert_eq!(old_laptop().accelerator_speedup(), 1.0);
        let small = thinkpad().accelerator_speedup();
        let big = workstation().accelerator_speedup();
        assert!(small > 1.0);
        assert!(big > small);
        assert!(big < 12.0, "la ganancia debe saturar, fue {big}");
    }

    #[test]
    fn storage_penalty_grows_for_mechanical_disks() {
        assert!(StorageKind::Hdd.cold_load_ms_per_gb() > StorageKind::Ssd.cold_load_ms_per_gb());
        assert!(StorageKind::Unknown.cold_load_ms_per_gb() > 0.0);
        assert_eq!(StorageKind::Ssd.as_str(), "ssd");
    }

    #[test]
    fn kmeans_separates_the_three_groups() {
        let points = vec![
            workstation().feature_vector(),
            thinkpad().feature_vector(),
            old_laptop().feature_vector(),
            workstation().feature_vector(),
            thinkpad().feature_vector(),
            old_laptop().feature_vector(),
        ];
        let outcome = kmeans(&points, 3, 64).expect("agrupa");
        assert_eq!(outcome.centroids.len(), 3);
        assert_eq!(outcome.assignments.len(), 6);
        // Los tres primeros y sus repetidos deben caer en el mismo clúster.
        assert_eq!(outcome.assignments[0], outcome.assignments[3]);
        assert_eq!(outcome.assignments[1], outcome.assignments[4]);
        assert_eq!(outcome.assignments[2], outcome.assignments[5]);
        // Y los tres grupos deben ser distintos entre sí.
        let mut clusters = vec![
            outcome.assignments[0],
            outcome.assignments[1],
            outcome.assignments[2],
        ];
        clusters.sort_unstable();
        clusters.dedup();
        assert_eq!(clusters.len(), 3);
        assert!(outcome.inertia >= 0.0);
        assert!(outcome.iterations >= 1);
    }

    #[test]
    fn kmeans_is_deterministic() {
        let points: Vec<Vec<f64>> = (0..12)
            .map(|index| {
                let base = f64::from(index);
                vec![base, base * 2.0, base * 0.5, base + 1.0, base * 0.25]
            })
            .collect();
        let first = kmeans(&points, 3, 32).expect("agrupa");
        let second = kmeans(&points, 3, 32).expect("agrupa");
        assert_eq!(first, second);
    }

    #[test]
    fn kmeans_rejects_degenerate_inputs() {
        let points = vec![vec![1.0, 2.0]];
        assert!(kmeans(&[], 1, 8).is_err());
        assert!(kmeans(&points, 0, 8).is_err());
        assert!(kmeans(&points, 5, 8).is_err());
        assert!(kmeans(&[vec![1.0, 2.0], vec![1.0]], 2, 8).is_err());
        assert!(kmeans(&[vec![], vec![]], 2, 8).is_err());
    }

    #[test]
    fn historical_classification_orders_the_park() {
        let history = vec![workstation(), thinkpad(), thinkpad(), old_laptop()];
        let high = classify_tier_from_history(&workstation(), &history).expect("clasifica");
        let low = classify_tier_from_history(&old_laptop(), &history).expect("clasifica");
        assert_eq!(high, CapabilityTier::High);
        assert_eq!(low, CapabilityTier::Low);
    }

    #[test]
    fn historical_classification_is_relative_to_the_park() {
        // El tier sale de los datos: un nodo que en un parque potente sería "low" puede
        // ser el mejor de un parque modesto.
        let weak_park = vec![old_laptop(), old_laptop()];
        let strong_park = vec![workstation(), thinkpad()];
        let mid_range = thinkpad();
        let weakest = old_laptop();
        assert_eq!(
            classify_tier_from_history(&mid_range, &weak_park).expect("clasifica"),
            CapabilityTier::High,
            "el mejor de un parque débil debe ser high"
        );
        assert_eq!(
            classify_tier_from_history(&weakest, &strong_park).expect("clasifica"),
            CapabilityTier::Low,
            "el peor de un parque potente debe ser low"
        );
        assert!(classify_tier_from_history(&weakest, &[]).is_err());
    }

    #[test]
    fn thresholds_validate_ordering() {
        assert!(TierThresholds::default().validate().is_ok());
        assert!(
            TierThresholds {
                high: 1.0,
                low: 2.0
            }
            .validate()
            .is_err()
        );
        assert!(
            TierThresholds {
                high: f64::NAN,
                low: 1.0
            }
            .validate()
            .is_err()
        );
    }

    #[test]
    fn tiers_expose_footprint_guidance() {
        assert!(CapabilityTier::High.max_footprint_gb() > CapabilityTier::Mid.max_footprint_gb());
        assert!(CapabilityTier::Mid.max_footprint_gb() > CapabilityTier::Low.max_footprint_gb());
        assert_eq!(CapabilityTier::all().len(), 3);
        assert_eq!(CapabilityTier::Low.as_str(), "low");
        assert!(FieldSource::Measured.is_trustworthy());
        assert!(!FieldSource::Declared.is_trustworthy());
    }
}
