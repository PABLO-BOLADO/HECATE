//! Paridad del ratio de aceleración entre Python y Rust.
//!
//! # Qué se comprueba
//!
//! El ADR 0001 hace que el mismo nodo tenga que recibir la misma variante desde los dos
//! planos. Para eso los dos tienen que calcular **el mismo** ratio de aceleración
//! (`1.0` / `0.70` / `0.35`), la misma ganancia por VRAM (`1 + 11·v/(v+8)`) y la misma tabla
//! de admisibilidad por cuantización.
//!
//! El fixture `tests/fixtures/acceleration-parity.json` congela la salida de Python, que es
//! la implementación de referencia. Este test lee ese fichero y exige que la implementación
//! de Rust —escrita de forma independiente, sin compartir código con Python— reproduzca cada
//! número. Si alguien cambia la política en un solo plano, el fixture deja de describir lo
//! que hace el código y este test falla.
//!
//! # Por qué exacto para el ratio y con épsilon para la ganancia
//!
//! El ratio sólo puede tomar tres constantes declaradas, así que se compara **exactamente**:
//! una diferencia de `1e-15` ahí significaría que alguien ha metido una fórmula donde había
//! una política. La ganancia por VRAM sí es aritmética en coma flotante y se compara con
//! épsilon, que absorbe únicamente el orden de las operaciones.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::BTreeMap;
use std::path::PathBuf;

use mesh_profiler::{NodeCapabilityProfile, StorageKind};
use mesh_scheduler::Quantization;
use serde_json::Value;

/// Diferencia máxima admitida en la ganancia por VRAM.
///
/// Es `1e-12` relativo y no un número redondo porque lo único que se compara son sumas y
/// divisiones: cualquier desacuerdo real (una constante distinta, un `8.0` por un `6.0`)
/// mueve el resultado muy por encima de esto.
const SPEEDUP_EPSILON: f64 = 1e-12;

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("tests")
        .join("fixtures")
        .join("acceleration-parity.json")
}

fn load() -> Value {
    let path = fixture_path();
    let text = std::fs::read_to_string(&path)
        .unwrap_or_else(|error| panic!("no se pudo leer {}: {error}", path.display()));
    serde_json::from_str(&text)
        .unwrap_or_else(|error| panic!("{} no es JSON válido: {error}", path.display()))
}

fn profile(node_id: &str, gpu_vram_gb: f64, npu_tops: f64) -> NodeCapabilityProfile {
    NodeCapabilityProfile {
        node_id: node_id.to_owned(),
        cpu_cores: 8,
        cpu_ghz: 3.0,
        cpu_gflops: 60.0,
        ram_gb: 64.0,
        ram_available_gb: 48.0,
        memory_bandwidth_gbps: 25.0,
        gpu_vram_gb,
        gpu_name: if gpu_vram_gb > 0.0 {
            Some("fixture-gpu".to_owned())
        } else {
            None
        },
        npu_tops,
        disk_type: StorageKind::Ssd,
        disk_read_mbps: 2000.0,
        network_latency_ms: 0.3,
        current_load: 0.0,
        sources: BTreeMap::new(),
        profiled_unix_ms: 0,
    }
}

fn by_name(name: &str) -> Quantization {
    Quantization::all()
        .into_iter()
        .find(|quantization| quantization.as_str() == name)
        .unwrap_or_else(|| panic!("cuantización desconocida en el fixture: {name}"))
}

#[test]
fn rust_reproduces_the_python_acceleration_ratio() {
    let fixture = load();
    let cases = fixture["cases"]
        .as_array()
        .expect("cases debe ser un array");
    assert!(!cases.is_empty(), "el fixture no tiene casos");

    for case in cases {
        let node_id = case["node_id"].as_str().expect("node_id");
        let vram = case["gpu_vram_gb"].as_f64().expect("gpu_vram_gb");
        let npu = case["npu_tops"].as_f64().expect("npu_tops");
        let expected_ratio = case["acceleration_ratio"]
            .as_f64()
            .expect("acceleration_ratio");
        let expected_speedup = case["accelerator_speedup"]
            .as_f64()
            .expect("accelerator_speedup");

        let node = profile(node_id, vram, npu);

        assert_eq!(
            node.acceleration_ratio(),
            expected_ratio,
            "{node_id}: el ratio no coincide con Python"
        );

        let speedup = node.accelerator_speedup();
        assert!(
            (speedup - expected_speedup).abs() <= SPEEDUP_EPSILON * expected_speedup.max(1.0),
            "{node_id}: la ganancia por VRAM no coincide con Python ({speedup} frente a {expected_speedup})"
        );
    }
}

#[test]
fn rust_reproduces_the_python_admissibility_table() {
    let fixture = load();
    let cases = fixture["cases"]
        .as_array()
        .expect("cases debe ser un array");

    for case in cases {
        let node_id = case["node_id"].as_str().expect("node_id");
        let vram = case["gpu_vram_gb"].as_f64().expect("gpu_vram_gb");
        let npu = case["npu_tops"].as_f64().expect("npu_tops");
        let node = profile(node_id, vram, npu);
        let admissible = case["admissible"].as_object().expect("admissible");

        for (name, allowed) in admissible {
            let quantization = by_name(name);
            let expected = allowed.as_bool().expect("valor booleano");
            assert_eq!(
                quantization.is_admissible_with(node.acceleration_ratio()),
                expected,
                "{node_id}: la admisibilidad de {name} no coincide con Python"
            );
        }
    }
}

#[test]
fn the_declared_demand_matches_the_fixture() {
    // La demanda por cuantización también viaja en el fixture: si se cambia en un plano, el
    // test lo dice por su nombre en vez de fallar más tarde como un reparto raro.
    let fixture = load();
    let demand = fixture["quantization_demand"]
        .as_object()
        .expect("quantization_demand");

    assert_eq!(demand.len(), Quantization::all().len());
    for (name, value) in demand {
        let expected = value.as_f64().expect("número");
        assert_eq!(
            by_name(name).acceleration_demand(),
            expected,
            "la demanda de {name} no coincide con Python"
        );
    }
}

#[test]
fn every_class_of_machine_appears_in_the_fixture() {
    // Un fixture que sólo tuviera máquinas con GPU pasaría sin ejercitar el techo. Éste
    // tiene que contener las tres clases, o no prueba la política que dice probar.
    let fixture = load();
    let ratios: std::collections::BTreeSet<String> = fixture["cases"]
        .as_array()
        .expect("cases")
        .iter()
        .map(|case| format!("{:.2}", case["acceleration_ratio"].as_f64().expect("ratio")))
        .collect();
    assert_eq!(
        ratios.len(),
        3,
        "el fixture debe cubrir GPU, NPU y CPU-only; cubre {ratios:?}"
    );
}
