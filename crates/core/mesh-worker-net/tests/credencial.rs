//! T16 of prompt 103-bis: the OpenAI-compatible adapter carries a key, or it sends nothing.
//!
//! # What is checked
//!
//! A fake engine in this process records every request it receives and answers `200` only to
//! one that carries `Authorization: Bearer <the key>`; anything else gets `401`.
//!
//! - With the key, the request arrives with the header and the answer is the engine's.
//! - Without the key —the variable the pool names is not set— the client answers
//!   `sin_credencial` and the fake engine **receives nothing**. That second half is the point: a
//!   cell without its credential must not be able to fake an answer, and the cheapest way to
//!   prove it did not is to count what reached the other side.
//! - A local engine that asks for no key is spoken to exactly as before.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::sync::{Arc, Mutex};
use std::time::Duration;

use mesh_worker_net::backend::openai::{CHAT_PATH, Credencial, OpenAiCompatible, SIN_CREDENCIAL};
use mesh_worker_net::backend::{BackendError, BackendKind, CompletionRequest, InferenceBackend};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

const CLAVE: &str = "clave-de-prueba-103";
const PLAZO: Duration = Duration::from_secs(5);

/// A fake engine: it keeps the head of every request and demands the key when `exige` is set.
async fn motor_falso(exige: bool) -> (String, Arc<Mutex<Vec<String>>>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let direccion = listener.local_addr().expect("address").to_string();
    let vistas = Arc::new(Mutex::new(Vec::new()));
    let anotadas = Arc::clone(&vistas);
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            let mut buffer = vec![0_u8; 16_384];
            let leidos = socket.read(&mut buffer).await.unwrap_or(0);
            let peticion = String::from_utf8_lossy(&buffer[..leidos]).into_owned();
            let autorizada = peticion
                .lines()
                .any(|linea| linea.trim() == format!("Authorization: Bearer {CLAVE}"));
            anotadas.lock().expect("lock").push(peticion);
            let (estado, cuerpo) = if autorizada || !exige {
                (
                    "200 OK",
                    r#"{"choices":[{"message":{"role":"assistant","content":"cuatro"}}],"usage":{"completion_tokens":1}}"#,
                )
            } else {
                ("401 Unauthorized", r#"{"error":"missing or wrong key"}"#)
            };
            let respuesta = format!(
                "HTTP/1.1 {estado}\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
                cuerpo.len()
            );
            let _ = socket.write_all(respuesta.as_bytes()).await;
            let _ = socket.shutdown().await;
        }
    });
    (direccion, vistas)
}

fn cliente(direccion: &str) -> OpenAiCompatible {
    OpenAiCompatible::new(
        BackendKind::Mlc,
        &format!("http://{direccion}"),
        CHAT_PATH,
        true,
        "modelo-remoto",
        PLAZO,
    )
    .expect("endpoint")
}

#[tokio::test]
async fn con_la_clave_la_peticion_lleva_la_cabecera_y_el_motor_contesta() {
    let (direccion, vistas) = motor_falso(true).await;
    let backend = cliente(&direccion).con_credencial(Credencial::Presente(CLAVE.to_owned()));
    assert_eq!(backend.estado_de_credencial(), "presente");

    let respuesta = backend
        .complete(CompletionRequest::greedy("2+2", 8))
        .await
        .expect("the engine answers a request that carries its key");
    assert_eq!(respuesta.text, "cuatro");
    backend
        .health()
        .await
        .expect("the health check carries the key too");

    let vistas = vistas.lock().expect("lock");
    assert_eq!(vistas.len(), 2, "one completion and one health check");
    for peticion in vistas.iter() {
        assert!(
            peticion.contains(&format!("Authorization: Bearer {CLAVE}")),
            "every request carries the key: {peticion}"
        );
    }
}

#[tokio::test]
async fn sin_la_clave_la_celula_dice_sin_credencial_y_no_envia_nada() {
    let (direccion, vistas) = motor_falso(true).await;
    // A name nobody sets: the variable the pool names is absent on this machine.
    let credencial = Credencial::del_entorno("HECATE_BIS103_VARIABLE_QUE_NADIE_DEFINE");
    assert_eq!(credencial.etiqueta(), SIN_CREDENCIAL);
    let backend = cliente(&direccion).con_credencial(credencial);
    assert_eq!(backend.estado_de_credencial(), SIN_CREDENCIAL);

    for intento in [
        backend
            .complete(CompletionRequest::greedy("2+2", 8))
            .await
            .map(|_| ()),
        backend.health().await,
    ] {
        match intento {
            Err(BackendError::Config(mensaje)) => assert!(
                mensaje.starts_with(SIN_CREDENCIAL),
                "the refusal names its reason first: {mensaje}"
            ),
            otro => panic!("a cell without its key must refuse, and it returned {otro:?}"),
        }
    }

    // The half that matters: nothing reached the engine, so nothing could be faked.
    tokio::time::sleep(Duration::from_millis(200)).await;
    assert_eq!(
        vistas.lock().expect("lock").len(),
        0,
        "a request without a key was sent"
    );
}

#[tokio::test]
async fn una_clave_equivocada_es_un_error_del_motor_y_no_una_respuesta() {
    let (direccion, _vistas) = motor_falso(true).await;
    let backend = cliente(&direccion).con_credencial(Credencial::Presente("otra".to_owned()));
    match backend.complete(CompletionRequest::greedy("2+2", 8)).await {
        Err(BackendError::Engine { status, .. }) => assert_eq!(status, 401),
        otro => panic!("a wrong key must surface the engine's 401, and it returned {otro:?}"),
    }
}

#[tokio::test]
async fn un_motor_local_sin_clave_se_habla_como_antes() {
    let (direccion, vistas) = motor_falso(false).await;
    let backend = cliente(&direccion);
    assert_eq!(backend.estado_de_credencial(), "no_requerida");
    let respuesta = backend
        .complete(CompletionRequest::greedy("2+2", 8))
        .await
        .expect("a local engine answers without a key");
    assert_eq!(respuesta.text, "cuatro");
    let vistas = vistas.lock().expect("lock");
    assert!(
        !vistas[0].contains("Authorization:"),
        "no key, no header: {}",
        vistas[0]
    );
}

#[test]
fn la_clave_no_se_imprime() {
    let backend = cliente("127.0.0.1:9").con_credencial(Credencial::Presente(CLAVE.to_owned()));
    let volcado = format!("{backend:?}");
    assert!(
        !volcado.contains(CLAVE),
        "the key reached a Debug: {volcado}"
    );
    assert!(volcado.contains("<redacted>"), "{volcado}");
}
