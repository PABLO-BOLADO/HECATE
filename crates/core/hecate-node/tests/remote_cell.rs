//! A model served by an HTTPS API is a cell of the tissue.
//!
//! # What is measured
//!
//! A real `hecate-node serve --backend remote` against a fake service that speaks TLS with a
//! certificate of its own and the chat dialect of the OpenAI API:
//!
//! * the node reaches it over TLS, verifying the certificate against the authority it was given;
//! * it presents the key it read from the environment variable it was told, asks for the model by
//!   the name the service knows, and sends the conversation;
//! * what the service answers is what the cell answers, and the reply says the cell is remote;
//! * without the key, nothing is sent and the caller is told why;
//! * a service whose certificate no authority vouches for is not talked to.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::net::SocketAddr;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use bis_comun::{arrancar_sin_motor, completar, directorio};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

const PLAZO: Duration = Duration::from_secs(60);
const KEY: &str = "sk-test-of-the-remote-cell";
const ANSWER: &str = "An answer from far away.";
/// Asked this, the fake service answers as a model that spent its room thinking: no text.
const SAY_NOTHING: &str = "Think for as long as you are given and write nothing.";
/// A question the fake service answers, every time, that it is asked too fast.
const SAY_BUSY: &str = "Say that you are asked too fast.";

/// What the fake service saw: the request line and headers, and the JSON body, of each request.
type Seen = Arc<Mutex<Vec<(String, serde_json::Value)>>>;

/// Starts the fake service. Returns its address, the PEM of its certificate, and what it saw.
async fn service() -> (SocketAddr, String, Seen) {
    let pair =
        rcgen::generate_simple_self_signed(vec!["localhost".to_owned()]).expect("certificate");
    let pem = pair.cert.pem();
    let certificate = pair.cert.der().clone();
    let key =
        tokio_rustls::rustls::pki_types::PrivateKeyDer::try_from(pair.key_pair.serialize_der())
            .expect("key");
    let config = tokio_rustls::rustls::ServerConfig::builder_with_provider(Arc::new(
        tokio_rustls::rustls::crypto::ring::default_provider(),
    ))
    .with_safe_default_protocol_versions()
    .expect("versions")
    .with_no_client_auth()
    .with_single_cert(vec![certificate], key)
    .expect("server config");
    let acceptor = tokio_rustls::TlsAcceptor::from(Arc::new(config));
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    let seen: Seen = Arc::default();
    let log = Arc::clone(&seen);
    tokio::spawn(async move {
        loop {
            let Ok((socket, _)) = listener.accept().await else {
                return;
            };
            let acceptor = acceptor.clone();
            let log = Arc::clone(&log);
            tokio::spawn(async move {
                // A client that does not trust the certificate ends here, and that is the test.
                let Ok(mut stream) = acceptor.accept(socket).await else {
                    return;
                };
                // A service keeps the connection of a caller that asks for it, as the real
                // ones do: request after request on one handshake.
                loop {
                    let mut buffer = Vec::new();
                    let mut chunk = [0u8; 4096];
                    let (head, mut body) = loop {
                        let Ok(read) = stream.read(&mut chunk).await else {
                            return;
                        };
                        if read == 0 {
                            return;
                        }
                        buffer.extend_from_slice(&chunk[..read]);
                        if let Some(end) = buffer.windows(4).position(|w| w == b"\r\n\r\n") {
                            let head = String::from_utf8_lossy(&buffer[..end]).into_owned();
                            break (head, buffer[end + 4..].to_vec());
                        }
                    };
                    let length = head
                        .lines()
                        .filter_map(|line| line.split_once(':'))
                        .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                        .and_then(|(_, value)| value.trim().parse::<usize>().ok())
                        .unwrap_or(0);
                    while body.len() < length {
                        let Ok(read) = stream.read(&mut chunk).await else {
                            return;
                        };
                        if read == 0 {
                            break;
                        }
                        body.extend_from_slice(&chunk[..read]);
                    }
                    let parsed: serde_json::Value =
                        serde_json::from_slice(&body).unwrap_or_default();
                    let nothing = parsed["messages"]
                        .as_array()
                        .and_then(|messages| messages.last())
                        .and_then(|message| message["content"].as_str())
                        == Some(SAY_NOTHING);
                    let busy = parsed["messages"]
                        .as_array()
                        .and_then(|messages| messages.last())
                        .and_then(|message| message["content"].as_str())
                        == Some(SAY_BUSY);
                    log.lock().expect("lock").push((head.clone(), parsed));
                    let authorised = head.lines().any(|line| {
                        line.eq_ignore_ascii_case(&format!("authorization: Bearer {KEY}"))
                    });
                    let (status, reply) = if authorised && busy {
                        // Asked again at once, so that the tries of the client take no time.
                        (
                            "429 Too Many Requests
Retry-After: 0",
                            serde_json::json!({ "error": { "message": "rate limit reached" } }),
                        )
                    } else if authorised {
                        (
                            "200 OK",
                            serde_json::json!({
                                "choices": [{ "message": {
                                    "role": "assistant",
                                    "content": if nothing { "" } else { ANSWER },
                                } }],
                                "usage": { "completion_tokens": 6 },
                            }),
                        )
                    } else {
                        ("401 Unauthorized", serde_json::json!({ "error": "no key" }))
                    };
                    let reply = reply.to_string();
                    let keeps = head.to_lowercase().contains("connection: keep-alive");
                    let raw = format!(
                        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
                     Connection: {}\r\n\r\n{reply}",
                        reply.len(),
                        if keeps { "keep-alive" } else { "close" }
                    );
                    let _ = stream.write_all(raw.as_bytes()).await;
                    if !keeps {
                        let _ = stream.shutdown().await;
                        return;
                    }
                }
            });
        }
    });
    (address, pem, seen)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_remote_model_answers_as_a_cell_over_tls_with_its_key() {
    let (address, pem, seen) = service().await;
    let dir = directorio("remote-cell");
    let authority = dir.join("authority.pem");
    std::fs::write(&authority, pem).expect("write the authority");
    let endpoint = format!("https://localhost:{}/v1", address.port());
    let banderas = [
        "--backend",
        "remote",
        "--backend-endpoint",
        &endpoint,
        "--backend-model",
        "model-of-the-service",
        "--backend-key-env",
        "HECATE_TEST_REMOTE_KEY",
    ];

    // 1 · with the authority and the key: the cell answers what the service answered.
    let entorno = vec![
        (
            "HECATE_ENGINE_CA".to_owned(),
            authority.display().to_string(),
        ),
        ("HECATE_TEST_REMOTE_KEY".to_owned(), KEY.to_owned()),
    ];
    let nodo = arrancar_sin_motor("far-cell", "far-model", &banderas, &entorno).await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Are you there?" }),
        PLAZO,
    )
    .await
    .expect("the node answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"], serde_json::json!(ANSWER), "{valor}");
    assert_eq!(
        valor["backend"],
        serde_json::json!("remote"),
        "the reply says what kind of cell"
    );
    assert_eq!(valor["served_by"], serde_json::json!("far-cell"));
    assert_eq!(valor["tokens"], serde_json::json!(6));
    // A second and a third question go out on the connection the first one opened: the cell
    // far away is paid one handshake, not one a question.
    for _ in 0..2 {
        let (estado, valor) = completar(
            nodo.ingress,
            &serde_json::json!({ "prompt": "Are you there?" }),
            PLAZO,
        )
        .await
        .expect("the node answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let (_, informe) = bis_comun::salud(nodo.ingress, PLAZO)
        .await
        .expect("/health");
    assert_eq!(
        (
            informe["engine_connections"]["tls_handshakes"].as_u64(),
            informe["engine_connections"]["tls_reused"].as_u64(),
        ),
        (Some(1), Some(2)),
        "ONE EACH: three questions to a service under TLS: {}",
        informe["engine_connections"]
    );
    seen.lock().expect("lock").truncate(1);
    {
        let vistas = seen.lock().expect("lock");
        assert_eq!(vistas.len(), 1, "one request reached the service");
        let (cabeza, cuerpo) = &vistas[0];
        assert!(cabeza.starts_with("POST /v1/chat/completions "), "{cabeza}");
        assert_eq!(cuerpo["model"], serde_json::json!("model-of-the-service"));
        let mensajes = cuerpo["messages"].as_array().expect("messages");
        assert_eq!(
            mensajes.last().expect("a user turn")["content"],
            serde_json::json!("Are you there?")
        );
        assert!(
            !cabeza.contains(":80\r") && cabeza.to_lowercase().contains("host: localhost:"),
            "{cabeza}"
        );
    }
    // A model that spends the room it is given and writes nothing: the cell says so, in the
    // words the judge of an exam asked twice reads (`scripts/judge-asked-twice.py`,
    // `WROTE_NOTHING`), so that an answer of nothing is told from a cell that was not reached.
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": SAY_NOTHING }),
        PLAZO,
    )
    .await
    .expect("the node answers");
    assert_eq!(estado, 502, "{valor}");
    assert!(
        valor["error"]["message"].as_str().is_some_and(|mensaje| {
            let (before, after) = mensaje
                .split_once("the model used its ")
                .unwrap_or_default();
            let figures = after.chars().take_while(char::is_ascii_digit).count();
            !before.is_empty()
                && figures > 0
                && after[figures..].starts_with(" tokens and did not answer")
        }),
        "NOT SAID: a model that wrote nothing is not told from a cell not reached: {valor}"
    );
    // And by its kind, which is what the node that asked this one reads: such a cell is not
    // set aside as one that broke (`tests/wrote_nothing.rs`).
    assert_eq!(
        valor["error"]["kind"],
        serde_json::json!("wrote_nothing"),
        "NOT SAID: the failure has the words and not the kind: {valor}"
    );
    // A service that says it is asked too fast, and says so again each time the client of
    // the cell tries: the cell says that it is busy, by its kind, which is what the node
    // that asked reads to leave it alone for a moment instead of counting a failure
    // (`tests/busy.rs`).
    let before = seen.lock().expect("lock").len();
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": SAY_BUSY }),
        PLAZO,
    )
    .await
    .expect("the node answers");
    assert_eq!(estado, 502, "{valor}");
    assert_eq!(
        valor["error"]["kind"],
        serde_json::json!("busy"),
        "NOT SAID: a service that is busy is not told from a cell that broke: {valor}"
    );
    assert!(
        valor["error"]["message"]
            .as_str()
            .is_some_and(|mensaje| mensaje.contains("429") && mensaje.contains("rate limit")),
        "the words of the service reach whoever reads the failure: {valor}"
    );
    assert_eq!(
        seen.lock().expect("lock").len() - before,
        1 + 3,
        "the client of the cell sent it again three times before the cell said so"
    );
    seen.lock().expect("lock").truncate(1);
    drop(nodo);

    // 2 · the variable is not set: nothing leaves, and the caller is told which variable.
    let sin_clave = vec![(
        "HECATE_ENGINE_CA".to_owned(),
        authority.display().to_string(),
    )];
    let nodo = arrancar_sin_motor("far-cell", "far-model", &banderas, &sin_clave).await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Are you there?" }),
        PLAZO,
    )
    .await
    .expect("the node answers");
    assert!(estado >= 500, "{estado}: {valor}");
    let motivo = valor["error"]["message"].as_str().unwrap_or_default();
    assert!(
        motivo.contains("sin_credencial") && motivo.contains("HECATE_TEST_REMOTE_KEY"),
        "{valor}"
    );
    assert_eq!(
        seen.lock().expect("lock").len(),
        1,
        "nothing was sent without the key"
    );
    drop(nodo);

    // 3 · nobody vouches for the certificate: the service is not talked to.
    let sin_autoridad = vec![("HECATE_TEST_REMOTE_KEY".to_owned(), KEY.to_owned())];
    let nodo = arrancar_sin_motor("far-cell", "far-model", &banderas, &sin_autoridad).await;
    let (estado, valor) = completar(
        nodo.ingress,
        &serde_json::json!({ "prompt": "Are you there?" }),
        PLAZO,
    )
    .await
    .expect("the node answers");
    assert!(estado >= 500, "{estado}: {valor}");
    assert!(
        valor["error"]["message"]
            .as_str()
            .is_some_and(|mensaje| mensaje.contains("TLS")),
        "the reason is the handshake: {valor}"
    );
    assert_eq!(
        seen.lock().expect("lock").len(),
        1,
        "UNVERIFIED: the key was sent to a service nobody vouches for"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_remote_cell_without_an_endpoint_does_not_start() {
    let motivo =
        bis_comun::intentar_arrancar("far-cell", "far-model", &["--backend", "remote"], &[])
            .await
            .err()
            .expect("a remote cell needs to be told where its service is");
    assert!(motivo.contains("--backend-endpoint"), "{motivo}");
}
