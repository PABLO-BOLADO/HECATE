//! Telemetría del host y contención observada.
//!
//! # Por qué se mide contención y no sólo "CPU %"
//!
//! El guardián de recursos necesita saber si el host está ocupado. La cifra obvia es el
//! porcentaje de CPU, y `sysinfo` la da. Pero hay un segundo dato que importa más para la
//! IA local: **cuánto se ha ralentizado este proceso**. Un nodo con la CPU al 85 % pero con
//! núcleos libres sigue sirviendo; uno al 40 % con el *scheduler* saturado, no.
//!
//! Ese dato no se puede inferir del porcentaje: se mide. [`ContentionProbe`] ejecuta la
//! misma carga aritmética dos veces —una al perfilary otra al muestrear— y compara. La
//! diferencia es el factor de contención real que sufre la IA local.

use std::time::Instant;

use crate::bench::bench_matmul;
use crate::error::ProfilerError;

/// Bytes de un gibibyte.
const BYTES_PER_GIB: f64 = 1_073_741_824.0;

/// Instantánea de la carga del host.
///
/// # Dos pares de cifras, no una
///
/// `cpu_utilization` y `memory_utilization` describen el **sistema**; `process_cpu` y
/// `process_ram` describen **este proceso**. La distinción no es cosmética: un nodo con el
/// sistema al 30 % pero este proceso clavado al 90 % de un núcleo es un nodo donde la IA
/// local está acaparando, y un nodo al 80 % de sistema con este proceso al 5 % es un nodo
/// ocupado por otra cosa. Las dos situaciones piden decisiones distintas, y con una sola
/// cifra se tomaba la misma. Ver `docs/adr/0002-host-guarantee.md`.
///
/// Los nombres `cpu_utilization` / `memory_utilization` se conservan por compatibilidad con
/// lo ya serializado; [`HostMetrics::system_cpu`] y [`HostMetrics::system_ram`] son los
/// accesores con los nombres que usa la política, para que se lea como se decidió.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct HostMetrics {
    /// Uso de CPU del sistema en `[0, 1]`.
    pub cpu_utilization: f64,
    /// Uso de memoria del sistema en `[0, 1]`.
    pub memory_utilization: f64,
    /// Contención medida en `[0, 1]`: cuánto se ha ralentizado este proceso frente a su
    /// línea base. `0` es un host que no estorba.
    pub contention: f64,
    /// Memoria disponible, en GB.
    pub available_gb: f64,
    /// CPU consumida por **este proceso**, normalizada por el número de núcleos: `1.0` es
    /// «todos los núcleos a tope con este proceso». `0` si no se pudo medir.
    pub process_cpu: f64,
    /// Memoria residente de **este proceso** como fracción de la RAM total, en `[0, 1]`.
    pub process_ram: f64,
    /// Momento de la muestra (ms desde la época Unix).
    pub sampled_unix_ms: u64,
}

impl HostMetrics {
    /// Muestra "host ocioso": útil como valor inicial y en tests.
    #[must_use]
    pub const fn idle() -> Self {
        Self {
            cpu_utilization: 0.0,
            memory_utilization: 0.0,
            contention: 0.0,
            available_gb: 0.0,
            process_cpu: 0.0,
            process_ram: 0.0,
            sampled_unix_ms: 0,
        }
    }

    /// Carga efectiva del host: el máximo entre el uso de CPU y la contención medida.
    ///
    /// Se toma el máximo porque las dos señales detectan problemas distintos (CPU ocupada
    /// frente a proceso estrangulado) y basta con que una esté mal para que la IA local
    /// deba ceder.
    ///
    /// **No incluye `process_cpu`**: un proceso que se acapara a sí mismo no es un host
    /// estrujado, y mezclarlos impediría distinguir «cedo porque molesto» de «cedo porque el
    /// usuario está trabajando». La política los trata por separado.
    #[must_use]
    pub fn effective_load(&self) -> f64 {
        self.cpu_utilization.max(self.contention).clamp(0.0, 1.0)
    }

    /// Uso de CPU del **sistema** en `[0, 1]`.
    #[must_use]
    pub fn system_cpu(&self) -> f64 {
        self.cpu_utilization
    }

    /// Uso de memoria del **sistema** en `[0, 1]`.
    #[must_use]
    pub fn system_ram(&self) -> f64 {
        self.memory_utilization
    }

    /// Construye una muestra con los valores indicados.
    #[must_use]
    pub fn new(cpu_utilization: f64, memory_utilization: f64) -> Self {
        Self {
            cpu_utilization: cpu_utilization.clamp(0.0, 1.0),
            memory_utilization: memory_utilization.clamp(0.0, 1.0),
            contention: 0.0,
            available_gb: 0.0,
            process_cpu: 0.0,
            process_ram: 0.0,
            sampled_unix_ms: 0,
        }
    }

    /// Añade la contención medida y la memoria disponible.
    #[must_use]
    pub const fn with_contention(mut self, contention: f64, available_gb: f64) -> Self {
        self.contention = contention;
        self.available_gb = available_gb;
        self
    }

    /// Añade las cifras del **proceso** (no del sistema).
    #[must_use]
    pub fn with_process(mut self, process_cpu: f64, process_ram: f64) -> Self {
        self.process_cpu = process_cpu.clamp(0.0, 1.0);
        self.process_ram = process_ram.clamp(0.0, 1.0);
        self
    }
}

/// Línea base de rendimiento para medir contención.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct ContentionBaseline {
    /// GFLOPS medidos con el host en el estado de referencia.
    pub gflops: f64,
}

impl ContentionBaseline {
    /// Captura la línea base ejecutando el benchmark de cómputo.
    ///
    /// # Errors
    ///
    /// Propaga el error del benchmark si el nodo no puede ejecutarlo.
    pub fn capture() -> Result<Self, ProfilerError> {
        let result = bench_matmul(96, 2)?;
        Ok(Self {
            gflops: result.gflops,
        })
    }

    /// Crea una línea base con un valor conocido (para tests y para persistir).
    #[must_use]
    pub const fn from_gflops(gflops: f64) -> Self {
        Self { gflops }
    }

    /// Mide la contención actual comparando con la línea base.
    ///
    /// # Errors
    ///
    /// Propaga el error del benchmark si el nodo no puede ejecutarlo.
    pub fn sample_contention(&self) -> Result<f64, ProfilerError> {
        if self.gflops <= 0.0 {
            return Ok(0.0);
        }
        let current = bench_matmul(96, 2)?;
        Ok(contention_from_slowdown(self.gflops, current.gflops))
    }
}

/// Convierte una caída de rendimiento en factor de contención en `[0, 1]`.
///
/// Si el nodo rinde igual que en su línea base, la contención es `0`. Si rinde la mitad,
/// es `0.5`. Un nodo que rinde **más** que su línea base (turbo, caché caliente) da `0`:
/// no hay contención negativa.
#[must_use]
pub fn contention_from_slowdown(baseline_gflops: f64, current_gflops: f64) -> f64 {
    if baseline_gflops <= 0.0 {
        return 0.0;
    }
    // Un nodo que rinde más que su línea base no tiene contención negativa: el exceso se
    // ignora, no se resta.
    let ratio = (current_gflops / baseline_gflops).clamp(0.0, 1.0);
    (1.0 - ratio).clamp(0.0, 1.0)
}

/// Muestreador de carga del host basado en `sysinfo`.
///
/// `sysinfo` calcula el uso de CPU como diferencia entre dos refrescos, así que la primera
/// muestra sale a cero. [`HostSampler::new`] ya ejecuta el refresco inicial y espera el
/// intervalo mínimo, de modo que la primera llamada a [`HostSampler::sample`] devuelve un
/// valor real.
pub struct HostSampler {
    system: sysinfo::System,
    baseline: Option<ContentionBaseline>,
}

impl HostSampler {
    /// Crea el muestreador y espera el intervalo mínimo de `sysinfo`.
    ///
    /// Es una función bloqueante de ~200 ms: se llama al arrancar el nodo, no en el bucle
    /// de servicio.
    #[must_use]
    pub fn new() -> Self {
        // On Linux the library keeps a file of every process of the machine open between
        // two readings, to read faster, up to half of the descriptors the process may have:
        // a node on a board held some 340 that way before it had answered anything (seen
        // the first time the tests ran on a board, 2026-12-02), and the test that looks
        // for descriptors left open could not tell them from a leak. No file is kept: a
        // reading every few seconds opens what it reads and closes it. Elsewhere this
        // does nothing.
        sysinfo::set_open_files_limit(0);
        let mut system = sysinfo::System::new();
        system.refresh_cpu_usage();
        system.refresh_memory();
        std::thread::sleep(sysinfo::MINIMUM_CPU_UPDATE_INTERVAL);
        system.refresh_cpu_usage();
        Self {
            system,
            baseline: None,
        }
    }

    /// Añade una línea base de contención al muestreador.
    #[must_use]
    pub const fn with_baseline(mut self, baseline: ContentionBaseline) -> Self {
        self.baseline = Some(baseline);
        self
    }

    /// Toma una muestra de la carga del host.
    ///
    /// Si no hay línea base, la contención se queda en `0` y la decisión se apoya sólo en
    /// el uso de CPU y memoria. Es un modo degradado consciente: mejor un guardián ciego a
    /// la contención que uno que se invente el dato.
    pub fn sample(&mut self) -> HostMetrics {
        self.system.refresh_cpu_usage();
        self.system.refresh_memory();
        let cpu = f64::from(self.system.global_cpu_usage()) / 100.0;
        let total = self.system.total_memory();
        let available = self.system.available_memory();
        let memory = if total == 0 {
            0.0
        } else {
            1.0 - (available as f64 / total as f64)
        };
        let contention = self
            .baseline
            .and_then(|baseline| baseline.sample_contention().ok())
            .unwrap_or(0.0);
        let (process_cpu, process_ram) = self.sample_process(total);
        HostMetrics {
            cpu_utilization: cpu.clamp(0.0, 1.0),
            memory_utilization: memory.clamp(0.0, 1.0),
            contention,
            available_gb: available as f64 / BYTES_PER_GIB,
            process_cpu,
            process_ram,
            sampled_unix_ms: unix_millis(),
        }
    }

    /// Mide la CPU y la memoria de **este** proceso.
    ///
    /// `sysinfo` da la CPU del proceso en porcentaje de **un** núcleo, que puede pasar de
    /// 100, así que se normaliza por el número de núcleos: así `1.0` significa «este proceso
    /// ocupa todos los núcleos», que es la escala en la que están escritos los umbrales.
    ///
    /// Si el proceso no aparece en la lista —permisos, sistemas que no lo exponen— se
    /// devuelve `(0, 0)` y la política se apoya sólo en las cifras del sistema. Es un modo
    /// degradado consciente: mejor un guardián ciego al proceso que uno que se invente el
    /// dato y pause un nodo por una cifra inventada.
    fn sample_process(&mut self, total_memory: u64) -> (f64, f64) {
        let pid = sysinfo::get_current_pid().ok();
        let Some(pid) = pid else {
            return (0.0, 0.0);
        };
        self.system.refresh_processes_specifics(
            sysinfo::ProcessesToUpdate::Some(&[pid]),
            true,
            sysinfo::ProcessRefreshKind::nothing()
                .with_cpu()
                .with_memory(),
        );
        let Some(process) = self.system.process(pid) else {
            return (0.0, 0.0);
        };
        let cores = f64::from(u32::try_from(self.system.cpus().len()).unwrap_or(1)).max(1.0);
        let cpu = f64::from(process.cpu_usage()) / (100.0 * cores);
        let ram = if total_memory == 0 {
            0.0
        } else {
            process.memory() as f64 / total_memory as f64
        };
        (cpu.clamp(0.0, 1.0), ram.clamp(0.0, 1.0))
    }

    /// The share of the machine's processor taken by processes that are not the tissue's
    /// own, in `[0, 1]`: what the person at the machine, and everything else that runs on it,
    /// is using. `own` are the beginnings of the names of the tissue's processes (the node,
    /// its engines), in lower case.
    ///
    /// # Why it exists
    ///
    /// The load of the whole host cannot tell a cell whether to give way: the cell's own
    /// engine is most of that load while it works, and a cell that read it would give way to
    /// itself. What matters is what the others take.
    ///
    /// The first call after the sampler is made counts every process as idle, because the
    /// use of a process is the difference between two readings: its result is to be thrown
    /// away. An accelerator is not read: somebody using only the accelerator is not seen.
    pub fn cpu_of_the_others(&mut self, own: &[&str]) -> f64 {
        self.system.refresh_cpu_usage();
        // Only the processor time of each process is read: its name comes with it. Asked
        // for everything the library reads by default (memory, what it wrote to disk, its
        // executable), one look at a machine of some 270 processes took 14.8 ms of
        // processor, and 7.8 so; the node looks every two seconds (report 23.89).
        self.system.refresh_processes_specifics(
            sysinfo::ProcessesToUpdate::All,
            true,
            sysinfo::ProcessRefreshKind::nothing().with_cpu(),
        );
        let cores = f64::from(u32::try_from(self.system.cpus().len()).unwrap_or(1)).max(1.0);
        let whole = f64::from(self.system.global_cpu_usage()) / 100.0;
        let of_the_tissue: f64 = self
            .system
            .processes()
            .values()
            .filter(|process| {
                let name = process.name().to_string_lossy().to_lowercase();
                own.iter().any(|beginning| name.starts_with(beginning))
            })
            .map(|process| f64::from(process.cpu_usage()))
            .sum::<f64>()
            / (100.0 * cores);
        share_of_the_others(whole, of_the_tissue)
    }

    /// Memoria disponible según el último refresco, en GB.
    #[must_use]
    pub fn available_gb(&self) -> f64 {
        self.system.available_memory() as f64 / BYTES_PER_GIB
    }
}

impl Default for HostSampler {
    fn default() -> Self {
        Self::new()
    }
}

/// What is left of the load of the whole machine once the tissue's own is taken away, in
/// `[0, 1]`. The two are read a moment apart and the second can come out above the first:
/// that is nobody else using the machine, not a negative share.
#[must_use]
pub fn share_of_the_others(whole: f64, of_the_tissue: f64) -> f64 {
    (whole - of_the_tissue).clamp(0.0, 1.0)
}

/// Milisegundos desde la época Unix.
#[must_use]
pub fn unix_millis() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |duration| {
            u64::try_from(duration.as_millis()).unwrap_or(u64::MAX)
        })
}

/// Mide cuánto tarda una operación trivial, para diagnósticos.
#[must_use]
pub fn measure_latency_of<F: FnOnce()>(work: F) -> f64 {
    let started = Instant::now();
    work();
    started.elapsed().as_secs_f64() * 1000.0
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic,
        clippy::float_cmp
    )]

    use super::*;

    /// Looking at every process of the machine leaves none of their files open.
    #[cfg(target_os = "linux")]
    #[test]
    fn reading_the_processes_of_the_machine_keeps_no_file_of_theirs_open() {
        let kept = || {
            std::fs::read_dir("/proc/self/fd")
                .expect("the descriptors of this process")
                .filter_map(Result::ok)
                .filter_map(|entry| std::fs::read_link(entry.path()).ok())
                .filter(|target| {
                    let target = target.to_string_lossy();
                    target.starts_with("/proc/") && target.ends_with("/stat")
                })
                .count()
        };
        let mut sampler = HostSampler::new();
        let _ = sampler.cpu_of_the_others(&["hecate"]);
        let _ = sampler.cpu_of_the_others(&["hecate"]);
        assert_eq!(
            kept(),
            0,
            "KEPT OPEN: a file for every process of the machine"
        );
    }

    #[test]
    fn what_the_others_use_is_the_load_of_the_machine_without_the_tissues_own() {
        // The machine at nine tenths and the tissue's engines taking eight of them: the
        // others use one tenth, and a cell that read the whole load would give way to itself.
        assert!((share_of_the_others(0.9, 0.8) - 0.1).abs() < 1e-9);
        // The two readings are a moment apart: the tissue's own above the whole is nobody.
        assert!(share_of_the_others(0.5, 0.6).abs() < f64::EPSILON);
        assert!((share_of_the_others(0.7, 0.0) - 0.7).abs() < 1e-9);
        // The reading through the system: a share, and with no name of its own to leave out
        // it is the load of the machine.
        let mut sampler = HostSampler::new();
        let _ = sampler.cpu_of_the_others(&[]);
        let others = sampler.cpu_of_the_others(&["a-process-that-does-not-exist"]);
        assert!((0.0..=1.0).contains(&others), "{others}");
    }

    #[test]
    fn contention_is_zero_when_nothing_changed() {
        assert_eq!(contention_from_slowdown(100.0, 100.0), 0.0);
    }

    #[test]
    fn contention_grows_as_throughput_falls() {
        let light = contention_from_slowdown(100.0, 90.0);
        let heavy = contention_from_slowdown(100.0, 40.0);
        assert!(heavy > light);
        assert!(light > 0.0);
        assert!(heavy <= 1.0);
    }

    #[test]
    fn contention_ignores_improvements_and_degenerate_baselines() {
        // Un nodo más rápido que su línea base no tiene contención negativa.
        assert_eq!(contention_from_slowdown(50.0, 400.0), 0.0);
        assert_eq!(contention_from_slowdown(0.0, 100.0), 0.0);
        // Un nodo totalmente parado sí está al 100 % de contención.
        assert_eq!(contention_from_slowdown(100.0, 0.0), 1.0);
    }

    #[test]
    fn effective_load_takes_the_worst_signal() {
        let busy_cpu = HostMetrics::new(0.9, 0.1);
        assert!((busy_cpu.effective_load() - 0.9).abs() < 1e-9);
        let throttled = HostMetrics::new(0.1, 0.1).with_contention(0.8, 4.0);
        assert!((throttled.effective_load() - 0.8).abs() < 1e-9);
        assert_eq!(HostMetrics::idle().effective_load(), 0.0);
    }

    #[test]
    fn metrics_clamp_out_of_range_input() {
        let metrics = HostMetrics::new(3.5, -2.0);
        assert_eq!(metrics.cpu_utilization, 1.0);
        assert_eq!(metrics.memory_utilization, 0.0);
    }

    #[test]
    fn baseline_captures_a_positive_throughput() {
        let baseline = ContentionBaseline::capture().expect("captura");
        assert!(baseline.gflops > 0.0);
        let contention = baseline.sample_contention().expect("muestrea");
        assert!((0.0..=1.0).contains(&contention), "contención {contention}");
        // Repetir la misma medición no debe dar contención alta: el nodo está igual.
        assert!(contention < 0.9, "contención inverosímil: {contention}");
    }

    #[test]
    fn baseline_with_zero_throughput_reports_no_contention() {
        assert_eq!(
            ContentionBaseline::from_gflops(0.0)
                .sample_contention()
                .unwrap(),
            0.0
        );
    }

    #[test]
    fn sampler_reports_bounded_values() {
        let mut sampler = HostSampler::new();
        let metrics = sampler.sample();
        assert!((0.0..=1.0).contains(&metrics.cpu_utilization));
        assert!((0.0..=1.0).contains(&metrics.memory_utilization));
        assert!(metrics.available_gb >= 0.0);
        assert!(metrics.sampled_unix_ms > 0);
        assert!(sampler.available_gb() >= 0.0);
    }

    #[test]
    fn sampler_without_baseline_does_not_invent_contention() {
        let mut sampler = HostSampler::new();
        assert_eq!(sampler.sample().contention, 0.0);
    }

    #[test]
    fn unix_millis_is_plausible() {
        // Cualquier fecha posterior a 2020 supera 1.6e12 ms.
        assert!(unix_millis() > 1_600_000_000_000);
    }

    #[test]
    fn latency_helper_measures_something() {
        let elapsed = measure_latency_of(|| {
            std::thread::sleep(std::time::Duration::from_millis(5));
        });
        assert!(elapsed >= 4.0, "midió {elapsed} ms");
    }
}
