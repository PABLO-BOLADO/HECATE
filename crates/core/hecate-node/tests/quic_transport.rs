//! Un nodo real sirviendo por QUIC, de extremo a extremo.
//!
//! Estos tests existen para que `--transport quic` no sea una rama que nadie ejecuta. Arrancan el
//! binario con certificados reales en disco, hablan con él por QUIC y comprueban que responde a una
//! trama `Health` del mismo protocolo que usa TCP.
//!
//! # Por qué los certificados se escriben en disco
//!
//! Porque es lo que hace un operador: QUIC exige TLS 1.3 y no hay modo sin cifrar, así que el nodo
//! recibe `--quic-cert` y `--quic-key`. Un test que se saltara esa ruta no probaría el camino de
//! producción, sólo el motor por dentro.
//!
//! # El ingress sigue siendo TCP
//!
//! El ingress HTTP/1.1 es TCP y no cambia con este flag: lo que cambia es el **plano de datos** del
//! worker. Servir HTTP sobre QUIC sería HTTP/3, que este repositorio no implementa; decir lo
//! contrario sería vender algo que no hay.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::quic::{QuicConnector, client_config};
use mesh_worker_net::transport::TransportConnector;

/// Nodo en marcha, con limpieza garantizada aunque el test falle.
struct Nodo {
    child: Child,
    worker: std::net::SocketAddr,
    certificado: PathBuf,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Escribe un certificado autofirmado y su clave en el directorio temporal y devuelve las rutas.
fn escribir_certificados(marca: &str) -> (PathBuf, PathBuf) {
    let generado = rcgen::generate_simple_self_signed(vec!["localhost".to_owned()])
        .expect("certificado autofirmado");
    let dir = std::env::temp_dir();
    let cert = dir.join(format!("hecate-quic-{marca}-cert.pem"));
    let key = dir.join(format!("hecate-quic-{marca}-key.pem"));
    std::fs::write(&cert, generado.cert.pem()).expect("escribir certificado");
    std::fs::write(&key, generado.key_pair.serialize_pem()).expect("escribir clave");
    (cert, key)
}

/// Arranca el nodo con `--transport quic` y espera a su anuncio de arranque.
fn arrancar_nodo_quic(marca: &str) -> Nodo {
    let (cert, key) = escribir_certificados(marca);
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-quic",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--transport",
            "quic",
            "--quic-cert",
            cert.to_str().expect("ruta utf-8"),
            "--quic-key",
            key.to_str().expect("ruta utf-8"),
            "--mock-backend",
            "--no-guard",
            "--no-discovery",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("arrancar hecate-node");

    let stdout = child.stdout.take().expect("stdout del nodo");
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();
    loop {
        line.clear();
        let read = reader.read_line(&mut line).expect("leer arranque");
        if read == 0 {
            let mut error = String::new();
            if let Some(mut stderr) = child.stderr.take() {
                use std::io::Read as _;
                let _ = stderr.read_to_string(&mut error);
            }
            panic!("el nodo terminó sin anunciarse por QUIC. stderr: {error}");
        }
        if line.trim_start().starts_with('{') {
            break;
        }
    }
    let anuncio: serde_json::Value =
        serde_json::from_str(line.trim()).expect("el arranque debe ser JSON");
    let listen = anuncio["listen"]
        .as_str()
        .expect("el arranque debe anunciar `listen`");
    let worker = listen.parse().expect("`listen` debe ser una dirección");

    Nodo {
        child,
        worker,
        certificado: cert,
    }
}

/// Conector que confía en el certificado del nodo.
fn conector(certificado: &Path) -> QuicConnector {
    let pem = std::fs::read(certificado).expect("leer certificado");
    let chain = mesh_worker_net::quic::certificados_desde_pem(&pem).expect("PEM válido");
    let config = client_config(&chain).expect("config de cliente");
    QuicConnector::new(
        "127.0.0.1:0".parse().expect("dirección"),
        config,
        "localhost",
    )
    .expect("conector")
}

#[tokio::test]
async fn un_nodo_arrancado_con_transport_quic_responde_a_health() {
    let nodo = arrancar_nodo_quic("health");
    let conector = conector(&nodo.certificado);

    let mut stream = tokio::time::timeout(Duration::from_secs(10), conector.connect(nodo.worker))
        .await
        .expect("no debe agotar el plazo")
        .expect("conecta por QUIC");

    let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
    stream
        .send_frame(&peticion.encode().expect("trama"))
        .await
        .expect("envía health");
    let bytes = tokio::time::timeout(Duration::from_secs(10), stream.recv_frame())
        .await
        .expect("no debe agotar el plazo")
        .expect("recibe health");
    let respuesta = Frame::decode(&bytes).expect("trama válida");
    assert_eq!(respuesta.header.op, Op::Health);
    assert_eq!(
        stream.backend(),
        mesh_worker_net::TransportBackend::Quic,
        "el flujo tiene que declararse QUIC, no TCP"
    );
    conector.close();
}

#[tokio::test]
async fn por_quic_se_abren_varios_flujos_sobre_la_misma_conexion_del_nodo() {
    // La razón de existir del motor: varias peticiones simultáneas sin abrir conexión cada vez.
    let nodo = arrancar_nodo_quic("flujos");
    let conector = std::sync::Arc::new(conector(&nodo.certificado));
    let worker = nodo.worker;

    let mut tareas = Vec::new();
    for _ in 0..5 {
        let conector = std::sync::Arc::clone(&conector);
        tareas.push(tokio::spawn(async move {
            let mut stream = conector.connect(worker).await.expect("conecta");
            stream
                .send_frame(
                    &Frame::new(HopHeader::query(Op::Health), Vec::new())
                        .encode()
                        .expect("trama"),
                )
                .await
                .expect("envía");
            stream.recv_frame().await.expect("recibe")
        }));
    }
    for tarea in tareas {
        let bytes = tarea.await.expect("la tarea termina");
        assert_eq!(Frame::decode(&bytes).expect("trama").header.op, Op::Health);
    }
    conector.close();
}

#[tokio::test]
async fn sin_certificados_el_nodo_no_arranca_y_dice_por_que() {
    // QUIC exige TLS. Un nodo que arrancara sin certificado tendría que inventarse uno, y un nodo
    // autofirmado no puede ser autenticado por nadie: se prefiere el error de arranque.
    let salida = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-sin-cert",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--transport",
            "quic",
            "--mock-backend",
            "--no-guard",
            "--no-discovery",
        ])
        .output()
        .expect("arrancar hecate-node");
    assert!(!salida.status.success(), "tenía que fallar");
    let error = String::from_utf8_lossy(&salida.stderr);
    assert!(
        error.contains("--quic-cert"),
        "el error debe nombrar la bandera que falta: {error}"
    );
}
