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

use std::sync::atomic::{AtomicU64, Ordering};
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
    /// Whether the engine is reached over TLS (`https://`).
    pub tls: bool,
}

/// Environment variable with a PEM file of extra authorities to trust for an `https://` engine.
///
/// The public authorities are compiled in. This is for an engine behind a private authority: a
/// gateway of one's own, or the fake server of a test.
pub const ENGINE_CA_VARIABLE: &str = "HECATE_ENGINE_CA";

/// The TLS configuration for engines, built once per process.
///
/// # Errors
/// [`BackendError::Config`] if [`ENGINE_CA_VARIABLE`] names a file that cannot be read or holds
/// no certificate: an operator who asked for an authority and did not get it must be told, not
/// left with a handshake that fails for a reason nobody printed.
fn engine_tls() -> Result<std::sync::Arc<tokio_rustls::rustls::ClientConfig>, BackendError> {
    static CONFIG: std::sync::OnceLock<
        Result<std::sync::Arc<tokio_rustls::rustls::ClientConfig>, String>,
    > = std::sync::OnceLock::new();
    CONFIG
        .get_or_init(|| {
            let mut roots = tokio_rustls::rustls::RootCertStore::empty();
            roots.extend(webpki_roots::TLS_SERVER_ROOTS.iter().cloned());
            if let Some(path) = std::env::var_os(ENGINE_CA_VARIABLE) {
                let pem = std::fs::read(&path).map_err(|error| {
                    format!("{ENGINE_CA_VARIABLE}={}: {error}", path.to_string_lossy())
                })?;
                let mut added = 0_usize;
                for certificate in rustls_pemfile::certs(&mut pem.as_slice()) {
                    let certificate = certificate.map_err(|error| {
                        format!("{ENGINE_CA_VARIABLE}={}: {error}", path.to_string_lossy())
                    })?;
                    roots.add(certificate).map_err(|error| {
                        format!("{ENGINE_CA_VARIABLE}={}: {error}", path.to_string_lossy())
                    })?;
                    added += 1;
                }
                if added == 0 {
                    return Err(format!(
                        "{ENGINE_CA_VARIABLE}={} holds no certificate",
                        path.to_string_lossy()
                    ));
                }
            }
            let config = tokio_rustls::rustls::ClientConfig::builder_with_provider(
                std::sync::Arc::new(tokio_rustls::rustls::crypto::ring::default_provider()),
            )
            .with_safe_default_protocol_versions()
            .map_err(|error| format!("TLS versions: {error}"))?
            .with_root_certificates(roots)
            .with_no_client_auth();
            Ok(std::sync::Arc::new(config))
        })
        .clone()
        .map_err(BackendError::Config)
}

impl Endpoint {
    /// Trocea una URL `http://host:puerto/ruta`.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si el esquema no es `http`, si falta el host o si el
    /// puerto no es un número válido.
    pub fn parse(url: &str) -> Result<Self, BackendError> {
        // `https://` is an engine that is not on this machine: a remote cell. The certificate of
        // the server is verified against the public authorities; see [`engine_tls`].
        let (rest, tls) = if let Some(rest) = url.strip_prefix("http://") {
            (rest, false)
        } else if let Some(rest) = url.strip_prefix("https://") {
            (rest, true)
        } else {
            return Err(BackendError::Config(format!(
                "el endpoint {url} no es http:// ni https://"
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
            None => (authority, if tls { 443 } else { 80 }),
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
            tls,
        })
    }

    fn authority(&self) -> String {
        if self.port == if self.tls { 443 } else { 80 } {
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
    /// How long the other end asked to be left alone before it is asked again (`Retry-After`,
    /// in whole seconds). `None` when it said nothing, or said it as a date: a date is read
    /// against a clock this client does not share with the service.
    pub retry_after: Option<Duration>,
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
    // The connection is kept for the next question when the other end agrees, with TLS and
    // without it. A cell that is a service far away paid a handshake a question; the engine
    // of this machine paid a new socket a question, and it is asked by every cell of every
    // round. A question that is given up on drops its connection, which is how an engine is
    // told to stop writing, and a dropped connection is never one that is kept.
    let request = post_request(endpoint, body, extra_headers, "keep-alive");
    intercambiar_persistente(endpoint, &request, timeout).await
}

/// The bytes of a `POST` with a JSON body, ready to be written on a stream.
///
/// Public so that a caller that brings its own stream —TLS, in `hecate-node`— sends exactly the
/// request this client sends, instead of a second copy of it.
#[must_use]
pub fn peticion_post(endpoint: &Endpoint, body: &str, extra_headers: &[(&str, &str)]) -> String {
    post_request(endpoint, body, extra_headers, "close")
}

/// As [`peticion_post`], asking the other end to keep the connection: written once, instead
/// of written to close and then copied whole, body and all, to change one word.
#[must_use]
pub fn peticion_post_kept(
    endpoint: &Endpoint,
    body: &str,
    extra_headers: &[(&str, &str)],
) -> String {
    post_request(endpoint, body, extra_headers, "keep-alive")
}

fn post_request(
    endpoint: &Endpoint,
    body: &str,
    extra_headers: &[(&str, &str)],
    connection: &str,
) -> String {
    let mut extra = String::new();
    for (name, value) in extra_headers {
        extra.push_str(name);
        extra.push_str(": ");
        extra.push_str(value);
        extra.push_str("\r\n");
    }
    format!(
        "POST {} HTTP/1.1\r\nHost: {}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nAccept: application/json\r\nConnection: {connection}\r\n{extra}\r\n{}",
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
        if !endpoint.tls {
            return intercambiar_sobre(&mut stream, request).await;
        }
        let name = tokio_rustls::rustls::pki_types::ServerName::try_from(endpoint.host.clone())
            .map_err(|error| {
                BackendError::Config(format!(
                    "`{}` is not a name a certificate can be verified against: {error}",
                    endpoint.host
                ))
            })?;
        let mut secured = tokio_rustls::TlsConnector::from(engine_tls()?)
            .connect(name, stream)
            .await
            .map_err(|error| {
                BackendError::Transport(format!(
                    "TLS handshake with {}:{} failed: {error}",
                    endpoint.host, endpoint.port
                ))
            })?;
        intercambiar_sobre(&mut secured, request).await
    };
    tokio::time::timeout(timeout, exchange).await.map_err(|_| {
        BackendError::Transport(format!(
            "el motor no respondió en {} ms",
            timeout.as_millis()
        ))
    })?
}

/// How long a connection that is not in use is kept before it is thrown away unused.
pub const POOL_IDLE: Duration = Duration::from_secs(15);

/// Connections kept open per destination.
pub const POOL_PER_DESTINATION: usize = 8;

/// The connections this process keeps open towards other nodes, by `host:port`.
type Pool = std::sync::Mutex<
    std::collections::HashMap<(String, u16), Vec<(TcpStream, std::time::Instant)>>,
>;

fn pool() -> &'static Pool {
    static POOL: std::sync::OnceLock<Pool> = std::sync::OnceLock::new();
    POOL.get_or_init(Pool::default)
}

/// A connection to `endpoint` that was kept from an earlier exchange, if there is a fresh one.
fn pooled(endpoint: &Endpoint) -> Option<TcpStream> {
    let mut pool = pool()
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let key = (endpoint.host.clone(), endpoint.port);
    let kept = pool.get_mut(&key)?;
    let mut found = None;
    while let Some((stream, since)) = kept.pop() {
        if since.elapsed() < POOL_IDLE {
            found = Some(stream);
            break;
        }
    }
    // A destination with nothing kept is forgotten: the table does not grow with every
    // address this process ever spoke to.
    if kept.is_empty() {
        pool.remove(&key);
    }
    found
}

/// Puts a connection back for the next exchange with `endpoint`.
fn keep(endpoint: &Endpoint, stream: TcpStream) {
    let mut pool = pool()
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let kept = pool
        .entry((endpoint.host.clone(), endpoint.port))
        .or_default();
    if kept.len() < POOL_PER_DESTINATION {
        kept.push((stream, std::time::Instant::now()));
    }
}

/// The blank line a reply in chunks ends with, after its last chunk.
const END_OF_CHUNKS: &[u8] = &[13, 10, 13, 10];

/// What the peer said when a kept connection turned out to be closed: nothing at all.
pub const CLOSED_BEFORE_REPLYING: &str = "the connection was closed before any reply";

/// Reads one whole reply off a connection that stays open: the head, then exactly the body the
/// head announces. Returns the reply and whether the connection can be used again.
///
/// The stream is whatever carries the connection: the socket, or the socket under TLS (the
/// client of the peers keeps those too, `hecate-node/src/par.rs`).
///
/// # Errors
/// [`BackendError::Protocol`] with [`CLOSED_BEFORE_REPLYING`] when the peer had closed the
/// connection and not one byte came back; [`BackendError::Protocol`] or
/// [`BackendError::Transport`] when the reply is cut or is not HTTP.
pub async fn read_framed<S>(stream: &mut S) -> Result<(HttpResponse, bool), BackendError>
where
    S: tokio::io::AsyncRead + Unpin,
{
    let transport = |source: std::io::Error| BackendError::Transport(source.to_string());
    let mut raw: Vec<u8> = Vec::new();
    let mut buffer = vec![0_u8; 16 * 1024];
    let head_end = loop {
        if let Some(at) = raw.windows(4).position(|window| window == b"\r\n\r\n") {
            break at;
        }
        let read = match stream.read(&mut buffer).await {
            Ok(read) => read,
            // Reset before a single byte of reply: the same as closed.
            Err(_) if raw.is_empty() => 0,
            Err(source) => return Err(transport(source)),
        };
        if read == 0 {
            return Err(BackendError::Protocol(if raw.is_empty() {
                CLOSED_BEFORE_REPLYING.into()
            } else {
                "la respuesta no tiene cabeceras completas".into()
            }));
        }
        raw.extend_from_slice(&buffer[..read]);
    };
    let head = String::from_utf8_lossy(&raw[..head_end]).into_owned();
    let header = |name: &str| {
        head.lines().skip(1).find_map(|line| {
            line.split_once(':')
                .filter(|(key, _)| key.trim().eq_ignore_ascii_case(name))
                .map(|(_, value)| value.trim().to_ascii_lowercase())
        })
    };
    let length = header("content-length").and_then(|value| value.parse::<usize>().ok());
    let chunked = header("transfer-encoding").is_some_and(|value| value == "chunked");
    let stays = header("connection").is_some_and(|value| value.contains("keep-alive"));
    if let (Some(length), false) = (length, chunked) {
        let wanted = head_end + 4 + length;
        while raw.len() < wanted {
            let read = stream.read(&mut buffer).await.map_err(transport)?;
            if read == 0 {
                return Err(BackendError::Protocol("la respuesta llegó cortada".into()));
            }
            raw.extend_from_slice(&buffer[..read]);
        }
        raw.truncate(wanted);
        return Ok((parse_response(&raw)?, stays));
    }
    if chunked {
        // A reply in chunks ends at its last chunk, not when the peer closes: on a connection
        // that is kept the peer does not close, and waiting for it to was waiting for the
        // deadline. Every service that streams its replies in chunks answers this way; a cell
        // that is such a service stopped answering once its connection was kept.
        let mut chunks = Dechunker::default();
        let mut payload = Vec::new();
        chunks.feed(&raw[head_end + 4..], &mut payload)?;
        // Read to the blank line after the last chunk, so that nothing of this reply is left
        // on the connection for the next one to trip on.
        while !(chunks.finished && raw.ends_with(END_OF_CHUNKS)) {
            let read = stream.read(&mut buffer).await.map_err(transport)?;
            if read == 0 {
                if chunks.finished {
                    break;
                }
                return Err(BackendError::Protocol("la respuesta llegó cortada".into()));
            }
            chunks.feed(&buffer[..read], &mut payload)?;
            raw.extend_from_slice(&buffer[..read]);
        }
        return Ok((parse_response(&raw)?, stays));
    }
    // No length to count and no chunks: the reply ends when the peer closes, and the
    // connection with it.
    let _ = stream.read_to_end(&mut raw).await;
    Ok((parse_response(&raw)?, false))
}

/// One request and its reply on a connection that may be kept: on `reused` if there is one, on
/// a connection `connect` opens if not. Returns the reply, the connection when the peer agreed
/// to keep it, and whether the request went out on a kept one.
///
/// A kept connection the peer closed in the meantime is found out on its first use and the
/// exchange is made once more on a new one: nothing had been sent that the peer could have
/// acted on. Anything else —a reply cut half-way, a read that failed after bytes arrived— may
/// be a request the peer acted on, and asking twice would be two generations, or one checked
/// answer counted twice.
///
/// # Errors
/// What `connect` returns; [`BackendError::Transport`] if the write or the read fail;
/// [`BackendError::Protocol`] if the reply is not HTTP.
pub async fn exchange_kept<S, C, F>(
    mut reused: Option<S>,
    connect: C,
    request: &str,
) -> Result<(HttpResponse, Option<S>, bool), BackendError>
where
    S: tokio::io::AsyncRead + tokio::io::AsyncWrite + Unpin,
    C: Fn() -> F,
    F: std::future::Future<Output = Result<S, BackendError>>,
{
    loop {
        let was_kept = reused.is_some();
        let mut stream = match reused.take() {
            Some(stream) => stream,
            None => connect().await?,
        };
        let written = async {
            stream.write_all(request.as_bytes()).await?;
            stream.flush().await
        }
        .await;
        let outcome = match written {
            Ok(()) => read_framed(&mut stream).await,
            // The request did not go out on a kept connection: the peer had closed it.
            Err(_) if was_kept => continue,
            Err(source) => return Err(BackendError::Transport(source.to_string())),
        };
        match outcome {
            Ok((response, true)) => return Ok((response, Some(stream), was_kept)),
            Ok((response, false)) => {
                // An orderly end: the peer is told, not left to find out.
                let _ = stream.shutdown().await;
                return Ok((response, None, was_kept));
            }
            Err(BackendError::Protocol(why)) if was_kept && why == CLOSED_BEFORE_REPLYING => {}
            Err(error) => return Err(error),
        }
    }
}

/// A connection to an engine under TLS.
type Secured = tokio_rustls::client::TlsStream<TcpStream>;

/// The TLS connections this process keeps open towards engines, by `host:port`.
type SecuredPool =
    std::sync::Mutex<std::collections::HashMap<(String, u16), Vec<(Secured, std::time::Instant)>>>;

fn secured_pool() -> &'static SecuredPool {
    static POOL: std::sync::OnceLock<SecuredPool> = std::sync::OnceLock::new();
    POOL.get_or_init(SecuredPool::default)
}

/// Handshakes made with engines, and requests to them that needed none.
static ENGINE_HANDSHAKES: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
static ENGINE_REUSED: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);

/// What the TLS towards engines cost this process: `(handshakes made, requests that went out
/// on a connection kept from an earlier one)`.
#[must_use]
pub fn engine_tls_cost() -> (u64, u64) {
    (
        ENGINE_HANDSHAKES.load(std::sync::atomic::Ordering::Relaxed),
        ENGINE_REUSED.load(std::sync::atomic::Ordering::Relaxed),
    )
}

/// Opens a socket to `endpoint`.
async fn connect_plain(endpoint: &Endpoint) -> Result<TcpStream, BackendError> {
    let stream = TcpStream::connect((endpoint.host.as_str(), endpoint.port))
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
    Ok(stream)
}

/// Opens a socket to `endpoint` and verifies the engine behind it.
async fn connect_secured(endpoint: &Endpoint) -> Result<Secured, BackendError> {
    let stream = connect_plain(endpoint).await?;
    let name = tokio_rustls::rustls::pki_types::ServerName::try_from(endpoint.host.clone())
        .map_err(|error| {
            BackendError::Config(format!(
                "`{}` is not a name a certificate can be verified against: {error}",
                endpoint.host
            ))
        })?;
    let secured = tokio_rustls::TlsConnector::from(engine_tls()?)
        .connect(name, stream)
        .await
        .map_err(|error| {
            BackendError::Transport(format!(
                "TLS handshake with {}:{} failed: {error}",
                endpoint.host, endpoint.port
            ))
        })?;
    ENGINE_HANDSHAKES.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    Ok(secured)
}

/// As [`intercambiar`], on a connection that is kept open for the next exchange with the same
/// destination, when the destination agrees to keep it, with TLS or without it.
///
/// `request` has to ask for it (`Connection: keep-alive`); a peer that answers `close`, or
/// without a length, is not kept.
///
/// # Errors
/// The same as [`intercambiar`].
pub async fn intercambiar_persistente(
    endpoint: &Endpoint,
    request: &str,
    timeout: Duration,
) -> Result<HttpResponse, BackendError> {
    let key = (endpoint.host.clone(), endpoint.port);
    let exchange = async {
        if endpoint.tls {
            let reused = {
                let mut pool = secured_pool()
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                let mut found = None;
                if let Some(kept) = pool.get_mut(&key) {
                    while let Some((stream, since)) = kept.pop() {
                        if since.elapsed() < POOL_IDLE {
                            found = Some(stream);
                            break;
                        }
                    }
                    if kept.is_empty() {
                        pool.remove(&key);
                    }
                }
                found
            };
            let (response, stays, was_kept) =
                exchange_kept(reused, || connect_secured(endpoint), request).await?;
            if was_kept {
                ENGINE_REUSED.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            }
            if let Some(stream) = stays {
                let mut pool = secured_pool()
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                let kept = pool.entry(key).or_default();
                if kept.len() < POOL_PER_DESTINATION {
                    kept.push((stream, std::time::Instant::now()));
                }
            }
            return Ok(response);
        }
        let (response, stays, _) =
            exchange_kept(pooled(endpoint), || connect_plain(endpoint), request).await?;
        if let Some(stream) = stays {
            keep(endpoint, stream);
        }
        Ok(response)
    };
    tokio::time::timeout(timeout, exchange).await.map_err(|_| {
        BackendError::Transport(format!(
            "el motor no respondió en {} ms",
            timeout.as_millis()
        ))
    })?
}

/// Reassembles a `Transfer-Encoding: chunked` body **as it arrives**: bytes go in in whatever
/// pieces the socket delivers, the payload comes out, and a chunk cut in two by a read is
/// carried over to the next.
#[derive(Debug, Default)]
pub struct Dechunker {
    /// Bytes of the current chunk still to come. `None` while the size line is being read.
    remaining: Option<usize>,
    /// The size line, as far as it has arrived.
    size_line: Vec<u8>,
    /// The line break after a chunk's data that is still to be skipped.
    skip: usize,
    /// The last chunk (size zero) has been seen.
    pub finished: bool,
}

impl Dechunker {
    /// Feeds bytes off the wire and appends the payload they carry to `out`.
    ///
    /// # Errors
    /// [`BackendError::Protocol`] when a size line is not a hexadecimal number.
    pub fn feed(&mut self, mut bytes: &[u8], out: &mut Vec<u8>) -> Result<(), BackendError> {
        while !bytes.is_empty() && !self.finished {
            if self.skip > 0 {
                let skipped = self.skip.min(bytes.len());
                self.skip -= skipped;
                bytes = &bytes[skipped..];
                continue;
            }
            match self.remaining {
                None => {
                    let Some(end) = bytes.iter().position(|byte| *byte == b'\n') else {
                        self.size_line.extend_from_slice(bytes);
                        return Ok(());
                    };
                    self.size_line.extend_from_slice(&bytes[..end]);
                    bytes = &bytes[end + 1..];
                    let line = String::from_utf8_lossy(&self.size_line).into_owned();
                    self.size_line.clear();
                    let text = line.split(';').next().unwrap_or("").trim();
                    let size = usize::from_str_radix(text, 16).map_err(|_| {
                        BackendError::Protocol(format!("tamaño de bloque ilegible: {text}"))
                    })?;
                    if size == 0 {
                        self.finished = true;
                    } else {
                        self.remaining = Some(size);
                    }
                }
                Some(left) => {
                    let taken = left.min(bytes.len());
                    out.extend_from_slice(&bytes[..taken]);
                    bytes = &bytes[taken..];
                    if taken == left {
                        self.remaining = None;
                        self.skip = 2;
                    } else {
                        self.remaining = Some(left - taken);
                    }
                }
            }
        }
        Ok(())
    }
}

/// Posts JSON and hands every event of a server-sent-events reply to `on_event` **as it
/// arrives**, instead of after the engine has finished.
///
/// # Why it exists
///
/// Every exchange with an engine read the reply to its end before returning. Asked to stream,
/// an engine writes each token as it generates it, and all of them sat in this client until the
/// last: the time to the first token was the time to the whole answer, whatever the caller's
/// connection could have shown.
///
/// `on_event` receives the text after `data:` of each event, without the terminator `[DONE]`.
/// A reply that is not a `2xx` is read whole and returned with its body, and `on_event` is not
/// called; nor is it for a `2xx` that is not a stream of events, which is returned whole. A
/// `2xx` stream returns with an empty body: what it carried went through `on_event`.
///
/// Plain TCP only: an engine behind TLS is asked without streaming.
///
/// # Errors
/// [`BackendError::Config`] for a TLS endpoint; [`BackendError::Transport`] if the connection,
/// the write or a read fail, `timeout` expires, or the stream is cut: a body sent in chunks
/// that stops before its last chunk, or one that is not in chunks and ends without the last
/// event (`[DONE]`); [`BackendError::Protocol`] if the reply is not HTTP.
pub async fn post_json_events(
    endpoint: &Endpoint,
    body: &str,
    timeout: Duration,
    on_event: &mut (dyn FnMut(&str) + Send),
) -> Result<HttpResponse, BackendError> {
    post_json_events_with_headers(endpoint, body, &[], timeout, on_event).await
}

/// As [`post_json_events`], with extra headers: the token of a tissue, for a caller that reads
/// a node's stream.
///
/// # Errors
/// The same as [`post_json_events`].
pub async fn post_json_events_with_headers(
    endpoint: &Endpoint,
    body: &str,
    extra_headers: &[(&str, &str)],
    timeout: Duration,
    on_event: &mut (dyn FnMut(&str) + Send),
) -> Result<HttpResponse, BackendError> {
    if endpoint.tls {
        return Err(BackendError::Config(
            "events are read as they arrive over plain TCP only".into(),
        ));
    }
    let mut headers: Vec<(&str, &str)> = vec![("Accept", "text/event-stream")];
    headers.extend_from_slice(extra_headers);
    let request = peticion_post(endpoint, body, &headers);
    let exchange = async {
        let transport = |source: std::io::Error| BackendError::Transport(source.to_string());
        let mut stream = TcpStream::connect((endpoint.host.as_str(), endpoint.port))
            .await
            .map_err(|source| {
                BackendError::Transport(format!(
                    "no se pudo conectar a {}:{}: {source}",
                    endpoint.host, endpoint.port
                ))
            })?;
        stream.set_nodelay(true).map_err(transport)?;
        events_over(&mut stream, &request, on_event).await
    };
    tokio::time::timeout(timeout, exchange).await.map_err(|_| {
        BackendError::Transport(format!(
            "el motor no respondió en {} ms",
            timeout.as_millis()
        ))
    })?
}

/// Writes an already serialized request on an **open** stream and hands every event of the
/// reply to `on_event` as it arrives.
///
/// The stream is whatever the caller connected: a `TcpStream` here, a TLS stream in the peer
/// client of `hecate-node`, which is how one node reads what a cell of another writes. The
/// caller owns the deadline, and the request has to ask for the connection to be closed:
/// nothing here keeps it.
///
/// A reply that is not a `2xx`, or that is not a stream of events (`Content-Type` other than
/// `text/event-stream`: a writer that does not stream answers whole), is read whole and
/// returned with its body, and `on_event` is not called.
///
/// # Errors
/// [`BackendError::Transport`] if the write or a read fail or the stream is cut (see
/// [`post_json_events`]); [`BackendError::Protocol`] if the reply is not HTTP.
pub async fn events_over<S>(
    stream: &mut S,
    request: &str,
    on_event: &mut (dyn FnMut(&str) + Send),
) -> Result<HttpResponse, BackendError>
where
    S: tokio::io::AsyncRead + tokio::io::AsyncWrite + Unpin,
{
    events_over_within(stream, request, stream_idle(), on_event).await
}

/// How long a stream may say nothing in the middle of an answer, in milliseconds; `0`, nothing
/// set: only the deadline of the caller ends it.
static STREAM_IDLE_MS: AtomicU64 = AtomicU64::new(0);

/// Sets, for this process, how long a stream may be silent **after its first event** before it
/// is ended as a cut one ([`events_over_within`]); `None`, the default, sets no such limit.
///
/// Off unless the operator says a number: nothing has measured the longest silence of a well
/// engine in the middle of an answer, and a machine short of memory has held one for tens of
/// seconds (decided by four apart, three for "built, off by default"; report 23.113).
pub fn set_stream_idle(limit: Option<Duration>) {
    let ms = limit.map_or(0, |limit| {
        u64::try_from(limit.as_millis()).unwrap_or(u64::MAX).max(1)
    });
    STREAM_IDLE_MS.store(ms, Ordering::Relaxed);
}

/// What [`set_stream_idle`] set.
#[must_use]
pub fn stream_idle() -> Option<Duration> {
    match STREAM_IDLE_MS.load(Ordering::Relaxed) {
        0 => None,
        ms => Some(Duration::from_millis(ms)),
    }
}

/// [`events_over`], with the silence a stream is allowed said by the caller.
///
/// With `idle`, a stream whose answer has begun (one event was handed to `on_event`) and that
/// then hands on no event for that long is ended as an error, like a stream that is cut: the
/// pieces already went out, and what was put together of them is not an answer. Only an event
/// counts: bytes that are not yet a whole event, or lines that are not one, do not. The silence
/// **before** the first event is not limited here — an engine that reads a long prompt, or
/// waits its turn, is silent and well — and the deadline of the caller over the whole exchange
/// stays what it was: a stream that never falls silent still ends there.
///
/// # Errors
/// The same as [`events_over`]; and [`BackendError::Transport`] for the silence.
pub async fn events_over_within<S>(
    stream: &mut S,
    request: &str,
    idle: Option<Duration>,
    on_event: &mut (dyn FnMut(&str) + Send),
) -> Result<HttpResponse, BackendError>
where
    S: tokio::io::AsyncRead + tokio::io::AsyncWrite + Unpin,
{
    {
        let transport = |source: std::io::Error| BackendError::Transport(source.to_string());
        stream
            .write_all(request.as_bytes())
            .await
            .map_err(transport)?;
        stream.flush().await.map_err(transport)?;

        // The head first: the status decides whether what follows is events or an error body.
        let mut raw: Vec<u8> = Vec::new();
        let mut buffer = vec![0_u8; 16 * 1024];
        let head_end = loop {
            if let Some(at) = raw.windows(4).position(|window| window == b"\r\n\r\n") {
                break at;
            }
            let read = stream.read(&mut buffer).await.map_err(transport)?;
            if read == 0 {
                return Err(BackendError::Protocol(
                    "la respuesta no tiene cabeceras completas".into(),
                ));
            }
            raw.extend_from_slice(&buffer[..read]);
        };
        let head = String::from_utf8_lossy(&raw[..head_end]).into_owned();
        let status = head
            .split_whitespace()
            .nth(1)
            .and_then(|code| code.parse::<u16>().ok())
            .ok_or_else(|| BackendError::Protocol("estado ilegible".into()))?;
        let events = head.lines().any(|line| {
            line.split_once(':').is_some_and(|(name, value)| {
                // The type itself, without its parameters: `text/event-streaming` is not it.
                name.eq_ignore_ascii_case("content-type")
                    && value
                        .split(';')
                        .next()
                        .unwrap_or_default()
                        .trim()
                        .eq_ignore_ascii_case("text/event-stream")
            })
        });
        if !(200..300).contains(&status) || !events {
            // A body whose length was said is read to that length: a writer that keeps the
            // connection open after it would otherwise be waited for until the deadline.
            let said = head.lines().find_map(|line| {
                let (name, value) = line.split_once(':')?;
                name.eq_ignore_ascii_case("content-length")
                    .then(|| value.trim().parse::<usize>().ok())
                    .flatten()
            });
            match said {
                Some(length) => {
                    let whole = (head_end + 4).checked_add(length).ok_or_else(|| {
                        BackendError::Protocol("the length said of the body is not one".into())
                    })?;
                    while raw.len() < whole {
                        let read = stream.read(&mut buffer).await.map_err(transport)?;
                        if read == 0 {
                            // Less than was said: part of a reply is not the reply.
                            return Err(BackendError::Transport(format!(
                                "the reply was cut: {} of the {length} bytes of its body arrived",
                                raw.len().saturating_sub(head_end + 4)
                            )));
                        }
                        raw.extend_from_slice(&buffer[..read]);
                    }
                }
                None => {
                    // Nothing says where the body ends but the close. A read that fails is a
                    // cut; a TLS writer that closes without saying so is a close, as it is
                    // for a whole exchange (`intercambiar_sobre`).
                    if let Err(source) = stream.read_to_end(&mut raw).await
                        && source.kind() != std::io::ErrorKind::UnexpectedEof
                    {
                        return Err(transport(source));
                    }
                }
            }
            let reply = parse_response(&raw)?;
            if reply.is_success() && reply.body.is_empty() {
                // Asked for a stream, a `2xx` that is neither events nor a body says
                // nothing: read as a stream it would be an empty answer that went well.
                return Err(BackendError::Protocol(
                    "a reply that went well carried neither events nor a body".into(),
                ));
            }
            return Ok(reply);
        }
        let chunked = head.lines().any(|line| {
            line.split_once(':').is_some_and(|(name, value)| {
                name.eq_ignore_ascii_case("transfer-encoding")
                    && value.trim().eq_ignore_ascii_case("chunked")
            })
        });
        let mut dechunker = Dechunker::default();
        let mut payload: Vec<u8> = Vec::new();
        let mut pending: Vec<u8> = raw[head_end + 4..].to_vec();
        // Whether the writer said its events were over (`[DONE]`, the last event of the dialect).
        let mut said_done = false;
        // When the last event was handed on: `None` until the answer has begun.
        let mut last_event: Option<tokio::time::Instant> = None;
        loop {
            if !pending.is_empty() {
                if chunked {
                    dechunker.feed(&pending, &mut payload)?;
                } else {
                    payload.extend_from_slice(&pending);
                }
                pending.clear();
                // Whole lines are events; what is left is the start of the next one.
                while let Some(end) = payload.iter().position(|byte| *byte == b'\n') {
                    let line: Vec<u8> = payload.drain(..=end).collect();
                    let line = String::from_utf8_lossy(&line);
                    if let Some(event) = line.trim().strip_prefix("data:") {
                        let event = event.trim();
                        if event == "[DONE]" {
                            said_done = true;
                        } else if !event.is_empty() {
                            on_event(event);
                            last_event = Some(tokio::time::Instant::now());
                        }
                    }
                }
            }
            if dechunker.finished {
                break;
            }
            let read = match (idle, last_event) {
                (Some(idle), Some(since)) => {
                    match tokio::time::timeout_at(since + idle, stream.read(&mut buffer)).await {
                        Ok(read) => read.map_err(transport)?,
                        Err(_) => {
                            return Err(BackendError::Transport(format!(
                                "the stream fell silent before its end: no event for {} ms after the answer had begun",
                                idle.as_millis()
                            )));
                        }
                    }
                }
                _ => stream.read(&mut buffer).await.map_err(transport)?,
            };
            if read == 0 {
                // A body sent in chunks says when it is over: its last chunk. A connection
                // that closes before it is a writer that was lost while it wrote. Taken for
                // the end, what an engine had written so far was returned as its whole
                // answer: a caller that read the pieces was told all went well with the
                // start of an answer in its hands, and a tissue compared half an answer with
                // whole ones (found by a test of a cell that breaks off; report 23.108).
                // A body that is not in chunks ends when the connection does, and nothing
                // in its framing tells an end from a cut: there the writer has to have said
                // it was over, with the last event of the dialect (two of three outside
                // readers, each apart: the mend of the chunks alone left this one open).
                if chunked {
                    return Err(BackendError::Transport(
                        "the stream broke off before its end: the connection closed with the body unfinished".into(),
                    ));
                }
                if !said_done {
                    return Err(BackendError::Transport(
                        "the stream broke off before its end: the connection closed and the last event never came".into(),
                    ));
                }
                break;
            }
            pending.extend_from_slice(&buffer[..read]);
        }
        Ok(HttpResponse {
            status,
            body: String::new(),
            retry_after: None,
        })
    }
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
    let mut retry_after = None;
    for line in lines {
        let Some((name, value)) = line.split_once(':') else {
            continue;
        };
        if name.eq_ignore_ascii_case("transfer-encoding")
            && value.trim().eq_ignore_ascii_case("chunked")
        {
            chunked = true;
        }
        if name.trim().eq_ignore_ascii_case("retry-after") {
            retry_after = value.trim().parse::<u64>().ok().map(Duration::from_secs);
        }
    }

    let body = if chunked {
        dechunk(body_bytes)?
    } else {
        String::from_utf8_lossy(body_bytes).into_owned()
    };
    Ok(HttpResponse {
        status,
        body,
        retry_after,
    })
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
    fn an_https_endpoint_is_a_remote_engine_and_anything_else_is_rejected() {
        let remote = Endpoint::parse("https://api.example.com/v1/chat/completions").unwrap();
        assert!(remote.tls);
        assert_eq!(remote.port, 443, "the default port of the scheme");
        assert_eq!(
            remote.authority(),
            "api.example.com",
            "no port in the Host header"
        );
        assert_eq!(remote.path, "/v1/chat/completions");
        let odd = Endpoint::parse("https://gateway.local:8443/v1").unwrap();
        assert_eq!(odd.authority(), "gateway.local:8443");
        assert!(!Endpoint::parse("http://127.0.0.1:8080").unwrap().tls);

        let error = Endpoint::parse("ftp://motor.local/v1").unwrap_err();
        assert!(matches!(error, BackendError::Config(_)));
    }

    #[test]
    fn a_bad_port_is_rejected() {
        assert!(Endpoint::parse("http://motor.local:no/v1").is_err());
    }

    #[test]
    fn a_chunked_body_is_reassembled_whatever_pieces_it_arrives_in() {
        let wire = b"5\r\nhello\r\n1;ext=1\r\n \r\nB\r\nwide world!\r\n0\r\n\r\n";
        // Every way of cutting the bytes in two, and byte by byte.
        for cut in 0..=wire.len() {
            let mut dechunker = Dechunker::default();
            let mut out = Vec::new();
            dechunker.feed(&wire[..cut], &mut out).expect("first part");
            dechunker.feed(&wire[cut..], &mut out).expect("second part");
            assert_eq!(out, b"hello wide world!", "cut at {cut}");
            assert!(dechunker.finished, "cut at {cut}");
        }
        let mut dechunker = Dechunker::default();
        let mut out = Vec::new();
        for byte in wire {
            dechunker.feed(&[*byte], &mut out).expect("a byte");
        }
        assert_eq!(out, b"hello wide world!");
        assert!(
            Dechunker::default()
                .feed(b"zz\r\n", &mut Vec::new())
                .is_err(),
            "a size that is not a number"
        );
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

    #[test]
    fn what_a_service_asks_to_be_left_alone_for_is_read_in_seconds_and_not_as_a_date() {
        let reply = |header: &str| {
            parse_response(
                format!("HTTP/1.1 429 Too Many Requests\r\n{header}Content-Length: 2\r\n\r\n{{}}")
                    .as_bytes(),
            )
            .expect("a reply")
        };
        assert_eq!(reply("").retry_after, None);
        assert_eq!(
            reply("Retry-After: 7\r\n").retry_after,
            Some(Duration::from_secs(7))
        );
        assert_eq!(
            reply("retry-after:0\r\n").retry_after,
            Some(Duration::ZERO),
            "the name of a header is read in any case"
        );
        assert_eq!(
            reply("Retry-After: Fri, 04 Dec 2026 22:00:00 GMT\r\n").retry_after,
            None,
            "a date is read against a clock the client does not share"
        );
        assert_eq!(reply("Retry-After: -3\r\n").retry_after, None);
        assert_eq!(reply("Retry-After: 7\r\n").status, 429);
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
