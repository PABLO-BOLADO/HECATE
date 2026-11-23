//! Compiles the C the Goose compiler wrote for the kernel, where the kernel is built in.

fn main() {
    println!("cargo::rustc-check-cfg=cfg(goose_kernel)");
    println!("cargo::rerun-if-changed=goose/tissue_kernel.c");
    println!("cargo::rerun-if-changed=build.rs");
    let os = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    let arch = std::env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default();
    let everywhere = std::env::var_os("CARGO_FEATURE_EVERYWHERE").is_some();
    let kernel = std::env::var_os("CARGO_FEATURE_KERNEL").is_some();
    // 64-bit Windows, where it was built and run, and 64-bit Linux (x86 and ARM), for which
    // its C compiles: there the kernel answers a set of known questions before it is used,
    // and is left aside if one comes back different (`src/lib.rs`). Elsewhere only when asked
    // for (`everywhere`).
    let here = matches!(
        (os.as_str(), arch.as_str()),
        ("windows", "x86_64") | ("linux", "x86_64" | "aarch64")
    );
    if !kernel || !(everywhere || here) {
        return;
    }
    cc::Build::new()
        .file("goose/tissue_kernel.c")
        .opt_level(2)
        .warnings(false)
        .compile("hecate_goose_kernel");
    println!("cargo::rustc-cfg=goose_kernel");
}
