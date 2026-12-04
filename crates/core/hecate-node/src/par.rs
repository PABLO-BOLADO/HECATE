//! The HTTP client a node uses to talk to **its peers**, in plain HTTP or over TLS (D3).
//!
//! # The defect it closes
//!
//! A node's ingress can serve TLS. The client that every node used to reach the ingress of
//! another one could not speak it: it refused any `https://` URL, and the code that builds the
//! URL of a peer always wrote `http://`. A node with TLS was unreachable from its peers —forward,
//! peer query, cancellation, metrics, gossip— and the failure was charged to the peer.
//!
//! # What this module is
//!
//! The same four names the ingress already used (`Endpoint`, `get`, `post_json`,
//! `post_json_with_headers`), with a destination that knows its scheme. `ingress.rs` imports
//! them from here instead of from `mesh_worker_net`, and none of its call sites changes: a
//! client written a second time at seven call sites would have been seven places to forget.
//!
//! # Where the trust comes from
//!
//! From configuration, once per process: `--peer-ca <pem>` is the authority that signs the
//! certificates of the peers. Without it a node has **no** way to verify a TLS peer, and it says
//! so in the error instead of skipping the verification. There is no "accept any certificate"
//! mode: a mesh whose nodes trust whoever answers has no TLS, it has encryption towards an
//! unknown party.
//!
//! If the node has a certificate of its own (`--tls-cert`, `--tls-key`), it presents it, so that
//! a peer that demands client certificates (`--tls-client-ca`) accepts it.
//!
//! # A peer that turns out to speak TLS
//!
//! A peer learnt without its scheme —an `http://` seed, an announcement from a node that predates
//! the scheme— is first spoken to in plain HTTP. A TLS ingress answers that with
//! [`AVISO_DE_TLS`]. The client recognises it, remembers that this host and port speak TLS, and
//! repeats the request over TLS; the next request goes straight there.

use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};

use mesh_worker_net::backend::BackendError;
use mesh_worker_net::backend::http::{self, HttpResponse};
use tokio::net::TcpStream;
use tokio_rustls::TlsConnector;
use tokio_rustls::rustls::ClientConfig;
use tokio_rustls::rustls::pki_types::ServerName;

/// What a TLS ingress answers, in plain HTTP and with `400`, to a client that did not speak TLS.
///
/// It is one constant because the server writes it and this client recognises it: two copies of
/// the sentence would drift apart at the first rewording.
pub const AVISO_DE_TLS: &str =
    "este puerto habla TLS: usa https:// (o quita --tls-cert/--tls-key para HTTP plano)";

/// Where a peer's ingress is: host, port, path, and whether it speaks TLS.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Endpoint {
    destino: http::Endpoint,
    tls: bool,
}

impl Endpoint {
    /// Parses `http://host:port/path` or `https://host:port/path`.
    ///
    /// # Errors
    /// [`BackendError::Config`] if the URL has neither scheme, no host or an invalid port.
    pub fn parse(url: &str) -> Result<Self, BackendError> {
        if let Some(resto) = url.strip_prefix("https://") {
            // Same grammar as plain HTTP, with the default port of the scheme.
            let con_puerto = if resto.split('/').next().is_some_and(|a| a.contains(':')) {
                resto.to_owned()
            } else {
                let (autoridad, ruta) = resto.split_once('/').map_or((resto, ""), |(a, r)| (a, r));
                format!("{autoridad}:443/{ruta}")
            };
            let destino = http::Endpoint::parse(&format!("http://{con_puerto}"))?;
            return Ok(Self { destino, tls: true });
        }
        Ok(Self {
            destino: http::Endpoint::parse(url)?,
            tls: false,
        })
    }

    /// Host of the peer.
    #[must_use]
    pub fn host(&self) -> &str {
        &self.destino.host
    }

    /// Port of the peer's ingress.
    #[must_use]
    pub const fn port(&self) -> u16 {
        self.destino.port
    }

    /// Whether the URL said `https://`.
    #[must_use]
    pub const fn tls(&self) -> bool {
        self.tls
    }
}

/// The process-wide configuration of the client: the trust for TLS peers, and what it learnt.
#[derive(Debug, Default)]
pub struct ClienteDePares {
    /// `None` without `--peer-ca`: this node cannot verify a TLS peer.
    tls: Option<Arc<ClientConfig>>,
    /// `host:port` of the peers that answered a plain request with [`AVISO_DE_TLS`].
    aprendidos: Mutex<BTreeSet<(String, u16)>>,
    /// The token of the tissue (`--token`). Sent to every peer as `Authorization: Bearer`.
    token: Option<String>,
    /// The token the tissue is leaving, while it is being changed: presented to a peer on
    /// this machine that refused the token.
    token_old: Option<String>,
    /// What a peer on another machine is called with when the tissue has its own TLS
    /// (`tissue_tls`): there the token is not sent, the channel has proved it.
    tissue: Option<Arc<ClientConfig>>,
}

impl ClienteDePares {
    /// A client that verifies TLS peers against the authority in `autoridad` (PEM).
    ///
    /// With `identidad` —the node's own certificate and key— it presents a client certificate.
    ///
    /// # Errors
    /// A message for the operator if a file cannot be read or does not hold what it should.
    pub fn con_autoridad(
        autoridad: &Path,
        identidad: Option<(&Path, &Path)>,
    ) -> Result<Self, String> {
        let raices = crate::tls::leer_raices(autoridad)?;
        let base = ClientConfig::builder_with_provider(Arc::new(
            tokio_rustls::rustls::crypto::ring::default_provider(),
        ))
        .with_safe_default_protocol_versions()
        .map_err(|error| format!("the versions of TLS could not be set: {error}"))?
        .with_root_certificates(raices);
        let config = match identidad {
            Some((cert, clave)) => base
                .with_client_auth_cert(
                    crate::tls::leer_certificados(cert)?,
                    crate::tls::leer_clave(clave)?,
                )
                .map_err(|error| {
                    format!(
                        "el certificado {} no sirve como identidad de cliente ante los pares: \
                         {error}",
                        cert.display()
                    )
                })?,
            None => base.with_no_client_auth(),
        };
        Ok(Self {
            tls: Some(Arc::new(config)),
            aprendidos: Mutex::default(),
            token: None,
            token_old: None,
            tissue: None,
        })
    }

    /// The same client, presenting `token` to every peer it talks to.
    ///
    /// One place adds the header for every request a node sends to another —forward, probe,
    /// cancellation, metrics, review, synthesis—: a token added call site by call site is a
    /// token forgotten at the next call site.
    #[must_use]
    pub fn con_token(mut self, token: Option<String>) -> Self {
        self.token = token.filter(|token| !token.trim().is_empty());
        self
    }

    /// The same client, while the token of the tissue is being changed: a peer on this
    /// machine that still holds only the token being left, and answers `401` to the new one,
    /// is asked again with the old one.
    #[must_use]
    pub fn con_token_old(mut self, old: Option<String>) -> Self {
        self.token_old = old.filter(|token| !token.trim().is_empty());
        self
    }

    /// `peticion` presenting the token being left where it presented the token, when this
    /// client holds both and the request carried the token.
    fn with_the_old_token(&self, peticion: &str) -> Option<String> {
        let (token, old) = (self.token.as_ref()?, self.token_old.as_ref()?);
        let presented = format!("Authorization: Bearer {token}\r\n");
        peticion
            .contains(&presented)
            .then(|| peticion.replacen(&presented, &format!("Authorization: Bearer {old}\r\n"), 1))
    }

    /// The same client, calling the peers on other machines over the tissue's own TLS.
    #[must_use]
    pub fn con_tissue(mut self, tissue: Option<Arc<ClientConfig>>) -> Self {
        self.tissue = tissue;
        self
    }

    /// What `destino` is called with when it is a peer on another machine and the tissue has
    /// its own TLS. A destination the operator wrote as `https://` is his own TLS.
    fn tissue_towards(&self, destino: &Endpoint) -> Option<&Arc<ClientConfig>> {
        self.tissue
            .as_ref()
            .filter(|_| !destino.tls && !crate::tissue_tls::is_this_machine(destino.host()))
    }

    /// `peticion` without the token of the tissue in it: over the tissue's TLS the channel
    /// has proved the token, and a secret that is not sent cannot be read on the way.
    fn without_the_token(&self, peticion: &str) -> String {
        let Some(token) = self.token.as_ref() else {
            return peticion.to_owned();
        };
        peticion.replacen(&format!("Authorization: Bearer {token}\r\n"), "", 1)
    }

    /// The `Authorization` value to add, unless the caller already brought one.
    fn credencial(&self, cabeceras: &[(&str, &str)]) -> Option<String> {
        if cabeceras
            .iter()
            .any(|(nombre, _)| nombre.eq_ignore_ascii_case("authorization"))
        {
            return None;
        }
        self.token.as_ref().map(|token| format!("Bearer {token}"))
    }

    /// Whether this client can verify a TLS peer.
    #[must_use]
    pub const fn verifica_tls(&self) -> bool {
        self.tls.is_some()
    }

    fn se_sabe_que_habla_tls(&self, destino: &Endpoint) -> bool {
        self.aprendidos.lock().is_ok_and(|aprendidos| {
            aprendidos.contains(&(destino.host().to_owned(), destino.port()))
        })
    }

    fn recordar_que_habla_tls(&self, destino: &Endpoint) {
        if let Ok(mut aprendidos) = self.aprendidos.lock() {
            aprendidos.insert((destino.host().to_owned(), destino.port()));
        }
    }

    /// Sends one serialized request to `destino` and returns the reply.
    async fn enviar(
        &self,
        destino: &Endpoint,
        peticion: &str,
        plazo: Duration,
    ) -> Result<HttpResponse, BackendError> {
        // A peer on another machine, in a tissue that has its own TLS: over it or not at all.
        // No link of another kind and no request in the clear first: either would carry the
        // question, and the token, where anybody on the network reads them.
        if let Some(config) = self.tissue_towards(destino) {
            let nombre = ServerName::try_from(crate::tissue_tls::NAME)
                .map_err(|error| BackendError::Config(error.to_string()))?;
            return self
                .enviar_por_tls_con(
                    destino,
                    config,
                    nombre,
                    &self.without_the_token(peticion),
                    plazo,
                )
                .await;
        }
        // A peer that listens on the link this node prefers is asked through it; if the link
        // fails, through its ordinary door, as if nothing had been tried.
        if let Some((link, address)) = crate::link::towards(destino.host(), destino.port())
            && let Ok(reply) = crate::link::exchange(link, address, peticion, plazo).await
        {
            return Ok(reply);
        }
        if destino.tls || self.se_sabe_que_habla_tls(destino) {
            return self.enviar_por_tls(destino, peticion, plazo).await;
        }
        // Between cells the connection is kept for the next request: the request says so, and
        // a peer that does not keep connections answers `close` and is asked as before.
        let peticion = &peticion.replacen("Connection: close\r\n", "Connection: keep-alive\r\n", 1);
        let respuesta = http::intercambiar_persistente(&destino.destino, peticion, plazo).await?;
        if respuesta.status == 400 && respuesta.body.contains(AVISO_DE_TLS) {
            // The peer is healthy and speaks TLS; this node was told `http://`, or nothing.
            self.recordar_que_habla_tls(destino);
            return self.enviar_por_tls(destino, peticion, plazo).await;
        }
        // A peer on this machine that still holds only the token the tissue is leaving. Never
        // to another machine: there the old token would follow the new one in the clear.
        if respuesta.status == 401
            && crate::tissue_tls::is_this_machine(destino.host())
            && let Some(again) = self.with_the_old_token(peticion)
        {
            return http::intercambiar_persistente(&destino.destino, &again, plazo).await;
        }
        Ok(respuesta)
    }

    /// Sends one serialized request to `destino` and hands every event of its reply to
    /// `on_event` as it arrives: how a node reads what a cell of another node writes.
    ///
    /// By the same ways as [`Self::enviar`] and in the same order —over the tissue's own TLS
    /// to another machine, and there without the token; over the operator's TLS to a peer
    /// that serves it; in the clear otherwise—, so that a stream never travels by a way a
    /// whole answer would not. Without the kept connections and without the preferred link:
    /// a stream is of one request, and its connection ends with it.
    async fn eventos(
        &self,
        destino: &Endpoint,
        peticion: &str,
        plazo: Duration,
        on_event: &mut (dyn FnMut(&str) + Send),
    ) -> Result<HttpResponse, BackendError> {
        if let Some(config) = self.tissue_towards(destino) {
            let nombre = ServerName::try_from(crate::tissue_tls::NAME)
                .map_err(|error| BackendError::Config(error.to_string()))?;
            return Self::eventos_por_tls(
                destino,
                config,
                nombre,
                &self.without_the_token(peticion),
                plazo,
                on_event,
            )
            .await;
        }
        if destino.tls || self.se_sabe_que_habla_tls(destino) {
            let (config, nombre) = self.tls_del_operador(destino)?;
            return Self::eventos_por_tls(destino, config, nombre, peticion, plazo, on_event).await;
        }
        let en_claro = async {
            let mut socket = TcpStream::connect((destino.host(), destino.port()))
                .await
                .map_err(|error| {
                    BackendError::Transport(format!(
                        "could not connect to {}:{}: {error}",
                        destino.host(),
                        destino.port()
                    ))
                })?;
            let _ = socket.set_nodelay(true);
            http::events_over(&mut socket, peticion, on_event).await
        };
        let respuesta = tokio::time::timeout(plazo, en_claro)
            .await
            .map_err(|_| no_respondio(plazo))??;
        if respuesta.status == 400 && respuesta.body.contains(AVISO_DE_TLS) {
            // The peer is healthy and speaks TLS; this node was told `http://`, or nothing.
            self.recordar_que_habla_tls(destino);
            let (config, nombre) = self.tls_del_operador(destino)?;
            return Self::eventos_por_tls(destino, config, nombre, peticion, plazo, on_event).await;
        }
        Ok(respuesta)
    }

    /// One stream of events over TLS with `config`, the peer verified under `nombre`.
    async fn eventos_por_tls(
        destino: &Endpoint,
        config: &Arc<ClientConfig>,
        nombre: ServerName<'static>,
        peticion: &str,
        plazo: Duration,
        on_event: &mut (dyn FnMut(&str) + Send),
    ) -> Result<HttpResponse, BackendError> {
        let conector = TlsConnector::from(Arc::clone(config));
        let intercambio = async {
            let socket = TcpStream::connect((destino.host(), destino.port()))
                .await
                .map_err(|error| {
                    BackendError::Transport(format!(
                        "could not connect to {}:{}: {error}",
                        destino.host(),
                        destino.port()
                    ))
                })?;
            let _ = socket.set_nodelay(true);
            let mut flujo = conector.connect(nombre, socket).await.map_err(|error| {
                BackendError::Transport(format!(
                    "TLS handshake with {}:{} failed: {error}",
                    destino.host(),
                    destino.port()
                ))
            })?;
            HANDSHAKES.fetch_add(1, Ordering::Relaxed);
            http::events_over(&mut flujo, peticion, on_event).await
        };
        tokio::time::timeout(plazo, intercambio)
            .await
            .map_err(|_| no_respondio(plazo))?
    }

    /// The operator's TLS towards `destino`: what verifies the peer, and under which name.
    fn tls_del_operador(
        &self,
        destino: &Endpoint,
    ) -> Result<(&Arc<ClientConfig>, ServerName<'static>), BackendError> {
        let Some(config) = self.tls.as_ref() else {
            // `Config`, not `Transport`: the peer did nothing wrong. The caller must not count
            // this against it.
            return Err(BackendError::Config(format!(
                "the peer {}:{} serves TLS and this node has no authority to verify it: start \
                 it with --peer-ca <pem> (the CA that signs the peers' certificates)",
                destino.host(),
                destino.port()
            )));
        };
        let nombre = ServerName::try_from(destino.host().to_owned()).map_err(|error| {
            BackendError::Config(format!(
                "`{}` is not a name a certificate can be verified against: {error}",
                destino.host()
            ))
        })?;
        Ok((config, nombre))
    }

    async fn enviar_por_tls(
        &self,
        destino: &Endpoint,
        peticion: &str,
        plazo: Duration,
    ) -> Result<HttpResponse, BackendError> {
        let (config, nombre) = self.tls_del_operador(destino)?;
        self.enviar_por_tls_con(destino, config, nombre, peticion, plazo)
            .await
    }

    /// One exchange over TLS with `config`, the peer verified under `nombre`.
    async fn enviar_por_tls_con(
        &self,
        destino: &Endpoint,
        config: &Arc<ClientConfig>,
        nombre: ServerName<'static>,
        peticion: &str,
        plazo: Duration,
    ) -> Result<HttpResponse, BackendError> {
        let conector = TlsConnector::from(Arc::clone(config));
        // The connection is kept for the next request, as the plain one is: the request says
        // so, and a peer that does not keep connections answers `close` and is asked as before.
        let peticion = &peticion.replacen("Connection: close\r\n", "Connection: keep-alive\r\n", 1);
        let clave = (destino.host().to_owned(), destino.port());
        let intercambio = async {
            let abrir = || async {
                let socket = TcpStream::connect((destino.host(), destino.port()))
                    .await
                    .map_err(|error| {
                        BackendError::Transport(format!(
                            "could not connect to {}:{}: {error}",
                            destino.host(),
                            destino.port()
                        ))
                    })?;
                let _ = socket.set_nodelay(true);
                let flujo = conector
                    .connect(nombre.clone(), socket)
                    .await
                    .map_err(|error| {
                        BackendError::Transport(format!(
                            "TLS handshake with {}:{} failed: {error}",
                            destino.host(),
                            destino.port()
                        ))
                    })?;
                HANDSHAKES.fetch_add(1, Ordering::Relaxed);
                Ok(flujo)
            };
            // One exchange for every kept connection of the tissue (`http::exchange_kept`): a
            // kept one the peer had closed costs a new one, and nothing is asked twice.
            let (respuesta, sigue, era_guardada) =
                http::exchange_kept(kept(&clave), abrir, peticion).await?;
            if era_guardada {
                REUSED.fetch_add(1, Ordering::Relaxed);
            }
            if let Some(flujo) = sigue {
                keep(clave, flujo);
            }
            Ok(respuesta)
        };
        tokio::time::timeout(plazo, intercambio)
            .await
            .map_err(|_| {
                BackendError::Transport(format!("el par no respondió en {} ms", plazo.as_millis()))
            })?
    }
}

/// What is said of a peer that did not answer in the time it was given.
fn no_respondio(plazo: Duration) -> BackendError {
    BackendError::Transport(format!("el par no respondió en {} ms", plazo.as_millis()))
}

/// A connection to a peer under TLS.
type Secured = tokio_rustls::client::TlsStream<TcpStream>;

/// Connections kept, with when each was put back, by `host:port`.
type KeptByPeer = BTreeMap<(String, u16), Vec<(Secured, Instant)>>;

/// The TLS connections this process keeps open towards its peers, by `host:port`.
///
/// # Why they are kept
///
/// Between two cells that speak TLS every request opened a socket and paid a handshake: two
/// round trips and the asymmetric arithmetic of both ends, for a question that may be a line.
/// The plain connections were already kept (`http::intercambiar_persistente`); the door did
/// not keep a TLS one and this client did not ask it to.
static KEPT: Mutex<KeptByPeer> = Mutex::new(BTreeMap::new());
/// Handshakes this node made with its peers.
static HANDSHAKES: AtomicU64 = AtomicU64::new(0);
/// Requests to peers that went out on a connection kept from an earlier one.
static REUSED: AtomicU64 = AtomicU64::new(0);

/// A connection to that peer kept from an earlier exchange, if there is a fresh one.
fn kept(clave: &(String, u16)) -> Option<Secured> {
    let mut todas = KEPT
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let suyas = todas.get_mut(clave)?;
    let mut hallada = None;
    while let Some((flujo, desde)) = suyas.pop() {
        if desde.elapsed() < http::POOL_IDLE {
            hallada = Some(flujo);
            break;
        }
    }
    if suyas.is_empty() {
        todas.remove(clave);
    }
    hallada
}

/// Puts a connection back for the next exchange with that peer.
fn keep(clave: (String, u16), flujo: Secured) {
    let mut todas = KEPT
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let suyas = todas.entry(clave).or_default();
    if suyas.len() < http::POOL_PER_DESTINATION {
        suyas.push((flujo, Instant::now()));
    }
}

/// What the TLS between this node and its peers cost, as `/health` publishes it: the
/// handshakes made and the requests that needed none.
#[must_use]
pub fn published() -> serde_json::Value {
    serde_json::json!({
        "tls_handshakes": HANDSHAKES.load(Ordering::Relaxed),
        "tls_reused": REUSED.load(Ordering::Relaxed),
    })
}

/// The client of a command (`ask`, `tissue`, `check`) that holds `token`: it presents the
/// token on this machine and speaks the tissue's TLS to another, as a node does.
///
/// # Errors
/// When the tissue's TLS cannot be made from the token: the command then says so and asks
/// nobody, since without it the token would go to another machine in the clear.
pub fn of_a_command(token: Option<String>) -> Result<ClienteDePares, String> {
    let tissue = match token
        .as_deref()
        .filter(|token| !token.trim().is_empty())
        .filter(|_| std::env::var_os("HECATE_PLAIN_LAN").is_none())
    {
        Some(token) => Some(crate::tissue_tls::of(token)?.client),
        None => None,
    };
    Ok(ClienteDePares::default()
        .con_token(token)
        .con_tissue(tissue))
}

/// The client of this process. Set once by `serve`; plain HTTP only until then.
static CLIENTE: OnceLock<ClienteDePares> = OnceLock::new();

/// Installs the client of the process. Returns `false` if one was already installed.
pub fn configurar(cliente: ClienteDePares) -> bool {
    CLIENTE.set(cliente).is_ok()
}

/// The client of the process.
pub fn cliente() -> &'static ClienteDePares {
    CLIENTE.get_or_init(ClienteDePares::default)
}

/// `POST` with a JSON body to a peer.
///
/// # Errors
/// [`BackendError::Config`] when the peer serves TLS and this node cannot verify it;
/// [`BackendError::Transport`] and [`BackendError::Protocol`] as the plain client.
pub async fn post_json(
    destino: &Endpoint,
    cuerpo: &str,
    plazo: Duration,
) -> Result<HttpResponse, BackendError> {
    post_json_with_headers(destino, cuerpo, &[], plazo).await
}

/// As [`post_json`], with extra headers.
///
/// # Errors
/// The same as [`post_json`].
pub async fn post_json_with_headers(
    destino: &Endpoint,
    cuerpo: &str,
    cabeceras: &[(&str, &str)],
    plazo: Duration,
) -> Result<HttpResponse, BackendError> {
    let credencial = cliente().credencial(cabeceras);
    let mut todas: Vec<(&str, &str)> = cabeceras.to_vec();
    if let Some(valor) = credencial.as_deref() {
        todas.push(("Authorization", valor));
    }
    // What crosses between two nodes is packed when it is worth it and the peer unpacks.
    let packed = crate::packed::peer_unpacks(destino.host(), destino.port())
        .then(|| crate::packed::pack(cuerpo))
        .flatten();
    if let Some(packed) = packed {
        let peticion = http::peticion_post(&destino.destino, &packed, &todas);
        let mut respuesta = cliente().enviar(destino, &peticion, plazo).await?;
        if respuesta.status != 400 {
            crate::packed::count(cuerpo.len(), packed.len());
            if crate::packed::is_packed(respuesta.body.as_bytes()) {
                respuesta.body = crate::packed::unpack(respuesta.body.as_bytes(), MAX_REPLY_BYTES)
                    .map_err(BackendError::Protocol)?;
            }
            return Ok(respuesta);
        }
        // Refused. Either the peer no longer unpacks or the request itself is wrong: it is
        // sent as it was, and only if that is taken is the peer forgotten as one that unpacks.
        let peticion = http::peticion_post(&destino.destino, cuerpo, &todas);
        let respuesta = cliente().enviar(destino, &peticion, plazo).await?;
        if respuesta.status != 400 {
            crate::packed::forget_peer(destino.host(), destino.port());
        }
        return Ok(respuesta);
    }
    let peticion = http::peticion_post(&destino.destino, cuerpo, &todas);
    cliente().enviar(destino, &peticion, plazo).await
}

/// The most a packed reply of a peer may unpack to.
const MAX_REPLY_BYTES: usize = 16 * 1024 * 1024;

/// `GET` to a peer.
///
/// # Errors
/// The same as [`post_json`].
pub async fn get(destino: &Endpoint, plazo: Duration) -> Result<HttpResponse, BackendError> {
    let mut peticion = http::peticion_get(&destino.destino);
    if let Some(valor) = cliente().credencial(&[]) {
        // The request ends in an empty line; the header goes just before it.
        let cabeza = peticion.trim_end_matches("\r\n").to_owned();
        peticion = format!("{cabeza}\r\nAuthorization: {valor}\r\n\r\n");
    }
    cliente().enviar(destino, &peticion, plazo).await
}

/// Posts JSON to a node and hands every event of its stream to `on_event` as it arrives, with
/// the token of the tissue, by the same ways a request without a stream goes
/// ([`post_json`]): in the clear, over the operator's TLS, or over the tissue's own. The body
/// is not packed: what a stream saves is the wait, and its request is a question.
///
/// A node that does not stream answers whole: the reply then carries its body and `on_event`
/// is never called.
///
/// # Errors
/// The same as [`post_json`]; and [`BackendError::Transport`] for a stream that is cut.
pub async fn post_json_events(
    destino: &Endpoint,
    cuerpo: &str,
    plazo: Duration,
    on_event: &mut (dyn FnMut(&str) + Send),
) -> Result<HttpResponse, BackendError> {
    let credencial = cliente().credencial(&[]);
    let mut cabeceras: Vec<(&str, &str)> = vec![("Accept", "text/event-stream")];
    if let Some(valor) = credencial.as_deref() {
        cabeceras.push(("Authorization", valor));
    }
    let peticion = http::peticion_post(&destino.destino, cuerpo, &cabeceras);
    cliente().eventos(destino, &peticion, plazo, on_event).await
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[test]
    fn the_token_is_presented_unless_the_caller_brought_its_own() {
        let sin = ClienteDePares::default();
        assert_eq!(sin.credencial(&[]), None);
        let con = ClienteDePares::default().con_token(Some("s3cret".to_owned()));
        assert_eq!(con.credencial(&[]).as_deref(), Some("Bearer s3cret"));
        assert_eq!(
            con.credencial(&[("authorization", "Bearer other")]),
            None,
            "a caller that brings a credential is not overridden"
        );
        let vacio = ClienteDePares::default().con_token(Some("  ".to_owned()));
        assert_eq!(vacio.credencial(&[]), None, "a blank token is no token");
    }

    #[test]
    fn el_esquema_sale_de_la_url() {
        let claro = Endpoint::parse("http://10.0.0.2:8080/v1/completions").expect("http");
        assert!(!claro.tls());
        assert_eq!((claro.host(), claro.port()), ("10.0.0.2", 8080));

        let cifrado = Endpoint::parse("https://jetson.local:8443/health").expect("https");
        assert!(cifrado.tls());
        assert_eq!((cifrado.host(), cifrado.port()), ("jetson.local", 8443));

        let por_omision = Endpoint::parse("https://jetson.local/health").expect("https sin puerto");
        assert_eq!(por_omision.port(), 443, "the default port of https");

        assert!(Endpoint::parse("ftp://x").is_err());
    }

    #[test]
    fn la_autoridad_y_la_identidad_se_cargan_de_sus_ficheros() {
        let dir = std::env::temp_dir().join(format!("hecate-par-{}", std::process::id()));
        std::fs::create_dir_all(&dir).expect("directorio");
        let par =
            rcgen::generate_simple_self_signed(vec!["localhost".to_owned()]).expect("certificado");
        let (cert, clave) = (dir.join("nodo.crt"), dir.join("nodo.key"));
        std::fs::write(&cert, par.cert.pem()).expect("certificado");
        std::fs::write(&clave, par.key_pair.serialize_pem()).expect("clave");

        let solo_autoridad = ClienteDePares::con_autoridad(&cert, None).expect("autoridad");
        assert!(solo_autoridad.verifica_tls());
        // With the node's own certificate the client is built to present it to peers that ask.
        // That the handshake with a client certificate succeeds is NOT measured here: it needs a
        // peer that demands one, and no test of this crate has it yet.
        let con_identidad = ClienteDePares::con_autoridad(&cert, Some((&cert, &clave)))
            .expect("autoridad e identidad");
        assert!(con_identidad.verifica_tls());

        let basura = dir.join("basura.pem");
        std::fs::write(&basura, "esto no es un certificado").expect("basura");
        assert!(
            ClienteDePares::con_autoridad(&basura, None).is_err(),
            "un fichero que no es una CA se rechaza al arrancar, no en el primer reenvio"
        );
    }

    #[tokio::test]
    async fn sin_autoridad_un_par_con_tls_se_rechaza_como_configuracion() {
        let sin = ClienteDePares::default();
        assert!(!sin.verifica_tls());
        let destino = Endpoint::parse("https://127.0.0.1:1/health").expect("url");
        let error = sin
            .enviar(&destino, "GET / HTTP/1.1\r\n\r\n", Duration::from_secs(1))
            .await
            .expect_err("no authority, no TLS");
        match error {
            BackendError::Config(mensaje) => assert!(mensaje.contains("--peer-ca"), "{mensaje}"),
            otro => panic!("it has to be a configuration error, got {otro:?}"),
        }
    }
}
