//! El agregado de métricas contra procesos reales: dos pares vivos y uno muerto.
//!
//! # Qué añade sobre los tests unitarios
//!
//! Los tests de `src/ingress.rs` ejercitan `metricas_agregadas` con un registro **fabricado**. Aquí
//! se arrancan tres `hecate-node serve` de verdad: el agregado tiene que hablar HTTP con ellos, leer
//! su JSON y componerlo. Lo que los unitarios no pueden probar y esto sí: que la ruta existe en el
//! binario, que el cliente HTTP del workspace entiende la respuesta, y que un puerto cerrado se
//! trata como inalcanzable sin tumbar el informe.
//!
//! # Por qué también se comprueba `/health`
//!
//! Porque un agregado incompleto se lee como un enjambre sano —el `summary` suma menos nodos y no
//! avisa—. El contador `peers_metrics_unreachable` de `/health` es lo que convierte esa omisión en
//! algo visible sin tener que consultar la ruta que puede estar fallando.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::io::{BufRead, BufReader};
use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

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

fn arrancar(node_id: &str, modelo: &str, extra: &[&str]) -> Nodo {
    let mut args = vec![
        "serve",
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
    esperar_ingress(ingress_port);
    Nodo {
        child,
        ingress_port,
    }
}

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

fn pedir(port: u16, method: &str, path: &str, body: &str) -> (u16, String) {
    use std::io::{Read, Write};
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(15)))
        .expect("timeout de lectura");
    let request = if method == "GET" {
        format!("GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n")
    } else {
        format!(
            "POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n\
             Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
            body.len()
        )
    };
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
    (status, body.to_owned())
}

fn get_json(port: u16, path: &str) -> serde_json::Value {
    let (status, body) = pedir(port, "GET", path, "");
    assert_eq!(status, 200, "{path} respondió {status}: {body}");
    serde_json::from_str(&body).expect("JSON")
}

#[test]
fn el_agregado_compone_lo_de_dos_pares_vivos_y_marca_el_muerto() {
    // Dos pares vivos. Además se le pide a `par-uno` una consulta para que su
    // `requests_total` no sea cero: así se comprueba que el agregado **suma** lo de los demás y no
    // sólo publica lo suyo.
    let par_uno = arrancar("par-uno", "ncm-uno", &[]);
    let par_dos = arrancar("par-dos", "ncm-dos", &[]);
    let (estado, _) = pedir(
        par_uno.ingress_port,
        "POST",
        "/v1/completions",
        r#"{"prompt":"hola"}"#,
    );
    assert_eq!(estado, 200);

    // El tercero no existe: se declara un par apuntando a un puerto que nadie escucha. Se reserva
    // uno y se deja libre, que es más fiable que confiar en que el 1 esté cerrado.
    let puerto_libre = mesh_worker_net::testing::free_port();
    let semilla_uno = format!("par-uno=http://127.0.0.1:{},ncm-uno", par_uno.ingress_port);
    let semilla_dos = format!("par-dos=http://127.0.0.1:{},ncm-dos", par_dos.ingress_port);
    let semilla_muerto = format!("par-muerto=http://127.0.0.1:{puerto_libre},ncm-muerto");

    let cabeza = arrancar(
        "cabeza",
        "ncm-chat",
        &[
            "--ingress-seed",
            &semilla_uno,
            "--ingress-seed",
            &semilla_dos,
            "--ingress-seed",
            &semilla_muerto,
            "--peer-failure-threshold",
            "0",
            "--discovery-wait-ms",
            "0",
        ],
    );

    // Cien peticiones en la cabeza para que su propio `requests_total` sea conocido.
    for _ in 0..10 {
        let (estado, _) = pedir(
            cabeza.ingress_port,
            "POST",
            "/v1/completions",
            r#"{"prompt":"hola"}"#,
        );
        assert_eq!(estado, 200);
    }

    // --- El agregado. ---
    let agregado = get_json(cabeza.ingress_port, "/v1/metrics/aggregate");
    let pares = agregado["peers"]
        .as_object()
        .expect("el agregado publica el mapa de pares");
    assert_eq!(pares.len(), 3, "tres pares declarados: {agregado}");

    // Los dos vivos traen su forma completa, idéntica a la de `/v1/metrics`.
    let mut servido_por_los_vivos = 0_u64;
    for (nombre, puerto) in [
        ("par-uno", par_uno.ingress_port),
        ("par-dos", par_dos.ingress_port),
    ] {
        let fila = &pares[nombre];
        assert!(
            fila["unreachable"].is_null(),
            "{nombre} está vivo y no puede marcarse inalcanzable: {fila}"
        );
        let directo = get_json(puerto, "/v1/metrics");
        assert_eq!(
            fila, &directo,
            "la fila de {nombre} tiene que ser su propio /v1/metrics sin tocar"
        );
        servido_por_los_vivos += directo["requests_total"]
            .as_u64()
            .expect("cada par dice cuántas consultas sirvió");
    }

    // Y el muerto, marcado con motivo.
    assert_eq!(
        pares["par-muerto"]["unreachable"],
        serde_json::Value::Bool(true),
        "el par que no escucha tiene que marcarse: {agregado}"
    );
    assert!(
        pares["par-muerto"]["reason"].is_string(),
        "y decir por qué: {agregado}"
    );

    // --- El resumen suma lo de los tres, no sólo lo de la cabeza. ---
    let propio = &agregado["self"];
    assert_eq!(propio["node"], "cabeza");
    assert_eq!(
        propio["requests_total"], 10,
        "la cabeza sirvió diez consultas: {propio}"
    );
    let total = agregado["summary"]["total_requests"]
        .as_u64()
        .expect("el resumen suma peticiones");
    // Cabeza 10 más lo que cada par vivo dice haber servido, leído de él mismo. El muerto no
    // suma porque no se pudo leer.
    //
    // The figure was written here as 31 (10 + 11 + 10: the tissue asks the two that are alive
    // every one of the ten questions). It is that when both answer before the head stops
    // waiting; a cell counts a question once it has answered it, and one the head did not wait
    // for can be cut before that. On a slow machine the sum came to 28 one run in eight with
    // nothing wrong in the aggregate (the head's own report: no cell held as late, seven
    // proposals not waited for). What this test is about is that the summary adds what the peers say, so it
    // is asked that: against what they say, and within what the questions allow.
    assert_eq!(
        total,
        10 + servido_por_los_vivos,
        "el resumen tiene que sumar a los pares vivos y sólo a ellos: {agregado}"
    );
    assert!(
        (11..=31).contains(&total),
        "diez de la cabeza, una de par-uno, y a lo sumo diez más de cada par: {agregado}"
    );
    assert_eq!(
        agregado["summary"]["nodes"], 3,
        "tres nodos leídos: cabeza y dos pares: {agregado}"
    );
    assert_eq!(
        agregado["summary"]["unreachable"][0], "par-muerto",
        "el resumen nombra al que no se pudo leer: {agregado}"
    );

    // --- Y `/health` lo cuenta, que es la mitad que evita leer un informe incompleto como sano. ---
    let salud = get_json(cabeza.ingress_port, "/health");
    assert_eq!(
        salud["peers_metrics_unreachable"], 1,
        "el contador de /health tiene que subir: {salud}"
    );
}

#[test]
fn sin_pares_el_agregado_es_la_foto_propia_y_el_contador_no_se_mueve() {
    // Control negativo. Sin pares declarados no hay nada que leer, así que el agregado tiene que
    // contestar con la foto propia, cero inalcanzables y el contador a cero. Sin este control, un
    // `peers_metrics_unreachable: 1` que apareciera por otra vía pasaría desapercibido.
    let nodo = arrancar("solo", "ncm-chat", &[]);
    let agregado = get_json(nodo.ingress_port, "/v1/metrics/aggregate");
    assert_eq!(
        agregado["peers"].as_object().map(serde_json::Map::len),
        Some(0)
    );
    assert_eq!(agregado["summary"]["nodes"], 1);
    assert_eq!(
        agregado["summary"]["unreachable"].as_array().map(Vec::len),
        Some(0)
    );
    let salud = get_json(nodo.ingress_port, "/health");
    assert_eq!(
        salud["peers_metrics_unreachable"], 0,
        "sin pares, el contador no puede haberse movido: {salud}"
    );
}
