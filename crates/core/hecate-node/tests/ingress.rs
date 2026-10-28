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
    arrancar_nodo_con(&[])
}

/// Igual que [`arrancar_nodo`] pero añadiendo banderas al final del comando.
fn arrancar_nodo_con(extra: &[&str]) -> Nodo {
    let mut args = vec![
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
    ];
    args.extend_from_slice(extra);
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args(&args)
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

// ------------------------------------------------------------------ gossip
/// Anuncio de gossip de un par que sirve un modelo que este nodo no tiene.
fn anuncio_json(host: &str, ingress_port: u16, modelo: &str) -> String {
    serde_json::json!({
        "message_id": "nodo-remoto:1",
        "origin": "nodo-remoto",
        "hop": 0,
        "payload": {
            "node_id": "nodo-remoto",
            "host": host,
            "ingress_port": ingress_port,
            "worker_port": 9100,
            "models": [modelo],
            "skills": { modelo: "code" },
        },
    })
    .to_string()
}

#[test]
fn sin_la_bandera_el_endpoint_de_gossip_no_existe() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_json("127.0.0.1", 65000, "ncm-remoto"),
    );
    assert_eq!(
        respuesta.status, 404,
        "apagado por defecto: cuerpo {}",
        respuesta.body
    );
}

#[test]
fn un_anuncio_de_gossip_hace_que_el_router_conozca_al_par() {
    let nodo = arrancar_nodo_con(&["--gossip-ingest"]);
    esperar_ingress(nodo.ingress_port);

    // Antes del anuncio, el modelo remoto no existe para nadie: 404.
    let antes = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(antes.status, 404, "cuerpo: {}", antes.body);

    let anuncio = anuncio_json("127.0.0.1", 65000, "ncm-remoto");
    let respuesta = post_json(nodo.ingress_port, "/v1/gossip", &anuncio);
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let acuse: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("el acuse debe ser JSON");
    assert_eq!(acuse["received"], 1);
    assert_eq!(acuse["registered"][0]["node_id"], "nodo-remoto");
    assert_eq!(acuse["registered"][0]["skills"], 1);

    // Después, el router ya lo tiene: la petición sale hacia el par. Falla con 502 porque el
    // puerto 65000 no existe, pero **ya no es 404**: el experto existe para el enrutado, que es
    // exactamente lo que este test demuestra.
    let despues = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_ne!(
        despues.status, 404,
        "el anuncio de gossip debe hacer visible el modelo: {}",
        despues.body
    );
    assert_eq!(despues.status, 502, "cuerpo: {}", despues.body);
}

#[test]
fn el_health_publica_la_skill_que_llego_por_gossip() {
    let nodo = arrancar_nodo_con(&["--gossip-ingest"]);
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_json("127.0.0.1", 65000, "ncm-remoto"),
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);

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
    assert!(
        raw.contains("\"ncm-remoto\":\"code\""),
        "la skill del anuncio debe verse en /health: {raw}"
    );
}

// ------------------------------------------------------------ lectura replicada
/// Par falso: servidor HTTP que espera `retraso` y contesta con un texto fijo.
///
/// Se escribe a mano y no se arranca otro `hecate-node` por dos motivos: el motor mock no tiene
/// retardo configurable, y un par escrito aquí **no comparte código** con el cliente ni con el
/// servidor que se están probando, que es lo único que hace fiable la medición.
struct ParFalso {
    puerto: u16,
}

impl ParFalso {
    /// Arranca un par que responde `texto` tras `retraso`.
    fn arrancar(texto: &str, retraso: Duration) -> Self {
        let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind del par falso");
        let puerto = listener.local_addr().expect("dirección local").port();
        let texto = texto.to_owned();
        std::thread::spawn(move || {
            for stream in listener.incoming() {
                let Ok(mut stream) = stream else { continue };
                let texto = texto.clone();
                std::thread::spawn(move || {
                    // Leer la petición evita un RST por cerrar con datos sin consumir.
                    let mut buffer = [0u8; 2048];
                    let _ = stream.read(&mut buffer);
                    std::thread::sleep(retraso);
                    let body = format!(
                        r#"{{"text":"{texto}","backend":"falso","model_id":"ncm-remoto","served_by":"{texto}","served_by_local":true,"mode":"Standalone","expert":"x","estimated_latency_ms":0.0,"latency_ms":0.0,"tokens":1,"forwarded":false,"routing_note":"par falso"}}"#
                    );
                    let response = format!(
                        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                        body.len()
                    );
                    // Si el ingress ya cerró por haber ganado la otra réplica, esto falla y no
                    // importa: es exactamente el caso que el test provoca.
                    let _ = stream.write_all(response.as_bytes());
                    let _ = stream.flush();
                });
            }
        });
        Self { puerto }
    }
}

#[test]
fn la_lectura_replicada_devuelve_la_del_par_rapido() {
    let rapido = ParFalso::arrancar("rapido", Duration::from_millis(10));
    let lento = ParFalso::arrancar("lento", Duration::from_millis(600));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "2"]);
    esperar_ingress(nodo.ingress_port);

    for (nombre, par) in [("nodo-rapido", &rapido), ("nodo-lento", &lento)] {
        let anuncio = serde_json::json!({
            "message_id": format!("{nombre}:1"),
            "origin": nombre,
            "hop": 0,
            "payload": {
                "node_id": nombre,
                "host": "127.0.0.1",
                "ingress_port": par.puerto,
                "worker_port": 9100,
                "models": ["ncm-remoto"],
            },
        });
        let acuse = post_json(nodo.ingress_port, "/v1/gossip", &anuncio.to_string());
        assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);
    }

    let arranque = Instant::now();
    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    let transcurrido = arranque.elapsed();

    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        parsed["text"], "rapido",
        "debe ganar el par rápido; respuesta completa: {parsed}"
    );
    assert_eq!(parsed["replicated_read"], 2, "se pagó fan-out de 2");
    assert_eq!(parsed["forwarded"], serde_json::Value::Bool(true));

    // El lento tarda 600 ms. Si la respuesta llegara en ~600 ms, la lectura replicada no estaría
    // funcionando y el test lo diría en vez de pasar por casualidad.
    assert!(
        transcurrido < Duration::from_millis(400),
        "la respuesta tardó {transcurrido:?}: no se está quedando con la primera réplica que acierta"
    );
}

#[test]
fn con_fanout_uno_el_reenvio_es_simple() {
    let rapido = ParFalso::arrancar("unico", Duration::from_millis(5));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "1"]);
    esperar_ingress(nodo.ingress_port);

    let anuncio = serde_json::json!({
        "message_id": "nodo-unico:1",
        "origin": "nodo-unico",
        "hop": 0,
        "payload": {
            "node_id": "nodo-unico",
            "host": "127.0.0.1",
            "ingress_port": rapido.puerto,
            "worker_port": 9100,
            "models": ["ncm-remoto"],
        },
    });
    let acuse = post_json(nodo.ingress_port, "/v1/gossip", &anuncio.to_string());
    assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(parsed["text"], "unico");
    assert!(
        parsed.get("replicated_read").is_none(),
        "sin fan-out no debe anunciarse coste de replicación: {parsed}"
    );
}
