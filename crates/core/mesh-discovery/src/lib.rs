//! Descubrimiento de nodos HECATE en la LAN mediante mDNS, y difusión epidémica a escala.
//!
//! Cada nodo anuncia `_hecate._tcp.local.` con sus capacidades en las propiedades TXT.
//! El registro de nodos ([`NodeRegistry`]) es puro y thread-safe: no sabe nada de mDNS,
//! de modo que se puede probar sin red y sustituir el descubrimiento por una lista
//! estática de semillas (`seed_nodes`) cuando el multicast no está disponible.
//!
//! mDNS es *multicast*: cada anuncio llega a todos los nodos del segmento, así que su coste
//! crece como `O(N²)`. Para flotas grandes el módulo [`gossip`] implementa la alternativa:
//! difusión a `fanout` vecinos por ronda, `O(N · log N)`. **El gossip no está conectado al
//! transporte todavía**: define la política, no habla por la red.

#![deny(missing_docs)]

pub mod gossip;
pub mod signing;

use std::collections::BTreeMap;
use std::net::IpAddr;
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use mesh_scheduler::{NodeCapacity, NodeProfile};
use serde::{Deserialize, Serialize};
use thiserror::Error;

pub use gossip::{GossipMessage, GossipOutcome, GossipPayload, propagate, select_peers};
pub use signing::{GossipAuthError, GossipPins, NodeSigner, SEED_ENV, SIGNING_DOMAIN};

/// Tipo de servicio mDNS anunciado por cada nodo.
pub const SERVICE_TYPE: &str = "_hecate._tcp.local.";

/// Clave de capacidad con la que un nodo anuncia su puerto de ingress HTTP.
///
/// Vive aquí, y no en `hecate-node`, porque la usan los dos lados: quien construye el anuncio
/// (el binario) y quien lo interpreta al incorporarlo al registro (`gossip::GossipPayload`).
/// Tenerla duplicada permitía que anunciante y lector se desincronizaran con un literal.
pub const INGRESS_PORT_CAPACITY_KEY: &str = "ingress_port";

/// Antigüedad a partir de la cual un nodo anunciado se considera obsoleto.
pub const DEFAULT_TTL: Duration = Duration::from_secs(60);

/// Error del subsistema de descubrimiento.
#[derive(Debug, Error)]
pub enum DiscoveryError {
    /// mDNS no está disponible en esta máquina.
    #[error("mDNS no disponible: {0}")]
    Unavailable(String),
    /// El registro de nodos falló al actualizarse.
    #[error("registro de nodos: {0}")]
    Registry(String),
    /// La configuración del anuncio es inválida.
    #[error("configuración inválida: {0}")]
    Config(String),
}

/// Nodo observado en la LAN.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DiscoveredNode {
    /// Identificador anunciado.
    pub node_id: String,
    /// Dirección IP anunciada.
    pub host: String,
    /// Puerto TCP del worker.
    pub port: u16,
    /// Capacidades declaradas (`vram_gb`, `ram_gb`, `npu_tops`, `latency_ms`).
    pub capacities: BTreeMap<String, f64>,
    /// Marca de tiempo (segundos desde epoch) de la última observación.
    pub last_seen: u64,
    /// Origen del anuncio: `mdns` o `seed`.
    pub source: String,
    /// `true` si el nodo anuncia que puede ceder carga neuronal.
    #[serde(default)]
    pub has_telomerase: bool,
    /// Modelos que el nodo ejecuta por su cuenta.
    #[serde(default)]
    pub local_models: Vec<String>,
    /// `true` si el nodo exige el token del enjambre para atender peticiones.
    ///
    /// El anuncio dice **si** hace falta token, nunca **cuál** es: mDNS es multicast y
    /// cualquiera en la LAN puede leerlo, así que publicar el secreto equivaldría a no tener
    /// autenticación. El token se precomparte fuera de banda (configuración o entorno).
    #[serde(default)]
    pub requires_auth: bool,
    /// Where the operator said this node is, when it was given as a seed: the address, the port
    /// and the capacities of the seed. What is heard of the node afterwards does not move it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub seeded: Option<Box<SeededAddress>>,
}

/// The address an operator gave for a node (`--ingress-seed`), kept apart from what is heard.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SeededAddress {
    /// The host of the seed.
    pub host: String,
    /// The port of the seed.
    pub port: u16,
    /// The capacities the seed carried: the port of the ingress, whether it speaks TLS, a
    /// declared latency.
    pub capacities: BTreeMap<String, f64>,
}

impl DiscoveredNode {
    /// Crea un nodo observado con la marca de tiempo actual.
    #[must_use]
    pub fn new(
        node_id: impl Into<String>,
        host: impl Into<String>,
        port: u16,
        capacities: BTreeMap<String, f64>,
    ) -> Self {
        Self {
            node_id: node_id.into(),
            host: host.into(),
            port,
            capacities,
            last_seen: now_secs(),
            source: "mdns".to_owned(),
            has_telomerase: false,
            local_models: Vec::new(),
            requires_auth: false,
            seeded: None,
        }
    }

    /// Convierte el anuncio en una [`NodeCapacity`] para el planificador.
    #[must_use]
    pub fn to_capacity(&self) -> NodeCapacity {
        NodeCapacity {
            node_id: self.node_id.clone(),
            vram_gb: *self.capacities.get("vram_gb").unwrap_or(&0.0),
            ram_gb: *self.capacities.get("ram_gb").unwrap_or(&0.0),
            npu_tops: *self.capacities.get("npu_tops").unwrap_or(&0.0),
            latency_ms: *self.capacities.get("latency_ms").unwrap_or(&1.0),
            current_load: self
                .capacities
                .get("current_load")
                .copied()
                .unwrap_or(0.0)
                .clamp(0.0, 1.0),
            host: self.host.clone(),
            port: self.port,
        }
    }

    /// Antigüedad del anuncio.
    #[must_use]
    pub fn age(&self, now: u64) -> Duration {
        Duration::from_secs(now.saturating_sub(self.last_seen))
    }

    /// Marca el nodo como capaz de ceder carga neuronal.
    #[must_use]
    pub const fn with_telomerase(mut self, has_telomerase: bool) -> Self {
        self.has_telomerase = has_telomerase;
        self
    }

    /// Registra los modelos locales anunciados por el nodo.
    #[must_use]
    pub fn with_local_models(mut self, local_models: Vec<String>) -> Self {
        self.local_models = local_models;
        self
    }

    /// Marca el nodo como protegido por el token del enjambre.
    #[must_use]
    pub const fn with_requires_auth(mut self, requires_auth: bool) -> Self {
        self.requires_auth = requires_auth;
        self
    }

    /// Convierte el anuncio en el perfil que consume el planificador del enjambre.
    #[must_use]
    pub fn to_profile(&self) -> NodeProfile {
        NodeProfile {
            node_id: self.node_id.clone(),
            vram_gb: *self.capacities.get("vram_gb").unwrap_or(&0.0),
            ram_gb: *self.capacities.get("ram_gb").unwrap_or(&0.0),
            npu_tops: *self.capacities.get("npu_tops").unwrap_or(&0.0),
            latency_ms: *self.capacities.get("latency_ms").unwrap_or(&1.0),
            has_telomerase: self.has_telomerase,
            local_models: self.local_models.clone(),
            // El descubrimiento no habla con el plano de datos: no sabe qué política adapta
            // el nodo y no se la inventa. La rellena `discover_profiles` desde su `Profile`.
            harness_policy: None,
        }
    }
}

fn now_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_secs())
}

/// Registro thread-safe de nodos vivos.
#[derive(Debug, Clone)]
pub struct NodeRegistry {
    ttl: Duration,
    nodes: Arc<Mutex<BTreeMap<String, DiscoveredNode>>>,
}

impl Default for NodeRegistry {
    fn default() -> Self {
        Self::new(DEFAULT_TTL)
    }
}

impl NodeRegistry {
    /// Crea un registro con el TTL indicado.
    #[must_use]
    pub fn new(ttl: Duration) -> Self {
        Self {
            ttl,
            nodes: Arc::new(Mutex::new(BTreeMap::new())),
        }
    }

    /// Inserta o actualiza un nodo, refrescando `last_seen`.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    ///
    /// # A seed is not moved by what is heard
    ///
    /// A node given as a seed and then heard on the network —mDNS, gossip— was replaced whole by
    /// the announcement, address included. Two cells of one machine, each bound to the loopback
    /// address and one told where the other is, stopped reaching each other a second after
    /// starting: the announcement named an address of another interface, where nobody listens,
    /// and every request ended in `no peer confirmed it is alive`. The operator had said where
    /// the node is; that was thrown away for something overheard.
    ///
    /// The announcement still brings what only the node knows —its models, whether it asks for
    /// a token, its other capacities—. The address, the port and the capacities of the seed stay.
    pub fn upsert(&self, mut node: DiscoveredNode) -> Result<DiscoveredNode, DiscoveryError> {
        node.last_seen = now_secs();
        let mut guard = self.lock()?;
        if node.source == "seed" {
            node.seeded = Some(Box::new(SeededAddress {
                host: node.host.clone(),
                port: node.port,
                capacities: node.capacities.clone(),
            }));
        } else if let Some(seeded) = guard
            .get(&node.node_id)
            .and_then(|known| known.seeded.clone())
        {
            node.host.clone_from(&seeded.host);
            node.port = seeded.port;
            node.capacities.extend(seeded.capacities.clone());
            if node.local_models.is_empty()
                && let Some(known) = guard.get(&node.node_id)
            {
                node.local_models.clone_from(&known.local_models);
            }
            node.seeded = Some(seeded);
        }
        guard.insert(node.node_id.clone(), node.clone());
        Ok(node)
    }

    /// Registra un nodo semilla (clúster sin mDNS).
    ///
    /// # Errors
    /// Propaga los errores de [`NodeRegistry::upsert`].
    pub fn add_seed(
        &self,
        node_id: impl Into<String>,
        host: impl Into<String>,
        port: u16,
        capacities: BTreeMap<String, f64>,
    ) -> Result<DiscoveredNode, DiscoveryError> {
        let mut node = DiscoveredNode::new(node_id, host, port, capacities);
        "seed".clone_into(&mut node.source);
        self.upsert(node)
    }

    /// Devuelve un nodo registrado.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn get(&self, node_id: &str) -> Result<Option<DiscoveredNode>, DiscoveryError> {
        Ok(self.lock()?.get(node_id).cloned())
    }

    /// Elimina un nodo. Devuelve `true` si existía.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn remove(&self, node_id: &str) -> Result<bool, DiscoveryError> {
        Ok(self.lock()?.remove(node_id).is_some())
    }

    /// Elimina nodos obsoletos y devuelve sus identificadores.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn prune(&self) -> Result<Vec<String>, DiscoveryError> {
        self.prune_at(now_secs())
    }

    /// Elimina los nodos que superan el TTL respecto a `now` (segundos desde epoch).
    ///
    /// Existe aparte de [`NodeRegistry::prune`] para que los tests y las herramientas
    /// de diagnóstico puedan razonar sobre el tiempo sin esperar de verdad.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn prune_at(&self, now: u64) -> Result<Vec<String>, DiscoveryError> {
        let mut guard = self.lock()?;
        let stale: Vec<String> = guard
            .iter()
            .filter(|(_, node)| node.age(now) > self.ttl)
            .map(|(node_id, _)| node_id.clone())
            .collect();
        for node_id in &stale {
            guard.remove(node_id);
        }
        Ok(stale)
    }

    /// The nodes not heard of for longer than the TTL, left where they are.
    ///
    /// [`NodeRegistry::prune`] removes on silence alone, and silence is not absence: with a
    /// small fanout a node that is alive may not be heard for a while. Whoever calls this asks
    /// each of them whether it lives, keeps the ones that answer ([`NodeRegistry::heard`]) and
    /// removes the others.
    ///
    /// # Errors
    /// Returns [`DiscoveryError::Registry`] if the mutex is poisoned.
    pub fn silent(&self) -> Result<Vec<DiscoveredNode>, DiscoveryError> {
        let now = now_secs();
        Ok(self
            .lock()?
            .values()
            .filter(|node| node.age(now) > self.ttl)
            .cloned()
            .collect())
    }

    /// Notes that a node was heard just now, without changing anything else of it. Returns
    /// whether it is in the registry.
    ///
    /// # Errors
    /// Returns [`DiscoveryError::Registry`] if the mutex is poisoned.
    pub fn heard(&self, node_id: &str) -> Result<bool, DiscoveryError> {
        let mut guard = self.lock()?;
        Ok(guard
            .get_mut(node_id)
            .map(|node| node.last_seen = now_secs())
            .is_some())
    }

    /// Copia ordenada de los nodos registrados.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn snapshot(&self) -> Result<Vec<DiscoveredNode>, DiscoveryError> {
        Ok(self.lock()?.values().cloned().collect())
    }

    /// Capacidades listas para el planificador.
    ///
    /// # Errors
    /// Propaga los errores de [`NodeRegistry::snapshot`].
    pub fn capacities(&self) -> Result<Vec<NodeCapacity>, DiscoveryError> {
        Ok(self
            .snapshot()?
            .iter()
            .map(DiscoveredNode::to_capacity)
            .collect())
    }

    /// Número de nodos registrados.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn len(&self) -> Result<usize, DiscoveryError> {
        Ok(self.lock()?.len())
    }

    /// Indica si el registro está vacío.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Registry`] si el mutex está envenenado.
    pub fn is_empty(&self) -> Result<bool, DiscoveryError> {
        Ok(self.lock()?.is_empty())
    }

    fn lock(
        &self,
    ) -> Result<std::sync::MutexGuard<'_, BTreeMap<String, DiscoveredNode>>, DiscoveryError> {
        self.nodes
            .lock()
            .map_err(|error| DiscoveryError::Registry(error.to_string()))
    }
}

/// Anuncio mDNS de un nodo y navegador de otros nodos.
///
/// La parte de red se delega en `mdns-sd`; si el sistema no permite multicast el
/// constructor devuelve [`DiscoveryError::Unavailable`] y el llamante puede seguir con
/// una lista de semillas estática.
pub struct MdnsDiscovery {
    node_id: String,
    port: u16,
    capacities: BTreeMap<String, f64>,
    has_telomerase: bool,
    local_models: Vec<String>,
    requires_auth: bool,
    registry: NodeRegistry,
    daemon: Option<Arc<mdns_sd::ServiceDaemon>>,
    fullname: Option<String>,
}

impl std::fmt::Debug for MdnsDiscovery {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("MdnsDiscovery")
            .field("node_id", &self.node_id)
            .field("port", &self.port)
            .field("capacities", &self.capacities)
            .field("has_telomerase", &self.has_telomerase)
            .field("local_models", &self.local_models)
            .field("requires_auth", &self.requires_auth)
            .field("registry", &self.registry)
            .field("running", &self.daemon.is_some())
            .field("fullname", &self.fullname)
            .finish()
    }
}

impl MdnsDiscovery {
    /// Prepara el anuncio. No abre sockets hasta [`MdnsDiscovery::start`].
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Config`] si el identificador o el puerto son inválidos.
    pub fn new(
        node_id: impl Into<String>,
        port: u16,
        capacities: BTreeMap<String, f64>,
        registry: NodeRegistry,
    ) -> Result<Self, DiscoveryError> {
        let node_id = node_id.into();
        if node_id.is_empty() {
            return Err(DiscoveryError::Config("node_id vacío".to_owned()));
        }
        if port == 0 {
            return Err(DiscoveryError::Config(
                "el puerto anunciado no puede ser 0".to_owned(),
            ));
        }
        Ok(Self {
            node_id,
            port,
            capacities,
            has_telomerase: false,
            local_models: Vec::new(),
            requires_auth: false,
            registry,
            daemon: None,
            fullname: None,
        })
    }

    /// Anuncia si el nodo exige el token del enjambre.
    ///
    /// El token **no** se anuncia nunca: mDNS es multicast y legible por cualquiera en la
    /// LAN. El anuncio transporta sólo la necesidad de autenticación para que el orquestador
    /// sepa que tiene que presentar credenciales.
    #[must_use]
    pub const fn with_requires_auth(mut self, requires_auth: bool) -> Self {
        self.requires_auth = requires_auth;
        self
    }

    /// Añade una capacidad numérica al anuncio.
    ///
    /// `capacities` transporta lo que el planificador necesita (`vram_gb`, `ram_gb`, ...) y
    /// además cualquier dato que un consumidor quiera publicar. El ingress de un nodo anuncia
    /// por aquí su puerto HTTP (`ingress_port`): es el único canal numérico libre del anuncio
    /// y leerlo desde el otro lado no exige tocar el protocolo.
    #[must_use]
    pub fn with_capacity(mut self, key: impl Into<String>, value: f64) -> Self {
        self.capacities.insert(key.into(), value);
        self
    }

    /// Prepara el anuncio a partir del perfil completo del nodo.
    ///
    /// Es la vía recomendada: anuncia capacidades, telomerasa y modelos locales en un
    /// solo paso, de modo que el orquestador puede decidir el crecimiento con lo que
    /// ve en el registro, sin sondear cada nodo.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Config`] si el identificador o el puerto son inválidos.
    pub fn new_for_profile(
        profile: &NodeProfile,
        port: u16,
        registry: NodeRegistry,
    ) -> Result<Self, DiscoveryError> {
        let mut capacities = BTreeMap::new();
        capacities.insert("vram_gb".to_owned(), profile.vram_gb);
        capacities.insert("ram_gb".to_owned(), profile.ram_gb);
        capacities.insert("npu_tops".to_owned(), profile.npu_tops);
        capacities.insert("latency_ms".to_owned(), profile.latency_ms);
        let mut this = Self::new(profile.node_id.clone(), port, capacities, registry)?;
        this.has_telomerase = profile.has_telomerase;
        this.local_models.clone_from(&profile.local_models);
        Ok(this)
    }

    /// Nombre completo del servicio anunciado.
    #[must_use]
    pub fn service_name(&self) -> String {
        format!("{}.{SERVICE_TYPE}", self.node_id)
    }

    /// Propiedades que viajan en el anuncio mDNS.
    ///
    /// Se separa de [`MdnsDiscovery::start`] para que sea **verificable sin red**: multicast
    /// no es determinista y no se puede probar en un test, pero el contenido del anuncio sí.
    /// Es el contrato que lee `node_from_service` al otro lado, así que si alguien lo cambia
    /// sin cambiar el lector, un test lo dice.
    #[must_use]
    pub fn announcement_properties(&self) -> Vec<(&'static str, String)> {
        vec![
            ("node_id", self.node_id.clone()),
            (
                "capacities",
                serde_json::to_string(&self.capacities).unwrap_or_else(|_| "{}".to_owned()),
            ),
            (
                "telomerase",
                if self.has_telomerase { "1" } else { "0" }.to_owned(),
            ),
            (
                "models",
                serde_json::to_string(&self.local_models).unwrap_or_else(|_| "[]".to_owned()),
            ),
            (
                "auth",
                if self.requires_auth { "1" } else { "0" }.to_owned(),
            ),
            ("protocol", "1".to_owned()),
        ]
    }

    /// Declara los modelos que el nodo ejecuta por su cuenta.
    ///
    /// Se anuncia en una propiedad de texto, así que es el único canal por el que un par
    /// puede saber **qué modelo** sirve otro nodo. Sin este dato un registro de expertos no
    /// puede enrutar una petición a un par: sabría que existe, no qué atiende.
    #[must_use]
    pub fn with_local_models(mut self, local_models: Vec<String>) -> Self {
        self.local_models = local_models;
        self
    }

    /// Registro compartido de nodos.
    #[must_use]
    pub fn registry(&self) -> &NodeRegistry {
        &self.registry
    }

    /// Publica el servicio y empieza a navegar.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Unavailable`] si mDNS no está operativo.
    pub fn start(&mut self, host: IpAddr) -> Result<(), DiscoveryError> {
        if self.daemon.is_some() {
            return Ok(());
        }
        let daemon = mdns_sd::ServiceDaemon::new()
            .map_err(|error| DiscoveryError::Unavailable(error.to_string()))?;
        let service = self.service_info(host)?;
        let fullname = service.get_fullname().to_owned();
        daemon
            .register(service)
            .map_err(|error| DiscoveryError::Unavailable(error.to_string()))?;
        self.fullname = Some(fullname);
        self.daemon = Some(Arc::new(daemon));
        Ok(())
    }

    /// Starts listening for the announcements of others **without announcing this node**.
    ///
    /// For a node nobody on the network can reach —its ingress is bound to the loopback
    /// address—: an announcement would name addresses of the machine where the node does not
    /// listen, and every peer that believed it would wait on a dead address. Such a node still
    /// hears the others and can ask them. Idempotent, like [`MdnsDiscovery::start`].
    ///
    /// # Errors
    /// [`DiscoveryError::Unavailable`] if the daemon does not start.
    pub fn start_listening(&mut self) -> Result<(), DiscoveryError> {
        if self.daemon.is_some() {
            return Ok(());
        }
        let daemon = mdns_sd::ServiceDaemon::new()
            .map_err(|error| DiscoveryError::Unavailable(error.to_string()))?;
        self.daemon = Some(Arc::new(daemon));
        Ok(())
    }

    /// Whether this node is announced on the network (`false` before a start and after
    /// [`MdnsDiscovery::start_listening`]).
    #[must_use]
    pub fn is_announced(&self) -> bool {
        self.fullname.is_some()
    }

    /// The service this node announces when it listens on `host`.
    ///
    /// # The defect it closes
    ///
    /// A node that listens on every interface was announced with the address it listens on,
    /// `0.0.0.0`. That is not an address anybody can connect to: the library drops it, because
    /// it belongs to no interface, and the announcement went out naming a node and no way to
    /// reach it. Every test passed `--no-discovery`, so nothing ever looked.
    ///
    /// For the unspecified address the service is announced with **no** address of its own and
    /// the library is asked to fill in, and keep up to date, the addresses of the interfaces the
    /// machine really has. A concrete address is announced as it is.
    ///
    /// # Errors
    /// [`DiscoveryError::Config`] if the library rejects the name, the port or the properties.
    pub fn service_info(&self, host: IpAddr) -> Result<mdns_sd::ServiceInfo, DiscoveryError> {
        let properties = self.announcement_properties();
        let host_name = format!("{}.local.", self.node_id);
        let service = if host.is_unspecified() {
            mdns_sd::ServiceInfo::new(
                SERVICE_TYPE,
                &self.node_id,
                &host_name,
                (),
                self.port,
                &properties[..],
            )
            .map(mdns_sd::ServiceInfo::enable_addr_auto)
        } else {
            mdns_sd::ServiceInfo::new(
                SERVICE_TYPE,
                &self.node_id,
                &host_name,
                host,
                self.port,
                &properties[..],
            )
        };
        service.map_err(|error| DiscoveryError::Config(error.to_string()))
    }

    /// Retira el anuncio y detiene el navegador. Es idempotente.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Unavailable`] si el demonio no responde.
    pub fn stop(&mut self) -> Result<(), DiscoveryError> {
        if let Some(daemon) = self.daemon.take() {
            if let Some(fullname) = self.fullname.take() {
                let _ = daemon.unregister(&fullname);
            }
            daemon
                .shutdown()
                .map_err(|error| DiscoveryError::Unavailable(error.to_string()))?;
        }
        Ok(())
    }
    /// Escucha mDNS durante `window` y devuelve los nodos descubiertos.
    ///
    /// # Errors
    /// Devuelve [`DiscoveryError::Unavailable`] si el navegador no arranca.
    pub fn discover(&self, window: Duration) -> Result<Vec<DiscoveredNode>, DiscoveryError> {
        let daemon = self
            .daemon
            .as_ref()
            .ok_or_else(|| DiscoveryError::Unavailable("el anuncio no está activo".to_owned()))?;
        let receiver = daemon
            .browse(SERVICE_TYPE)
            .map_err(|error| DiscoveryError::Unavailable(error.to_string()))?;
        let deadline = std::time::Instant::now() + window;
        while std::time::Instant::now() < deadline {
            if let Ok(mdns_sd::ServiceEvent::ServiceResolved(info)) =
                receiver.recv_timeout(Duration::from_millis(200))
                && let Some(node) = node_from_service(&info)
                && node.node_id != self.node_id
            {
                self.registry.upsert(node)?;
            }
        }
        self.registry.snapshot()
    }
}

/// Of the addresses a node was resolved to, the one to connect to.
///
/// The addresses arrive as a set, and the first of a set is whichever the hasher puts first: the
/// same node could be recorded under its LAN address on one run and under a link-local IPv6
/// address —which cannot be written in a URL without its scope— on the next. The order of
/// preference is fixed instead: a private IPv4 address, then any other IPv4 that is not loopback,
/// then a routable IPv6, then loopback. An unspecified or link-local address is never chosen
/// while anything else exists, and among equals the lowest address wins so that two runs agree.
#[must_use]
pub fn reachable_address(addresses: impl IntoIterator<Item = IpAddr>) -> Option<String> {
    let rank = |address: &IpAddr| -> u8 {
        match address {
            IpAddr::V4(v4) if v4.is_unspecified() => 9,
            IpAddr::V4(v4) if v4.is_loopback() => 4,
            IpAddr::V4(v4) if v4.is_link_local() => 5,
            IpAddr::V4(v4) if v4.is_private() => 0,
            IpAddr::V4(_) => 1,
            IpAddr::V6(v6) if v6.is_unspecified() => 9,
            IpAddr::V6(v6) if v6.is_loopback() => 4,
            // fe80::/10, link-local: needs a scope to be used.
            IpAddr::V6(v6) if (v6.segments()[0] & 0xffc0) == 0xfe80 => 6,
            IpAddr::V6(_) => 2,
        }
    };
    addresses
        .into_iter()
        .filter(|address| rank(address) < 9)
        .min_by_key(|address| (rank(address), *address))
        .map(|address| address.to_string())
}

fn node_from_service(info: &mdns_sd::ResolvedService) -> Option<DiscoveredNode> {
    let node_id = info.get_property_val_str("node_id").map_or_else(
        || info.fullname.split('.').next().unwrap_or("").to_owned(),
        ToOwned::to_owned,
    );
    let capacities = info
        .get_property_val_str("capacities")
        .and_then(|raw| serde_json::from_str::<BTreeMap<String, f64>>(raw).ok())
        .unwrap_or_default();
    let has_telomerase = info
        .get_property_val_str("telomerase")
        .is_some_and(|raw| raw == "1" || raw.eq_ignore_ascii_case("true"));
    let local_models = info
        .get_property_val_str("models")
        .and_then(|raw| serde_json::from_str::<Vec<String>>(raw).ok())
        .unwrap_or_default();
    let host = reachable_address(info.addresses.iter().map(mdns_sd::ScopedIp::to_ip_addr))?;
    let requires_auth = info
        .get_property_val_str("auth")
        .is_some_and(|raw| raw == "1" || raw.eq_ignore_ascii_case("true"));
    Some(
        DiscoveredNode::new(node_id, host, info.port, capacities)
            .with_telomerase(has_telomerase)
            .with_local_models(local_models)
            .with_requires_auth(requires_auth),
    )
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;

    #[test]
    fn a_node_that_only_listens_is_not_announced() {
        let registry = NodeRegistry::new(Duration::from_secs(60));
        let mut discovery =
            MdnsDiscovery::new("quiet", 17010, BTreeMap::new(), registry).expect("discovery");
        assert!(!discovery.is_announced());
        if discovery.start_listening().is_err() {
            // A machine without multicast: there is nothing to listen on, and nothing to assert.
            return;
        }
        assert!(
            !discovery.is_announced(),
            "ANNOUNCED: a node that only listens put itself on the network"
        );
        discovery
            .discover(Duration::from_millis(50))
            .expect("it can still hear the others");
        discovery.stop().expect("stop");
    }

    #[test]
    fn what_is_heard_of_a_seeded_node_does_not_move_it() {
        let registry = NodeRegistry::new(Duration::from_secs(60));
        let mut seed_capacities = BTreeMap::new();
        seed_capacities.insert("ingress_port".to_owned(), 8080.0);
        let mut seed = DiscoveredNode::new("b", "127.0.0.1", 8080, seed_capacities)
            .with_local_models(vec!["model-b".to_owned()]);
        "seed".clone_into(&mut seed.source);
        registry.upsert(seed).expect("the seed");

        // The same node, heard on the network at an address of another interface.
        let mut heard_capacities = BTreeMap::new();
        heard_capacities.insert("ingress_port".to_owned(), 9999.0);
        heard_capacities.insert("vram_gb".to_owned(), 8.0);
        registry
            .upsert(
                DiscoveredNode::new("b", "172.29.0.1", 17010, heard_capacities)
                    .with_requires_auth(true),
            )
            .expect("the announcement");

        let known = registry.get("b").expect("registry").expect("the node");
        assert_eq!(
            (known.host.as_str(), known.port),
            ("127.0.0.1", 8080),
            "MOVED: what was overheard replaced where the operator said the node is"
        );
        assert_eq!(known.capacities.get("ingress_port"), Some(&8080.0));
        assert_eq!(
            known.capacities.get("vram_gb"),
            Some(&8.0),
            "what only it knows is kept"
        );
        assert!(known.requires_auth);
        assert_eq!(known.local_models, vec!["model-b".to_owned()]);
        assert_eq!(known.source, "mdns", "and the entry says it was heard");

        // A node nobody seeded is where its announcement says.
        registry
            .upsert(DiscoveredNode::new(
                "c",
                "192.168.1.7",
                17010,
                BTreeMap::new(),
            ))
            .expect("first");
        registry
            .upsert(DiscoveredNode::new(
                "c",
                "192.168.1.9",
                17010,
                BTreeMap::new(),
            ))
            .expect("second");
        assert_eq!(
            registry.get("c").expect("registry").expect("c").host,
            "192.168.1.9"
        );
    }

    #[test]
    fn a_node_on_every_interface_announces_the_addresses_of_the_machine() {
        let discovery =
            MdnsDiscovery::new("cell-a", 17010, BTreeMap::new(), NodeRegistry::default())
                .expect("discovery");
        let everywhere = discovery
            .service_info(IpAddr::V4(std::net::Ipv4Addr::UNSPECIFIED))
            .expect("service");
        assert!(
            everywhere.is_addr_auto(),
            "DEFECT REPRODUCED: 0.0.0.0 announced as if it were an address"
        );
        assert!(
            everywhere.get_addresses().is_empty(),
            "no address of its own: {:?}",
            everywhere.get_addresses()
        );

        let fixed: IpAddr = "192.168.1.20".parse().expect("address");
        let there = discovery.service_info(fixed).expect("service");
        assert!(!there.is_addr_auto());
        assert!(there.get_addresses().contains(&fixed));
    }

    #[test]
    fn the_address_to_connect_to_does_not_depend_on_the_order_of_a_set() {
        let parse = |raw: &[&str]| -> Vec<IpAddr> {
            raw.iter().map(|a| a.parse().expect("address")).collect()
        };
        let mixed = parse(&[
            "fe80::1",
            "0.0.0.0",
            "127.0.0.1",
            "192.168.1.20",
            "10.0.0.7",
            "8.8.8.8",
        ]);
        assert_eq!(
            reachable_address(mixed.clone()).as_deref(),
            Some("10.0.0.7")
        );
        let mut reversed = mixed;
        reversed.reverse();
        assert_eq!(reachable_address(reversed).as_deref(), Some("10.0.0.7"));

        assert_eq!(
            reachable_address(parse(&["fe80::1", "2001:db8::5"])).as_deref(),
            Some("2001:db8::5"),
            "a routable IPv6 before a link-local one"
        );
        assert_eq!(
            reachable_address(parse(&["127.0.0.1", "fe80::1"])).as_deref(),
            Some("127.0.0.1")
        );
        assert_eq!(reachable_address(parse(&["0.0.0.0", "::"])), None);
        assert_eq!(reachable_address(Vec::new()), None);
    }

    fn capacities() -> BTreeMap<String, f64> {
        BTreeMap::from([("vram_gb".to_owned(), 6.0), ("ram_gb".to_owned(), 32.0)])
    }

    #[test]
    fn registry_tracks_and_prunes() {
        let registry = NodeRegistry::new(Duration::from_secs(5));
        let seed = registry
            .add_seed("n1", "127.0.0.1", 9001, capacities())
            .expect("semilla");
        registry
            .upsert(DiscoveredNode::new(
                "n2",
                "127.0.0.2",
                9002,
                BTreeMap::new(),
            ))
            .expect("nodo");
        assert_eq!(registry.len().expect("len"), 2);
        assert!(
            !registry.is_empty().expect("vacío"),
            "el registro no debe estar vacío"
        );
        assert_eq!(
            registry.snapshot().expect("snapshot")[0].node_id,
            "n1".to_owned()
        );

        // Nadie es obsoleto todavía.
        assert_eq!(registry.prune_at(seed.last_seen).expect("prune").len(), 0);
        // Con 10 s de antigüedad y TTL de 5 s, ambos caen.
        let pruned = registry.prune_at(seed.last_seen + 10).expect("prune");
        assert_eq!(pruned.len(), 2);
        assert!(registry.is_empty().expect("vacío"));
        assert_eq!(registry.prune().expect("prune").len(), 0);
    }

    #[test]
    fn seed_maps_to_capacity() {
        let registry = NodeRegistry::default();
        let node = registry
            .add_seed("n1", "10.0.0.5", 8123, capacities())
            .expect("semilla");
        assert_eq!(node.source, "seed");
        let capacity = node.to_capacity();
        assert_eq!(capacity.node_id, "n1");
        assert_eq!(capacity.host, "10.0.0.5");
        assert_eq!(capacity.port, 8123);
        assert!((capacity.vram_gb - 6.0).abs() < f64::EPSILON);
        assert!((capacity.latency_ms - 1.0).abs() < f64::EPSILON);
    }

    #[test]
    fn remove_reports_missing_nodes() {
        let registry = NodeRegistry::default();
        assert!(!registry.remove("nope").expect("remove"));
        registry
            .add_seed("n1", "127.0.0.1", 1, BTreeMap::new())
            .expect("semilla");
        assert!(registry.remove("n1").expect("remove"));
        assert!(registry.get("n1").expect("consulta").is_none());
        assert_eq!(registry.capacities().expect("capacidades").len(), 0);
    }

    #[test]
    fn mdns_validates_configuration() {
        let error = MdnsDiscovery::new("", 9000, BTreeMap::new(), NodeRegistry::default());
        assert!(matches!(error, Err(DiscoveryError::Config(_))));
        let error = MdnsDiscovery::new("n1", 0, BTreeMap::new(), NodeRegistry::default());
        assert!(matches!(error, Err(DiscoveryError::Config(_))));
        let discovery =
            MdnsDiscovery::new("n1", 9000, capacities(), NodeRegistry::default()).expect("válido");
        assert_eq!(discovery.service_name(), format!("n1.{SERVICE_TYPE}"));
        assert_eq!(discovery.registry().len().expect("len"), 0);
    }

    #[test]
    fn discover_without_start_is_an_error() {
        let discovery =
            MdnsDiscovery::new("n1", 9000, capacities(), NodeRegistry::default()).expect("válido");
        let error = discovery.discover(Duration::from_millis(10));
        assert!(matches!(error, Err(DiscoveryError::Unavailable(_))));
    }

    #[test]
    fn node_age_is_monotonic() {
        let node = DiscoveredNode::new("n1", "127.0.0.1", 1, BTreeMap::new());
        assert_eq!(node.age(node.last_seen), Duration::ZERO);
        assert!(node.age(node.last_seen + 10) >= Duration::from_secs(10));
    }

    #[test]
    fn el_registro_que_ve_el_anuncio_es_el_del_llamante() {
        // Es la invariante que hace que el descubrimiento alimente al ingress sin semillas:
        // `discover` escribe en `self.registry`, y `self.registry` tiene que ser **el mismo**
        // que lee el enrutador de expertos. Si `MdnsDiscovery` se quedara una copia propia,
        // el nodo anunciaría y descubriría pares que luego nadie enrutaría, y el fallo sería
        // invisible: mDNS funcionaría y el clúster no se enteraría.
        let shared = NodeRegistry::default();
        let discovery = MdnsDiscovery::new("n1", 9000, capacities(), shared.clone())
            .expect("configuración válida");

        // Lo que entra por un lado se ve por el otro.
        shared
            .add_seed("par", "127.0.0.1", 19000, capacities())
            .expect("semilla válida");
        assert_eq!(
            discovery.registry().len().expect("len"),
            1,
            "el anuncio debe ver lo que se registra desde fuera"
        );
    }

    #[test]
    fn el_puerto_de_ingress_y_los_modelos_se_anuncian() {
        // Un par descubierto sólo es destino de reenvío si su anuncio lleva el puerto HTTP y
        // el modelo. El puerto viaja dentro de `capacities` (único canal numérico) y el
        // modelo en la propiedad `models`. Sin ambos el nodo existiría y no serviría para
        // enrutar, y el fallo sería silencioso: mDNS funcionaría y nadie enrutaría.
        let discovery = MdnsDiscovery::new("n1", 9000, capacities(), NodeRegistry::default())
            .expect("configuración válida")
            .with_capacity("ingress_port", 18_080.0)
            .with_local_models(vec!["ncm-chat".to_owned()]);

        let properties: BTreeMap<&str, String> =
            discovery.announcement_properties().into_iter().collect();

        let announced: BTreeMap<String, f64> =
            serde_json::from_str(properties.get("capacities").expect("capacities anunciadas"))
                .expect("capacities deben ser JSON");
        assert_eq!(announced.get("ingress_port"), Some(&18_080.0));
        assert_eq!(announced.get("vram_gb"), Some(&6.0));

        let models: Vec<String> =
            serde_json::from_str(properties.get("models").expect("models anunciado"))
                .expect("models debe ser JSON");
        assert_eq!(models, vec!["ncm-chat".to_owned()]);
        assert_eq!(properties.get("node_id").map(String::as_str), Some("n1"));
    }
}
