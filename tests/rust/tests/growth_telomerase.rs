//! Integración del crecimiento y de la ronda de telomerasa.
//!
//! Cubre el **Pilar B** y el **Pilar C** a nivel de orquestación: un nodo que llega se
//! integra sin reiniciar nada, y la ronda de integración recolecta, fusiona y reparte
//! adaptadores tolerando nodos caídos.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

use std::collections::BTreeMap;
use std::sync::Mutex;

use mesh_orchestrator::{
    Swarm, SwarmConfig, TelomeraseLink, TelomeraseRoundError, telomerase_round,
};
use mesh_proto::{AdapterPayload, AdapterTensor, ApplyResponse};
use mesh_router::RoutingRequest;
use mesh_scheduler::{
    ExtensionWeights, GrowthAction, NodeProfile, SwarmPlan, growth_decision_with, plan_swarm,
};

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

fn swarm(target: usize) -> Swarm {
    Swarm::new(household(), SwarmConfig::new(12, target)).expect("enjambre")
}

// ------------------------------------------------------------------- crecimiento

#[test]
fn a_new_node_is_integrated_without_restarting_the_swarm() {
    let mut swarm = swarm(2);
    let before_plan = swarm.plan().clone();
    let before_status = swarm.status();

    let newcomer = NodeProfile::new("beast", 22.0, 64.0).with_npu(10.0);
    let action = swarm.add_node(&newcomer).expect("crecimiento");

    // El plan creció y sigue siendo válido.
    assert!(swarm.plan().validate().is_ok());
    assert!(swarm.plan().node_ids().contains(&"beast"));
    assert!(swarm.plan().pipeline_count() >= before_plan.pipeline_count());

    // Nada de lo que ya servía desapareció.
    for node_id in before_plan.node_ids() {
        assert!(
            swarm.plan().node_ids().contains(&node_id),
            "{node_id} desapareció al crecer"
        );
    }
    // El enjambre sigue sano: crecer no degrada.
    assert_eq!(swarm.status().state, "healthy");
    assert!(swarm.status().alive_nodes >= before_status.alive_nodes);
    assert!(matches!(
        action,
        GrowthAction::Replicate { .. }
            | GrowthAction::ExtendDepth { .. }
            | GrowthAction::AddExpert { .. }
    ));
}

#[test]
fn growth_then_failure_then_growth_keeps_serving() {
    let mut swarm = swarm(2);
    let route = swarm.route(RoutingRequest::default()).expect("ruta");
    let victim = route.nodes[0].clone();

    swarm.mark_down(&victim).expect("failover");
    assert_ne!(swarm.status().state, "failed");

    let newcomer = NodeProfile::new("spare", 8.0, 32.0).with_npu(4.0);
    swarm.add_node(&newcomer).expect("crecimiento");
    swarm.plan().validate().expect("plan válido");

    // Sigue habiendo ruta tras la secuencia completa.
    let next = swarm.route(RoutingRequest::default()).expect("ruta final");
    assert!(!next.nodes.contains(&victim));
}

#[test]
fn a_weak_node_only_adds_redundancy() {
    let plan: SwarmPlan = plan_swarm(&household(), 12, 2).expect("plan");
    let weak = NodeProfile::new("tablet", 0.0, 2.0).with_latency_ms(90.0);
    let action = growth_decision_with(
        &weak,
        &plan,
        ExtensionWeights::default(),
        mesh_scheduler::DEFAULT_TARGET_REPLICAS,
    )
    .expect("decisión");
    assert_eq!(action.kind(), "replicate");
}

#[test]
fn an_expert_brings_a_new_model_instead_of_more_layers() {
    let plan = plan_swarm(&household(), 12, 3).expect("plan");
    let expert = NodeProfile::new("seer", 14.0, 64.0)
        .with_npu(10.0)
        .with_telomerase(true)
        .with_local_model("ncm-vision");
    let action = growth_decision_with(
        &expert,
        &plan,
        ExtensionWeights::default(),
        mesh_scheduler::DEFAULT_TARGET_REPLICAS,
    )
    .expect("decisión");
    assert_eq!(action.kind(), "add_expert");
    match action {
        GrowthAction::AddExpert {
            model_id,
            expert_id,
            ..
        } => {
            assert_eq!(model_id, "ncm-vision");
            assert_eq!(expert_id, "ncm-vision@seer");
        }
        other => panic!("se esperaba AddExpert, llegó {other:?}"),
    }
}

#[test]
fn growth_is_deterministic_for_the_same_input() {
    let mut first = swarm(2);
    let mut second = swarm(2);
    let newcomer = NodeProfile::new("beast", 20.0, 64.0);
    let left = first.add_node(&newcomer).expect("crecimiento");
    let right = second.add_node(&newcomer).expect("crecimiento");
    assert_eq!(left, right);
    assert_eq!(first.plan(), second.plan());
}

// -------------------------------------------------------------------- telomerase

fn payload(node_id: &str, samples: u64) -> AdapterPayload {
    AdapterPayload {
        adapter_id: format!("{node_id}-local"),
        base_model: "ncm-base".to_owned(),
        node_id: node_id.to_owned(),
        samples,
        loss: 0.25,
        rank: 2,
        alpha: 4.0,
        tensors: vec![AdapterTensor {
            name: "blocks.0.qkv.lora_a".to_owned(),
            shape: vec![2, 4],
            data: vec![1_u8; 32],
        }],
        created_unix_ms: 0,
    }
}

/// Enlace de prueba: nodos vivos con adaptador, nodos muertos y nodos que rechazan.
struct TestLink {
    payloads: BTreeMap<String, AdapterPayload>,
    dead: Vec<String>,
    reject: Vec<String>,
    merge_calls: Mutex<usize>,
    apply_calls: Mutex<usize>,
}

impl TestLink {
    fn new(nodes: &[(&str, u64)]) -> Self {
        Self {
            payloads: nodes
                .iter()
                .map(|(node_id, samples)| ((*node_id).to_owned(), payload(node_id, *samples)))
                .collect(),
            dead: Vec::new(),
            reject: Vec::new(),
            merge_calls: Mutex::new(0),
            apply_calls: Mutex::new(0),
        }
    }
}

#[tonic::async_trait]
impl TelomeraseLink for TestLink {
    async fn extract(&self, node_id: &str) -> Result<AdapterPayload, String> {
        if self.dead.iter().any(|dead| dead == node_id) {
            return Err("sin respuesta".to_owned());
        }
        self.payloads
            .get(node_id)
            .cloned()
            .ok_or_else(|| "sin adaptador".to_owned())
    }

    async fn merge(
        &self,
        _node_id: &str,
        payloads: Vec<AdapterPayload>,
    ) -> Result<AdapterPayload, String> {
        *self.merge_calls.lock().expect("lock") += 1;
        let samples: u64 = payloads.iter().map(|payload| payload.samples).sum();
        Ok(AdapterPayload {
            adapter_id: "merged".to_owned(),
            node_id: "swarm".to_owned(),
            samples,
            ..payload("swarm", samples)
        })
    }

    async fn apply(
        &self,
        node_id: &str,
        _payload: AdapterPayload,
    ) -> Result<ApplyResponse, String> {
        *self.apply_calls.lock().expect("lock") += 1;
        if self.reject.iter().any(|reject| reject == node_id) {
            return Err("adaptador incompatible".to_owned());
        }
        Ok(ApplyResponse {
            applied: true,
            adapter_id: "merged".to_owned(),
            tensors_touched: 1,
            parameter_count: 8,
        })
    }
}

#[tokio::test]
async fn telomerase_round_integrates_every_healthy_node() {
    let link = TestLink::new(&[("a", 300), ("b", 100), ("c", 50)]);
    let participants = vec!["a".to_owned(), "b".to_owned(), "c".to_owned()];
    let report = telomerase_round(&link, &participants, "a")
        .await
        .expect("ronda");

    assert_eq!(report.contributed.len(), 3);
    assert_eq!(report.applied.len(), 3);
    assert_eq!(report.samples, 450);
    assert_eq!(report.adapter_id, "merged");
    assert!(report.failed.is_empty());
    assert!(report.is_success());
    assert_eq!(*link.merge_calls.lock().unwrap(), 1);
    assert_eq!(*link.apply_calls.lock().unwrap(), 3);
}

#[tokio::test]
async fn a_dead_node_does_not_abort_the_round() {
    let mut link = TestLink::new(&[("a", 10), ("b", 20)]);
    link.dead = vec!["b".to_owned()];
    let participants = vec!["a".to_owned(), "b".to_owned()];
    let report = telomerase_round(&link, &participants, "a")
        .await
        .expect("ronda");

    assert_eq!(report.contributed, vec!["a"]);
    assert_eq!(report.applied, vec!["a"]);
    assert!(report.failed.contains_key("b"));
    assert!(report.is_success());
}

#[tokio::test]
async fn a_node_that_rejects_the_adapter_is_reported_not_fatal() {
    let mut link = TestLink::new(&[("a", 10), ("b", 20)]);
    link.reject = vec!["b".to_owned()];
    let participants = vec!["a".to_owned(), "b".to_owned()];
    let report = telomerase_round(&link, &participants, "a")
        .await
        .expect("ronda");

    assert_eq!(report.applied, vec!["a"]);
    assert!(report.failed.contains_key("b"));
    assert!(report.is_success());
}

#[tokio::test]
async fn a_round_with_no_healthy_nodes_is_a_controlled_error() {
    let mut link = TestLink::new(&[("a", 10)]);
    link.dead = vec!["a".to_owned()];
    let result = telomerase_round(&link, &["a".to_owned()], "a").await;
    assert!(matches!(result, Err(TelomeraseRoundError::NoPayloads(_))));
}

#[tokio::test]
async fn a_single_node_is_not_merged_remotely() {
    let link = TestLink::new(&[("a", 42)]);
    let report = telomerase_round(&link, &["a".to_owned()], "a")
        .await
        .expect("ronda");
    assert_eq!(report.samples, 42);
    assert_eq!(report.adapter_id, "merged");
    // Fusionar un solo payload es una identidad: no se hace viajar al fusionador.
    assert_eq!(*link.merge_calls.lock().unwrap(), 0);
}
