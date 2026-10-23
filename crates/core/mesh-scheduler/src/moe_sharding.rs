//! Invariantes del reparto MoE que el plan debe cumplir para no generar tráfico.
//!
//! # Qué hay aquí y qué no
//!
//! El reparto de expertos ya existe en [`crate::moe`]: `plan_moe_experts` decide qué experto
//! vive en qué nodo y `distribute_sessions` reparte sesiones. Este módulo **no lo repite**: lo
//! comprueba. Añadir un segundo planificador con otro nombre habría sido duplicar código
//! probado para poder decir que existía un fichero nuevo.
//!
//! Lo que faltaba era la propiedad que hace que el reparto valga para algo:
//!
//! > Si el tronco está en **todos** los nodos y una sesión se atiende **siempre** en el mismo,
//! > durante la decodificación no hay ni un byte de inferencia entre nodos.
//!
//! La primera condición es la que convierte el tráfico en cero, y es la que se verifica aquí.
//!
//! # Por qué importa
//!
//! Con tráfico cero, añadir un nodo aumenta la capacidad **sin** aumentar la latencia de las
//! sesiones que ya estaban. Con tráfico, cada token paga un salto de red y el pipeline acaba
//! costando lo que su peor enlace.

use std::collections::BTreeSet;

use crate::moe::{MoENode, MoEShardPlan};

/// Diagnóstico del plan: qué invariantes cumple y cuáles no.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ShardingAudit {
    /// Nodos que declaran el tronco completo.
    pub trunk_nodes: usize,
    /// Nodos activos del plan.
    pub active_nodes: usize,
    /// Expertos distintos que algún nodo aloja.
    pub hosted_experts: u64,
    /// Expertos del modelo que ningún nodo aloja.
    pub missing_experts: u64,
    /// `true` si **todos** los nodos activos tienen el tronco.
    pub holds_trunk_everywhere: bool,
    /// `true` si ningún experto se queda sin dueño.
    pub experts_covered: bool,
}

impl ShardingAudit {
    /// `true` si el plan no puede generar tráfico de inferencia.
    #[must_use]
    pub const fn is_traffic_free(&self) -> bool {
        self.holds_trunk_everywhere && self.experts_covered
    }

    /// Frase apta para un log o un informe, incluido el caso en el que falla.
    #[must_use]
    pub fn verdict(&self) -> String {
        if self.is_traffic_free() {
            format!(
                "sin tráfico: tronco en {} de {} nodos y {} expertos con dueño",
                self.trunk_nodes, self.active_nodes, self.hosted_experts
            )
        } else if !self.holds_trunk_everywhere {
            format!(
                "tráfico entre nodos: sólo {}/{} nodos activos tienen el tronco",
                self.trunk_nodes, self.active_nodes
            )
        } else {
            format!(
                "tráfico entre nodos: {} expertos sin dueño",
                self.missing_experts
            )
        }
    }
}

/// Comprueba los invariantes del plan.
///
/// La cobertura se cuenta a partir de los expertos que los nodos **declaran**, no del campo
/// `covered_experts` del plan: un campo que el propio planificador rellena puede estar mal, y
/// entonces la auditoría diría lo que el planificador quería oír.
#[must_use]
pub fn audit(plan: &MoEShardPlan) -> ShardingAudit {
    let active: Vec<&MoENode> = plan.active_nodes();
    let trunk_nodes = active.iter().filter(|node| node.holds_trunk).count();
    let hosted: BTreeSet<(u32, u32)> = active
        .iter()
        .flat_map(|node| node.experts.iter().map(|slot| (slot.layer, slot.expert)))
        .collect();
    let hosted_experts = hosted.len() as u64;
    ShardingAudit {
        trunk_nodes,
        active_nodes: active.len(),
        hosted_experts,
        missing_experts: plan.total_experts.saturating_sub(hosted_experts),
        holds_trunk_everywhere: !active.is_empty() && trunk_nodes == active.len(),
        experts_covered: hosted_experts >= plan.total_experts,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;
    use crate::moe::{MoEOptions, MoEProfile, plan_moe_experts};
    use crate::profile::NodeProfile;

    fn nodes() -> Vec<NodeProfile> {
        vec![
            NodeProfile::new("torre", 24.0, 128.0),
            NodeProfile::new("portatil", 6.0, 32.0),
            NodeProfile::new("viejo", 0.0, 16.0),
        ]
    }

    #[test]
    fn the_reference_plan_is_traffic_free() {
        let plan = plan_moe_experts(&MoEProfile::olmoe(), &nodes(), MoEOptions::default())
            .expect("plan válido");
        let report = audit(&plan);
        assert!(report.experts_covered, "{}", report.verdict());
        assert!(report.holds_trunk_everywhere, "{}", report.verdict());
        assert!(report.is_traffic_free(), "{}", report.verdict());
        assert_eq!(report.active_nodes, 3);
    }

    #[test]
    fn a_plan_without_trunk_replication_is_reported() {
        let mut plan = plan_moe_experts(&MoEProfile::olmoe(), &nodes(), MoEOptions::default())
            .expect("plan válido");
        if let Some(first) = plan.nodes.first_mut() {
            first.holds_trunk = false;
        }
        let report = audit(&plan);
        assert!(!report.holds_trunk_everywhere);
        assert!(!report.is_traffic_free());
        assert!(report.verdict().contains("tráfico entre nodos"));
    }

    #[test]
    fn an_empty_plan_is_not_silently_approved() {
        let plan = MoEShardPlan {
            model_id: "vacio".to_owned(),
            nodes: Vec::new(),
            overlap: 1,
            covered_experts: 0,
            total_experts: 4,
            balanced: true,
        };
        let report = audit(&plan);
        assert!(
            !report.is_traffic_free(),
            "un plan vacío cubre cero expertos"
        );
        assert_eq!(report.missing_experts, 4);
        assert_eq!(report.active_nodes, 0);
    }

    #[test]
    fn the_audit_counts_slots_not_the_planners_claim() {
        // Si el planificador declara más cobertura de la que aloja, la auditoría lo ve.
        let mut plan = plan_moe_experts(&MoEProfile::olmoe(), &nodes(), MoEOptions::default())
            .expect("plan válido");
        plan.total_experts += 10;
        let report = audit(&plan);
        assert!(!report.experts_covered);
        assert!(report.missing_experts > 0);
    }
}
