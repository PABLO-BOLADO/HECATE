//! El pipeline por capas, probado con el binario real.
//!
//! # La premisa del ticket era falsa
//!
//! El ticket de la `v3.0.0` pedía «conectar `plan_swarm` + `forward_levels`» porque «el ingress
//! no los encadena: arrancar el binario da un enrutador, no un pipeline».
//!
//! **El encadenamiento existe desde la `v0.4.0`**, y está en tres sitios:
//!
//! * `crates/core/mesh-worker-net/src/worker.rs:727` — tras ejecutar su fragmento, el worker
//!   consulta `routing[layer_end + 1]` y **reenvía** las activaciones al siguiente.
//! * `crates/core/mesh-orchestrator/src/lib.rs:478` (`rewire`) — construye esas tablas desde la
//!   ruta activa, indexadas por capa siguiente y no por nodo, para que un nodo que aparece dos
//!   veces en la cadena reenvíe bien en cada tramo.
//! * `crates/core/hecate-node/src/main.rs:459` (`parse_route`) — `serve --route L=host:port`
//!   configura el salto a mano, y la ayuda lo documenta en la línea 160.
//!
//! Lo que faltaba era **la prueba a nivel de binario**: la cadena estaba probada dentro del
//! orquestador (`lib.rs:903`, con dos nodos y traza `["a","b"]`) y ejecutada por `bench`, pero
//! nadie arrancaba tres `hecate-node serve` reales y comprobaba que una petición los atraviesa.
//! Este fichero lo hace, y añade la afirmación que de verdad importa: **repartir el modelo no
//! cambia el resultado**.
//!
//! # Lo que este fichero NO demuestra
//!
//! Que el pipeline sirva a un usuario. Un cliente HTTP con un prompt no puede usarlo: el
//! ingress manda texto a un backend LLM y nadie convierte texto en activaciones ni activaciones
//! en texto. Eso sigue sin existir y está escrito en `docs/architecture/pipeline.md` §4.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::too_many_lines)]

use std::net::SocketAddr;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use mesh_proto::{
    DataPlaneServer, LayerRange as ProtoRange, deterministic_activations, encode_activations,
};
use mesh_worker_net::{MockDataPlane, WorkerClient};
use tonic::transport::Server;

/// Filas y columnas de las activaciones de prueba. `d_model = 24` es el valor por omisión del
/// fragmento NCM, y el mock lo usa para validar la forma del payload.
const FILAS: u32 = 2;
const COLUMNAS: u32 = 24;
/// 12 capas repartidas en tres tramos de cuatro.
const CAPAS: u32 = 12;

/// Plano de datos simulado, en proceso.
struct Plano {
    endpoint: String,
    _tarea: tokio::task::JoinHandle<()>,
}

/// Arranca un `MockDataPlane` que sirve los rangos indicados y espera a que acepte conexiones.
///
/// El mock aplica una transformación **determinista** por capa, así que la salida del pipeline
/// es una función de la entrada y de qué nodo ejecutó cada tramo. Eso es lo que permite comparar
/// el reparto contra el monolito byte a byte.
async fn arrancar_plano(node_id: &str, rangos: &[(u32, u32)]) -> Plano {
    let port = mesh_worker_net::testing::free_port();
    let servicio = MockDataPlane::new(
        node_id,
        "ncm",
        rangos
            .iter()
            .map(|(first, last)| ProtoRange {
                first: *first,
                last: *last,
            })
            .collect(),
    );
    let address: SocketAddr = format!("127.0.0.1:{port}").parse().expect("direccion");
    let tarea = tokio::spawn(async move {
        let _ = Server::builder()
            .add_service(DataPlaneServer::new(servicio))
            .serve(address)
            .await;
    });
    esperar_escucha(address).await;
    Plano {
        endpoint: format!("http://127.0.0.1:{port}"),
        _tarea: tarea,
    }
}

/// Sondea hasta que el puerto acepta, o se rinde. Sin esto el test es una carrera entre el
/// `bind` del servidor y el primer `connect` del cliente.
async fn esperar_escucha(address: SocketAddr) {
    for _ in 0..200 {
        if tokio::net::TcpStream::connect(address).await.is_ok() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    panic!("el puerto {address} no aceptó conexiones");
}

/// Proceso `hecate-node serve` con limpieza garantizada aunque el test falle.
struct Nodo {
    child: Child,
    listen: SocketAddr,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Arranca un nodo real con su rango de capas y, si se indica, el salto a la capa siguiente.
async fn arrancar_nodo(
    node_id: &str,
    capas: (u32, u32),
    plano: &str,
    salto: Option<(u32, SocketAddr)>,
) -> Nodo {
    let port = mesh_worker_net::testing::free_port();
    let listen: SocketAddr = format!("127.0.0.1:{port}").parse().expect("direccion");
    let binario = env!("CARGO_BIN_EXE_hecate-node");
    let mut comando = Command::new(binario);
    comando
        .arg("serve")
        .arg("--node-id")
        .arg(node_id)
        .arg("--listen")
        .arg(listen.to_string())
        .arg("--layers")
        .arg(format!("{}-{}", capas.0, capas.1))
        .arg("--data-plane")
        .arg(plano)
        // El guardian de host (ADR 0002) pausa el nodo cuando la CPU del sistema pasa del 85 %.
        // En un `pre-push` la maquina esta compilando el workspace entero, asi que el guardian
        // dispara y el nodo contesta `nodo pausado`: el test fallaria por la carga del equipo y
        // no por el codigo. Se apaga aqui; su comportamiento tiene sus propias pruebas.
        .arg("--no-guard")
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    if let Some((capa, destino)) = salto {
        comando.arg("--route").arg(format!("{capa}={destino}"));
    }
    let child = comando.spawn().expect("arranca hecate-node serve");
    esperar_escucha(listen).await;
    Nodo { child, listen }
}

/// Envía una petición a la cabeza y devuelve la respuesta de la cadena.
async fn peticion(direccion: SocketAddr) -> mesh_worker_net::PipelineResponse {
    let (bytes, filas, columnas) =
        encode_activations(&deterministic_activations(FILAS, COLUMNAS)).expect("codifica");
    let cliente = WorkerClient::new(direccion, Duration::from_secs(10));
    cliente
        .forward(None, 0, bytes, filas, columnas)
        .await
        .expect("el pipeline responde")
}

/// Tres nodos, tres tramos, una petición. Es el objetivo original del proyecto en un test.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn una_peticion_atraviesa_los_tres_nodos_en_orden() {
    // Los planos de datos primero: los nodos los necesitan al arrancar.
    let planos = [("a", (0, 3)), ("b", (4, 7)), ("d", (8, 11))];
    let mut endpoints = Vec::new();
    for (node_id, rango) in &planos {
        endpoints.push(arrancar_plano(node_id, &[*rango]).await);
    }

    // Los nodos se arrancan de la cola a la cabeza: el que reenvía necesita que el destino ya
    // esté escuchando, o el primer salto se pierde.
    let nodo_d = arrancar_nodo("d", (8, 11), &endpoints[2].endpoint, None).await;
    let nodo_b = arrancar_nodo(
        "b",
        (4, 7),
        &endpoints[1].endpoint,
        Some((8, nodo_d.listen)),
    )
    .await;
    let nodo_a = arrancar_nodo(
        "a",
        (0, 3),
        &endpoints[0].endpoint,
        Some((4, nodo_b.listen)),
    )
    .await;

    let respuesta = peticion(nodo_a.listen).await;

    assert_eq!(
        respuesta.header.trace,
        vec!["a".to_owned(), "b".to_owned(), "d".to_owned()],
        "la peticion no atraveso los tres nodos en orden"
    );
    assert_eq!(
        respuesta.header.last_layer,
        Some(CAPAS - 1),
        "la cadena no llego a la ultima capa"
    );
    assert_eq!(respuesta.payload.len(), (FILAS * COLUMNAS * 4) as usize);
}

/// Repartir el modelo no puede cambiar lo que el modelo calcula.
///
/// Sin esta afirmación, una cadena que devuelve bytes del tamaño correcto pasaría la prueba de
/// arriba igual de bien que una que calcula lo que debe. Comparar contra el monolito es lo que
/// distingue «la petición viajó» de «la petición se computó».
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn el_pipeline_calcula_lo_mismo_que_un_solo_nodo() {
    // Repartido: tres tramos de cuatro capas.
    let planos = [("a", (0, 3)), ("b", (4, 7)), ("d", (8, 11))];
    let mut endpoints = Vec::new();
    for (node_id, rango) in &planos {
        endpoints.push(arrancar_plano(node_id, &[*rango]).await);
    }
    let nodo_d = arrancar_nodo("d", (8, 11), &endpoints[2].endpoint, None).await;
    let nodo_b = arrancar_nodo(
        "b",
        (4, 7),
        &endpoints[1].endpoint,
        Some((8, nodo_d.listen)),
    )
    .await;
    let nodo_a = arrancar_nodo(
        "a",
        (0, 3),
        &endpoints[0].endpoint,
        Some((4, nodo_b.listen)),
    )
    .await;
    let repartido = peticion(nodo_a.listen).await;

    // Monolitico: un nodo con las doce capas y sin salto.
    let plano_unico = arrancar_plano("mono", &[(0, CAPAS - 1)]).await;
    let nodo_mono = arrancar_nodo("mono", (0, CAPAS - 1), &plano_unico.endpoint, None).await;
    let entero = peticion(nodo_mono.listen).await;

    assert_eq!(
        repartido.payload, entero.payload,
        "el reparto por capas cambio el resultado: el pipeline no es equivalente al monolito"
    );
    assert_eq!(repartido.header.trace.len(), 3);
    assert_eq!(entero.header.trace, vec!["mono".to_owned()]);
}

/// Latencia de los dos caminos, medida y publicada — sin veredicto comprado.
///
/// El pipeline paga un salto de red por nodo, así que **es más lento** en loopback. Se mide y se
/// imprime; el test solo exige que las dos configuraciones respondan, porque una comparación de
/// latencias en loopback entre tres procesos y uno mide el andamio, no el diseño.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn la_latencia_del_pipeline_se_mide_y_se_publica() {
    let planos = [("a", (0, 3)), ("b", (4, 7)), ("d", (8, 11))];
    let mut endpoints = Vec::new();
    for (node_id, rango) in &planos {
        endpoints.push(arrancar_plano(node_id, &[*rango]).await);
    }
    let nodo_d = arrancar_nodo("d", (8, 11), &endpoints[2].endpoint, None).await;
    let nodo_b = arrancar_nodo(
        "b",
        (4, 7),
        &endpoints[1].endpoint,
        Some((8, nodo_d.listen)),
    )
    .await;
    let nodo_a = arrancar_nodo(
        "a",
        (0, 3),
        &endpoints[0].endpoint,
        Some((4, nodo_b.listen)),
    )
    .await;

    let plano_unico = arrancar_plano("mono", &[(0, CAPAS - 1)]).await;
    let nodo_mono = arrancar_nodo("mono", (0, CAPAS - 1), &plano_unico.endpoint, None).await;

    // Calentamiento: la primera petición paga el handshake y no representa nada.
    let _ = peticion(nodo_a.listen).await;
    let _ = peticion(nodo_mono.listen).await;

    let mut repartido = Vec::new();
    let mut entero = Vec::new();
    for _ in 0..20 {
        repartido.push(medir(nodo_a.listen).await);
        entero.push(medir(nodo_mono.listen).await);
    }
    repartido.sort_by(f64::total_cmp);
    entero.sort_by(f64::total_cmp);
    let p50_repartido = repartido[repartido.len() / 2];
    let p50_entero = entero[entero.len() / 2];
    println!(
        "latencia p50 · pipeline de 3 saltos {p50_repartido:.2} ms · nodo unico {p50_entero:.2} ms"
    );

    assert!(p50_repartido > 0.0 && p50_entero > 0.0);
}

/// Una petición cronometrada. La medición va aquí y no en el test para que el calentamiento y la
/// muestra sean la misma operación.
async fn medir(direccion: SocketAddr) -> f64 {
    let (bytes, filas, columnas) =
        encode_activations(&deterministic_activations(FILAS, COLUMNAS)).expect("codifica");
    let cliente = WorkerClient::new(direccion, Duration::from_secs(10));
    let arranque = Instant::now();
    let _ = cliente
        .forward(None, 0, bytes, filas, columnas)
        .await
        .expect("respuesta");
    arranque.elapsed().as_secs_f64() * 1000.0
}
