//! Detección de hardware del nodo: lo que el sistema operativo puede reportar.
//!
//! La detección no sustituye a la medición. Sólo aporta los datos que **no** se pueden
//! obtener ejecutando trabajo: cuánta RAM hay instalada, qué GPU existe, de qué tipo es el
//! disco. Todo lo demás lo miden los benchmarks de [`crate::bench`].
//!
//! # Qué se detecta y qué no
//!
//! | Dato | Fuente | Plataforma |
//! |---|---|---|
//! | Núcleos, frecuencia, marca de CPU | `sysinfo` | Linux, macOS, Windows |
//! | RAM total y disponible | `sysinfo` | Linux, macOS, Windows |
//! | Tipo de disco | `sysinfo` | Linux, macOS, Windows |
//! | GPU y VRAM | `nvidia-smi` | donde esté instalado el driver NVIDIA |
//! | TOPS de NPU | **no se detecta** | ninguna API portable los expone |
//!
//! Una GPU AMD o Apple no se reporta: `rocm-smi` y `ioreg` tienen formatos distintos y no
//! hay nada que pueda probar en esta máquina. Se trata como "sin acelerador detectado", que
//! es la respuesta conservadora: el nodo pedirá variantes para CPU en lugar de asumir
//! capacidad que quizá no tiene.

use std::process::Command;

use crate::capability::StorageKind;

/// Número de gibibytes en un byte.
pub const BYTES_PER_GIB: f64 = 1_073_741_824.0;

/// Información de un acelerador detectado.
#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct GpuInfo {
    /// Descripción legible; incluye el número de tarjetas si hay varias.
    pub name: String,
    /// VRAM de **una** tarjeta (la mayor), en GB.
    ///
    /// Se usa la mayor y no la suma a propósito: una variante tiene que caber en una GPU.
    /// Sumar llevaría a aceptar modelos que no entran en ninguna tarjeta por separado.
    pub vram_gb: f64,
    /// Tarjetas detectadas.
    pub count: u32,
    /// Cómo se obtuvo el dato (`nvidia-smi`, ...).
    pub detected_by: String,
}

/// Datos del nodo que aporta el sistema operativo.
#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct HardwareDetection {
    /// Marca del procesador.
    pub cpu_brand: String,
    /// Núcleos lógicos.
    pub cpu_cores: u32,
    /// Frecuencia del primer núcleo, en GHz.
    pub cpu_ghz: f64,
    /// RAM total, en GB.
    pub ram_gb: f64,
    /// RAM disponible en este instante, en GB.
    pub ram_available_gb: f64,
    /// Tipo de disco del volume raíz.
    pub disk_kind: StorageKind,
    /// Acelerador detectado, si lo hay.
    pub gpu: Option<GpuInfo>,
    /// Sistema operativo y arquitectura.
    pub platform: String,
}

impl HardwareDetection {
    /// Detección mínima cuando `sysinfo` no puede aportar nada.
    #[must_use]
    pub fn minimal() -> Self {
        Self {
            cpu_brand: "desconocida".to_owned(),
            cpu_cores: std::thread::available_parallelism()
                .map_or(1, |value| u32::try_from(value.get()).unwrap_or(1)),
            cpu_ghz: 0.0,
            ram_gb: 0.0,
            ram_available_gb: 0.0,
            disk_kind: StorageKind::Unknown,
            gpu: None,
            platform: format!("{}-{}", std::env::consts::OS, std::env::consts::ARCH),
        }
    }
}

/// Detecta el hardware del nodo.
///
/// Nunca falla: si una fuente no está disponible, el campo queda a cero y el perfil
/// registrará ese campo como [`crate::capability::FieldSource::Absent`].
#[must_use]
pub fn detect() -> HardwareDetection {
    let mut detection = HardwareDetection::minimal();
    detection.gpu = detect_nvidia();

    use sysinfo::{Disks, System};
    let mut system = System::new();
    system.refresh_cpu_all();
    system.refresh_memory();

    if let Some(cpu) = system.cpus().first() {
        let brand = cpu.brand().trim();
        if !brand.is_empty() {
            brand.clone_into(&mut detection.cpu_brand);
        }
        let frequency = cpu.frequency();
        if frequency > 0 {
            detection.cpu_ghz = frequency as f64 / 1000.0;
        }
    }
    let cpus = system.cpus().len();
    if cpus > 0 {
        detection.cpu_cores = u32::try_from(cpus).unwrap_or(detection.cpu_cores);
    }
    let total = system.total_memory();
    if total > 0 {
        detection.ram_gb = total as f64 / BYTES_PER_GIB;
        detection.ram_available_gb = system.available_memory() as f64 / BYTES_PER_GIB;
    }

    detection.disk_kind = detect_disk_kind(&Disks::new_with_refreshed_list());
    detection
}

fn detect_disk_kind(disks: &sysinfo::Disks) -> StorageKind {
    let root = std::env::current_dir().ok();
    // Prefiere el disco que contiene el directorio de trabajo; si no, el de mayor espacio.
    let mut best: Option<(&sysinfo::Disk, u64)> = None;
    for disk in disks.list() {
        let mount = disk.mount_point();
        let contains = root.as_ref().is_some_and(|path| path.starts_with(mount));
        let total = disk.total_space();
        let better = match best {
            None => true,
            Some((_, best_total)) => contains || total > best_total,
        };
        if better {
            best = Some((disk, total));
        }
    }
    match best.map(|(disk, _)| disk.kind()) {
        Some(sysinfo::DiskKind::SSD) => StorageKind::Ssd,
        Some(sysinfo::DiskKind::HDD) => StorageKind::Hdd,
        _ => StorageKind::Unknown,
    }
}

/// Ejecuta `nvidia-smi` y parsea nombre y VRAM de cada GPU.
///
/// Devuelve `None` si el binario no existe (máquina sin driver NVIDIA), si falla o si la
/// salida no se entiende. Es una detección **real**: no se infiere nada del modelo de
/// portátil.
#[must_use]
pub fn detect_nvidia() -> Option<GpuInfo> {
    let output = Command::new("nvidia-smi")
        .args([
            "--query-gpu=name,memory.total",
            "--format=csv,noheader,nounits",
        ])
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    let stdout = String::from_utf8_lossy(&output.stdout);
    let mut names: Vec<String> = Vec::new();
    let mut largest_vram = 0.0_f64;
    for line in stdout.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let mut parts = line.split(',');
        let name = parts.next().unwrap_or_default().trim();
        let vram_mib: f64 = parts.next().unwrap_or_default().trim().parse().ok()?;
        if name.is_empty() || vram_mib <= 0.0 {
            continue;
        }
        if !names.iter().any(|existing| existing == name) {
            names.push(name.to_owned());
        }
        // MiB → GB (base 10, que es como se publican las tarjetas).
        largest_vram = largest_vram.max(vram_mib * 1_048_576.0 / 1e9);
    }
    if names.is_empty() {
        return None;
    }
    let count = u32::try_from(
        stdout
            .lines()
            .filter(|line| !line.trim().is_empty())
            .count(),
    )
    .unwrap_or(1);
    let name = if count > 1 {
        format!("{count}x {}", names.join(" + "))
    } else {
        names.join(" + ")
    };
    Some(GpuInfo {
        name,
        vram_gb: (largest_vram * 10.0).round() / 10.0,
        count,
        detected_by: "nvidia-smi".to_owned(),
    })
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;

    #[test]
    fn detection_always_returns_a_usable_platform() {
        let detection = detect();
        assert_ne!(detection.platform.len(), 0);
        assert_ne!(detection.cpu_brand.len(), 0);
        assert!(detection.cpu_cores >= 1, "siempre hay al menos un núcleo");
        assert!(detection.cpu_ghz >= 0.0);
        assert!(detection.ram_gb >= 0.0);
        assert!(detection.ram_available_gb <= detection.ram_gb + 1.0);
    }

    #[test]
    fn minimal_detection_is_valid_without_sysinfo() {
        let minimal = HardwareDetection::minimal();
        assert!(minimal.gpu.is_none());
        assert_eq!(minimal.disk_kind, StorageKind::Unknown);
        assert!(minimal.cpu_cores >= 1);
        assert!(minimal.platform.contains('-'));
    }

    #[test]
    fn nvidia_detection_is_optional_and_consistent() {
        // En una máquina sin NVIDIA devuelve None; con NVIDIA, datos coherentes. Las dos
        // ramas son resultados válidos: lo que no vale es inventar una GPU.
        match detect_nvidia() {
            None => {}
            Some(gpu) => {
                assert_ne!(gpu.name.len(), 0);
                assert!(gpu.vram_gb > 0.0, "una GPU detectada tiene VRAM");
                assert!(gpu.count >= 1);
                assert_eq!(gpu.detected_by, "nvidia-smi");
            }
        }
    }

    #[test]
    fn disk_kind_is_one_of_the_known_values() {
        let detection = detect();
        assert!(matches!(
            detection.disk_kind,
            StorageKind::Ssd | StorageKind::Hdd | StorageKind::Unknown
        ));
    }
}
