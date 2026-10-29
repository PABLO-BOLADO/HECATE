//! El nodo híbrido: las dos escuchas en el mismo proceso.
//!
//! # La premisa del ticket era falsa
//!
//! El ticket de la `v2.4.0` pedía «modificar el arranque del nodo (`serve`) para que, además de
//! arrancar el `Worker` (el clúster), arranque el `Ingress` (el servidor local) en un puerto
//! diferente», y añadir un `--hybrid-mode` para activar esa doble escucha «porque actualmente
//! `serve` hace una cosa u otra».
//!
//! **No hace una cosa u otra.** `serve` arranca el `Worker` con `--listen` y el `Ingress` con
//! `--ingress` en el mismo proceso desde antes de la `v1.0.0`, y su JSON de arranque publica los
//! dos puertos. Añadir un `--hybrid-mode` habría sido un flag que no enciende nada: la doble
//! escucha ya es el comportamiento por omisión, y apagarla exigiría un `--no-ingress` que tampoco
//! existe.
//!
//! Lo que **sí** faltaba era la prueba. Este fichero la aporta: las dos escuchas abiertas a la
//! vez en el mismo proceso, y el ingress respondiendo sin depender de que el worker haga nada.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

/// Proceso del nodo, con limpieza garantizada aunque el test falle.
struct Nodo {
    child: Child,
    /// Dirección del **worker**: el lado del clúster.
    listen: String,
    /// Puerto del **ingress**: el lado local.
    ingress_port: u16,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Arranca un nodo con las dos escuchas en puertos efímeros y devuelve ambas direcciones.
fn arrancar(extra: &[&str]) -> Nodo {
    let mut args = vec![
        "serve",
        "--node-id",
        "nodo-hibrido",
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
    let anuncio: serde_json::Value =
        serde_json::from_str(line.trim()).expect("el arranque debe ser JSON");
    let listen = anuncio["listen"]
        .as_str()
        .expect("el arranque debe anunciar listen")
        .to_owned();
    let ingress_port = anuncio["ingress_port"]
        .as_u64()
        .expect("el arranque debe anunciar ingress_port") as u16;

    Nodo {
        child,
        listen,
        ingress_port,
    }
}

/// `GET /health` contra el ingress, reintentando hasta que acepte conexiones.
fn health(port: u16) -> serde_json::Value {
    let limite = Instant::now() + Duration::from_secs(10);
    loop {
        if let Some(valor) = intentar_health(port) {
            return valor;
        }
        assert!(
            Instant::now() < limite,
            "el ingress no contestó a /health en 10 s"
        );
        std::thread::sleep(Duration::from_millis(50));
    }
}

fn intentar_health(port: u16) -> Option<serde_json::Value> {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).ok()?;
    stream.set_read_timeout(Some(Duration::from_secs(2))).ok()?;
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
        .ok()?;
    let mut respuesta = String::new();
    stream.read_to_string(&mut respuesta).ok()?;
    serde_json::from_str(respuesta.split("\r\n\r\n").nth(1)?).ok()
}

#[test]
fn un_solo_proceso_escucha_en_los_dos_puertos_a_la_vez() {
    // La premisa del ticket, medida. Si `serve` hiciera «una cosa u otra», uno de los dos puertos
    // no aceptaría conexiones. Los dos están abiertos en el mismo proceso, sin ningún flag que lo
    // active.
    let nodo = arrancar(&[]);

    // Lado local: el ingress contesta por HTTP.
    let salud = health(nodo.ingress_port);
    assert_eq!(salud["alive"], serde_json::Value::Bool(true), "{salud}");
    assert_eq!(salud["node"], "nodo-hibrido", "{salud}");

    // Lado clúster: el worker acepta una conexión TCP. No se le manda una trama porque este test
    // vive en el crate del binario y `mesh-worker-net` no es dependencia de desarrollo; lo que se
    // afirma —y es lo que el ticket pedía— es que **la escucha está abierta** mientras el ingress
    // atiende.
    let conexion = TcpStream::connect(nodo.listen.as_str());
    assert!(
        conexion.is_ok(),
        "el worker tiene que estar escuchando en {} a la vez que el ingress",
        nodo.listen
    );

    // Y el ingress sigue vivo después de esa conexión: las dos escuchas conviven, no se turnan.
    let otra_vez = health(nodo.ingress_port);
    assert_eq!(
        otra_vez["alive"],
        serde_json::Value::Bool(true),
        "{otra_vez}"
    );
}

#[test]
fn el_ingress_local_atiende_sin_que_el_cluster_intervenga() {
    // El «mini-servidor» del ticket: una petición al ingress no depende de que haya pipeline,
    // gossip ni pares. Aquí no hay ninguno de los tres (`--no-discovery`, sin `--gossip-emit`) y
    // el nodo sirve igual.
    let nodo = arrancar(&[]);
    let salud = health(nodo.ingress_port);

    assert_eq!(
        salud["peer_queries_sent"], 0,
        "el ingress no preguntó a nadie: atiende en local: {salud}"
    );
    assert_eq!(
        salud["discovery_waits"], 0,
        "no se esperó a ningún anuncio: {salud}"
    );
    assert_eq!(
        salud["backend"],
        serde_json::Value::Bool(true),
        "el nodo tiene motor propio, que es lo que le permite servir sin red: {salud}"
    );
}

#[test]
fn sin_ingress_el_nodo_sigue_siendo_un_worker_del_cluster() {
    // El control que distingue «híbrido» de «siempre las dos cosas»: sin `--ingress` no hay lado
    // local. Sirve para afirmar que la doble escucha es una **decisión** del operador y no algo
    // que ocurre por accidente.
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-solo-worker",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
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

    assert!(
        anuncio["ingress_port"].is_null(),
        "sin --ingress no hay lado local que anunciar: {anuncio}"
    );
    let listen = anuncio["listen"]
        .as_str()
        .expect("el worker sigue anunciándose");
    assert!(
        TcpStream::connect(listen).is_ok(),
        "el worker tiene que seguir escuchando"
    );

    let _ = child.kill();
    let _ = child.wait();
}
