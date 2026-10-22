//! Integración del scheduler: múltiples pipelines concurrentes sobre el mismo hardware.
//!
//! Estos tests validan el **Pilar A** a nivel de plan: con `N` nodos se construyen
//! varias copias completas del modelo, cada capa queda servida por más de un nodo y el
//! plan sigue siendo válido (contiguo, completo y determinista).

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

use mesh_scheduler::{
    DEFAULT_MODEL_ID, ExtensionWeights, GrowthAction, NodeProfile, apply_growth, growth_decision,
    growth_decision_with, merge_expert, plan_swarm, plan_swarm_named,
};

/// Tres nodos heterogéneos, el escenario doméstico del README.
fn household() -> Vec<NodeProfile> {
    vec![
        NodeProfile::new("gpu", 6.0, 32.0).with_latency_ms(2.0),
        NodeProfile::new("mini", 0.0, 16.0)
            .with_npu(8.0)
            .with_latency_ms(4.0),
        NodeProfile::new("laptop", 2.0, 16.0)
            .with_npu(2.0)
            .with_latency_ms(8.0),
    ]
}

#[test]
fn two_concurrent_pipelines_with_three_nodes() {
    let plan = plan_swarm(&household(), 12, 2).expect("plan válido");

    assert_eq!(plan.pipeline_count(), 2);
    assert_eq!(plan.requested_pipelines, 2);
    assert!(!plan.saturated);
    assert_eq!(plan.min_replicas(), 2);

    // Ambas copias cubren el modelo de principio a fin: son pipelines reales.
    for pipeline in &plan.pipelines {
        assert_eq!(pipeline.window(), Some((0, 11)));
        assert_eq!(pipeline.model_id, DEFAULT_MODEL_ID);
    }

    // Cada capa vive en dos nodos distintos: el mapa de redundancia es el de
    // despliegue, no una red de seguridad de último recurso.
    for layer in 0..12 {
        let holders = plan.holders(layer);
        assert_eq!(holders.len(), 2, "capa {layer}");
        assert_ne!(holders[0], holders[1], "capa {layer} duplicada");
    }
}

#[test]
fn redundancy_grows_with_requested_pipelines() {
    let one = plan_swarm(&household(), 12, 1).expect("plan");
    let two = plan_swarm(&household(), 12, 2).expect("plan");
    let three = plan_swarm(&household(), 12, 3).expect("plan");

    assert_eq!(one.min_replicas(), 1);
    assert_eq!(two.min_replicas(), 2);
    assert_eq!(three.min_replicas(), 3);
    assert!(one.mean_replicas() < two.mean_replicas());
    assert!(two.mean_replicas() < three.mean_replicas());
}

#[test]
fn every_pipeline_covers_the_whole_model_contiguously() {
    let plan = plan_swarm(&household(), 40, 2).expect("plan");
    for pipeline in &plan.pipelines {
        let mut expected = 0;
        for stage in &pipeline.stages {
            assert_eq!(stage.first_layer(), expected);
            expected = stage.last_layer() + 1;
            assert_ne!(stage.len(), 0);
        }
        assert_eq!(expected, 40);
    }
    assert_eq!(plan.uncovered_layers().len(), 0);
}

#[test]
fn deployments_are_the_union_of_pipeline_stages() {
    let plan = plan_swarm(&household(), 24, 2).expect("plan");

    // Todo tramo desplegado debe aparecer en algún pipeline del nodo.
    for node_id in plan.node_ids() {
        let deployed = plan.node_layers(node_id);
        assert!(!deployed.is_empty(), "{node_id} sin tramos");
        for range in deployed {
            let appears = plan
                .pipelines
                .iter()
                .flat_map(|pipeline| pipeline.stages.iter())
                .any(|stage| stage.node_id == node_id && stage.layers == *range);
            assert!(
                appears,
                "{node_id} despliega {range:?} sin etapa que lo respalde"
            );
        }
    }
}

#[test]
fn plan_scales_to_a_hundred_nodes() {
    // El escenario que motiva el Pilar A: un enjambre grande.
    let nodes: Vec<NodeProfile> = (0..100)
        .map(|index| {
            let vram = f64::from(index % 8);
            let latency = 1.0 + f64::from(index % 5);
            NodeProfile::new(format!("n{index:03}"), vram, 16.0)
                .with_npu(if index % 3 == 0 { 4.0 } else { 0.0 })
                .with_latency_ms(latency)
        })
        .collect();

    let plan = plan_swarm(&nodes, 64, 10).expect("plan válido");
    assert_eq!(plan.pipeline_count(), 10);
    assert_eq!(plan.min_replicas(), 10);
    assert_eq!(plan.uncovered_layers().len(), 0);
    plan.validate().expect("válido");

    // Diez copias del modelo, cada una con su propia cadena de nodos.
    let distinct_heads: std::collections::BTreeSet<&str> = plan
        .pipelines
        .iter()
        .filter_map(|pipeline| pipeline.head().map(|stage| stage.node_id.as_str()))
        .collect();
    assert_eq!(distinct_heads.len(), 10);
}

#[test]
fn saturated_plan_reports_the_shortfall() {
    let plan = plan_swarm(&household(), 12, 8).expect("plan");
    assert!(plan.saturated);
    assert_eq!(plan.requested_pipelines, 8);
    assert_eq!(plan.pipeline_count(), 3);
    // Aun saturando, el plan es correcto: cubre todo el modelo.
    assert_eq!(plan.uncovered_layers().len(), 0);
}

#[test]
fn growth_prefers_replicas_before_experts() {
    let nodes = household();
    let plan = plan_swarm(&nodes, 12, 2).expect("plan");
    assert!(plan.mean_replicas() >= 2.0);

    let expert = NodeProfile::new("seer", 16.0, 64.0)
        .with_npu(12.0)
        .with_telomerase(true)
        .with_local_model("ncm-vision");
    let action = growth_decision(&expert, &plan).expect("decisión");
    assert_eq!(action.kind(), "add_expert");
}

#[test]
fn growth_reacts_to_missing_redundancy() {
    let nodes = household();
    let plan = plan_swarm(&nodes, 12, 1).expect("plan");
    assert_eq!(plan.min_replicas(), 1);

    let expert = NodeProfile::new("seer", 16.0, 64.0)
        .with_npu(12.0)
        .with_telomerase(true)
        .with_local_model("ncm-vision");
    let action = growth_decision(&expert, &plan).expect("decisión");
    // Con una sola réplica por capa, la prioridad es la redundancia, no el experto.
    assert_eq!(action.kind(), "replicate");
}

#[test]
fn whole_growth_cycle_keeps_the_plan_valid() {
    let mut nodes = household();
    let mut plan = plan_swarm(&nodes, 12, 2).expect("plan");

    let newcomer = NodeProfile::new("beast", 20.0, 64.0).with_npu(14.0);
    let action = growth_decision(&newcomer, &plan).expect("decisión");
    assert!(matches!(
        action,
        GrowthAction::Replicate { .. } | GrowthAction::ExtendDepth { .. }
    ));

    let grown = apply_growth(&plan, &nodes, &newcomer, &action).expect("crecimiento");
    grown.validate().expect("plan crecido válido");
    assert!(grown.node_ids().contains(&"beast"));
    assert!(grown.pipeline_count() >= plan.pipeline_count());

    // Un segundo crecimiento sobre el plan ya crecido sigue siendo coherente.
    nodes.push(newcomer);
    plan = grown;
    let another = NodeProfile::new("extra", 10.0, 32.0);
    let second = growth_decision(&another, &plan).expect("decisión");
    let twice = apply_growth(&plan, &nodes, &another, &second).expect("crecimiento");
    twice.validate().expect("segundo crecimiento válido");
}

#[test]
fn expert_plan_coexists_with_the_base_swarm() {
    let nodes = household();
    let base = plan_swarm(&nodes, 12, 2).expect("plan base");

    let vision_node = NodeProfile::new("vision", 8.0, 32.0)
        .with_telomerase(true)
        .with_local_model("ncm-vision");
    let vision = plan_swarm_named(&[vision_node], 12, 1, "ncm-vision").expect("plan experto");

    let merged = merge_expert(&base, &vision).expect("fusión");
    assert_eq!(merged.pipeline_count(), 3);
    assert_eq!(merged.pipeline_for_model("ncm-vision").len(), 1);
    assert_eq!(merged.pipeline_for_model(DEFAULT_MODEL_ID).len(), 2);
    merged.validate().expect("válido");
}

#[test]
fn plan_roundtrips_through_json() {
    let plan = plan_swarm(&household(), 12, 2).expect("plan");
    let encoded = serde_json::to_string(&plan).expect("serializa");
    let decoded: mesh_scheduler::SwarmPlan = serde_json::from_str(&encoded).expect("deserializa");
    assert_eq!(plan, decoded);
}

#[test]
fn custom_weights_change_the_depth_threshold() {
    let plan = plan_swarm(&household(), 12, 3).expect("plan");
    let node = NodeProfile::new("mid", 6.0, 16.0);

    let lax = ExtensionWeights {
        extend_threshold: 0.5,
        ..ExtensionWeights::default()
    };
    let strict = ExtensionWeights {
        extend_threshold: 500.0,
        ..ExtensionWeights::default()
    };

    let extended = growth_decision_with(&node, &plan, lax, 2.0).expect("decisión");
    let replicated = growth_decision_with(&node, &plan, strict, 2.0).expect("decisión");
    assert_eq!(extended.kind(), "extend_depth");
    assert_eq!(replicated.kind(), "replicate");
}
