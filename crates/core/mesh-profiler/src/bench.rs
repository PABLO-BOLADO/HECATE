//! Benchmarks reales del nodo: cómputo, memoria, disco y red.
//!
//! Nada de esta sección consulta una tabla de especificaciones. Cada número sale de
//! ejecutar trabajo y cronometrarlo, y cada benchmark está acotado para que el perfilado
//! completo ronde **un segundo o dos** — un nodo que tarda 30 s en perfilarse no puede
//! reincorporarse a un enjambre en caliente.
//!
//! # Qué mide cada prueba y qué no
//!
//! | Prueba | Mide | No mide |
//! |---|---|---|
//! | [`bench_matmul`] | GFLOPS fp32 reales del nodo | rendimiento de tensor cores ni de GPU |
//! | [`bench_memory`] | ancho de banda de memoria sostenido | latencia de acceso aleatorio |
//! | [`bench_disk`] | lectura y escritura secuencial | IOPS aleatorias |
//! | [`bench_network_latency`] | RTT del bucle local | latencia hacia otro nodo (depende de la red) |
//!
//! Los dos últimos "no mide" son importantes. El benchmark de red usa `127.0.0.1`: mide la
//! **pila de red del sistema** (syscalls, `TCP_NODELAY`, escalado del socket), no el enlace
//! entre máquinas. Sirve como suelo: si un nodo tarda 2 ms en bucle local, ningún enlace
//! real será más rápido.

use std::hint::black_box;
use std::io::{Read, Write};
use std::path::Path;
use std::time::{Duration, Instant};

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

use crate::error::ProfilerError;

/// Tamaño de matriz del benchmark de cómputo.
pub const MATMUL_SIZE: usize = 192;

/// Repeticiones del benchmark de cómputo.
pub const MATMUL_ROUNDS: u32 = 3;

/// Bytes del buffer del benchmark de memoria (32 MiB).
pub const MEMORY_BYTES: usize = 32 * 1024 * 1024;

/// Bytes del fichero temporal del benchmark de disco (24 MiB).
pub const DISK_BYTES: usize = 24 * 1024 * 1024;

/// Muestras del benchmark de red.
pub const NETWORK_SAMPLES: u32 = 21;

/// Resultado del benchmark de cómputo.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct MatmulResult {
    /// Lado de la matriz cuadrada.
    pub size: usize,
    /// Repeticiones ejecutadas.
    pub rounds: u32,
    /// Tiempo total.
    pub elapsed_ms: f64,
    /// Rendimiento sostenido en GFLOPS (millones de operaciones por segundo).
    pub gflops: f64,
}

/// Resultado del benchmark de memoria.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct MemoryResult {
    /// Bytes leídos por pasada.
    pub bytes: usize,
    /// Ancho de banda sostenido en GB/s.
    pub gbps: f64,
}

/// Resultado del benchmark de almacenamiento.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct DiskResult {
    /// Bytes escritos y leídos.
    pub bytes: usize,
    /// Escritura secuencial en MB/s.
    pub write_mbps: f64,
    /// Lectura secuencial en MB/s.
    pub read_mbps: f64,
}

/// Resultado del benchmark de red.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct NetworkResult {
    /// RTT mediano del bucle local, en ms.
    pub rtt_ms: f64,
    /// Muestras tomadas.
    pub samples: u32,
}

/// Conjunto de benchmarks ejecutados.
#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct BenchmarkSuite {
    /// Cómputo.
    pub matmul: MatmulResult,
    /// Memoria.
    pub memory: MemoryResult,
    /// Disco (`None` si el directorio temporal no permite escribir).
    pub disk: Option<DiskResult>,
    /// Red.
    pub network: Option<NetworkResult>,
    /// Duración total del perfilado.
    pub total_ms: f64,
}

/// Multiplica dos matrices cuadradas `n × n` en `f32` con orden `i-k-j`.
///
/// El orden `i-k-j` recorre la fila de `B` de forma contigua y acumula sobre la fila de
/// `C`, que cabe en caché: es el bucle ingenuo bien escrito, y da un número honesto de lo
/// que el nodo hace sin BLAS ni vectorización manual.
fn matmul(a: &[f32], b: &[f32], c: &mut [f32], n: usize) {
    for i in 0..n {
        let c_row = &mut c[i * n..(i + 1) * n];
        for k in 0..n {
            let a_ik = a[i * n + k];
            if a_ik == 0.0 {
                continue;
            }
            let b_row = &b[k * n..(k + 1) * n];
            for j in 0..n {
                c_row[j] += a_ik * b_row[j];
            }
        }
    }
}

/// Mide el rendimiento fp32 del nodo con una multiplicación de matrices.
///
/// # Errors
///
/// Devuelve [`ProfilerError::BenchmarkUnavailable`] si `size` es menor que 8 o `rounds` es
/// cero.
pub fn bench_matmul(size: usize, rounds: u32) -> Result<MatmulResult, ProfilerError> {
    if size < 8 {
        return Err(ProfilerError::BenchmarkUnavailable {
            benchmark: "matmul".to_owned(),
            reason: format!("un lado de {size} es demasiado pequeño para medir algo"),
        });
    }
    if rounds == 0 {
        return Err(ProfilerError::BenchmarkUnavailable {
            benchmark: "matmul".to_owned(),
            reason: "hacen falta al menos una repetición".to_owned(),
        });
    }
    let elements = size * size;
    let mut a = vec![0.0_f32; elements];
    let mut b = vec![0.0_f32; elements];
    let mut c = vec![0.0_f32; elements];
    for index in 0..elements {
        a[index] = ((index % 17) as f32 - 8.0) / 8.0;
        b[index] = ((index % 13) as f32 - 6.0) / 6.0;
    }

    let started = Instant::now();
    for _ in 0..rounds {
        matmul(&a, &b, &mut c, size);
        // Impide que el optimizador elimine el trabajo: el resultado se usa.
        a[0] += black_box(c[0]) * 1e-9;
    }
    let elapsed = started.elapsed();

    let flops = 2.0 * (size as f64).powi(3) * f64::from(rounds);
    let seconds = elapsed.as_secs_f64().max(1e-9);
    Ok(MatmulResult {
        size,
        rounds,
        elapsed_ms: seconds * 1000.0,
        gflops: flops / seconds / 1e9,
    })
}

/// Mide el ancho de banda de memoria leyendo un buffer grande.
///
/// # Por qué cuatro acumuladores
///
/// Una suma escalar (`sum += x`) tiene una dependencia encadenada por iteración: cada suma
/// espera a la anterior, y el bucle se queda en ~1 elemento por ciclo aunque la memoria
/// pueda servir muchos más. Con cuatro acumuladores independientes el procesador puede
/// solapar cuatro lecturas, y la medida pasa a reflejar la memoria en lugar de la unidad de
/// coma flotante. Con un solo acumulador esta prueba daba **7.5 GB/s** en una máquina que
/// sostiene bastantes más: el número era del bucle, no del hardware.
///
/// # Errors
///
/// Devuelve [`ProfilerError::BenchmarkUnavailable`] si el buffer es menor de 1 MiB.
pub fn bench_memory(bytes: usize) -> Result<MemoryResult, ProfilerError> {
    if bytes < 1024 * 1024 {
        return Err(ProfilerError::BenchmarkUnavailable {
            benchmark: "memory".to_owned(),
            reason: format!("un buffer de {bytes} bytes no llena ninguna caché"),
        });
    }
    let elements = bytes / std::mem::size_of::<f32>();
    let buffer: Vec<f32> = (0..elements).map(|index| (index % 251) as f32).collect();
    let started = Instant::now();
    // Tres pasadas: una sola mide sobre todo el coste de arranque de página.
    let mut total = 0.0_f64;
    for _ in 0..3 {
        let mut lanes = [0.0_f32; 4];
        let mut chunks = buffer.chunks(4);
        for chunk in &mut chunks {
            if let [a, b, c, d] = chunk {
                lanes[0] += *a;
                lanes[1] += *b;
                lanes[2] += *c;
                lanes[3] += *d;
            } else {
                // Resto final: menos de cuatro elementos.
                for value in chunk {
                    lanes[0] += *value;
                }
            }
        }
        total += f64::from(black_box(lanes.iter().sum::<f32>()));
    }
    let elapsed = started.elapsed();
    let read_bytes = 3.0 * (bytes as f64);
    let gbps = read_bytes / elapsed.as_secs_f64().max(1e-9) / 1e9;
    black_box(total);
    Ok(MemoryResult { bytes, gbps })
}

/// Mide lectura y escritura secuencial dejando un fichero temporal en `directory`.
///
/// # Errors
///
/// Devuelve [`ProfilerError::Io`] si no se puede crear, escribir, leer o borrar el
/// fichero. El fichero se borra siempre, incluso si la medición falla a mitad.
pub fn bench_disk(directory: &Path, bytes: usize) -> Result<DiskResult, ProfilerError> {
    if bytes < 1024 * 1024 {
        return Err(ProfilerError::BenchmarkUnavailable {
            benchmark: "disk".to_owned(),
            reason: format!("{bytes} bytes no permiten medir un disco"),
        });
    }
    let path = directory.join(format!("hecate-bench-{}.bin", std::process::id()));
    let payload: Vec<u8> = (0..bytes).map(|index| (index % 251) as u8).collect();

    let write_started = Instant::now();
    let write_outcome = (|| -> std::io::Result<()> {
        let mut file = std::fs::File::create(&path)?;
        file.write_all(&payload)?;
        file.sync_all()
    })();
    let write_elapsed = write_started.elapsed();
    if let Err(error) = write_outcome {
        let _ = std::fs::remove_file(&path);
        return Err(ProfilerError::Io(format!(
            "no se pudo escribir {}: {error}",
            path.display()
        )));
    }

    let read_started = Instant::now();
    let read_outcome = (|| -> std::io::Result<usize> {
        let mut file = std::fs::File::open(&path)?;
        let mut buffer = vec![0_u8; bytes];
        let mut filled = 0_usize;
        while filled < bytes {
            let read = file.read(&mut buffer[filled..])?;
            if read == 0 {
                break;
            }
            filled += read;
        }
        Ok(filled)
    })();
    let read_elapsed = read_started.elapsed();
    let _ = std::fs::remove_file(&path);

    let filled = read_outcome.map_err(|error| {
        ProfilerError::Io(format!("no se pudo leer {}: {error}", path.display()))
    })?;
    let megabytes = bytes as f64 / 1e6;
    Ok(DiskResult {
        bytes,
        write_mbps: megabytes / write_elapsed.as_secs_f64().max(1e-9),
        read_mbps: filled as f64 / 1e6 / read_elapsed.as_secs_f64().max(1e-9),
    })
}

/// Mide el RTT del bucle local con un eco TCP.
///
/// # Errors
///
/// Devuelve [`ProfilerError::Io`] si no se puede abrir el socket, o
/// [`ProfilerError::BenchmarkUnavailable`] si `samples` es cero o el eco no responde.
pub async fn bench_network_latency(samples: u32) -> Result<NetworkResult, ProfilerError> {
    if samples == 0 {
        return Err(ProfilerError::BenchmarkUnavailable {
            benchmark: "network".to_owned(),
            reason: "hacen falta al menos una muestra".to_owned(),
        });
    }
    let listener = TcpListener::bind("127.0.0.1:0")
        .await
        .map_err(|error| ProfilerError::Io(format!("no se pudo abrir el listener: {error}")))?;
    let address = listener
        .local_addr()
        .map_err(|error| ProfilerError::Io(format!("sin dirección local: {error}")))?;

    let server = tokio::spawn(async move {
        let Ok((mut socket, _)) = listener.accept().await else {
            return;
        };
        let _ = socket.set_nodelay(true);
        let mut buffer = [0_u8; 8];
        loop {
            if socket.read_exact(&mut buffer).await.is_err() {
                return;
            }
            if socket.write_all(&buffer).await.is_err() {
                return;
            }
        }
    });

    let mut client = TcpStream::connect(address)
        .await
        .map_err(|error| ProfilerError::Io(format!("no se pudo conectar al eco: {error}")))?;
    client
        .set_nodelay(true)
        .map_err(|error| ProfilerError::Io(format!("TCP_NODELAY falló: {error}")))?;

    let mut timings = Vec::with_capacity(samples as usize);
    for _ in 0..samples {
        let started = Instant::now();
        client
            .write_all(&[7_u8; 8])
            .await
            .map_err(|error| ProfilerError::Io(format!("escritura de eco falló: {error}")))?;
        let mut buffer = [0_u8; 8];
        client
            .read_exact(&mut buffer)
            .await
            .map_err(|error| ProfilerError::Io(format!("lectura de eco falló: {error}")))?;
        timings.push(started.elapsed().as_secs_f64() * 1000.0);
    }
    drop(client);
    server.abort();

    let rtt = median(&mut timings);
    if !rtt.is_finite() || rtt <= 0.0 {
        return Err(ProfilerError::BenchmarkUnavailable {
            benchmark: "network".to_owned(),
            reason: format!("RTT no concluyente: {rtt}"),
        });
    }
    Ok(NetworkResult {
        rtt_ms: rtt,
        samples,
    })
}

/// Mediana de una muestra, ordenando in situ.
///
/// Se usa la mediana y no la media porque el primer mensaje de un socket paga el
/// establecimiento y arrastraría la media sin representar el estado estable.
#[must_use]
pub fn median(values: &mut [f64]) -> f64 {
    if values.is_empty() {
        return 0.0;
    }
    values.sort_by(f64::total_cmp);
    let middle = values.len() / 2;
    if values.len().is_multiple_of(2) {
        // Media de los dos centrales sin sumar antes de dividir, para no desbordar.
        values[middle - 1] / 2.0 + values[middle] / 2.0
    } else {
        values[middle]
    }
}

/// Ejecuta la batería completa con los tamaños por defecto.
///
/// Los benchmarks de disco y red son **opcionales**: si el entorno no los permite (un
/// contenedor sin escritura, un sistema sin loopback) se devuelve `None` en ese campo en
/// lugar de abortar el perfilado entero. Un perfil parcial y honesto es más útil que
/// ninguno.
pub async fn run_benchmarks() -> Result<BenchmarkSuite, ProfilerError> {
    let started = Instant::now();
    let matmul = bench_matmul(MATMUL_SIZE, MATMUL_ROUNDS)?;
    let memory = bench_memory(MEMORY_BYTES)?;
    let disk = bench_disk(&std::env::temp_dir(), DISK_BYTES).ok();
    let network = bench_network_latency(NETWORK_SAMPLES).await.ok();
    Ok(BenchmarkSuite {
        matmul,
        memory,
        disk,
        network,
        total_ms: started.elapsed().as_secs_f64() * 1000.0,
    })
}

/// Umbral de lectura por encima del cual el medio se considera estado sólido.
///
/// `150 MB/s` está por encima del techo realista de un disco mecánico de portátil (unos
/// 120 MB/s) y muy por debajo de cualquier SSD SATA. Se usa sólo cuando el sistema no
/// reporta el tipo.
pub const SSD_READ_THRESHOLD_MBPS: f64 = 150.0;

/// Infiere el tipo de almacenamiento a partir de la lectura medida.
#[must_use]
pub fn infer_storage_kind(read_mbps: f64) -> crate::capability::StorageKind {
    use crate::capability::StorageKind;
    if read_mbps <= 0.0 {
        StorageKind::Unknown
    } else if read_mbps >= SSD_READ_THRESHOLD_MBPS {
        StorageKind::Ssd
    } else {
        StorageKind::Hdd
    }
}

/// Convierte una duración en milisegundos con decimales.
#[must_use]
pub fn as_millis(duration: Duration) -> f64 {
    duration.as_secs_f64() * 1000.0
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

    #[test]
    fn matmul_produces_a_plausible_throughput() {
        // Cinco muestras y se exige que **la mejor** supere el umbral. No es indulgencia: es que
        // `cargo test` compila **sin optimizar** y este binario corre 83 tests en paralelo, así
        // que una muestra de ~1 MFLOP puede caer entera en una ventana en la que el planificador
        // atiende a otro hilo. Se vio fallar con 0,044 GFLOPS —23,7 ms para 1,05 MFLOP— mientras
        // las mismas tres vueltas en solitario daban verde: el número medido era de la medición,
        // no de la máquina. Un fallo de verdad (un `matmul` de coste equivocado, un reloj mal
        // leído) no deja ninguna muestra buena que rescatar.
        let muestras: Vec<MatmulResult> =
            (0..5).map(|_| bench_matmul(64, 2).expect("mide")).collect();
        let mejor = muestras
            .iter()
            .map(|muestra| muestra.gflops)
            .fold(f64::NEG_INFINITY, f64::max);
        let detalle: Vec<String> = muestras
            .iter()
            .map(|muestra| format!("{:.4}", muestra.gflops))
            .collect();
        // Cualquier máquina de este siglo supera 0.05 GFLOPS en fp32 escalar.
        assert!(
            mejor > 0.05,
            "GFLOPS = {mejor} en la mejor de 5 muestras: {}",
            detalle.join(", ")
        );
        assert!(muestras.iter().all(|muestra| muestra.gflops.is_finite()));
        assert!(muestras.iter().all(|muestra| muestra.size == 64));
        assert!(muestras.iter().all(|muestra| muestra.rounds == 2));
        assert!(muestras.iter().all(|muestra| muestra.elapsed_ms > 0.0));
    }

    #[test]
    fn matmul_validates_its_parameters() {
        assert!(bench_matmul(4, 1).is_err());
        assert!(bench_matmul(64, 0).is_err());
    }

    #[test]
    fn matmul_is_deterministic_in_its_arithmetic() {
        // El tiempo varía, el resultado no: se comprueba la función interna.
        let n = 16;
        let mut a = vec![1.0_f32; n * n];
        let b = vec![2.0_f32; n * n];
        let mut c = vec![0.0_f32; n * n];
        matmul(&a, &b, &mut c, n);
        // Cada fila de C = n * (1 * 2) = 32.
        assert!(c.iter().all(|value| (*value - 32.0).abs() < 1e-4));
        a[0] = 0.0;
        let mut c2 = vec![0.0_f32; n * n];
        matmul(&a, &b, &mut c2, n);
        assert!((c2[0] - 30.0).abs() < 1e-4);
    }

    #[test]
    fn memory_bandwidth_is_measurable() {
        let result = bench_memory(4 * 1024 * 1024).expect("mide");
        assert!(result.gbps > 0.1, "GB/s = {}", result.gbps);
        assert!(result.gbps < 10_000.0, "GB/s absurdo: {}", result.gbps);
        assert_eq!(result.bytes, 4 * 1024 * 1024);
    }

    #[test]
    fn memory_rejects_tiny_buffers() {
        assert!(bench_memory(1024).is_err());
    }

    #[test]
    fn disk_benchmark_writes_reads_and_cleans_up() {
        let directory = std::env::temp_dir();
        let result = bench_disk(&directory, 2 * 1024 * 1024).expect("mide");
        assert!(result.read_mbps > 1.0, "MB/s = {}", result.read_mbps);
        assert!(result.write_mbps > 1.0, "MB/s = {}", result.write_mbps);
        assert_eq!(result.bytes, 2 * 1024 * 1024);
        // El fichero temporal no debe quedar en el directorio.
        let leftovers = std::fs::read_dir(&directory)
            .expect("lee el directorio")
            .filter_map(Result::ok)
            .filter(|entry| {
                entry
                    .file_name()
                    .to_string_lossy()
                    .starts_with("hecate-bench-")
            })
            .count();
        assert_eq!(leftovers, 0, "quedaron ficheros temporales del benchmark");
    }

    #[test]
    fn disk_benchmark_reports_a_missing_directory() {
        let missing = std::path::Path::new("/ruta/que/no/existe/hecate");
        assert!(bench_disk(missing, 2 * 1024 * 1024).is_err());
    }

    #[test]
    fn disk_validates_size() {
        assert!(bench_disk(&std::env::temp_dir(), 4096).is_err());
    }

    #[tokio::test]
    async fn network_latency_is_measured_on_loopback() {
        let result = bench_network_latency(9).await.expect("mide");
        assert!(result.rtt_ms > 0.0, "RTT = {}", result.rtt_ms);
        // El bucle local nunca debería tardar 50 ms por mensaje.
        assert!(result.rtt_ms < 50.0, "RTT inverosímil: {}", result.rtt_ms);
        assert_eq!(result.samples, 9);
    }

    #[tokio::test]
    async fn network_rejects_zero_samples() {
        assert!(bench_network_latency(0).await.is_err());
    }

    #[test]
    fn median_handles_even_and_odd_lengths() {
        assert_eq!(median(&mut [3.0, 1.0, 2.0]), 2.0);
        assert_eq!(median(&mut [4.0, 1.0, 3.0, 2.0]), 2.5);
        assert_eq!(median(&mut [7.0]), 7.0);
        assert_eq!(median(&mut []), 0.0);
        // La mediana ignora el valor atípico que arrastraría la media.
        assert_eq!(median(&mut [1.0, 2.0, 3.0, 1000.0]), 2.5);
    }

    #[test]
    fn storage_kind_is_inferred_from_the_measurement() {
        assert_eq!(
            infer_storage_kind(2500.0),
            crate::capability::StorageKind::Ssd
        );
        assert_eq!(
            infer_storage_kind(90.0),
            crate::capability::StorageKind::Hdd
        );
        assert_eq!(
            infer_storage_kind(0.0),
            crate::capability::StorageKind::Unknown
        );
    }

    #[tokio::test]
    async fn full_suite_runs_and_reports_a_duration() {
        let suite = run_benchmarks().await.expect("perfila");
        assert!(suite.matmul.gflops > 0.0);
        assert!(suite.memory.gbps > 0.0);
        assert!(suite.total_ms > 0.0);
        // En un equipo normal el perfilado debe caber en unos segundos; si tarda más,
        // los tamaños están mal calibrados.
        assert!(
            suite.total_ms < 30_000.0,
            "perfilado de {} ms",
            suite.total_ms
        );
    }

    #[test]
    fn as_millis_keeps_decimals() {
        assert!((as_millis(Duration::from_micros(1500)) - 1.5).abs() < 1e-9);
    }
}
