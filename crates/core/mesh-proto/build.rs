//! Genera los tipos y el cliente/servidor gRPC a partir del `.proto` compartido.
//!
//! `protoc` se toma de `protoc-bin-vendored` y se inyecta vía
//! [`prost_build::Config::protoc_executable`], sin depender de variables de entorno ni
//! de una instalación del sistema: `cargo build` es suficiente en cualquier máquina.
//!
//! Desde tonic 0.14 el códec Protobuf vive en un crate aparte (`tonic-prost-build`),
//! así que el build script usa ese `configure()` y no el histórico de `tonic-build`.

use std::path::{Path, PathBuf};

/// Busca el directorio que contiene `proto/hecate.proto` subiendo desde el crate.
///
/// Antes se subía un número fijo de niveles (`../..`), lo que ataba el build script a la
/// profundidad exacta del crate en el árbol. Al segmentar el workspace en
/// `crates/core/` y `crates/experimental/` ese número dejó de ser correcto y el build
/// falló. Buscar el ancla (`proto/hecate.proto`) en vez de contar niveles hace que mover
/// el crate no rompa la compilación.
fn find_proto_root(start: &Path) -> Result<PathBuf, Box<dyn std::error::Error>> {
    let mut current = Some(start);
    while let Some(directory) = current {
        let candidate = directory.join("proto").join("hecate.proto");
        if candidate.is_file() {
            return Ok(directory.join("proto"));
        }
        current = directory.parent();
    }
    Err(format!(
        "no se encontró proto/hecate.proto subiendo desde {}",
        start.display()
    )
    .into())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let manifest_dir = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR")?);
    let proto_root = find_proto_root(&manifest_dir)?;
    let proto = proto_root.join("hecate.proto");
    println!("cargo:rerun-if-changed={}", proto.display());

    let mut config = prost_build::Config::new();
    config.protoc_executable(protoc_bin_vendored::protoc_bin_path()?);

    tonic_prost_build::configure()
        .build_client(true)
        .build_server(true)
        .compile_with_config(config, &[proto], &[proto_root])?;

    Ok(())
}
