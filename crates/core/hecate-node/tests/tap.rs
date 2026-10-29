//! El tap de conocimiento, probado con dos nodos reales y su fichero en disco.
//!
//! # Qué se comprueba, y por qué así
//!
//! Un tap que sólo se prueba con un mock de la escritura demuestra que se llamó a una función, no
//! que el conjunto de datos exista. Aquí se arrancan **dos** `hecate-node serve` con su ingress
//! HTTP, se envían diez peticiones al primero, y se lee el fichero del tap desde el sistema de
//! ficheros. Si el fichero tiene diez líneas, la cadena entera funciona: el enrutado eligió al par,
//! el par contestó, y la respuesta quedó registrada.
//!
//! # Cómo se fuerza a que la petición vaya al par
//!
//! Las dos instancias son `--mock-backend`, así que las dos podrían contestar en local. Lo que
//! decide es el **modelo**: la petición lleva `model_id` del modelo del par, y el experto local
//! —que sirve otro modelo— queda fuera por el filtro de skill. Sin ese detalle, el nodo contestaría
//! solo y el tap se quedaría vacío por una razón que no tiene nada que ver con el tap.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// Un `hecate-node serve` con limpieza garantizada aunque el test falle.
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

/// Arranca un nodo con ingress HTTP. `extra` son las banderas propias de cada caso.
async fn arrancar(node_id: &str, modelo: &str, extra: &[&str]) -> Nodo {
    let puerto = mesh_worker_net::testing::free_port();
    let listen: SocketAddr = format!("127.0.0.1:{puerto}").parse().expect("direccion");
    let puerto_ingress = mesh_worker_net::testing::free_port();
    let ingress: SocketAddr = format!("127.0.0.1:{puerto_ingress}")
        .parse()
        .expect("direccion del ingress");

    let binario = env!("CARGO_BIN_EXE_hecate-node");
    let mut comando = Command::new(binario);
    comando
        .arg("serve")
        .arg("--node-id")
        .arg(node_id)
        .arg("--model")
        .arg(modelo)
        .arg("--listen")
        .arg(listen.to_string())
        .arg("--ingress")
        .arg(ingress.to_string())
        // `serve` exige `--layers` aunque sólo se usen las completions: el rango describe qué
        // fragmento del modelo sirve este proceso. Se declara el modelo entero porque las dos
        // instancias son de un solo nodo.
        .arg("--layers")
        .arg("0-11")
        .arg("--mock-backend")
        // El guardián de host (ADR 0002) pausa el nodo cuando la CPU del sistema sube; en un
        // `pre-push` la máquina está compilando y el nodo contestaría «nodo pausado».
        .arg("--no-guard")
        // Sin anuncio por mDNS: el par se declara a mano y un anuncio real podría meter más
        // pares en el registro y cambiar a quién se enruta.
        .arg("--no-discovery")
        .args(extra)
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    let child = comando.spawn().expect("arranca hecate-node serve");
    esperar_escucha(ingress).await;
    Nodo { child, ingress }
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

/// Una petición HTTP/1.1 a pelo. Devuelve `(estado, cabeceras, cuerpo)`.
///
/// Se escribe el cliente en vez de añadir una dependencia HTTP: el test tiene que hablar
/// exactamente lo que habla el servidor, y el servidor de este repositorio es HTTP/1.1 con
/// `Content-Length`. Una lectura con plazo evita que el test se cuelgue si el nodo no contesta, que
/// es peor que fallar.
async fn pedir(
    direccion: SocketAddr,
    metodo: &str,
    ruta: &str,
    cuerpo: Option<&str>,
) -> (u16, String, String) {
    let mut flujo = tokio::net::TcpStream::connect(direccion)
        .await
        .expect("conecta al ingress");
    let cuerpo = cuerpo.unwrap_or("");
    let peticion = format!(
        "{metodo} {ruta} HTTP/1.1\r\nHost: {direccion}\r\nContent-Length: {}\r\n\
         Content-Type: application/json\r\nConnection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    flujo
        .write_all(peticion.as_bytes())
        .await
        .expect("escribe la peticion");

    let mut buffer = Vec::new();
    let mut trozo = [0u8; 8192];
    loop {
        let leido = tokio::time::timeout(Duration::from_secs(10), flujo.read(&mut trozo))
            .await
            .expect("el nodo contesto en 10 s")
            .expect("lee la respuesta");
        if leido == 0 {
            break;
        }
        buffer.extend_from_slice(&trozo[..leido]);
    }
    let texto = String::from_utf8_lossy(&buffer).into_owned();
    let (cabeceras, cuerpo) = texto.split_once("\r\n\r\n").unwrap_or((&texto, ""));
    let estado: u16 = cabeceras
        .split_whitespace()
        .nth(1)
        .and_then(|codigo| codigo.parse().ok())
        .unwrap_or(0);
    (estado, cabeceras.to_owned(), cuerpo.to_owned())
}

/// Arranca el par y el nodo con tap; devuelve `(par, nodo, ruta_del_tap)`.
async fn montar(directorio: &Path) -> (Nodo, Nodo, PathBuf) {
    let par = arrancar("nodo-b", "ncm-remoto", &[]).await;
    let ruta = directorio.join("tap.jsonl");
    let semilla = format!("nodo-b=http://{},ncm-remoto", par.ingress);
    let nodo = arrancar(
        "nodo-a",
        "ncm-chat",
        &[
            "--tap",
            ruta.to_str().expect("ruta utf-8"),
            "--ingress-seed",
            &semilla,
        ],
    )
    .await;
    (par, nodo, ruta)
}

fn directorio(nombre: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("hecate-tap-{nombre}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("crea el directorio del test");
    dir
}

/// Diez peticiones al nodo con tap dejan diez líneas en el fichero.
///
/// Además se comprueba que la respuesta vino del par (`forwarded: true`): sin eso, el test pasaría
/// con un tap que registra respuestas locales, que no es lo que el tap mide.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn diez_consultas_al_par_dejan_diez_lineas_en_el_tap() {
    let dir = directorio("diez");
    let (_par, nodo, ruta) = montar(&dir).await;

    for i in 0..10 {
        let cuerpo = format!("{{\"prompt\":\"pregunta {i}\",\"model_id\":\"ncm-remoto\"}}");
        let (estado, _, respuesta) =
            pedir(nodo.ingress, "POST", "/v1/completions", Some(&cuerpo)).await;
        assert_eq!(estado, 200, "la peticion {i} no respondio 200: {respuesta}");
        let valor: serde_json::Value = serde_json::from_str(&respuesta).expect("JSON de respuesta");
        assert_eq!(
            valor["forwarded"],
            serde_json::Value::Bool(true),
            "la peticion {i} se contesto en local, asi que no hubo consulta al par que tapar: \
             {respuesta}"
        );
    }

    let lineas = std::fs::read_to_string(&ruta).expect("el tap existe");
    let lineas: Vec<&str> = lineas.lines().filter(|l| !l.trim().is_empty()).collect();
    assert_eq!(
        lineas.len(),
        10,
        "el tap tiene que tener diez lineas: {lineas:#?}"
    );

    // La primera entrada tiene que describir la primera consulta, y el par tiene que estar
    // identificado: sin `source_node` el conjunto de datos no sirve para saber quién contestó.
    let primera: serde_json::Value =
        serde_json::from_str(lineas[0]).expect("cada linea es un objeto JSON");
    assert_eq!(primera["prompt"], serde_json::json!("pregunta 0"));
    assert_eq!(primera["source_node"], serde_json::json!("nodo-b"));
    assert_eq!(primera["routed_node"], serde_json::json!("nodo-a"));
    assert!(
        primera["response"].as_str().is_some_and(|t| !t.is_empty()),
        "la respuesta registrada no puede estar vacia: {primera}"
    );
    assert!(
        primera["quality_score"].is_number(),
        "cada entrada lleva la nota del juez: {primera}"
    );
    assert!(
        primera["timestamp"]
            .as_str()
            .is_some_and(|t| t.ends_with('Z') && t.len() >= 20),
        "la marca de tiempo tiene que ser RFC 3339 en UTC: {primera}"
    );

    let _ = std::fs::remove_dir_all(&dir);
}

/// `?limit=N` devuelve las `N` más recientes, y `format=json` las devuelve como array.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn el_endpoint_de_exportacion_respeta_limit_y_formato() {
    let dir = directorio("export");
    let (_par, nodo, _ruta) = montar(&dir).await;

    for i in 0..10 {
        let cuerpo = format!("{{\"prompt\":\"pregunta {i}\",\"model_id\":\"ncm-remoto\"}}");
        let (estado, _, _) = pedir(nodo.ingress, "POST", "/v1/completions", Some(&cuerpo)).await;
        assert_eq!(estado, 200);
    }

    // Por omisión, NDJSON y todas las entradas.
    let (estado, cabeceras, cuerpo) = pedir(nodo.ingress, "GET", "/v1/tap/export", None).await;
    assert_eq!(estado, 200, "el export tiene que responder: {cuerpo}");
    assert!(
        cabeceras.to_lowercase().contains("ndjson"),
        "el formato por omision es NDJSON y hay que decirlo en la cabecera: {cabeceras}"
    );
    assert_eq!(cuerpo.lines().filter(|l| !l.trim().is_empty()).count(), 10);

    // `limit=5` deja las cinco más recientes, no las cinco primeras.
    let (estado, _, cuerpo) = pedir(nodo.ingress, "GET", "/v1/tap/export?limit=5", None).await;
    assert_eq!(estado, 200);
    let lineas: Vec<&str> = cuerpo.lines().filter(|l| !l.trim().is_empty()).collect();
    assert_eq!(lineas.len(), 5, "limit=5 sobre diez entradas");
    let primera: serde_json::Value = serde_json::from_str(lineas[0]).expect("JSON");
    assert_eq!(
        primera["prompt"],
        serde_json::json!("pregunta 5"),
        "limit devuelve las MAS RECIENTES, y la primera de ellas es la sexta peticion"
    );

    // `format=json` devuelve un array, que es lo que un script espera poder cargar de una vez.
    let (estado, cabeceras, cuerpo) = pedir(
        nodo.ingress,
        "GET",
        "/v1/tap/export?format=json&limit=3",
        None,
    )
    .await;
    assert_eq!(estado, 200);
    assert!(
        cabeceras.to_lowercase().contains("application/json"),
        "format=json tiene que anunciar JSON: {cabeceras}"
    );
    let valor: serde_json::Value = serde_json::from_str(&cuerpo).expect("array JSON");
    assert_eq!(valor.as_array().map(Vec::len), Some(3), "limit=3: {cuerpo}");
    assert_eq!(valor[0]["prompt"], serde_json::json!("pregunta 7"));

    let _ = std::fs::remove_dir_all(&dir);
}

/// Un formato que no existe es un `400` que dice cuáles existen.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn un_formato_desconocido_es_400_y_enumera_los_validos() {
    let dir = directorio("formato");
    let (_par, nodo, _ruta) = montar(&dir).await;
    let (estado, _, cuerpo) = pedir(nodo.ingress, "GET", "/v1/tap/export?format=csv", None).await;
    assert_eq!(
        estado, 400,
        "un formato desconocido no puede ser 200: {cuerpo}"
    );
    assert!(
        cuerpo.contains("jsonl"),
        "el error enumera los validos: {cuerpo}"
    );
    assert!(
        cuerpo.contains("json"),
        "el error enumera los validos: {cuerpo}"
    );
    let _ = std::fs::remove_dir_all(&dir);
}

/// Sin `--tap`, el endpoint dice la verdad: `404` y el motivo.
///
/// Es la mitad que se olvida. Un endpoint que devuelve `[]` cuando no hay tap hace creer que el tap
/// existe y está vacío, y eso manda al operador a buscar el problema en el sitio equivocado.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn sin_tap_el_endpoint_es_404_y_dice_por_que() {
    let nodo = arrancar("nodo-sin-tap", "ncm-chat", &[]).await;
    let (estado, _, cuerpo) = pedir(nodo.ingress, "GET", "/v1/tap/export", None).await;
    assert_eq!(estado, 404, "sin --tap no hay nada que exportar: {cuerpo}");
    assert!(
        cuerpo.contains("--tap"),
        "el 404 tiene que decir como se enciende: {cuerpo}"
    );

    // Y `/health` lo declara, para que no haya que adivinarlo.
    let (estado, _, cuerpo) = pedir(nodo.ingress, "GET", "/health", None).await;
    assert_eq!(estado, 200);
    let salud: serde_json::Value = serde_json::from_str(&cuerpo).expect("JSON de salud");
    assert_eq!(salud["tap_enabled"], serde_json::Value::Bool(false));
}

/// Un tap encendido se declara en `/health` con su ruta y su recuento.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn el_health_publica_el_tap_encendido_y_su_recuento() {
    let dir = directorio("health");
    let (_par, nodo, _ruta) = montar(&dir).await;
    let (_, _, cuerpo) = pedir(nodo.ingress, "GET", "/health", None).await;
    let salud: serde_json::Value = serde_json::from_str(&cuerpo).expect("JSON de salud");
    assert_eq!(salud["tap_enabled"], serde_json::Value::Bool(true));
    assert!(
        salud["tap_path"]
            .as_str()
            .is_some_and(|p| p.contains("tap.jsonl")),
        "el health publica donde escribe: {salud}"
    );

    let cuerpo = "{\"prompt\":\"una\",\"model_id\":\"ncm-remoto\"}";
    let (estado, _, _) = pedir(nodo.ingress, "POST", "/v1/completions", Some(cuerpo)).await;
    assert_eq!(estado, 200);
    let (_, _, cuerpo) = pedir(nodo.ingress, "GET", "/health", None).await;
    let salud: serde_json::Value = serde_json::from_str(&cuerpo).expect("JSON de salud");
    assert_eq!(
        salud["tap_entries"],
        serde_json::json!(1),
        "el recuento tiene que subir con la consulta: {salud}"
    );
    assert_eq!(
        salud["tap_dropped"],
        serde_json::json!(0),
        "no se puede perder ninguna entrada: {salud}"
    );
    let _ = std::fs::remove_dir_all(&dir);
}
