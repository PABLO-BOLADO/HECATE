//! TLS del ingress, probado con un nodo real y un cliente TLS real.
//!
//! # Por qué con TLS de verdad
//!
//! Un test que sólo compruebe que el aceptador se construye no dice nada sobre lo que un cliente
//! recibe. Aquí hay un `hecate-node serve` con `--tls-cert`/`--tls-key` y dos clientes: uno que
//! habla TLS y otro que habla HTTP plano por error. Lo que se mide es lo que cada uno ve.
//!
//! # El caso del cliente equivocado, y por qué tiene una respuesta y no un cierre
//!
//! Cuando alguien manda `GET /health` a un puerto TLS, un servidor puede cerrar la conexión y ya.
//! Eso deja un «no responde» indistinguible de un nodo caído. Se contesta un `400` en claro
//! diciendo que el puerto habla TLS: el cliente lee el motivo en la primera línea y no tiene que
//! adivinar. Es una decisión, y está en el ADR 0021.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Arc;
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};

struct Nodo {
    child: Child,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn dir(nombre: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("hecate-tls-it-{nombre}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("crea el directorio");
    dir
}

/// Genera un certificado autofirmado válido para `localhost` y `127.0.0.1`.
///
/// Se devuelven también los bytes DER del certificado: el cliente de prueba los usa como raíz de
/// confianza, de modo que la verificación **de verdad** se ejerce. Un cliente que acepta cualquier
/// certificado no probaría que el servidor presenta el que se le dijo.
fn certificado(dir: &Path) -> (PathBuf, PathBuf, Vec<u8>) {
    let par =
        rcgen::generate_simple_self_signed(vec!["localhost".to_owned(), "127.0.0.1".to_owned()])
            .expect("genera el certificado");
    let ruta_cert = dir.join("nodo.crt");
    let ruta_clave = dir.join("nodo.key");
    std::fs::write(&ruta_cert, par.cert.pem()).expect("escribe el certificado");
    std::fs::write(&ruta_clave, par.key_pair.serialize_pem()).expect("escribe la clave");
    (ruta_cert, ruta_clave, par.cert.der().to_vec())
}

async fn arrancar(node_id: &str, dir: &Path, tls: Option<(&Path, &Path)>) -> (Nodo, SocketAddr) {
    let puerto = mesh_worker_net::testing::free_port();
    let listen: SocketAddr = format!("127.0.0.1:{puerto}").parse().expect("direccion");
    let puerto_ingress = mesh_worker_net::testing::free_port();
    let ingress: SocketAddr = format!("127.0.0.1:{puerto_ingress}")
        .parse()
        .expect("direccion del ingress");

    // El tap no tiene nada que ver con esto, pero el nodo escribe su estado en el mismo
    // directorio: así el test limpia una sola carpeta.
    let log = dir.join(format!("{node_id}.log"));
    let mut comando = Command::new(env!("CARGO_BIN_EXE_hecate-node"));
    comando
        .arg("serve")
        .arg("--node-id")
        .arg(node_id)
        .arg("--model")
        .arg("ncm-chat")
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
        .stderr(Stdio::from(
            std::fs::File::create(&log).expect("crea el log"),
        ));
    if let Some((cert, clave)) = tls {
        comando
            .arg("--tls-cert")
            .arg(cert)
            .arg("--tls-key")
            .arg(clave);
    }
    let child = comando.spawn().expect("arranca hecate-node serve");
    esperar_escucha(ingress).await;
    (Nodo { child }, ingress)
}

async fn esperar_escucha(direccion: SocketAddr) {
    for _ in 0..400 {
        if tokio::net::TcpStream::connect(direccion).await.is_ok() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    panic!("el puerto {direccion} no aceptó conexiones");
}

/// Cliente TLS que confía **sólo** en el certificado que se le pasa.
fn cliente_tls(der: Vec<u8>) -> tokio_rustls::TlsConnector {
    let mut raices = tokio_rustls::rustls::RootCertStore::empty();
    raices
        .add(tokio_rustls::rustls::pki_types::CertificateDer::from(der))
        .expect("el certificado entra como raiz");
    let config = tokio_rustls::rustls::ClientConfig::builder_with_provider(Arc::new(
        tokio_rustls::rustls::crypto::ring::default_provider(),
    ))
    .with_safe_default_protocol_versions()
    .expect("versiones por omision")
    .with_root_certificates(raices)
    .with_no_client_auth();
    tokio_rustls::TlsConnector::from(Arc::new(config))
}

/// `GET /health` sobre TLS. Devuelve `(estado, cuerpo)`.
async fn pedir_tls(
    conector: &tokio_rustls::TlsConnector,
    direccion: SocketAddr,
    ruta: &str,
) -> (u16, String) {
    let tcp = tokio::net::TcpStream::connect(direccion)
        .await
        .expect("conecta");
    let nombre = tokio_rustls::rustls::pki_types::ServerName::try_from("localhost")
        .expect("nombre valido")
        .to_owned();
    let mut flujo = conector.connect(nombre, tcp).await.expect("handshake TLS");
    let peticion = format!("GET {ruta} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n");
    flujo
        .write_all(peticion.as_bytes())
        .await
        .expect("escribe la peticion");
    let mut buffer = Vec::new();
    let mut trozo = [0u8; 8192];
    loop {
        let leido = tokio::time::timeout(Duration::from_secs(10), flujo.read(&mut trozo))
            .await
            .expect("responde en 10 s")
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

/// `GET /health` en HTTP plano. Devuelve lo que el servidor conteste, o el motivo del fallo.
async fn pedir_plano(direccion: SocketAddr, ruta: &str) -> Result<String, String> {
    let mut flujo = tokio::net::TcpStream::connect(direccion)
        .await
        .map_err(|error| format!("no conecta: {error}"))?;
    let peticion = format!("GET {ruta} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n");
    flujo
        .write_all(peticion.as_bytes())
        .await
        .map_err(|error| format!("no escribe: {error}"))?;
    let mut buffer = vec![0u8; 8192];
    let leido = match tokio::time::timeout(Duration::from_secs(5), flujo.read(&mut buffer)).await {
        Ok(Ok(leido)) => leido,
        Ok(Err(error)) => return Err(format!("no lee: {error}")),
        Err(_) => return Err("no contesta en 5 s".to_owned()),
    };
    Ok(String::from_utf8_lossy(&buffer[..leido]).into_owned())
}

/// El nodo con TLS contesta a un cliente TLS y publica `tls_enabled`.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn con_tls_el_health_responde_cifrado_y_lo_declara() {
    let dir = dir("cifrado");
    let (cert, clave, der) = certificado(&dir);
    let (_nodo, ingress) = arrancar("nodo-tls", &dir, Some((&cert, &clave))).await;

    let conector = cliente_tls(der);
    let (estado, cuerpo) = pedir_tls(&conector, ingress, "/health").await;
    assert_eq!(
        estado, 200,
        "el health por TLS tiene que responder: {cuerpo}"
    );
    let salud: serde_json::Value = serde_json::from_str(&cuerpo).expect("JSON de salud");
    assert_eq!(
        salud["tls_enabled"],
        serde_json::Value::Bool(true),
        "el health tiene que decir que el puerto esta cifrado: {salud}"
    );
    let _ = std::fs::remove_dir_all(&dir);
}

/// Un cliente HTTP plano contra el puerto TLS recibe un `400` que lo explica.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn un_cliente_http_plano_recibe_un_400_que_le_dice_que_hace_falta_tls() {
    let dir = dir("plano");
    let (cert, clave, _der) = certificado(&dir);
    let (_nodo, ingress) = arrancar("nodo-tls-plano", &dir, Some((&cert, &clave))).await;

    let respuesta = pedir_plano(ingress, "/health")
        .await
        .expect("el servidor tiene que contestar algo, no cerrar en silencio");
    assert!(
        respuesta.starts_with("HTTP/1.1 400"),
        "la respuesta tiene que ser un 400 en claro: {respuesta}"
    );
    assert!(
        respuesta.to_lowercase().contains("tls"),
        "el motivo tiene que nombrar TLS, o el operador no sabra que mirar: {respuesta}"
    );
    let _ = std::fs::remove_dir_all(&dir);
}

/// Sin TLS, el mismo cliente plano funciona y `/health` lo declara.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn sin_tls_el_http_plano_sigue_funcionando_y_lo_declara() {
    let dir = dir("sin");
    let (_nodo, ingress) = arrancar("nodo-plano", &dir, None).await;
    let respuesta = pedir_plano(ingress, "/health")
        .await
        .expect("el puerto tiene que contestar");
    assert!(respuesta.starts_with("HTTP/1.1 200"), "{respuesta}");
    let cuerpo = respuesta
        .split_once("\r\n\r\n")
        .map_or("", |(_, cuerpo)| cuerpo);
    let salud: serde_json::Value = serde_json::from_str(cuerpo).expect("JSON de salud");
    assert_eq!(salud["tls_enabled"], serde_json::Value::Bool(false));
    let _ = std::fs::remove_dir_all(&dir);
}

/// Un certificado sin clave no arranca, y el error dice cuál falta.
///
/// Es el error de tecleo más común. Arrancar en claro «porque faltaba una bandera» sería lo peor
/// de los dos mundos: el operador creería que el puerto está cifrado y no lo estaría.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn el_certificado_sin_clave_no_arranca_y_lo_dice() {
    let dir = dir("incompleto");
    let (cert, _clave, _der) = certificado(&dir);
    let salida = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .arg("serve")
        .arg("--node-id")
        .arg("nodo-incompleto")
        .arg("--model")
        .arg("ncm-chat")
        .arg("--listen")
        .arg("127.0.0.1:0")
        .arg("--ingress")
        .arg("127.0.0.1:0")
        .arg("--layers")
        .arg("0-11")
        .arg("--mock-backend")
        .arg("--no-guard")
        .arg("--no-discovery")
        .arg("--tls-cert")
        .arg(&cert)
        .output()
        .expect("ejecuta el binario");
    assert!(!salida.status.success(), "tiene que fallar");
    let error = String::from_utf8_lossy(&salida.stderr);
    assert!(
        error.contains("--tls-key"),
        "el error tiene que nombrar la bandera que falta: {error}"
    );
    let _ = std::fs::remove_dir_all(&dir);
}
