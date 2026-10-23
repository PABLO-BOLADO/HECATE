//! Pruebas basadas en propiedades de los invariantes del plano de control.
//!
//! Los tests de ejemplo comprueban casos concretos: «con estos tres nodos y doce capas, el
//! reparto es este». Un test por propiedades comprueba **invariantes**: «para cualquier
//! número de nodos, cualquier número de capas y cualquier combinación de capacidades, el
//! reparto nunca se solapa y siempre cubre todo».
//!
//! Es la diferencia entre verificar que el código funciona hoy y verificar que no puede
//! funcionar mal. `proptest` genera entradas arbitrarias, las reduce (*shrinking*) hasta el
//! caso mínimo que falla y lo imprime: un fallo llega como un contraejemplo reproducible, no
//! como «a veces falla».

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::BTreeMap;

use mesh_profiler::{
    CPU_ONLY_CLASS, NPU_CLASS, NodeCapabilityProfile, REFERENCE_CLASS, StorageKind,
};
use mesh_router::{NodeState, NodeStates, RouteWeights, RoutingRequest, score_route};
use mesh_scheduler::{
    AssignOptions, LayerRange, ModelZoo, NodeCapacity, Quantization, ShardingError, TaskSpec,
    assign_layers, select_variant,
};
use proptest::prelude::*;

/// Estrategia para una malla de nodos con capacidades heterogéneas.
fn fleet() -> impl Strategy<Value = Vec<NodeCapacity>> {
    // Entre 1 y 6 nodos. La VRAM y la RAM se mueven en el rango de máquinas domésticas
    // (0..24 GB de VRAM, 4..128 GB de RAM), incluidos los nodos sin acelerador.
    prop::collection::vec((0.0_f64..24.0, 4.0_f64..128.0), 1..=6).prop_map(|specs| {
        specs
            .into_iter()
            .enumerate()
            .map(|(index, (vram, ram))| NodeCapacity::new(format!("n{index}"), vram, ram))
            .collect()
    })
}

proptest! {
    /// Un nodo nunca recibe dos rangos que se solapen.
    ///
    /// Si se solaparan, el nodo ejecutaría la misma capa dos veces con el mismo token: el
    /// resultado sería numéricamente incorrecto y el fallo aparecería como una salida rara,
    /// no como un error.
    #[test]
    fn assigned_ranges_never_overlap(nodes in fleet(), layers in 1_u32..=64) {
        let Ok(plan) = assign_layers(&nodes, layers, AssignOptions::default()) else {
            return Ok(());
        };
        for node in &nodes {
            let ranges = plan.ranges_of(&node.node_id);
            for pair in ranges.windows(2) {
                prop_assert!(
                    pair[0].last < pair[1].first,
                    "{} tiene rangos solapados: {:?} y {:?}",
                    node.node_id,
                    pair[0],
                    pair[1]
                );
            }
        }
    }

    /// El reparto cubre todas las capas: no deja huecos.
    ///
    /// Un hueco es una capa que ningún nodo puede servir; la petición fallaría en tiempo de
    /// ejecución con un error de capa no servible, habiendo aceptado el trabajo antes.
    #[test]
    fn assignment_covers_every_layer(nodes in fleet(), layers in 1_u32..=64) {
        let Ok(plan) = assign_layers(&nodes, layers, AssignOptions::default()) else {
            return Ok(());
        };
        prop_assert!(
            plan.uncovered_layers().is_empty(),
            "capas sin cubrir: {:?}",
            plan.uncovered_layers()
        );
    }

    /// El mapa de réplicas es coherente con los rangos asignados.
    ///
    /// Si una capa aparece en dos nodos, `holders` tiene que listar los dos. Un mapa que
    /// mienta sobre las réplicas hace que el failover enrute a un nodo que no puede servir.
    #[test]
    fn redundancy_map_matches_the_assignments(nodes in fleet(), layers in 1_u32..=64) {
        let Ok(plan) = assign_layers(&nodes, layers, AssignOptions::default()) else {
            return Ok(());
        };
        for layer in 0..layers {
            let expected: Vec<String> = nodes
                .iter()
                .filter(|node| {
                    plan.ranges_of(&node.node_id)
                        .iter()
                        .any(|range| range.first <= layer && layer <= range.last)
                })
                .map(|node| node.node_id.clone())
                .collect();
            let mut reported = plan.holders(layer).to_vec();
            reported.sort();
            let mut expected_sorted = expected;
            expected_sorted.sort();
            prop_assert_eq!(
                reported,
                expected_sorted,
                "la capa {} no lista los portadores reales",
                layer
            );
        }
    }

    /// Los rangos de un nodo están dentro del modelo.
    #[test]
    fn ranges_stay_within_the_model(nodes in fleet(), layers in 1_u32..=64) {
        let Ok(plan) = assign_layers(&nodes, layers, AssignOptions::default()) else {
            return Ok(());
        };
        for node in &nodes {
            for range in plan.ranges_of(&node.node_id) {
                prop_assert!(range.first <= range.last, "rango invertido: {:?}", range);
                prop_assert!(range.last < layers, "rango fuera del modelo: {:?}", range);
            }
        }
    }

    /// Duplicar un identificador de nodo siempre es un error explícito, nunca un reparto raro.
    #[test]
    fn duplicate_node_ids_are_rejected(
        vram in 0.0_f64..24.0,
        layers in 1_u32..=32,
    ) {
        let nodes = vec![
            NodeCapacity::new("dup", vram, 16.0),
            NodeCapacity::new("dup", vram, 16.0),
        ];
        let result = assign_layers(&nodes, layers, AssignOptions::default());
        prop_assert!(
            matches!(result, Err(ShardingError::DuplicateNode(ref id)) if id == "dup"),
            "se esperaba DuplicateNode, se obtuvo {result:?}"
        );
    }
}

/// Construye un estado de nodo que cubre `layers` capas completas.
fn single_node(latency_ms: f64, load: f64) -> NodeStates {
    let mut states = BTreeMap::new();
    states.insert(
        "solo".to_owned(),
        NodeState::new("solo", vec![LayerRange::new(0, 7).expect("rango")])
            .with_latency_ms(latency_ms)
            .with_load(load),
    );
    states
}

proptest! {
    /// Menos latencia nunca empeora el coste.
    ///
    /// La monotonía es la garantía de que el router no prefiere un nodo lento: si al bajar la
    /// latencia el coste pudiera subir, la elección sería arbitraria y el `failover` podría
    /// empeorar la situación que intenta arreglar.
    #[test]
    fn lower_latency_never_increases_cost(
        fast in 0.1_f64..50.0,
        delta in 0.1_f64..50.0,
        load in 0.0_f64..0.99,
    ) {
        let slow = fast + delta;
        let weights = RouteWeights::default();
        let fast_route = score_route(
            RoutingRequest::default(),
            &single_node(fast, load),
            weights,
            "ncm",
        )
        .expect("ruta");
        let slow_route = score_route(
            RoutingRequest::default(),
            &single_node(slow, load),
            weights,
            "ncm",
        )
        .expect("ruta");
        prop_assert!(
            fast_route.cost <= slow_route.cost + 1e-9,
            "bajar la latencia de {} a {} subió el coste de {} a {}",
            slow,
            fast,
            slow_route.cost,
            fast_route.cost
        );
    }

    /// Menos carga nunca empeora el coste.
    #[test]
    fn lower_load_never_increases_cost(
        latency in 0.1_f64..50.0,
        light in 0.0_f64..0.5,
        delta in 0.01_f64..0.49,
    ) {
        let heavy = light + delta;
        let weights = RouteWeights::default();
        let light_route = score_route(
            RoutingRequest::default(),
            &single_node(latency, light),
            weights,
            "ncm",
        )
        .expect("ruta");
        let heavy_route = score_route(
            RoutingRequest::default(),
            &single_node(latency, heavy),
            weights,
            "ncm",
        )
        .expect("ruta");
        prop_assert!(
            light_route.cost <= heavy_route.cost + 1e-9,
            "bajar la carga de {} a {} subió el coste de {} a {}",
            heavy,
            light,
            heavy_route.cost,
            light_route.cost
        );
    }

    /// El coste de una ruta siempre es finito y no negativo.
    ///
    /// Un `NaN` en el coste hace que cualquier comparación sea falsa, así que el router
    /// elegiría siempre el primer nodo de la lista sin que nada fallara.
    #[test]
    fn route_cost_is_finite_and_non_negative(
        latency in 0.0_f64..1000.0,
        load in 0.0_f64..1.0,
        tokens in 0_u32..8192,
    ) {
        let route = score_route(
            RoutingRequest::default().with_prompt_tokens(tokens),
            &single_node(latency, load),
            RouteWeights::default(),
            "ncm",
        )
        .expect("ruta");
        prop_assert!(route.cost.is_finite(), "coste no finito: {}", route.cost);
        prop_assert!(route.cost >= 0.0, "coste negativo: {}", route.cost);
        prop_assert!(!route.nodes.is_empty(), "ruta sin nodos");
    }
}

/// Perfil de capacidad con la clase de acelerador que se pida.
///
/// La CPU y el ancho de banda se dejan holgados a propósito: lo que se comprueba es la
/// **clase** de acelerador, no la lentitud de un nodo concreto, y un nodo lento podría no
/// admitir ninguna variante por latencia y dejar la comprobación vacía sin decir nada.
fn capability(node_id: &str, vram_gb: f64, npu_tops: f64, ram_gb: f64) -> NodeCapabilityProfile {
    NodeCapabilityProfile {
        node_id: node_id.to_owned(),
        cpu_cores: 8,
        cpu_ghz: 3.0,
        cpu_gflops: 60.0,
        ram_gb,
        ram_available_gb: ram_gb,
        memory_bandwidth_gbps: 25.0,
        gpu_vram_gb: vram_gb,
        gpu_name: if vram_gb > 0.0 {
            Some("test-gpu".to_owned())
        } else {
            None
        },
        npu_tops,
        disk_type: StorageKind::Ssd,
        disk_read_mbps: 2000.0,
        network_latency_ms: 0.3,
        current_load: 0.0,
        sources: BTreeMap::new(),
        profiled_unix_ms: 1,
    }
}

proptest! {
    /// Un nodo sin acelerador nunca recibe una variante que exija aceleración.
    ///
    /// Es el invariante que corrigió el ADR 0001: la RAM no compra precisión si no hay con
    /// qué moverla. Se comprueba para cualquier RAM, incluida la que haría caber `fp16` de
    /// sobra, porque el caso peligroso es exactamente ése.
    #[test]
    fn no_gpu_node_gets_accelerated_variant(ram_gb in 8.0_f64..256.0) {
        let profile = capability("cpu", 0.0, 0.0, ram_gb);
        let zoo = ModelZoo::hecate_reference();
        for task in ["chat", "embedding"] {
            let Ok(selection) = select_variant(&profile, &TaskSpec::new(task), &zoo) else {
                continue;
            };
            prop_assert_eq!(
                selection.variant.quantization.acceleration_demand().to_bits(),
                0.0_f64.to_bits(),
                "un nodo CPU-only recibió {} para la tarea {} con {} GB de RAM",
                selection.variant.quantization.as_str(),
                task,
                ram_gb
            );
        }
    }

    /// Un nodo con NPU y sin GPU nunca alcanza la precisión que exige una GPU.
    ///
    /// La NPU sube el techo un escalón, no dos: `int8` sí, `fp16` no. Si algún día se
    /// declara una NPU más capaz, el cambio se hace en el ADR y no aquí.
    #[test]
    fn npu_node_never_reaches_gpu_precision(
        ram_gb in 16.0_f64..256.0,
        tops in 1.0_f64..50.0,
    ) {
        let profile = capability("npu", 0.0, tops, ram_gb);
        let zoo = ModelZoo::hecate_reference();
        for task in ["chat", "embedding"] {
            let Ok(selection) = select_variant(&profile, &TaskSpec::new(task), &zoo) else {
                continue;
            };
            prop_assert!(
                selection.variant.quantization.acceleration_demand() <= 0.50,
                "un nodo con NPU recibió {} para la tarea {}",
                selection.variant.quantization.as_str(),
                task
            );
        }
    }

    /// Más aceleración nunca reduce la precisión disponible: el techo es monótono.
    ///
    /// Si el techo no fuera monótono, añadir una NPU a un nodo podría **quitarle** una
    /// variante, y el operador vería que mejorar el hierro empeora la asignación.
    #[test]
    fn more_acceleration_never_shrinks_the_allowed_precision(
        low in 0.0_f64..1.0,
        delta in 0.0_f64..1.0,
    ) {
        let high = (low + delta).min(1.0);
        for quantization in Quantization::all() {
            if quantization.is_admissible_with(low) {
                prop_assert!(
                    quantization.is_admissible_with(high),
                    "{} se admite con {low} y deja de admitirse con {high}",
                    quantization.as_str()
                );
            }
        }
    }

    /// El ratio de aceleración es siempre uno de los tres valores de la política.
    ///
    /// Un cuarto valor —o un `NaN`— rompería todos los umbrales a la vez sin fallar en
    /// ningún sitio: las comparaciones con `NaN` son falsas y el nodo se quedaría sin
    /// variantes culpando a la memoria.
    #[test]
    fn acceleration_ratio_only_takes_the_three_declared_values(
        vram_gb in 0.0_f64..64.0,
        npu_tops in 0.0_f64..50.0,
    ) {
        let ratio = capability("x", vram_gb, npu_tops, 32.0).acceleration_ratio();
        prop_assert!(
            [CPU_ONLY_CLASS, NPU_CLASS, REFERENCE_CLASS].contains(&ratio),
            "ratio fuera de la política: {ratio}"
        );
    }
}
