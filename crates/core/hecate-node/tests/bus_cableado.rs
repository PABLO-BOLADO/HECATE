//! R83 · el bus del tejido está en el camino de la petición, no al lado.
//!
//! # Qué demuestra este fichero, y por qué hace falta
//!
//! La ronda 80 entregó cinco capas de comunicación con veinte tests unitarios, tres de integración y
//! **5/5 dentro de su objetivo de latencia**. Y el eje de capacidad salió **0 solo-tejido / 22
//! solo-router** (`p = 4,77e-07`), porque `ingress.rs` **no importaba el bus**: el tejido pagaba el
//! coste de la coordinación sin usar su capacidad.
//!
//! Un `grep` de `CellBus` en `ingress.rs` demostraría que la palabra está escrita. Lo que hay que
//! demostrar es que **el camino la recorre**, y eso solo se ve arrancando el nodo, mandando una
//! petición HTTP de verdad y mirando el contador que el servidor publica en `/health`.
//!
//! # Cómo se lee
//!
//! `tissue.bus` en `/health` trae la cuenta de cada capa. Antes de la primera petición está en cero
//! —el bus existe y no ha corrido— y después de una petición las capas del camino síncrono están en
//! positivo. Ese cambio de cero a no cero **es** la prueba.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::time::Duration;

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

/// Arranca el nodo sobre el motor mock, sin guardián ni descubrimiento.
fn arrancar_nodo() -> Nodo {
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-bus",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
            "--ingress",
            "127.0.0.1:0",
            "--mock-backend",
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
    loop {
        line.clear();
        let read = reader.read_line(&mut line).expect("leer arranque");
        assert_ne!(read, 0, "el nodo terminó sin anunciar su arranque");
        if line.trim_start().starts_with('{') {
            break;
        }
    }
    let anuncio: serde_json::Value =
        serde_json::from_str(line.trim()).expect("el arranque debe ser JSON");
    let ingress_port = anuncio["ingress_port"]
        .as_u64()
        .expect("el arranque debe anunciar ingress_port") as u16;
    assert_ne!(ingress_port, 0, "el puerto del ingress debe resolverse");

    Nodo {
        child,
        ingress_port,
    }
}

/// `GET /health`, ya interpretado.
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

/// `POST /v1/completions` con un prompt.
fn completar(port: u16, prompt: &str) -> serde_json::Value {
    let body = format!(r#"{{"prompt":"{prompt}","max_tokens":8}}"#);
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("conectar al ingress");
    stream
        .set_read_timeout(Some(Duration::from_secs(30)))
        .expect("timeout");
    let peticion = format!(
        "POST /v1/completions HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\
         Content-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    );
    stream
        .write_all(peticion.as_bytes())
        .expect("escribir la petición");
    stream.flush().expect("vaciar el socket");
    let mut raw = String::new();
    stream.read_to_string(&mut raw).expect("leer la respuesta");
    let cuerpo = raw.split_once("\r\n\r\n").expect("cabeceras").1;
    serde_json::from_str(cuerpo).unwrap_or_else(|_| serde_json::json!({ "crudo": cuerpo }))
}

/// Espera a que el ingress atienda, sin dormir a ciegas.
fn esperar_ingress(port: u16) {
    for _ in 0..200 {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return;
        }
        std::thread::sleep(Duration::from_millis(25));
    }
    panic!("el ingress del puerto {port} no llegó a atender");
}

// -------------------------------------------------------------------- el test de R83

#[test]
fn el_bus_se_ejecuta_en_el_camino_de_una_peticion_http_real() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);

    // Antes de ninguna petición: el bus existe y no ha corrido. Esta comprobación es la que separa
    // «el módulo está» de «el camino lo recorre»: si aquí ya hubiera cuentas, vendrían de otro sitio.
    let antes = salud(nodo.ingress_port);
    let bus_antes = &antes["tissue"]["bus"];
    assert_eq!(
        bus_antes["state_sync"], 0,
        "el bus no debe tener cuentas antes de la primera petición"
    );
    assert_eq!(
        bus_antes["layers_run"], 0,
        "sin peticiones no puede haber capas ejecutadas"
    );

    // Una petición de verdad, por el camino HTTP completo.
    let respuesta = completar(nodo.ingress_port, "calcula 2+2 y responde solo el numero");
    assert!(
        respuesta.get("text").is_some() || respuesta.get("crudo").is_some(),
        "la petición debe devolver algo aprovechable: {respuesta}"
    );

    // Después: las capas del camino síncrono han corrido.
    let despues = salud(nodo.ingress_port);
    let bus_despues = &despues["tissue"]["bus"];
    assert_eq!(
        bus_despues["state_sync"], 1,
        "state sync tiene que ejecutarse en cada petición: {bus_despues}"
    );
    assert_eq!(
        bus_despues["hypothesis_broadcast"], 1,
        "la hipótesis se publica antes de devolver: {bus_despues}"
    );
    assert_eq!(
        bus_despues["shared_kv"], 1,
        "el contexto se comparte para no repetir el prefill: {bus_despues}"
    );
    assert!(
        bus_despues["layers_run"].as_u64().unwrap_or(0) >= 3,
        "al menos las tres capas síncronas tienen que haber corrido: {bus_despues}"
    );
}

#[test]
fn el_health_publica_las_cinco_capas_por_nombre() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);
    let bus = &salud(nodo.ingress_port)["tissue"]["bus"];
    // Sin las cinco claves, un operador no puede saber cuál falta. El nombre es parte del contrato.
    for capa in [
        "state_sync",
        "hypothesis_broadcast",
        "shared_kv",
        "consensus_loop",
        "self_correction",
    ] {
        assert!(
            bus.get(capa).is_some(),
            "/health debe publicar la capa `{capa}`: {bus}"
        );
    }
}

#[test]
fn tres_peticiones_dejan_tres_cuentas_y_no_una() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);
    for indice in 0..3 {
        let _ = completar(
            nodo.ingress_port,
            &format!("pregunta numero {indice}: cuanto es {indice} mas uno"),
        );
    }
    let bus = &salud(nodo.ingress_port)["tissue"]["bus"];
    assert_eq!(
        bus["state_sync"], 3,
        "cada petición es una sincronización de estado: {bus}"
    );
    assert_eq!(
        bus["hypothesis_broadcast"], 3,
        "cada petición anuncia su hipótesis: {bus}"
    );
}

#[test]
fn el_bus_publica_las_celulas_que_conoce_y_no_inventa_ninguna() {
    let nodo = arrancar_nodo();
    esperar_ingress(nodo.ingress_port);
    // Sin pares descubiertos, la pizarra puede estar vacía; lo que no puede es tener células de la
    // nada. Un cero es un dato honesto; un uno inventado sería el fallo que este test caza.
    let _ = completar(nodo.ingress_port, "di hola");
    let bus = &salud(nodo.ingress_port)["tissue"]["bus"];
    let celulas = bus["cells_on_board"].as_u64().unwrap_or(99);
    assert!(
        celulas <= 1,
        "un nodo sin pares no puede tener más de su propia célula en la pizarra: {bus}"
    );
}
