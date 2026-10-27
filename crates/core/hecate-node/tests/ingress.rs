//! Integración del ingress HTTP con el binario real.
//!
//! Arranca `hecate-node serve` como **proceso hijo** y le habla por HTTP de verdad. No usa el
//! `IngressState` en proceso porque lo que hay que demostrar es que la fontanería del arranque
//! (flags, binding, anuncio del puerto) produce un servidor que responde; probar el tipo por
//! dentro ya lo hacen los tests unitarios de `src/ingress.rs`.
//!
//! # Por qué vive aquí y no en `tests/rust/tests/`
//!
//! La variable de entorno `CARGO_BIN_EXE_hecate-node` sólo existe para los tests del **mismo
//! paquete** que declara el `[[bin]]`. El crate de integración `mesh-integration-tests` no
//! depende de este binario y no puede nombrarlo sin duplicar la ruta del ejecutable, que se
//! rompería en cuanto cambiara el perfil de compilación.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

/// Proceso del nodo, con limpieza garantizada aunque el test falle.
struct Nodo {
    child: Child,
    ingress_port: u16,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Arranca un nodo con ingress sobre el motor mock y devuelve el proceso y su puerto.
fn arrancar_nodo() -> Nodo {
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-ingress",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
            "--ingress",
            "127.0.0.1:0",
            "--mock-backend",
            // Sin guardián ni mDNS: el test mide el ingress, no el perfilado ni la red local.
            "--no-guard",
            "--no-discovery",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .expect("arrancar hecate-node");

    let stdout = child.stdout.take().expect("stdout del nodo");
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();
    // La primera línea con contenido es el JSON de arranque, que ya trae el puerto efectivo.
    loop {
        line.clear();
        let read = reader.read_line(&mut line).expect("leer arranque");
        assert_ne!(read, 0, "el nodo terminó sin anunciar su arranque");
        if line.trim_start().starts_with('{') {
            break;
        }
    }
    let announcement: serde_json::Value =
        serde_json::from_str(line.trim()).expect("el arranque debe ser JSON");
    let ingress_port = announcement["ingress_port"]
        .as_u64()
        .expect("el arranque debe anunciar ingress_port") as u16;
    assert_ne!(
        ingress_port, 0,
        "el puerto del ingress no puede ser efímero sin resolver"
    );

    Nodo {
        child,
        ingress_port,
    }
}

/// Respuesta HTTP cruda ya troceada.
struct Respuesta {
    status: u16,
    body: String,
}

/// Hace un `POST` con JSON y devuelve estado y cuerpo.
///
/// Se escribe a mano en lugar de reutilizar el cliente del crate porque aquí interesa que el
/// test **no** comparta código con lo que está probando: si el cliente y el servidor tuvieran
/// el mismo fallo de análisis, el test pasaría.
fn post_json(port: u16, path: &str, body: &str) -> Respuesta {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout de lectura");
    let request = format!(
        "POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    );
    stream
        .write_all(request.as_bytes())
        .expect("escribir la petición");
    stream.flush().expect("vaciar el socket");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer la respuesta");

    let (head, body) = raw
        .split_once("\r\n\r\n")
        .expect("la respuesta debe tener cabeceras y cuerpo");
    let status = head
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|code| code.parse().ok())
        .expect("la respuesta debe traer un código de estado");
    Respuesta {
        status,
        body: body.to_owned(),
    }
}

/// Espera a que el ingress acepte conexiones.
fn esperar_ingress(port: u16) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while Instant::now() < deadline {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return;
        }
        std::thread::sleep(Duration::from_millis(25));
    }
    panic!("el ingress del puerto {port} no abrió a tiempo");
}

#[test]
fn un_post_de_completion_devuelve_texto() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola mundo desde el ingress","max_tokens":8}"#,
    );

    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(parsed["served_by_local"], serde_json::Value::Bool(true));
    assert_eq!(parsed["model_id"], "ncm-test");
    assert_eq!(parsed["backend"], "mock");
    assert!(
        parsed["text"].as_str().is_some_and(|text| !text.is_empty()),
        "el nodo debe devolver texto: {parsed}"
    );
    // `skill` no se infiere en ningún sitio, así que el router decide por modelo y coste.
    assert!(parsed["routing_note"].is_string());
}

#[test]
fn un_prompt_vacio_devuelve_400() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(nodo.ingress_port, "/v1/completions", r#"{"prompt":"   "}"#);

    assert_eq!(respuesta.status, 400, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert!(parsed["error"]["message"].is_string());
}

#[test]
fn un_modelo_que_nadie_sirve_devuelve_404() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"modelo-inexistente"}"#,
    );

    assert_eq!(respuesta.status, 404, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    let message = parsed["error"]["message"]
        .as_str()
        .expect("el error debe traer mensaje");
    assert!(message.contains("modelo-inexistente"), "{message}");
}

#[test]
fn una_ruta_desconocida_devuelve_404_y_un_metodo_erroneo_405() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(nodo.ingress_port, "/v1/otra-cosa", "{}");
    assert_eq!(respuesta.status, 404, "cuerpo: {}", respuesta.body);

    // `GET /v1/completions` no está permitido; sólo `POST`.
    let mut stream = TcpStream::connect(("127.0.0.1", nodo.ingress_port)).expect("conectar");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    stream
        .write_all(b"GET /v1/completions HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")
        .expect("escribir");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer");
    assert!(raw.starts_with("HTTP/1.1 405"), "{raw}");
}

#[test]
fn la_salud_del_ingress_responde_sin_motor_de_por_medio() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let mut stream = TcpStream::connect(("127.0.0.1", nodo.ingress_port)).expect("conectar");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")
        .expect("escribir");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer");
    assert!(raw.starts_with("HTTP/1.1 200"), "{raw}");
    assert!(raw.contains("\"alive\":true"), "{raw}");
}
