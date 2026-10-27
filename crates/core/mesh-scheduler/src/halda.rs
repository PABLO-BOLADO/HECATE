//! Asignación de capas consciente de la heterogeneidad, al estilo **Halda**.
//!
//! # El problema
//!
//! El reparto de [`assign_layers`](crate::assign_layers) es proporcional a la capacidad de
//! cada nodo, lo que funciona cuando todos los nodos se parecen. En un enjambre real no se
//! parecen: un portátil sin GPU y una torre con dos aceleradores comparten pipeline, y el
//! primero tarda **veinte veces más** por capa. Repartir por capacidad sigue dando al nodo
//! lento una fracción grande, y como el TPOT de un pipeline lo fija **su etapa más lenta**,
//! esa fracción gobierna la latencia de todo el sistema.
//!
//! # La idea
//!
//! Halda reparte por **tiempo**, no por capacidad: cada nodo recibe tantas capas como para
//! tardar lo mismo que los demás. Si `c_i` es el coste de una capa en el nodo `i` y hay `T`
//! capas, el reparto `L_i = T · (1/c_i) / Σ(1/c_j)` hace que **todas las etapas tarden
//! exactamente** `T / Σ(1/c_j)`.
//!
//! Eso no es una heurística afortunada: es el óptimo del problema
//! `min max_i (L_i · c_i)` sujeto a `Σ L_i = T`, porque igualar las etapas es la única forma
//! de que ninguna pueda bajarse sin subir otra. Y de ahí sale la propiedad que los tests
//! fijan: **el TPOT de Halda nunca es peor que el de un reparto uniforme**, para cualquier
//! conjunto de nodos. El reparto uniforme da `(T/N) · c_max`, y como
//! `Σ(1/c_j) ≥ N/c_max`, se cumple `N/Σ(1/c_j) ≤ c_max`.
//!
//! ```text
//!   uniforme  ──►  etapa lenta ────────────────────┐
//!                  etapa rápida ──────┐            ├─ TPOT = la más lenta
//!                  etapa rápida ────┐  │            │
//!   Halda     ──►  etapa ─────────────┐            │
//!                  etapa ─────────────┤  iguales   ├─ TPOT = cualquiera
//!                  etapa ─────────────┘            │
//! ```
//!
//! # Lo que este módulo no hace
//!
//! No mide nada: el coste por capa sale de [`node_throughput`](crate::partition::node_throughput),
//! que es un modelo de juguete sobre el perfil declarado. Cuando exista una medida real de
//! *tokens* por segundo por nodo, el único sitio que hay que cambiar es [`ms_per_layer`]. El
//! reparto de grano fino —partir una capa en atención y FFN— es otra cosa y vive en
//! [`plan_fine_grained`](crate::plan_fine_grained).

use serde::{Deserialize, Serialize};

use crate::{
    error::ShardingError,
    partition::{MS_PER_LAYER, ModelProfile, SYNC_MS_PER_CUT, node_throughput},
    plan::LayerRange,
    profile::NodeProfile,
};

/// Bytes por parámetro con el que se estima la memoria de los pesos.
///
/// `2.0` = fp16, el formato de referencia. La cuantización concreta la elige el *model zoo*
/// según el acelerador del nodo (ADR 0001); aquí se usa el caso más exigente para que un plan
/// que quepa en fp16 quepa también en cualquier variante más comprimida.
pub const BYTES_PER_PARAM: f64 = 2.0;

/// Memoria utilizable de un nodo en gigabytes.
///
/// Misma proporción que `node_capacity` —la VRAM cuenta entera, la RAM aporta una fracción—
/// pero en **gigabytes**, no en «capas-equivalentes»: aquí lo que se pregunta es cuánto peso
/// cabe, y para eso hace falta el tamaño del modelo.
#[must_use]
pub fn usable_memory_gb(profile: &NodeProfile) -> f64 {
    (0.9_f64.mul_add(profile.vram_gb, 0.06 * profile.ram_gb)).max(0.0)
}

/// Throughput de referencia al que corresponde [`MS_PER_LAYER`].
///
/// El modelo dice «1,5 ms por capa en un nodo de throughput 8». Los nodos más lentos escalan
/// hacia arriba de forma inversamente proporcional y los más rápidos hacia abajo. Es la misma
/// constante que usa el reparto de grano fino, para que las dos planificaciones hablen del
/// mismo tiempo.
pub const HALDA_REFERENCE_THROUGHPUT: f64 = 8.0;

/// Opciones del reparto Halda.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct HaldaOptions {
    /// Variación de latencia de red entre nodos, en milisegundos.
    ///
    /// No es el RTT: es la **dispersión**. El TPOT de un pipeline no depende del retardo
    /// medio —que se puede solapar— sino de lo que se desvía, porque cada etapa espera a la
    /// anterior.
    pub network_jitter_ms: f64,
    /// Coste de sincronización por corte de etapa, en milisegundos.
    pub sync_ms_per_cut: f64,
    /// Coste de una capa en un nodo de *throughput* de referencia, en milisegundos.
    ///
    /// Es el parámetro que permite barrer hardware: con `1.5` se modela una GPU de gama alta
    /// y con `20` un portátil antiguo. El reparto **no cambia** con este valor —lo que cambia
    /// es la escala de tiempo—, pero la comparación contra el reparto uniforme sí: cuanto más
    /// lento es el hardware, más caro sale darle el mismo tramo que a uno rápido.
    pub compute_latency_ms: f64,
    /// Capas mínimas por nodo; 0 permite nodos espectadores.
    pub min_layers_per_node: u32,
    /// Latencia declarada a partir de la cual un nodo se considera rezagado.
    ///
    /// Un nodo más lento que este umbral **no recibe capas del pipeline principal**: se queda
    /// fuera `del` reparto y queda disponible como respaldo. La razón es física: en un pipeline
    /// por capas, el TPOT lo fija la etapa más lenta, así que un nodo con `latency_ms = 5000`
    /// no «aporta poco», aporta **negativo** — todo el pipeline espera por él.
    ///
    /// `None` desactiva el filtro (comportamiento previo a `v1.5.0`).
    pub max_latency_ms: Option<f64>,
}

impl Default for HaldaOptions {
    fn default() -> Self {
        Self {
            network_jitter_ms: 0.0,
            sync_ms_per_cut: SYNC_MS_PER_CUT,
            compute_latency_ms: MS_PER_LAYER,
            min_layers_per_node: 1,
            max_latency_ms: None,
        }
    }
}

impl HaldaOptions {
    /// Opciones con una dispersión de red concreta.
    #[must_use]
    pub const fn with_jitter(network_jitter_ms: f64) -> Self {
        Self {
            network_jitter_ms,
            sync_ms_per_cut: SYNC_MS_PER_CUT,
            compute_latency_ms: MS_PER_LAYER,
            min_layers_per_node: 1,
            max_latency_ms: None,
        }
    }

    /// Opciones con un coste de cómputo de referencia distinto.
    #[must_use]
    pub const fn with_compute_latency(compute_latency_ms: f64) -> Self {
        Self {
            network_jitter_ms: 0.0,
            sync_ms_per_cut: SYNC_MS_PER_CUT,
            compute_latency_ms,
            min_layers_per_node: 1,
            max_latency_ms: None,
        }
    }

    /// Excluye del pipeline a los nodos que superen este umbral de latencia.
    #[must_use]
    pub const fn with_max_latency(mut self, max_latency_ms: f64) -> Self {
        self.max_latency_ms = Some(max_latency_ms);
        self
    }

    fn validate(self) -> Result<Self, ShardingError> {
        if !self.network_jitter_ms.is_finite() || self.network_jitter_ms < 0.0 {
            return Err(ShardingError::InvalidConfig(
                "la dispersión de red debe ser finita y no negativa".to_owned(),
            ));
        }
        if !self.sync_ms_per_cut.is_finite() || self.sync_ms_per_cut < 0.0 {
            return Err(ShardingError::InvalidConfig(
                "el coste de sincronización debe ser finito y no negativo".to_owned(),
            ));
        }
        if !self.compute_latency_ms.is_finite() || self.compute_latency_ms <= 0.0 {
            return Err(ShardingError::InvalidConfig(
                "el coste de cómputo de referencia debe ser finito y positivo".to_owned(),
            ));
        }
        if let Some(threshold) = self.max_latency_ms
            && (!threshold.is_finite() || threshold <= 0.0)
        {
            return Err(ShardingError::InvalidConfig(
                "el umbral de latencia debe ser finito y positivo".to_owned(),
            ));
        }
        Ok(self)
    }
}

/// Tramo de un nodo dentro del plan.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct HaldaSlice {
    /// Nodo que ejecuta el tramo.
    pub node_id: String,
    /// Primera capa (incluida).
    pub first: u32,
    /// Última capa (incluida).
    pub last: u32,
    /// Capas del tramo.
    pub layers: u32,
    /// Coste medido-modelado de una capa en este nodo.
    pub ms_per_layer: f64,
    /// Tiempo de la etapa completa.
    pub stage_ms: f64,
}

impl HaldaSlice {
    /// Rango de capas del tramo.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::InvalidPlan`] si el tramo quedó vacío o invertido, cosa que
    /// no puede ocurrir construyéndolo con [`assign_layers_halda`].
    pub fn range(&self) -> Result<LayerRange, ShardingError> {
        LayerRange::new(self.first, self.last)
    }
}

/// Resultado del reparto: qué tramo lleva cada nodo y cuánto se predice que tardará.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct HaldaPlan {
    /// Tramos en orden de pipeline. Los nodos con 0 capas no aparecen.
    pub slices: Vec<HaldaSlice>,
    /// Capas totales del modelo.
    pub total_layers: u32,
    /// Cortes entre etapas (`etapas - 1`).
    pub cuts: u32,
    /// Coste de un corte, incluida la dispersión de red.
    pub transfer_ms: f64,
    /// TPOT predicho: la etapa más lenta más los cortes.
    pub predicted_tpot_ms: f64,
    /// Nodos excluidos del pipeline por superar el umbral de latencia.
    ///
    /// Quedan disponibles como respaldo. Vacío si no había umbral o nadie lo superó.
    #[serde(default)]
    pub stragglers: Vec<String>,
}

impl HaldaPlan {
    /// Tubería como lista de identificadores, en orden.
    #[must_use]
    pub fn pipeline(&self) -> Vec<String> {
        self.slices
            .iter()
            .map(|slice| slice.node_id.clone())
            .collect()
    }

    /// Tramo de un nodo, si participa.
    #[must_use]
    pub fn slice_of(&self, node_id: &str) -> Option<&HaldaSlice> {
        self.slices.iter().find(|slice| slice.node_id == node_id)
    }

    /// Etapa más lenta del plan.
    #[must_use]
    pub fn bottleneck(&self) -> Option<(&str, f64)> {
        self.slices
            .iter()
            .map(|slice| (slice.node_id.as_str(), slice.stage_ms))
            .max_by(|left, right| left.1.total_cmp(&right.1))
    }

    /// `true` si los tramos cubren `[0, total_layers)` sin huecos ni solapes.
    #[must_use]
    pub fn covers_model(&self) -> bool {
        let mut next = 0_u32;
        for slice in &self.slices {
            if slice.first != next {
                return false;
            }
            next = slice.last.saturating_add(1);
        }
        next == self.total_layers
    }
}

/// Coste modelado de ejecutar una capa en este nodo, en milisegundos.
///
/// Es el único sitio que traduce perfil a tiempo. Sustituirlo por una medida real no obliga a
/// tocar ni el reparto ni los tests de propiedades.
#[must_use]
pub fn ms_per_layer(profile: &NodeProfile) -> f64 {
    ms_per_layer_with(profile, MS_PER_LAYER)
}

/// Coste de una capa en este nodo con un coste de referencia explícito.
#[must_use]
pub fn ms_per_layer_with(profile: &NodeProfile, reference_ms: f64) -> f64 {
    let throughput = node_throughput(profile);
    if throughput <= 0.0 {
        return f64::INFINITY;
    }
    reference_ms * HALDA_REFERENCE_THROUGHPUT / throughput
}

/// Capas del modelo que caben en la memoria del nodo.
#[must_use]
pub fn layer_capacity(profile: &NodeProfile, model: &ModelProfile) -> u32 {
    let per_layer_bytes = model.params_per_layer() as f64 * BYTES_PER_PARAM;
    if per_layer_bytes <= 0.0 {
        return 0;
    }
    let per_layer_gb = per_layer_bytes / 1.0e9;
    let capacity = usable_memory_gb(profile) / per_layer_gb;
    if capacity.is_finite() && capacity >= 1.0 && capacity < f64::from(u32::MAX) {
        capacity as u32
    } else if capacity >= f64::from(u32::MAX) {
        u32::MAX
    } else {
        0
    }
}

/// Reparte las capas igualando el tiempo de todas las etapas.
///
/// # Errors
/// Devuelve [`ShardingError::NoNodes`] sin nodos, [`ShardingError::NoLayers`] sin capas,
/// [`ShardingError::DuplicateNode`] con identificadores repetidos,
/// [`ShardingError::MinimumTooLarge`] si el mínimo por nodo no cabe y
/// [`ShardingError::InsufficientCapacity`] si la memoria del enjambre no admite el modelo.
pub fn assign_layers_halda(
    nodes: &[NodeProfile],
    model: &ModelProfile,
    options: HaldaOptions,
) -> Result<HaldaPlan, ShardingError> {
    let options = options.validate()?;
    model.validate()?;
    validate_nodes(nodes, model.layers)?;
    let (active, stragglers) = split_stragglers(nodes, options.max_latency_ms);
    if active.is_empty() {
        // Todos los nodos superan el umbral: repartir entre rezagados sigue siendo mejor que
        // no servir, pero es una situación que el operador debe ver. Se reparte entre todos y
        // el plan lo refleja, en vez de fallar con un error que no ayuda.
        return assign_among(nodes, model, options);
    }
    let mut plan = assign_among(&active, model, options)?;
    plan.stragglers = stragglers;
    Ok(plan)
}

/// Separa los nodos que superan el umbral de latencia de los que no.
///
/// Devuelve `(activos, rezagados)`. Con `max_latency_ms = None` no hay rezagados.
fn split_stragglers(
    nodes: &[NodeProfile],
    max_latency_ms: Option<f64>,
) -> (Vec<NodeProfile>, Vec<String>) {
    let Some(threshold) = max_latency_ms else {
        return (nodes.to_vec(), Vec::new());
    };
    let mut active = Vec::new();
    let mut stragglers = Vec::new();
    for node in nodes {
        if node.latency_ms > threshold {
            stragglers.push(node.node_id.clone());
        } else {
            active.push(node.clone());
        }
    }
    (active, stragglers)
}

/// Reparte capas entre los nodos dados, sin filtrar.
fn assign_among(
    nodes: &[NodeProfile],
    model: &ModelProfile,
    options: HaldaOptions,
) -> Result<HaldaPlan, ShardingError> {
    let throughputs = throughputs_of(nodes)?;
    let capacities: Vec<u32> = nodes
        .iter()
        .map(|node| layer_capacity(node, model))
        .collect();
    let counts = allocate(
        &throughputs,
        &capacities,
        model.layers,
        options.min_layers_per_node,
    )?;
    Ok(build_plan(nodes, &counts, model.layers, options))
}

/// Reparto de referencia: las mismas capas para todos, sin mirar la heterogeneidad.
///
/// Existe para poder **comparar**. Un planificador sin línea base se compara consigo mismo y
/// siempre gana; el [`HaldaPlan::predicted_tpot_ms`] de este plan es el número que hace falta
/// batir, y el benchmark A/B intercalado lo mide con el mismo modelo.
///
/// # Errors
/// Las mismas que [`assign_layers_halda`].
pub fn uniform_plan(
    nodes: &[NodeProfile],
    model: &ModelProfile,
    options: HaldaOptions,
) -> Result<HaldaPlan, ShardingError> {
    let options = options.validate()?;
    model.validate()?;
    validate_nodes(nodes, model.layers)?;
    throughputs_of(nodes)?;
    let equal = vec![1.0; nodes.len()];
    let capacities: Vec<u32> = nodes
        .iter()
        .map(|node| layer_capacity(node, model))
        .collect();
    let counts = allocate(
        &equal,
        &capacities,
        model.layers,
        options.min_layers_per_node,
    )?;
    Ok(build_plan(nodes, &counts, model.layers, options))
}

fn validate_nodes(nodes: &[NodeProfile], total_layers: u32) -> Result<(), ShardingError> {
    if nodes.is_empty() {
        return Err(ShardingError::NoNodes);
    }
    if total_layers == 0 {
        return Err(ShardingError::NoLayers);
    }
    let mut seen: Vec<&str> = nodes.iter().map(|node| node.node_id.as_str()).collect();
    seen.sort_unstable();
    for pair in seen.windows(2) {
        if pair[0] == pair[1] {
            return Err(ShardingError::DuplicateNode(pair[0].to_owned()));
        }
    }
    Ok(())
}

fn throughputs_of(nodes: &[NodeProfile]) -> Result<Vec<f64>, ShardingError> {
    nodes
        .iter()
        .map(|node| {
            node.validate()?;
            let throughput = node_throughput(node);
            if throughput <= 0.0 {
                return Err(ShardingError::Unassignable(format!(
                    "el nodo {} no declara capacidad de cómputo",
                    node.node_id
                )));
            }
            Ok(throughput)
        })
        .collect()
}

/// Reparte `total` capas de forma proporcional a `weights`, respetando `capacities`.
fn allocate(
    weights: &[f64],
    capacities: &[u32],
    total: u32,
    min_layers_per_node: u32,
) -> Result<Vec<u32>, ShardingError> {
    let capacity_total: u64 = capacities.iter().map(|value| u64::from(*value)).sum();
    if capacity_total < u64::from(total) {
        return Err(ShardingError::InsufficientCapacity(format!(
            "el enjambre admite {capacity_total} capas y el modelo tiene {total}"
        )));
    }
    let nodes = capacities.len();
    if u32::try_from(nodes).unwrap_or(u32::MAX) * min_layers_per_node > total {
        return Err(ShardingError::MinimumTooLarge {
            nodes,
            minimum: min_layers_per_node,
            total,
        });
    }

    let mut counts = vec![0_u32; nodes];
    let mut remaining = total;
    let mut open: Vec<usize> = (0..nodes).filter(|index| capacities[*index] > 0).collect();

    while remaining > 0 && !open.is_empty() {
        let weight_total: f64 = open.iter().map(|index| weights[*index]).sum();
        if weight_total <= 0.0 {
            break;
        }
        let mut given = 0_u32;
        let mut fractions: Vec<(f64, usize)> = Vec::with_capacity(open.len());
        for &index in &open {
            let exact = f64::from(remaining) * weights[index] / weight_total;
            let base = exact.floor();
            let room = capacities[index] - counts[index];
            let take = base.min(f64::from(room));
            counts[index] += take as u32;
            given += take as u32;
            fractions.push((exact - base, index));
        }
        remaining -= given;
        if remaining == 0 {
            break;
        }
        // Sobrantes por fracción descendente; empate por índice para que sea determinista.
        fractions.sort_by(|left, right| right.0.total_cmp(&left.0).then(left.1.cmp(&right.1)));
        let mut progressed = false;
        for (_, index) in fractions {
            if remaining == 0 {
                break;
            }
            if counts[index] < capacities[index] {
                counts[index] += 1;
                remaining -= 1;
                progressed = true;
            }
        }
        open.retain(|index| counts[*index] < capacities[*index]);
        if !progressed {
            break;
        }
    }

    if remaining > 0 {
        return Err(ShardingError::InsufficientCapacity(format!(
            "quedaron {remaining} capas sin destino: los nodos con hueco no pueden recibirlas"
        )));
    }

    enforce_minimum(&mut counts, capacities, min_layers_per_node, total)?;
    Ok(counts)
}

/// Garantiza el mínimo por nodo quitando capas al que más tiene.
fn enforce_minimum(
    counts: &mut [u32],
    capacities: &[u32],
    minimum: u32,
    total: u32,
) -> Result<(), ShardingError> {
    if minimum == 0 {
        return Ok(());
    }
    for index in 0..counts.len() {
        while counts[index] < minimum.min(capacities[index]) {
            let donor = (0..counts.len())
                .filter(|candidate| *candidate != index)
                .max_by_key(|candidate| counts[*candidate]);
            let Some(donor) = donor else {
                return Err(ShardingError::MinimumTooLarge {
                    nodes: counts.len(),
                    minimum,
                    total,
                });
            };
            if counts[donor] <= 1 {
                return Err(ShardingError::MinimumTooLarge {
                    nodes: counts.len(),
                    minimum,
                    total,
                });
            }
            counts[donor] -= 1;
            counts[index] += 1;
        }
    }
    Ok(())
}

fn build_plan(
    nodes: &[NodeProfile],
    counts: &[u32],
    total_layers: u32,
    options: HaldaOptions,
) -> HaldaPlan {
    let mut slices = Vec::new();
    let mut cursor = 0_u32;
    for (index, node) in nodes.iter().enumerate() {
        let layers = counts[index];
        if layers == 0 {
            continue;
        }
        let first = cursor;
        let last = cursor + layers - 1;
        let cost = ms_per_layer_with(node, options.compute_latency_ms);
        slices.push(HaldaSlice {
            node_id: node.node_id.clone(),
            first,
            last,
            layers,
            ms_per_layer: cost,
            stage_ms: cost * f64::from(layers),
        });
        cursor = last + 1;
    }
    let cuts = u32::try_from(slices.len().saturating_sub(1)).unwrap_or(0);
    let transfer_ms = options.sync_ms_per_cut + options.network_jitter_ms;
    let slowest = slices
        .iter()
        .map(|slice| slice.stage_ms)
        .fold(0.0_f64, f64::max);
    HaldaPlan {
        predicted_tpot_ms: slowest + f64::from(cuts) * transfer_ms,
        slices,
        total_layers,
        cuts,
        transfer_ms,
        // El reparto no conoce el umbral: el filtro de rezagados ocurre **antes**, en
        // `assign_layers_halda`. Aquí siempre está vacío.
        stragglers: Vec::new(),
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]
    #![allow(clippy::panic)]

    use super::*;

    fn gpu(node_id: &str, vram: f64, ram: f64) -> NodeProfile {
        NodeProfile::new(node_id, vram, ram)
    }

    fn cpu(node_id: &str, ram: f64) -> NodeProfile {
        NodeProfile::new(node_id, 0.0, ram)
    }

    fn model() -> ModelProfile {
        ModelProfile::ncm(32)
    }

    #[test]
    fn a_cpu_only_node_receives_fewer_layers_than_a_gpu() {
        // El criterio de salida de la fase: un nodo sin acelerador no puede recibir el mismo
        // tramo que una torre con dos GPUs. Con reparto uniforme recibiría lo mismo y sería
        // la etapa que fija el TPOT de todo el pipeline.
        let nodes = vec![gpu("torre", 24.0, 128.0), cpu("portatil", 32.0)];
        let halda = assign_layers_halda(&nodes, &model(), HaldaOptions::default()).unwrap();
        let uniform = uniform_plan(&nodes, &model(), HaldaOptions::default()).unwrap();

        let halda_fast = halda.slice_of("torre").unwrap().layers;
        let halda_slow = halda.slice_of("portatil").unwrap().layers;
        assert!(
            halda_fast > halda_slow,
            "la torre debía llevar más capas: {halda_fast} vs {halda_slow}"
        );

        let uniform_fast = uniform.slice_of("torre").unwrap().layers;
        let uniform_slow = uniform.slice_of("portatil").unwrap().layers;
        assert_eq!(
            uniform_fast, uniform_slow,
            "el reparto uniforme no distingue"
        );
        assert!(halda.predicted_tpot_ms < uniform.predicted_tpot_ms);
    }

    #[test]
    fn equal_nodes_receive_equal_layers() {
        let nodes = vec![
            gpu("a", 12.0, 64.0),
            gpu("b", 12.0, 64.0),
            gpu("c", 12.0, 64.0),
        ];
        let plan = assign_layers_halda(&nodes, &model(), HaldaOptions::default()).unwrap();
        let layers: Vec<u32> = plan.slices.iter().map(|slice| slice.layers).collect();
        let total: u32 = layers.iter().sum();
        assert_eq!(total, 32);
        let widest = layers.iter().max().unwrap() - layers.iter().min().unwrap();
        assert!(widest <= 1, "reparto desigual entre iguales: {layers:?}");
        assert!(plan.covers_model());
    }

    #[test]
    fn the_plan_covers_the_model_without_gaps() {
        let nodes = vec![gpu("a", 20.0, 64.0), cpu("b", 48.0), gpu("c", 6.0, 32.0)];
        let plan = assign_layers_halda(&nodes, &model(), HaldaOptions::default()).unwrap();
        assert!(plan.covers_model());
        let total: u32 = plan.slices.iter().map(|slice| slice.layers).sum();
        assert_eq!(total, 32);
    }

    #[test]
    fn a_homogeneous_pipeline_still_pays_the_cuts() {
        let nodes = vec![gpu("a", 12.0, 64.0), gpu("b", 12.0, 64.0)];
        let options = HaldaOptions::with_jitter(0.5);
        let plan = assign_layers_halda(&nodes, &model(), options).unwrap();
        assert_eq!(plan.cuts, 1);
        assert!((plan.transfer_ms - (SYNC_MS_PER_CUT + 0.5)).abs() < 1e-9);
        let slowest = plan.bottleneck().unwrap().1;
        assert!((plan.predicted_tpot_ms - (slowest + plan.transfer_ms)).abs() < 1e-9);
    }

    #[test]
    fn a_model_that_does_not_fit_is_a_controlled_error() {
        let nodes = vec![cpu("tiny", 1.0)];
        let error = assign_layers_halda(&nodes, &model(), HaldaOptions::default()).unwrap_err();
        assert!(matches!(error, ShardingError::InsufficientCapacity(_)));
    }

    #[test]
    fn duplicate_nodes_are_rejected() {
        let nodes = vec![gpu("a", 8.0, 32.0), gpu("a", 8.0, 32.0)];
        let error = assign_layers_halda(&nodes, &model(), HaldaOptions::default()).unwrap_err();
        assert!(matches!(error, ShardingError::DuplicateNode(_)));
    }

    #[test]
    fn a_negative_jitter_is_rejected() {
        let nodes = vec![gpu("a", 8.0, 32.0)];
        let error =
            assign_layers_halda(&nodes, &model(), HaldaOptions::with_jitter(-1.0)).unwrap_err();
        assert!(matches!(error, ShardingError::InvalidConfig(_)));
    }
}

#[cfg(test)]
mod properties {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use proptest::prelude::*;

    fn profile_strategy() -> impl Strategy<Value = NodeProfile> {
        (0.0_f64..32.0, 4.0_f64..128.0).prop_map(|(vram, ram)| NodeProfile::new("n", vram, ram))
    }

    proptest! {
        #![proptest_config(ProptestConfig::with_cases(96))]

        /// El plan siempre cubre el modelo entero, sin huecos ni solapes, y nunca asigna a un
        /// nodo más capas de las que su memoria admite.
        #[test]
        fn the_plan_is_feasible(
            profiles in prop::collection::vec(profile_strategy(), 1..6),
            layers in 1_u32..64,
        ) {
            let mut nodes = profiles;
            for (index, node) in nodes.iter_mut().enumerate() {
                node.node_id = format!("n{index}");
            }
            let model = ModelProfile::ncm(layers);
            let Ok(plan) = assign_layers_halda(&nodes, &model, HaldaOptions::default()) else {
                return Ok(());
            };
            prop_assert!(plan.covers_model());
            prop_assert_eq!(
                plan.slices.iter().map(|slice| slice.layers).sum::<u32>(),
                layers
            );
            for slice in &plan.slices {
                let profile = nodes.iter().find(|node| node.node_id == slice.node_id).unwrap();
                prop_assert!(slice.layers <= layer_capacity(profile, &model));
                prop_assert!(slice.first <= slice.last);
            }
        }

        /// Halda nunca predice peor TPOT que el reparto uniforme. Es la propiedad que
        /// justifica el módulo: si fallara, el reparto por tiempo no serviría para nada.
        #[test]
        fn halda_is_never_slower_than_uniform(
            profiles in prop::collection::vec(profile_strategy(), 1..6),
            layers in 8_u32..64,
            jitter in 0.0_f64..2.0,
        ) {
            let mut nodes = profiles;
            for (index, node) in nodes.iter_mut().enumerate() {
                node.node_id = format!("n{index}");
            }
            let model = ModelProfile::ncm(layers);
            let options = HaldaOptions::with_jitter(jitter);
            let Ok(halda) = assign_layers_halda(&nodes, &model, options) else {
                return Ok(());
            };
            let Ok(uniform) = uniform_plan(&nodes, &model, options) else {
                return Ok(());
            };
            prop_assert!(
                halda.predicted_tpot_ms <= uniform.predicted_tpot_ms + 1e-9,
                "halda {} > uniforme {}", halda.predicted_tpot_ms, uniform.predicted_tpot_ms
            );
        }
    }
}

#[cfg(test)]
mod straggler_tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]
    #![allow(clippy::panic)]

    use super::*;

    fn model() -> ModelProfile {
        ModelProfile::ncm(32)
    }

    fn node(node_id: &str, vram: f64, ram: f64, latency_ms: f64) -> NodeProfile {
        let mut profile = NodeProfile::new(node_id, vram, ram);
        profile.latency_ms = latency_ms;
        profile
    }

    #[test]
    fn un_nodo_muy_lento_no_recibe_capas_del_pipeline() {
        // El criterio del ticket: un perfil con latency_ms = 5000 no recibe capas.
        //
        // La razón física: en un pipeline por capas el TPOT lo fija la etapa más lenta, así
        // que un nodo así no «aporta poco», aporta negativo.
        let nodes = vec![
            node("gpu", 24.0, 128.0, 2.0),
            node("cpu", 0.0, 32.0, 20.0),
            node("ble", 0.0, 8.0, 5000.0),
        ];
        let options = HaldaOptions::default().with_max_latency(100.0);
        let plan = assign_layers_halda(&nodes, &model(), options).unwrap();
        assert!(!plan.pipeline().contains(&"ble".to_owned()));
        assert_eq!(plan.stragglers, vec!["ble".to_owned()]);
    }

    #[test]
    fn el_rezagado_queda_registrado_no_desaparece() {
        // Excluir en silencio sería peor que incluirlo: el operador tiene que poder ver que
        // un nodo quedó fuera y por qué.
        let nodes = vec![node("gpu", 24.0, 128.0, 2.0), node("ble", 0.0, 8.0, 5000.0)];
        let plan = assign_layers_halda(
            &nodes,
            &model(),
            HaldaOptions::default().with_max_latency(100.0),
        )
        .unwrap();
        assert_eq!(plan.stragglers.len(), 1);
        assert_eq!(plan.stragglers[0], "ble");
    }

    #[test]
    fn sin_umbral_todos_participan() {
        let nodes = vec![node("gpu", 24.0, 128.0, 2.0), node("ble", 0.0, 8.0, 5000.0)];
        let plan = assign_layers_halda(&nodes, &model(), HaldaOptions::default()).unwrap();
        assert_eq!(plan.stragglers.len(), 0, "sin umbral no se excluye a nadie");
        assert!(plan.pipeline().contains(&"ble".to_owned()));
    }

    #[test]
    fn si_todos_superan_el_umbral_se_reparte_entre_todos() {
        // Repartir entre rezagados es peor que no hacerlo, pero mejor que devolver un error
        // que deje al usuario sin servicio y sin explicación.
        let nodes = vec![node("a", 0.0, 16.0, 5000.0), node("b", 0.0, 16.0, 6000.0)];
        let plan = assign_layers_halda(
            &nodes,
            &model(),
            HaldaOptions::default().with_max_latency(100.0),
        )
        .unwrap();
        assert_eq!(plan.pipeline().len(), 2);
        assert!(plan.stragglers.is_empty(), "no se excluye a todos");
    }

    #[test]
    fn el_tpot_del_plan_sin_rezagados_mejora() {
        // La métrica que justifica el filtro, medida con el modelo de coste del propio repo.
        // Es una predicción, no una medición de hardware: el planificador no ejecuta nada.
        let with_slow = vec![
            node("gpu", 24.0, 128.0, 2.0),
            node("cpu", 0.0, 32.0, 20.0),
            node("ble", 0.0, 8.0, 5000.0),
        ];
        let without_slow = vec![node("gpu", 24.0, 128.0, 2.0), node("cpu", 0.0, 32.0, 20.0)];
        let filtered = assign_layers_halda(
            &with_slow,
            &model(),
            HaldaOptions::default().with_max_latency(100.0),
        )
        .unwrap();
        let baseline =
            assign_layers_halda(&without_slow, &model(), HaldaOptions::default()).unwrap();
        assert!(
            (filtered.predicted_tpot_ms - baseline.predicted_tpot_ms).abs() < 1e-9,
            "filtrar el rezagado debe dar el mismo plan que no tenerlo: {} vs {}",
            filtered.predicted_tpot_ms,
            baseline.predicted_tpot_ms
        );
    }

    #[test]
    fn un_umbral_invalido_se_rechaza() {
        let nodes = vec![node("a", 24.0, 128.0, 2.0)];
        for bad in [0.0, -1.0, f64::NAN, f64::INFINITY] {
            let options = HaldaOptions::default().with_max_latency(bad);
            assert!(
                assign_layers_halda(&nodes, &model(), options).is_err(),
                "umbral {bad} debería rechazarse"
            );
        }
    }
}
