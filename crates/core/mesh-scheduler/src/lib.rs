//! Planificador de capas: reparto ponderado y mapa de redundancia.
//!
//! Este crate es la mitad "de decisión" del plano de control en Rust. Es puro: no
//! abre sockets ni conoce Tokio, de modo que se puede razonar (y medir) el reparto
//! antes de levantar un solo nodo.
//!
//! # Ejemplo
//!
//! ```
//! use mesh_scheduler::{AssignOptions, NodeCapacity, assign_layers};
//!
//! let nodes = vec![
//!     NodeCapacity::new("gpu", 6.0, 32.0),
//!     NodeCapacity::new("mini", 0.0, 16.0).with_npu(8.0),
//! ];
//! let plan = assign_layers(&nodes, 12, AssignOptions::default()).expect("plan válido");
//! assert_eq!(plan.pipeline().len(), 2);
//! assert_eq!(plan.uncovered_layers().len(), 0);
//! ```

#![deny(missing_docs)]

pub mod assign;
pub mod capacity;
pub mod error;
pub mod growth;
pub mod halda;
pub mod interop;
pub mod model_zoo;
pub mod moe;
pub mod moe_sharding;
pub mod partition;
pub mod plan;
pub mod profile;
pub mod selector;
pub mod swarm;
pub mod weights;

pub use assign::{AssignOptions, assign_layers, rebalance};
pub use capacity::{MIN_SCORE, NodeCapacity};
pub use error::ShardingError;
pub use growth::{
    DEFAULT_TARGET_REPLICAS, GrowthAction, apply_growth, growth_decision, growth_decision_with,
    merge_expert, reference_pipeline,
};
pub use halda::{
    HALDA_REFERENCE_THROUGHPUT, HaldaOptions, HaldaPlan, HaldaSlice, assign_layers_halda,
    layer_capacity, ms_per_layer, uniform_plan,
};
pub use interop::{FALLBACK_LATENCY_MS, MeasuredProfileExt, servable_models};
pub use model_zoo::{ModelVariant, ModelZoo, Quantization, ReferenceDevice};
pub use moe::{
    ExpertSlot, MoENode, MoEOptions, MoEProfile, MoEShardPlan, distribute_sessions,
    plan_moe_experts, route_session, stable_hash, unique_experts,
};
pub use moe_sharding::{ShardingAudit, audit};
pub use partition::{
    FineGrainedPlan, Granularity, MS_PER_LAYER, ModelProfile, PlanCost, PlanOptions,
    SYNC_MS_PER_CUT, SubLayerPartition, lyapunov_stability_check, plan_fine_grained,
    sustainable_rate,
};
pub use plan::{
    DEFAULT_MIN_REPLICAS, LayerRange, PlanSummary, ShardingPlan, ensure_redundancy, merge_ranges,
};
pub use profile::{ExtensionWeights, NodeProfile};
pub use selector::{
    CriterionWeights, DEFAULT_TOKENS, MAX_HOST_LOAD_FOR_ELIGIBILITY, Objective, RejectReason,
    Rejection, ScoreBreakdown, Selection, SelectionError, TaskSpec, is_eligible, lighter_variants,
    predict_cold_start_ms, predict_energy_j, predict_latency_ms, select_variant,
    select_variant_excluding,
};
pub use swarm::{
    DEFAULT_MODEL_ID, Pipeline, PipelineStage, SwarmPlan, plan_swarm, plan_swarm_named,
};
pub use weights::{CapacityWeights, DEFAULT_WEIGHTS};

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;

    fn cluster() -> Vec<NodeCapacity> {
        vec![
            NodeCapacity::new("gpu", 6.0, 32.0).with_latency_ms(2.0),
            NodeCapacity::new("mini", 0.0, 16.0)
                .with_npu(8.0)
                .with_latency_ms(4.0),
            NodeCapacity::new("laptop", 2.0, 16.0)
                .with_npu(2.0)
                .with_latency_ms(8.0),
        ]
    }

    #[test]
    fn plan_covers_every_layer_once() {
        let plan = assign_layers(&cluster(), 24, AssignOptions::default()).expect("plan");
        assert_eq!(plan.primary_owner.len(), 24);
        assert_eq!(plan.uncovered_layers().len(), 0);
        let mut counted: Vec<u32> = plan.primary_owner.keys().copied().collect();
        counted.sort_unstable();
        assert_eq!(counted, (0..24).collect::<Vec<u32>>());
    }

    #[test]
    fn plan_is_proportional_and_ordered() {
        let plan = assign_layers(&cluster(), 30, AssignOptions::default()).expect("plan");
        let gpu = plan.primary_layers("gpu").len();
        let mini = plan.primary_layers("mini").len();
        let laptop = plan.primary_layers("laptop").len();
        assert_eq!(gpu + mini + laptop, 30);
        assert!(gpu > mini, "{gpu} vs {mini}");
        assert!(mini > laptop, "{mini} vs {laptop}");
        assert_eq!(
            plan.pipeline(),
            vec!["gpu".to_owned(), "mini".to_owned(), "laptop".to_owned()]
        );
        assert_eq!(plan.next_hop("gpu").as_deref(), Some("mini"));
        assert_eq!(plan.next_hop("laptop"), None);
    }

    #[test]
    fn head_is_replicated_on_the_lightest_nodes() {
        let plan = assign_layers(&cluster(), 24, AssignOptions::default()).expect("plan");
        assert_eq!(plan.head_layers, Some(LayerRange { first: 0, last: 5 }));
        assert_eq!(plan.replica_holders, vec!["laptop".to_owned()]);
        assert_eq!(plan.holders(0), ["gpu".to_owned(), "laptop".to_owned()]);
        assert_eq!(plan.holders(6), ["gpu".to_owned()]);
        assert_eq!(plan.coverage()[&0], 2);
        assert_eq!(plan.layer_count("laptop"), 6 + 6);
    }

    #[test]
    fn replicas_can_be_disabled() {
        let plan = assign_layers(&cluster(), 24, AssignOptions::without_replicas()).expect("plan");
        assert_eq!(plan.head_layers, None);
        assert_eq!(plan.replica_holders.len(), 0);
        assert_eq!(plan.coverage()[&0], 1);
    }

    #[test]
    fn minimum_per_node_is_respected() {
        let mut nodes = vec![NodeCapacity::new("big", 64.0, 256.0)];
        for index in 0..3 {
            nodes.push(NodeCapacity::new(format!("tiny{index}"), 0.1, 1.0));
        }
        let plan = assign_layers(&nodes, 8, AssignOptions::default()).expect("plan");
        for node in &nodes {
            assert!(
                !plan.primary_layers(&node.node_id).is_empty(),
                "{}",
                node.node_id
            );
        }
        assert_eq!(plan.primary_owner.len(), 8);
    }

    #[test]
    fn single_node_has_no_replicas() {
        let nodes = vec![NodeCapacity::new("only", 6.0, 32.0)];
        let plan = assign_layers(&nodes, 10, AssignOptions::default()).expect("plan");
        assert_eq!(plan.ranges_of("only"), [LayerRange { first: 0, last: 9 }]);
        assert_eq!(plan.replica_holders.len(), 0);
        assert_eq!(plan.head_layers, None);
    }

    #[test]
    fn assignment_is_deterministic() {
        let first = assign_layers(&cluster(), 16, AssignOptions::default()).expect("plan");
        let second = assign_layers(&cluster(), 16, AssignOptions::default()).expect("plan");
        assert_eq!(first, second);
    }

    #[test]
    fn replica_merges_with_adjacent_primary_range() {
        let nodes = vec![
            NodeCapacity::new("heavy", 12.0, 64.0),
            NodeCapacity::new("light", 0.5, 8.0),
        ];
        let plan = assign_layers(
            &nodes,
            4,
            AssignOptions {
                replicate_head_ratio: 0.5,
                ..AssignOptions::default()
            },
        )
        .expect("plan");
        assert_eq!(plan.head_layers, Some(LayerRange { first: 0, last: 1 }));
        assert_eq!(
            plan.assignments["heavy"],
            [LayerRange { first: 0, last: 2 }]
        );
        // La réplica de cabeza (0-1) y el tramo primario (3-3) no son contiguos.
        assert_eq!(
            plan.assignments["light"],
            [
                LayerRange { first: 0, last: 1 },
                LayerRange { first: 3, last: 3 }
            ]
        );
        assert_eq!(plan.holders(2), ["heavy".to_owned()]);
    }

    #[test]
    fn rejects_invalid_configuration() {
        assert!(assign_layers(&[], 10, AssignOptions::default()).is_err());
        assert!(assign_layers(&cluster(), 0, AssignOptions::default()).is_err());
        let duplicated = vec![
            NodeCapacity::new("dup", 1.0, 1.0),
            NodeCapacity::new("dup", 2.0, 2.0),
        ];
        assert!(assign_layers(&duplicated, 10, AssignOptions::default()).is_err());
        assert!(assign_layers(&cluster(), 2, AssignOptions::default()).is_err());
        assert!(
            assign_layers(
                &cluster(),
                10,
                AssignOptions {
                    replicate_head_ratio: 1.5,
                    ..AssignOptions::default()
                }
            )
            .is_err()
        );
    }

    #[test]
    fn rebalance_keeps_layers_and_shrinks() {
        let plan = assign_layers(&cluster(), 24, AssignOptions::default()).expect("plan");
        let survivors = cluster()[..2].to_vec();
        let reborn = rebalance(&plan, &survivors, AssignOptions::default()).expect("rebalance");
        assert_eq!(reborn.total_layers, 24);
        assert_eq!(reborn.primary_owner.len(), 24);
        assert_eq!(reborn.assignments.len(), 2);
        assert!(reborn.head_layers.is_some());
    }

    #[test]
    fn plan_serialises_to_json_for_the_orchestrator() {
        let plan = assign_layers(&cluster(), 12, AssignOptions::default()).expect("plan");
        let json = serde_json::to_string(&plan.summary()).expect("serializa");
        assert!(json.contains("\"total_layers\":12"));
        assert!(json.contains("\"pipeline\""));
    }
}
