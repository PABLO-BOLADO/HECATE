//! Mil peticiones seguidas: ¿se queda algo abierto?
//!
//! # Qué se comprueba y por qué hacía falta
//!
//! El ingress abre **una conexión por petición** (`Connection: close`) y tiene tres registros que
//! crecen con el uso: las peticiones en vuelo, las muestras de latencia de `/v1/metrics` y el
//! archivo del tap si está encendido. Hasta la `v3.3.0` nadie había enviado más de un puñado de
//! peticiones seguidas a un nodo, así que una fuga de descriptores —o un registro que no se vacía—
//! habría aparecido en producción como un nodo que «va bien» durante una hora y luego deja de
//! aceptar conexiones.
//!
//! Este test manda mil peticiones **en serie** y, cada cien, pregunta a `/health`. Dos comprobaciones:
//!
//! 1. **`in_flight` vuelve a cero.** Un `in_flight` que crece significa que el registro de
//!    peticiones en vuelo no se limpia en algún camino, y entonces `/v1/metrics` mentiría sobre el
//!    atasco y el contador de cancelación dejaría basura.
//! 2. **Los descriptores del proceso no crecen de forma monótona.** Crecimiento monótono en las
//!    diez muestras es la firma de una fuga; fluctuación con la misma media no lo es.
//!
//! # Lo que este test NO mide, y se dice
//!
//! * **Memoria.** `Get-Process` la daría, pero en Windows el RSS de un proceso de Tokio sube y baja
//!   con el asignador y sin un perfil de retención no se distingue una fuga de un asignador que no
//!   devuelve páginas. Publicar ese número invitaría a leerlo como si midiera algo.
//! * **Descriptores del cliente de prueba.** El test abre mil sockets desde el mismo proceso; sus
//!   sockets quedan en `TIME_WAIT` y su cuenta no dice nada del servidor.
//! * **Una fuga lenta.** Mil peticiones son una muestra corta. Una fuga de un descriptor cada
//!   millón de peticiones pasaría desapercibida, y se dice en vez de fingir cobertura.
//!
//! # Windows y Linux, cada uno por su vía
//!
//! En Windows el número sale de `Get-Process -Id <pid>`; en Linux, de contar `/proc/<pid>/fd`. Si
//! no se puede leer por ninguna de las dos —un macOS sin `lsof`, por ejemplo— el test **no falla**:
//! comprueba `in_flight` y publica en la salida que los descriptores no se han medido. Un test que
//! falla porque no sabe mirar enseña a ignorarlo.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::process::{Child, Command, Stdio};
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// Peticiones totales, en serie. El ticket pedía mil y mil son.
const PETICIONES: usize = 1000;
/// Cada cuántas peticiones se mira el proceso.
const CADA: usize = 100;

struct Nodo {
    child: Child,
    ingress: SocketAddr,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

impl Nodo {
    /// Identificador del proceso, para preguntarle al sistema por sus descriptores.
    fn pid(&self) -> u32 {
        self.child.id()
    }
}

async fn arrancar(node_id: &str, modelo: &str) -> Nodo {
    let puerto = mesh_worker_net::testing::free_port();
    let listen: SocketAddr = format!("127.0.0.1:{puerto}").parse().expect("direccion");
    let puerto_ingress = mesh_worker_net::testing::free_port();
    let ingress: SocketAddr = format!("127.0.0.1:{puerto_ingress}")
        .parse()
        .expect("direccion del ingress");
    let child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .arg("serve")
        .arg("--node-id")
        .arg(node_id)
        .arg("--model")
        .arg(modelo)
        .arg("--listen")
        .arg(listen.to_string())
        .arg("--ingress")
        .arg(ingress.to_string())
        .arg("--layers")
        .arg("0-11")
        .arg("--mock-backend")
        .arg("--no-guard")
        .arg("--no-discovery")
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("arranca hecate-node serve");
    esperar_escucha(ingress).await;
    Nodo { child, ingress }
}

async fn esperar_escucha(direccion: SocketAddr) {
    for _ in 0..600 {
        if tokio::net::TcpStream::connect(direccion).await.is_ok() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    panic!("el puerto {direccion} no aceptó conexiones");
}

/// Una petición HTTP cruda. Devuelve `(estado, cuerpo)`.
async fn pedir(direccion: SocketAddr, metodo: &str, ruta: &str, cuerpo: &str) -> (u16, String) {
    let mut flujo = tokio::net::TcpStream::connect(direccion)
        .await
        .expect("conecta al ingress");
    let peticion = if metodo == "GET" {
        format!("{metodo} {ruta} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
    } else {
        format!(
            "{metodo} {ruta} HTTP/1.1\r\nHost: localhost\r\nContent-Length: {}\r\n\
             Content-Type: application/json\r\nConnection: close\r\n\r\n{cuerpo}",
            cuerpo.len()
        )
    };
    flujo.write_all(peticion.as_bytes()).await.expect("escribe");
    let mut buffer = Vec::new();
    let mut trozo = [0u8; 8192];
    loop {
        let leido = tokio::time::timeout(Duration::from_secs(20), flujo.read(&mut trozo))
            .await
            .expect("responde en 20 s")
            .expect("lee");
        if leido == 0 {
            break;
        }
        buffer.extend_from_slice(&trozo[..leido]);
    }
    let texto = String::from_utf8_lossy(&buffer).into_owned();
    let (cabeceras, cuerpo) = texto.split_once("\r\n\r\n").unwrap_or((&texto, ""));
    let estado = cabeceras
        .split_whitespace()
        .nth(1)
        .and_then(|codigo| codigo.parse().ok())
        .unwrap_or(0);
    (estado, cuerpo.to_owned())
}

/// Descriptores abiertos del proceso, si este sistema deja contarlos.
///
/// `None` no es un fallo del test: es «aquí no se puede mirar», y se publica como tal.
fn descriptores(pid: u32) -> Option<u64> {
    #[cfg(windows)]
    {
        let salida = Command::new("powershell")
            .args([
                "-NoProfile",
                "-Command",
                &format!("(Get-Process -Id {pid}).HandleCount"),
            ])
            .output()
            .ok()?;
        if !salida.status.success() {
            return None;
        }
        String::from_utf8_lossy(&salida.stdout).trim().parse().ok()
    }
    #[cfg(not(windows))]
    {
        // En Linux, un descriptor abierto es una entrada de `/proc/<pid>/fd`.
        let entradas = std::fs::read_dir(format!("/proc/{pid}/fd")).ok()?;
        u64::try_from(entradas.count()).ok()
    }
}

/// Mil peticiones en serie: `in_flight` a cero cada cien y descriptores sin crecimiento monótono.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mil_peticiones_seguidas_no_dejan_nada_abierto() {
    let nodo = arrancar("nodo-fuga", "ncm-chat").await;

    // Antes de la primera petición: línea base. Sin ella no se puede decir si el proceso acabó con
    // más descriptores que con los que empezó.
    let inicial = descriptores(nodo.pid());

    let mut muestras = Vec::with_capacity(PETICIONES / CADA);
    let mut exitos = 0usize;
    for n in 1..=PETICIONES {
        let (estado, cuerpo) = pedir(
            nodo.ingress,
            "POST",
            "/v1/completions",
            r#"{"prompt":"cuanto es 2 + 2"}"#,
        )
        .await;
        assert_eq!(estado, 200, "petición {n} falló; cuerpo: {cuerpo}");
        exitos += 1;

        if n % CADA == 0 {
            let (estado, cuerpo) = pedir(nodo.ingress, "GET", "/health", "").await;
            assert_eq!(estado, 200, "el /health de la petición {n} falló");
            let salud: serde_json::Value =
                serde_json::from_str(&cuerpo).expect("/health responde JSON");
            assert_eq!(
                salud["in_flight"].as_u64(),
                Some(0),
                "tras {n} peticiones en serie no puede quedar ninguna en vuelo: {salud}"
            );
            muestras.push((n, descriptores(nodo.pid())));
        }
    }
    assert_eq!(exitos, PETICIONES);

    // Y el contador de `/v1/metrics` tiene que decir exactamente mil: si contara de menos, alguna
    // petición no habría pasado por el punto donde se mide y el registro de arriba estaría mirando
    // otra cosa.
    let (estado, cuerpo) = pedir(nodo.ingress, "GET", "/v1/metrics", "").await;
    assert_eq!(estado, 200);
    let metricas: serde_json::Value = serde_json::from_str(&cuerpo).expect("métricas en JSON");
    assert_eq!(
        metricas["requests_total"].as_u64(),
        Some(1000),
        "el contador de peticiones no cuadra: {metricas}"
    );
    assert_eq!(metricas["in_flight"].as_u64(), Some(0));

    let medidas: Vec<u64> = muestras.iter().filter_map(|(_, valor)| *valor).collect();
    if medidas.len() < 3 {
        eprintln!(
            "fugas · {PETICIONES} peticiones · descriptores NO medidos en este sistema (sólo in_flight)"
        );
        return;
    }
    let primero = medidas.first().copied().unwrap_or(0);
    let ultimo = medidas.last().copied().unwrap_or(0);
    let monotono = medidas.windows(2).all(|par| par[1] > par[0]);
    eprintln!(
        "fugas · {PETICIONES} peticiones · descriptores {primero} → {ultimo} (inicial {}) · serie {medidas:?}",
        inicial.map_or_else(|| "n/d".to_owned(), |valor| valor.to_string())
    );
    assert!(
        !monotono,
        "los descriptores crecen en todas y cada una de las {} muestras ({medidas:?}): \
         ésa es la firma de una fuga",
        medidas.len()
    );
    // Además del criterio del ticket, un techo: fluctuar está bien, doblarse no. Cien descriptores
    // de margen absorben el grupo de hilos y los buffers del sistema sin tapar una fuga real.
    assert!(
        ultimo <= primero + 100,
        "los descriptores pasaron de {primero} a {ultimo} en {PETICIONES} peticiones"
    );
}
