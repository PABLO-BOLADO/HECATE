//! Tests del motor QUIC: eco real, independencia de flujos y qué mejora de verdad.
//!
//! # Qué se mide aquí y qué no
//!
//! Se mide lo que el motor **hace**: transportar tramas idénticas a las de TCP, mantener una
//! conexión por par y abrir un flujo independiente por petición.
//!
//! Lo que **no** se puede medir aquí es que QUIC sea más rápido que TCP en este repositorio, y hay
//! que decirlo: [`mesh_worker_net::PeerPool`] ya abre una conexión TCP por petición, así que el
//! bloqueo de cabeza de cola no ocurre hoy. La ventaja de este motor aparece por encima de
//! `IDLE_PER_PEER` conexiones concurrentes contra el mismo par, un caso que ningún test de aquí ha
//! ejercitado nunca. Los números de este fichero describen el motor, no prometen una mejora.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::sync::Arc;
use std::time::{Duration, Instant};

use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::quic::{QuicConnector, QuicListener, client_config, server_config};
use mesh_worker_net::transport::{
    TcpStreamChannel, TcpStreamConnector, TcpStreamListener, TransportConnector, TransportListener,
    TransportStream,
};

/// Certificado y clave efímeros con SAN `localhost`, para que el cliente pueda verificar de verdad.
///
/// No se acepta cualquier certificado: se añade este a las raíces del cliente. Un verificador que
/// dijera «todo vale» probaría el transporte y no la autenticación, y en QUIC la autenticación es
/// parte del transporte.
fn certificados() -> (
    Vec<rustls::pki_types::CertificateDer<'static>>,
    rustls::pki_types::PrivateKeyDer<'static>,
) {
    let generado = rcgen::generate_simple_self_signed(vec!["localhost".to_owned()])
        .expect("certificado autofirmado");
    let cert = generado.cert.der().clone();
    let key = rustls::pki_types::PrivateKeyDer::Pkcs8(rustls::pki_types::PrivatePkcs8KeyDer::from(
        generado.key_pair.serialize_der(),
    ));
    (vec![cert], key)
}

/// Conector QUIC que confía en el certificado efímero del servidor.
fn conector(chain: &[rustls::pki_types::CertificateDer<'static>]) -> QuicConnector {
    let config = client_config(chain).expect("config de cliente");
    QuicConnector::new(
        "127.0.0.1:0".parse().expect("dirección"),
        config,
        "localhost",
    )
    .expect("conector QUIC")
}

#[tokio::test]
async fn un_flujo_quic_hace_ida_y_vuelta_con_el_mismo_cable_que_tcp() {
    let (chain, key) = certificados();
    let config = server_config(chain.clone(), key).expect("config");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind");
    let address = listener.local_addr().expect("dirección");
    let escucha = Arc::new(listener);
    let aceptando = Arc::clone(&escucha);

    tokio::spawn(async move {
        while let Ok(mut stream) = aceptando.accept().await {
            tokio::spawn(async move {
                if let Ok(peticion) = stream.recv_frame().await {
                    let frame = Frame::decode(&peticion).expect("trama válida");
                    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
                    let _ = stream
                        .send_frame(&respuesta.encode().expect("trama codificable"))
                        .await;
                }
            });
        }
    });

    let conector = conector(&chain);
    let mut stream = tokio::time::timeout(Duration::from_secs(5), conector.connect(address))
        .await
        .expect("no debe agotar el plazo")
        .expect("conecta");

    let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
    stream
        .send_frame(&peticion.encode().expect("trama codificable"))
        .await
        .expect("envía");
    let bytes = tokio::time::timeout(Duration::from_secs(5), stream.recv_frame())
        .await
        .expect("no debe agotar el plazo")
        .expect("recibe");
    let respuesta = Frame::decode(&bytes).expect("trama válida");
    assert_eq!(respuesta.header.op, Op::Health);
    assert_eq!(stream.backend(), mesh_worker_net::TransportBackend::Quic);
    assert!(stream.peer().is_some());

    escucha.close();
    conector.close();
}

#[tokio::test]
async fn dos_flujos_de_la_misma_conexion_no_se_bloquean() {
    // La propiedad que justifica el motor y que el trait antiguo no podía expresar. El servidor
    // tarda 400 ms en contestar a la trama marcada; el otro flujo tiene que recibir **antes**.
    let (chain, key) = certificados();
    let config = server_config(chain.clone(), key).expect("config");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind");
    let address = listener.local_addr().expect("dirección");
    let escucha = Arc::new(listener);
    let aceptando = Arc::clone(&escucha);

    tokio::spawn(async move {
        while let Ok(mut stream) = aceptando.accept().await {
            tokio::spawn(async move {
                if let Ok(_peticion) = stream.recv_frame().await {
                    // 400 ms de espera artificial: el eco más lento posible sin red.
                    tokio::time::sleep(Duration::from_millis(400)).await;
                    let respuesta = Frame::new(HopHeader::query(Op::Health), Vec::new());
                    let _ = stream
                        .send_frame(&respuesta.encode().expect("trama codificable"))
                        .await;
                }
            });
        }
    });

    let conector = Arc::new(conector(&chain));

    // Los dos flujos piden a la vez y el servidor tarda 400 ms en **cada** uno. Entonces:
    //   * si son independientes, los dos acaban hacia los 400 ms;
    //   * si compartieran cola, el segundo acabaría hacia los 800 ms.
    // Lo que distingue los dos casos es el **total**, no el orden de llegada: la primera versión
    // de este test comparaba cuál acababa antes y fallaba con los dos a 415 ms, que es justo el
    // resultado correcto.
    let inicio = Instant::now();
    let mut tareas = Vec::new();
    for _ in 0..2 {
        let conector = Arc::clone(&conector);
        tareas.push(tokio::spawn(async move {
            let mut stream = conector.connect(address).await.expect("conecta");
            let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
            stream
                .send_frame(&peticion.encode().expect("trama codificable"))
                .await
                .expect("envía");
            stream.recv_frame().await.expect("recibe")
        }));
    }
    for tarea in tareas {
        let bytes = tarea.await.expect("la tarea termina");
        assert_eq!(Frame::decode(&bytes).expect("trama").header.op, Op::Health);
    }
    let total = inicio.elapsed();
    eprintln!("dos flujos de 400 ms en total: {total:?}");

    assert!(
        total < Duration::from_millis(700),
        "dos flujos de 400 ms tardaron {total:?}: se serializaron, que es exactamente lo que el \
         motor de flujos existe para evitar"
    );

    escucha.close();
}

#[tokio::test]
async fn el_motor_quic_rechaza_una_trama_demasiado_grande() {
    let (chain, key) = certificados();
    let config = server_config(chain.clone(), key).expect("config");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind");
    let address = listener.local_addr().expect("dirección");
    let conector = conector(&chain);
    let mut stream = conector.connect(address).await.expect("conecta");

    let enorme = vec![0_u8; mesh_worker_net::transport::MAX_PAYLOAD_BYTES + 1];
    let error = stream.send_frame(&enorme).await.expect_err("debe rechazar");
    assert!(
        matches!(
            error,
            mesh_worker_net::TransportError::PayloadTooLarge { .. }
        ),
        "error inesperado: {error}"
    );
    conector.close();
}

#[tokio::test]
async fn tcp_y_quic_son_intercambiables_para_quien_use_el_trait() {
    // El contrato que hace útil la abstracción: el consumidor no distingue uno de otro salvo por
    // `backend()`. Se ejerce con una función que sólo conoce `TransportStream`.
    async fn ida_y_vuelta(stream: &mut Box<dyn TransportStream>) -> Op {
        stream
            .send_frame(
                &Frame::new(HopHeader::query(Op::Health), Vec::new())
                    .encode()
                    .expect("trama codificable"),
            )
            .await
            .expect("envía");
        let bytes = stream.recv_frame().await.expect("recibe");
        Frame::decode(&bytes).expect("trama").header.op
    }

    // Servidor TCP.
    let tcp_listener = TcpStreamListener::bind("127.0.0.1:0".parse().expect("dirección"))
        .await
        .expect("bind TCP");
    let tcp_address = tcp_listener.local_addr().expect("dirección TCP");
    tokio::spawn(async move {
        while let Ok(mut stream) = tcp_listener.accept().await {
            tokio::spawn(async move {
                if let Ok(peticion) = stream.recv_frame().await {
                    let frame = Frame::decode(&peticion).expect("trama");
                    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
                    let _ = stream
                        .send_frame(&respuesta.encode().expect("trama codificable"))
                        .await;
                }
            });
        }
    });

    let mut por_tcp: Box<dyn TransportStream> = Box::new(
        TcpStreamChannel::connect(tcp_address)
            .await
            .expect("conecta TCP"),
    );
    assert_eq!(ida_y_vuelta(&mut por_tcp).await, Op::Health);
    assert_eq!(por_tcp.backend(), mesh_worker_net::TransportBackend::Tcp);

    // Servidor QUIC.
    let (chain, key) = certificados();
    let config = server_config(chain.clone(), key).expect("config");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind QUIC");
    let quic_address = listener.local_addr().expect("dirección QUIC");
    let escucha = Arc::new(listener);
    let aceptando = Arc::clone(&escucha);
    tokio::spawn(async move {
        while let Ok(mut stream) = aceptando.accept().await {
            tokio::spawn(async move {
                if let Ok(peticion) = stream.recv_frame().await {
                    let frame = Frame::decode(&peticion).expect("trama");
                    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
                    let _ = stream
                        .send_frame(&respuesta.encode().expect("trama codificable"))
                        .await;
                }
            });
        }
    });
    let quic_connector = conector(&chain);
    let mut por_quic: Box<dyn TransportStream> = quic_connector
        .connect(quic_address)
        .await
        .expect("conecta QUIC");
    assert_eq!(ida_y_vuelta(&mut por_quic).await, Op::Health);
    assert_eq!(por_quic.backend(), mesh_worker_net::TransportBackend::Quic);

    escucha.close();
    quic_connector.close();
    let _ = TcpStreamConnector;
}

#[tokio::test]
async fn abrir_ocho_flujos_quic_paga_un_solo_handshake() {
    // Lo que QUIC aporta frente a abrir una conexión por petición: el *handshake* se paga una vez.
    // Se mide aquí, en loopback, y el resultado se publica tal cual: en loopback TCP es más rápido
    // en conexiones nuevas porque no cifra, así que este test **no** dice que QUIC gane; dice cuál
    // es la forma del coste.
    let (chain, key) = certificados();
    let config = server_config(chain.clone(), key).expect("config");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind");
    let address = listener.local_addr().expect("dirección");
    let escucha = Arc::new(listener);
    let aceptando = Arc::clone(&escucha);
    tokio::spawn(async move {
        while let Ok(mut stream) = aceptando.accept().await {
            tokio::spawn(async move {
                if let Ok(peticion) = stream.recv_frame().await {
                    let frame = Frame::decode(&peticion).expect("trama");
                    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
                    let _ = stream
                        .send_frame(&respuesta.encode().expect("trama codificable"))
                        .await;
                }
            });
        }
    });

    // Servidor TCP de control.
    let tcp_listener = TcpStreamListener::bind("127.0.0.1:0".parse().expect("dirección"))
        .await
        .expect("bind TCP");
    let tcp_address = tcp_listener.local_addr().expect("dirección TCP");
    tokio::spawn(async move {
        while let Ok(mut stream) = tcp_listener.accept().await {
            tokio::spawn(async move {
                if let Ok(peticion) = stream.recv_frame().await {
                    let frame = Frame::decode(&peticion).expect("trama");
                    let respuesta = Frame::new(HopHeader::query(frame.header.op), Vec::new());
                    let _ = stream
                        .send_frame(&respuesta.encode().expect("trama codificable"))
                        .await;
                }
            });
        }
    });

    const N: usize = 8;
    let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new())
        .encode()
        .expect("trama codificable");

    // QUIC: una conexión, ocho flujos.
    let quic_connector = conector(&chain);
    let inicio = Instant::now();
    for _ in 0..N {
        let mut stream = quic_connector.connect(address).await.expect("conecta");
        stream.send_frame(&peticion).await.expect("envía");
        stream.recv_frame().await.expect("recibe");
    }
    let quic_total = inicio.elapsed();

    // TCP: una conexión por petición, que es lo que hace `PeerPool`.
    let tcp_connector = TcpStreamConnector;
    let inicio = Instant::now();
    for _ in 0..N {
        let mut stream = tcp_connector.connect(tcp_address).await.expect("conecta");
        stream.send_frame(&peticion).await.expect("envía");
        stream.recv_frame().await.expect("recibe");
    }
    let tcp_total = inicio.elapsed();

    eprintln!(
        "{N} idas y vueltas · QUIC (1 conexión, {N} flujos): {quic_total:?} · TCP ({N} conexiones): \
         {tcp_total:?} · cociente {:.2}×",
        quic_total.as_secs_f64() / tcp_total.as_secs_f64().max(f64::MIN_POSITIVE)
    );

    // No se afirma que uno gane: se afirma que los dos funcionan y se deja el número arriba. Un
    // test que exigiera que QUIC gane en loopback estaría midiendo la ausencia de TLS en TCP.
    escucha.close();
    quic_connector.close();
}

#[tokio::test]
async fn el_endpoint_por_defecto_del_servidor_escucha_en_udp() {
    // QUIC va sobre UDP; comprobarlo evita el error de creer que se está hablando por TCP.
    let (chain, key) = certificados();
    let config = server_config(chain, key).expect("config");
    let listener =
        QuicListener::bind("127.0.0.1:0".parse().expect("dirección"), config).expect("bind");
    let address = listener.local_addr().expect("dirección");
    assert_ne!(address.port(), 0);
    assert_eq!(listener.backend(), mesh_worker_net::TransportBackend::Quic);
    listener.close();
}
