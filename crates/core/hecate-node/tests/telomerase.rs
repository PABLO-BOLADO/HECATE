//! Integración de la telomerasa automática: que el grifo se abra sin que nadie lo pida.
//!
//! # Qué demuestra este fichero, y qué no
//!
//! Demuestra que `--enable-telomerase` arranca una tarea que **corre rondas de verdad** y que su
//! efecto se ve en `/health`. No demuestra que la fusión mejore nada: para eso hace falta la
//! métrica de calidad con un conjunto de tareas de referencia, que el repositorio no tiene
//! (`docs/targets.md` §2.3).
//!
//! # Lo que el ticket pedía y no se hace
//!
//! Pedía «emite un anuncio de Gossip con un nuevo `model_id` (ej. `ncm-merged`)» y que el ingress
//! enrutara a ese modelo. No se hace porque sería mentir, y el motivo está medido:
//!
//! - `merge_messages` rechaza payloads cuyo `base_model` difiera: lo que devuelve es un LoRA sobre
//!   el **mismo** modelo, no un modelo nuevo.
//! - El backend sirve un modelo fijo (`OpenAiCompatible.model`, o un GGUF cargado). Anunciar
//!   `ncm-merged` haría que los pares enrutaran aquí peticiones que este nodo contesta con `404`
//!   — el fallo que la `v2.3.0` cerró con la verificación de pares.
//!
//! Lo que se comprueba es lo que sí es cierto: la ronda corre, se cuenta, y se distingue «corrió»
//! de «fusionó».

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

/// Arranca un nodo con las banderas indicadas y devuelve su proceso y puerto de ingress.
fn arrancar(extra: &[&str]) -> Nodo {
    let mut args = vec![
        "serve",
        "--node-id",
        "nodo-telomerasa",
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
    let announcement: serde_json::Value =
        serde_json::from_str(line.trim()).expect("el arranque debe ser JSON");
    let ingress_port = announcement["ingress_port"]
        .as_u64()
        .expect("el arranque debe anunciar ingress_port") as u16;

    Nodo {
        child,
        ingress_port,
    }
}

/// `GET /health`, esperando a que el ingress acepte conexiones.
///
/// Se reintenta en vez de dormir un tiempo fijo: un `sleep` generoso hace el test lento y uno
/// corto lo hace inestable. Reintentar es lo único que no depende de la carga de la máquina.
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
    let peticion = "GET /health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n";
    stream.write_all(peticion.as_bytes()).ok()?;
    let mut respuesta = String::new();
    stream.read_to_string(&mut respuesta).ok()?;
    let cuerpo = respuesta.split("\r\n\r\n").nth(1)?;
    serde_json::from_str(cuerpo).ok()
}

#[test]
fn sin_el_flag_no_hay_rondas_de_telomerasa() {
    // El control negativo. Sin esto, un contador que subiera solo no probaría que el flag hace
    // algo: probaría que hay un contador.
    let nodo = arrancar(&[]);
    let salud = health(nodo.ingress_port);
    assert_eq!(
        salud["telomerase_rounds"], 0,
        "sin --enable-telomerase no puede haber rondas: {salud}"
    );
    assert_eq!(salud["telomerase_revision"], 0, "{salud}");
}

#[test]
fn con_el_flag_arrancan_rondas_aunque_no_haya_con_quien_fusionar() {
    // El objetivo real del ticket: que el grifo se abra. Aquí no hay ningún endpoint de telomerasa,
    // así que las rondas suben `rounds` y **no** `revision`, y esa diferencia es justo la que
    // distingue «corrió» de «fusionó». Un test que sólo mirara `rounds` no notaría la diferencia
    // entre el mecanismo funcionando y un contador incrementándose en el vacío.
    let nodo = arrancar(&["--enable-telomerase", "--telomerase-interval-secs", "1"]);
    let inicial = health(nodo.ingress_port);
    assert_eq!(
        inicial["telomerase_rounds"], 0,
        "al arrancar todavía no ha pasado el primer intervalo: {inicial}"
    );

    // Dos intervalos de margen (el primero se consume al arrancar, el segundo es la ronda).
    let limite = Instant::now() + Duration::from_secs(10);
    let mut salud = inicial;
    while Instant::now() < limite {
        salud = health(nodo.ingress_port);
        if salud["telomerase_rounds"].as_u64().unwrap_or(0) >= 1 {
            break;
        }
        std::thread::sleep(Duration::from_millis(100));
    }

    assert!(
        salud["telomerase_rounds"].as_u64().unwrap_or(0) >= 1,
        "la ronda automática no llegó a ejecutarse en 10 s: {salud}"
    );
    assert_eq!(
        salud["telomerase_revision"], 0,
        "sin participantes no puede haber fusión, y decirlo es parte del contrato: {salud}"
    );
    assert_eq!(
        salud["telomerase_contributors"], 0,
        "nadie cedió su adaptador: {salud}"
    );
}

#[test]
fn un_intervalo_de_cero_se_rechaza_en_vez_de_arrancar_un_bucle_loco() {
    // Un `0` se interpretaría como «cada instante» y convertiría la tarea en una negación de
    // servicio contra los pares. Se rechaza al arrancar, con un mensaje que dice qué hacer.
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-cero",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
            "--mock-backend",
            "--no-guard",
            "--no-discovery",
            "--enable-telomerase",
            "--telomerase-interval-secs",
            "0",
        ])
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
        .expect("arrancar hecate-node");
    let salida = child.wait().expect("esperar al proceso");
    let mut error = String::new();
    if let Some(mut stderr) = child.stderr.take() {
        let _ = stderr.read_to_string(&mut error);
    }
    assert!(
        !salida.success(),
        "un intervalo de cero no puede arrancar un nodo"
    );
    assert!(
        error.contains("telomerase-interval-secs 0"),
        "el mensaje tiene que nombrar la bandera y el valor: {error}"
    );
}

#[test]
fn un_par_de_telomerasa_mal_formado_se_rechaza_al_arrancar() {
    // `--telomerase-peer` sin `=` sería un par sin nombre o sin dirección; en los dos casos la
    // ronda fallaría en cada tic sin decir por qué. Mejor no arrancar.
    let mut child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "serve",
            "--node-id",
            "nodo-mal",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
            "--mock-backend",
            "--no-guard",
            "--no-discovery",
            "--enable-telomerase",
            "--telomerase-peer",
            "sin-signo-igual",
        ])
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
        .expect("arrancar hecate-node");
    let salida = child.wait().expect("esperar al proceso");
    let mut error = String::new();
    if let Some(mut stderr) = child.stderr.take() {
        let _ = stderr.read_to_string(&mut error);
    }
    assert!(!salida.success(), "un par mal formado no puede arrancar");
    assert!(
        error.contains("telomerase-peer"),
        "el mensaje tiene que nombrar la bandera: {error}"
    );
}
