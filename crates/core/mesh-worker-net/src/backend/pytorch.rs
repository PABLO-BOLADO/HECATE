//! Adapter of the `py_torch` sidecar: any model that has a handler, behind one HTTP frontier.
//!
//! # Why this exists
//!
//! The pool of prompt 103-bis declares cells whose model is not a text-in, text-out engine: one
//! segments an image, one answers with a robot action, one works on sentence vectors. Writing
//! one adapter per model would put three model-specific clients in the control plane. Instead
//! the data plane runs a sidecar (`python/hecate/handlers/sidecar.py`) where each **type** of
//! model has a handler of two functions, and the control plane speaks one small protocol to it:
//!
//! ```text
//! POST /v1/handle   {"tipo": "SAM", "texto": "...", "imagen_b64": "...", "vector": [...]}
//!   200  {"tipo": "texto_y_mascara", "texto": "...", "mascara": [[0, 5], [1, 2]], ...}
//!   400  the input does not match what the handler declares
//!   404  no handler for that type
//!   503  the model could not be loaded or run, with the reason
//! ```
//!
//! The reply always carries a `texto`: it is what the tissue composes. The mask, the action or
//! the vector travel beside it, untouched.
//!
//! # What it does not do
//!
//! It does not run a model and it does not start the sidecar. And it never turns a `503` into
//! an answer: a cell whose model is not on the machine is a [`BackendError::Engine`] with the
//! sidecar's reason, readable as exactly that.

use std::time::Duration;

use async_trait::async_trait;
use serde::Deserialize;

use super::http::{Endpoint, get, post_json};
use super::{BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend};

/// Path of the sidecar's only working route.
pub const HANDLE_PATH: &str = "/v1/handle";

/// The types of model the sidecar has a handler for. The same three as
/// `hecate.handlers.REGISTRO`; a type outside this list is refused when the client is built.
pub const TIPOS: [&str; 3] = ["SAM", "LAM", "LCM"];

/// What the tissue hands to a handler. Only the fields the handler's type declares are read.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct EntradaDeHandler {
    /// Text: an instruction, sentences, or a point `x,y` for a segmentation.
    pub texto: Option<String>,
    /// The bytes of an image file, as they are on disk.
    pub imagen: Option<Vec<u8>>,
    /// A concept the tissue already holds as a vector.
    pub vector: Option<Vec<f64>>,
}

/// What a handler hands back. `texto` is always present.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct SalidaDeHandler {
    /// `texto`, `texto_y_mascara`, `accion` or `vector`.
    pub tipo: String,
    /// The sentence the tissue composes.
    pub texto: String,
    /// Run-length pairs `(value, length)` of a mask read row by row.
    #[serde(default)]
    pub mascara: Option<Vec<(u8, u64)>>,
    /// The numbers of an action.
    #[serde(default)]
    pub accion: Option<Vec<f64>>,
    /// A vector.
    #[serde(default)]
    pub vector: Option<Vec<f64>>,
}

impl SalidaDeHandler {
    /// What the handler produced besides its sentence, as it travels in a reply of the tissue:
    /// `{"kind": "texto_y_mascara", "mask": [[value, length], …]}`, with `action` or `vector`
    /// for the other types. Only what the handler returned is present.
    #[must_use]
    pub fn output(&self) -> serde_json::Value {
        let mut output = serde_json::json!({ "kind": self.tipo });
        if let Some(mask) = &self.mascara {
            output["mask"] = serde_json::json!(mask);
        }
        if let Some(action) = &self.accion {
            output["action"] = serde_json::json!(action);
        }
        if let Some(vector) = &self.vector {
            output["vector"] = serde_json::json!(vector);
        }
        output
    }
}

/// Client of the `py_torch` sidecar for one type of model.
#[derive(Debug, Clone)]
pub struct PyTorchSidecar {
    endpoint: Endpoint,
    url: String,
    tipo: String,
    timeout: Duration,
}

impl PyTorchSidecar {
    /// Builds the client for a sidecar and one type of model.
    ///
    /// # Errors
    /// [`BackendError::Config`] if the URL is not valid or the type has no handler.
    pub fn new(url: &str, tipo: &str, timeout: Duration) -> Result<Self, BackendError> {
        if !TIPOS.contains(&tipo) {
            return Err(BackendError::Config(format!(
                "no handler for the model type `{tipo}` (registered: {})",
                TIPOS.join(", ")
            )));
        }
        let mut endpoint = Endpoint::parse(url)?;
        endpoint.path = String::from(HANDLE_PATH);
        Ok(Self {
            endpoint,
            url: url.to_owned(),
            tipo: tipo.to_owned(),
            timeout,
        })
    }

    /// Builds the client from an endpoint whose last path segment names the type, as a pool
    /// cell declares it: `http://127.0.0.1:8791/SAM`.
    ///
    /// # Errors
    /// [`BackendError::Config`] if the URL is not valid or names no registered type.
    pub fn from_endpoint(url: &str, timeout: Duration) -> Result<Self, BackendError> {
        let tipo = Endpoint::parse(url)?
            .path
            .trim_matches('/')
            .rsplit('/')
            .next()
            .unwrap_or_default()
            .to_owned();
        Self::new(url, &tipo, timeout)
    }

    /// The type of model this client asks for.
    #[must_use]
    pub fn tipo(&self) -> &str {
        &self.tipo
    }

    /// One exchange with the handler of this client's type.
    ///
    /// # Errors
    /// [`BackendError::Engine`] with the sidecar's status and body for anything that is not a
    /// `200` —a refused input, a model that is not available—; [`BackendError::Protocol`] if a
    /// `200` does not carry the contract; [`BackendError::Transport`] if the sidecar is not
    /// reachable.
    pub async fn manejar(
        &self,
        entrada: &EntradaDeHandler,
    ) -> Result<SalidaDeHandler, BackendError> {
        let codificada = entrada.imagen.as_deref().map(base64);
        self.enviar(
            entrada.texto.as_deref(),
            codificada.as_deref(),
            entrada.vector.as_deref(),
        )
        .await
    }

    /// The exchange itself, with the image already in base64: a request of the tissue carries
    /// its image that way, and decoding it to encode it again would be work for nothing.
    async fn enviar(
        &self,
        texto: Option<&str>,
        imagen_b64: Option<&str>,
        vector: Option<&[f64]>,
    ) -> Result<SalidaDeHandler, BackendError> {
        let mut cuerpo = serde_json::json!({ "tipo": self.tipo });
        if let Some(texto) = texto {
            cuerpo["texto"] = serde_json::json!(texto);
        }
        if let Some(imagen) = imagen_b64 {
            cuerpo["imagen_b64"] = serde_json::json!(imagen);
        }
        if let Some(vector) = vector {
            cuerpo["vector"] = serde_json::json!(vector);
        }
        let respuesta = post_json(&self.endpoint, &cuerpo.to_string(), self.timeout).await?;
        if !respuesta.is_success() {
            return Err(BackendError::Engine {
                status: respuesta.status,
                body: respuesta.body,
            });
        }
        serde_json::from_str(&respuesta.body)
            .map_err(|error| BackendError::Protocol(format!("respuesta de py_torch: {error}")))
    }
}

#[async_trait]
impl InferenceBackend for PyTorchSidecar {
    fn kind(&self) -> BackendKind {
        BackendKind::PyTorch
    }

    fn endpoint(&self) -> &str {
        &self.url
    }

    /// A request of the tissue: the prompt is the handler's `texto` and the first image of the
    /// request is its image. A type that needs an image and is given none refuses with its own
    /// reason (`400`), which reaches the caller as it is.
    ///
    /// # Why the image is read here
    ///
    /// This method used to send the prompt alone. A segmentation or an action cell started as a
    /// node therefore never saw the picture a request carried: it answered `400 … needs the
    /// bytes of an image` to every question, and the only way to hand it one was to call
    /// [`PyTorchSidecar::manejar`] from a test. The types were built and could not be asked.
    async fn complete(
        &self,
        request: CompletionRequest,
    ) -> Result<CompletionResponse, BackendError> {
        let imagen = request
            .images
            .first()
            .map(|url| carried_image(url))
            .transpose()?;
        let salida = self.enviar(Some(&request.prompt), imagen, None).await?;
        Ok(CompletionResponse {
            output: Some(salida.output()),
            text: salida.texto,
            // A handler does not generate tokens: there is no count to report and no
            // probability to turn into a confidence. `None`, not a stand-in.
            tokens: None,
            latency_ms: None,
            backend: BackendKind::PyTorch,
            confianza: None,
        })
    }

    /// The sidecar is healthy when it answers `/health` **and** does not report this client's
    /// type as unavailable. A type that is simply not loaded yet is healthy: it loads on its
    /// first request.
    async fn health(&self) -> Result<(), BackendError> {
        let mut endpoint = self.endpoint.clone();
        endpoint.path = String::from("/health");
        let respuesta = get(&endpoint, self.timeout).await?;
        if !respuesta.is_success() {
            return Err(BackendError::Engine {
                status: respuesta.status,
                body: respuesta.body,
            });
        }
        let informe: serde_json::Value = serde_json::from_str(&respuesta.body)
            .map_err(|error| BackendError::Protocol(format!("salud de py_torch: {error}")))?;
        match informe["tipos"][&self.tipo].as_str() {
            Some(estado) if estado.starts_with("no_disponible") => Err(BackendError::Engine {
                status: 503,
                body: estado.to_owned(),
            }),
            Some(_) => Ok(()),
            None => Err(BackendError::Protocol(format!(
                "the sidecar does not report the type `{}`",
                self.tipo
            ))),
        }
    }
}

/// The base64 of an image a request carries inside itself (`data:image/png;base64,…`).
///
/// # Errors
/// [`BackendError::Config`] for an image given as an address: a handler reads bytes, and this
/// adapter does not go out to fetch what a request points at.
fn carried_image(url: &str) -> Result<&str, BackendError> {
    url.strip_prefix("data:")
        .and_then(|rest| rest.split_once(";base64,"))
        .map(|(_, payload)| payload)
        .filter(|payload| !payload.is_empty())
        .ok_or_else(|| {
            BackendError::Config(String::from(
                "a handler cell reads an image carried in the request (a `data:` URL in \
                 base64), not an address",
            ))
        })
}

const ALFABETO: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/// Standard base64 with padding. Twenty lines instead of a dependency for one field.
#[must_use]
pub fn base64(datos: &[u8]) -> String {
    let mut salida = String::with_capacity(datos.len().div_ceil(3) * 4);
    for trozo in datos.chunks(3) {
        let b0 = trozo[0];
        let b1 = trozo.get(1).copied().unwrap_or(0);
        let b2 = trozo.get(2).copied().unwrap_or(0);
        let indices = [
            b0 >> 2,
            ((b0 & 0b11) << 4) | (b1 >> 4),
            ((b1 & 0b1111) << 2) | (b2 >> 6),
            b2 & 0b11_1111,
        ];
        for (posicion, indice) in indices.iter().enumerate() {
            if posicion <= trozo.len() {
                salida.push(char::from(ALFABETO[usize::from(*indice)]));
            } else {
                salida.push('=');
            }
        }
    }
    salida
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn base64_matches_the_standard_vectors() {
        // RFC 4648, section 10.
        for (entrada, esperado) in [
            ("", ""),
            ("f", "Zg=="),
            ("fo", "Zm8="),
            ("foo", "Zm9v"),
            ("foob", "Zm9vYg=="),
            ("fooba", "Zm9vYmE="),
            ("foobar", "Zm9vYmFy"),
        ] {
            assert_eq!(base64(entrada.as_bytes()), esperado, "{entrada}");
        }
        assert_eq!(base64(&[0xff, 0xfe, 0xfd]), "//79");
    }

    #[test]
    fn a_type_without_a_handler_is_refused_when_the_client_is_built() {
        let error = PyTorchSidecar::new("http://127.0.0.1:8791", "LLM", Duration::from_secs(1));
        assert!(matches!(error, Err(BackendError::Config(mensaje)) if mensaje.contains("`LLM`")));
        let cliente =
            PyTorchSidecar::from_endpoint("http://127.0.0.1:8791/SAM", Duration::from_secs(1));
        assert_eq!(
            cliente
                .map(|cliente| cliente.tipo().to_owned())
                .ok()
                .as_deref(),
            Some("SAM")
        );
        assert!(
            PyTorchSidecar::from_endpoint("http://127.0.0.1:8791", Duration::from_secs(1)).is_err()
        );
    }
}
