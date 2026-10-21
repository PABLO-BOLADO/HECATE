//! Genera los tipos y el cliente/servidor gRPC a partir del `.proto` compartido.
//!
//! `protoc` se toma de `protoc-bin-vendored` y se inyecta vía
//! [`prost_build::Config::protoc_executable`], sin depender de variables de entorno ni
//! de una instalación del sistema: `cargo build` es suficiente en cualquier máquina.
//!
//! Desde tonic 0.14 el códec Protobuf vive en un crate aparte (`tonic-prost-build`),
//! así que el build script usa ese `configure()` y no el histórico de `tonic-build`.

use std::path::PathBuf;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let manifest_dir = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR")?);
    let proto_root = manifest_dir.join("..").join("..").join("proto");
    let proto = proto_root.join("hecate/mesh/v1/dataplane.proto");
    println!("cargo:rerun-if-changed={}", proto.display());

    let mut config = prost_build::Config::new();
    config.protoc_executable(protoc_bin_vendored::protoc_bin_path()?);

    tonic_prost_build::configure()
        .build_client(true)
        .build_server(true)
        .compile_with_config(config, &[proto], &[proto_root])?;

    Ok(())
}
