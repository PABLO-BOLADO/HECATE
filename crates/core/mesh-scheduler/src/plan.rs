//! Plan de reparto: quién ejecuta qué y quién puede sustituirle.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::error::ShardingError;

/// Rango de capas inclusivo en ambos extremos.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct LayerRange {
    /// Primera capa del rango.
    pub first: u32,
    /// Última capa del rango (inclusive).
    pub last: u32,
}

impl LayerRange {
    /// Crea un rango validando el orden.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::Unassignable`] si `first > last`.
    pub fn new(first: u32, last: u32) -> Result<Self, ShardingError> {
        if first > last {
            return Err(ShardingError::Unassignable(format!(
                "rango inválido: {first} > {last}"
            )));
        }
        Ok(Self { first, last })
    }

    /// Número de capas del rango.
    #[must_use]
    pub const fn len(self) -> u32 {
        self.last - self.first + 1
    }

    /// Indica si el rango está vacío (imposible tras validar).
    #[must_use]
    pub const fn is_empty(self) -> bool {
        false
    }

    /// Indica si `layer` cae dentro del rango.
    #[must_use]
    pub const fn contains(self, layer: u32) -> bool {
        layer >= self.first && layer <= self.last
    }
}

/// Ordena y fusiona rangos contiguos o solapados.
///
/// # Errors
/// Devuelve [`ShardingError::Unassignable`] si algún rango tiene `first > last`.
pub fn merge_ranges(ranges: &[LayerRange]) -> Result<Vec<LayerRange>, ShardingError> {
    let mut ordered = ranges.to_vec();
    for range in &ordered {
        if range.first > range.last {
            return Err(ShardingError::Unassignable(format!(
                "rango inválido: {} > {}",
                range.first, range.last
            )));
        }
    }
    ordered.sort();
    let mut merged: Vec<LayerRange> = Vec::with_capacity(ordered.len());
    for range in ordered {
        match merged.last_mut() {
            Some(previous) if range.first <= previous.last.saturating_add(1) => {
                previous.last = previous.last.max(range.last);
            }
            _ => merged.push(range),
        }
    }
    Ok(merged)
}

/// Resultado del reparto: propietarios, réplicas y mapa de redundancia.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ShardingPlan {
    /// Número total de capas del modelo NCM.
    pub total_layers: u32,
    /// Capas servibles por nodo (primarias y réplicas), como rangos fusionados.
    pub assignments: BTreeMap<String, Vec<LayerRange>>,
    /// Propietario primario de cada capa, indexado por número de capa.
    pub primary_owner: BTreeMap<u32, String>,
    /// Por capa, nodos capaces de servirla. El primero es siempre el propietario.
    pub redundancy_map: BTreeMap<u32, Vec<String>>,
    /// Puntuación de capacidad usada en el reparto.
    #[serde(default)]
    pub scores: BTreeMap<String, f64>,
    /// Rango de capas replicadas (cabeza del modelo), si lo hay.
    #[serde(default)]
    pub head_layers: Option<LayerRange>,
    /// Nodos que mantienen la réplica de cabeza.
    #[serde(default)]
    pub replica_holders: Vec<String>,
}

impl ShardingPlan {
    /// Valida las invariantes del plan.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::NoLayers`] si `total_layers` es cero y
    /// [`ShardingError::Unassignable`] si no se cubre exactamente cada capa una vez.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.total_layers == 0 {
            return Err(ShardingError::NoLayers);
        }
        if self.primary_owner.len() != self.total_layers as usize {
            return Err(ShardingError::Unassignable(format!(
                "el plan cubre {} capas de {}",
                self.primary_owner.len(),
                self.total_layers
            )));
        }
        for layer in 0..self.total_layers {
            if !self.primary_owner.contains_key(&layer) {
                return Err(ShardingError::Unassignable(format!(
                    "capa {layer} sin dueño"
                )));
            }
        }
        Ok(())
    }

    /// Nodos del plan ordenados por la primera capa que poseen (orden de pipeline).
    #[must_use]
    pub fn pipeline(&self) -> Vec<String> {
        let mut order: Vec<(u32, String)> = Vec::new();
        for (layer, owner) in &self.primary_owner {
            if !order.iter().any(|(_, node)| node == owner) {
                order.push((*layer, owner.clone()));
            }
        }
        order.sort();
        order.into_iter().map(|(_, node)| node).collect()
    }

    /// Propietario primario de una capa.
    #[must_use]
    pub fn owner_of(&self, layer: u32) -> Option<&str> {
        self.primary_owner.get(&layer).map(String::as_str)
    }

    /// Nodos que pueden servir una capa (primario primero, luego réplicas).
    #[must_use]
    pub fn holders(&self, layer: u32) -> &[String] {
        self.redundancy_map.get(&layer).map_or(&[], Vec::as_slice)
    }

    /// Número de nodos que pueden servir cada capa (1 = sin redundancia).
    #[must_use]
    pub fn coverage(&self) -> BTreeMap<u32, usize> {
        (0..self.total_layers)
            .map(|layer| (layer, self.holders(layer).len()))
            .collect()
    }

    /// Capas sin ningún nodo capaz de servirlas.
    #[must_use]
    pub fn uncovered_layers(&self) -> Vec<u32> {
        (0..self.total_layers)
            .filter(|layer| self.holders(*layer).is_empty())
            .collect()
    }

    /// Capas servibles por un nodo (réplicas incluidas).
    #[must_use]
    pub fn layer_count(&self, node_id: &str) -> u32 {
        self.assignments
            .get(node_id)
            .map_or(0, |ranges| ranges.iter().map(|range| range.len()).sum())
    }

    /// Capas primarias de un nodo.
    #[must_use]
    pub fn primary_layers(&self, node_id: &str) -> Vec<u32> {
        self.primary_owner
            .iter()
            .filter(|(_, owner)| owner.as_str() == node_id)
            .map(|(layer, _)| *layer)
            .collect()
    }

    /// Rangos fusionados de un nodo.
    #[must_use]
    pub fn ranges_of(&self, node_id: &str) -> &[LayerRange] {
        self.assignments.get(node_id).map_or(&[], Vec::as_slice)
    }

    /// Siguiente nodo del pipeline después de `node_id`, si lo hay.
    #[must_use]
    pub fn next_hop(&self, node_id: &str) -> Option<String> {
        let pipeline = self.pipeline();
        let index = pipeline.iter().position(|node| node == node_id)?;
        pipeline.get(index + 1).cloned()
    }

    /// Resumen serializable para logs y para la API de estado.
    #[must_use]
    pub fn summary(&self) -> PlanSummary {
        PlanSummary {
            total_layers: self.total_layers,
            pipeline: self.pipeline(),
            assignments: self.assignments.clone(),
            head_layers: self.head_layers,
            replica_holders: self.replica_holders.clone(),
            redundant_layers: self
                .coverage()
                .values()
                .filter(|holders| **holders > 1)
                .count(),
            scores: self.scores.clone(),
        }
    }
}

/// Vista compacta del plan para telemetría y `status()`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PlanSummary {
    /// Capas totales del modelo.
    pub total_layers: u32,
    /// Orden del pipeline.
    pub pipeline: Vec<String>,
    /// Rangos por nodo.
    pub assignments: BTreeMap<String, Vec<LayerRange>>,
    /// Rango replicado, si lo hay.
    pub head_layers: Option<LayerRange>,
    /// Nodos con la réplica de cabeza.
    pub replica_holders: Vec<String>,
    /// Capas con más de un nodo capaz de servirlas.
    pub redundant_layers: usize,
    /// Puntuaciones de capacidad usadas.
    pub scores: BTreeMap<String, f64>,
}

/// Nivel de redundancia por capa que el validador considera mínimo aceptable.
pub const DEFAULT_MIN_REPLICAS: usize = 2;

/// Comprueba que cada capa tiene al menos `k` nodos capaces de servirla, en nodos distintos.
///
/// # Por qué es un validador y no un planificador
///
/// El reparto ya existe (`assign_layers`, `assign_layers_halda`) y cada uno decide su política
/// de réplica. Duplicar esa decisión aquí crearía dos fuentes de verdad. Lo que faltaba era
/// **poder rechazar un plan**: hoy un plan con una sola copia de cada capa es válido para el
/// tipo `ShardingPlan`, y el fallo se descubre cuando cae el nodo.
///
/// Devuelve la primera capa sin redundancia suficiente, no todas: quien llama necesita saber
/// qué arreglar, y una lista de 32 capas sin réplica no añade información.
///
/// # Errors
///
/// * [`ShardingError::InvalidConfig`] si `k` es 0 —pedir cero réplicas no es una petición, es
///   un error de configuración— o si el plan declara capas sin propietario.
/// * [`ShardingError::InsufficientCapacity`] si alguna capa tiene menos de `k` réplicas.
pub fn ensure_redundancy(plan: &ShardingPlan, k: usize) -> Result<(), ShardingError> {
    if k == 0 {
        return Err(ShardingError::InvalidConfig(
            "la redundancia mínima debe ser al menos 1".to_owned(),
        ));
    }
    if plan.total_layers == 0 {
        return Err(ShardingError::NoLayers);
    }
    for layer in 0..plan.total_layers {
        let holders = plan
            .redundancy_map
            .get(&layer)
            .map_or(&[][..], Vec::as_slice);
        if holders.is_empty() {
            return Err(ShardingError::InvalidConfig(format!(
                "la capa {layer} no declara ningún nodo capaz de servirla"
            )));
        }
        // Nodos **distintos**: una lista con el mismo nodo repetido no es redundancia.
        let unique: std::collections::BTreeSet<&String> = holders.iter().collect();
        if unique.len() < k {
            return Err(ShardingError::InsufficientCapacity(format!(
                "la capa {layer} tiene {} nodo(s) distinto(s) y se exigen {k}: {}",
                unique.len(),
                holders.join(", ")
            )));
        }
    }
    Ok(())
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
    fn layer_range_basics() {
        let range = LayerRange::new(2, 5).expect("válido");
        assert_eq!(range.len(), 4);
        assert!(range.contains(2));
        assert!(range.contains(5));
        assert!(!range.contains(6));
        assert_eq!(range.len(), 4);
        assert!(LayerRange::new(5, 2).is_err());
    }

    #[test]
    fn merge_sorts_and_joins() {
        assert_eq!(merge_ranges(&[]).expect("vacío").len(), 0);
        let merged = merge_ranges(&[
            LayerRange::new(5, 7).expect("válido"),
            LayerRange::new(0, 2).expect("válido"),
        ])
        .expect("válido");
        assert_eq!(merged.len(), 2);
        assert_eq!(merged[0].first, 0);
        assert_eq!(merged[1].last, 7);

        let joined = merge_ranges(&[
            LayerRange::new(3, 4).expect("válido"),
            LayerRange::new(0, 2).expect("válido"),
        ])
        .expect("válido");
        assert_eq!(joined, vec![LayerRange { first: 0, last: 4 }]);
    }

    fn plan() -> ShardingPlan {
        let mut primary_owner = BTreeMap::new();
        let mut redundancy_map = BTreeMap::new();
        for layer in 0..4 {
            primary_owner.insert(layer, "a".to_owned());
            redundancy_map.insert(layer, vec!["a".to_owned()]);
        }
        for layer in 4..8 {
            primary_owner.insert(layer, "b".to_owned());
            redundancy_map.insert(layer, vec!["b".to_owned()]);
        }
        ShardingPlan {
            total_layers: 8,
            assignments: BTreeMap::from([
                ("a".to_owned(), vec![LayerRange::new(0, 3).expect("válido")]),
                ("b".to_owned(), vec![LayerRange::new(4, 7).expect("válido")]),
            ]),
            primary_owner,
            redundancy_map,
            scores: BTreeMap::new(),
            head_layers: None,
            replica_holders: Vec::new(),
        }
    }

    #[test]
    fn plan_queries() {
        let plan = plan();
        plan.validate().expect("válido");
        assert_eq!(plan.pipeline(), vec!["a".to_owned(), "b".to_owned()]);
        assert_eq!(plan.next_hop("a"), Some("b".to_owned()));
        assert_eq!(plan.next_hop("b"), None);
        assert_eq!(plan.owner_of(5), Some("b"));
        assert_eq!(plan.owner_of(99), None);
        assert_eq!(plan.holders(0), ["a".to_owned()]);
        assert_eq!(plan.layer_count("a"), 4);
        assert_eq!(plan.layer_count("zz"), 0);
        assert_eq!(plan.primary_layers("b"), vec![4, 5, 6, 7]);
        assert_eq!(plan.ranges_of("a").len(), 1);
        assert_eq!(plan.ranges_of("zz").len(), 0);
        assert_eq!(plan.uncovered_layers().len(), 0);
        assert_eq!(plan.coverage()[&0], 1);
        let summary = plan.summary();
        assert_eq!(summary.total_layers, 8);
        assert_eq!(summary.redundant_layers, 0);
        assert_eq!(summary.pipeline.len(), 2);
    }

    #[test]
    fn validation_catches_incomplete_plans() {
        let mut broken = plan();
        broken.primary_owner.remove(&3);
        assert!(broken.validate().is_err());

        let mut empty = plan();
        empty.total_layers = 0;
        assert!(empty.validate().is_err());
    }

    #[test]
    fn json_roundtrip() {
        let plan = plan();
        let json = serde_json::to_string(&plan).expect("serializa");
        let restored: ShardingPlan = serde_json::from_str(&json).expect("deserializa");
        assert_eq!(plan, restored);
    }
}

#[cfg(test)]
mod redundancy_tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;

    fn plan_with(holders: &[&[&str]], total: u32) -> ShardingPlan {
        let mut redundancy_map = BTreeMap::new();
        let mut primary_owner = BTreeMap::new();
        for layer in 0..total {
            let nodes = holders
                .get(layer as usize)
                .copied()
                .unwrap_or(&["a"])
                .iter()
                .map(|node| (*node).to_owned())
                .collect::<Vec<_>>();
            primary_owner.insert(layer, nodes.first().cloned().unwrap_or_default());
            redundancy_map.insert(layer, nodes);
        }
        ShardingPlan {
            total_layers: total,
            assignments: BTreeMap::new(),
            primary_owner,
            redundancy_map,
            scores: BTreeMap::new(),
            head_layers: None,
            replica_holders: Vec::new(),
        }
    }

    #[test]
    fn un_plan_con_una_sola_replica_se_rechaza() {
        // El criterio del ticket: k = 2 por defecto, un plan con 1 réplica no pasa.
        let plan = plan_with(&[&["a"], &["b"], &["a"]], 3);
        let error = ensure_redundancy(&plan, DEFAULT_MIN_REPLICAS);
        assert!(
            matches!(error, Err(ShardingError::InsufficientCapacity(_))),
            "{error:?}"
        );
        let message = error.unwrap_err().to_string();
        assert!(message.contains("la capa 0"), "{message}");
    }

    #[test]
    fn un_plan_con_dos_replicas_pasa() {
        let plan = plan_with(&[&["a", "b"], &["b", "c"], &["a", "c"]], 3);
        assert!(ensure_redundancy(&plan, DEFAULT_MIN_REPLICAS).is_ok());
    }

    #[test]
    fn el_mismo_nodo_repetido_no_cuenta_como_redundancia() {
        // Trampa clásica: `["a", "a"]` tiene dos entradas y una sola copia.
        let plan = plan_with(&[&["a", "a"]], 1);
        assert!(ensure_redundancy(&plan, DEFAULT_MIN_REPLICAS).is_err());
    }

    #[test]
    fn una_capa_sin_nodos_se_rechaza_como_configuracion() {
        let mut plan = plan_with(&[&["a", "b"]], 1);
        plan.redundancy_map.insert(0, Vec::new());
        let error = ensure_redundancy(&plan, DEFAULT_MIN_REPLICAS);
        assert!(
            matches!(error, Err(ShardingError::InvalidConfig(_))),
            "{error:?}"
        );
    }

    #[test]
    fn k_cero_es_un_error_de_configuracion() {
        let plan = plan_with(&[&["a", "b"]], 1);
        assert!(matches!(
            ensure_redundancy(&plan, 0),
            Err(ShardingError::InvalidConfig(_))
        ));
    }

    #[test]
    fn un_plan_sin_capas_se_rechaza() {
        let plan = plan_with(&[], 0);
        assert!(matches!(
            ensure_redundancy(&plan, DEFAULT_MIN_REPLICAS),
            Err(ShardingError::NoLayers)
        ));
    }

    #[test]
    fn k_uno_acepta_cualquier_plan_con_propietario() {
        let plan = plan_with(&[&["a"], &["b"]], 2);
        assert!(ensure_redundancy(&plan, 1).is_ok());
    }
}
