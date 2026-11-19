//! T17 of prompt 103-bis: the control plane speaks the sidecar's protocol, and a model that is
//! not on the machine is never turned into an answer.
//!
//! A fake sidecar in this process speaks the protocol of `python/hecate/handlers/sidecar.py`
//! (which has its own tests, over a real socket, on the Python side). Three types, three fates:
//!
//! - `SAM` answers `200` with a text and a mask, and the test reads back what the client sent:
//!   the type and the image as base64;
//! - `LCM` answers `200` to a plain text request, which is what [`InferenceBackend::complete`]
//!   sends;
//! - `LAM` answers `503` with a reason, on the request and in `/health`. The client must surface
//!   that reason as an engine error and must not produce a completion.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::sync::{Arc, Mutex};
use std::time::Duration;

use mesh_worker_net::backend::pytorch::{EntradaDeHandler, PyTorchSidecar, base64};
use mesh_worker_net::backend::{
    BackendError, BackendKind, CompletionRequest, InferenceBackend, from_kind,
};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

const PLAZO: Duration = Duration::from_secs(5);
const RAZON: &str =
    "no_disponible: the library `PIL.Image` needed by the action model is not installed";

/// Reads one whole HTTP request: the head and as many body bytes as `Content-Length` says.
async fn leer_peticion(socket: &mut tokio::net::TcpStream) -> String {
    let mut datos = Vec::new();
    let mut buffer = vec![0_u8; 8192];
    loop {
        let leidos = socket.read(&mut buffer).await.unwrap_or(0);
        if leidos == 0 {
            break;
        }
        datos.extend_from_slice(&buffer[..leidos]);
        let texto = String::from_utf8_lossy(&datos);
        if let Some(fin) = texto.find("\r\n\r\n") {
            let largo = texto[..fin]
                .lines()
                .find_map(|linea| linea.strip_prefix("Content-Length: "))
                .and_then(|valor| valor.trim().parse::<usize>().ok())
                .unwrap_or(0);
            if datos.len() >= fin + 4 + largo {
                break;
            }
        }
    }
    String::from_utf8_lossy(&datos).into_owned()
}

async fn sidecar_falso() -> (String, Arc<Mutex<Vec<serde_json::Value>>>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let direccion = listener.local_addr().expect("address").to_string();
    let cuerpos = Arc::new(Mutex::new(Vec::new()));
    let anotados = Arc::clone(&cuerpos);
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            let peticion = leer_peticion(&mut socket).await;
            let (estado, cuerpo) = if peticion.starts_with("GET /health") {
                (
                    "200 OK",
                    serde_json::json!({ "tipos": { "LAM": RAZON, "LCM": "sin_cargar", "SAM": "cargado" } }),
                )
            } else {
                let json = peticion.split("\r\n\r\n").nth(1).unwrap_or_default();
                let recibido: serde_json::Value =
                    serde_json::from_str(json).unwrap_or(serde_json::Value::Null);
                anotados.lock().expect("lock").push(recibido.clone());
                match recibido["tipo"].as_str() {
                    Some("SAM") => (
                        "200 OK",
                        serde_json::json!({
                            "tipo": "texto_y_mascara",
                            "texto": "The mask covers 3 of 4 pixels (75.0% of the 2x2 image), inside the box x 0-1, y 0-1.",
                            "mascara": [[0, 1], [1, 3]],
                            "accion": null,
                            "vector": null,
                        }),
                    ),
                    Some("LCM") => (
                        "200 OK",
                        serde_json::json!({
                            "tipo": "vector",
                            "texto": "2 concept(s) of dimension 2; the mean concept has norm 1.0000.",
                            "mascara": null,
                            "accion": null,
                            "vector": [1.0, 0.0],
                        }),
                    ),
                    _ => (
                        "503 Service Unavailable",
                        serde_json::json!({ "error": RAZON, "tipo_de_modelo": "LAM" }),
                    ),
                }
            };
            let cuerpo = cuerpo.to_string();
            let respuesta = format!(
                "HTTP/1.1 {estado}\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{cuerpo}",
                cuerpo.len()
            );
            let _ = socket.write_all(respuesta.as_bytes()).await;
            let _ = socket.shutdown().await;
        }
    });
    (direccion, cuerpos)
}

#[tokio::test]
async fn una_imagen_vuelve_como_texto_y_mascara_y_viaja_en_base64() {
    let (direccion, cuerpos) = sidecar_falso().await;
    let cliente =
        PyTorchSidecar::new(&format!("http://{direccion}"), "SAM", PLAZO).expect("client");
    let imagen = vec![0x89_u8, b'P', b'N', b'G', 0, 1, 2, 3];
    let salida = cliente
        .manejar(&EntradaDeHandler {
            texto: Some("0.25, 0.75".to_owned()),
            imagen: Some(imagen.clone()),
            vector: None,
        })
        .await
        .expect("the sidecar answers");
    assert_eq!(salida.tipo, "texto_y_mascara");
    assert!(salida.texto.starts_with("The mask covers 3 of 4 pixels"));
    assert_eq!(salida.mascara, Some(vec![(0, 1), (1, 3)]));
    assert_eq!(salida.accion, None);

    cliente.health().await.expect("a loaded type is healthy");
    let cuerpos = cuerpos.lock().expect("lock");
    assert_eq!(cuerpos.len(), 1);
    assert_eq!(cuerpos[0]["tipo"], "SAM");
    assert_eq!(cuerpos[0]["texto"], "0.25, 0.75");
    assert_eq!(cuerpos[0]["imagen_b64"], base64(&imagen));
    assert!(
        cuerpos[0].get("vector").is_none(),
        "a field that is absent is not sent"
    );
}

#[tokio::test]
async fn una_peticion_de_texto_llega_al_handler_de_concepto_por_el_contrato_comun() {
    let (direccion, cuerpos) = sidecar_falso().await;
    // Built the way a pool cell declares it: the type is the last segment of the endpoint.
    let backend = from_kind(
        BackendKind::PyTorch,
        &format!("http://{direccion}/LCM"),
        PLAZO,
    )
    .expect("a py_torch cell is built from its endpoint");
    assert_eq!(backend.kind(), BackendKind::PyTorch);
    assert_eq!(BackendKind::PyTorch.as_str(), "py_torch");

    let respuesta = backend
        .complete(CompletionRequest::greedy("One idea. Another idea.", 8))
        .await
        .expect("the concept handler answers text");
    assert!(respuesta.text.starts_with("2 concept(s) of dimension 2"));
    assert_eq!(respuesta.tokens, None, "a handler generates no tokens");
    assert_eq!(
        respuesta.confianza, None,
        "and has no probability to report"
    );
    assert_eq!(
        cuerpos.lock().expect("lock")[0]["texto"],
        "One idea. Another idea."
    );
    backend
        .health()
        .await
        .expect("a type not loaded yet is healthy");
}

#[tokio::test]
async fn un_modelo_que_no_esta_es_un_error_con_su_razon_y_nunca_una_respuesta() {
    let (direccion, _cuerpos) = sidecar_falso().await;
    let cliente =
        PyTorchSidecar::new(&format!("http://{direccion}"), "LAM", PLAZO).expect("client");

    match cliente
        .complete(CompletionRequest::greedy("Pick up the block", 8))
        .await
    {
        Err(BackendError::Engine { status, body }) => {
            assert_eq!(status, 503);
            assert!(body.contains(RAZON), "the reason travels: {body}");
        }
        otro => panic!("a model that is not there must not answer, and it returned {otro:?}"),
    }
    match cliente.health().await {
        Err(BackendError::Engine { status, body }) => {
            assert_eq!(status, 503);
            assert_eq!(body, RAZON);
        }
        otro => panic!("an unavailable type is not healthy, and health returned {otro:?}"),
    }
}

#[tokio::test]
async fn un_sidecar_apagado_es_un_error_de_transporte() {
    // A port nobody listens on: bound, read and dropped.
    let libre = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let direccion = libre.local_addr().expect("address").to_string();
    drop(libre);
    let cliente =
        PyTorchSidecar::new(&format!("http://{direccion}"), "SAM", PLAZO).expect("client");
    assert!(matches!(
        cliente.manejar(&EntradaDeHandler::default()).await,
        Err(BackendError::Transport(_))
    ));
}

#[tokio::test]
async fn a_request_of_the_tissue_hands_the_handler_the_image_it_carries() {
    let (direccion, cuerpos) = sidecar_falso().await;
    let backend = from_kind(
        BackendKind::PyTorch,
        &format!("http://{direccion}/SAM"),
        PLAZO,
    )
    .expect("a segmentation cell is built from its endpoint");
    let imagen = base64(&[0x89_u8, b'P', b'N', b'G', 9, 8, 7]);
    let carried = format!("data:image/png;base64,{imagen}");

    let respuesta = backend
        .complete(CompletionRequest::greedy("0.25, 0.75", 8).con_imagenes(&[carried]))
        .await
        .expect("the segmentation handler answers");
    assert!(respuesta.text.starts_with("The mask covers 3 of 4 pixels"));
    {
        let cuerpos = cuerpos.lock().expect("lock");
        assert_eq!(
            cuerpos[0]["imagen_b64"], imagen,
            "NO IMAGE: the cell was asked about a picture it was never given"
        );
        assert_eq!(cuerpos[0]["texto"], "0.25, 0.75");
    }

    // An image that is only an address is refused with the reason, and nothing is sent.
    let error = backend
        .complete(
            CompletionRequest::greedy("0.5, 0.5", 8)
                .con_imagenes(&[String::from("https://example.org/cat.png")]),
        )
        .await
        .expect_err("a handler does not fetch");
    assert!(matches!(error, BackendError::Config(_)), "{error:?}");
    assert_eq!(cuerpos.lock().expect("lock").len(), 1);
}

#[tokio::test]
async fn what_a_handler_produced_besides_its_sentence_travels_in_the_reply() {
    let (direccion, _) = sidecar_falso().await;
    let concept = from_kind(
        BackendKind::PyTorch,
        &format!("http://{direccion}/LCM"),
        PLAZO,
    )
    .expect("a concept cell");
    let respuesta = concept
        .complete(CompletionRequest::greedy("One idea. Another idea.", 8))
        .await
        .expect("the concept handler answers");
    assert_eq!(
        respuesta.output,
        Some(serde_json::json!({ "kind": "vector", "vector": [1.0, 0.0] })),
        "the vector is the answer of a concept cell: it is not dropped for its description"
    );
}
