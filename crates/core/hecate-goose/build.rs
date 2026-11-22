//! Compiles the C the Goose compiler wrote for the kernel, where the kernel is built in.

fn main() {
    println!("cargo::rustc-check-cfg=cfg(goose_kernel)");
    println!("cargo::rerun-if-changed=goose/tissue_kernel.c");
    println!("cargo::rerun-if-changed=build.rs");
    let os = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    let arch = std::env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default();
    let everywhere = std::env::var_os("CARGO_FEATURE_EVERYWHERE").is_some();
    let kernel = std::env::var_os("CARGO_FEATURE_KERNEL").is_some();
    // Built and tested on 64-bit Windows. Elsewhere only when asked for (`everywhere`).
    if !kernel || !(everywhere || (os == "windows" && arch == "x86_64")) {
        return;
    }
    cc::Build::new()
        .file("goose/tissue_kernel.c")
        .opt_level(2)
        .warnings(false)
        .compile("hecate_goose_kernel");
    println!("cargo::rustc-cfg=goose_kernel");
}
