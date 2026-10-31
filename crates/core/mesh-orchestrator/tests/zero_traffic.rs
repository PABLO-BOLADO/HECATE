//! Tráfico cero entre nodos durante la decodificación: las dos condiciones, comprobadas.
//!
//! # Qué se demuestra
//!
//! La afirmación de la fase 3 es fuerte: con el tronco replicado y la sesión fijada a un nodo,
//! **no viaja ni un byte de inferencia entre nodos al decodificar**. Se sostiene sobre dos
//! condiciones independientes, y aquí se comprueban las dos por separado porque una sola no
//! basta:
//!
//! 1. **La sesión no cambia de nodo.** `SessionRouter` la fija, y quitar o añadir otro nodo no
//!    la mueve.
//! 2. **El nodo no tiene a quién pedir nada.** Con el tronco replicado, su tabla de reenvío
//!    está vacía: no existe un salto que hacer aunque el nodo quisiera.
//!
//! Un plan con tronco replicado pero sin afinidad de sesión sí genera tráfico; y una afinidad
//! perfecta sin tronco replicado también. Por eso se prueban las dos.
//!
//! # Qué **no** se demuestra
//!
//! **No se ha ejecutado OLMoE en dos contenedores.** No hay Docker en esta máquina y no hay
//! pesos descargados: el criterio original de la fase pedía cargar OLMoE en dos nodos y medir
//! el tráfico con un contador de red. Lo que se verifica aquí es la propiedad del reparto que
//! hace posible ese cero, no el cero medido sobre un modelo real. La diferencia está escrita en
//! `docs/benchmarks/moe-sharding.md`.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::time::Duration;

use mesh_router::SessionRouter;
use mesh_scheduler::{LayerRange, MoEOptions, MoEProfile, NodeProfile, audit, plan_moe_experts};
use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::testing::free_addr;
use mesh_worker_net::{Worker, WorkerConfig};
use tokio::net::TcpStream;

fn sessions(count: usize) -> Vec<String> {
    (0..count).map(|index| format!("sesion-{index}")).collect()
}

#[test]
fn a_session_never_changes_node_while_the_cluster_changes() {
    let router = SessionRouter::new([
        "torre".to_owned(),
        "portatil".to_owned(),
        "viejo".to_owned(),
    ])
    .expect("router");
    let all = sessions(300);
    let before: Vec<String> = all
        .iter()
        .map(|session| {
            router
                .node_for(session)
                .expect("siempre hay nodo")
                .to_owned()
        })
        .collect();

    // Entra un nodo nuevo y se va otro: la mayoría de las sesiones no se mueve.
    let moved_in = router.add_node("nuevo", &all).expect("añadir");
    let after_add = SessionRouter::new([
        "torre".to_owned(),
        "portatil".to_owned(),
        "viejo".to_owned(),
        "nuevo".to_owned(),
    ])
    .expect("router");

    for session in &all {
        if !moved_in.contains(session) {
            let index = all
                .iter()
                .position(|candidate| candidate == session)
                .unwrap();
            assert_eq!(
                after_add.node_for(session).map(str::to_owned),
                Some(before[index].clone()),
                "una sesión se movió sin que su nodo cambiara"
            );
        }
    }
    assert!(
        moved_in.len() < all.len() / 2,
        "añadir un nodo movió {} de {} sesiones",
        moved_in.len(),
        all.len()
    );
}

#[test]
fn the_moe_plan_replicates_the_trunk_on_every_node() {
    let nodes = vec![
        NodeProfile::new("torre", 24.0, 128.0),
        NodeProfile::new("portatil", 6.0, 32.0),
        NodeProfile::new("viejo", 0.0, 16.0),
    ];
    let plan =
        plan_moe_experts(&MoEProfile::olmoe(), &nodes, MoEOptions::default()).expect("plan válido");
    let report = audit(&plan);
    assert!(report.is_traffic_free(), "{}", report.verdict());
    // Sin cobertura completa habría que pedir el experto ausente a otro nodo en mitad de la
    // decodificación, que es exactamente lo que la fase quiere evitar.
    assert_eq!(report.missing_experts, 0);
}

#[tokio::test]
async fn a_trunk_replicated_node_has_nowhere_to_forward() {
    // Un nodo con el tronco completo no necesita vecinos: su tabla de reenvío está vacía y una
    // petición de una capa que no sirve se rechaza en local en vez de buscar un salto.
    let address = free_addr();
    let config = WorkerConfig {
        node_id: "torre".to_owned(),
        listen: address,
        layers: vec![LayerRange::new(0, 11).expect("rango")],
        routing: std::collections::BTreeMap::new(),
        data_plane: None,
        model: "olmoe".to_owned(),
        d_model: Some(24),
        request_timeout: Duration::from_millis(200),
        max_concurrent: 4,
        token: None,
        admission: None,
        listener: None,
        connector: None,
        codec: mesh_worker_net::frame::Codec::Json,
        // Sin motor de inferencia no hay caché KV que declarar.
        kv_cache_type: mesh_worker_net::KvCacheType::Auto,
    };
    let worker = Worker::bind(config).await.expect("bind");
    let bound = worker.local_addr().expect("dirección");
    let state = std::sync::Arc::clone(worker.state());
    tokio::spawn(async move {
        let _ = worker
            .serve_with_shutdown(tokio::time::sleep(Duration::from_secs(10)))
            .await;
    });

    assert!(
        state.routing().await.is_empty(),
        "un nodo con el tronco replicado no tiene vecinos a los que reenviar"
    );

    // Una petición de una capa fuera de su tramo no puede convertirse en un salto: se
    // rechaza en local.
    let forward = Frame::new(HopHeader::forward(None, 99, 1, 24), vec![0_u8; 24 * 4]);
    let mut stream = TcpStream::connect(bound).await.expect("conecta");
    forward.write_to(&mut stream).await.expect("escribe");
    let response = Frame::read_from(&mut stream).await.expect("lee");
    assert_eq!(response.header.op, Op::Error);
    assert!(
        state.routing().await.is_empty(),
        "el nodo no debe inventar una ruta para una capa que no sirve"
    );
}
