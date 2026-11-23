//! Enrutamiento consciente del coste y failover por réplica de capas.
//!
//! El router decide **qué nodos** atienden una petición y **qué hacer** cuando uno
//! cae. No mueve datos: eso es trabajo del worker. Es determinista, de modo que la
//! misma telemetría produce siempre la misma ruta.
//!
//! # Ejemplo
//!
//! ```
//! use mesh_router::{NodeState, NodeStates, RouteWeights, RoutingRequest, score_route};
//! use mesh_scheduler::LayerRange;
//!
//! let states = NodeStates::from([
//!     (
//!         "a".to_owned(),
//!         NodeState::new("a", vec![LayerRange { first: 0, last: 5 }]),
//!     ),
//!     (
//!         "b".to_owned(),
//!         NodeState::new("b", vec![LayerRange { first: 6, last: 11 }]),
//!     ),
//! ]);
//! let route = score_route(
//!     RoutingRequest::default(),
//!     &states,
//!     RouteWeights::default(),
//!     "ncm",
//! )
//! .expect("ruta válida");
//! assert_eq!(route.nodes, vec!["a".to_owned(), "b".to_owned()]);
//! ```

#![deny(missing_docs)]

pub mod bayesian_peer;
pub mod conformal_cascade;
pub mod cost;
pub mod dimension_posteriors;
pub mod error;
pub mod expert_catalog;
pub mod expert_profile;
pub mod expert_router;
pub mod fallback_policy;
pub mod goose_conformance;
pub mod hybrid_policy;
pub mod isotonic;
pub mod route;
pub mod session_hash;
pub mod state;
pub mod swarm_route;
pub mod tissue;

pub use bayesian_peer::{
    BayesianPeerEstimator, BayesianPeerTable, DECAIMIENTO_LENTO, KAPPA_PREVIA,
    LAMBDA_INCERTIDUMBRE, Posterior, SIGMA_PREVIA, TAU_CONFIANZA,
};
pub use conformal_cascade::{
    CascadaCalibrada, CascadaClopperPearson, CascadaConformal, Decisor, ErrorCalibracion, Escalon,
    MINIMO_PARA_RECALIBRAR, RepartoEnCascada, cota_superior_clopper_pearson, repartir_en_cascada,
};
pub use cost::{
    HOP_PENALTY_MS, LOAD_PENALTY_MS, NodeStates, PROMPT_PENALTY_MS, Route, RouteWeights,
    RoutingRequest, node_cost, route_cost,
};
pub use dimension_posteriors::{
    DimensionPosteriors, Estimacion, PESO_PREVIA, ordenar_por_dimension,
};
pub use error::{RoutingError, RoutingFailure};
pub use expert_catalog::{ExpertCatalog, Experto, UbicacionPesos};
pub use expert_profile::{
    Carencia, CelulaPerfilada, Dimension, Eleccion, ExpertProfile, Explorador, GeneradorLineal,
    PoliticaDeExploracion, PoliticaDeReparto, Reparto, RepartoExplorado, RepartoPorUtilidad,
    Requisitos, RolDeCelula, TRIVIAL, UtilityConfig, calidad_ponderada, carencia,
    primer_respondedor_para, repartir_con_politica, shortfall_matching, utility_matching,
};
pub use expert_router::{
    ExpertHandle, ExpertRegistry, ExpertRouter, ExpertSelection, LOCAL_PREFERENCE_MS,
    LatencyEstimate, LocalFirstExpertRouter, NodeId, Query, SkillTag,
};
pub use fallback_policy::{
    CONFIANZA_CON_REFERENCIA, CONFIANZA_SIN_REFERENCIA, CONFIANZA_SIN_REFERENCIA_MAXIMA,
    DesvioConocido, Evidencia, MARGEN_DE_REGRESION, Nota, OrigenDeNota,
    PoliticaDeRepartoConFallback, PoliticaDeRepartoConReferencia, RegresionDeRouter,
    UMBRAL_DE_DESVIO_POR_OMISION, comprobar_router,
};
pub use hybrid_policy::{
    CelulaConCoste, coste_de_la_cascada, debe_escalar, elegir_con_coste, tabla_con_coste,
    umbral_por_cuantil,
};
pub use isotonic::{CalibradorIsotonico, ErrorCalibrador};
pub use route::{
    Chain, DEFAULT_FALLBACK_MODEL, FailoverOptions, RoutingTrace, best_chain, failover, score_route,
};
pub use session_hash::{SESSION_SEED, SessionRouter};
pub use state::{DEFAULT_CAPACITY_SCORE, DEFAULT_LATENCY_MS, NodeState};
pub use swarm_route::{
    SwarmState, degraded_route, failover_in_swarm, pipeline_cost, route_request, route_request_with,
};
