//! Imprime la matriz de portabilidad que publica `docs/portability-matrix.md`.
//!
//! Los números del documento salen de aquí. Si el modelo cambia, la tabla se regenera con
//! `cargo run -p mesh_profiler --example portability` y se sustituye; no se escriben a mano.

use mesh_profiler::hal::{HardwareAbstraction, SiliconClass};
use mesh_profiler::latency_predictor::{predict, simulated_reference};
use mesh_profiler::operator_split::decide;

/// Los seis perfiles que se publican.
fn profiles() -> Vec<(&'static str, HardwareAbstraction)> {
    vec![
        (
            "gpu-discreta-grande",
            make(SiliconClass::DiscreteGpu, 48.0, 64.0, 900.0, 1200.0, 16),
        ),
        (
            "gpu-discreta-media",
            make(SiliconClass::DiscreteGpu, 16.0, 64.0, 450.0, 600.0, 16),
        ),
        (
            "gpu-integrada-compartida",
            make(SiliconClass::IntegratedGpu, 8.0, 32.0, 90.0, 200.0, 12),
        ),
        (
            "npu-de-borde",
            make(SiliconClass::NeuralUnit, 0.0, 8.0, 50.0, 300.0, 4),
        ),
        (
            "cpu-de-portatil",
            make(SiliconClass::Cpu, 0.0, 16.0, 50.0, 120.0, 8),
        ),
        (
            "cpu-de-servidor",
            make(SiliconClass::Cpu, 0.0, 512.0, 200.0, 800.0, 64),
        ),
    ]
}

fn make(
    silicon: SiliconClass,
    accelerator_memory_gb: f64,
    system_memory_gb: f64,
    memory_bandwidth_gbps: f64,
    compute_gflops: f64,
    cpu_threads: u32,
) -> HardwareAbstraction {
    HardwareAbstraction {
        silicon,
        accelerator_memory_gb,
        system_memory_gb,
        memory_bandwidth_gbps,
        compute_gflops,
        cpu_threads,
        measured: false,
    }
}

fn main() {
    println!("| perfil | silicio | memoria usable | TPOT 7B (ms) | tok/s | límite | reparto |");
    println!("|---|---|---|---|---|---|---|");
    for (name, hardware) in profiles() {
        let prediction = predict(&hardware, 7.0, 0.5, 2048);
        let cpu = make(
            SiliconClass::Cpu,
            0.0,
            hardware.system_memory_gb,
            50.0,
            120.0,
            8,
        );
        let split = decide(&hardware, &cpu, 4096, 2048);
        println!(
            "| `{name}` | {:?} | {:.1} GB | {:.2} | {:.1} | {} | {}/3 en acelerador |",
            hardware.silicon,
            hardware.usable_memory_gb(),
            prediction.tpot_ms,
            prediction.tokens_per_second,
            prediction.bound_by,
            split.split.accelerated_count()
        );
    }
    println!();
    println!("| perfil | TPOT predicho (ms) | TPOT simulado (ms) | error |");
    println!("|---|---|---|---|");
    for (name, hardware) in profiles() {
        let predicted = predict(&hardware, 7.0, 0.5, 2048).tpot_ms;
        let reference = simulated_reference(&hardware, 7.0, 0.5, 2048);
        println!(
            "| `{name}` | {predicted:.2} | {reference:.2} | {:.1} % |",
            ((predicted - reference) / reference).abs() * 100.0
        );
    }
}
