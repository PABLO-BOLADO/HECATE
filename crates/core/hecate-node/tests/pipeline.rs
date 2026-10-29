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

impl Nodo {
    /// Mata el proceso y espera a que el sistema cierre el puerto.
    ///
    /// `kill` devuelve en cuanto la señal sale; el socket sigue aceptando unos milisegundos más,
    /// así que el `wait` de aquí y el `esperar_caida` del test son la mitad del experimento: sin
    /// ellos el fallo que se mide podría ser el de un nodo que aún respira.
    fn matar(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }

    /// `true` si el proceso sigue vivo.
    ///
    /// Es la comprobación directa: `try_wait` devuelve `Ok(None)` mientras el hijo corre. Sondear
    /// su `/health` por HTTP obligaría a levantar también `--ingress`, que es **otra puerta**
    /// (puerto distinto del `--listen`), y un segundo puerto por nodo triplica las piezas que
    /// pueden fallar en un test que no va de HTTP.
    fn sigue_vivo(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }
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
    let saltos: Vec<(u32, SocketAddr)> = salto.into_iter().collect();
    arrancar_nodo_con_rutas(node_id, capas, plano, &saltos).await
}

/// Igual que [`arrancar_nodo`], pero con **varios** saltos, incluidos varios para la misma capa.
///
/// Repetir la capa es cómo se declara una alternativa: la primera es la que se prueba primero y
/// las siguientes sólo entran si la anterior no contesta. Es la opción B2 del ADR 0022 vista desde
/// la línea de órdenes.
async fn arrancar_nodo_con_rutas(
    node_id: &str,
    capas: (u32, u32),
    plano: &str,
    saltos: &[(u32, SocketAddr)],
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
    for (capa, destino) in saltos {
        comando.arg("--route").arg(format!("{capa}={destino}"));
    }
    let child = comando.spawn().expect("arranca hecate-node serve");
    esperar_escucha(listen).await;
    Nodo { child, listen }
}

/// Envía una petición a la cabeza y devuelve la respuesta de la cadena.
async fn peticion(direccion: SocketAddr) -> mesh_worker_net::PipelineResponse {
    peticion_desde(direccion, 0).await
}

/// Pide la cadena **empezando en `capa`**.
///
/// Hace falta para preguntarle a un nodo del medio o de la cola por lo suyo: un nodo que sirve
/// las capas 8-11 rechaza una petición en la capa 0 con «no puede empezar en la capa 0», que es
/// exactamente lo que debe hacer.
async fn peticion_desde(direccion: SocketAddr, capa: u32) -> mesh_worker_net::PipelineResponse {
    let (bytes, filas, columnas) =
        encode_activations(&deterministic_activations(FILAS, COLUMNAS)).expect("codifica");
    let cliente = WorkerClient::new(direccion, Duration::from_secs(10));
    cliente
        .forward(None, capa, bytes, filas, columnas)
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

/// Igual que [`peticion`] pero devuelve el fallo en vez de entrar en pánico.
async fn enviar(direccion: SocketAddr) -> Result<mesh_worker_net::PipelineResponse, String> {
    let (bytes, filas, columnas) =
        encode_activations(&deterministic_activations(FILAS, COLUMNAS)).expect("codifica");
    let cliente = WorkerClient::new(direccion, Duration::from_secs(10));
    cliente
        .forward(None, 0, bytes, filas, columnas)
        .await
        .map_err(|error| error.to_string())
}

/// Sondea hasta que el puerto **deja** de aceptar.
async fn esperar_caida(address: SocketAddr) {
    for _ in 0..200 {
        if tokio::net::TcpStream::connect(address).await.is_err() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    panic!("el puerto {address} siguio aceptando conexiones tras matar el nodo");
}

/// El nodo del medio cae: la cadena deja de servir, los extremos no se caen.
///
/// # La premisa del ticket era falsa
///
/// El ticket pedía «matar el nodo 2 y verificar que 1 y 3 siguen respondiendo **con menos
/// capacidad** usando `redundancy_map`». Eso describe un failover **en el salto**, y el salto no
/// tiene ninguno.
///
/// * `crates/core/mesh-worker-net/src/worker.rs:88` — la tabla de reenvío es
///   `BTreeMap<u32, SocketAddr>`: **una dirección por capa**, sin alternativas que elegir.
/// * `worker.rs:727` — tras ejecutar su fragmento, el worker hace `routing.get(&(layer_end + 1))`
///   y reenvía a lo que haya. No hay segunda opción que probar.
/// * `worker.rs:741` — el `timeout` del salto devuelve `WorkerError::Peer`, y no hay `retry`:
///   la petición termina en error.
///
/// El failover **sí existe**, pero en el otro plano: `mesh-router/src/route.rs:188` reconstruye
/// la ruta usando `redundancy_map` y `mesh-orchestrator/src/lib.rs:677` (`handle_failure`) lo
/// invoca desde el bucle de monitorización. Es una acción del **plano de control**, disparada por
/// un sondeo de salud, y **no rescata una petición ya en vuelo**: cuando el orquestador repara la
/// ruta, la petición que chocó con el nodo muerto ya contestó error.
///
/// Así que lo que se puede medir —y lo que mide este test— es la verdad incómoda: la cadena es
/// una **cadena**, y un salto es un punto único de fallo. Se publica porque callarlo sería vender
/// una tolerancia que el código no tiene.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn matar_el_nodo_del_medio_corta_la_cadena_pero_los_extremos_siguen_vivos() {
    let planos = [("a", (0, 3)), ("b", (4, 7)), ("d", (8, 11))];
    let mut endpoints = Vec::new();
    for (node_id, rango) in &planos {
        endpoints.push(arrancar_plano(node_id, &[*rango]).await);
    }

    let mut nodo_d = arrancar_nodo("d", (8, 11), &endpoints[2].endpoint, None).await;
    let mut nodo_b = arrancar_nodo(
        "b",
        (4, 7),
        &endpoints[1].endpoint,
        Some((8, nodo_d.listen)),
    )
    .await;
    let mut nodo_a = arrancar_nodo(
        "a",
        (0, 3),
        &endpoints[0].endpoint,
        Some((4, nodo_b.listen)),
    )
    .await;

    // Antes: la cadena entera sirve.
    let antes = peticion(nodo_a.listen).await;
    assert_eq!(
        antes.header.trace,
        vec!["a".to_owned(), "b".to_owned(), "d".to_owned()],
        "la cadena no estaba entera antes de matar nada: la comparacion no valdria"
    );

    // Se mata el del medio y se espera a que el puerto de verdad cierre.
    nodo_b.matar();
    esperar_caida(nodo_b.listen).await;

    // El fallo es de la cadena, no de los procesos: los dos extremos siguen vivos. Se mira el
    // proceso y no su `/health` porque `--listen` es el plano de trabajo, no HTTP: sondearlo
    // devuelve un cierre sin respuesta, y el ingress HTTP (`--ingress`) es otro puerto.
    println!(
        "tras la caida: cabeza viva = {}, cola viva = {}",
        nodo_a.sigue_vivo(),
        nodo_d.sigue_vivo()
    );
    assert!(
        nodo_a.sigue_vivo(),
        "la cabeza murio con el nodo del medio: el fallo se propago al proceso"
    );
    assert!(
        nodo_d.sigue_vivo(),
        "la cola murio con el nodo del medio: el fallo se propago al proceso"
    );

    // Después: la cabeza ya no puede completar la peticion.
    //
    // Se mide tres veces porque una sola medida no distingue «el fallo cuesta esto» de «el primer
    // intento paga el cierre del flujo que el pool tenia abierto con el nodo muerto». Los numeros
    // dicen que se paga siempre: 2048 / 2063 / 2048 ms. El coste no es el `kill`, es otra cosa, y
    // esa otra cosa no esta identificada — ver `docs/benchmarks/pipeline-failover.md`.
    let mut tardanzas = Vec::new();
    let mut error = String::new();
    for _ in 0..3 {
        let arranque = Instant::now();
        match enviar(nodo_a.listen).await {
            Ok(_) => panic!(
                "la cadena sirvio con el nodo del medio muerto: hay failover en el salto y este \
                 test ya no describe el codigo — reescribirlo antes de publicarlo"
            ),
            Err(fallo) => error = fallo,
        }
        tardanzas.push(arranque.elapsed().as_secs_f64() * 1000.0);
    }
    println!(
        "cadena rota tras matar el nodo del medio: {} ms (intentos sucesivos) · error: {error}",
        tardanzas
            .iter()
            .map(|ms| format!("{ms:.1}"))
            .collect::<Vec<_>>()
            .join(" / ")
    );
    // El fallo no se abarata con los intentos: si algun dia el tercero fuese ordenes de magnitud
    // mas rapido, seria porque el primero paga algo que los demas no, y entonces la cifra
    // publicada seria la del primero — es decir, la equivocada para describir el estado estable.
    let primero = tardanzas[0];
    assert!(
        tardanzas.iter().all(|ms| (ms - primero).abs() < 500.0),
        "los intentos no cuestan lo mismo ({tardanzas:?}): revisar la afirmacion del documento \
         antes de publicarla"
    );
    assert!(
        primero > 1.0,
        "la cadena fallo en {primero:.3} ms: se esperaba que el fallo costase un plazo, no un \
         rechazo inmediato"
    );

    // «Menos capacidad» en el unico sentido que el codigo sostiene: la cola, preguntada
    // directamente por sus capas, sigue computando. Lo que se perdio es el tramo 4-7 y, con el,
    // la cadena; no el nodo. El payload no puede compararse con el de la cadena entera —es otro
    // punto de partida—, solo su tamano y su traza.
    let cola_sola = peticion_desde(nodo_d.listen, 8).await;
    assert_eq!(
        cola_sola.header.trace,
        vec!["d".to_owned()],
        "la cola no se sirve a si misma tras la caida del medio"
    );
    assert_eq!(
        cola_sola.header.last_layer,
        Some(11),
        "la cola no llego a su ultima capa tras la caida del medio"
    );
    assert_eq!(
        cola_sola.payload.len(),
        (FILAS * COLUMNAS * 4) as usize,
        "la cola devolvio un payload de otro tamano"
    );
}

// ============================================================================
// B2 del ADR 0022: un salto con alternativas deja de ser punto único de fallo
// ============================================================================

/// Matar el nodo del medio **no** rompe la cadena si el plano de control declaró alternativa.
///
/// Es la prueba que faltaba desde la `v3.1.0`. El test hermano de arriba documenta el fallo —la
/// cadena se rompe y el nodo del medio es un punto único— y éste documenta la corrección: la misma
/// topología, el mismo `kill`, y la petición llega al final por la ruta alternativa.
///
/// La diferencia entre los dos tests no está en el código del worker, está en **una línea de
/// `--route`**: `4=<b>` frente a `4=<b> 4=<c>`. Eso es exactamente la opción B2 del ADR —la lista
/// la construye el plano de control y el worker sólo la recorre— y por eso el test se escribe
/// como se escribe.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn matar_el_nodo_del_medio_no_rompe_la_cadena_si_hay_alternativa_declarada() {
    // Cuatro nodos: la cadena primaria es a -> b -> e, y `c` es la **réplica** del tramo 4-11 que
    // el plan de reparto declararía por capa. Se entra en `c` por la capa 4 y sirve de una vez
    // hasta la 11, así que el nodo alternativo es el que cubre el hueco entero, no medio hueco.
    let planos = [("a", (0, 3)), ("b", (4, 7)), ("c", (4, 11)), ("e", (8, 11))];
    let mut endpoints = Vec::new();
    for (node_id, rango) in &planos {
        endpoints.push(arrancar_plano(node_id, &[*rango]).await);
    }

    let nodo_e = arrancar_nodo("e", (8, 11), &endpoints[3].endpoint, None).await;
    let nodo_c = arrancar_nodo("c", (4, 11), &endpoints[2].endpoint, None).await;
    let nodo_b = arrancar_nodo(
        "b",
        (4, 7),
        &endpoints[1].endpoint,
        Some((8, nodo_e.listen)),
    )
    .await;
    let nodo_a = arrancar_nodo_con_rutas(
        "a",
        (0, 3),
        &endpoints[0].endpoint,
        &[(4, nodo_b.listen), (4, nodo_c.listen)],
    )
    .await;

    // Con todos vivos se toma el camino primario: la primera alternativa de la lista manda.
    let antes = peticion(nodo_a.listen).await;
    assert_eq!(
        antes.header.trace,
        vec!["a".to_owned(), "b".to_owned(), "e".to_owned()],
        "sin fallo, la cadena tiene que usar la ruta primaria, no la alternativa"
    );
    assert_eq!(antes.header.last_layer, Some(CAPAS - 1));

    let mut nodo_b = nodo_b;
    nodo_b.matar();
    esperar_caida(nodo_b.listen).await;

    let despues = peticion(nodo_a.listen).await;
    assert_eq!(
        despues.header.trace,
        vec!["a".to_owned(), "c".to_owned()],
        "la petición no reencaminó al nodo del medio muerto: el salto volvió a ser un SPOF"
    );
    assert_eq!(
        despues.header.last_layer,
        Some(CAPAS - 1),
        "la ruta alternativa no llegó a la última capa"
    );
    assert_eq!(
        despues.payload.len(),
        (FILAS * COLUMNAS * 4) as usize,
        "la ruta alternativa devolvió un payload de otro tamaño"
    );
}

/// Si **todas** las alternativas están muertas, el error nombra cada una.
///
/// Un error que sólo dijera «el par falló» obligaría a adivinar qué se intentó. Aquí se comprueba
/// que el mensaje lleva la capa y las dos direcciones, que es lo que convierte un fallo en algo
/// diagnosticable.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn sin_ninguna_alternativa_viva_el_error_dice_cuantas_se_probaron() {
    // Dos direcciones donde nadie escucha: el puerto se pide y se libera.
    let muerta_uno: SocketAddr = format!("127.0.0.1:{}", mesh_worker_net::testing::free_port())
        .parse()
        .expect("direccion");
    let muerta_dos: SocketAddr = format!("127.0.0.1:{}", mesh_worker_net::testing::free_port())
        .parse()
        .expect("direccion");

    let plano = arrancar_plano("z", &[(0, 3)]).await;
    let nodo = arrancar_nodo_con_rutas(
        "z",
        (0, 3),
        &plano.endpoint,
        &[(4, muerta_uno), (4, muerta_dos)],
    )
    .await;

    let (bytes, filas, columnas) =
        encode_activations(&deterministic_activations(FILAS, COLUMNAS)).expect("codifica");
    let cliente = WorkerClient::new(nodo.listen, Duration::from_secs(10));
    let error = cliente
        .forward(None, 0, bytes, filas, columnas)
        .await
        .expect_err("ninguna alternativa está viva: la petición tiene que fallar");

    let texto = format!("{error}");
    assert!(
        texto.contains("sin ruta para la capa 4"),
        "el error tiene que decir qué capa no se pudo alcanzar: {texto}"
    );
    assert!(
        texto.contains(&muerta_uno.to_string()) && texto.contains(&muerta_dos.to_string()),
        "el error tiene que nombrar las dos direcciones probadas: {texto}"
    );
}
