//! La política de aceleración del selector (ADR 0001), comprobada sobre máquinas concretas.
//!
//! # Qué se fija aquí
//!
//! El ADR 0001 introduce un **techo de cuantización**: una variante sólo es elegible si el
//! nodo alcanza la aceleración que su cuantización exige. Estos tests convierten el techo en
//! algo que no puede desaparecer sin que alguien tenga que borrar una línea que lo dice.
//!
//! Se usa el objetivo `Accuracy` a propósito: es el que revela el techo, porque pide la
//! variante más precisa que el nodo **puede** servir. Con `Balanced` el selector prefiere
//! bajar de cuantización por latencia y el techo queda enmascarado detrás de una decisión
//! legítima, así que un test con `Balanced` no distinguiría «no puede» de «no quiere».
//!
//! # Sobre el nombre del test de regresión
//!
//! El enunciado de la fase pedía un test llamado `no_gpu_node_gets_smaller_variant_than_gpu_node`.
//! Su lectura literal —«un nodo sin GPU nunca recibe una variante más pequeña que un nodo con
//! GPU»— afirma lo contrario de lo que decide el ADR: precisamente lo que se corrige es que
//! el nodo sin acelerador baje de cuantización. Escribir un test con ese nombre y el
//! contenido invertido sería peor que no escribirlo, así que el invariante se fija con su
//! nombre real: [`a_gpu_node_never_gets_a_less_precise_variant_than_a_cpu_node`]. La
//! reconciliación está anotada en el ADR.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::BTreeMap;

use mesh_profiler::{NodeCapabilityProfile, StorageKind};
use mesh_scheduler::{ModelZoo, Objective, RejectReason, Selection, TaskSpec, select_variant};

/// Perfil con la clase de acelerador que se pida y el resto de campos plausible.
fn machine(
    node_id: &str,
    vram_gb: f64,
    npu_tops: f64,
    ram_gb: f64,
    ram_available_gb: f64,
    cpu_gflops: f64,
) -> NodeCapabilityProfile {
    NodeCapabilityProfile {
        node_id: node_id.to_owned(),
        cpu_cores: 8,
        cpu_ghz: 3.0,
        cpu_gflops,
        ram_gb,
        ram_available_gb,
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

fn geekom() -> NodeCapabilityProfile {
    machine("geekom", 24.0, 0.0, 64.0, 48.0, 180.0)
}

fn t14() -> NodeCapabilityProfile {
    // Sin GPU, con NPU declarada: la clase intermedia.
    machine("t14", 0.0, 11.0, 64.0, 48.0, 42.0)
}

fn cpu_with_64_gb() -> NodeCapabilityProfile {
    // El caso que el ADR 0001 corrige: RAM de sobra, ningún acelerador.
    machine("cpu64", 0.0, 0.0, 64.0, 48.0, 42.0)
}

fn old_laptop() -> NodeCapabilityProfile {
    machine("viejo", 0.0, 0.0, 4.0, 1.2, 6.0)
}

fn accuracy_selection(profile: &NodeCapabilityProfile, task: &str) -> Selection {
    select_variant(
        profile,
        &TaskSpec::new(task).with_objective(Objective::Accuracy),
        &ModelZoo::hecate_reference(),
    )
    .expect("debería haber al menos una variante admisible")
}

#[test]
fn the_acceleration_ceiling_gives_each_machine_its_own_class() {
    // Es el resultado que el ADR 0001 promete, máquina por máquina.
    assert_eq!(
        accuracy_selection(&geekom(), "chat").variant.variant_id,
        "ncm-chat-fp16",
        "una máquina con GPU mantiene acceso a la máxima precisión"
    );
    assert_eq!(
        accuracy_selection(&t14(), "chat").variant.variant_id,
        "ncm-chat-int8",
        "una NPU sube el techo un escalón: int8 sí, fp16 no"
    );
    assert_eq!(
        accuracy_selection(&cpu_with_64_gb(), "chat")
            .variant
            .variant_id,
        "ncm-chat-int4",
        "64 GB de RAM no compran fp16 si no hay con qué moverlo"
    );
    assert_eq!(
        accuracy_selection(&old_laptop(), "chat").variant.variant_id,
        "ncm-chat-ternary",
        "sin acelerador y con 1,2 GB libres sólo queda la ternaria"
    );
}

#[test]
fn a_gpu_node_never_gets_a_less_precise_variant_than_a_cpu_node() {
    // La forma comprobable del techo: con la misma RAM y la misma CPU, añadir una GPU no
    // puede bajar la precisión elegida, sólo subirla.
    let zoo = ModelZoo::hecate_reference();
    let task = TaskSpec::new("chat").with_objective(Objective::Accuracy);

    let with_gpu = select_variant(&geekom(), &task, &zoo).expect("elige");
    let without_gpu = select_variant(&cpu_with_64_gb(), &task, &zoo).expect("elige");

    assert!(
        with_gpu.variant.quantization.bits_per_weight()
            >= without_gpu.variant.quantization.bits_per_weight(),
        "el nodo con GPU recibió {} y el nodo sin GPU {}",
        with_gpu.variant.quantization.as_str(),
        without_gpu.variant.quantization.as_str()
    );
    assert!(
        with_gpu.variant.expected_accuracy > without_gpu.variant.expected_accuracy,
        "el nodo con GPU no debería quedar peor: {:.3} frente a {:.3}",
        with_gpu.variant.expected_accuracy,
        without_gpu.variant.expected_accuracy
    );
}

#[test]
fn losing_the_accelerator_lowers_the_ceiling_and_that_is_visible() {
    // El mismo portátil con y sin su NPU declarada: el techo baja.
    let zoo = ModelZoo::hecate_reference();
    let task = TaskSpec::new("chat").with_objective(Objective::Accuracy);

    let with_npu = select_variant(&t14(), &task, &zoo).expect("elige");
    let mut without_npu = t14();
    without_npu.npu_tops = 0.0;
    let no_npu = select_variant(&without_npu, &task, &zoo).expect("elige");

    assert!(with_npu.variant.expected_accuracy > no_npu.variant.expected_accuracy);
    assert_eq!(no_npu.variant.variant_id, "ncm-chat-int4");
}

#[test]
fn the_rejection_explains_the_acceleration_ceiling() {
    // El operador tiene que poder leer por qué se descartó fp16, y leerlo en el mismo sitio
    // donde se lee por qué no cabe o por qué no llega la latencia.
    let selection = accuracy_selection(&cpu_with_64_gb(), "chat");
    let rejection = selection
        .rejected
        .iter()
        .find(|rejection| rejection.variant_id == "ncm-chat-fp16")
        .expect("fp16 debe aparecer descartada");

    match &rejection.reason {
        RejectReason::NeedsAcceleration { demand, available } => {
            assert!((demand - 0.90).abs() < 1e-9, "demanda inesperada: {demand}");
            assert!(
                (available - 0.35).abs() < 1e-9,
                "disponible inesperado: {available}"
            );
        }
        other => panic!("se esperaba NeedsAcceleration, llegó {other:?}"),
    }
    assert!(
        rejection.reason.describe().contains("exige aceleración"),
        "el texto debe decir qué falta: {}",
        rejection.reason.describe()
    );
}

#[test]
fn a_node_with_a_gpu_does_not_get_its_catalog_cut() {
    // El techo no puede recortar el catálogo del nodo que sí tiene acelerador: ahí el
    // selector sigue decidiendo por memoria, latencia y precisión, como antes del ADR.
    let selection = accuracy_selection(&geekom(), "chat");
    assert!(
        selection.rejected.is_empty(),
        "un nodo con GPU no debería perder candidatas por política: {:?}",
        selection.rejected
    );
}
