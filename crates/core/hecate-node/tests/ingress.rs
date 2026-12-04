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
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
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
    arrancar_nodo_de("nodo-ingress", "ncm-test", &[])
}

/// Igual que [`arrancar_nodo`] pero añadiendo banderas al final del comando.
fn arrancar_nodo_con(extra: &[&str]) -> Nodo {
    arrancar_nodo_de("nodo-ingress", "ncm-test", extra)
}

/// Arranca un nodo con identificador y modelo elegidos, más banderas extra.
///
/// El identificador importa en los tests de gossip: dos nodos con el mismo `node_id` se
/// descartarían mutuamente los anuncios, y el test pasaría por el motivo equivocado.
fn arrancar_nodo_de(node_id: &str, modelo: &str, extra: &[&str]) -> Nodo {
    let mut args = vec![
        "serve",
        // These tests are of the single-expert path. Asked for no model, a node answers as a
        // tissue unless told otherwise.
        "--tissue",
        "off",
        "--node-id",
        node_id,
        "--layers",
        "0-5",
        "--listen",
        "127.0.0.1:0",
        "--model",
        modelo,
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
    post_json_headers(port, path, body, &[])
}

/// Igual que [`post_json`] añadiendo cabeceras `Nombre: valor`.
fn post_json_headers(port: u16, path: &str, body: &str, headers: &[(&str, &str)]) -> Respuesta {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout de lectura");
    let mut extra = String::new();
    for (name, value) in headers {
        extra.push_str(name);
        extra.push_str(": ");
        extra.push_str(value);
        extra.push_str("\r\n");
    }
    let request = format!(
        "POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nConnection: close\r\n{extra}\r\n{body}",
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

/// `POST` con `Authorization: Bearer <token>`.
fn post_json_con_token(port: u16, path: &str, body: &str, token: &str) -> Respuesta {
    let value = format!("Bearer {token}");
    post_json_headers(port, path, body, &[("Authorization", &value)])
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

    // El puerto del par lo reserva **este** test, no una constante. Un número fijo aquí es un
    // fallo intermitente esperando su turno: ver el comentario de `puerto_que_cierra_sin_hablar`.
    let muerto = puerto_que_cierra_sin_hablar();
    let anuncio = anuncio_json("127.0.0.1", muerto, "ncm-remoto");
    let respuesta = post_json(nodo.ingress_port, "/v1/gossip", &anuncio);
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let acuse: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("el acuse debe ser JSON");
    assert_eq!(acuse["received"], 1);
    assert_eq!(acuse["registered"][0]["node_id"], "nodo-remoto");
    assert_eq!(acuse["registered"][0]["skills"], 1);

    // Después, el router ya lo tiene: la petición sale hacia el par. Falla con 502 porque el par
    // acepta la conexión y la cierra sin hablar HTTP, pero **ya no es 404**: el experto existe
    // para el enrutado, que es exactamente lo que este test demuestra.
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

/// Un puerto donde **alguien escucha y cierra sin escribir un byte**, y que nadie más puede tener.
///
/// # El fallo intermitente que esto cierra
///
/// Estos tests anunciaban el par al puerto **65000** a pelo, dando por hecho que estaba cerrado.
/// Y está dentro del rango efímero de Windows (**49152–65535**), así que cualquier otro test del
/// mismo binario que haga `TcpListener::bind(("127.0.0.1", 0))` —y hay una docena, todos los
/// pares falsos— puede recibir exactamente ese número. Cuando coincidía, el reenvío «a un puerto
/// cerrado» acertaba el par falso de otro test y devolvía **200** con su cuerpo:
///
/// ```text
/// left: 200  right: 502
/// cuerpo: {"backend":"falso",…,"served_by":"par","text":"Hola",…}
/// ```
///
/// El test no fallaba por el código de reenvío: fallaba porque otro test tenía su puerto.
///
/// # Por qué así y no reservando y soltando
///
/// `puerto_sin_nadie()` (más abajo) reserva un puerto y lo suelta, que sirve para «aquí no hay
/// nadie» pero deja la misma ventana: entre el `drop` y el reenvío, otro `bind(0)` puede llevarse
/// el número. Aquí el hilo **retiene el listener** durante toda la vida del test, así que el
/// puerto no se libera y ningún otro test puede recibirlo. Se acepta y se cierra sin escribir: el
/// cliente ve EOF antes de las cabeceras, el reenvío falla siempre y falla rápido, sin esperar el
/// `forward_timeout` de 60 s.
fn puerto_que_cierra_sin_hablar() -> u16 {
    let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind del par mudo");
    let puerto = listener
        .local_addr()
        .expect("dirección del par mudo")
        .port();
    std::thread::spawn(move || {
        for stream in listener.incoming() {
            // Se acepta y se suelta el stream. El `listener` vive en este hilo, así que el puerto
            // sigue ocupado hasta que el proceso de test termina.
            drop(stream);
        }
    });
    puerto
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

// ---------------------------------------------------------- emisión de gossip
/// `GET /health` crudo: devuelve el cuerpo JSON.
fn health(port: u16) -> serde_json::Value {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")
        .expect("escribir");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer");
    let (_, body) = raw.split_once("\r\n\r\n").expect("cabeceras y cuerpo");
    serde_json::from_str(body).expect("el cuerpo de /health debe ser JSON")
}

/// Máximo de tiempo que se espera a que el anuncio llegue solo.
///
/// El emisor de producción usa 5 s por ronda; el test baja el intervalo a [`INTERVALO_TEST_MS`]
/// para que la comprobación no tarde medio minuto. Lo que se verifica es el mecanismo —que un
/// nodo aparezca sin intervención manual—, no la constante de producción.
const INTERVALO_TEST_MS: &str = "200";

#[test]
fn un_nodo_aparece_en_el_registro_del_otro_sin_intervencion_manual() {
    // A no conoce a nadie. B arranca con la semilla de A, así que su primera ronda anuncia a B
    // en A. Después A anuncia a B, y los dos se tienen. Eso es anti-entropy por empuje: nadie
    // escribe a mano el registro de A.
    let nodo_a = arrancar_nodo_de(
        "nodo-a",
        "ncm-a",
        &[
            "--gossip-ingest",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
        ],
    );
    esperar_ingress(nodo_a.ingress_port);

    let semilla = format!("nodo-a=http://127.0.0.1:{}", nodo_a.ingress_port);
    let nodo_b = arrancar_nodo_de(
        "nodo-b",
        "ncm-b",
        &[
            "--gossip-ingest",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
            "--ingress-seed",
            &semilla,
        ],
    );
    esperar_ingress(nodo_b.ingress_port);

    // La dirección que importa es A→conoce→B: A arrancó sin semillas, así que sólo el anuncio de
    // B puede darle ese modelo. Se espera en bucle porque el anuncio viaja en la ronda siguiente.
    esperar_modelo(nodo_a.ingress_port, "ncm-b", "A nunca supo de B");
    // Y el sentido contrario, que demuestra que A también emite: antes de su anuncio, B tenía a
    // A como semilla **sin modelo** y no podía enrutarle nada (`local_models` estaba vacío).
    esperar_modelo(
        nodo_b.ingress_port,
        "ncm-a",
        "B nunca recibió el anuncio de A",
    );
}

/// Espera a que el nodo conozca `modelo` (deje de responder 404) y falla con `motivo` si no.
fn esperar_modelo(port: u16, modelo: &str, motivo: &str) {
    let maximo = Duration::from_secs(15);
    let limite = Instant::now() + maximo;
    let mut ultima = String::new();
    let cuerpo = format!(r#"{{"prompt":"hola","model_id":"{modelo}"}}"#);
    while Instant::now() < limite {
        let respuesta = post_json(port, "/v1/completions", &cuerpo);
        if respuesta.status != 404 {
            return;
        }
        ultima = respuesta.body;
        std::thread::sleep(Duration::from_millis(100));
    }
    panic!("{motivo} en {maximo:?}; última respuesta: {ultima}");
}

#[test]
fn la_ronda_de_gossip_no_hace_nada_sin_pares_conocidos() {
    // Un nodo emisor aislado no puede fallar ni colgarse: no tiene a quién anunciarse. Se
    // comprueba que sigue sirviendo en local, que es lo que debe hacer un nodo solo.
    let nodo = arrancar_nodo_con(&["--gossip-emit", "--gossip-interval-ms", INTERVALO_TEST_MS]);
    esperar_ingress(nodo.ingress_port);
    std::thread::sleep(Duration::from_millis(700));
    let cuerpo = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola mundo"}"#,
    );
    assert_eq!(cuerpo.status, 200, "cuerpo: {}", cuerpo.body);
}

#[test]
fn el_anuncio_de_gossip_exige_el_token_cuando_esta_configurado() {
    // Los dos nodos comparten token: B anuncia a A con la cabecera y entra. Un tercero sin
    // token no entra, y eso se prueba en el mismo test para que la diferencia sea visible.
    let nodo_a = arrancar_nodo_de(
        "nodo-a",
        "ncm-a",
        &[
            "--gossip-ingest",
            "--gossip-token",
            "secreto-compartido",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
        ],
    );
    esperar_ingress(nodo_a.ingress_port);

    // Sin token: 401.
    let sin_token = post_json(
        nodo_a.ingress_port,
        "/v1/gossip",
        &anuncio_json("127.0.0.1", 65000, "ncm-intruso"),
    );
    assert_eq!(sin_token.status, 401, "cuerpo: {}", sin_token.body);

    // Con token correcto: 200.
    let con_token = post_json_con_token(
        nodo_a.ingress_port,
        "/v1/gossip",
        &anuncio_json("127.0.0.1", 65000, "ncm-remoto"),
        "secreto-compartido",
    );
    assert_eq!(con_token.status, 200, "cuerpo: {}", con_token.body);

    // El intruso no dejó rastro; el autenticado sí.
    let health = health(nodo_a.ingress_port);
    assert_eq!(health["alive"], serde_json::Value::Bool(true));
    let cuerpo = post_json(
        nodo_a.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-intruso"}"#,
    );
    assert_eq!(
        cuerpo.status, 404,
        "el anuncio sin token no debe haber creado experto: {}",
        cuerpo.body
    );
}
/// Par falso: servidor HTTP que espera `retraso` y contesta con un texto fijo.
///
/// Se escribe a mano y no se arranca otro `hecate-node` por dos motivos: el motor mock no tiene
/// retardo configurable, y un par escrito aquí **no comparte código** con el cliente ni con el
/// servidor que se están probando, que es lo único que hace fiable la medición.
struct ParFalso {
    puerto: u16,
    /// Conexiones en las que el cliente colgó antes de que el par contestara.
    ///
    /// Es la prueba **desde el otro lado**: no se pregunta al ingress si cree que canceló, se
    /// pregunta al par si dejó de tener a alguien escuchando. Un contador propio del ingress podría
    /// mentir; el `FIN` que llega por el cable, no.
    colgadas: Arc<AtomicUsize>,
}

impl ParFalso {
    /// Arranca un par que responde `texto` tras `retraso`.
    fn arrancar(texto: &str, retraso: Duration) -> Self {
        let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind del par falso");
        let puerto = listener.local_addr().expect("dirección local").port();
        let texto = texto.to_owned();
        let colgadas = Arc::new(AtomicUsize::new(0));
        let contador = Arc::clone(&colgadas);
        std::thread::spawn(move || {
            for stream in listener.incoming() {
                let Ok(mut stream) = stream else { continue };
                let texto = texto.clone();
                let contador = Arc::clone(&contador);
                std::thread::spawn(move || {
                    // Leer la petición evita un RST por cerrar con datos sin consumir.
                    let mut buffer = [0u8; 2048];
                    let _ = stream.read(&mut buffer);
                    // El par devuelve el `model_id` que **recibió**, no el suyo. Es lo que permite
                    // comprobar desde fuera que el ingress reenvió el modelo del experto elegido y
                    // no el que traía el cliente: un fallo aquí sería un 404 en un par real.
                    let peticion = String::from_utf8_lossy(&buffer).into_owned();
                    let modelo_pedido = peticion
                        .split("\"model_id\":\"")
                        .nth(1)
                        .and_then(|resto| resto.split('"').next())
                        .unwrap_or_default()
                        .to_owned();
                    std::thread::sleep(retraso);
                    // Antes de contestar, ¿sigue habiendo alguien al otro lado? Si el cliente cerró,
                    // la lectura devuelve `Ok(0)` (FIN recibido). Si sigue esperando, expira el
                    // timeout y no se cuenta nada.
                    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
                    if matches!(stream.read(&mut buffer), Ok(0)) {
                        contador.fetch_add(1, Ordering::Relaxed);
                    }
                    let body = format!(
                        r#"{{"text":"{texto}","backend":"falso","model_id":"ncm-remoto","peticion_model_id":"{modelo_pedido}","served_by":"{texto}","served_by_local":true,"mode":"Standalone","expert":"x","estimated_latency_ms":0.0,"latency_ms":0.0,"tokens":1,"forwarded":false,"routing_note":"par falso"}}"#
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
        Self { puerto, colgadas }
    }

    /// Conexiones en las que el cliente se fue antes de recibir la respuesta.
    fn colgadas(&self) -> usize {
        self.colgadas.load(Ordering::Relaxed)
    }
}

#[test]
fn la_lectura_replicada_devuelve_la_del_par_rapido() {
    // The slow peer answers after this long. It was 600 ms with a limit of 400 for the
    // answer: on a busy machine the answer of the fast one came in 511 ms and the test
    // failed with nothing wrong (report 23.107). What the test says is that the node does
    // not wait for the slow peer, and that is said exactly: the answer is back before the
    // slow peer could have answered at all. The wait is long so that a busy machine does
    // not reach it; the test does not wait for it.
    let lo_que_tarda_el_lento = Duration::from_secs(3);
    let rapido = ParFalso::arrancar("rapido", Duration::from_millis(10));
    let lento = ParFalso::arrancar("lento", lo_que_tarda_el_lento);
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

    // Si la respuesta llegara cuando el lento contesta, la lectura replicada no estaría
    // funcionando y el test lo diría en vez de pasar por casualidad.
    assert!(
        transcurrido < lo_que_tarda_el_lento,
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

// ------------------------------------------------- cancelación del perdedor
#[test]
fn la_replica_perdedora_se_cancela_y_el_par_lo_ve() {
    // El par lento duerme 800 ms. El rápido contesta en 10 ms. Si el hedged read cancela de
    // verdad, el lento recibe el cierre **antes** de contestar y su lectura devuelve `Ok(0)`.
    //
    // Se comprueba desde los dos lados a propósito:
    //   * el ingress dice cuántas perdedoras cerró (`hedges_cancelled` en /health),
    //   * el par dice si dejó de tener a alguien escuchando (`colgadas`).
    // Un contador del ingress solo podría mentir; el FIN por el cable no.
    let lento = ParFalso::arrancar("lento", Duration::from_millis(800));
    let rapido = ParFalso::arrancar("rapido", Duration::from_millis(10));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "2"]);
    esperar_ingress(nodo.ingress_port);

    for (nombre, puerto) in [("nodo-rapido", rapido.puerto), ("nodo-lento", lento.puerto)] {
        let anuncio = serde_json::json!({
            "message_id": format!("{nombre}:1"),
            "origin": nombre,
            "hop": 0,
            "payload": {
                "node_id": nombre,
                "host": "127.0.0.1",
                "ingress_port": puerto,
                "worker_port": 9100,
                "models": ["ncm-remoto"],
            },
        });
        let acuse = post_json(nodo.ingress_port, "/v1/gossip", &anuncio.to_string());
        assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);
    }

    assert_eq!(
        lento.colgadas(),
        0,
        "ninguna conexión debe haberse cerrado aún"
    );

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(parsed["text"], "rapido");
    assert!(
        parsed["routing_note"]
            .as_str()
            .is_some_and(|nota| nota.contains("perdedoras cerradas")),
        "la nota debe declarar la cancelación: {}",
        parsed["routing_note"]
    );

    let health = health(nodo.ingress_port);
    assert!(
        health["hedges_cancelled"].as_u64().unwrap_or(0) >= 1,
        "el ingress debe haber contado al menos una perdedora: {health}"
    );

    // El par lento necesita despertar (800 ms) para descubrir el cierre. Se le da margen.
    let limite = Instant::now() + Duration::from_secs(5);
    while Instant::now() < limite && lento.colgadas() == 0 {
        std::thread::sleep(Duration::from_millis(50));
    }
    assert_eq!(
        lento.colgadas(),
        1,
        "el par lento debió ver el cierre del cliente antes de contestar"
    );
}

#[test]
fn sin_perdedoras_no_se_anuncia_cancelacion() {
    // Con fan-out 1 no hay carrera: nadie a quien cancelar y la nota no debe hablar de perdedoras.
    let unico = ParFalso::arrancar("solo", Duration::from_millis(5));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "1"]);
    esperar_ingress(nodo.ingress_port);

    let anuncio = serde_json::json!({
        "message_id": "nodo-solo:1",
        "origin": "nodo-solo",
        "hop": 0,
        "payload": {
            "node_id": "nodo-solo",
            "host": "127.0.0.1",
            "ingress_port": unico.puerto,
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
    assert!(
        !parsed["routing_note"]
            .as_str()
            .unwrap_or_default()
            .contains("perdedoras"),
        "sin carrera no hay perdedoras: {}",
        parsed["routing_note"]
    );
    assert_eq!(
        health(nodo.ingress_port)["hedges_cancelled"].as_u64(),
        Some(0)
    );
    assert_eq!(unico.colgadas(), 0);
}

// ------------------------------------------------------- difusión por reenvío
#[test]
fn un_anuncio_llega_a_un_nodo_que_no_lo_conocia_directamente() {
    // La topología importa: es una cadena, no un grafo completo.
    //
    //   A ──── B ──── C
    //
    // A sólo conoce a B (semilla). C sólo conoce a B (semilla). B conoce a los dos.
    // El modelo de C **no puede** llegar a A por empuje directo: A nunca habló con C ni C con A.
    // Sólo llega si B reenvía el anuncio de C. Eso es exactamente lo que este test mide, y es lo
    // que hace legítimo bajar el fanout a 3.
    let nodo_b = arrancar_nodo_de(
        "nodo-b",
        "ncm-b",
        &[
            "--gossip-ingest",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
        ],
    );
    esperar_ingress(nodo_b.ingress_port);

    let semilla_b = format!("nodo-b=http://127.0.0.1:{}", nodo_b.ingress_port);
    let comun: Vec<&str> = vec![
        "--gossip-ingest",
        "--gossip-emit",
        "--gossip-interval-ms",
        INTERVALO_TEST_MS,
        "--ingress-seed",
        &semilla_b,
    ];
    let nodo_a = arrancar_nodo_de("nodo-a", "ncm-a", &comun);
    esperar_ingress(nodo_a.ingress_port);
    let nodo_c = arrancar_nodo_de("nodo-c", "ncm-c", &comun);
    esperar_ingress(nodo_c.ingress_port);

    // A no conoce a C, y nadie le ha hablado de él: sin reenvío esto se queda en 404 para siempre.
    esperar_modelo(
        nodo_a.ingress_port,
        "ncm-c",
        "el anuncio de C no atravesó B: no hay reenvío",
    );
    // Y en el otro sentido, para que quede claro que no es un caso aislado de una dirección.
    esperar_modelo(
        nodo_c.ingress_port,
        "ncm-a",
        "el anuncio de A no atravesó B en sentido contrario",
    );
}

#[test]
fn el_tope_de_saltos_se_respeta_y_el_anuncio_no_circula_para_siempre() {
    // Tres nodos que se conocen todos entre sí (grafo completo): cualquier reenvío sin límite
    // sería un bucle infinito. El nodo sigue respondiendo después de varias rondas, que es la
    // prueba observable de que el reenvío termina.
    let nodo_a = arrancar_nodo_de(
        "nodo-a",
        "ncm-a",
        &[
            "--gossip-ingest",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
        ],
    );
    esperar_ingress(nodo_a.ingress_port);
    let semilla_a = format!("nodo-a=http://127.0.0.1:{}", nodo_a.ingress_port);
    let nodo_b = arrancar_nodo_de(
        "nodo-b",
        "ncm-b",
        &[
            "--gossip-ingest",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
            "--ingress-seed",
            &semilla_a,
        ],
    );
    esperar_ingress(nodo_b.ingress_port);
    let semilla_b = format!("nodo-b=http://127.0.0.1:{}", nodo_b.ingress_port);
    let nodo_c = arrancar_nodo_de(
        "nodo-c",
        "ncm-c",
        &[
            "--gossip-ingest",
            "--gossip-emit",
            "--gossip-interval-ms",
            INTERVALO_TEST_MS,
            "--ingress-seed",
            &semilla_a,
            "--ingress-seed",
            &semilla_b,
        ],
    );
    esperar_ingress(nodo_c.ingress_port);

    // Seis rondas con 200 ms de periodo: si el reenvío no terminara, la ronda siguiente al tope
    // seguiría generando tráfico y el nodo no llegaría a contestar.
    std::thread::sleep(Duration::from_millis(1_500));
    for nodo in [&nodo_a, &nodo_b, &nodo_c] {
        let health = health(nodo.ingress_port);
        assert_eq!(health["alive"], serde_json::Value::Bool(true));
    }
}

// --------------------------------------------- cancelación remota (ida y vuelta)
/// Par falso que registra las cancelaciones que recibe.
struct ParCancelable {
    puerto: u16,
    cancelaciones: Arc<std::sync::Mutex<Vec<String>>>,
}

impl ParCancelable {
    /// Arranca un par que tarda `retraso` en contestar y acepta `POST /v1/cancel`.
    fn arrancar(nombre: &'static str, retraso: Duration) -> Self {
        let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind del par falso");
        let puerto = listener.local_addr().expect("dirección local").port();
        let cancelaciones = Arc::new(std::sync::Mutex::new(Vec::new()));
        let registro = Arc::clone(&cancelaciones);
        std::thread::spawn(move || {
            for stream in listener.incoming() {
                let Ok(mut stream) = stream else { continue };
                let registro = Arc::clone(&registro);
                std::thread::spawn(move || {
                    let mut buffer = [0u8; 4096];
                    let Ok(leidos) = stream.read(&mut buffer) else {
                        return;
                    };
                    let peticion = String::from_utf8_lossy(&buffer[..leidos]).to_string();
                    if peticion.contains("/v1/cancel") {
                        if let Some(inicio) = peticion.find("{\"request_id\":") {
                            let resto = &peticion[inicio..];
                            if let Some(id) = resto
                                .split("\":\"")
                                .nth(1)
                                .and_then(|t| t.split('"').next())
                            {
                                registro.lock().expect("candado").push(id.to_owned());
                            }
                        }
                        let cuerpo = "{\"cancelled\":true}";
                        let respuesta = format!(
                            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
                            cuerpo.len()
                        );
                        let _ = stream.write_all(respuesta.as_bytes());
                        return;
                    }
                    std::thread::sleep(retraso);
                    let cuerpo = format!(
                        r#"{{"text":"{nombre}","backend":"falso","model_id":"ncm-remoto","served_by":"{nombre}","served_by_local":true,"mode":"Standalone","expert":"x","estimated_latency_ms":0.0,"latency_ms":0.0,"tokens":1,"forwarded":false,"routing_note":"par falso"}}"#
                    );
                    let respuesta = format!(
                        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
                        cuerpo.len()
                    );
                    let _ = stream.write_all(respuesta.as_bytes());
                });
            }
        });
        Self {
            puerto,
            cancelaciones,
        }
    }

    /// Identificadores de cancelación recibidos hasta ahora.
    fn recibidas(&self) -> Vec<String> {
        self.cancelaciones.lock().expect("candado").clone()
    }
}

#[test]
fn el_perdedor_recibe_una_cancelacion_con_su_request_id() {
    // La prueba de ida y vuelta completa: el ingress no se limita a cerrar el socket del perdedor,
    // le **dice** qué petición cancelar y con qué identificador.
    let rapido = ParCancelable::arrancar("rapido", Duration::from_millis(10));
    let lento = ParCancelable::arrancar("lento", Duration::from_millis(900));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "2"]);
    esperar_ingress(nodo.ingress_port);

    for (nombre, puerto) in [("nodo-rapido", rapido.puerto), ("nodo-lento", lento.puerto)] {
        let anuncio = serde_json::json!({
            "message_id": format!("{nombre}:1"),
            "origin": nombre,
            "hop": 0,
            "payload": {
                "node_id": nombre,
                "host": "127.0.0.1",
                "ingress_port": puerto,
                "worker_port": 9100,
                "models": ["ncm-remoto"],
            },
        });
        let acuse = post_json(nodo.ingress_port, "/v1/gossip", &anuncio.to_string());
        assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);
    }

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(parsed["text"], "rapido");
    assert!(
        parsed["routing_note"]
            .as_str()
            .is_some_and(|nota| nota.contains("cancelaciones remotas")),
        "la nota debe declarar las cancelaciones enviadas: {}",
        parsed["routing_note"]
    );

    // El envío va en una tarea desprendida para no meter latencia en el camino crítico, así que se
    // espera a que llegue en lugar de asumir que ya está.
    let limite = Instant::now() + Duration::from_secs(5);
    while Instant::now() < limite && lento.recibidas().is_empty() {
        std::thread::sleep(Duration::from_millis(25));
    }
    let recibidas = lento.recibidas();
    assert_eq!(
        recibidas.len(),
        1,
        "el par lento debía recibir una cancelación, recibió {recibidas:?}"
    );
    assert!(
        recibidas[0].starts_with("hedge-"),
        "el identificador debe ser el de la lectura replicada: {recibidas:?}"
    );
    assert!(
        rapido.recibidas().is_empty(),
        "al ganador no se le cancela: {:?}",
        rapido.recibidas()
    );

    let health = health(nodo.ingress_port);
    // El contador se incrementa cuando el par **responde** a la cancelación, que es después de
    // registrarla. Se espera en lugar de leerlo de inmediato para no depender del orden exacto de dos
    // eventos separados por la red.
    let limite = Instant::now() + Duration::from_secs(5);
    let mut enviadas = health["remote_cancels_sent"].as_u64().unwrap_or(0);
    while Instant::now() < limite && enviadas < 1 {
        std::thread::sleep(Duration::from_millis(25));
        enviadas = health_nuevo(nodo.ingress_port)["remote_cancels_sent"]
            .as_u64()
            .unwrap_or(0);
    }
    assert!(
        enviadas >= 1,
        "el ingress debe contar la cancelación enviada, contó {enviadas}"
    );
}

/// Relee `/health` (atajo para los bucles de espera).
fn health_nuevo(port: u16) -> serde_json::Value {
    health(port)
}

// ------------------------------------------------- gossip firmado (ed25519)
/// Escribe una semilla de firma en un fichero temporal y devuelve su ruta.
///
/// Se usa un fichero y no la variable de entorno porque `std::env::set_var` es global al proceso y
/// los tests corren en paralelo: dos tests pisándose la semilla harían fallar a uno por el otro.
fn escribir_semilla(marca: char) -> std::path::PathBuf {
    let ruta = std::env::temp_dir().join(format!("hecate-semilla-{marca}.txt"));
    std::fs::write(&ruta, marca.to_string().repeat(64)).expect("escribir semilla");
    ruta
}

/// Cuerpo de `POST /v1/gossip` con el anuncio firmado (o manipulado) por el firmante dado.
fn anuncio_firmado(firmante: Option<&mesh_discovery::NodeSigner>, manipular: bool) -> String {
    use mesh_discovery::{GossipMessage, GossipPayload};

    let mut payload = GossipPayload::announce(
        "nodo-remoto",
        "127.0.0.1",
        65000,
        9100,
        vec!["ncm-remoto".to_owned()],
    );
    if let Some(firmante) = firmante {
        firmante.sign(&mut payload);
    }
    if manipular {
        // Cambiar el puerto después de firmar es lo que haría un atacante que quiere que el
        // tráfico de este nodo acabe en su máquina.
        payload.ingress_port = 65001;
    }
    serde_json::to_string(&GossipMessage::new("nodo-remoto", 1, payload)).expect("serializar")
}

#[test]
fn con_firma_exigida_un_anuncio_sin_firma_es_401() {
    let ruta = escribir_semilla('a');
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--require-signed-gossip",
        "--gossip-seed-file",
        ruta.to_str().expect("ruta utf-8"),
    ]);
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_firmado(None, false),
    );
    assert_eq!(respuesta.status, 401, "cuerpo: {}", respuesta.body);
    assert!(
        respuesta.body.contains("no está firmado"),
        "el motivo tiene que decir que falta la firma: {}",
        respuesta.body
    );

    // Y el anuncio no entró: el nodo no conoce el modelo remoto.
    let consulta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(consulta.status, 404, "cuerpo: {}", consulta.body);
}

#[test]
fn con_firma_exigida_un_anuncio_firmado_entra_en_el_registro() {
    let ruta = escribir_semilla('b');
    let semilla = std::fs::read_to_string(&ruta).expect("leer semilla");
    let firmante = mesh_discovery::NodeSigner::from_seed_hex(semilla.trim()).expect("semilla");
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--require-signed-gossip",
        "--gossip-seed-file",
        ruta.to_str().expect("ruta utf-8"),
    ]);
    esperar_ingress(nodo.ingress_port);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_firmado(Some(&firmante), false),
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let acuse: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("el acuse debe ser JSON");
    assert_eq!(acuse["registered"][0]["node_id"], "nodo-remoto");

    // La clave quedó fijada en el primer contacto (TOFU).
    let salud = health_nuevo(nodo.ingress_port);
    assert_eq!(salud["gossip_require_signed"], true);
    assert_eq!(salud["gossip_pinned_nodes"], 1);
}

#[test]
fn una_firma_valida_sobre_un_anuncio_manipulado_es_401() {
    let ruta = escribir_semilla('c');
    let semilla = std::fs::read_to_string(&ruta).expect("leer semilla");
    let firmante = mesh_discovery::NodeSigner::from_seed_hex(semilla.trim()).expect("semilla");
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--require-signed-gossip",
        "--gossip-seed-file",
        ruta.to_str().expect("ruta utf-8"),
    ]);
    esperar_ingress(nodo.ingress_port);

    // Firmado antes de cambiar el puerto: la firma existe pero ya no cubre el anuncio.
    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_firmado(Some(&firmante), true),
    );
    assert_eq!(respuesta.status, 401, "cuerpo: {}", respuesta.body);
    assert!(
        respuesta.body.contains("firma inválida"),
        "el motivo tiene que hablar de la firma: {}",
        respuesta.body
    );
}

#[test]
fn con_firma_exigida_un_anuncio_sin_semilla_no_arranca() {
    // Sin semilla el nodo no puede firmar lo suyo, así que exigir firma dejaría al nodo fuera de
    // su propio enjambre en la primera ronda. Se prefiere un error de arranque a un nodo mudo.
    let salida = std::process::Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-sin-semilla",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--ingress",
            "127.0.0.1:0",
            "--mock-backend",
            "--no-guard",
            "--no-discovery",
            "--gossip-ingest",
            "--require-signed-gossip",
        ])
        .env_remove(mesh_discovery::SEED_ENV)
        .output()
        .expect("arrancar hecate-node");
    assert!(
        !salida.status.success(),
        "un nodo que exige firmas y no puede firmar no debe arrancar"
    );
    let error = String::from_utf8_lossy(&salida.stderr);
    assert!(
        error.contains("require-signed-gossip"),
        "el error tiene que nombrar la bandera: {error}"
    );
}

#[test]
fn un_nodo_que_cambia_de_clave_para_el_mismo_nombre_es_401() {
    let ruta = escribir_semilla('d');
    let semilla = std::fs::read_to_string(&ruta).expect("leer semilla");
    let legitimo = mesh_discovery::NodeSigner::from_seed_hex(semilla.trim()).expect("semilla");
    // El impostor firma con su propia clave un anuncio que dice ser el mismo nodo.
    let impostor = mesh_discovery::NodeSigner::from_seed_hex(&"e".repeat(64)).expect("semilla");
    assert_ne!(legitimo.public_key_hex(), impostor.public_key_hex());

    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--require-signed-gossip",
        "--gossip-seed-file",
        ruta.to_str().expect("ruta utf-8"),
    ]);
    esperar_ingress(nodo.ingress_port);

    let primero = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_firmado(Some(&legitimo), false),
    );
    assert_eq!(primero.status, 200, "cuerpo: {}", primero.body);

    // Aquí está la diferencia con «sólo firmar»: la firma del impostor es válida cripto-
    // gráficamente, y aun así se rechaza porque el nombre ya está fijado a otra clave.
    let segundo = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_firmado(Some(&impostor), false),
    );
    assert_eq!(
        segundo.status, 401,
        "una firma correcta de otra clave es suplantación: {}",
        segundo.body
    );
    assert!(
        segundo.body.contains("secuestro de identidad"),
        "cuerpo: {}",
        segundo.body
    );
    // Y la clave fijada no cambió.
    assert_eq!(health_nuevo(nodo.ingress_port)["gossip_pinned_nodes"], 1);
}

#[test]
fn sin_firma_exigida_un_anuncio_sin_firma_sigue_entrando() {
    // Compatibilidad: una flota anterior a la 1.5.0 no firma y no debe romperse al actualizar
    // el binario sin encender la bandera.
    let nodo = arrancar_nodo_con(&["--gossip-ingest"]);
    esperar_ingress(nodo.ingress_port);
    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/gossip",
        &anuncio_firmado(None, false),
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    assert_eq!(health_nuevo(nodo.ingress_port)["gossip_pinned_nodes"], 0);
}

// ------------------------------------------------ rezagados (stragglers) en el enjambre
/// Par falso mínimo: responde `texto` tras `retraso`, sin sondear el cierre del cliente.
///
/// `ParFalso` dedica **200 ms** a comprobar si el cliente colgó antes de contestar, que es
/// exactamente lo que necesitan los tests de cancelación. Para medir latencia ese coste fijo del
/// propio instrumento se comería el resultado: el primer intento de estos tests dio 214 ms con
/// nodos de 10 y 20 ms, y los 200 ms eran del andamio. Un test de latencia tiene que medir el
/// sistema, no la sonda del test.
struct ParSimple {
    puerto: u16,
}

impl ParSimple {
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
                    let _ = stream.write_all(response.as_bytes());
                    let _ = stream.flush();
                });
            }
        });
        Self { puerto }
    }
}

/// Anuncia un par con el modelo remoto que usan estos tests.
fn anunciar_par(puerto_ingress: u16, nombre: &str, puerto_par: u16) {
    let anuncio = serde_json::json!({
        "message_id": format!("{nombre}:1"),
        "origin": nombre,
        "hop": 0,
        "payload": {
            "node_id": nombre,
            "host": "127.0.0.1",
            "ingress_port": puerto_par,
            "worker_port": 9100,
            "models": ["ncm-remoto"],
        },
    });
    let acuse = post_json(puerto_ingress, "/v1/gossip", &anuncio.to_string());
    assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);
}

#[test]
fn un_rezagado_de_dos_segundos_no_frena_al_enjambre() {
    // Lo que el usuario quiere validar: «cuantas más máquinas, mejor, pero sin que las lentas
    // frenen a las rápidas».
    //
    // # Quién aparta al lento aquí, y quién no
    //
    // Lo aparta la **lectura replicada**: se piden las tres a la vez y gana la primera que contesta,
    // que es una decisión tomada en tiempo de ejecución con la latencia observada.
    //
    // **No** lo aparta `halda::split_stragglers`, que es un filtro de **planificación** sobre la
    // latencia *declarada* en el `NodeProfile`, y que este camino no consulta: el ingress no
    // reparte capas, sólo reenvía. Los dos mecanismos existen, son complementarios y viven en
    // capas distintas; atribuirle este resultado a `halda` sería describir mal el sistema.
    let rapido_a = ParSimple::arrancar("rapido-a", Duration::from_millis(10));
    let rapido_b = ParSimple::arrancar("rapido-b", Duration::from_millis(20));
    let rezagado = ParSimple::arrancar("lento-c", Duration::from_millis(2000));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "3"]);
    esperar_ingress(nodo.ingress_port);

    anunciar_par(nodo.ingress_port, "nodo-a", rapido_a.puerto);
    anunciar_par(nodo.ingress_port, "nodo-b", rapido_b.puerto);
    anunciar_par(nodo.ingress_port, "nodo-c", rezagado.puerto);

    // Petición de calentamiento, no medida: la primera conexión a cada par paga poolling y
    // resolución, y contarla como latencia del sistema sería medir el arranque.
    let calentar = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(calentar.status, 200, "cuerpo: {}", calentar.body);

    let inicio = Instant::now();
    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    let transcurrido = inicio.elapsed();

    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    let quien = parsed["text"].as_str().unwrap_or_default();
    assert!(
        quien == "rapido-a" || quien == "rapido-b",
        "contestó «{quien}»; con un rezagado de 2 s tenía que contestar uno de los rápidos"
    );
    // El listón no es un número fijo de milisegundos: es una fracción del rezagado. Si el diseño
    // pidiera en secuencia, el resultado no podría bajar de 2 s; pedir < 100 ms además de eso
    // convertía el test en una prueba de la carga de la máquina, y fallaba bajo el hook pre-push
    // (que corre la suite entera en paralelo) sin que el rezagado se hubiera colado en nada. Un
    // cuarto del rezagado sigue delatando el diseño secuencial por 4× y no depende del reloj.
    let liston = Duration::from_millis(2000) / 4;
    assert!(
        transcurrido < liston,
        "la respuesta tardó {transcurrido:?}: el rezagado se coló en el camino crítico"
    );
    // Y la nota tiene que declarar que se preguntó a las tres, no a una.
    assert!(
        parsed["routing_note"]
            .as_str()
            .is_some_and(|nota| nota.contains("3 réplicas")),
        "la nota debe declarar las tres réplicas: {}",
        parsed["routing_note"]
    );
}

#[test]
fn con_la_replica_rapida_caida_contesta_la_siguiente_y_no_el_rezagado() {
    // El caso que el test anterior no puede distinguir: si la primera réplica desaparece, ¿se
    // recurre a la segunda o se espera al lento? Con `race_first` sobre las tres, debe contestar la
    // segunda en decenas de milisegundos, no el rezagado en dos segundos.
    let rapido = ParSimple::arrancar("rapido-b", Duration::from_millis(20));
    let rezagado = ParSimple::arrancar("lento-c", Duration::from_millis(2000));
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "3"]);
    esperar_ingress(nodo.ingress_port);

    // El nodo A se anuncia apuntando a un puerto cerrado: figura en el registro y falla al pedirle.
    let puerto_muerto = {
        let sonda = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind de sonda");
        let puerto = sonda.local_addr().expect("dirección").port();
        drop(sonda);
        puerto
    };
    anunciar_par(nodo.ingress_port, "nodo-a", puerto_muerto);
    anunciar_par(nodo.ingress_port, "nodo-b", rapido.puerto);
    anunciar_par(nodo.ingress_port, "nodo-c", rezagado.puerto);

    let inicio = Instant::now();
    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-remoto"}"#,
    );
    let transcurrido = inicio.elapsed();

    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(parsed["text"], "rapido-b");
    assert!(
        transcurrido < Duration::from_millis(300),
        "la caída de la primera réplica costó {transcurrido:?}: se esperó al rezagado en vez de \
         pasar a la segunda"
    );
}

// ------------------------------------------------------- tapping de IAs heterogéneas

/// Anuncia un par que sirve `modelo` en `puerto`.
fn anunciar_modelo(port: u16, par: &str, modelo: &str, puerto_par: u16) {
    let anuncio = serde_json::json!({
        "message_id": format!("{par}:1"),
        "origin": par,
        "hop": 0,
        "payload": {
            "node_id": par,
            "host": "127.0.0.1",
            "ingress_port": puerto_par,
            "worker_port": 9100,
            "models": [modelo],
        },
    });
    let acuse = post_json(port, "/v1/gossip", &anuncio.to_string());
    assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);
}

/// Arranca el ingress con tres backends: el local y dos pares, cada uno con su especialidad.
///
/// El modelo local declara `chat` a propósito. Sin declarar nada sería «de propósito general» y
/// ganaría cualquier consulta por ser el más cercano, con lo que el test no probaría el reparto:
/// probaría que el local siempre gana.
fn nodo_con_tres_especialidades() -> (Nodo, ParFalso, ParFalso) {
    let ncm = ParFalso::arrancar("ncm", Duration::from_millis(5));
    let llama = ParFalso::arrancar("llama", Duration::from_millis(5));
    let nodo = arrancar_nodo_de(
        "nodo-ingress",
        "general",
        &[
            "--gossip-ingest",
            "--replicated-read-fanout",
            "1",
            "--skill",
            "general=chat",
            "--skill",
            "ncm=code",
            "--skill",
            "llama=math",
        ],
    );
    esperar_ingress(nodo.ingress_port);
    anunciar_modelo(nodo.ingress_port, "par-ncm", "ncm", ncm.puerto);
    anunciar_modelo(nodo.ingress_port, "par-llama", "llama", llama.puerto);
    (nodo, ncm, llama)
}

#[test]
fn el_ingress_hace_tapping_en_la_ia_que_declara_la_especialidad() {
    // El escenario del «megamodelo»: dos IAs distintas detrás de un solo ingress, sin que el
    // cliente sepa cuál sirve qué. El prompt no nombra modelo; la especialidad decide.
    let (nodo, _ncm, _llama) = nodo_con_tres_especialidades();

    let codigo = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"corrige este bug de javascript"}"#,
    );
    assert_eq!(codigo.status, 200, "cuerpo: {}", codigo.body);
    let codigo: serde_json::Value =
        serde_json::from_str(&codigo.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        codigo["text"], "ncm",
        "un prompt de código debe ir al backend que declara `code`: {codigo}"
    );
    assert_eq!(codigo["forwarded"], serde_json::Value::Bool(true));
    assert_eq!(
        codigo["peticion_model_id"], "ncm",
        "el par recibió el modelo del experto elegido, no el del cliente: {codigo}"
    );
    assert!(
        codigo["routing_note"]
            .as_str()
            .is_some_and(|nota| nota.contains("code")),
        "la nota tiene que declarar la skill clasificada: {codigo}"
    );

    let matematicas = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"calcula el porcentaje de 42 sobre 300"}"#,
    );
    assert_eq!(matematicas.status, 200, "cuerpo: {}", matematicas.body);
    let matematicas: serde_json::Value =
        serde_json::from_str(&matematicas.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        matematicas["text"], "llama",
        "un prompt de matemáticas debe ir al otro backend, no al de código: {matematicas}"
    );
    assert_eq!(
        matematicas["peticion_model_id"], "llama",
        "el segundo par recibió su propio modelo: {matematicas}"
    );

    // Y el control: sin especialidad clasificada manda el modelo local, como siempre. Sin esta
    // comprobación, un ingress que mandara **todo** al par también pasaría las dos de arriba.
    let charla = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola, ¿qué tal?"}"#,
    );
    assert_eq!(charla.status, 200, "cuerpo: {}", charla.body);
    let charla: serde_json::Value =
        serde_json::from_str(&charla.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        charla["served_by_local"],
        serde_json::Value::Bool(true),
        "sin skill clasificada se sirve en local: {charla}"
    );
    assert_eq!(charla["model_id"], "general");
}

#[test]
fn con_modelo_explicito_la_skill_sigue_filtrando_y_no_redirige() {
    // La otra mitad del contrato: si el cliente **nombra** el modelo, la skill no lo cambia por
    // otro. Pedir matemáticas a `ncm` —que declara `code`— tiene que ser un 404 explícito y no una
    // respuesta silenciosa del backend equivocado.
    let (nodo, _ncm, _llama) = nodo_con_tres_especialidades();

    let coincide = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"corrige este bug","model_id":"ncm"}"#,
    );
    assert_eq!(coincide.status, 200, "cuerpo: {}", coincide.body);
    let coincide: serde_json::Value =
        serde_json::from_str(&coincide.body).expect("la respuesta debe ser JSON");
    assert_eq!(coincide["text"], "ncm");

    let no_coincide = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"calcula la integral","model_id":"ncm"}"#,
    );
    assert_eq!(
        no_coincide.status, 404,
        "pedir matemáticas a un experto que declara `code` debe ser 404, no una respuesta \
         inventada; cuerpo: {}",
        no_coincide.body
    );
}

// ------------------------------------------ descubrimiento en caliente (v2.0.0)

/// `GET /health` del ingress, ya interpretado.
fn salud(port: u16) -> serde_json::Value {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n")
        .expect("escribir");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer");
    let cuerpo = raw.split_once("\r\n\r\n").expect("cabeceras").1;
    serde_json::from_str(cuerpo).expect("el health debe ser JSON")
}

#[test]
fn el_reclutamiento_skill_moe_pide_a_dos_especialistas_a_la_vez() {
    // Tres nodos, tres especialidades. El ingress no sirve `math` (declara `chat` para su propio
    // modelo), así que una consulta de derivadas no puede quedarse en local: tiene que repartirse
    // entre los dos remotos que la cubren —el de matemáticas porque la declara, el general porque
    // no declara ninguna y por tanto vale para todo— y quedarse con la primera respuesta.
    let matematicas = arrancar_nodo_de(
        "matematicas",
        "ncm-math",
        &["--gossip-ingest", "--skill", "ncm-math=math"],
    );
    esperar_ingress(matematicas.ingress_port);
    let general = arrancar_nodo_de("general", "ncm-general", &["--gossip-ingest"]);
    esperar_ingress(general.ingress_port);

    let semilla_matematicas = format!(
        "matematicas=http://127.0.0.1:{},ncm-math",
        matematicas.ingress_port
    );
    let semilla_general = format!(
        "general=http://127.0.0.1:{},ncm-general",
        general.ingress_port
    );
    let ingress = arrancar_nodo_de(
        "ingress",
        "general-a",
        &[
            "--gossip-ingest",
            "--ingress-seed",
            &semilla_matematicas,
            "--ingress-seed",
            &semilla_general,
            // El vocabulario del operador: su propio modelo es de chat y el `ncm-math` remoto es
            // de matemáticas. Sin la segunda declaración, el router no sabría que el par de
            // matemáticas lo es, y el reclutamiento no tendría dos sitios a los que ir.
            "--skill",
            "general-a=chat",
            "--skill",
            "ncm-math=math",
            "--skill-top-k",
            "2",
            "--replicated-read-fanout",
            "1",
            "--discovery-wait-ms",
            "0",
        ],
    );
    esperar_ingress(ingress.ingress_port);

    let respuesta = post_json(
        ingress.ingress_port,
        "/v1/completions",
        r#"{"prompt":"calcula la derivada de x^2"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        parsed["skill_moe"].as_u64(),
        Some(2),
        "la respuesta tiene que declarar que se reclutaron dos especialistas: {parsed}"
    );
    let modelos: Vec<String> = parsed["skill_moe_models"]
        .as_array()
        .expect("la lista de modelos reclutados")
        .iter()
        .map(|value| value.as_str().unwrap_or_default().to_owned())
        .collect();
    assert_eq!(
        modelos.len(),
        2,
        "se reclutaron dos modelos distintos: {modelos:?}"
    );
    assert!(
        modelos.contains(&"ncm-math".to_owned()) && modelos.contains(&"ncm-general".to_owned()),
        "la carrera tiene que incluir al especialista y al general: {modelos:?}"
    );
    assert_eq!(
        parsed["forwarded"],
        serde_json::Value::Bool(true),
        "se resolvió reenviando: {parsed}"
    );
    // Dos modelos distintos, no dos réplicas del mismo: ésa es la diferencia con `replicated_read`.
    assert!(
        modelos[0] != modelos[1],
        "reclutar dos réplicas del mismo modelo no es Skill-MoE: {modelos:?}"
    );
    assert!(
        parsed.get("replicated_read").is_none(),
        "no es una lectura replicada y no debe declararse como tal: {parsed}"
    );
}

#[test]
fn sin_skill_top_k_la_consulta_va_a_un_solo_especialista() {
    // Control del test anterior: misma topología, `--skill-top-k 1` (el valor por omisión), y la
    // respuesta **no** declara reclutamiento. Sin este control, un `skill_moe: 2` que apareciera
    // por otra vía pasaría desapercibido.
    let matematicas = arrancar_nodo_de(
        "matematicas",
        "ncm-math",
        &["--gossip-ingest", "--skill", "ncm-math=math"],
    );
    esperar_ingress(matematicas.ingress_port);
    let general = arrancar_nodo_de("general", "ncm-general", &["--gossip-ingest"]);
    esperar_ingress(general.ingress_port);
    let semilla_matematicas = format!(
        "matematicas=http://127.0.0.1:{},ncm-math",
        matematicas.ingress_port
    );
    let semilla_general = format!(
        "general=http://127.0.0.1:{},ncm-general",
        general.ingress_port
    );
    let ingress = arrancar_nodo_de(
        "ingress",
        "general-a",
        &[
            "--gossip-ingest",
            "--ingress-seed",
            &semilla_matematicas,
            "--ingress-seed",
            &semilla_general,
            "--skill",
            "general-a=chat",
            "--skill",
            "ncm-math=math",
            "--skill-top-k",
            "1",
            "--replicated-read-fanout",
            "1",
            "--discovery-wait-ms",
            "0",
        ],
    );
    esperar_ingress(ingress.ingress_port);

    let respuesta = post_json(
        ingress.ingress_port,
        "/v1/completions",
        r#"{"prompt":"calcula la derivada de x^2"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert!(
        parsed.get("skill_moe").is_none(),
        "sin reclutamiento no se declara `skill_moe`: {parsed}"
    );
    // Y el elegido es el especialista, no el general: la skill sigue seleccionando.
    assert_eq!(
        parsed["model_id"], "ncm-math",
        "el especialista tiene que ganar al general cuando no hay carrera: {parsed}"
    );
}

#[test]
fn la_consulta_activa_encuentra_al_experto_que_nunca_se_anuncio() {
    // El escenario que la `v2.1.0` no podía resolver. La topología es la que hace falta para que
    // el test signifique algo:
    //
    //   ingress ──conoce──▶ relevo ──conoce──▶ experto (declara `math`)
    //
    // El **experto no emite gossip** (`--gossip-emit` apagado), así que su anuncio no viaja solo y
    // la espera pasiva no lo encontraría ni en treinta segundos. El ingress tampoco lo conoce. Lo
    // único que puede salvarlo es **preguntar**: el ingress consulta al relevo, el relevo no cubre
    // `math` y reenvía la consulta al experto, que contesta con su anuncio.
    //
    // Si el mecanismo no existiera, el resultado sería `404` con una espera completa de ventana.
    let experto = arrancar_nodo_de(
        "experto",
        "llama",
        &[
            "--gossip-ingest",
            "--skill",
            "llama=math",
            "--replicated-read-fanout",
            "1",
        ],
    );
    esperar_ingress(experto.ingress_port);

    let semilla_experto = format!("experto=http://127.0.0.1:{}", experto.ingress_port);
    let relevo = arrancar_nodo_de(
        "relevo",
        "modelo-relevo",
        &[
            "--gossip-ingest",
            "--ingress-seed",
            &semilla_experto,
            "--peer-query-fanout",
            "3",
            "--replicated-read-fanout",
            "1",
        ],
    );
    esperar_ingress(relevo.ingress_port);

    // The relay is declared a chat cell. Since a seed is asked who it is, the ingress learns the
    // model the relay serves; without this the relay would be a general cell and would take the
    // math request itself, and the scenario —nobody in sight serves it— would not exist.
    let semilla_relevo = format!("relevo=http://127.0.0.1:{},skill:chat", relevo.ingress_port);
    let ingress = arrancar_nodo_de(
        "ingress",
        "general",
        &[
            "--gossip-ingest",
            "--ingress-seed",
            &semilla_relevo,
            // Ventana holgada para que un fallo del mecanismo se vea como `404` y no como una
            // carrera del propio test.
            "--discovery-wait-ms",
            "2000",
            "--skill",
            "general=chat",
            "--replicated-read-fanout",
            "1",
        ],
    );
    esperar_ingress(ingress.ingress_port);

    // Control previo: el ingress no ha preguntado nada todavía y no sabe del experto por otra vía
    // (el experto no anuncia, y el ingress sólo tiene la semilla del relevo, que no sirve `llama`).
    //
    // No se comprueba con una petición de prueba: **esa petición también dispararía la consulta** y
    // el contador ya no serviría para atribuir el rescate a la petición que se mide. Es la clase de
    // instrumento que se contamina a sí mismo.
    let health_antes = salud(ingress.ingress_port);
    assert_eq!(
        health_antes["peer_queries_sent"].as_u64(),
        Some(0),
        "el ingress no puede haber preguntado antes de la petición: {health_antes}"
    );

    let inicio = Instant::now();
    let respuesta = post_json(
        ingress.ingress_port,
        "/v1/completions",
        r#"{"prompt":"calcula la derivada de x^2"}"#,
    );
    let transcurrido = inicio.elapsed();

    assert_eq!(
        respuesta.status, 200,
        "la consulta activa tenía que encontrar al experto dos saltos más allá; cuerpo: {}",
        respuesta.body
    );
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        parsed["forwarded"],
        serde_json::Value::Bool(true),
        "se resolvió reenviando al experto: {parsed}"
    );

    // Lo que distingue este test de una espera afortunada: la consulta se emitió y se contestó.
    // Sin estos dos contadores, un anuncio que llegara «de casualidad» daría el mismo verde.
    let health = salud(ingress.ingress_port);
    assert!(
        health["peer_queries_sent"].as_u64().unwrap_or(0) >= 1,
        "el ingress tiene que haber preguntado: {health}"
    );
    assert!(
        health["peer_queries_answered"].as_u64().unwrap_or(0) >= 1,
        "el experto tiene que haber contestado a la consulta: {health}"
    );

    // El relevo hizo su parte: reenvió la consulta porque no cubría `math`.
    let health_relevo = salud(relevo.ingress_port);
    assert!(
        health_relevo["peer_queries_relayed"].as_u64().unwrap_or(0) >= 1,
        "el relevo tenía que reenviar la consulta al experto: {health_relevo}"
    );

    // Y la latencia demuestra que no se esperó un periodo de gossip: el rescate ocurre en el
    // primer ida y vuelta, muy por debajo del intervalo de anuncio de producción (5 s).
    assert!(
        transcurrido < Duration::from_secs(2),
        "se tardó {transcurrido:?}: la consulta activa tiene que resolver en un ida y vuelta, no \
         esperando la ventana entera"
    );
}

#[test]
fn sin_consulta_activa_el_mismo_escenario_da_404() {
    // El control que impide que el test anterior pase por casualidad. Misma topología, misma
    // ventana, pero `--peer-query-fanout 0`: el ingress sólo puede esperar, y como el experto no
    // emite gossip, nadie va a llegar nunca.
    let experto = arrancar_nodo_de(
        "experto",
        "llama",
        &["--gossip-ingest", "--skill", "llama=math"],
    );
    esperar_ingress(experto.ingress_port);
    let semilla_experto = format!("experto=http://127.0.0.1:{}", experto.ingress_port);
    let relevo = arrancar_nodo_de(
        "relevo",
        "modelo-relevo",
        &["--gossip-ingest", "--ingress-seed", &semilla_experto],
    );
    esperar_ingress(relevo.ingress_port);
    // The relay is declared a chat cell. Since a seed is asked who it is, the ingress learns the
    // model the relay serves; without this the relay would be a general cell and would take the
    // math request itself, and the scenario —nobody in sight serves it— would not exist.
    let semilla_relevo = format!("relevo=http://127.0.0.1:{},skill:chat", relevo.ingress_port);
    let ingress = arrancar_nodo_de(
        "ingress",
        "general",
        &[
            "--gossip-ingest",
            "--ingress-seed",
            &semilla_relevo,
            "--discovery-wait-ms",
            "400",
            "--peer-query-fanout",
            "0",
            "--skill",
            "general=chat",
        ],
    );
    esperar_ingress(ingress.ingress_port);

    let respuesta = post_json(
        ingress.ingress_port,
        "/v1/completions",
        r#"{"prompt":"calcula la derivada de x^2"}"#,
    );
    assert_eq!(
        respuesta.status, 404,
        "sin consulta activa nadie puede encontrar a un experto que no se anuncia: {}",
        respuesta.body
    );
    let health = salud(ingress.ingress_port);
    assert_eq!(
        health["peer_queries_sent"].as_u64(),
        Some(0),
        "no se puede haber preguntado nada con el fanout a cero: {health}"
    );
}

#[test]
fn un_nodo_que_anuncia_su_skill_mientras_se_espera_rescata_la_peticion() {
    // El escenario completo del descubrimiento en caliente: el ingress no conoce a nadie que
    // declare `math`, la petición entra, y **durante la espera** llega por gossip un par que sí lo
    // declara. Sin espera, el `404` se habría emitido veinte milisegundos antes de que el anuncio
    // llegara.
    //
    // El par se anuncia desde otro hilo con retardo a propósito: si se anunciara antes de la
    // petición, el test pasaría por el camino normal y no probaría la espera.
    let matematico = ParFalso::arrancar("llama", Duration::from_millis(5));
    let nodo = arrancar_nodo_de(
        "nodo-ingress",
        "general",
        &[
            "--gossip-ingest",
            "--replicated-read-fanout",
            "1",
            "--discovery-wait-ms",
            "2000",
            "--skill",
            "general=chat",
            "--skill",
            "llama=math",
        ],
    );
    esperar_ingress(nodo.ingress_port);

    let puerto = nodo.ingress_port;
    let puerto_par = matematico.puerto;
    let anunciante = std::thread::spawn(move || {
        // Dentro de la ventana de espera de 2 s, pero no al principio: la petición tiene que
        // haberse quedado ya sin destinatario cuando el anuncio llegue.
        std::thread::sleep(Duration::from_millis(150));
        let anuncio = serde_json::json!({
            "message_id": "par-lento:1",
            "origin": "par-lento",
            "hop": 0,
            "payload": {
                "node_id": "par-lento",
                "host": "127.0.0.1",
                "ingress_port": puerto_par,
                "worker_port": 9100,
                "models": ["llama"],
            },
        });
        post_json(puerto, "/v1/gossip", &anuncio.to_string())
    });

    let inicio = Instant::now();
    let respuesta = post_json(
        puerto,
        "/v1/completions",
        r#"{"prompt":"calcula la derivada de x^2"}"#,
    );
    let transcurrido = inicio.elapsed();

    let acuse = anunciante.join().expect("el hilo anunciante termina");
    assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);

    assert_eq!(
        respuesta.status, 200,
        "la petición tenía que quedar resuelta por el par que llegó durante la espera; cuerpo: {}",
        respuesta.body
    );
    let parsed: serde_json::Value =
        serde_json::from_str(&respuesta.body).expect("la respuesta debe ser JSON");
    assert_eq!(
        parsed["text"], "llama",
        "contestó el par de matemáticas: {parsed}"
    );
    assert_eq!(
        parsed["forwarded"],
        serde_json::Value::Bool(true),
        "se resolvió reenviando, no en local: {parsed}"
    );

    // Y la prueba de que se **esperó**: la latencia supera el retardo del anuncio. Una respuesta
    // inmediata significaría que el par ya estaba en el registro antes de la petición, y entonces
    // el test no habría ejercitado el mecanismo.
    assert!(
        transcurrido >= Duration::from_millis(150),
        "la respuesta llegó en {transcurrido:?}, antes del anuncio: el par ya estaba registrado y \
         el camino de espera no se ejercitó"
    );

    // El contador cierra el argumento por el otro lado: el nodo registró la espera y el rescate.
    let health = salud(nodo.ingress_port);
    assert_eq!(
        health["discovery_rescued"].as_u64(),
        Some(1),
        "el rescate tiene que quedar contado en /health: {health}"
    );
    assert!(
        health["discovery_waits"].as_u64().unwrap_or(0) >= 1,
        "la espera tiene que quedar contada en /health: {health}"
    );
}

#[test]
fn sin_espera_el_mismo_escenario_sigue_dando_404() {
    // El control que impide que el test anterior pase por casualidad. Con `--discovery-wait-ms 0`
    // el mecanismo está apagado: el mismo anuncio llega 150 ms después y la petición ya se rindió.
    //
    // Sin este contraste, un `404` que se convirtiera en `200` por cualquier otra razón —un
    // registro compartido, un par que se anunció antes— parecería una victoria del descubrimiento.
    let matematico = ParFalso::arrancar("llama", Duration::from_millis(5));
    let nodo = arrancar_nodo_de(
        "nodo-ingress",
        "general",
        &[
            "--gossip-ingest",
            "--replicated-read-fanout",
            "1",
            "--discovery-wait-ms",
            "0",
            "--skill",
            "general=chat",
            "--skill",
            "llama=math",
        ],
    );
    esperar_ingress(nodo.ingress_port);

    let puerto = nodo.ingress_port;
    let puerto_par = matematico.puerto;
    let anunciante = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(150));
        let anuncio = serde_json::json!({
            "message_id": "par-lento:1",
            "origin": "par-lento",
            "hop": 0,
            "payload": {
                "node_id": "par-lento",
                "host": "127.0.0.1",
                "ingress_port": puerto_par,
                "worker_port": 9100,
                "models": ["llama"],
            },
        });
        post_json(puerto, "/v1/gossip", &anuncio.to_string())
    });

    let inicio = Instant::now();
    let respuesta = post_json(
        puerto,
        "/v1/completions",
        r#"{"prompt":"calcula la derivada de x^2"}"#,
    );
    let transcurrido = inicio.elapsed();
    let _ = anunciante.join();

    assert_eq!(
        respuesta.status, 404,
        "sin espera, el anuncio llega tarde y la petición ya se rindió; cuerpo: {}",
        respuesta.body
    );
    assert!(
        transcurrido < Duration::from_millis(150),
        "sin espera la respuesta tiene que ser inmediata, tardó {transcurrido:?}"
    );

    let health = salud(nodo.ingress_port);
    assert_eq!(
        health["discovery_waits"].as_u64(),
        Some(0),
        "con la espera a cero no se cuenta ninguna espera: {health}"
    );
}

#[test]
fn el_404_dice_si_faltaba_la_especialidad_o_el_modelo() {
    // Un `404` que no distingue «no existe ese modelo» de «nadie declara esa especialidad» obliga
    // al operador a adivinar qué configurar. El mensaje tiene que nombrar lo que falta.
    let nodo = arrancar_nodo_de("nodo-ingress", "general", &["--skill", "general=chat"]);
    esperar_ingress(nodo.ingress_port);

    // Caso 1: nadie declara la especialidad que pide el prompt.
    let sin_skill = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"escribe un poema sobre el mar"}"#,
    );
    assert_eq!(sin_skill.status, 404, "cuerpo: {}", sin_skill.body);
    let sin_skill: serde_json::Value = serde_json::from_str(&sin_skill.body).expect("JSON");
    let mensaje = sin_skill["error"]["message"]
        .as_str()
        .expect("mensaje de error");
    assert!(
        mensaje.contains("creative"),
        "el mensaje tiene que nombrar la skill que falta: {mensaje}"
    );
    assert!(
        mensaje.contains("Especialidades declaradas"),
        "el mensaje tiene que listar lo que sí hay: {mensaje}"
    );

    // Caso 2: el cliente nombra un modelo que nadie sirve.
    let sin_modelo = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"modelo-fantasma"}"#,
    );
    assert_eq!(sin_modelo.status, 404, "cuerpo: {}", sin_modelo.body);
    let sin_modelo: serde_json::Value = serde_json::from_str(&sin_modelo.body).expect("JSON");
    let mensaje = sin_modelo["error"]["message"]
        .as_str()
        .expect("mensaje de error");
    assert!(
        mensaje.contains("modelo-fantasma"),
        "el mensaje tiene que nombrar el modelo pedido: {mensaje}"
    );
}

// ------------------------------------------------- verificación del par (v2.3.0)

/// Un par anunciado que **no existe**: el puerto está cerrado, así que su `health` no contesta.
///
/// Es el escenario que el anuncio de gossip no distingue: para el registro, este nodo sirve
/// `ncm-fantasma` y tiene la skill `code`. Sólo un sondeo lo delata.
fn puerto_sin_nadie() -> u16 {
    // Se reserva un puerto y se suelta: nadie escucha ahí, que es justo lo que hace falta.
    let listener = TcpStream::connect(("127.0.0.1", 0));
    drop(listener);
    let reserva = std::net::TcpListener::bind("127.0.0.1:0").expect("reservar puerto");
    let puerto = reserva
        .local_addr()
        .expect("dirección de la reserva")
        .port();
    drop(reserva);
    puerto
}

#[test]
fn un_par_anunciado_que_esta_caido_se_descarta_antes_de_reenviar() {
    // El hueco que cierra la v2.3.0: hasta ahora el anuncio de gossip era una **declaración** y
    // el fallo aparecía como `502` en el reenvío, después de pagar el viaje. Ahora se comprueba
    // el `health` del par antes de mandarle trabajo.
    //
    // Con `--replicated-read-fanout 1` porque es el escenario donde la verificación aplica: con
    // fan-out mayor ya hay una carrera que tolera el par muerto, y el sondeo previo sólo añadiría
    // latencia (ver el comentario de `complete()`).
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "1"]);
    esperar_ingress(nodo.ingress_port);

    let puerto_muerto = puerto_sin_nadie();
    let anuncio = anuncio_json("127.0.0.1", puerto_muerto, "ncm-fantasma");
    let alta = post_json(nodo.ingress_port, "/v1/gossip", &anuncio);
    assert_eq!(alta.status, 200, "cuerpo: {}", alta.body);
    assert_eq!(
        health(nodo.ingress_port)["peers_rejected"],
        0,
        "todavía no se ha intentado nada"
    );

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola","model_id":"ncm-fantasma"}"#,
    );

    // `502` y no `404`: el experto **existe** en el registro; lo que no hay es quien conteste.
    // La distinción importa: un `404` se arregla desplegando un experto, un `502` levantando el
    // que ya está anunciado.
    assert_eq!(respuesta.status, 502, "cuerpo: {}", respuesta.body);
    let cuerpo: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");
    let mensaje = cuerpo["error"]["message"]
        .as_str()
        .expect("mensaje de error");
    assert!(
        mensaje.contains("no responde") || mensaje.contains("no respondió"),
        "el mensaje tiene que decir que el par no contestó: {mensaje}"
    );

    // La cifra que distingue «no había réplica» de «había réplica y estaba muerta».
    let salud = health(nodo.ingress_port);
    assert!(
        salud["peers_rejected"].as_u64().unwrap_or(0) >= 1,
        "el par caído tenía que contarse como rechazado: {salud}"
    );
}

#[test]
fn un_get_sin_content_length_se_atiende_y_no_se_cierra_en_silencio() {
    // HTTP válido que el nodo rechazaba: un `GET` no tiene cuerpo, así que omitir
    // `Content-Length` es correcto (RFC 9110 §8.6). El servidor lo exigía siempre y, al no
    // encontrarlo, **cerraba la conexión sin responder**. Quien llamaba veía una conexión cortada,
    // indistinguible de un nodo caído — que es exactamente cómo un par vivo parecía muerto en la
    // verificación de la v2.3.0.
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let mut stream = TcpStream::connect(("127.0.0.1", nodo.ingress_port)).expect("conectar");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    // Sin `Content-Length`, tal como lo manda un cliente HTTP normal.
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nAccept: application/json\r\n\r\n")
        .expect("escribir");
    stream.flush().expect("vaciar");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer");
    assert!(
        raw.starts_with("HTTP/1.1 200"),
        "un GET sin Content-Length tiene que atenderse: {raw}"
    );
    assert!(raw.contains("\"alive\":true"), "{raw}");
}

#[test]
fn una_peticion_mal_formada_recibe_un_400_y_no_un_cierre_mudo() {
    // La otra mitad del mismo defecto: si la petición no se puede leer, hay que **decir por qué**.
    // Un cierre sin respuesta obliga a quien llama a adivinar si el problema es suyo o del nodo.
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    let mut stream = TcpStream::connect(("127.0.0.1", nodo.ingress_port)).expect("conectar");
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .expect("timeout");
    // Un POST sin Content-Length: aquí sí es un error, porque no se puede saber cuánto cuerpo leer.
    stream
        .write_all(b"POST /v1/completions HTTP/1.1\r\nHost: localhost\r\n\r\n")
        .expect("escribir");
    stream.flush().expect("vaciar");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer");
    assert!(
        raw.starts_with("HTTP/1.1 400"),
        "un POST sin Content-Length tiene que dar 400: {raw}"
    );
    assert!(
        raw.contains("Content-Length"),
        "el motivo tiene que nombrar lo que falta: {raw}"
    );
}

// ------------------------------------------------- agregación de especialistas (v2.3.0)

/// Par falso que contesta con un texto fijo, tras un retraso.
///
/// Devuelve el mismo cuerpo para cualquier ruta que no sea de cancelación; sirve para medir qué
/// respuesta elige el agregador, no el protocolo.
struct ParDeTexto {
    puerto: u16,
}

impl ParDeTexto {
    /// Arranca un par que responde con `texto` en su campo `text`.
    fn arrancar(texto: &'static str, retraso: Duration) -> Self {
        let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind del par");
        let puerto = listener.local_addr().expect("dirección").port();
        std::thread::spawn(move || {
            for stream in listener.incoming() {
                let Ok(mut stream) = stream else { continue };
                std::thread::spawn(move || {
                    let mut buffer = [0u8; 8192];
                    let Ok(leidos) = stream.read(&mut buffer) else {
                        return;
                    };
                    let peticion = String::from_utf8_lossy(&buffer[..leidos]).to_string();
                    if peticion.contains("/v1/cancel") {
                        let cuerpo = r#"{"cancelled":true}"#;
                        let _ = stream.write_all(
                            format!(
                                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                                 Content-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
                                cuerpo.len()
                            )
                            .as_bytes(),
                        );
                        return;
                    }
                    std::thread::sleep(retraso);
                    let cuerpo = format!(
                        r#"{{"text":"{texto}","backend":"falso","model_id":"x","served_by":"par","served_by_local":true,"mode":"Standalone","expert":"x","estimated_latency_ms":0.0,"latency_ms":0.0,"tokens":1,"forwarded":false,"routing_note":"par falso"}}"#
                    );
                    let _ = stream.write_all(
                        format!(
                            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                             Content-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
                            cuerpo.len()
                        )
                        .as_bytes(),
                    );
                });
            }
        });
        Self { puerto }
    }
}

/// Anuncia un par con un modelo y una skill declarada para ese modelo.
fn anunciar_con_skill(nodo: u16, nombre: &str, puerto: u16, modelo: &str, skill: &str) {
    let anuncio = serde_json::json!({
        "message_id": format!("{nombre}:1"),
        "origin": nombre,
        "hop": 0,
        "payload": {
            "node_id": nombre,
            "host": "127.0.0.1",
            "ingress_port": puerto,
            "worker_port": 9100,
            "models": [modelo],
            "skills": { modelo: skill },
        },
    });
    let acuse = post_json(nodo, "/v1/gossip", &anuncio.to_string());
    assert_eq!(acuse.status, 200, "cuerpo: {}", acuse.body);
}

#[test]
fn el_agregador_se_queda_con_la_respuesta_mas_larga() {
    // El caso del ticket: dos especialistas de la misma skill, uno contesta «Hola» y el otro
    // «Hola mundo». Sin agregador gana el primero que llega; con `longest` gana el más completo.
    let corto = ParDeTexto::arrancar("Hola", Duration::from_millis(5));
    let largo = ParDeTexto::arrancar("Hola mundo", Duration::from_millis(120));
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--skill-top-k",
        "2",
        "--skill-aggregate",
        "longest",
        // El experto **local** declara `chat`, que no cubre la consulta de `code`: sin esto
        // ganaria siempre, porque un experto sin skill declarada vale para todo.
        "--skill",
        "ncm-test=chat",
        "--skill",
        "ncm-corto=code",
        "--skill",
        "ncm-largo=code",
        "--replicated-read-fanout",
        "1",
    ]);
    esperar_ingress(nodo.ingress_port);

    anunciar_con_skill(
        nodo.ingress_port,
        "corto",
        corto.puerto,
        "ncm-corto",
        "code",
    );
    anunciar_con_skill(
        nodo.ingress_port,
        "largo",
        largo.puerto,
        "ncm-largo",
        "code",
    );

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"escribe una funcion en code","max_tokens":16}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");

    assert_eq!(
        parsed["text"], "Hola mundo",
        "tiene que ganar la respuesta más larga: {parsed}"
    );
    assert_eq!(parsed["skill_moe"], 2, "se consultó a dos especialistas");
    assert_eq!(
        parsed["skill_moe_agreement"], "divergente",
        "las respuestas no coincidían y hay que decirlo: {parsed}"
    );
    assert_eq!(
        parsed["skill_moe_discarded"], 1,
        "se descartó una respuesta"
    );
}

#[test]
fn con_respuestas_identicas_el_agregador_lo_declara_unanime() {
    // El control que distingue «eligió» de «eligió bien»: si los dos coinciden, no hay nada que
    // elegir y la respuesta tiene que poder demostrarlo.
    let uno = ParDeTexto::arrancar("La misma respuesta", Duration::from_millis(5));
    let dos = ParDeTexto::arrancar("La misma respuesta", Duration::from_millis(80));
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--skill-top-k",
        "2",
        "--skill-aggregate",
        "longest",
        "--skill",
        "ncm-test=chat",
        "--skill",
        "ncm-uno=code",
        "--skill",
        "ncm-dos=code",
        "--replicated-read-fanout",
        "1",
    ]);
    esperar_ingress(nodo.ingress_port);

    anunciar_con_skill(nodo.ingress_port, "uno", uno.puerto, "ncm-uno", "code");
    anunciar_con_skill(nodo.ingress_port, "dos", dos.puerto, "ncm-dos", "code");

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"escribe una funcion en code","max_tokens":16}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");
    assert_eq!(parsed["skill_moe_agreement"], "unanime", "{parsed}");
    assert_eq!(parsed["text"], "La misma respuesta");
}

#[test]
fn por_omision_gana_el_primero_que_acierta_y_no_se_espera_al_lento() {
    // El valor por omisión importa: encender la agregación sin querer cambiaría la latencia de
    // todo el que use `--skill-top-k`. Con `first`, la respuesta llega antes que el lento.
    // As in `la_lectura_replicada_devuelve_la_del_par_rapido`: the claim is that the answer
    // is back before the slow peer could have answered, and its wait is long so that a busy
    // machine does not reach it (it was 900 ms with a limit of 600).
    let lo_que_tarda_el_lento = Duration::from_secs(3);
    let rapido = ParDeTexto::arrancar("rapido", Duration::from_millis(5));
    let lento = ParDeTexto::arrancar("lento con mas texto que el rapido", lo_que_tarda_el_lento);
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--skill-top-k",
        "2",
        "--skill",
        "ncm-test=chat",
        "--skill",
        "ncm-rapido=code",
        "--skill",
        "ncm-lento=code",
        "--replicated-read-fanout",
        "1",
    ]);
    esperar_ingress(nodo.ingress_port);

    anunciar_con_skill(
        nodo.ingress_port,
        "rapido",
        rapido.puerto,
        "ncm-rapido",
        "code",
    );
    anunciar_con_skill(
        nodo.ingress_port,
        "lento",
        lento.puerto,
        "ncm-lento",
        "code",
    );

    let arranque = Instant::now();
    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"escribe una funcion en code","max_tokens":16}"#,
    );
    let transcurrido = arranque.elapsed();

    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");
    assert_eq!(parsed["skill_moe"], 2, "se consultó a dos");
    assert!(
        parsed.get("skill_moe_agreement").is_none(),
        "sin agregación no hay acuerdo que declarar: {parsed}"
    );
    // Si la respuesta llegara cuando el lento contesta, la agregación estaría encendida por
    // omisión, que es justo lo que este test impide.
    assert!(
        transcurrido < lo_que_tarda_el_lento,
        "se esperó al lento ({transcurrido:?}): `first` no está esperando al primero que acierta"
    );
}

#[test]
fn un_par_vivo_si_recibe_la_peticion() {
    // Control positivo: sin él, el test anterior pasaría aunque la verificación rechazara
    // **siempre**, que sería una avería peor que el defecto que se cierra.
    let par = arrancar_nodo_de("par-vivo", "ncm-vecino", &[]);
    esperar_ingress(par.ingress_port);

    // Comprobación del propio instrumento: si el par no contesta a `health` desde el test, el
    // fallo está en el andamio y no en la verificación que se quiere medir.
    let salud_par = health(par.ingress_port);
    assert_eq!(
        salud_par["alive"], true,
        "el nodo de apoyo no está vivo en su ingress: {salud_par}"
    );

    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--replicated-read-fanout", "1"]);
    esperar_ingress(nodo.ingress_port);

    let anuncio = anuncio_json("127.0.0.1", par.ingress_port, "ncm-vecino");
    let alta = post_json(nodo.ingress_port, "/v1/gossip", &anuncio);
    assert_eq!(alta.status, 200, "cuerpo: {}", alta.body);

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"hola vecino","model_id":"ncm-vecino"}"#,
    );
    assert_eq!(
        respuesta.status, 200,
        "un par vivo tiene que atendir la petición: {}",
        respuesta.body
    );
    let cuerpo: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");
    assert_eq!(cuerpo["forwarded"], serde_json::Value::Bool(true));
    assert_eq!(
        health(nodo.ingress_port)["peers_rejected"],
        0,
        "no se puede rechazar a un par que está vivo"
    );
}

#[test]
fn el_agregador_por_calidad_elige_la_respuesta_que_contesta_a_la_pregunta() {
    // El caso del ticket, literal: A contesta con una frase corta que ignora el prompt; B contesta
    // con una frase más larga **que contiene las palabras del prompt**. Por longitud ganaría B
    // también, así que el test se construye al revés para que la longitud NO baste: A es más
    // larga pero no cubre el prompt, y B es más corta pero sí lo cubre.
    //
    // Con los pesos del juez (0,55 longitud / 0,45 cobertura) y el prompt de tres palabras
    // significativas, B gana por cobertura aunque pierda por longitud: es exactamente la
    // diferencia entre «elegir por longitud» y «elegir por una señal que mira la pregunta».
    let ruidosa = ParDeTexto::arrancar(
        "Bla bla bla sin relacion ninguna con lo que se pregunta, relleno y mas relleno",
        Duration::from_millis(5),
    );
    let atenta = ParDeTexto::arrancar(
        "El transporte escribe su longitud antes de la trama",
        Duration::from_millis(90),
    );
    let nodo = arrancar_nodo_con(&[
        "--gossip-ingest",
        "--skill-top-k",
        "2",
        "--skill-aggregate",
        "quality",
        "--evaluate-quality",
        "--skill",
        "ncm-test=chat",
        "--skill",
        "ncm-ruidosa=code",
        "--skill",
        "ncm-atenta=code",
        "--replicated-read-fanout",
        "1",
    ]);
    esperar_ingress(nodo.ingress_port);

    anunciar_con_skill(
        nodo.ingress_port,
        "ruidosa",
        ruidosa.puerto,
        "ncm-ruidosa",
        "code",
    );
    anunciar_con_skill(
        nodo.ingress_port,
        "atenta",
        atenta.puerto,
        "ncm-atenta",
        "code",
    );

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"escribe el codigo del transporte y su longitud","max_tokens":16}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");

    assert_eq!(
        parsed["text"], "El transporte escribe su longitud antes de la trama",
        "tiene que ganar la que contesta, aunque sea más corta: {parsed}"
    );
    assert_eq!(parsed["skill_moe"], 2, "se consultó a dos especialistas");
    assert_eq!(
        parsed["skill_moe_tie"],
        serde_json::Value::Bool(false),
        "las notas no empatan; declararlo evita que la elección parezca arbitraria: {parsed}"
    );

    // Las dos notas viajan. Sin la lista, una elección por puntuación es indistinguible de una
    // por azar, que es justo lo que este ticket quería dejar atrás.
    let notas = parsed["skill_moe_scores"]
        .as_array()
        .expect("skill_moe_scores debe ser una lista");
    assert_eq!(notas.len(), 2, "una nota por especialista: {parsed}");
    let elegida = parsed["skill_moe_selected"]
        .as_u64()
        .expect("skill_moe_selected debe ser un índice") as usize;
    assert!(elegida < notas.len(), "el índice elegido existe: {parsed}");

    // La comprobación que de verdad importa: el índice elegido es el de la nota máxima. El orden
    // de `skill_moe_scores` lo fija el router, así que exigir «ganó el segundo» ataría el test a
    // un orden que no es parte del contrato.
    let nota_elegida = notas[elegida].as_f64().expect("nota");
    let maxima = notas
        .iter()
        .filter_map(serde_json::Value::as_f64)
        .fold(f64::NEG_INFINITY, f64::max);
    assert!(
        (nota_elegida - maxima).abs() < 1e-6,
        "se eligió el índice {elegida} con nota {nota_elegida}, y la máxima es {maxima}: {parsed}"
    );
    assert!(
        notas
            .iter()
            .filter_map(serde_json::Value::as_f64)
            .any(|nota| nota < nota_elegida),
        "tenía que haber una respuesta peor para que la elección signifique algo: {parsed}"
    );

    let declarada = parsed["quality_score"].as_f64().expect("quality_score");
    assert!(
        (declarada - nota_elegida).abs() < 1e-6,
        "`quality_score` es la del ganador ({nota_elegida}): {parsed}"
    );
}

#[test]
fn sin_evaluate_quality_la_puntuacion_no_aparece_en_la_respuesta() {
    // El control negativo del flag: si `quality_score` saliera siempre, encender la bandera no
    // significaría nada y el coste por petición se pagaría sin saberlo.
    let par = ParDeTexto::arrancar("una respuesta cualquiera", Duration::from_millis(5));
    let nodo = arrancar_nodo_con(&["--gossip-ingest"]);
    esperar_ingress(nodo.ingress_port);
    anunciar_con_skill(
        nodo.ingress_port,
        "unico",
        par.puerto,
        "ncm-remoto",
        "general",
    );

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"una pregunta cualquiera","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");
    assert!(
        parsed.get("quality_score").is_none(),
        "sin `--evaluate-quality` no se publica nota: {parsed}"
    );
}

#[test]
fn con_evaluate_quality_una_peticion_normal_lleva_su_nota() {
    // El camino de una sola respuesta también se puntúa, no sólo el de varios especialistas: sin
    // esto, el operador encendería la bandera y no vería nada hasta configurar `--skill-top-k`.
    let par = ParDeTexto::arrancar(
        "El transporte escribe su longitud antes de la trama",
        Duration::from_millis(5),
    );
    let nodo = arrancar_nodo_con(&["--gossip-ingest", "--evaluate-quality"]);
    esperar_ingress(nodo.ingress_port);
    anunciar_con_skill(
        nodo.ingress_port,
        "unico",
        par.puerto,
        "ncm-remoto",
        "general",
    );

    let respuesta = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"como escribe el transporte su longitud","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(respuesta.status, 200, "cuerpo: {}", respuesta.body);
    let parsed: serde_json::Value = serde_json::from_str(&respuesta.body).expect("JSON");
    let nota = parsed["quality_score"]
        .as_f64()
        .unwrap_or_else(|| panic!("falta quality_score: {parsed}"));
    assert!(
        (0.0..=1.0).contains(&nota),
        "la nota tiene que estar en [0,1]: {nota}"
    );
    // No se afirma un número concreto: el valor depende de los pesos del juez y del tope de
    // longitud, y fijarlo aquí ataría el test a una decisión que vive en `quality.rs`. Lo que se
    // afirma es lo que significa: una respuesta que cubre el prompt puntúa **más que cero** y la
    // nota es un número real, no la ausencia de cálculo.
    assert!(
        nota > 0.0,
        "una respuesta que cubre el prompt no puede puntuar cero: {nota}"
    );
    // Y el contraste que da sentido a la cifra: la misma respuesta a un prompt que no tiene nada
    // que ver puntúa menos. Si el juez ignorara el prompt, este par de números sería igual.
    let ajeno = post_json(
        nodo.ingress_port,
        "/v1/completions",
        r#"{"prompt":"receta de tortilla de patatas","model_id":"ncm-remoto"}"#,
    );
    assert_eq!(ajeno.status, 200, "cuerpo: {}", ajeno.body);
    let ajeno: serde_json::Value = serde_json::from_str(&ajeno.body).expect("JSON");
    let nota_ajena = ajeno["quality_score"].as_f64().expect("quality_score");
    assert!(
        nota > nota_ajena,
        "la misma respuesta puntúa más cuando contesta al prompt ({nota} frente a {nota_ajena})"
    );
}
