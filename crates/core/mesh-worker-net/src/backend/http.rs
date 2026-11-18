//! Cliente HTTP/1.1 mínimo para hablar con los motores de inferencia.
//!
//! # Por qué no `reqwest`
//!
//! Los tres motores que HECATE integra —`llama.cpp`, `vLLM` y `MLC-LLM`— exponen REST sobre
//! `localhost`. Lo único que hace falta es `POST` con un JSON y leer un JSON: ni TLS, ni
//! *cookies*, ni redirecciones, ni compresión. Traer `reqwest` con su pila de TLS para eso
//! añadiría decenas de dependencias transitivas a un proyecto que hasta ahora no tiene ninguna
//! fuera de `tokio`/`tonic`/`serde`, y con ellas una superficie de actualización que nadie
//! audita.
//!
//! Lo que sí se necesita está aquí: conexión, petición con `Content-Length`, y lectura del
//! cuerpo respetando `Content-Length` o `Transfer-Encoding: chunked`. Nada más.
//!
//! # Lo que este cliente no hace
//!
//! - **TLS.** Los motores se alcanzan en `127.0.0.1` o en la red local. Para un motor remoto
//!   tras TLS hace falta otra cosa, y decirlo es más útil que fingir que esto sirve.
//! - **Reutilización de conexión.** Cada petición abre y cierra. Con `Connection: close` el
//!   servidor no acumula sockets medio vivos, y el coste —un `connect` a loopback— es
//!   despreciable frente a generar un token.
//! - **Reintentos.** Quien llama decide; reintentar por dentro esconde el fallo y multiplica
//!   el trabajo del motor.

use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpStream;

use super::BackendError;

/// Endpoint HTTP ya troceado en host, puerto y ruta.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Endpoint {
    /// Host (`127.0.0.1`, `gpu-1.local`, ...).
    pub host: String,
    /// Puerto TCP.
    pub port: u16,
    /// Ruta con la barra inicial incluida.
    pub path: String,
}

impl Endpoint {
    /// Trocea una URL `http://host:puerto/ruta`.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si el esquema no es `http`, si falta el host o si el
    /// puerto no es un número válido.
    pub fn parse(url: &str) -> Result<Self, BackendError> {
        let Some(rest) = url.strip_prefix("http://") else {
            return Err(BackendError::Config(format!(
                "el endpoint {url} no es http:// (este cliente no habla TLS)"
            )));
        };
        let (authority, path) = match rest.split_once('/') {
            Some((authority, path)) => (authority, format!("/{path}")),
            None => (rest, "/".to_owned()),
        };
        let (host, port) = match authority.rsplit_once(':') {
            Some((host, port)) => {
                let port = port.parse::<u16>().map_err(|_| {
                    BackendError::Config(format!("puerto inválido en el endpoint {url}"))
                })?;
                (host, port)
            }
            None => (authority, 80),
        };
        if host.is_empty() {
            return Err(BackendError::Config(format!(
                "el endpoint {url} no declara host"
            )));
        }
        Ok(Self {
            host: host.to_owned(),
            port,
            path,
        })
    }

    fn authority(&self) -> String {
        if self.port == 80 {
            self.host.clone()
        } else {
            format!("{}:{}", self.host, self.port)
        }
    }
}

/// Respuesta HTTP ya leída.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HttpResponse {
    /// Código de estado.
    pub status: u16,
    /// Cuerpo completo.
    pub body: String,
}

impl HttpResponse {
    /// `true` si el estado es 2xx.
    #[must_use]
    pub const fn is_success(&self) -> bool {
        self.status >= 200 && self.status < 300
    }
}

/// Envía un `POST` con cuerpo JSON y devuelve la respuesta.
///
/// # Errors
/// Devuelve [`BackendError::Transport`] si la conexión o la escritura fallan, y
/// [`BackendError::Protocol`] si la respuesta no se puede interpretar como HTTP.
pub async fn post_json(
    endpoint: &Endpoint,
    body: &str,
    timeout: Duration,
) -> Result<HttpResponse, BackendError> {
    post_json_with_headers(endpoint, body, &[], timeout).await
}

/// Igual que [`post_json`] pero añadiendo cabeceras a la petición.
///
/// Existe por la autenticación del gossip: el receptor exige `Authorization: Bearer <token>` y
/// sin esta variante habría que duplicar la construcción de la petición (y con ella el riesgo de
/// que las dos copias se desincronicen en `Content-Length`, que es el error clásico de un cliente
/// HTTP escrito a mano).
///
/// Las cabeceras se escriben tal cual, así que quien llama responde de que el valor no lleve
/// `\r\n`: una inyección de cabeceras en este punto permitiría cambiar el destino de la petición.
/// Los valores que usa este repositorio son tokens de configuración, no datos de usuario.
///
/// # Errors
/// Las mismas que [`post_json`].
pub async fn post_json_with_headers(
    endpoint: &Endpoint,
    body: &str,
    extra_headers: &[(&str, &str)],
    timeout: Duration,
) -> Result<HttpResponse, BackendError> {
    intercambiar(
        endpoint,
        &peticion_post(endpoint, body, extra_headers),
        timeout,
    )
    .await
}

/// The bytes of a `POST` with a JSON body, ready to be written on a stream.
///
/// Public so that a caller that brings its own stream —TLS, in `hecate-node`— sends exactly the
/// request this client sends, instead of a second copy of it.
#[must_use]
pub fn peticion_post(endpoint: &Endpoint, body: &str, extra_headers: &[(&str, &str)]) -> String {
    let mut extra = String::new();
    for (name, value) in extra_headers {
        extra.push_str(name);
        extra.push_str(": ");
        extra.push_str(value);
        extra.push_str("\r\n");
    }
    format!(
        "POST {} HTTP/1.1\r\nHost: {}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nAccept: application/json\r\nConnection: close\r\n{extra}\r\n{}",
        endpoint.path,
        endpoint.authority(),
        body.len(),
        body
    )
}

/// The bytes of a `GET` without a body, ready to be written on a stream.
#[must_use]
pub fn peticion_get(endpoint: &Endpoint) -> String {
    format!(
        "GET {} HTTP/1.1\r\nHost: {}\r\nAccept: application/json\r\n\
         Connection: close\r\n\r\n",
        endpoint.path,
        endpoint.authority()
    )
}

/// Envía un `GET` sin cuerpo y devuelve la respuesta.
///
/// # Por qué existe
///
/// Porque no todas las rutas de los motores aceptan `POST`. El `/health` de `llama.cpp` —y el de
/// casi cualquier servidor— se sirve como `GET`: un `POST` recibe **404**, no un error de método,
/// y ese 404 es indistinguible de «el motor no está». El `mock` en proceso aceptaba cualquier
/// método, así que la salud del nodo se creía comprobada sin serlo hasta que se habló con un
/// binario real.
///
/// # Errors
/// Las mismas que [`post_json`].
pub async fn get(endpoint: &Endpoint, timeout: Duration) -> Result<HttpResponse, BackendError> {
    intercambiar(endpoint, &peticion_get(endpoint), timeout).await
}

/// A `GET` that carries extra headers: the health check of an engine that asks for a key.
///
/// # Errors
/// The same as [`get`].
pub async fn get_with_headers(
    endpoint: &Endpoint,
    extra_headers: &[(&str, &str)],
    timeout: Duration,
) -> Result<HttpResponse, BackendError> {
    let mut request = format!(
        "GET {} HTTP/1.1\r\nHost: {}\r\nAccept: application/json\r\nConnection: close\r\n",
        endpoint.path,
        endpoint.authority()
    );
    for (name, value) in extra_headers {
        request.push_str(name);
        request.push_str(": ");
        request.push_str(value);
        request.push_str("\r\n");
    }
    request.push_str("\r\n");
    intercambiar(endpoint, &request, timeout).await
}

/// Writes an already serialized request over plain TCP and reads the whole reply.
///
/// # Errors
/// [`BackendError::Transport`] if the connection, the write or the read fail or `timeout`
/// expires; [`BackendError::Protocol`] if the reply is not HTTP.
pub async fn intercambiar(
    endpoint: &Endpoint,
    request: &str,
    timeout: Duration,
) -> Result<HttpResponse, BackendError> {
    let exchange = async {
        let mut stream = TcpStream::connect((endpoint.host.as_str(), endpoint.port))
            .await
            .map_err(|source| {
                BackendError::Transport(format!(
                    "no se pudo conectar a {}:{}: {source}",
                    endpoint.host, endpoint.port
                ))
            })?;
        stream
            .set_nodelay(true)
            .map_err(|source| BackendError::Transport(source.to_string()))?;
        intercambiar_sobre(&mut stream, request).await
    };
    tokio::time::timeout(timeout, exchange).await.map_err(|_| {
        BackendError::Transport(format!(
            "el motor no respondió en {} ms",
            timeout.as_millis()
        ))
    })?
}

/// Writes an already serialized request on an **open** stream and reads the whole reply.
///
/// The stream is whatever the caller connected: a `TcpStream` here, a TLS stream in the peer
/// client of `hecate-node`. The caller owns the deadline.
///
/// # Errors
/// [`BackendError::Transport`] if the write or the read fail; [`BackendError::Protocol`] if the
/// reply is not HTTP.
pub async fn intercambiar_sobre<S>(
    stream: &mut S,
    request: &str,
) -> Result<HttpResponse, BackendError>
where
    S: tokio::io::AsyncRead + tokio::io::AsyncWrite + Unpin,
{
    stream
        .write_all(request.as_bytes())
        .await
        .map_err(|source| BackendError::Transport(source.to_string()))?;
    stream
        .flush()
        .await
        .map_err(|source| BackendError::Transport(source.to_string()))?;
    let mut raw = Vec::new();
    // A TLS peer may close without `close_notify`; what was read up to there is the reply if it
    // parses, and `parse_response` decides that.
    if let Err(source) = stream.read_to_end(&mut raw).await
        && raw.is_empty()
    {
        return Err(BackendError::Transport(source.to_string()));
    }
    parse_response(&raw)
}

fn parse_response(raw: &[u8]) -> Result<HttpResponse, BackendError> {
    let separator = raw
        .windows(4)
        .position(|window| window == b"\r\n\r\n")
        .ok_or_else(|| {
            BackendError::Protocol("la respuesta no tiene cabeceras completas".into())
        })?;
    let head = std::str::from_utf8(&raw[..separator])
        .map_err(|_| BackendError::Protocol("las cabeceras no son UTF-8".into()))?;
    let body_bytes = &raw[separator + 4..];

    let mut lines = head.split("\r\n");
    let status_line = lines
        .next()
        .ok_or_else(|| BackendError::Protocol("la respuesta está vacía".into()))?;
    let status = status_line
        .split_whitespace()
        .nth(1)
        .ok_or_else(|| BackendError::Protocol(format!("estado ilegible: {status_line}")))?
        .parse::<u16>()
        .map_err(|_| BackendError::Protocol(format!("estado ilegible: {status_line}")))?;

    let mut chunked = false;
    for line in lines {
        let Some((name, value)) = line.split_once(':') else {
            continue;
        };
        if name.eq_ignore_ascii_case("transfer-encoding")
            && value.trim().eq_ignore_ascii_case("chunked")
        {
            chunked = true;
        }
    }

    let body = if chunked {
        dechunk(body_bytes)?
    } else {
        String::from_utf8_lossy(body_bytes).into_owned()
    };
    Ok(HttpResponse { status, body })
}

/// Recompone un cuerpo `Transfer-Encoding: chunked`.
fn dechunk(mut raw: &[u8]) -> Result<String, BackendError> {
    let mut out = Vec::new();
    loop {
        let Some(line_end) = raw.windows(2).position(|window| window == b"\r\n") else {
            return Err(BackendError::Protocol("bloque sin tamaño".into()));
        };
        let size_text = std::str::from_utf8(&raw[..line_end])
            .map_err(|_| BackendError::Protocol("tamaño de bloque no UTF-8".into()))?;
        let size_text = size_text.split(';').next().unwrap_or(size_text).trim();
        let size = usize::from_str_radix(size_text, 16).map_err(|_| {
            BackendError::Protocol(format!("tamaño de bloque ilegible: {size_text}"))
        })?;
        raw = &raw[line_end + 2..];
        if size == 0 {
            break;
        }
        if raw.len() < size {
            return Err(BackendError::Protocol("bloque truncado".into()));
        }
        out.extend_from_slice(&raw[..size]);
        raw = raw.get(size + 2..).unwrap_or(&[]);
    }
    Ok(String::from_utf8_lossy(&out).into_owned())
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use tokio::net::TcpListener;

    #[test]
    fn endpoints_split_host_port_and_path() {
        let endpoint = Endpoint::parse("http://127.0.0.1:8080/completion").unwrap();
        assert_eq!(endpoint.host, "127.0.0.1");
        assert_eq!(endpoint.port, 8080);
        assert_eq!(endpoint.path, "/completion");

        let plain = Endpoint::parse("http://motor.local").unwrap();
        assert_eq!(plain.port, 80);
        assert_eq!(plain.path, "/");
    }

    #[test]
    fn a_non_http_endpoint_is_rejected() {
        let error = Endpoint::parse("https://motor.local:443/v1").unwrap_err();
        assert!(matches!(error, BackendError::Config(_)));
    }

    #[test]
    fn a_bad_port_is_rejected() {
        assert!(Endpoint::parse("http://motor.local:no/v1").is_err());
    }

    #[test]
    fn a_chunked_body_is_reassembled() {
        let body = dechunk(b"4\r\n{\"a\"\r\n3\r\n:1}\r\n0\r\n\r\n").unwrap();
        assert_eq!(body, "{\"a\":1}");
    }

    #[test]
    fn a_response_without_headers_is_a_protocol_error() {
        assert!(parse_response(b"no headers").is_err());
    }

    /// Servidor de un solo uso que responde con un cuerpo fijo.
    async fn one_shot(status_line: &'static str, body: &'static str) -> Endpoint {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept");
            let mut buffer = vec![0_u8; 4096];
            let _ = socket.read(&mut buffer).await;
            let response = format!(
                "HTTP/1.1 {status_line}\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
                body.len()
            );
            let _ = socket.write_all(response.as_bytes()).await;
            let _ = socket.shutdown().await;
        });
        Endpoint::parse(&format!("http://{address}/completion")).expect("endpoint")
    }

    #[tokio::test]
    async fn a_post_returns_the_body() {
        let endpoint = one_shot("200 OK", "{\"content\":\"hola\"}").await;
        let response = post_json(&endpoint, "{}", Duration::from_secs(5))
            .await
            .expect("respuesta");
        assert!(response.is_success());
        assert_eq!(response.body, "{\"content\":\"hola\"}");
    }

    #[tokio::test]
    async fn an_error_status_is_returned_not_swallowed() {
        let endpoint = one_shot("500 Internal Server Error", "{\"error\":\"boom\"}").await;
        let response = post_json(&endpoint, "{}", Duration::from_secs(5))
            .await
            .expect("respuesta");
        assert!(!response.is_success());
        assert_eq!(response.status, 500);
    }

    /// Servidor que **sólo** acepta `GET` y contesta 404 a cualquier otro método.
    ///
    /// Es lo que hace el `/health` real de `llama.cpp`, y la razón de que [`get`] exista.
    async fn get_only(
        status_line: &'static str,
        body: &'static str,
    ) -> (Endpoint, tokio::task::JoinHandle<String>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let handle = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept");
            let mut buffer = vec![0_u8; 4096];
            let read = socket.read(&mut buffer).await.expect("leer petición");
            let received = String::from_utf8_lossy(&buffer[..read]).into_owned();
            let is_get = received.starts_with("GET ");
            let (status, payload) = if is_get {
                (status_line, body)
            } else {
                ("404 Not Found", "{\"error\":\"ruta no encontrada\"}")
            };
            let response = format!(
                "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                payload.len()
            );
            let _ = socket.write_all(response.as_bytes()).await;
            let _ = socket.shutdown().await;
            received
        });
        let endpoint = Endpoint::parse(&format!("http://{address}/health")).expect("endpoint");
        (endpoint, handle)
    }

    #[tokio::test]
    async fn a_get_uses_the_get_method() {
        // Regresión: `LlamaCpp::health` hacía POST y el servidor real contestaba 404, que es
        // indistinguible de «motor ausente». El `mock` aceptaba cualquier método y lo ocultaba.
        let (endpoint, handle) = get_only("200 OK", "{\"status\":\"ok\"}").await;
        let response = get(&endpoint, Duration::from_secs(5))
            .await
            .expect("respuesta");
        assert!(response.is_success(), "un GET a /health debe ser 2xx");
        assert_eq!(response.body, "{\"status\":\"ok\"}");
        let received = handle.await.expect("el servidor termina");
        assert!(
            received.starts_with("GET /health "),
            "la petición debía empezar por GET: {received}"
        );
    }

    #[tokio::test]
    async fn a_post_to_a_get_only_route_is_a_404() {
        // El complemento del test anterior: si alguien vuelve a poner POST, esto lo dice.
        let (endpoint, _handle) = get_only("200 OK", "{\"status\":\"ok\"}").await;
        let response = post_json(&endpoint, "{}", Duration::from_secs(5))
            .await
            .expect("respuesta");
        assert_eq!(response.status, 404);
    }
}
