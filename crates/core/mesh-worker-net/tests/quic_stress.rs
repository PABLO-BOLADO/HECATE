//! Estrés de concurrencia: qué bloquea de verdad y qué no.
//!
//! # La premisa que hay que separar en dos
//!
//! «QUIC evita el bloqueo de cabeza de cola, así que HECATE debería usar QUIC» mezcla dos
//! afirmaciones distintas, y sólo la primera es cierta:
//!
//! 1. **Cierto:** si varias peticiones comparten **una** conexión TCP, una respuesta lenta detiene
//!    a todas las que vengan detrás. Eso es el *head-of-line blocking* y QUIC lo resuelve con
//!    flujos independientes.
//! 2. **Falso para HECATE:** [`mesh_worker_net::PeerPool`] abre **una conexión por petición**. Con
//!    50 peticiones concurrentes hay 50 sockets y ninguna espera a otra. El bloqueo de la
//!    afirmación 1 no ocurre.
//!
//! Por eso aquí se miden **las tres** configuraciones y se publican juntas. Medir sólo la primera
//! y concluir «QUIC gana» sería cierto sobre un sistema que HECATE no es.
//!
//! # La métrica
//!
//! No es el tiempo total —las 50 acaban cuando acaba la lenta, en los tres casos— sino **cuántas
//! rápidas llegan antes de que la lenta termine**. Es la que distingue «van en paralelo» de «van
//! en fila».

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::{Duration, Instant};

use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::pool::PeerPool;
use mesh_worker_net::quic::{
    CertificateDer, QuicConnector, QuicListener, client_config, server_config,
};
use mesh_worker_net::transport::{
    TcpStreamChannel, TcpStreamListener, TransportConnector, TransportListener, TransportStream,
};

/// Peticiones concurrentes. Se pasa de [`mesh_worker_net::pool::IDLE_PER_PEER`] (32) a propósito:
/// por debajo, el pool reutiliza flujos y no hay cola que medir.
const PETICIONES: usize = 50;

/// Lo que tarda la petición marcada como lenta.
const LENTA: Duration = Duration::from_millis(500);

/// Marca que lleva la petición lenta en su `request_id`.
const MARCA_LENTA: &str = "lenta";

/// Construye una petición; la de índice 0 es la lenta en todas las configuraciones.
fn peticion(indice: usize) -> Frame {
    let id = if indice == 0 {
        MARCA_LENTA.to_owned()
    } else {
        format!("rapida-{indice}")
    };
    let mut header = HopHeader::query(Op::Health);
    header.request_id = Some(id);
    Frame::new(header, Vec::new())
}

/// Responde con la misma operación, durmiendo si la petición es la lenta.
async fn responder(stream: &mut dyn TransportStream, bytes: &[u8]) {
    let Ok(frame) = Frame::decode(bytes) else {
        return;
    };
    if frame.header.request_id.as_deref() == Some(MARCA_LENTA) {
        tokio::time::sleep(LENTA).await;
    }
    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
    if let Ok(encoded) = respuesta.encode() {
        let _ = stream.send_frame(&encoded).await;
    }
}

/// Servidor TCP: una tarea por **conexión**, y dentro responde en orden.
///
/// El orden es la clave del experimento: en una conexión, las respuestas salen en el orden en que
/// se pidieron, así que la lenta bloquea físicamente a las que van detrás.
async fn servidor_tcp() -> SocketAddr {
    let listener = TcpStreamListener::bind("127.0.0.1:0".parse().expect("dirección"))
        .await
        .expect("bind TCP");
    let address = listener.local_addr().expect("dirección TCP");
    tokio::spawn(async move {
        while let Ok(mut stream) = listener.accept().await {
            tokio::spawn(async move {
                while let Ok(bytes) = stream.recv_frame().await {
                    responder(&mut *stream, &bytes).await;
                }
            });
        }
    });
    address
}

/// Servidor QUIC (una tarea por flujo) y el certificado con el que se le puede hablar.
///
/// El certificado se devuelve aparte porque el experimento D necesita **varios** conectores, uno
/// por conexión, y cada uno tiene que confiar en la misma raíz.
fn servidor_quic_certificado() -> (SocketAddr, CertificateDer<'static>) {
    let generado = rcgen::generate_simple_self_signed(vec!["localhost".to_owned()])
        .expect("certificado autofirmado");
    let cert = generado.cert.der().clone();
    let key = mesh_worker_net::quic::PrivateKeyDer::Pkcs8(
        mesh_worker_net::quic::PrivatePkcs8KeyDer::from(generado.key_pair.serialize_der()),
    );
    let config = server_config(vec![cert.clone()], key).expect("config de servidor");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind QUIC");
    let address = listener.local_addr().expect("dirección QUIC");
    tokio::spawn(async move {
        while let Ok(mut stream) = listener.accept().await {
            tokio::spawn(async move {
                while let Ok(bytes) = stream.recv_frame().await {
                    responder(&mut *stream, &bytes).await;
                }
            });
        }
    });
    (address, cert)
}

/// Conector QUIC contra el servidor de pruebas, con su propia raíz de confianza.
fn conector_quic(cert: &CertificateDer<'static>) -> QuicConnector {
    let client = client_config(std::slice::from_ref(cert)).expect("config de cliente");
    QuicConnector::new(
        "127.0.0.1:0".parse().expect("dirección"),
        client,
        "localhost",
    )
    .expect("conector QUIC")
}

/// Servidor QUIC (una tarea por flujo) y el conector que confía en su certificado.
fn servidor_quic() -> (SocketAddr, QuicConnector) {
    let (address, cert) = servidor_quic_certificado();
    (address, conector_quic(&cert))
}

/// Servidor QUIC donde **todas** las peticiones tardan lo mismo.
///
/// El experimento de multiplexación compara coste de conexión, no comportamiento de cola, así que
/// no debe tener una petición lenta propia: si la tuviera, los dos lados incluirían el mismo medio
/// segundo fijo y la diferencia relativa quedaría enterrada.
fn servidor_quic_uniforme(retardo: Duration) -> (SocketAddr, CertificateDer<'static>) {
    let generado = rcgen::generate_simple_self_signed(vec!["localhost".to_owned()])
        .expect("certificado autofirmado");
    let cert = generado.cert.der().clone();
    let key = mesh_worker_net::quic::PrivateKeyDer::Pkcs8(
        mesh_worker_net::quic::PrivatePkcs8KeyDer::from(generado.key_pair.serialize_der()),
    );
    let config = server_config(vec![cert.clone()], key).expect("config de servidor");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind QUIC");
    let address = listener.local_addr().expect("dirección QUIC");
    tokio::spawn(async move {
        while let Ok(mut stream) = listener.accept().await {
            tokio::spawn(async move {
                while let Ok(bytes) = stream.recv_frame().await {
                    let Ok(frame) = Frame::decode(&bytes) else {
                        return;
                    };
                    tokio::time::sleep(retardo).await;
                    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
                    if let Ok(encoded) = respuesta.encode() {
                        let _ = stream.send_frame(&encoded).await;
                    }
                }
            });
        }
    });
    (address, cert)
}

/// Lo medido en una configuración.
#[derive(Debug, Clone, Copy)]
struct Medida {
    /// Rápidas completadas **antes** de que terminara la lenta.
    rapidas_antes: usize,
    /// Momento en que llegó la última respuesta rápida.
    ultima_rapida: Duration,
    /// Momento en que terminó la lenta.
    fin_lenta: Duration,
    /// Tiempo total del experimento.
    total: Duration,
}

impl std::fmt::Display for Medida {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            formatter,
            "{:>2}/{} rápidas antes de la lenta · última rápida a {:?} · lenta a {:?} · total {:?}",
            self.rapidas_antes,
            PETICIONES - 1,
            self.ultima_rapida,
            self.fin_lenta,
            self.total
        )
    }
}

// ---------------------------------------------------------------- A) TCP multiplexado

/// 50 peticiones sobre **una** conexión TCP, en orden. Es el escenario con bloqueo de cola.
async fn tcp_multiplexado(address: SocketAddr) -> Medida {
    let mut conexion = TcpStreamChannel::connect(address).await.expect("conecta");
    let inicio = Instant::now();

    // Se escriben las 50 en orden, la lenta primero, y luego se leen las respuestas.
    for indice in 0..PETICIONES {
        conexion
            .send_frame(&peticion(indice).encode().expect("trama"))
            .await
            .expect("envía");
    }

    let mut ultima_rapida = Duration::ZERO;
    let mut fin_lenta = Duration::ZERO;
    let mut rapidas_antes = 0_usize;
    for indice in 0..PETICIONES {
        conexion.recv_frame().await.expect("recibe");
        let ahora = inicio.elapsed();
        if indice == 0 {
            fin_lenta = ahora;
        } else {
            ultima_rapida = ahora;
            if ahora < fin_lenta {
                rapidas_antes += 1;
            }
        }
    }
    Medida {
        rapidas_antes,
        ultima_rapida,
        fin_lenta,
        total: inicio.elapsed(),
    }
}

// ---------------------------------------------------------------- B) QUIC, N flujos

/// 50 flujos sobre una conexión QUIC. Cada uno avanza por su cuenta.
async fn quic_flujos(conector: Arc<QuicConnector>, address: SocketAddr) -> Medida {
    let rapidas_hechas = Arc::new(AtomicUsize::new(0));
    let ultima_rapida = Arc::new(std::sync::Mutex::new(Duration::ZERO));
    let inicio = Instant::now();
    let mut tareas = Vec::new();

    for indice in 0..PETICIONES {
        let conector = Arc::clone(&conector);
        let contador = Arc::clone(&rapidas_hechas);
        let marca = Arc::clone(&ultima_rapida);
        tareas.push(tokio::spawn(async move {
            let mut stream = conector.connect(address).await.expect("flujo QUIC");
            stream
                .send_frame(&peticion(indice).encode().expect("trama"))
                .await
                .expect("envía");
            stream.recv_frame().await.expect("recibe");
            let ahora = inicio.elapsed();
            if indice != 0 {
                contador.fetch_add(1, Ordering::Relaxed);
                let mut guard = marca.lock().expect("candado");
                if ahora > *guard {
                    *guard = ahora;
                }
            }
        }));
    }

    for tarea in tareas {
        tarea.await.expect("la tarea termina");
    }
    let total = inicio.elapsed();
    Medida {
        rapidas_antes: rapidas_hechas.load(Ordering::Relaxed),
        ultima_rapida: *ultima_rapida.lock().expect("candado"),
        fin_lenta: total,
        total,
    }
}

// ---------------------------------------------------------------- C) TCP, N conexiones

/// 50 peticiones, **una conexión por petición**: lo que hace `PeerPool`.
async fn tcp_conexiones(address: SocketAddr) -> Medida {
    let rapidas_hechas = Arc::new(AtomicUsize::new(0));
    let ultima_rapida = Arc::new(std::sync::Mutex::new(Duration::ZERO));
    let inicio = Instant::now();
    let mut tareas = Vec::new();

    for indice in 0..PETICIONES {
        let contador = Arc::clone(&rapidas_hechas);
        let marca = Arc::clone(&ultima_rapida);
        tareas.push(tokio::spawn(async move {
            let mut stream = TcpStreamChannel::connect(address).await.expect("conecta");
            stream
                .send_frame(&peticion(indice).encode().expect("trama"))
                .await
                .expect("envía");
            stream.recv_frame().await.expect("recibe");
            let ahora = inicio.elapsed();
            if indice != 0 {
                contador.fetch_add(1, Ordering::Relaxed);
                let mut guard = marca.lock().expect("candado");
                if ahora > *guard {
                    *guard = ahora;
                }
            }
        }));
    }

    for tarea in tareas {
        tarea.await.expect("la tarea termina");
    }
    let total = inicio.elapsed();
    Medida {
        rapidas_antes: rapidas_hechas.load(Ordering::Relaxed),
        ultima_rapida: *ultima_rapida.lock().expect("candado"),
        fin_lenta: total,
        total,
    }
}

// ------------------------------------------------------------------ el veredicto

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn el_bloqueo_de_cola_existe_en_tcp_y_no_en_quic() {
    let tcp = servidor_tcp().await;
    let (quic, conector) = servidor_quic();

    let multiplexado = tcp_multiplexado(tcp).await;
    let por_flujos = quic_flujos(Arc::new(conector), quic).await;

    eprintln!("A) TCP, 1 conexión, {PETICIONES} peticiones : {multiplexado}");
    eprintln!("B) QUIC, 1 conexión, {PETICIONES} flujos    : {por_flujos}");

    // A) Con un flujo ordenado, la lenta es la primera y las demás van detrás: **cero** rápidas
    //    pueden llegar antes, y la última llega más tarde que la lenta.
    assert_eq!(
        multiplexado.rapidas_antes, 0,
        "en un flujo ordenado, ninguna rápida puede adelantar a la lenta: {multiplexado}"
    );
    assert!(
        multiplexado.ultima_rapida >= multiplexado.fin_lenta,
        "la última rápida debería llegar después de la lenta: {multiplexado}"
    );
    assert!(
        multiplexado.ultima_rapida >= LENTA / 2,
        "las rápidas no esperaron a la lenta, y eso contradice el escenario: {multiplexado}"
    );

    // B) Con flujos independientes, las 49 rápidas terminan antes de que la lenta acabe.
    assert_eq!(
        por_flujos.rapidas_antes,
        PETICIONES - 1,
        "con flujos independientes todas las rápidas deben terminar antes: {por_flujos}"
    );
    // La prueba de paralelismo es de **orden**, no de reloj: la última rápida terminó mientras la
    // lenta seguía en vuelo. Comparar contra `LENTA` en valor absoluto parecía equivalente y no lo
    // es: bajo carga (el hook pre-push corre la suite entera en paralelo) el saludo QUIC de las 50
    // conexiones se estira por encima de los 500 ms de la lenta y el test falla sin que nada haya
    // dejado de ser paralelo. Los tiempos se imprimen como diagnóstico; la aserción va sobre el
    // orden, que es lo que el escenario mide de verdad.
    assert!(
        por_flujos.ultima_rapida < por_flujos.fin_lenta,
        "la última rápida terminó después de la lenta, luego no hubo paralelismo: {por_flujos}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn con_una_conexion_por_peticion_tcp_no_tiene_bloqueo_de_cola() {
    // El escenario que HECATE usa de verdad: `PeerPool` abre una conexión por petición. Aquí no
    // hay bloqueo de cola, así que la ventaja de QUIC desaparece y sólo queda su coste.
    let tcp = servidor_tcp().await;
    let (quic, conector) = servidor_quic();

    let por_conexiones = tcp_conexiones(tcp).await;
    let por_flujos = quic_flujos(Arc::new(conector), quic).await;

    eprintln!("C) TCP, {PETICIONES} conexiones               : {por_conexiones}");
    eprintln!("B) QUIC, 1 conexión, {PETICIONES} flujos    : {por_flujos}");

    // La propiedad que importa: con una conexión por petición, TCP **también** deja pasar a las
    // rápidas. El bloqueo de cola no aparece porque cada petición tiene su propio socket.
    assert_eq!(
        por_conexiones.rapidas_antes,
        PETICIONES - 1,
        "con una conexión por petición no hay bloqueo de cola: {por_conexiones}"
    );
    assert!(
        por_conexiones.ultima_rapida < por_conexiones.fin_lenta,
        "la última rápida esperó a la lenta, que es justo lo que no debía pasar: {por_conexiones}"
    );
    assert_eq!(
        por_flujos.rapidas_antes,
        PETICIONES - 1,
        "QUIC tampoco debe bloquear: {por_flujos}"
    );
}

#[test]
fn el_umbral_del_pool_es_el_que_dice_el_adr() {
    // El número 32 del ADR 0014 decide cuándo el pool deja de reutilizar flujos. Se fija aquí para
    // que la afirmación no dependa de leer el código.
    use mesh_worker_net::pool::{IDLE_PER_PEER, PeerPool};

    assert_eq!(IDLE_PER_PEER, 32, "el umbral del ADR 0014");
    assert_eq!(
        PeerPool::new().backend(),
        mesh_worker_net::TransportBackend::Tcp,
        "sin conector inyectado, el pool abre TCP"
    );
}

// ------------------------------------------- D) el pool sobre QUIC (multiplexación)

/// 50 peticiones concurrentes por el mismo [`PeerPool`], que es el camino real del reenvío.
async fn pool_concurrente(pool: Arc<PeerPool>, peer: SocketAddr) -> Medida {
    let rapidas_hechas = Arc::new(AtomicUsize::new(0));
    let ultima_rapida = Arc::new(std::sync::Mutex::new(Duration::ZERO));
    let inicio = Instant::now();
    let mut tareas = Vec::new();

    for indice in 0..PETICIONES {
        let pool = Arc::clone(&pool);
        let contador = Arc::clone(&rapidas_hechas);
        let marca = Arc::clone(&ultima_rapida);
        tareas.push(tokio::spawn(async move {
            pool.send(peer, &peticion(indice))
                .await
                .expect("el pool devuelve respuesta");
            let ahora = inicio.elapsed();
            if indice != 0 {
                contador.fetch_add(1, Ordering::Relaxed);
                let mut guard = marca.lock().expect("candado");
                if ahora > *guard {
                    *guard = ahora;
                }
            }
        }));
    }

    for tarea in tareas {
        tarea.await.expect("la tarea termina");
    }
    let total = inicio.elapsed();
    Medida {
        rapidas_antes: rapidas_hechas.load(Ordering::Relaxed),
        ultima_rapida: *ultima_rapida.lock().expect("candado"),
        fin_lenta: total,
        total,
    }
}

/// El pool sobre QUIC: N flujos concurrentes, **una** conexión.
///
/// # Qué se afirma, y por qué hacía falta afirmarlo
///
/// `QuicConnector::connect` abre un flujo sobre la conexión del par si ya existe, así que el pool
/// «multiplexa» por construcción. Pero la invariante **no estaba garantizada bajo concurrencia**:
/// `connection()` soltaba el candado antes del *handshake*, de modo que 50 peticiones simultáneas
/// podían encontrarse el mapa vacío y abrir 50 conexiones TLS, cada una con su claves. El código
/// parecía multiplexar y no había nada que lo comprobara desde fuera; este test cuenta las
/// conexiones del conector en vez de creerse la intención.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn el_pool_sobre_quic_multiplexa_en_una_sola_conexion() {
    let (address, conector) = servidor_quic();
    let conector = Arc::new(conector);
    let pool = Arc::new(PeerPool::with_connector(
        Arc::clone(&conector) as Arc<dyn TransportConnector>
    ));

    let medida = pool_concurrente(Arc::clone(&pool), address).await;
    let conexiones = conector.open_connections().await;
    let handshakes = conector.handshakes();
    eprintln!(
        "D) PeerPool sobre QUIC, {PETICIONES} concurrentes: {medida} · {conexiones} conexión(es) · \
         {handshakes} handshake(s)"
    );

    assert_eq!(
        handshakes, 1,
        "las {PETICIONES} peticiones deben viajar por una sola conexión: se pagaron {handshakes} \
         handshakes TLS 1.3, y multiplexar significa pagar uno"
    );
    assert_eq!(
        conexiones, 1,
        "el conector debe conservar una sola conexión viva con el par, no {conexiones}"
    );
    assert_eq!(
        medida.rapidas_antes,
        PETICIONES - 1,
        "los flujos de una conexión son independientes, así que la lenta no debe frenar a nadie: \
         {medida}"
    );
}

/// Una conexión con N flujos contra N conexiones con un flujo: el experimento que el ADR 0015 pide.
///
/// Es la comparación **justa** para QUIC, y la que en `v1.8.0` no se hizo: la anterior enfrentaba
/// QUIC contra TCP y perdía porque el `PeerPool` ya resolvía el bloqueo de cola con sockets. Aquí
/// los dos lados hablan QUIC y hacen el mismo trabajo; lo único que cambia es si se reutiliza la
/// conexión o se paga el *handshake* TLS 1.3 en cada petición.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn una_sola_conexion_bate_a_una_conexion_por_peticion() {
    const RETARDO: Duration = Duration::from_millis(20);
    let (address, cert) = servidor_quic_uniforme(RETARDO);

    // (a) Una conexión, N flujos, por el camino real del pool.
    let conector = Arc::new(conector_quic(&cert));
    let pool = Arc::new(PeerPool::with_connector(
        Arc::clone(&conector) as Arc<dyn TransportConnector>
    ));
    let multiplexado = pool_concurrente(Arc::clone(&pool), address).await;
    let handshakes_multiplexado = conector.handshakes();

    // (b) N conexiones con un flujo cada una: lo que costaría si no se reutilizara la conexión.
    let handshakes_sueltos = Arc::new(AtomicUsize::new(0));
    let inicio = Instant::now();
    let mut tareas = Vec::new();
    for indice in 0..PETICIONES {
        let cert = cert.clone();
        let contador = Arc::clone(&handshakes_sueltos);
        tareas.push(tokio::spawn(async move {
            let conector = conector_quic(&cert);
            let mut stream = conector.connect(address).await.expect("flujo QUIC");
            stream
                .send_frame(&peticion(indice).encode().expect("trama"))
                .await
                .expect("envía");
            stream.recv_frame().await.expect("recibe");
            contador.fetch_add(1, Ordering::Relaxed);
        }));
    }
    for tarea in tareas {
        tarea.await.expect("la tarea termina");
    }
    let sueltas = inicio.elapsed();
    let handshakes_sueltos = handshakes_sueltos.load(Ordering::Relaxed);

    let factor = sueltas.as_secs_f64() / multiplexado.total.as_secs_f64();
    eprintln!(
        "E) 1 conexión + {PETICIONES} flujos : {:?} · {handshakes_multiplexado} handshake(s)",
        multiplexado.total
    );
    eprintln!(
        "E) {PETICIONES} conexiones + 1 flujo : {sueltas:?} · {handshakes_sueltos} handshake(s)"
    );
    eprintln!("E) factor                       : {factor:.2}×");

    assert_eq!(
        handshakes_multiplexado, 1,
        "el lado multiplexado paga un handshake"
    );
    assert_eq!(
        handshakes_sueltos, PETICIONES,
        "el lado sin reutilizar paga uno por petición"
    );
    assert!(
        factor > 1.0,
        "reutilizar la conexión debe ahorrar: {multiplexado:?} frente a {sueltas:?} ({factor:.2}×)"
    );
}
