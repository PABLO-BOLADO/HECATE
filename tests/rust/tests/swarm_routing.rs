//! Integración del enrutamiento de enjambre: selección por modelo y failover.
//!
//! Cubre el **Pilar A** desde el lado del router: varias copias del modelo vivas, la
//! petición elige la más barata, y la caída de un nodo se resuelve con la réplica de
//! **otra copia** sin detener el servicio.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

use mesh_orchestrator::{Swarm, SwarmConfig};
use mesh_router::{
    FailoverOptions, RoutingError, RoutingRequest, SwarmState, failover_in_swarm, route_request,
};
use mesh_scheduler::{NodeProfile, plan_swarm, plan_swarm_named};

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

fn state_with(pipelines: usize) -> SwarmState {
    let plan = plan_swarm(&household(), 12, pipelines).expect("plan");
    SwarmState::from_plan(plan)
}

#[test]
fn routing_selects_among_concurrent_copies() {
    let state = state_with(2);
    let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");

    assert_eq!(route.model, "ncm-base");
    assert!(route.pipeline_id.is_some());
    assert_ne!(route.nodes.len(), 0);
    // La copia elegida es una de las planificadas, no una cadena inventada.
    let planned: Vec<String> = state
        .plan
        .pipelines
        .iter()
        .map(|pipeline| pipeline.pipeline_id.clone())
        .collect();
    assert!(planned.contains(&route.pipeline_id.clone().unwrap()));
}

#[test]
fn a_different_model_is_never_served() {
    let state = state_with(2);
    match route_request("ncm-vision", RoutingRequest::default(), &state) {
        Err(RoutingError::NoSuchModel(model)) => assert_eq!(model, "ncm-vision"),
        other => panic!("se esperaba NoSuchModel, llegó {other:?}"),
    }
}

#[test]
fn equal_copies_are_broken_ties_deterministically() {
    let state = state_with(2);
    let first = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
    let second = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
    assert_eq!(first.pipeline_id, second.pipeline_id);
    assert_eq!(first.cost, second.cost);
}

#[test]
fn load_pushes_traffic_to_the_other_copy() {
    let mut state = state_with(2);
    let busy = state.plan.pipelines[0].pipeline_id.clone();
    let busy_nodes = state.plan.pipeline(&busy).expect("pipeline").nodes();
    for node in &busy_nodes {
        if let Some(state) = state.nodes.get_mut(node) {
            state.current_load = 1.0;
        }
    }
    let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
    assert_ne!(route.pipeline_id.as_deref(), Some(busy.as_str()));
}

#[test]
fn failover_uses_the_replica_of_another_copy() {
    let state = state_with(2);
    let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
    let victim = route.nodes[0].clone();
    let chosen = route.pipeline_id.clone().expect("pipeline");

    let recovered =
        failover_in_swarm(&route, &victim, &state, FailoverOptions::default()).expect("failover");

    assert_ne!(recovered.pipeline_id.as_deref(), Some(chosen.as_str()));
    assert!(!recovered.nodes.contains(&victim));
    assert!(!recovered.degraded);
    assert_eq!(recovered.failed_node.as_deref(), Some(victim.as_str()));
}

#[test]
fn failover_without_replica_returns_a_controlled_error_or_degrades() {
    let state = state_with(1);
    let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
    let victim = route.nodes[0].clone();
    let mut degraded = state.clone();
    degraded.set_alive(&victim, false);

    // Con degradación permitida: ruta degradada, nunca pánico.
    let recovered = failover_in_swarm(&route, &victim, &degraded, FailoverOptions::default())
        .expect("degradación");
    assert!(recovered.degraded);

    // Con degradación prohibida: error controlado que el orquestador puede capturar.
    let strict = FailoverOptions {
        fallback_model: None,
        ..FailoverOptions::default()
    };
    assert!(matches!(
        failover_in_swarm(&route, &victim, &degraded, strict),
        Err(RoutingError::Unrecoverable(_))
    ));
}

#[test]
fn expert_model_routes_independently_of_the_base_model() {
    let base = plan_swarm_named(&household(), 12, 2, "ncm-base").expect("plan base");
    let vision_node = NodeProfile::new("vision", 8.0, 32.0)
        .with_telomerase(true)
        .with_local_model("ncm-vision");
    let vision = plan_swarm_named(&[vision_node], 12, 1, "ncm-vision").expect("plan experto");
    let merged = mesh_scheduler::merge_expert(&base, &vision).expect("fusión");
    let state = SwarmState::from_plan(merged);

    let base_route = route_request("ncm-base", RoutingRequest::default(), &state).expect("base");
    let vision_route =
        route_request("ncm-vision", RoutingRequest::default(), &state).expect("experto");

    assert_eq!(base_route.model, "ncm-base");
    assert_eq!(vision_route.model, "ncm-vision");
    assert!(vision_route.nodes.contains(&"vision".to_owned()));
    assert!(!base_route.nodes.contains(&"vision".to_owned()));
}

#[test]
fn the_swarm_keeps_serving_through_a_node_failure() {
    let config = SwarmConfig::new(12, 2).with_model_id("ncm-base");
    let mut swarm = Swarm::new(household(), config).expect("enjambre");
    assert_eq!(swarm.status().state, "healthy");

    let route = swarm
        .route(RoutingRequest::default())
        .expect("ruta inicial");
    let victim = route.nodes[0].clone();

    let recovered = swarm.mark_down(&victim).expect("failover");
    assert!(!recovered.nodes.contains(&victim));

    // El servicio sigue respondiendo: hay ruta sana por la otra copia.
    let next = swarm
        .route(RoutingRequest::default())
        .expect("ruta tras la caída");
    assert!(!next.nodes.contains(&victim));
    assert_ne!(swarm.status().state, "failed");
}

#[test]
fn losing_every_copy_degrades_but_does_not_stop() {
    let config = SwarmConfig::new(12, 1).with_model_id("ncm-base");
    let mut swarm = Swarm::new(household(), config).expect("enjambre");
    let route = swarm.route(RoutingRequest::default()).expect("ruta");
    let victim = route.nodes[0].clone();

    let recovered = swarm.mark_down(&victim).expect("degradación");
    assert!(recovered.degraded);
    assert_eq!(recovered.model, mesh_router::DEFAULT_FALLBACK_MODEL);
    assert_eq!(swarm.status().state, "degraded");
}

#[test]
fn growth_adds_a_pipeline_without_touching_the_running_ones() {
    let config = SwarmConfig::new(12, 2).with_model_id("ncm-base");
    let mut swarm = Swarm::new(household(), config).expect("enjambre");
    let before = swarm.plan().clone();

    let newcomer = NodeProfile::new("beast", 20.0, 64.0).with_npu(14.0);
    let action = swarm.add_node(&newcomer).expect("crecimiento");

    assert!(swarm.plan().node_ids().contains(&"beast"));
    assert!(swarm.plan().pipeline_count() >= before.pipeline_count());
    swarm.plan().validate().expect("plan válido tras crecer");
    // Los nodos que ya estaban siguen desplegados: no se reinició nada.
    for node_id in before.node_ids() {
        assert!(
            swarm.plan().node_ids().contains(&node_id),
            "{node_id} desapareció al crecer"
        );
    }
    assert_eq!(swarm.growth_log().len(), 1);
    assert!(swarm.growth_log()[0].applied);
    assert_eq!(swarm.growth_log()[0].action, action);
}

#[test]
fn growth_is_rejected_for_a_node_already_present() {
    let config = SwarmConfig::new(12, 2);
    let mut swarm = Swarm::new(household(), config).expect("enjambre");
    let duplicate = NodeProfile::new("gpu", 6.0, 32.0);
    assert!(swarm.add_node(&duplicate).is_err());
    assert_eq!(swarm.growth_log().len(), 0);
}

#[test]
fn status_reports_the_shortfall_after_a_failure() {
    let config = SwarmConfig::new(12, 2);
    let mut swarm = Swarm::new(household(), config).expect("enjambre");
    let route = swarm.route(RoutingRequest::default()).expect("ruta");
    let victim = route.nodes[0].clone();
    swarm.mark_down(&victim).expect("failover");

    let status = swarm.status();
    assert_eq!(status.down_nodes, vec![victim]);
    assert!(status.alive_nodes < 3);
    assert!(!status.uncovered_layers.is_empty() || status.pipelines < status.requested_pipelines);
}
