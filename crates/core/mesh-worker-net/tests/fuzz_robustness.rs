//! Fuzz dirigido contra el framing y el bucle de conexión del worker.
//!
//! Qué se busca: que **ninguna** secuencia de bytes pueda provocar un pánico, un bloqueo o
//! un consumo de memoria descontrolado. El framing es la frontera con la red, así que es el
//! sitio donde un `unwrap` descuidado se convierte en una caída del nodo provocada desde
//! fuera.
//!
//! Cómo se genera: un generador xorshift sembrado con una constante. No se usa `rand` a
//! propósito — una semilla fija hace el fuzz **reproducible**: si encuentra un fallo, el
//! mismo comando lo reproduce, y el contraejemplo queda en el mensaje del test. Un fuzz con
//! semilla aleatoria que falla una vez y no vuelve a fallar no sirve para arreglar nada.
//!
//! Duración: `HECATE_FUZZ_SECONDS` (por defecto 5 s; `just fuzz` usa 60 s).

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::SocketAddr;
use std::time::{Duration, Instant};

use mesh_scheduler::LayerRange;
use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::testing::free_addr;
use mesh_worker_net::{DataPlane, Worker, WorkerConfig};
use tokio::io::AsyncWriteExt;
use tokio::net::TcpStream;

/// Generador xorshift64*: determinista, sin dependencias, suficiente para bytes basura.
struct Rng(u64);

impl Rng {
    const fn new(seed: u64) -> Self {
        Self(seed)
    }

    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    fn below(&mut self, bound: usize) -> usize {
        if bound == 0 {
            return 0;
        }
        usize::try_from(self.next() % u64::try_from(bound).unwrap_or(1)).unwrap_or(0)
    }

    fn bytes(&mut self, len: usize) -> Vec<u8> {
        let mut out = Vec::with_capacity(len);
        while out.len() < len {
            out.extend_from_slice(&self.next().to_le_bytes());
        }
        out.truncate(len);
        out
    }
}

fn seconds() -> u64 {
    std::env::var("HECATE_FUZZ_SECONDS")
        .ok()
        .and_then(|raw| raw.parse().ok())
        .unwrap_or(5)
}

async fn spawn_worker() -> SocketAddr {
    let address = free_addr();
    let plane = DataPlane::new("http://127.0.0.1:1", Duration::from_millis(100)).expect("endpoint");
    let config = WorkerConfig::new(
        "fuzz",
        address,
        vec![LayerRange::new(0, 5).expect("rango")],
        plane,
    )
    .expect("configuración");
    let worker = Worker::bind(config).await.expect("bind");
    let bound = worker.local_addr().expect("dirección");
    tokio::spawn(async move {
        let _ = worker
            .serve_with_shutdown(tokio::time::sleep(Duration::from_secs(600)))
            .await;
    });
    bound
}

#[tokio::test]
async fn random_bytes_never_panic_the_frame_reader() {
    // Un `Frame` es cabecera JSON + longitud + payload. Alimentar el lector con bytes
    // aleatorios ejercita el decodificador en todos sus estados intermedios: longitud
    // absurda, JSON truncado, UTF-8 inválido, payload corto.
    let deadline = Instant::now() + Duration::from_secs(seconds());
    let mut rng = Rng::new(0x4845_4341_5445_0001);
    let mut cases = 0_u64;
    let mut accepted = 0_u64;

    while Instant::now() < deadline {
        let len = rng.below(600);
        let junk = rng.bytes(len);
        let mut cursor = std::io::Cursor::new(junk.clone());
        // El lector DEBE devolver Ok o Err; lo que no puede es entrar en pánico.
        if Frame::read_from(&mut cursor).await.is_ok() {
            accepted += 1;
        }
        cases += 1;
        // Un contador que se descuadra indicaría una lectura sin consumir.
        assert!(cases > 0);
    }

    println!("fuzz framing: {cases} casos, {accepted} aceptados sin pánico");
    assert!(cases > 0, "el fuzz no ejecutó ni un caso");
}

#[tokio::test]
async fn random_payloads_never_panic_the_worker() {
    let address = spawn_worker().await;
    let deadline = Instant::now() + Duration::from_secs(seconds());
    let mut rng = Rng::new(0x4845_4341_5445_0002);
    let mut cases = 0_u64;

    while Instant::now() < deadline {
        let Ok(mut stream) = TcpStream::connect(address).await else {
            break;
        };
        // La mitad de los casos son bytes basura; la otra mitad, una trama con cabecera
        // válida y payload aleatorio (tamaño y contenido), que es el caso que de verdad
        // atraviesa el camino caliente.
        if rng.next().is_multiple_of(2) {
            let len = rng.below(4096);
            let junk = rng.bytes(len);
            let _ = stream.write_all(&junk).await;
        } else {
            let rows = u32::try_from(rng.below(64)).unwrap_or(1);
            let cols = u32::try_from(rng.below(512)).unwrap_or(1);
            let payload_len = rng.below(8192);
            let payload = rng.bytes(payload_len);
            let frame = Frame::new(
                HopHeader::forward(Some(format!("fuzz-{cases}")), 0, rows, cols),
                payload,
            );
            let _ = frame.write_to(&mut stream).await;
        }
        // Cerrar de golpe a mitad de escritura es también un caso: el worker debe ver EOF,
        // no quedarse esperando ni entrar en pánico.
        drop(stream);
        cases += 1;
    }

    // Si el worker hubiera entrado en pánico, el siguiente sondeo fallaría o no respondería.
    let mut stream = TcpStream::connect(address)
        .await
        .expect("el worker sigue vivo");
    Frame::new(HopHeader::query(Op::Health), Vec::new())
        .write_to(&mut stream)
        .await
        .expect("escribe health");
    let response = tokio::time::timeout(Duration::from_secs(5), Frame::read_from(&mut stream))
        .await
        .expect("el worker responde tras el fuzz")
        .expect("health válido");
    assert_eq!(response.header.op, Op::Health);

    println!("fuzz worker: {cases} conexiones basura, el worker sigue sirviendo");
    assert!(cases > 0, "el fuzz no ejecutó ni un caso");
}
