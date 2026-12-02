//! What a model would do on this machine, said before the model is loaded.
//!
//! The vision's point 2: every cell gets the most out of its hardware. Choosing which model a
//! machine serves by loading each one and timing it costs minutes a model. The profiler has, since
//! long before the tissue, a predictor of the speed of a model from a measured profile of the
//! machine (`latency_predictor`), a simulator of where each kind of operation is bound
//! (`silicon_blocks`) and a decision of which operations pay to run on the accelerator
//! (`operator_split`). No command reached them. `hecate-node profile --models-dir <dir>` now
//! says, for every model in the directory, what they foresee.
//!
//! It is a forecast from a formula and a simulator, not a measurement, and it says so in what it
//! prints: `up` still measures a cell's real speed when it starts it.

use mesh_profiler::NodeCapabilityProfile;
use mesh_profiler::hal::{HardwareAbstraction, SiliconClass};
use mesh_profiler::{detect_hal, latency_predictor, operator_split};
use serde_json::{Value, json};

use crate::up::{CONTEXT_TOKENS, ModelFile};

/// Bytes of file a parameter takes at the quantisation the cells are served with (about four and
/// a half bits a weight, plus what the file keeps unquantised).
const BYTES_PER_PARAMETER: f64 = 0.6;

/// How many parameters a model file holds, in billions, judged by its size.
#[must_use]
pub fn parameters_billions(model: &ModelFile) -> f64 {
    model.gib * 1024.0 * 1024.0 * 1024.0 / BYTES_PER_PARAMETER / 1.0e9
}

/// What is foreseen of every model on the machine of `profile`.
#[must_use]
pub fn before_loading(models: &[ModelFile], profile: &NodeCapabilityProfile) -> Value {
    let machine = detect_hal::from_profile(profile);
    let processor = HardwareAbstraction {
        silicon: SiliconClass::Cpu,
        accelerator_memory_gb: 0.0,
        ..machine.clone()
    };
    let foreseen: Vec<Value> = models
        .iter()
        .map(|model| {
            let parameters = parameters_billions(model);
            let speed = latency_predictor::predict(
                &machine,
                parameters,
                BYTES_PER_PARAMETER,
                CONTEXT_TOKENS,
            );
            let (width, _) = latency_predictor::shape_for(parameters);
            let split = operator_split::decide(&machine, &processor, width, CONTEXT_TOKENS);
            json!({
                "model": model.name,
                "parameters_billions": (parameters * 100.0).round() / 100.0,
                "fits_in_memory": machine.fits(model.gib),
                "tokens_per_second": (speed.tokens_per_second * 10.0).round() / 10.0,
                "bound_by": speed.bound_by,
                // Which operations pay to run on the accelerator, and what is gained over
                // putting everything there.
                "on_the_accelerator": {
                    "matmul": split.split.matmul_on_accelerator,
                    "elementwise": split.split.elementwise_on_accelerator,
                    "gain_over_everything_there": (split.gain() * 1000.0).round() / 1000.0,
                },
            })
        })
        .collect();
    // The engine this machine would be given by its profile: the policy the orchestrator has
    // had for a cluster of different machines, asked here of this one.
    let engine = mesh_orchestrator::select_backend(profile);
    json!({
        "foreseen_not_measured": true,
        "engine": { "kind": engine.kind, "reason": engine.reason },
        "machine_measured": machine.measured,
        "models": foreseen,
    })
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use std::path::PathBuf;

    use super::*;

    fn file(name: &str, gib: f64) -> ModelFile {
        ModelFile {
            path: PathBuf::from(format!("/m/{name}.gguf")),
            name: name.to_owned(),
            gib,
            shape: None,
            projector: None,
        }
    }

    fn machine() -> NodeCapabilityProfile {
        let mut profile: NodeCapabilityProfile = serde_json::from_value(json!({
            "node_id": "n", "cpu_cores": 8, "cpu_ghz": 3.0, "cpu_gflops": 60.0,
            "ram_gb": 32.0, "ram_available_gb": 24.0, "memory_bandwidth_gbps": 25.0,
            "gpu_vram_gb": 0.0, "gpu_name": null, "npu_tops": 0.0, "disk_type": "ssd",
            "disk_read_mbps": 500.0, "network_latency_ms": 1.0, "current_load": 0.0,
            "sources": {}, "profiled_unix_ms": 1
        }))
        .expect("a profile");
        profile.cpu_gflops = 60.0;
        profile
    }

    #[test]
    fn a_larger_model_is_foreseen_slower_and_nothing_is_called_a_measurement() {
        let models = [file("small", 0.4), file("large", 4.0)];
        let foreseen = before_loading(&models, &machine());
        assert_eq!(foreseen["foreseen_not_measured"], json!(true));
        let speed = |index: usize| {
            foreseen["models"][index]["tokens_per_second"]
                .as_f64()
                .unwrap()
        };
        assert!(
            speed(0) > speed(1) && speed(1) > 0.0,
            "NOT A FORECAST: the model ten times larger is not foreseen slower: {foreseen}"
        );
        assert_eq!(foreseen["models"][0]["model"], json!("small"));
        assert!(
            foreseen["engine"]["reason"].is_string() && !foreseen["engine"]["kind"].is_null(),
            "the engine this machine would be given is said, with why: {foreseen}"
        );
        assert!(foreseen["models"][1]["bound_by"].is_string());
        assert!(foreseen["models"][0]["on_the_accelerator"]["matmul"].is_boolean());
        assert!((parameters_billions(&models[1]) - 7.16).abs() < 0.05);
    }
}
