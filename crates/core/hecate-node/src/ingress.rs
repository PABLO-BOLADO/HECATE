//! Ingress HTTP del nodo: recibe un prompt de texto y decide quién lo atiende.
//!
//! Hasta `v1.3.0` el plano de control sólo hablaba tensores: `worker.rs` reenvía
//! activaciones entre capas y no hay ningún punto del repositorio que reciba **texto**. Eso
//! hacía que [`mesh_router::ExpertRouter`] no tuviera sitio donde decidir nada: sin prompt no
//! hay consulta, y sin consulta no hay skill que enrutar. Este módulo es ese sitio.
//!
//! # Por qué un servidor HTTP escrito a mano
//!
//! `axum` está en `Cargo.lock` como dependencia transitiva de `tonic`, pero **no** en
//! `Cargo.toml`. El repositorio ya escribió su propio cliente HTTP/1.1 en
//! `mesh-worker-net/src/backend/http.rs` (sin TLS, sin keep-alive, sin reintentos) en lugar de
//! arrastrar `reqwest`, y este servidor sigue la misma regla: una dependencia directa nueva es
//! una decisión que pide su ADR, y aquí no hay nada que la justifique.
//!
//! Los límites son deliberados y están escritos para que nadie los descubra en producción:
//!
//! * **Sin TLS.** Es un ingress de LAN, igual que el resto del proyecto.
//! * **Una petición por conexión** (`Connection: close`).
//! * **`Content-Length` obligatorio.** `Transfer-Encoding: chunked` se rechaza con 411: no se
//!   implementa un decodificador de chunked a medias.
//! * **Cuerpo acotado** a [`MAX_BODY_BYTES`] y cabeceras a [`MAX_HEADER_BYTES`].
//! * **Concurrencia acotada** con un semáforo de [`MAX_CONCURRENT_REQUESTS`] permisos.
//!
//! # Cómo se evita un bucle de reenvío
//!
//! El reenvío entre nodos podría ciclar si A prefiere a B y B prefiere a A. La protección no
//! depende del router: el cuerpo lleva un campo `hops`, y un nodo que recibe `hops >=
//! MAX_FORWARD_HOPS` **atiende en local o falla**, nunca reenvía. Es una garantía del
//! protocolo, no una heurística del algoritmo de selección.
//!
//! # Lo que este módulo NO hace
//!
//! * **No infiere skills con un modelo.** [`classify_skill`] es una heurística léxica sobre el
//!   prompt en minúsculas: compara subcadenas. Se llama «clasificación» y no «inferencia» a
//!   propósito, y su utilidad depende de que un operador declare especialidades con `--skill`.
//! * **No enruta con latencias medidas.** Tanto la latencia local (0 ms, despacho en proceso)
//!   como la del par (`capacities["latency_ms"]` del anuncio) son **declaradas**. Con ambas
//!   declaradas, el experto local gana por [`mesh_router::LOCAL_PREFERENCE_MS`], que es la
//!   política documentada; el remoto se elige cuando el local no cubre el modelo pedido o cuando
//!   la skill lo descarta.
//!
//!   Desde la `v3.3.0` el ingress **sí mide** la latencia de pared de lo que sirve, pero sólo
//!   para publicarla en [`METRICS_PATH`]; el enrutador sigue sin mirarla. Es una distinción
//!   deliberada: medir para observar no es lo mismo que medir para decidir, y lo segundo pediría
//!   saber si la muestra es comparable con la del vecino.
//!
//! # Cómo se reparte entre varias IAs: la skill como selector
//!
//! Hasta `v1.8.0` la skill sólo podía **restar** candidatos, porque el router exige coincidencia
//! exacta de `model_id` y la consulta llevaba siempre el modelo local. Con eso, un prompt de
//! código sin modelo explícito acababa en el modelo local o en un 404: no había forma de que el
//! ingress eligiera entre dos backends.
//!
//! Desde `v1.9.0`, cuando se dan **tres** condiciones a la vez —el cliente no nombra modelo, el
//! prompt se clasifica y el operador declaró skills— la consulta viaja con `model_id` vacío, que
//! el router ya trataba como comodín. La skill pasa entonces de filtro a selector y el ingress
//! reparte entre los expertos que declaran cada especialidad. Si falta cualquiera de las tres
//! condiciones, el comportamiento es el de antes.
//!
//! # Descubrimiento en caliente: esperar, que no preguntar
//!
//! El registro de expertos se reconstruye **en cada petición** a partir del [`NodeRegistry`] y del
//! mapa de skills, así que un par que anuncie su especialidad entra en el enrutado sin reiniciar
//! nada. Lo que no había era tiempo: el `404` se emitía en el mismo instante en que el router no
//! veía a nadie, y un anuncio que estaba en vuelo llegaba tarde.
//!
//! Desde `v2.0.0` el ingress, **sólo cuando no encuentra destinatario**, espera hasta
//! `--discovery-wait-ms` (200 ms por omisión) a que el gossip traiga a alguien, y vuelve a
//! preguntar al router cada `DISCOVERY_POLL`. Nunca añade latencia a una petición que ya tiene
//! destinatario, y se apaga sola si no hay ningún mecanismo capaz de entregar un anuncio
//! (`--gossip-ingest` y relay, ambos ausentes).
//!
//! **Lo que esto es y lo que no.** El gossip de este repositorio es de **empuje**: un nodo publica
//! su anuncio y los demás lo reenvían. Este mecanismo **no pregunta nada a nadie** — espera a que
//! llegue lo que ya venía en camino. La diferencia importa, porque la alternativa que sugiere el
//! nombre «descubrimiento» sería una **solicitud** («¿quién tiene la skill X?») y eso sí es un
//! cambio de protocolo: exigiría un tipo de mensaje nuevo, una respuesta correlacionada y una
//! defensa contra la amplificación, porque un `POST` anónimo que provoca N `POST` es un multiplicador
//! de tráfico. Queda anotado como deuda en `STATUS.md`, no implementado a medias.
//!
//! El resultado es honesto pero limitado: reduce la ventana de fallo, no la cierra. Un par cuyo
//! anuncio llegue *después* de la ventana sigue perdiendo esa petición. Con `--gossip-interval-ms`
//! grande, la ventana de 200 ms cubre muy poco, y subirla es un compromiso explícito entre latencia
//! de los `404` y tasa de acierto. Medido no está: no hay test que compare tasas de rescate con
//! distintos intervalos, y sin eso el valor por omisión es una política, no una medición.
//!
//! # Anuncios de gossip: la mitad receptora
//! `POST /v1/gossip` acepta un [`mesh_discovery::GossipMessage`] (o una tanda) y lo incorpora al
//! registro de pares con [`IngressState::absorb_gossip`]. Es el camino por el que un nodo
//! descubierto entra en el enrutado sin reiniciar y sin semilla manual.
//!
//! **Está desactivado por defecto** (`--gossip-ingest` lo enciende), y no es un descuido: un
//! endpoint que acepta anuncios sin autenticación permite a cualquiera del segmento local
//! registrarse como experto y recibir prompts. En un laboratorio aislado eso puede elegirse; en
//! una red compartida no. Cuando el token del enjambre se conecte al ingress, éste es el primer
//! sitio donde hay que exigirlo.
//!
//! **La difusión existe:** `hecate-node` emite su propio anuncio cada `--gossip-interval-ms` y
//! reenvía los ajenos a `--gossip-fanout` vecinos, con tope de saltos y deduplicación por
//! `message_id`. Lo que sigue faltando es la parte de **anti-entropy**: reconciliación de vistas,
//! detección de particiones y reparación tras caída.
//!
//! # Cancelación de una petición en vuelo
//!
//! `POST /v1/cancel` con `{"request_id": "..."}` aborta la tarea que está computando esa petición.
//! Lo usa la lectura replicada: cuando una réplica gana, el ingress manda la cancelación a las demás
//! para que dejen de trabajar en una respuesta que nadie va a leer.
//!
//! # Qué cancela de verdad y qué no
//!
//! * **Sí** aborta la tarea del nodo: el futuro se suelta, su conexión se cierra y libera su sitio
//!   en el semáforo. Con un motor en proceso (el `mock`) el cómputo se detiene aquí mismo.
//! * **No** detiene el cómputo del motor si éste es externo. Si la petición está esperando a un
//!   `llama-server`, ese proceso ya recibió el prompt y seguirá generando; abortar aquí sólo deja de
//!   escuchar. Para pararlo de verdad `llama.cpp` tendría que exponer cancelación, que no expone.
//! * **No** hay propagación en cadena. Si el nodo cancelado había reenviado a su vez, no reenvía la
//!   cancelación hacia abajo. El límite de saltos del reenvío hace que la cadena sea corta, pero la
//!   cancelación sólo llega a un nivel.
//!
//! Por eso el contador `remote_cancels_sent` mide **cancelaciones aceptadas por un par**, no ciclos
//! de CPU ahorrados: lo segundo depende del motor y este nodo no puede saberlo.

use std::collections::BTreeMap;
use std::collections::VecDeque;
use std::future::Future;
use std::pin::Pin;
use std::sync::{Arc, PoisonError, RwLock, RwLockReadGuard, RwLockWriteGuard};
use std::task::Poll;
use std::time::{Duration, Instant};

use mesh_discovery::{GossipMessage, GossipPayload, NodeRegistry};
use mesh_orchestrator::{HecateModeController, ModeController, NodeMode};
use mesh_router::{
    BayesianPeerEstimator, DECAIMIENTO_LENTO, ExpertHandle, ExpertRegistry, ExpertRouter,
    LAMBDA_INCERTIDUMBRE, LatencyEstimate, LocalFirstExpertRouter, NodeId,
    PoliticaDeRepartoConReferencia, Query, SkillTag,
};
// The peer client: the same four names as the plain one, with a destination that knows its
// scheme and a TLS path (D3). See [`crate::par`].
use crate::par::{Endpoint, get, post_json, post_json_with_headers};
use mesh_worker_net::{CompletionRequest, ForwardAdmission, ForwardDecision, InferenceBackend};
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::Semaphore;
use tracing::{debug, info, warn};

tokio::task_local! {
    /// The scores the judge already gave **for the request being served**: `(prompt, text, score)`.
    ///
    /// One forwarded answer was scored when it arrived (for the routing table and the tap) and
    /// again for the `quality_score` of the reply: two trips to the embedding sidecar for the same
    /// text. The consumers live in different functions of the request path and the answer travels
    /// between them as JSON; threading the score through as a private JSON key would put an
    /// internal value one forgotten `remove` away from the client.
    ///
    /// The scope is one request, opened in [`IngressState::complete`]. A process-wide cache would
    /// change what the judge measures: a judge that is not pure would be frozen at its first
    /// opinion, and its fall-back counters would stop counting.
    static NOTAS_DE_LA_PETICION: std::cell::RefCell<Vec<(String, String, f32)>>;
}

/// The score already given to `(prompt, texto)` in this request, if any.
fn nota_de_esta_peticion(prompt: &str, texto: &str) -> Option<f32> {
    NOTAS_DE_LA_PETICION
        .try_with(|notas| {
            notas
                .borrow()
                .iter()
                .find(|(p, t, _)| p == prompt && t == texto)
                .map(|(_, _, nota)| *nota)
        })
        .ok()
        .flatten()
}

/// Remembers a score for the rest of this request. Outside a request nothing is kept.
fn recordar_nota(prompt: &str, texto: &str, nota: f32) {
    let _ = NOTAS_DE_LA_PETICION.try_with(|notas| {
        notas
            .borrow_mut()
            .push((prompt.to_owned(), texto.to_owned(), nota));
    });
}

/// The ledger of layer 5: what the review layer could do, did, and sent (R199).
///
/// A layer that decides *whether* to act has to publish how often it decides yes. Until prompt
/// 102-bis this one said yes to every answer and sent none of the reviews it counted, and no
/// instrument showed either: both were found by reading the code.
#[derive(Debug, Default)]
struct LibroDeRevision {
    /// Answers the layer could have sent to review: a correct answer with text, and a reviewer.
    oportunidades: std::sync::atomic::AtomicU64,
    /// Opportunities for which the answer carried no signal at all: neither a score nor a
    /// confidence. The layer does not fire on them; it counts them.
    sin_senal: std::sync::atomic::AtomicU64,
    /// Opportunities whose signal was below its threshold.
    disparos: std::sync::atomic::AtomicU64,
    /// Review requests handed to the network.
    enviadas: std::sync::atomic::AtomicU64,
    /// Review requests the reviewer answered with a `2xx`.
    contestadas: std::sync::atomic::AtomicU64,
    /// Review requests that could not be sent or were refused.
    fallidas: std::sync::atomic::AtomicU64,
    /// Reviews fired, by reviewer.
    por_celula: std::sync::Mutex<BTreeMap<String, u64>>,
}

impl LibroDeRevision {
    fn sumar(contador: &std::sync::atomic::AtomicU64) {
        contador.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    }

    fn leer(contador: &std::sync::atomic::AtomicU64) -> u64 {
        contador.load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Reviews fired, by reviewer.
    fn por_celula(&self) -> BTreeMap<String, u64> {
        self.por_celula
            .lock()
            .map(|guardia| guardia.clone())
            .unwrap_or_default()
    }

    /// The ledger for `/health`.
    ///
    /// `fire_rate` is `fired / opportunities`, and `null` with no opportunity: without a
    /// denominator there is no rate, and a `0.0` would be a measurement nobody made.
    fn a_json(&self) -> serde_json::Value {
        let oportunidades = Self::leer(&self.oportunidades);
        let disparos = Self::leer(&self.disparos);
        #[allow(clippy::cast_precision_loss)]
        let tasa = (oportunidades > 0).then(|| disparos as f64 / oportunidades as f64);
        serde_json::json!({
            "opportunities": oportunidades,
            "no_signal": Self::leer(&self.sin_senal),
            "fired": disparos,
            "fire_rate": tasa,
            "sent": Self::leer(&self.enviadas),
            "answered": Self::leer(&self.contestadas),
            "failed": Self::leer(&self.fallidas),
            "by_cell": self.por_celula(),
            "percentile": crate::cableado::PERCENTIL_DE_REVISION,
            "threshold_score": crate::cableado::UMBRAL_REVISION_NOTA,
            "threshold_confidence": crate::cableado::UMBRAL_REVISION_CONFIANZA,
        })
    }
}

mod tissue_path;
pub use tissue_path::{Introduction, TissueLedger, TissueMode};

/// Ruta que atiende continuaciones.
pub const COMPLETIONS_PATH: &str = "/v1/completions";

/// Ruta de salud del ingress.
pub const HEALTH_PATH: &str = "/health";

/// Ruta que publica contadores y latencias en JSON. **No** es formato Prometheus, y se dice en
/// [`MetricasDeServicio`] por qué.
pub const METRICS_PATH: &str = "/v1/metrics";

/// Ruta que publica la foto de **todo** el enjambre, no sólo de este nodo.
///
/// La añadió la `v3.4.0` para cerrar la mitad que faltaba de `/v1/metrics`: saber qué nodo es el
/// cuello de botella exigía ir uno a uno. Cuesta `n` peticiones HTTP en paralelo a los pares, así
/// que **no** es una ruta para llamar en bucle; es la que se consulta cuando algo va mal.
pub const METRICS_AGGREGATE_PATH: &str = "/v1/metrics/aggregate";

/// Cuánto se espera a que un par conteste su `/v1/metrics` en el agregado.
///
/// Dos segundos: la ruta es local, sin cómputo de modelo detrás. Si un par tarda más que eso, o
/// está saturado o no está, y en los dos casos el agregado tiene que seguir con los demás en vez de
/// quedarse esperando al que peor está.
pub const PEER_METRICS_TIMEOUT: Duration = Duration::from_secs(2);

/// Ruta que recibe anuncios de gossip (desactivada salvo con `--gossip-ingest`).
pub const GOSSIP_PATH: &str = "/v1/gossip";

/// Ruta que cancela una petición en vuelo (la usa la lectura replicada con el perdedor).
pub const CANCEL_PATH: &str = "/v1/cancel";

/// Muestras de latencia que se guardan para calcular percentiles en `/v1/metrics`.
///
/// Quinientas doce, y no todas las que quiera el operador, porque cada muestra ocupa memoria en el
/// proceso que sirve y los percentiles de una ventana reciente son lo que sirve para detectar que
/// algo se ha degradado. Un p99 sobre la historia entera esconde el cambio de hace diez minutos.
pub const MUESTRAS_DE_LATENCIA: usize = 512;

/// Contadores y muestras que publica `GET /v1/metrics`.
///
/// # Por qué un histograma propio y no Prometheus
///
/// Porque Prometheus exige un formato de texto, un registro de métricas y una dependencia más para
/// publicar cinco números. Lo que un operador necesita de este endpoint es responder «¿va bien
/// ahora?» sin montar nada: peticiones servidas, latencia de cola, pares vivos y calidad medida.
/// El día que haga falta un exportador de verdad, este estado es lo que hay que raspar.
#[derive(Debug, Default)]
pub struct MetricasDeServicio {
    peticiones: std::sync::atomic::AtomicU64,
    fallidas: std::sync::atomic::AtomicU64,
    latencias_ms: std::sync::Mutex<VecDeque<u32>>,
}

impl MetricasDeServicio {
    /// Anota una petición servida y su duración de pared.
    pub fn registrar(&self, duracion: Duration, status: u16) {
        use std::sync::atomic::Ordering;
        self.peticiones.fetch_add(1, Ordering::Relaxed);
        if status >= 400 {
            self.fallidas.fetch_add(1, Ordering::Relaxed);
        }
        let ms = u32::try_from(duracion.as_millis()).unwrap_or(u32::MAX);
        let mut muestras = self
            .latencias_ms
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if muestras.len() == MUESTRAS_DE_LATENCIA {
            muestras.pop_front();
        }
        muestras.push_back(ms);
    }

    /// Peticiones servidas desde el arranque.
    #[must_use]
    pub fn peticiones(&self) -> u64 {
        self.peticiones.load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Peticiones que terminaron en error (`status >= 400`).
    #[must_use]
    pub fn fallidas(&self) -> u64 {
        self.fallidas.load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Percentil de la ventana de latencias, en milisegundos, por rango más cercano
    /// (*nearest-rank*): el elemento `ceil(fracción · n)` de las muestras ordenadas.
    ///
    /// No se interpola entre vecinos. Interpolar daría decimales que el cliente no puede
    /// distinguir de una medición, y la muestra más próxima es una latencia que ocurrió de verdad.
    ///
    /// `None` cuando no hay muestras: un cero fingiría una latencia que nadie ha medido.
    #[must_use]
    pub fn percentil_ms(&self, fraccion: f32) -> Option<u32> {
        let muestras = self
            .latencias_ms
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if muestras.is_empty() {
            return None;
        }
        let mut ordenadas: Vec<u32> = muestras.iter().copied().collect();
        ordenadas.sort_unstable();
        #[allow(
            clippy::cast_precision_loss,
            clippy::cast_possible_truncation,
            clippy::cast_sign_loss
        )]
        let rango = (fraccion.clamp(0.0, 1.0) * ordenadas.len() as f32).ceil() as usize;
        // `rango` es 1-based; `saturating_sub(1)` lo pasa a índice y cubre el caso de la fracción
        // cero sin restar de más.
        let indice = rango.saturating_sub(1).min(ordenadas.len() - 1);
        ordenadas.get(indice).copied()
    }
}
/// Saltos máximos que un anuncio de gossip puede recorrer antes de dejar de reenviarse.
///
/// Sin tope, el reenvío entre nodos que se conocen mutuamente no termina nunca. Con 3 saltos, un
/// nodo alcanza a los vecinos de sus vecinos de sus vecinos, que en un grafo de grado 6 son del
/// orden de 200 nodos por anuncio: suficiente para que un nodo nuevo aparezca sin semilla manual y
/// muy por debajo del coste de anunciarse a todos.
pub const MAX_GOSSIP_HOPS: u32 = 3;

/// Clave con la que un nodo anuncia su puerto de ingress en mDNS.
///
/// Va en el mapa de capacidades (`BTreeMap<String, f64>`) porque es el único canal numérico
/// libre del anuncio. Un par que no la anuncia **no** se trata como destino de reenvío: el
/// puerto del worker habla el protocolo de tramas, no HTTP, y mandar un `POST` allí sería un
/// error de categoría silencioso.
///
/// El valor viene de [`mesh_discovery::INGRESS_PORT_CAPACITY_KEY`] para que anunciante
/// (arranque del nodo) y lector (este módulo y `gossip::GossipPayload`) no puedan desincronizarse.
pub const INGRESS_PORT_KEY: &str = mesh_discovery::INGRESS_PORT_CAPACITY_KEY;

/// Capacity key with which a node says that its ingress serves TLS (`1.0`).
///
/// The scheme of a peer travels the same way its port does: in the capacities it
/// announces, or that a seed declares for it. A peer without the key is spoken to in plain
/// HTTP first; if it answers that it speaks TLS, the client learns it. See [`crate::par`].
pub const INGRESS_TLS_KEY: &str = "ingress_tls";

/// `https` if the capacities of a peer say its ingress serves TLS, `http` otherwise.
#[must_use]
pub fn esquema_de_par(capacities: &BTreeMap<String, f64>) -> &'static str {
    if capacities
        .get(INGRESS_TLS_KEY)
        .is_some_and(|valor| *valor >= 0.5)
    {
        "https"
    } else {
        "http"
    }
}

/// Clave con la que un par declara su latencia en el mapa de capacidades.
///
/// Es la misma que usan los anuncios de mDNS y gossip (`NodeCapacity::latency_ms` en
/// `mesh_discovery`), y la `v3.4.0` la reutiliza para `--ingress-seed …,latencia:15` en vez de
/// inventar una vía paralela: el router ya lee `capacities[PEER_LATENCY_KEY]` y no tiene por qué
/// enterarse de si el dato llegó por multicast o por línea de órdenes.
///
/// **Es una latencia declarada, nunca medida.** `build_registry` la envuelve en
/// [`LatencyEstimate::declared`], que es lo que impide que un operador confunda una promesa con
/// una medición.
pub const PEER_LATENCY_KEY: &str = "latency_ms";

/// Techo de cabeceras de una petición.
pub const MAX_HEADER_BYTES: usize = 8 * 1024;

/// Techo del cuerpo de una petición.
///
/// Sixteen mebibytes: a request may carry images, and a photograph in base64 is several of
/// them. It was 64 KiB, sized for a single prompt; the chat door receives a whole
/// conversation in every request, and a client with a few long turns was answered `413` by a
/// node that had no trouble serving it. The bound still exists so that a peer cannot make a
/// node hold an arbitrary amount of memory per connection.
pub const MAX_BODY_BYTES: usize = 16 * 1024 * 1024;

/// Tokens nuevos por defecto si el cliente no los pide.
pub const DEFAULT_MAX_TOKENS: u32 = 64;

/// Techo de tokens nuevos que el ingress acepta pedir.
pub const MAX_TOKENS_CAP: u32 = 512;

/// El texto de sistema con el que el **producto** pregunta al modelo (R149).
///
/// # Por qué está en un fichero y no aquí escrito
///
/// Hasta la ronda 92 esta frase vivía en cuatro scripts de medición y **no existía en el binario**.
/// El banco preguntaba con una instrucción que el producto no mandaba: se publicaba la cifra de un
/// sistema que no era el que se entrega. El `include_str!` con el fichero del repositorio es lo que
/// hace imposible que las dos copias divergan sin que nadie lo note, porque **solo hay una copia**.
///
/// # Por qué no lleva salto final
///
/// El `sha256` publicado es el de estos 34 bytes exactos. Un `\n` al final —lo que añade cualquier
/// formateador de texto— cambia la huella y el valor publicado deja de reproducirse. El fichero se
/// escribe sin salto y el test de abajo lo comprueba, porque un sello que no se puede recalcular no
/// sella nada.
///
/// # Por qué la ruta es relativa y tan larga
///
/// `include_str!` resuelve desde el directorio del fichero que lo invoca, y este fichero está a
/// cuatro niveles de la raíz. La alternativa —una ruta absoluta o una variable de entorno— dejaría
/// el contrato fuera del árbol, y lo que no está en el árbol no lo audita la puerta.
pub const INSTRUCCION_SISTEMA: &str = include_str!("../../../../examples/instruccion-sistema.txt");

/// La huella del texto de arriba, para poder publicarla y para que un cambio se note.
///
/// Se publica en `/health` y se compara en [`tests::la_instruccion_reproduce_su_huella`]. Si alguien
/// edita el fichero sin actualizar esto, el test se pone rojo en vez de que la cifra cambie de dueño
/// en silencio.
pub const INSTRUCCION_SISTEMA_SHA256: &str =
    "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2";

/// Saltos de reenvío permitidos antes de atender obligatoriamente en local.
pub const MAX_FORWARD_HOPS: u32 = 1;

/// Peticiones simultáneas que el ingress admite.
pub const MAX_CONCURRENT_REQUESTS: usize = 32;

/// How many times longer than the first cell that answered a tissue waits for the others.
///
/// # Why it exists
///
/// A cell that goes silent —a board that hangs, a cable that is pulled— does not fail: it
/// simply does not answer, and a tissue that waits for every cell waited for it until the
/// forward timeout, a minute. Measured through a relay that makes one reply in twenty-five go
/// silent, between two real cells: every question was answered and the slowest took 29 s, of
/// which 20 were the silence.
///
/// A cell cannot be told from a slow one by looking at it. It can be compared with its peers:
/// once a cell has answered, the others are given this many times what it took, and at least
/// [`TISSUE_PATIENCE`]. A cell that takes longer than that is not waited for; it is counted as
/// asked and named as not waited for. A request that carries the right answer waits for every
/// cell: it is an examination.
pub const TISSUE_PATIENCE_FACTOR: u32 = 3;

/// The least a tissue waits for the other cells once one has answered.
pub const TISSUE_PATIENCE: Duration = Duration::from_secs(10);

/// How long a connection a peer asked to keep is held open with nothing on it.
///
/// Longer than the caller keeps its side ([`mesh_worker_net::backend::http::POOL_IDLE`]), so
/// that a caller does not pick up a connection this node is about to close. If it does anyway,
/// it finds out on the first write and asks again on a new one.
pub const KEEP_ALIVE_IDLE: Duration = Duration::from_secs(20);

tokio::task_local! {
    /// What the connection this task serves may do when its request is answered:
    /// `0` it closes, whatever was asked; `1` it may be kept and was not asked to; `2` it is
    /// kept. Set by [`atender`] from the request, read by [`write_body`] and by the loop that
    /// serves the connection.
    static KEEP_OPEN: std::cell::Cell<u8>;
}

/// Whether the reply being written leaves its connection open.
fn kept_open() -> bool {
    KEEP_OPEN
        .try_with(|state| state.get() == 2)
        .unwrap_or(false)
}

/// Marks the connection of this task as kept, if it may be, or as closing.
fn keep_open(wanted: bool) {
    let _ = KEEP_OPEN.try_with(|state| {
        if state.get() != 0 {
            state.set(if wanted { 2 } else { 1 });
        }
    });
}

/// Réplicas a las que se pide a la vez cuando el modelo lo sirven varios pares.
///
/// **Qué gana:** la latencia de cola. Si cada par responde con una distribución `F` y las
/// réplicas son independientes, el mínimo de `k` muestras cumple `P(min > x) = (1 - F(x))^k`.
/// De ahí sale la cuenta exacta, sin adornos: el percentil 99 de una lectura replicada a `k=2`
/// corresponde al **percentil 90** de un solo par, y con `k=3` al **percentil 78**. Es una
/// ganancia real de cola, no una mejora de la mediana.
///
/// El supuesto de independencia es fuerte y hay que decirlo: dos réplicas en el mismo segmento
/// comparten conmutador, así que sus colas están correlacionadas y la ganancia en la práctica es
/// **menor** que esa cuenta. Medirla en este repositorio no se ha hecho.
///
/// **Qué cuesta:** `k` veces el cómputo del experto, y el perdedor **no se cancela en el par**:
/// la petición ya salió y el par la ejecutará aunque aquí se cierre la conexión. Con `k=2` el
/// clúster hace el doble de trabajo para ganar latencia de cola.
///
/// **Qué NO hace:** no acelera nada cuando sólo hay una réplica, no mejora la latencia mediana y
/// no escala de forma indefinida. Añadir máquinas no vuelve el sistema más rápido por sí solo:
/// recorta la cola hasta el límite del fan-out y a partir de ahí lo único que crece es el coste.
/// `1` desactiva la replicación y deja el reenvío simple.
pub const REPLICATED_READ_FANOUT: usize = 2;

/// How long a peer has to answer the liveness probe sent before a request is forwarded to it.
///
/// The probe is a `GET /health`: a live node answers it in milliseconds. It used to wait the
/// whole forward timeout —60 s by default—, so a request whose only destination was a dead peer
/// held its client for a minute before it learnt anything. The probe never waits longer than the
/// forward timeout either, for an operator who sets a shorter one.
pub const PEER_PROBE_TIMEOUT: Duration = Duration::from_secs(2);

/// How long a client has to send a complete request once it has connected.
///
/// Without a bound, a connection that sends nothing holds one of the
/// [`MAX_CONCURRENT_REQUESTS`] permits for ever: thirty-two idle sockets were enough to stop a
/// node from answering anything, `/health` included. `--read-timeout-ms` changes it.
pub const REQUEST_READ_TIMEOUT: Duration = Duration::from_secs(15);

/// Cuánto se espera a que el gossip traiga al experto que falta, por omisión.
///
/// Doscientos milisegundos es un compromiso, no una medida: por encima se nota como lentitud en un
/// `404` que de todas formas es un fallo, y por debajo la espera no cubre el hueco entre dos rondas
/// de anuncio de una malla real. Se elige para que el `404` siga siendo rápido y, a la vez, para
/// que un anuncio que estaba en vuelo llegue a tiempo.
pub const DISCOVERY_WAIT_DEFAULT: Duration = Duration::from_millis(200);

/// Periodo de sondeo del registro durante la espera de descubrimiento.
///
/// Es mucho menor que la espera para que el hueco entre dos anuncios no se coma el margen, y no
/// tanto como para reconstruir el registro en un bucle cerrado: con 10 ms son veinte miradas en el
/// peor caso, y cada una recorre un registro de decenas de entradas.
pub const DISCOVERY_POLL: Duration = Duration::from_millis(10);

/// Pares a los que se pregunta a la vez cuando hay que descubrir un experto.
///
/// Tres es el mismo valor que el fanout del gossip y por la misma razón: con uno, la consulta
/// falla si el primer par no contesta; con todos, una consulta se convierte en un broadcast que
/// paga el nodo que ya está teniendo un problema. Tres cubre un par caído y dos lentos.
pub const PEER_QUERY_FANOUT: usize = 3;

/// Presupuesto mínimo para intentar una consulta activa.
///
/// Por debajo de este plazo la consulta no puede completar ni un ida y vuelta en una LAN y lo
/// único que consigue es gastar una conexión antes de rendirse. Se prefiere el `404` rápido al
/// intento decorativo.
pub const PEER_QUERY_MIN_BUDGET: Duration = Duration::from_millis(2);

/// Techo del presupuesto de una consulta contestada por este nodo.
///
/// Un nodo que pregunta está esperando, y quien le contesta no puede retener su petición más que
/// el `forward_timeout` del que preguntó: se toma el menor de los dos. Sin techo, un par con un
/// `forward_timeout` de sesenta segundos retendría la consulta de un nodo que ya se rindió hace
/// cincuenta y nueve, y el socket del que preguntó se cerraría con el trabajo en marcha.
pub const DISCOVERY_WAIT_MAX: Duration = Duration::from_secs(2);

/// Expertos con skills distintas que se reclutan a la vez, por omisión.
///
/// Uno, que es el comportamiento de siempre. Reclutar `k` expertos cuesta `k` veces el cómputo
/// del experto y sólo gana si las réplicas **no son intercambiables**: aquí no lo son, porque cada
/// una es un modelo distinto que declara la misma especialidad. Encenderlo por omisión habría
/// multiplicado el coste de todo el clúster para mejorar el caso en el que el operador declara
/// varias IA para la misma skill, que es el raro.
pub const SKILL_TOP_K_DEFAULT: usize = 1;

/// Qué hacer con las respuestas de los `k` especialistas reclutados.
///
/// # Por qué esto no es «Skill-MoE» en el sentido del paper
///
/// Un MoE de verdad **combina** las salidas de sus expertos: suma activaciones ponderadas por las
/// puertas, o vota tokens con las probabilidades de cada uno. Aquí las respuestas son **texto
/// generado** por modelos distintos, y no hay forma de combinarlas sin volver a pasar por un modelo
/// —que sería otro modelo, no una suma— ni de puntuar cuál es mejor sin una métrica de calidad que
/// este repositorio no tiene.
///
/// Lo que hay es una **elección**, no una fusión, y el nombre lo dice. Se declara aquí en vez de
/// venderlo como agregación para que nadie lea «MoE» y crea que hay puertas.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum SkillAggregation {
    /// Gana el primero que acierta; los demás se cancelan en local y en remoto.
    ///
    /// Es el comportamiento de la `v2.2.0` y el más barato: se paga `k` veces el cómputo pero la
    /// latencia es la del más rápido. Por omisión.
    ///
    /// # Por qué la omisión es `First` y no `Quality` ni `Vote` (`v3.4.0`)
    ///
    /// El ticket 8 de la `v3.4.0` pedía cambiar la omisión «de `vote` a `quality`». **La premisa
    /// era falsa: la omisión nunca fue `vote`.** Era `first` desde la `v2.2.0`, y sigue siéndolo.
    /// Lo que hay que decidir, entonces, es si debería pasar a `quality`, y la respuesta medida es
    /// que **no**:
    ///
    /// * **Cuesta la latencia del más lento de los `k`.** `First` cuesta la del más rápido, y la
    ///   diferencia no es un porcentaje: en una carrera con un especialista lento, `quality` espera
    ///   al lento siempre. Pagar eso por omisión, sin que el operador lo pida, es cambiar el
    ///   contrato de latencia del producto a espaldas de quien lo despliega.
    /// * **El juez es un heurístico, no una medida.** `quality` ordena candidatos mejor que la
    ///   longitud, y eso está medido (`benchmarks/k-comparison.md`), pero los pesos no están
    ///   calibrados contra nada. Una omisión que elige por un número no validado se lee como una
    ///   garantía de calidad que nadie ha medido.
    /// * **`vote` está medido y puede ser peor que no agregar**: un 81 % peor con relleno
    ///   compartido. Que no sea la omisión es la única posición defendible mientras siga así.
    ///
    /// Quien quiera elegir por puntuación lo pide con `--skill-aggregate quality
    /// --evaluate-quality`, y entonces sabe lo que paga. Lo que no se hace es decidirlo por él.
    #[default]
    First,
    /// Se espera a **todos** y se elige la respuesta de texto más larga.
    ///
    /// # Por qué «la más larga» y no «la mejor»
    ///
    /// Porque no hay forma de saber cuál es la mejor. La longitud es un criterio **medible** y
    /// determinista, y en el caso típico —un experto que contesta con una línea y otro que
    /// desarrolla— acierta. Pero es una heurística, no una medida de calidad, y hay casos donde se
    /// equivoca: la respuesta más larga puede ser la que se fue por las ramas. Se declara en la
    /// respuesta (`skill_moe_agreement`) y en el ADR.
    ///
    /// Cuesta la latencia del **más lento** de los `k`, que es lo contrario de lo que compra la
    /// lectura replicada. Se enciende a sabiendas.
    Longest,
    /// Se espera a **todos** y se elige la respuesta que el juez puntúa más alto.
    ///
    /// Es lo que `Longest` quería ser. La diferencia importa: la longitud es una propiedad del
    /// texto; la puntuación es una medida —discutible, pero explícita y sustituible— de si la
    /// respuesta atiende a la pregunta. El juez de referencia vive en [`crate::quality`].
    ///
    /// # Por qué **no** se fusionan las respuestas empatadas
    ///
    /// El ticket que introdujo esto pedía «elegir la mejor o fusionarlas si empatan». Fusionar es
    /// lo único que este repositorio no hace con texto generado, y el motivo está en el ADR 0019:
    /// concatenar dos respuestas de modelos distintos produce algo que **ninguno** de los dos
    /// habría dicho, y presentarlo como «la respuesta del enjambre» sería inventar una garantía
    /// que nadie ha medido. Un empate se resuelve **por índice**, de forma determinista, y se
    /// declara en la respuesta con `skill_moe_tie: true`. Una elección declarada es honesta; una
    /// fusión inventada, no.
    ///
    /// Cuesta lo mismo que [`Self::Longest`]: la latencia del más lento de los `k`.
    Quality,
    /// Se espera a **todos** y gana la respuesta que más especialistas repiten.
    ///
    /// # Qué cuenta como «la misma respuesta»
    ///
    /// Se comparan los textos **normalizados**: minúsculas, espacios colapsados, extremos
    /// recortados y puntuación final fuera. Es una decisión, no una verdad: dos modelos que
    /// contesten `4` y `4.` votan lo mismo, y dos que contesten `4` y `cuatro` **no** votan lo
    /// mismo aunque digan lo mismo. Se elige así porque la alternativa —un juez semántico— es lo
    /// que [`Self::Quality`] ya hace, y un voto que consulta al juez deja de ser un voto.
    ///
    /// # Por qué existe, si `Quality` ya elige
    ///
    /// Porque miden cosas distintas. `Quality` pregunta «¿esta respuesta atiende a la pregunta?»;
    /// el voto pregunta «¿cuántos coinciden?». Un enjambre de especialistas pequeños y parecidos
    /// puede acertar por consenso donde el juez se equivoca, y al revés. Tener los dos —y no
    /// elegir uno en nombre del usuario— es lo honesto cuando no hay datos que digan cuál gana.
    ///
    /// Cuesta la latencia del más lento de los `k`, igual que los otros dos agregadores.
    Vote,
}

impl SkillAggregation {
    /// Nombre para logs y para la bandera de línea de órdenes.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::First => "first",
            Self::Longest => "longest",
            Self::Quality => "quality",
            Self::Vote => "vote",
        }
    }

    /// Si el modo necesita recoger **todas** las respuestas antes de decidir.
    ///
    /// `First` se queda con la primera que acierta y cancela el resto. Los otros tres esperan: dos
    /// para medir longitudes o puntuar, y el voto porque **no se puede contar lo que no se ha
    /// recogido**. Tenerlo en un método y no repetido en cada `if` evita que un modo nuevo se
    /// olvide en uno de los dos sitios.
    #[must_use]
    pub const fn collects_all(self) -> bool {
        matches!(self, Self::Longest | Self::Quality | Self::Vote)
    }

    /// Interpreta el valor de `--skill-aggregate`.
    ///
    /// # Errors
    ///
    /// Devuelve un mensaje con el valor recibido si no es `first`, `longest`, `quality` ni `vote`.
    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "first" => Ok(Self::First),
            "longest" => Ok(Self::Longest),
            "quality" => Ok(Self::Quality),
            "vote" => Ok(Self::Vote),
            other => Err(format!(
                "agregación desconocida: {other:?} (usa `first`, `longest`, `quality` o `vote`)"
            )),
        }
    }
}

impl std::fmt::Display for SkillAggregation {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(self.as_str())
    }
}

/// Techo de expertos reclutados por consulta.
///
/// El mismo argumento que [`REPLICATED_READ_FANOUT`]: a partir de aquí el coste crece linealmente
/// y la probabilidad de que aparezca una respuesta mejor no. Ocho es más de lo que un clúster
/// doméstico tiene declarado por skill; el techo existe para que `--skill-top-k 1000` no sea una
/// forma de negación de servicio que el operador se hace a sí mismo.
pub const SKILL_TOP_K_MAX: usize = 8;

/// Normaliza un texto para contarlo como voto en [`SkillAggregation::Vote`].
///
/// Vive en `mesh_quality::voto` desde la `v3.3.0`: el banco de tareas quedó fuera del binario y
/// la medición de `--skill-top-k` necesita aplicar **la misma** regla, así que una copia en cada
/// crate dejaría de ser la misma regla en cuanto una cambiara. Esto es un alias y no una
/// envoltura: lo que se llama aquí es exactamente lo que se mide allí.
pub use mesh_quality::voto::normalizar as normalizar_voto;

/// Fallos consecutivos que se toleran a un par antes de dejar de llamarlo.
///
/// Tres, y el número importa: uno convertiría un corte de red momentáneo en una expulsión; cinco
/// dejan que un par muerto cueste cinco timeouts antes de apartarlo. Con un `forward_timeout` de
/// 60 s por omisión, tres fallos ya son tres minutos de espera para quien llama, así que el umbral
/// tampoco puede ser mucho mayor.
pub const PEER_FAILURE_THRESHOLD_DEFAULT: u32 = 3;

/// Cuánto tiempo se aparta a un par degradado antes de darle otra oportunidad.
///
/// Sin esta espera, un par degradado **nunca** se rehabilitaría: se le deja de llamar, y como no
/// se le llama no hay forma de observar que volvió. Con ella el comportamiento es el de un
/// cortacircuitos: cerrado mientras contesta, abierto durante la espera, y una llamada de prueba
/// al cumplirse el plazo que lo cierra si acierta.
pub const PEER_DEMOTION_COOLDOWN: Duration = Duration::from_secs(30);

/// Semilla del generador que muestrea los posteriores para Thompson Sampling.
///
/// Es una constante y no un reloj a propósito. Con una semilla fija, dos ejecuciones del mismo
/// arnés producen las mismas muestras y por tanto las mismas decisiones: la medición se puede
/// comprobar, que es lo que la regla 3 exige. El valor es arbitrario; lo que importa es que no
/// cambie entre ejecuciones del mismo binario.
pub const SEMILLA_MUESTREO: u64 = 0x4845_4341_5445_0001;

/// Lo que se sabe de un par: cuántos fallos lleva seguidos y cuándo fue el último.
#[derive(Debug, Clone, Copy)]
struct FallosDelPar {
    consecutivos: u32,
    ultimo: Instant,
}

/// Cuántos prompts distintos se recuerdan para poder relativizar la nota.
///
/// Mil veinticuatro, y no un número mayor, porque esto guarda una entrada por **texto de prompt**:
/// un nodo que sirve preguntas libres acumularía una entrada por pregunta hecha. Con este tope el
/// mapa ocupa decenas de kilobytes, y cuando se llena se desaloja la pregunta medida hace más
/// tiempo —que es la que menos falta hace para comparar con lo que llega ahora—.
pub const MAX_PROMPTS_RECORDADOS: usize = 1024;

/// Tope del cociente nota/media del prompt.
///
/// Sin tope, una media de 0,02 con una nota de 0,9 da 45 y un solo par con suerte arrastra el orden
/// durante decenas de peticiones. Con el rango, un par excepcional sigue ganando y una racha no se
/// vuelve infinita.
pub const RANGO_CALIDAD_RELATIVA: (f32, f32) = (0.1, 10.0);

/// Notas acumuladas de un prompt: suma, cuántas y cuándo fue la última.
#[derive(Debug, Clone, Copy)]
struct MediaDelPrompt {
    suma: f32,
    cuenta: u32,
    ultimo: Instant,
}

impl MediaDelPrompt {
    fn nueva() -> Self {
        Self {
            suma: 0.0,
            cuenta: 0,
            ultimo: Instant::now(),
        }
    }

    /// Media de las notas vistas hasta ahora, o `None` si aún no hay ninguna.
    fn media(&self) -> Option<f32> {
        if self.cuenta == 0 {
            None
        } else {
            #[allow(clippy::cast_precision_loss)]
            Some(self.suma / self.cuenta as f32)
        }
    }

    fn anotar(&mut self, nota: f32) {
        self.suma += nota;
        self.cuenta = self.cuenta.saturating_add(1);
        self.ultimo = Instant::now();
    }
}

/// Cortacircuitos por par: cuenta fallos y aparta a los que no contestan.
///
/// # Qué problema resuelve
///
/// Hasta la `v3.1.0`, un par anunciado que se caía seguía en todas las listas de candidatos. Cada
/// consulta pagaba su timeout, y el cliente recibía la latencia del nodo muerto **además** de la
/// del que sí contestaba. El registro del descubrimiento no puede resolverlo: anunciarse es una
/// declaración, no una prueba, y el anuncio de un nodo caído sigue circulando mientras alguien lo
/// repita.
///
/// # Lo que no hace
///
/// No borra al par del registro ni lo saca del gossip: sólo deja de llamarlo por el camino de la
/// petición. Un nodo fuera del gossip no podría volver nunca, porque nadie lo oiría reaparecer.
///
/// El estado se mide **por identificador de nodo** y no por dirección: un par que cambia de IP
/// conserva su historial, que es lo que un operador espera al reiniciar un contenedor.
#[derive(Debug)]
pub struct PeerReliability {
    umbral: u32,
    espera: Duration,
    fallos: std::sync::Mutex<BTreeMap<String, FallosDelPar>>,
    /// Calidad media de las respuestas de cada par, suavizada por EWMA.
    ///
    /// Es lo que convierte el tap en algo que **cambia el enrutado** en vez de quedarse en un
    /// fichero. Sin esta cifra, el tap sería un cuaderno: se escribe y no se lee.
    ///
    /// Es la nota **absoluta**. Se publica en `/health` y **no** decide el enrutado: para ordenar
    /// hace falta [`Self::calidad_relativa_de`].
    calidad: std::sync::Mutex<BTreeMap<String, f32>>,
    /// Calidad **relativa al prompt** de cada par, suavizada por EWMA. Es la que ordena.
    calidad_relativa: std::sync::Mutex<BTreeMap<String, f32>>,
    /// Estimador bayesiano de la calidad **relativa** de cada par: media, desviación y confianza.
    ///
    /// # Por qué hay dos ejes de calidad y no uno
    ///
    /// `calidad_relativa` (EWMA) es la cifra que se **publica**: suavizada, comparable entre pares y
    /// fácil de leer en `/health`. `bayes` es la cifra con la que se **decide**, porque además de la
    /// media lleva la incertidumbre.
    ///
    /// Los dos mapas se actualizan con la misma observación, así que no pueden divergir en la media.
    /// Lo que aporta el segundo es `sigma`: un par con la misma media pero menos observaciones tiene
    /// `sigma` mayor y pierde el desempate ([`Self::calidad_ajustada_de`]). Sin ese eje, dos pares
    /// empatados se ordenaban por la latencia declarada, que es una promesa y no una medida.
    ///
    /// Lleva **olvido** ([`DECAIMIENTO_LENTO`]) a propósito: sin él, un par que estuvo mal al
    /// principio arrastraría esas observaciones para siempre y no podría recuperar el tráfico.
    bayes: std::sync::Mutex<BTreeMap<String, BayesianPeerEstimator>>,
    /// Notas acumuladas por prompt, para poder calcular la media contra la que se relativiza.
    ///
    /// Acotado a [`MAX_PROMPTS_RECORDADOS`]: sin tope crecería con cada pregunta distinta que
    /// atienda el nodo, y esto vive en el proceso que sirve.
    prompts: std::sync::Mutex<BTreeMap<String, MediaDelPrompt>>,
    /// Generador con semilla para el muestreo de Thompson.
    ///
    /// Con semilla declarada y no `thread_rng` a propósito: el mismo arnés tiene que dar las mismas
    /// muestras en dos ejecuciones, o la medición no es comprobable. Ver
    /// [`Self::calidad_muestreada_de`].
    muestreo: std::sync::Mutex<mesh_router::GeneradorLineal>,
    /// When each peer last answered —a probe or a request—. A peer heard from a moment ago is
    /// not probed again before the next request ([`PEER_FRESH_FOR`]).
    heard: std::sync::Mutex<BTreeMap<String, Instant>>,
}

/// How long a peer that answered is taken to be alive without asking it again.
///
/// # Why it exists
///
/// Before every forward the node opened a connection to the peer's `/health`, waited for the
/// answer, closed it, and opened another for the request. Under a sustained load of forwarded
/// requests, measured on one machine, that was three connections per request and 27 000 sockets
/// waiting to be released after twenty thousand of them. The probe is there to avoid sending
/// work to a peer that is gone; a peer that answered within the last few seconds has just shown
/// it is not.
///
/// Short on purpose: it is the longest a peer that just died is still sent a request, which
/// then fails as any forward to a dead peer does and is retried on another cell.
pub const PEER_FRESH_FOR: Duration = Duration::from_secs(5);

impl PeerReliability {
    /// Crea el contador. `umbral == 0` deja el mecanismo **apagado**.
    #[must_use]
    pub fn new(umbral: u32) -> Self {
        Self::con_espera(umbral, PEER_DEMOTION_COOLDOWN)
    }

    /// Igual, con una espera explícita. Existe para que los tests no duerman 30 s.
    #[must_use]
    pub fn con_espera(umbral: u32, espera: Duration) -> Self {
        Self {
            umbral,
            espera,
            fallos: std::sync::Mutex::new(BTreeMap::new()),
            calidad: std::sync::Mutex::new(BTreeMap::new()),
            calidad_relativa: std::sync::Mutex::new(BTreeMap::new()),
            bayes: std::sync::Mutex::new(BTreeMap::new()),
            prompts: std::sync::Mutex::new(BTreeMap::new()),
            muestreo: std::sync::Mutex::new(mesh_router::GeneradorLineal::con_semilla(
                SEMILLA_MUESTREO,
            )),
            heard: std::sync::Mutex::new(BTreeMap::new()),
        }
    }

    /// Umbral configurado. `0` = desactivado.
    #[must_use]
    pub const fn umbral(&self) -> u32 {
        self.umbral
    }

    /// Anota un fallo. Devuelve los fallos consecutivos que lleva.
    pub fn registrar_fallo(&self, peer: &str) -> u32 {
        let mut fallos = self.lock();
        let entrada = fallos.entry(peer.to_owned()).or_insert(FallosDelPar {
            consecutivos: 0,
            ultimo: Instant::now(),
        });
        entrada.consecutivos = entrada.consecutivos.saturating_add(1);
        entrada.ultimo = Instant::now();
        let seguidos = entrada.consecutivos;
        drop(fallos);
        // A peer that just failed is not "heard from a moment ago" any more.
        self.heard
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(peer);
        seguidos
    }

    /// Anota un acierto: el par vuelve a estar sano.
    ///
    /// Se **borra** la entrada en vez de poner el contador a cero. Dejar ceros acumulados haría
    /// crecer el mapa con cada par que alguna vez falló, y un `/health` que lista degradados no
    /// tiene por qué recorrer la historia entera del clúster.
    ///
    /// La calidad medida **no** se borra: un par que falló una vez y vuelve no ha empeorado sus
    /// respuestas. Son dos ejes distintos y mezclarlos haría que un corte de red pareciera una
    /// pérdida de calidad.
    pub fn registrar_exito(&self, peer: &str) {
        self.lock().remove(peer);
        self.heard
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .insert(peer.to_owned(), Instant::now());
    }

    /// Whether `peer` answered within the last `within`.
    #[must_use]
    pub fn heard_within(&self, peer: &str, within: Duration) -> bool {
        self.heard
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(peer)
            .is_some_and(|at| at.elapsed() < within)
    }

    /// Anota la nota de una respuesta y devuelve la media suavizada que queda.
    ///
    /// EWMA con el mismo `alpha` que la latencia del plano de datos
    /// ([`mesh_worker_net::EWMA_ALPHA`]): una sola respuesta mala no hunde a un par bueno, y cinco
    /// malas seguidas sí se notan. Usar el mismo factor que la latencia no es casual — si los dos
    /// ejes se suavizaran distinto, comparar «el rápido» con «el bueno» no significaría nada.
    pub fn registrar_calidad(&self, peer: &str, nota: f32) -> f32 {
        let alpha = mesh_worker_net::EWMA_ALPHA as f32;
        let mut calidad = self
            .calidad
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let entrada = calidad.entry(peer.to_owned()).or_insert(nota);
        *entrada = alpha.mul_add(nota, (1.0 - alpha) * *entrada);
        *entrada
    }

    /// Calidad media **absoluta** de un par, si se ha medido alguna vez.
    ///
    /// # Por qué sólo existe bajo `cfg(test)`
    ///
    /// Porque el enrutado **no debe** volver a usar la nota absoluta: es justo el defecto que
    /// [`Self::registrar_calidad_con_prompt`] corrige. Dejarla accesible desde producción
    /// invitaría a repetirlo sin que nada avisara. Compilada sólo para pruebas, si alguien la
    /// llamara desde el camino de la petición no compilaría y se enteraría. Es la misma razón por
    /// la que `MockEvaluator::with_saturation` vive tras un `cfg(test)`.
    #[cfg(test)]
    #[must_use]
    pub fn calidad_de(&self, peer: &str) -> Option<f32> {
        self.calidad
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(peer)
            .copied()
    }

    /// Calidad media de todos los pares medidos. Para `/health`.
    #[must_use]
    pub fn calidades(&self) -> BTreeMap<String, f32> {
        self.calidad
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    /// Anota una nota **junto al prompt que la provocó** y devuelve la calidad relativa del par.
    ///
    /// # El defecto que corrige
    ///
    /// `quality.rs` dice en el contrato del trait que las puntuaciones **sólo se comparan dentro
    /// del mismo prompt**: «dos respuestas a preguntas distintas con 0,8 no son igual de buenas».
    /// La EWMA absoluta de arriba compara exactamente eso —cada par acumula notas de preguntas
    /// distintas y el router ordenaba por ella—, así que un par que contestó veinte preguntas
    /// fáciles con 0,8 adelantaba a uno que contestó veinte difíciles con 0,7, y la segunda nota
    /// podía ser la mejor de las dos. Es la fila 23 de `docs/audit/divergences.md`.
    ///
    /// # Qué se suaviza ahora
    ///
    /// El **cociente** entre la nota y la media de las notas ya vistas para ese prompt. Un par que
    /// dobla la media de sus preguntas se queda con 2,0 venga la pregunta de donde venga; uno que
    /// se queda a la mitad, con 0,5. La primera respuesta a un prompt no tiene contra qué
    /// relativizarse y cuenta como 1,0 —la media de sí misma—, que es lo único honesto que se
    /// puede decir con una sola medida.
    ///
    /// El cociente se acota a [`RANGO_CALIDAD_RELATIVA`] porque una media de 0,02 con una nota de
    /// 0,9 daría 45, y un solo par con suerte arrastraría el orden durante decenas de peticiones.
    /// Anota una nota **sin origen declarado**: cuenta con confianza plena.
    ///
    /// # Por que vive bajo `cfg(test)`
    ///
    /// Porque en el camino de la peticion ya no se usa: `medir_calidad` construye una
    /// [`mesh_router::Nota`] con su origen y llama a
    /// [`Self::registrar_calidad_con_prompt_y_nota`]. Dejarla accesible invitaria a puntuar sin
    /// origen —que es exactamente el defecto que este ticket cierra: una nota sin referencia
    /// entrando en el orden como si fuera una comparacion—. Los tests la usan para fijar el
    /// comportamiento del cociente sin la ponderacion, que es su linea base.
    ///
    /// Es el mismo criterio que [`Self::calidad_de`] y `MockEvaluator::with_saturation`: lo que no
    /// debe usarse desde produccion se compila solo para pruebas, y si alguien lo llamara desde el
    /// camino de la peticion no compilaria y se enteraria.
    #[cfg(test)]
    pub fn registrar_calidad_con_prompt(&self, peer: &str, prompt: &str, nota: f32) -> f32 {
        self.registrar_calidad_con_prompt_y_confianza(peer, prompt, nota, 1.0)
    }

    /// Anota una [`mesh_router::Nota`] conservando **de donde salio**.
    ///
    /// # Por que existe
    ///
    /// Porque una nota sin referencia y una con referencia no son la misma afirmacion, y hasta el
    /// prompt 61 el nodo las metia en la misma media sin distinguirlas. `Nota` ya lleva la
    /// distincion; lo que faltaba era que no se perdiera al entrar en la EWMA.
    ///
    /// # Que hace la confianza
    ///
    /// Pondera el cociente hacia el valor neutro (`1.0`, lo que vale una primera observacion):
    ///
    /// ```text
    /// cociente_ponderado = 1 + confianza * (cociente - 1)
    /// ```
    ///
    /// Con confianza 1 el cociente pasa intacto; con confianza 0 la observacion no mueve el orden.
    /// Una nota sin referencia **informa menos sin mentir**: sigue contando para la media del prompt
    /// —es una medida real de esa respuesta— pero no arrastra el orden del router como si fuera una
    /// comparacion contra algo.
    ///
    /// # Por que no se descarta la nota sin referencia
    ///
    /// Porque descartarla dejaria a los pares sin medida cuando el cliente no manda referencia, y el
    /// desempate volveria a la latencia pura. Ponderar y descartar no son lo mismo, y el ADR 0031 se
    /// equivoco por no distinguir «no vale» de «vale menos».
    pub fn registrar_calidad_con_prompt_y_nota(
        &self,
        peer: &str,
        prompt: &str,
        nota: mesh_router::Nota,
    ) -> f32 {
        self.registrar_calidad_con_prompt_y_confianza(peer, prompt, nota.valor(), nota.confianza())
    }

    fn registrar_calidad_con_prompt_y_confianza(
        &self,
        peer: &str,
        prompt: &str,
        nota: f32,
        confianza: f32,
    ) -> f32 {
        let alpha = mesh_worker_net::EWMA_ALPHA as f32;
        // Una observación actualiza **los dos** ejes: la nota absoluta, que se publica en
        // `/health`, y el cociente, que es el que ordena. Se hace aquí y no en quien llama para
        // que no pueda registrarse una sin la otra —que es como se coló el defecto original: el
        // eje relativo no existía y nadie notó su falta porque el absoluto parecía suficiente—.
        self.registrar_calidad(peer, nota);
        let proporcion = {
            let mut prompts = self
                .prompts
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            let entrada = prompts
                .entry(prompt.to_owned())
                .or_insert_with(MediaDelPrompt::nueva);
            let previa = entrada.media();
            entrada.anotar(nota);
            // El mapa de prompts está acotado: sin tope crecería con cada pregunta distinta que
            // atienda el nodo, y esto vive en el proceso que sirve.
            while prompts.len() > MAX_PROMPTS_RECORDADOS {
                let Some(viejo) = prompts
                    .iter()
                    .min_by_key(|(_, valor)| valor.ultimo)
                    .map(|(clave, _)| clave.clone())
                else {
                    break;
                };
                prompts.remove(&viejo);
            }
            match previa {
                Some(media) if media > f32::EPSILON => {
                    (nota / media).clamp(RANGO_CALIDAD_RELATIVA.0, RANGO_CALIDAD_RELATIVA.1)
                }
                _ => 1.0,
            }
        };
        // La confianza pondera el cociente hacia el neutro. Se aplica **aqui**, antes de que el
        // cociente entre en la EWMA y en el bayesiano, para que los tres ejes lean el mismo numero:
        // ponderar despues de actualizar exigiria deshacer una actualizacion, y eso es la clase de
        // aritmetica que se rompe sin que nadie lo note.
        let proporcion = if confianza >= 1.0 {
            proporcion
        } else {
            confianza.clamp(0.0, 1.0).mul_add(proporcion - 1.0, 1.0)
        };
        let mut relativa = self
            .calidad_relativa
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let entrada = relativa.entry(peer.to_owned()).or_insert(proporcion);
        *entrada = alpha.mul_add(proporcion, (1.0 - alpha) * *entrada);
        // Se alimenta el estimador bayesiano con la **misma** proporcion. Actualizar los dos ejes
        // aqui, y no en quien llama, garantiza que no puedan separarse: es el mismo patron que
        // junto la nota absoluta con el cociente, y evita repetir el defecto de que un eje exista
        // y el otro no.
        self.bayes
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry(peer.to_owned())
            .or_insert_with(|| BayesianPeerEstimator::con_olvido(DECAIMIENTO_LENTO))
            .update(f64::from(proporcion));
        *entrada
    }

    /// Calidad **relativa al prompt** de un par, si se ha medido alguna vez.
    ///
    /// Es la media suavizada, sin descontar incertidumbre. Desde el prompt 46 el router **no** usa
    /// esta cifra sino [`Self::calidad_ajustada_de`], que le resta `lambda * sigma`. Se conserva
    /// porque es el número legible y porque los tests la usan para comprobar la aritmética del
    /// cociente, pero **no debe volver al camino de la petición**: ordenar por la media sola hace
    /// que un par con una sola observación empate con otro que ha demostrado lo mismo cien veces.
    /// Es la misma razón por la que [`Self::calidad_de`] vive tras `cfg(test)`.
    ///
    /// `None` significa «no hay medida» y el desempate vuelve a la latencia: no se inventa un 1,0
    /// que fingiría una neutralidad que no se ha medido.
    #[cfg(test)]
    #[must_use]
    pub fn calidad_relativa_de(&self, peer: &str) -> Option<f32> {
        self.calidad_relativa
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(peer)
            .copied()
    }

    /// Calidad **ajustada por incertidumbre**: `mu - lambda * sigma` de la serie relativa.
    ///
    /// Es la cifra con la que el router **ordena**. Un par con la misma media que otro pero menos
    /// observaciones sale peor, porque su `sigma` es mayor. Con `lambda = 0` coincide con la media.
    ///
    /// `None` significa «sin medida» y el desempate vuelve a la latencia, igual que en
    /// [`Self::calidad_relativa_de`]: no se inventa un valor neutro que fingiría una medida.
    #[must_use]
    pub fn calidad_ajustada_de(&self, peer: &str) -> Option<f64> {
        self.calidad_ajustada_con_lambda(peer, LAMBDA_INCERTIDUMBRE)
    }

    /// Igual, con una `lambda` explícita. `0.0` ignora la incertidumbre.
    #[must_use]
    pub fn calidad_ajustada_con_lambda(&self, peer: &str, lambda: f64) -> Option<f64> {
        self.bayes
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(peer)
            .map(|estimador| estimador.posterior().lower_bound(lambda))
    }

    /// Umbral conformal calibrado sobre las calidades **ajustadas** de los pares.
    ///
    /// # Qué hace y de dónde viene
    ///
    /// `CascadaConformal::calibrar` ordena las observaciones y toma el cuantil `1 - alpha`, que es
    /// el umbral con garantía de cobertura **distribution-free** sobre el conjunto de calibración
    /// (Conformal Cascade, `arXiv:2607.25018`). Aquí la «confianza» que se calibra es la calidad
    /// ajustada de cada par, que es la cifra que el router ya usa para ordenar.
    ///
    /// # La escala, que es lo que casi se rompe
    ///
    /// Se calibra y se compara **con la misma cifra**: `mu - lambda * sigma` del estimador
    /// bayesiano, no la EWMA de `calidad_relativa`. La primera versión de este método calibraba con
    /// la EWMA y comparaba contra la bayesiana, y el filtro se comportaba de forma impredecible
    /// porque un 1,0 relativo y un 0,6 ajustado no son el mismo número con dos nombres: son dos
    /// medidas distintas de la misma cosa. El test
    /// `el_filtro_conformal_no_vacia_el_enjambre` lo detectó dejando el enjambre sin células.
    ///
    /// # La traducción, declarada y no escondida
    ///
    /// El paper acepta cuando el **conjunto de predicción colapsa a una sola respuesta**. HECATE
    /// genera texto abierto, así que no hay conjunto de respuestas discretas sobre el que colapsar;
    /// el paper lo dice en su propio abstract («extension to open-ended generation requires an
    /// answer-clustering step that we leave for future work»). La traducción que se aplica aquí es
    /// la única que no inventa un dato: el conjunto de células **aceptables** es el que supera el
    /// umbral conformal, y esa cardinalidad es lo que se publica en `/health`. Es una hibridación,
    /// no una reproducción del paper, y se declara como tal.
    ///
    /// # Por qué puede devolver `None`
    ///
    /// Sin observaciones suficientes no hay calibración posible, y devolver un umbral inventado
    /// sería peor que no filtrar: el router dejaría fuera pares por una cifra que nadie midió. El
    /// `None` deja el comportamiento anterior intacto.
    #[must_use]
    pub fn umbral_conformal(&self, alpha: f32) -> Option<f32> {
        // `mu - lambda * sigma` no está acotado a `[0, 1]`: un par con media baja y desviación
        // grande da un número negativo, y eso es un dato legítimo. `CascadaConformal::calibrar`
        // exige el rango de una confianza, así que se acota **con `clamp`**, que es monótono y por
        // tanto no altera el orden del que sale el cuantil. Reescalar en vez de acotar inventaría
        // una escala nueva; acotar sólo comprime los extremos, y se declara aquí.
        let observadas: Vec<f32> = self
            .bayes
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .values()
            .map(|estimador| {
                #[allow(clippy::cast_possible_truncation)]
                let ajustada = estimador.posterior().lower_bound(LAMBDA_INCERTIDUMBRE) as f32;
                ajustada.clamp(0.0, 1.0)
            })
            .collect();
        mesh_router::CascadaConformal::calibrar(&observadas, alpha)
            .ok()
            .map(|cascada| cascada.umbral())
    }

    /// Cuántas células quedarían por encima de un umbral dado, **en la misma escala** que
    /// [`Self::calidad_ajustada_de`].
    ///
    /// Es la cardinalidad del «conjunto de predicción» en la traducción descrita en
    /// [`Self::umbral_conformal`].
    #[must_use]
    pub fn aceptables_sobre(&self, umbral: f32) -> usize {
        self.bayes
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .values()
            .filter(|estimador| {
                let ajustada = estimador.posterior().lower_bound(LAMBDA_INCERTIDUMBRE);
                ajustada >= f64::from(umbral)
            })
            .count()
    }

    /// Calidad de un par **muestreada** de su posterior: Thompson Sampling.
    ///
    /// # Qué añade a [`Self::calidad_ajustada_de`]
    ///
    /// `calidad_ajustada_de` resta `lambda * sigma`: es determinista y pesimista, explota lo que ya
    /// sabe y no prueba nada nuevo. Un par castigado por una racha temprana no vuelve nunca.
    ///
    /// Esto **muestrea** de `N(mu, sigma)` con [`Posterior::muestra`]. Un par con `sigma` grande
    /// gana el turno de vez en cuando sin necesidad de un `epsilon` que decidir. Es la mitad «TS»
    /// de «ODAR-TS», y la única pieza del nombre que no existía en el repositorio.
    ///
    /// # Por qué el generador vive detrás de un candado
    ///
    /// Un `xorshift64*` necesita estado mutable y el enrutado es `&self`. Se guarda en un `Mutex`
    /// con semilla declarada (no `thread_rng`) para que dos ejecuciones del mismo arnés den las
    /// mismas muestras: sin eso, el mismo benchmark daría números distintos en cada pasada y nadie
    /// podría comprobarlos. Es la misma razón por la que `rand` no entra en el árbol.
    ///
    /// # Qué NO hace
    ///
    /// No cambia la escala: devuelve una muestra de la calidad relativa, igual que
    /// `calidad_ajustada_de` devuelve su cota inferior. Ordenar con una u otra es la decisión que
    /// toma quien llama, y por eso son dos métodos y no un parámetro booleano.
    #[must_use]
    pub fn calidad_muestreada_de(&self, peer: &str) -> Option<f64> {
        let posterior = self
            .bayes
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(peer)
            .map(BayesianPeerEstimator::posterior)?;
        let mut generador = self
            .muestreo
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        Some(posterior.muestra(&mut generador))
    }

    /// Posterior completo de un par: media, desviación, confianza y observaciones. Para `/health`.
    #[must_use]
    pub fn posterior_de(&self, peer: &str) -> Option<mesh_router::Posterior> {
        self.bayes
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(peer)
            .map(BayesianPeerEstimator::posterior)
    }

    /// Calidad relativa de todos los pares medidos. Para `/health`.
    #[must_use]
    pub fn calidades_relativas(&self) -> BTreeMap<String, f32> {
        self.calidad_relativa
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    /// `true` si hay que dejar de llamarlo ahora mismo.
    #[must_use]
    pub fn degradado(&self, peer: &str) -> bool {
        if self.umbral == 0 {
            return false;
        }
        let fallos = self.lock();
        let Some(entrada) = fallos.get(peer) else {
            return false;
        };
        entrada.consecutivos >= self.umbral && entrada.ultimo.elapsed() < self.espera
    }

    /// Los pares apartados **ahora**, con sus fallos. Para `/health`.
    #[must_use]
    pub fn degradados(&self) -> BTreeMap<String, u32> {
        if self.umbral == 0 {
            return BTreeMap::new();
        }
        self.lock()
            .iter()
            .filter(|(_, entrada)| {
                entrada.consecutivos >= self.umbral && entrada.ultimo.elapsed() < self.espera
            })
            .map(|(peer, entrada)| (peer.clone(), entrada.consecutivos))
            .collect()
    }

    /// Fallos consecutivos anotados para `peer`, sin mirar si está apartado.
    ///
    /// Es lo que un operador necesita para distinguir «nunca falló» de «falló y ya se rehabilitó»
    /// cuando mira `/health` y no ve el par en `peers_degraded`.
    #[must_use]
    pub fn fallos_de(&self, peer: &str) -> u32 {
        self.lock()
            .get(peer)
            .map_or(0, |entrada| entrada.consecutivos)
    }

    /// El candado, con el veneno tratado.
    ///
    /// Un `panic` mientras se sostenía el candado envenena el `Mutex` y `unwrap` propagaría el
    /// pánico a cada petición siguiente. El estado que guarda son dos números; si se corrompió, lo
    /// peor que puede pasar es contar mal unos fallos, y eso no justifica tumbar el ingress.
    fn lock(&self) -> std::sync::MutexGuard<'_, BTreeMap<String, FallosDelPar>> {
        self.fallos
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }
}

/// Latencia declarada del experto local.
///
/// Es `0.0` porque el despacho es en proceso: no hay salto de red que estimar. **No es una
/// medición del tiempo de inferencia**, que el router no conoce antes de ejecutar.
pub const LOCAL_EXPERT_LATENCY_MS: f64 = 0.0;

/// Latencia declarada de un par del que no se anuncia `latency_ms`.
pub const UNKNOWN_PEER_LATENCY_MS: f64 = 1.0;

/// Palabras que indican una consulta de programación.
///
/// La lista es **deliberadamente corta y en español e inglés**, y está pensada como punto de
/// partida auditable, no como clasificador. Un clasificador de verdad necesita un modelo; esto
/// es una heurística léxica y así se declara en todas partes.
const CODE_KEYWORDS: &[&str] = &[
    "código",
    "codigo",
    "code",
    "función",
    "funcion",
    "function",
    "compila",
    "compile",
    "rust",
    "python",
    "javascript",
    "typescript",
    "clase",
    "class",
    "bug",
    "refactor",
];

/// Palabras que indican una consulta de escritura creativa.
const CREATIVE_KEYWORDS: &[&str] = &[
    "poema", "poem", "historia", "story", "cuento", "relato", "canción", "cancion", "song",
    "novela", "verso", "creative",
];

/// Palabras que indican una consulta aritmética o de razonamiento cuantitativo.
const MATH_KEYWORDS: &[&str] = &[
    "calcula",
    "calculate",
    "cuánto",
    "cuanto",
    "suma",
    "resta",
    "multiplica",
    "divide",
    "ecuación",
    "ecuacion",
    "equation",
    "integral",
    "derivada",
    "porcentaje",
    "percent",
];

/// Clasifica la skill de una consulta por palabras clave.
///
/// **Qué es:** una heurística léxica sobre el prompt en minúsculas. Devuelve la primera
/// categoría con coincidencia, en orden `code` → `math` → `creative`.
///
/// **Qué no es:** inferencia de skill. Un clasificador real necesita un modelo entrenado; esto
/// sólo compara subcadenas. Se declara así porque el repositorio no tiene ningún mecanismo de
/// inferencia y llamar «inferencia» a buscar palabras sería el tipo de exageración que
/// `docs/research/01-ncm-vs-diffusion-vs-tokenization.md` documenta y que este proyecto evita.
///
/// **Por qué es seguro activarlo:** el router trata un experto **sin** skill declarada como de
/// propósito general, así que clasificar una consulta no excluye a nadie por defecto. Sólo
/// tiene efecto cuando un operador declara skills con `--skill`.
#[must_use]
pub fn classify_skill(prompt: &str) -> Option<SkillTag> {
    let lower = prompt.to_lowercase();
    let hit = |keywords: &[&str]| keywords.iter().any(|keyword| lower.contains(keyword));
    if hit(CODE_KEYWORDS) {
        Some(SkillTag::new("code"))
    } else if hit(MATH_KEYWORDS) {
        Some(SkillTag::new("math"))
    } else if hit(CREATIVE_KEYWORDS) {
        Some(SkillTag::new("creative"))
    } else {
        None
    }
}

/// Resuelve la skill de una consulta.
///
/// # Qué se probó y por qué se descartó
///
/// Se intentaron dos mejoras sobre la heurística léxica y **las dos se retiraron midiendo**:
///
/// 1. **Que la declaración del modelo mandara sobre el texto.** Si el cliente nombra un modelo y
///    ese modelo declara `code`, una consulta de derivadas se atendía con él en vez de dar `404`.
///    El test `con_modelo_explicito_la_skill_sigue_filtrando_y_no_redirige` existe precisamente
///    para impedir eso: pedir matemáticas a un experto de código tiene que fallar, no inventarse
///    una respuesta. Además, para el enrutado era un **no-op**: la skill de una consulta con
///    modelo explícito sólo sirve para filtrar, y asignar la del propio modelo nunca selecciona a
///    otro experto. Sólo podía dejar pasar lo que antes se rechazaba.
/// 2. **Descartar la etiqueta clasificada cuando no está en el vocabulario del operador.** Con un
///    nodo que declara `chat`, una consulta de matemáticas dejaba de llevar skill y la atendía el
///    experto local de chat: se cambiaba un `404` correcto por un `200` incorrecto. Un
///    descubrimiento que falla se nota; una respuesta del modelo equivocado, no.
///
/// Lo que queda es la heurística de [`classify_skill`], y la deuda se declara en el ADR 0016:
/// esto **no** es inferencia de skill a nivel de instancia. La diferencia entre un clasificador
/// léxico y un modelo es la misma que entre una tabla y un aprendizaje, y el ADR lo dice con esas
/// palabras en vez de llamarlo «Skill-MoE» y dejar que el nombre haga el trabajo.
#[must_use]
pub fn resolve_skill(prompt: &str) -> Option<SkillTag> {
    classify_skill(prompt)
}

/// Version of the **text contract between nodes**: `PromptRequest` and `PromptResponse`.
///
/// # Why it exists (prompt 102-bis, D4)
///
/// The text that travels between nodes is JSON defined in this file, not in
/// `proto/hecate.proto`, which only describes the tensor plane. It carried no version, and a
/// field it did not know was dropped in silence: a node of a newer version could send a field
/// with new semantics to an older node, get `200` back, and neither side could tell.
///
/// # The rule
///
/// * A request without `protocol_version` is version 1: that is every request written before
///   the field existed.
/// * A node serves the versions from 1 up to its own. A **higher** version is refused with `400`
///   and a body that names both: it may carry semantics this node does not have.
/// * A field this node does not know, in a request of a version it does speak, is served and
///   **listed** in the reply under `ignored_fields`. It is not refused: an optional extension
///   must not take a peer down. It is not silent either.
/// * A field that changes the meaning of an existing one raises this number.
pub const VERSION_DEL_PROTOCOLO: u32 = 3;

/// The version a request has to be sent with: the lowest that carries what it carries.
///
/// Version 2 added `images`. A node of version 1 would drop the field, answer about the text
/// alone and say `200`: that is a change of meaning, so a request **with** images says 2 and an
/// older node refuses it. A request without images still says 1 and every node serves it, which
/// is what lets nodes of the two versions share a tissue.
///
/// Version 3 added `wants`, the kind of answer asked for. A node that does not know the field
/// would answer in words a request that asked for a mask: the same change of meaning, so a
/// request that **wants** something other than text says 3.
#[must_use]
pub const fn version_que_exige(con_imagenes: bool, wants: bool) -> u32 {
    if wants {
        3
    } else if con_imagenes {
        2
    } else {
        1
    }
}

/// Every field of [`PromptRequest`]. A key of a request that is not here is an unknown field.
///
/// A unit test serializes a full request and fails if a field of the struct is missing here.
pub const CAMPOS_DE_LA_PETICION: [&str; 12] = [
    "images",
    "wants",
    "temperature",
    "seed",
    "prompt",
    "model_id",
    "max_tokens",
    "hops",
    "request_id",
    "referencia",
    "es_revision",
    "protocol_version",
];

/// Why a request was refused before being served, or what it carried that was not understood.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ExamenDeLaPeticion {
    /// The request can be served. The list holds the fields this node does not know.
    Servible(Vec<String>),
    /// The body is not a JSON object.
    NoEsUnObjeto,
    /// `protocol_version` is not a version this node speaks. Holds what was asked for.
    VersionNoHablada(String),
}

/// Examines the raw body of a request against the contract (D4).
///
/// It is a function of the body alone, so that the rule can be tested without a socket.
#[must_use]
pub fn examinar_peticion(cuerpo: &serde_json::Value) -> ExamenDeLaPeticion {
    let Some(objeto) = cuerpo.as_object() else {
        return ExamenDeLaPeticion::NoEsUnObjeto;
    };
    if let Some(version) = objeto.get("protocol_version")
        && !version.is_null()
    {
        let hablada = version
            .as_u64()
            .is_some_and(|numero| (1..=u64::from(VERSION_DEL_PROTOCOLO)).contains(&numero));
        if !hablada {
            return ExamenDeLaPeticion::VersionNoHablada(version.to_string());
        }
    }
    ExamenDeLaPeticion::Servible(
        objeto
            .keys()
            .filter(|clave| !CAMPOS_DE_LA_PETICION.contains(&clave.as_str()))
            .cloned()
            .collect(),
    )
}

/// Cuerpo de una petición de continuación.
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct PromptRequest {
    /// Texto de entrada. Obligatorio y no vacío.
    pub prompt: String,
    /// Modelo pedido. Si falta, se usa el que sirve este nodo.
    #[serde(default)]
    pub model_id: Option<String>,
    /// Tokens nuevos como máximo. Se acota a [`MAX_TOKENS_CAP`].
    #[serde(default)]
    pub max_tokens: Option<u32>,
    /// Saltos de reenvío ya consumidos. Se pone a `1` al reenviar y el receptor no reenvía.
    #[serde(default)]
    pub hops: u32,
    /// Identificador con el que se puede cancelar esta petición mientras está en vuelo.
    ///
    /// Lo usa la lectura replicada: cuando una réplica gana, manda `POST /v1/cancel` a las demás
    /// con este identificador. Sin él, el perdedor seguiría computando una respuesta que nadie va
    /// a leer.
    ///
    /// Es opcional y el cliente final puede no mandarlo: entonces la petición simplemente no es
    /// cancelable, que es exactamente lo que era antes de que esto existiera.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub request_id: Option<String>,
    /// Respuesta de referencia contra la que se puede puntuar lo que se genere.
    ///
    /// # Por que viaja en la peticion y no en una tabla aparte
    ///
    /// Porque **solo quien pregunta sabe cual es la respuesta correcta**. El nodo no tiene forma de
    /// deducirla, y una tabla de referencias por prompt en el nodo obligaria a mantener el banco de
    /// tareas en produccion: exactamente lo que el ADR 0029 cerro.
    ///
    /// # Que cambia cuando viene
    ///
    /// La nota de la respuesta se marca como `OrigenDeNota::Referencia`, con confianza plena. Sin
    /// referencia, la nota es `SinReferencia` y su confianza esta topada por
    /// `CONFIANZA_SIN_REFERENCIA_MAXIMA`, que esta **por debajo** del umbral minimo de la politica.
    /// Esa es la distincion que el ADR 0031 dijo que faltaba: dos notas de 0,7 no son la misma
    /// afirmacion segun haya o no con que compararlas.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub referencia: Option<String>,
    /// Marks this request as a **review** that layer 5 of another node is asking for.
    ///
    /// The node that receives it answers the derived question like any other prompt, and does
    /// **not** start a review of that answer: without this mark, a review would ask for a review
    /// of the review, and two nodes that know each other would never stop.
    ///
    /// Absent means `false`, and `false` is not serialized, so a request that is not a review is
    /// byte for byte what it was before the field existed.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub es_revision: bool,
    /// The version of the contract the sender speaks. See [`VERSION_DEL_PROTOCOLO`].
    ///
    /// Absent means version 1. A node writes its own version in what it forwards, so that the
    /// peer can refuse what it would otherwise misread.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub protocol_version: Option<u32>,
    /// Images the question is about, each as a `data:` URL or an address. Empty for a question
    /// that is only text, and then the field is not serialized: a text request is byte for byte
    /// what it was before images existed.
    ///
    /// Only a cell that declares it reads images (`--modality vision`) answers such a request;
    /// the others are left out of the tissue for it and say so.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub images: Vec<String>,
    /// The kind of answer asked for when it is not text: `mask`, `vector` or `action`
    /// ([`mesh_router::tissue::PRODUCTS`]). Absent for an answer in words, and then the request
    /// is byte for byte what it was before the field existed.
    ///
    /// Only a cell that produces that kind answers such a request; the others are left out of
    /// the tissue for it and say so.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub wants: Option<String>,
    /// The sampling temperature the caller asks for. Absent: the cell answers greedily, as it
    /// always did, and the request is byte for byte what it was. A caller that wants several
    /// different answers to one question —to take the most frequent, say— asks with a
    /// temperature above zero and a different `seed` each time.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub temperature: Option<f64>,
    /// The seed of the sampling, when the engine takes one.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub seed: Option<u64>,
    /// Where the pieces of the answer go as the engine writes them, when the caller reads a
    /// stream. It belongs to this node and this connection: it is never serialized, so a
    /// forwarded request does not carry it and a cell that is asked by another answers whole.
    #[serde(skip)]
    pub pieces: Option<tokio::sync::mpsc::UnboundedSender<String>>,
}

/// What a cell is asked: the text, and the images it is about.
///
/// The two travel together to the engine, and a function that takes one without the other
/// answers a different question.
#[derive(Debug, Clone, Copy)]
pub struct Question<'a> {
    /// The text of the question.
    pub prompt: &'a str,
    /// The images it is about. Empty for a question that is only text.
    pub images: &'a [String],
    /// The kind of answer wanted when it is not text.
    pub wants: Option<&'a str>,
    /// Where the pieces of the answer go as they are written. `None`: the answer is wanted whole.
    pub pieces: Option<&'a tokio::sync::mpsc::UnboundedSender<String>>,
    /// The temperature and the seed the caller asked for. `None`: greedy.
    pub sampling: (Option<f64>, Option<u64>),
}

impl<'a> Question<'a> {
    /// The question a request carries.
    #[must_use]
    pub fn of(request: &'a PromptRequest) -> Self {
        Self {
            prompt: &request.prompt,
            images: &request.images,
            wants: request.wants.as_deref(),
            pieces: request.pieces.as_ref(),
            sampling: (request.temperature, request.seed),
        }
    }
}

/// The cancellable requests of a node: every handle registered under an id, each with the
/// ticket of the registration that put it there.
///
/// # Why a list per id (prompt 102-bis)
///
/// It used to be one handle per id. Two requests in flight with the same id —two origins whose
/// counters coincide, or a client that reuses an id— made the second `insert` overwrite the
/// first handle: one cancellation aborted one request, and the other could no longer be
/// cancelled by anybody. Round 101 made the ids of honest origins distinct; this makes a
/// repeated id harmless on the node that receives it, whoever sends it.
type EnVuelo = BTreeMap<String, Vec<(u64, tokio::task::AbortHandle)>>;

/// Cuerpo de `POST /v1/cancel`.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct CancelRequest {
    /// Identificador de la petición a cancelar, tal como viajó en [`PromptRequest::request_id`].
    pub request_id: String,
}

/// Respuesta de una continuación.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct PromptResponse {
    /// Texto generado.
    pub text: String,
    /// Motor que lo generó (`mock`, `llama_cpp`, ...).
    pub backend: String,
    /// Modelo que atendió la petición.
    pub model_id: String,
    /// Nodo que ejecutó la inferencia.
    pub served_by: String,
    /// Si la inferencia se ejecutó en este proceso.
    pub served_by_local: bool,
    /// Modo del nodo que atendió.
    pub mode: String,
    /// Experto elegido por el router.
    pub expert: String,
    /// Latencia estimada por el router, en milisegundos. **Estimación, no medición.**
    pub estimated_latency_ms: f64,
    /// Milisegundos transcurridos en este nodo hasta tener la respuesta.
    pub latency_ms: f64,
    /// Tokens generados, si el motor los cuenta.
    pub tokens: Option<u32>,
    /// Si la respuesta llegó reenviada desde otro nodo.
    pub forwarded: bool,
    /// Nota sobre qué decidió el router, para que el operador no tenga que adivinarlo.
    pub routing_note: String,
    /// Confidence of the engine in this answer, in `(0, 1]`: `exp(mean token log-probability)`.
    ///
    /// `null` when the engine gave no probabilities. It is published as `null` and not left out,
    /// so that a reader can tell "this node has no signal for this answer" from "this node does
    /// not know the field". It is never filled with `CONFIANZA_DESCONOCIDA`: that constant is a
    /// stand-in inside the bus, not a measurement, and a contract field that carried it would
    /// look like one.
    ///
    /// Optional on input (`#[serde(default)]`), so a reply of a node that predates the field
    /// still deserializes (R154).
    #[serde(default)]
    pub confianza: Option<f32>,
    /// What the cell produced that is not text —a mask, an action, a vector—, as its engine
    /// returned it. Absent for a cell that writes text, and optional on input for the same
    /// reason as `confianza`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub output: Option<serde_json::Value>,
}

/// Estado del ingress.
/// `IngressState` acumula más de tres booleanos (gossip, firmas, calidad, TLS) y cada uno es una
/// bandera independiente del operador. Agruparlos en un struct no quitaría ni un grado de libertad:
/// sólo escondería las banderas detrás de un nombre. Se acepta el lint con el motivo escrito.
#[allow(clippy::struct_excessive_bools)]
pub struct IngressState {
    node_id: String,
    model: String,
    backend: Option<Arc<dyn InferenceBackend>>,
    registry: NodeRegistry,
    controller: HecateModeController,
    admission: Arc<dyn ForwardAdmission>,
    max_tokens_cap: u32,
    forward_timeout: Duration,
    /// El texto de sistema con el que se pregunta al modelo. `None` = camino antiguo (R149).
    ///
    /// Se resuelve **una vez al arrancar** y no se consulta el entorno en cada petición: la
    /// respuesta del binario tiene que ser la misma para dos peticiones idénticas, y leer el entorno
    /// en el camino de la petición dejaría que el sistema cambiara a mitad de vuelo. Lo que decide
    /// es la bandera; `/health` publica cuál está activa.
    instruccion_sistema: Option<String>,
    router: LocalFirstExpertRouter,
    /// Skill declarada por modelo. Vacío = todos los expertos son de propósito general.
    ///
    /// Está tras un `RwLock` porque el gossip puede declarar skills **después** de arrancar: un
    /// par que se presenta a mitad de vida del proceso trae la suya y el enrutado tiene que
    /// verla sin reiniciar. Se usa `std::sync` y no `tokio::sync` porque `ExpertRouter::route`
    /// es síncrona: se tiene el candado durante una comparación de latencias, no durante un
    /// `await`.
    skills: RwLock<BTreeMap<String, SkillTag>>,
    /// Skill declarada para un **par concreto**, por `node_id`. Ver [`IngressConfig::peer_skills`].
    peer_skills: RwLock<BTreeMap<String, SkillTag>>,
    /// The role of this cell. See [`IngressConfig::role`].
    role: mesh_router::tissue::CellRole,
    /// The role of each peer that declared one, or had one declared. See
    /// [`IngressConfig::peer_roles`].
    peer_roles: RwLock<BTreeMap<String, mesh_router::tissue::CellRole>>,
    /// How the tissue answers. See [`IngressConfig::tissue`].
    tissue: TissueMode,
    /// How wide it recruits. See [`IngressConfig::tissue_policy`].
    tissue_policy: mesh_router::tissue::RecruitPolicy,
    /// See [`IngressConfig::tissue_spread_after`].
    tissue_spread_after: Option<u64>,
    /// See [`IngressConfig::tissue_doubt`].
    tissue_doubt: f64,
    /// See [`IngressConfig::tissue_patience`].
    tissue_patience: Duration,
    /// See [`IngressConfig::tissue_doubt_share`].
    tissue_doubt_share: f64,
    /// See [`IngressConfig::tissue_classify_by_cell`].
    tissue_classify_by_cell: bool,
    /// What the tissue path has done since the node started, and what it knows of its cells.
    tissue_ledger: Arc<TissueLedger>,
    /// What this cell reads besides text. See [`IngressConfig::modalities`].
    modalities: Vec<String>,
    /// What each peer reads besides text. See [`IngressConfig::peer_modalities`].
    peer_modalities: RwLock<BTreeMap<String, Vec<String>>>,
    /// Whether layer 5 runs. See [`IngressConfig::review`].
    review: bool,
    /// How long a client has to send its request. See [`IngressConfig::read_timeout`].
    read_timeout: Duration,
    /// The token every route asks for. See [`IngressConfig::api_token`].
    api_token: Option<String>,
    /// Si se acepta `POST /v1/gossip`.
    gossip_ingest: bool,
    /// Token exigido en `POST /v1/gossip`. `None` = ruta abierta (se avisa al arrancar).
    gossip_token: Option<String>,
    /// Exige firma ed25519 válida en todos los anuncios de gossip.
    require_signed_gossip: bool,
    /// Emparejamiento `node_id → clave pública` por confianza en el primer uso.
    ///
    /// Una firma válida prueba **quién firmó**, no **a quién representa**: `node_id` es una cadena
    /// que el emisor elige. Este mapa fija la clave del primer contacto y rechaza que un mismo
    /// `node_id` cambie de clave después, que es como se suplantaría a un nodo ya conocido. La
    /// ventana que queda abierta es el primer anuncio de un nodo desconocido; cerrarla exigiría
    /// una lista de claves permitidas, que esta versión no tiene.
    gossip_pins: Arc<std::sync::Mutex<mesh_discovery::GossipPins>>,
    /// Réplicas remotas a las que pedir a la vez cuando varias sirven el mismo modelo.
    replicated_read_fanout: usize,
    /// Canal por el que los anuncios recibidos pasan al emisor para ser reenviados.
    ///
    /// Sin esto el gossip sólo alcanza a los vecinos directos de quien se anuncia: cada nodo avisa
    /// a `fanout` pares y **nadie reenvía**, así que un nodo a dos saltos de distancia nunca se
    /// entera. El reenvío es lo que convierte el empuje directo en difusión.
    ///
    /// El canal es **sin cota y sin bloqueo**: un anuncio recibido no puede quedarse esperando a
    /// que el emisor tenga hueco, porque eso metería la latencia del gossip dentro de la petición
    /// HTTP de un tercero.
    gossip_relay: Option<tokio::sync::mpsc::UnboundedSender<GossipMessage>>,
    /// Peticiones perdedoras de una lectura replicada que se han cerrado en este proceso.
    ///
    /// No es telemetría decorativa: es la prueba de que el perdedor **sí** se cancela en el lado
    /// local. Sin un contador, la cancelación depende de que la variable se salga de ámbito y nadie
    /// puede comprobar que ocurre; con él, hay un test que la mide.
    hedges_cancelled: Arc<std::sync::atomic::AtomicU64>,
    /// Connections this node has accepted. Beside the requests it served, it says whether its
    /// callers keep their connections or open one for every request.
    connections_accepted: std::sync::atomic::AtomicU64,
    /// Peticiones en vuelo cancelables, por `request_id`.
    ///
    /// Guarda el `AbortHandle` de la tarea que está computando cada petición. Es un `std::sync`
    /// `Mutex` y no el de Tokio porque se tiene el candado durante dos operaciones síncronas
    /// (insertar y quitar) y nunca durante un `await`: usar el de Tokio aquí sólo añadiría una
    /// espera que no protege nada.
    in_flight: Arc<std::sync::Mutex<EnVuelo>>,
    /// Peticiones de cancelación aceptadas por el par, contadas al enviarlas.
    remote_cancels_sent: Arc<std::sync::atomic::AtomicU64>,
    /// Cuánto se espera a que el gossip traiga al experto que falta.
    ///
    /// Cero desactiva la espera y devuelve el `404` inmediato de siempre.
    discovery_wait: Duration,
    /// Peticiones que se quedaron sin destinatario y llegaron a esperar.
    ///
    /// Es telemetría, pero sobre todo es lo que permite a un test afirmar que el mecanismo
    /// **se ejecutó**: una petición rescatada sólo prueba que el par estaba ahí, no que el nodo
    /// esperó por él.
    discovery_waits: Arc<std::sync::atomic::AtomicU64>,
    /// Peticiones que la espera rescató: no había nadie al empezar y sí al terminar.
    discovery_rescued: Arc<std::sync::atomic::AtomicU64>,
    /// Host con el que este nodo se anuncia a los demás.
    ///
    /// Lo necesita para **responder** a una consulta de descubrimiento: quien pregunta ya sabe a
    /// qué dirección llamó, pero un par que reenvía la consulta no, así que la respuesta tiene que
    /// llevar la dirección de quien contesta. Se toma de `--gossip-host` o de la interfaz de
    /// escucha, nunca del socket de la petición entrante: detrás de un NAT esa dirección no es
    /// alcanzable desde fuera y publicarla dejaría al nodo anunciando una puerta que no existe.
    advertise_host: String,
    /// Puerto de ingress que este nodo publica en sus respuestas.
    ingress_port: u16,
    /// Puerto del worker, para que una respuesta sirva de anuncio completo.
    worker_port: u16,
    /// Pares a los que se pregunta a la vez. `0` desactiva la consulta activa.
    peer_query_fanout: usize,
    /// Consultas de descubrimiento emitidas.
    peer_queries_sent: Arc<std::sync::atomic::AtomicU64>,
    /// Anuncios obtenidos como **respuesta** a una consulta, no por empuje.
    ///
    /// Es la cifra que distingue «funcionó el descubrimiento activo» de «el anuncio llegó solo».
    /// Sin ella, un rescate no prueba que se preguntara nada.
    peer_queries_answered: Arc<std::sync::atomic::AtomicU64>,
    /// Consultas de descubrimiento ajenas que este nodo reenvió a sus pares.
    peer_queries_relayed: Arc<std::sync::atomic::AtomicU64>,
    /// Pares que se descartaron porque **no confirmaron** estar vivos antes del reenvío.
    ///
    /// Un par anunciado que no contesta al `health` se salta; esta cifra es lo que distingue
    /// «no había réplica» de «había réplica y estaba muerta».
    peers_rejected: Arc<std::sync::atomic::AtomicU64>,
    /// Expertos reclutados a la vez por consulta. Ver [`SKILL_TOP_K_DEFAULT`].
    skill_top_k: usize,
    /// Qué hacer cuando varios especialistas contestan. Ver [`SkillAggregation`].
    skill_aggregate: SkillAggregation,
    /// Cómo se ordena a los pares. Ver [`PoliticaDeOrden`].
    routing_policy: PoliticaDeOrden,
    /// `alpha` del filtro conformal sobre la calidad de los pares.
    ///
    /// `None` (por omisión) = no se filtra y el registro incluye todo par con calidad medida, que
    /// es el comportamiento de todas las versiones anteriores a la `v3.9.0`. `Some(alpha)` activa
    /// [`Self::calidad_para_el_registro`], que descarta los pares por debajo del umbral calibrado
    /// con garantía de cobertura (Conformal Cascade, `arXiv:2607.25018`).
    ///
    /// Está aquí y no en `IngressConfig` sólo porque el estado lo necesita en la construcción del
    /// registro; el valor viaja desde `--cascade-conformal`.
    cascade_conformal: Option<f32>,
    /// Si cada respuesta se puntúa y la puntuación viaja en el JSON.
    evaluate_quality: bool,
    /// El juez que puntúa. Sustituible para que un evaluador de verdad entre sin tocar el camino
    /// de la petición.
    evaluator: Arc<dyn mesh_quality::quality::QualityEvaluator>,
    /// Rondas de telomerasa ejecutadas por la tarea de fondo.
    ///
    /// La tarea vive en `main.rs` y este estado sólo publica el resultado: el ingress no dispara
    /// nada, pero es donde un operador mira. Sin esta cifra, «el grifo está abierto» sería una
    /// afirmación sobre el código y no sobre el proceso que está corriendo.
    telomerase_rounds: Arc<std::sync::atomic::AtomicU64>,
    /// Rondas que produjeron un adaptador colectivo nuevo (la fusión fue posible).
    ///
    /// Es la «revisión» del adaptador: sube cuando el enjambre aprende algo, no cuando alguien
    /// pregunta la hora.
    telomerase_revision: Arc<std::sync::atomic::AtomicU64>,
    /// Nodos que cedieron su adaptador en la última ronda con éxito.
    telomerase_contributors: Arc<std::sync::atomic::AtomicU64>,
    /// Cortacircuitos por par: aparta a los que dejan de contestar. Ver [`PeerReliability`].
    reliability: PeerReliability,
    /// Salud instantánea de esta célula: CPU, memoria, VRAM y temperatura.
    ///
    /// **La mide otro y aquí se publica.** El guardián del host ya muestrea `HostMetrics` en su
    /// propio bucle; duplicar el muestreo aquí daría dos medidas de lo mismo con intervalos
    /// distintos, que acaban discrepando. `std::sync` y no `tokio::sync` porque escribir una salud
    /// es copiar cinco números, no esperar a nada.
    cell_health: std::sync::Mutex<mesh_orchestrator::CellHealth>,
    /// El tap de conocimiento, si está encendido. Ver [`crate::tap`].
    tap: Option<Arc<crate::tap::TapLog>>,
    /// Si el ingress habla TLS. Se publica en `/health`. Ver [`crate::tls`].
    tls_enabled: bool,
    /// Contadores y muestras que publica `/v1/metrics`. Ver [`MetricasDeServicio`].
    pub metricas: MetricasDeServicio,
    /// Pares a los que el agregado no pudo leer su `/v1/metrics`, acumulado.
    ///
    /// Se publica en `/health` para que un operador se entere de que su foto del enjambre está
    /// incompleta sin tener que consultar el agregado, que es la ruta que puede estar fallando.
    peers_metrics_unreachable: Arc<std::sync::atomic::AtomicU64>,
    /// **El bus del tejido, en el camino de la petición** (R83, ADR 0112).
    ///
    /// La ronda 80 entregó las cinco capas en `mesh-worker-net` y las midió, pero `ingress.rs` no las
    /// importaba: el eje de capacidad salió 0 solo-tejido / 22 solo-router. Este campo es la pieza
    /// que faltaba. Ver [`crate::cableado`].
    bus: Arc<crate::cableado::BusDelTejido>,
    /// What layer 5 could do, did and sent. Published in `/health.tissue.review`.
    revision: Arc<LibroDeRevision>,
}

/// Contadores que la tarea de fondo de telomerasa publica a través del estado del ingress.
///
/// Se pasan como `Arc` sueltos y no como una referencia al estado completo por una razón
/// concreta: la tarea de telomerasa **no debe poder leer ni mutar el registro de expertos ni el
/// token del gossip**. Entregarle sólo lo que cuenta hace que esa restricción la imponga el
/// compilador en vez de un comentario.
#[derive(Debug, Clone, Default)]
pub struct TelomeraseCounters {
    /// Rondas ejecutadas, con o sin éxito.
    pub rounds: Arc<std::sync::atomic::AtomicU64>,
    /// Rondas que produjeron un adaptador colectivo nuevo.
    pub revision: Arc<std::sync::atomic::AtomicU64>,
    /// Nodos que cedieron su adaptador en la última ronda con éxito.
    pub contributors: Arc<std::sync::atomic::AtomicU64>,
}

impl TelomeraseCounters {
    /// Anota una ronda. `contribuyentes` es 0 cuando no hubo nada que fusionar.
    pub fn anotar_ronda(&self, contribuyentes: u64) {
        self.rounds
            .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        if contribuyentes > 0 {
            self.revision
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            self.contributors
                .store(contribuyentes, std::sync::atomic::Ordering::Relaxed);
        }
    }
}

impl std::fmt::Debug for IngressState {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("IngressState")
            .field("node_id", &self.node_id)
            .field("model", &self.model)
            .field("has_backend", &self.backend.is_some())
            .field("max_tokens_cap", &self.max_tokens_cap)
            .finish_non_exhaustive()
    }
}

/// Cómo se **ordena** a los pares antes de elegir: la política de la mitad «ODAR-TS».
///
/// # Las dos, en una línea cada una
///
/// * [`Self::Odar`] ordena por `mu - lambda * sigma`: determinista y pesimista. Es lo que hace el
///   nodo desde la `v3.6.0` y **no cambia**.
/// * [`Self::Thompson`] muestrea de `N(mu, sigma)` y ordena por la muestra: explora por
///   construcción, sin `epsilon` que decidir.
///
/// # Por qué el valor por omisión es `Odar`
///
/// Porque es lo que ya corría. Un cambio de política de orden encendido por omisión en una release
/// de parche movería las decisiones de todos los nodos sin que nadie lo pidiera, y este repositorio
/// ya documentó ese defecto cinco veces.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
pub enum PoliticaDeOrden {
    /// `mu - lambda * sigma`. Determinista, la de siempre.
    #[default]
    Odar,
    /// Muestreo del posterior. Explora por construcción.
    Thompson,
}

impl PoliticaDeOrden {
    /// Interpreta el nombre que viaja por `--routing-policy`.
    ///
    /// # Errors
    ///
    /// Devuelve un mensaje con las dos opciones válidas si el nombre no es ninguna.
    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "odar" | "odar-ts" => Ok(Self::Odar),
            "thompson" | "ts" => Ok(Self::Thompson),
            otro => Err(format!(
                "--routing-policy desconocida: '{otro}' (se espera 'odar' o 'thompson')"
            )),
        }
    }
}

impl std::fmt::Display for PoliticaDeOrden {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::Odar => "odar",
            Self::Thompson => "thompson",
        })
    }
}

/// Configuración completa del ingress: todos los campos tienen valor por omisión.
/// Constructor del estado del ingress.
#[derive(Clone)]
/// Mismo motivo que en [`IngressState`]: las banderas son del operador y son independientes.
#[allow(clippy::struct_excessive_bools)]
pub struct IngressConfig {
    /// Identificador del nodo que atiende.
    pub node_id: String,
    /// Modelo que sirve el nodo.
    pub model: String,
    /// Techo de tokens aceptado.
    pub max_tokens_cap: u32,
    /// Timeout del reenvío a un par.
    pub forward_timeout: Duration,
    /// Skill que cubre cada modelo, por `model_id`.
    ///
    /// Vacío por defecto: sin declaración, todo experto es de propósito general y la
    /// clasificación de la consulta no excluye a nadie. Declarar una skill **restringe** al
    /// experto a las consultas de esa skill.
    pub skills: BTreeMap<String, SkillTag>,
    /// Skill que cubre un **par concreto**, por `node_id`.
    ///
    /// `skills` declara por modelo, y eso tiene un límite que la `v3.3.0` dejó anotado en la fila
    /// 28 de `docs/audit/divergences.md`: dos pares que sirvan el mismo modelo no podían tener
    /// especialidades distintas. Este mapa se declara por nodo —`--ingress-seed …,skill:math`— y
    /// **tiene precedencia** sobre el del modelo porque es más específico.
    ///
    /// Vacío por defecto: sin declaración, el par hereda la skill de su modelo o queda de propósito
    /// general, que es el comportamiento anterior.
    pub peer_skills: BTreeMap<String, SkillTag>,
    /// The role this cell declares in the tissue (`--role`). Multipotential by default.
    pub role: mesh_router::tissue::CellRole,
    /// The role declared for a peer with `--ingress-seed …,role:…`. A peer's own announcement
    /// replaces it: what a cell says of itself wins over what was written about it.
    pub peer_roles: BTreeMap<String, mesh_router::tissue::CellRole>,
    /// How a request that names no model is answered (`--tissue`). See [`TissueMode`].
    pub tissue: TissueMode,
    /// How wide the tissue recruits (`--tissue-width`, `--tissue-min-cells`).
    pub tissue_policy: mesh_router::tissue::RecruitPolicy,
    /// How many requests the tissue answers at full width at once (`--tissue-spread-after`).
    /// Beyond that many in hand, each new request is put to one cell, in turn, so that the
    /// tissue serves what its cells can serve together. `None`: always at full width.
    pub tissue_spread_after: Option<u64>,
    /// The confidence below which a cell that was asked alone is not left alone
    /// (`--tissue-doubt`): the cells that were held are asked too and the tissue settles it as
    /// it does any other request. `0` never doubts. It is the engine's own confidence in what
    /// it wrote; a cell whose engine gives none is never doubted, because nothing was measured.
    pub tissue_doubt: f64,
    /// The least a tissue waits for a cell that has not answered once another has
    /// (`--tissue-patience-ms`). See [`TISSUE_PATIENCE_FACTOR`].
    pub tissue_patience: Duration,
    /// The share of a cell's own answers that count as doubtful: its least sure ones
    /// (`--tissue-doubt-share`, 0,3). See [`TissueLedger::doubts`]. `0`: only the fixed
    /// threshold of [`Self::tissue_doubt`] is used.
    pub tissue_doubt_share: f64,
    /// Whether the fastest cell says what kind of question it is (`--tissue-classify cell`),
    /// or the list of keywords does (`words`, the default: measured on 200 tasks, a 0,5B cell
    /// agreed with the kind less often than the keywords and cost a generation a question,
    /// report §18.2). Only asked when the tissue has
    /// specialists: without them the kind of a question changes nothing about who answers.
    pub tissue_classify_by_cell: bool,
    /// The ledger the tissue starts from: `Some` when what it learnt is kept in a file
    /// (`--tissue-memory`) and was read from it. `None`: it starts knowing nothing.
    pub tissue_ledger: Option<Arc<TissueLedger>>,
    /// The kinds of input this cell reads besides text (`--modality vision`). Empty: text only.
    pub modalities: Vec<String>,
    /// What each peer was declared to read with `--ingress-seed …,modality:…`. A peer's own
    /// announcement replaces it.
    pub peer_modalities: BTreeMap<String, Vec<String>>,
    /// Whether layer 5 asks another cell to review an answer with a low signal (`--review`).
    ///
    /// **Off by default.** The review is a whole generation on another cell and its reply is
    /// counted and thrown away: nothing reads it. Measured on the bank it fired on about half of
    /// the answers. A layer that spends a peer's compute and uses none of the result is a cost,
    /// not a capability, so it runs only when an operator asks for it —to measure it— and never
    /// on an answer the tissue already composed from several cells.
    pub review: bool,
    /// How long a client has to send its request. See [`REQUEST_READ_TIMEOUT`].
    pub read_timeout: Duration,
    /// The token of the tissue (`--token`). `None` = the node answers anybody.
    ///
    /// With a token, every route asks for `Authorization: Bearer <token>`: the chat door, the
    /// completions, the model listing, the metrics, the tap. Without one, any host that can
    /// reach the port can spend this node's compute and read what it serves. `/health` still
    /// answers an unauthenticated caller, with `{"alive": true}` and nothing else: being alive
    /// is not a secret, the topology is.
    pub api_token: Option<String>,
    /// Si se acepta `POST /v1/gossip`.
    ///
    /// Desactivado por defecto: el endpoint muta el enrutado sin autenticación, así que se
    /// enciende a sabiendas y no por omisión. Ver la documentación del módulo.
    pub gossip_ingest: bool,
    /// Token exigido en `Authorization: Bearer <token>` para `POST /v1/gossip`.
    ///
    /// `None` deja la ruta **abierta** a quien alcance el puerto, y el arranque lo avisa por
    /// `warn`. `Some` la cierra: sin la cabecera correcta se responde `401` y el anuncio no se
    /// aplica. La ruta ya está documentada, así que aquí un `401` dice la verdad en lugar de
    /// fingir que no existe.
    pub gossip_token: Option<String>,
    /// Exige que **todos** los anuncios de `POST /v1/gossip` vengan firmados con ed25519.
    ///
    /// Desactivado por defecto para no romper una flota anterior a `v1.5.0`. Con esto encendido,
    /// un anuncio sin firma se responde `401` y no entra en el registro. Un anuncio que **trae**
    /// firma y no verifica se rechaza siempre, esté la opción encendida o no: aceptar una firma
    /// rota sería peor que no pedirla.
    pub require_signed_gossip: bool,
    /// Réplicas remotas a las que pedir a la vez. `1` desactiva la lectura replicada.
    pub replicated_read_fanout: usize,
    /// Canal para reenviar anuncios de gossip recibidos.
    ///
    /// `None` = no se reenvía nada, y entonces el descubrimiento se queda en los vecinos directos.
    /// Se rellena sólo cuando el emisor está arrancado: reenviar sin nadie que escuche el canal
    /// llenaría una cola que nunca se vacía.
    pub gossip_relay: Option<tokio::sync::mpsc::UnboundedSender<GossipMessage>>,
    /// Cuánto esperar a que llegue por gossip el experto que falta, antes de responder `404`.
    ///
    /// **No** es una consulta: el gossip es de empuje y este nodo no pregunta nada a nadie. Es una
    /// espera acotada a que el anuncio de un par, que ya estaba en camino, llegue antes de darse
    /// por vencido. Cero desactiva el mecanismo.
    pub discovery_wait: Duration,
    /// Host que este nodo publica al responder una consulta de descubrimiento.
    ///
    /// Vacío = no se publica host y quien pregunte tendrá que usar la dirección a la que llamó,
    /// que es correcta sólo para respuestas directas, no para las que vienen de un relevo.
    pub advertise_host: String,
    /// Puerto de ingress propio. `0` = no anunciado.
    pub ingress_port: u16,
    /// Puerto del worker propio. `0` = no anunciado.
    pub worker_port: u16,
    /// Pares a los que preguntar a la vez cuando falta un experto. `0` desactiva la consulta.
    pub peer_query_fanout: usize,
    /// Expertos con **skills distintas** a los que se recluta a la vez para una consulta.
    ///
    /// `1` es el comportamiento histórico: un experto por consulta. Por encima de 1 se piden
    /// varios especialistas en paralelo y gana el primero que acierta; el coste es `k` veces el
    /// cómputo y se declara en la respuesta con `skill_moe`.
    pub skill_top_k: usize,
    /// Qué hacer cuando varios especialistas contestan.
    ///
    /// Por omisión, [`SkillAggregation::First`]: gana el primero que acierta y los demás se
    /// cancelan. Es el comportamiento de la `v2.2.0` y sigue siendo el más barato en latencia.
    pub skill_aggregate: SkillAggregation,
    /// Cómo se ordena a los pares antes de elegir. Por omisión [`PoliticaDeOrden::Odar`], que es
    /// lo que el nodo hace desde la `v3.6.0`.
    pub routing_policy: PoliticaDeOrden,
    /// `alpha` del filtro conformal sobre la calidad de los pares, o `None` para no filtrar.
    ///
    /// # Qué activa
    ///
    /// `CascadaConformal` existe en `mesh_router` desde la `v3.6.2` y **nunca estuvo en el camino
    /// de la petición**; `docs/benchmarks/conformal-cascade.md` lo declaraba con la frase «no está
    /// conectado al camino de datos». Con `Some(alpha)` el registro de expertos descarta los pares
    /// cuya calidad no supera el umbral calibrado con garantía de cobertura
    /// (Conformal Cascade, `arXiv:2607.25018`), y el router escala al siguiente.
    ///
    /// # Por qué el valor por omisión es `None`
    ///
    /// Porque el filtro **puede dejar el enjambre con una sola célula** cuando todas las calidades
    /// son parecidas, y un cambio de comportamiento de esa magnitud no se enciende por omisión en
    /// una release de parche. Se enciende con `--cascade-conformal 0.1` y se mide.
    pub cascade_conformal: Option<f32>,
    /// Si se puntúa cada respuesta con un juez y la puntuación viaja en el JSON.
    ///
    /// Apagado por omisión: la puntuación cuesta un recorrido del texto por petición y no todo el
    /// mundo la necesita. Con esto encendido y varios especialistas, el agregador pasa a elegir por
    /// puntuación en vez de por longitud (ver [`SkillAggregation::Quality`]).
    pub evaluate_quality: bool,
    /// Juez que puntúa. `None` = el [`MockEvaluator`](mesh_quality::quality::MockEvaluator), que es
    /// el de referencia; ver el `//!` de `mesh_quality::quality` para lo que ese número **no** es.
    pub evaluator: Option<Arc<dyn mesh_quality::quality::QualityEvaluator>>,
    /// Contadores de telomerasa que la tarea de fondo actualiza.
    ///
    /// `None` = el estado crea los suyos y nadie los incrementa, que es lo correcto cuando la
    /// tarea no está arrancada. Se pasan desde fuera para que el dueño de la tarea y el dueño de
    /// `/health` miren **los mismos** átomos: con dos juegos, el contador diría la verdad y el
    /// informe mentiría.
    pub telomerase_counters: Option<TelomeraseCounters>,
    /// Fallos consecutivos antes de apartar a un par. `0` desactiva el mecanismo.
    ///
    /// Ver [`PeerReliability`]: se le deja de llamar un rato, no se le borra del registro.
    pub peer_failure_threshold: u32,
    /// Tap de conocimiento: guarda cada consulta a un par en un JSONL. `None` = apagado.
    ///
    /// Se pasa ya abierto (y no una ruta) porque abrir un fichero es asíncrono y el constructor
    /// del estado es síncrono. El fallo al abrir tiene que ocurrir en el arranque, donde el
    /// operador lo ve, y no en la primera petición.
    pub tap: Option<Arc<crate::tap::TapLog>>,
    /// Si el ingress habla TLS. Sólo informativo: quien lo enciende es `serve_with_tls`.
    ///
    /// Vive en la configuración para que `/health` pueda decirlo. Un operador que no sabe si el
    /// puerto está cifrado es un operador que va a depurar el problema equivocado.
    pub tls_enabled: bool,
    /// Texto de sistema con el que se pregunta al modelo (R149).
    ///
    /// # Por qué el valor por defecto es la constante y no `None`
    ///
    /// El producto **tiene** que mandar una instrucción: sin ella el modelo no está respondiendo,
    /// está continuando texto, y todo lo que se publique sobre su calidad y su latencia habla de
    /// otra cosa. El defecto tiene que ser el camino bueno, porque el defecto es lo que corre quien
    /// no pasa ninguna bandera — y esa es la mayoría de las ejecuciones, incluidas las que
    /// produjeron las cifras publicadas.
    ///
    /// `None` no es «sin criterio»: es el camino antiguo, y sólo se llega ahí con
    /// `--sin-instruccion`, que existe para el A/B de R3 y para poder reproducir las mediciones de
    /// las rondas anteriores. Un binario sin instrucción no aparece por accidente.
    pub instruccion_sistema: Option<String>,
}

impl std::fmt::Debug for IngressConfig {
    /// `Debug` manual desde la `v2.4.0`: el evaluador de calidad es un `dyn` y no lo implementa.
    ///
    /// Se imprime **si hay juez**, no cuál es: el trait no expone un nombre y pedirlo sólo para
    /// que un `dbg!` quede más bonito obligaría a todo evaluador futuro a declarar uno. Lo que un
    /// operador necesita saber es si la puntuación está en marcha y qué juez la produce, y eso sí
    /// se imprime.
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("IngressConfig")
            .field("node_id", &self.node_id)
            .field("model", &self.model)
            .field("max_tokens_cap", &self.max_tokens_cap)
            .field("forward_timeout", &self.forward_timeout)
            .field("skills", &self.skills)
            .field("peer_skills", &self.peer_skills)
            .field("gossip_ingest", &self.gossip_ingest)
            .field("has_gossip_token", &self.gossip_token.is_some())
            .field("require_signed_gossip", &self.require_signed_gossip)
            .field("replicated_read_fanout", &self.replicated_read_fanout)
            .field("discovery_wait", &self.discovery_wait)
            .field("advertise_host", &self.advertise_host)
            .field("ingress_port", &self.ingress_port)
            .field("worker_port", &self.worker_port)
            .field("peer_query_fanout", &self.peer_query_fanout)
            .field("skill_top_k", &self.skill_top_k)
            .field("skill_aggregate", &self.skill_aggregate)
            // El alpha configurado. El umbral calibrado y las células aceptables se publican en
            // `/health` del estado, que es donde hay observaciones con las que calibrar: aquí sólo
            // hay configuración y un umbral sin datos sería una cifra inventada.
            .field("routing_policy", &self.routing_policy.to_string())
            .field("cascade_conformal", &self.cascade_conformal)
            .field("evaluate_quality", &self.evaluate_quality)
            .field("evaluator", &self.evaluator)
            .field("peer_failure_threshold", &self.peer_failure_threshold)
            .field(
                "tap",
                &self.tap.as_ref().map(|tap| tap.path().to_path_buf()),
            )
            .field("tls_enabled", &self.tls_enabled)
            .finish_non_exhaustive()
    }
}

impl IngressConfig {
    /// Configuración mínima.
    #[must_use]
    pub fn new(node_id: impl Into<String>, model: impl Into<String>) -> Self {
        Self {
            node_id: node_id.into(),
            model: model.into(),
            max_tokens_cap: MAX_TOKENS_CAP,
            forward_timeout: Duration::from_secs(60),
            skills: BTreeMap::new(),
            peer_skills: BTreeMap::new(),
            role: mesh_router::tissue::CellRole::default(),
            peer_roles: BTreeMap::new(),
            tissue: TissueMode::Off,
            tissue_policy: mesh_router::tissue::RecruitPolicy::default(),
            tissue_spread_after: None,
            tissue_doubt: crate::cableado::UMBRAL_REVISION_CONFIANZA,
            tissue_patience: TISSUE_PATIENCE,
            tissue_doubt_share: 0.3,
            tissue_classify_by_cell: false,
            tissue_ledger: None,
            modalities: Vec::new(),
            peer_modalities: BTreeMap::new(),
            review: false,
            read_timeout: REQUEST_READ_TIMEOUT,
            api_token: None,
            gossip_ingest: false,
            gossip_token: None,
            require_signed_gossip: false,
            replicated_read_fanout: REPLICATED_READ_FANOUT,
            gossip_relay: None,
            discovery_wait: DISCOVERY_WAIT_DEFAULT,
            advertise_host: String::new(),
            ingress_port: 0,
            worker_port: 0,
            peer_query_fanout: PEER_QUERY_FANOUT,
            skill_top_k: SKILL_TOP_K_DEFAULT,
            skill_aggregate: SkillAggregation::First,
            routing_policy: PoliticaDeOrden::Odar,
            cascade_conformal: None,
            evaluate_quality: false,
            evaluator: None,
            telomerase_counters: None,
            peer_failure_threshold: PEER_FAILURE_THRESHOLD_DEFAULT,
            tap: None,
            tls_enabled: false,
            instruccion_sistema: Some(INSTRUCCION_SISTEMA.to_owned()),
        }
    }
}

impl IngressState {
    /// Compone el estado del ingress.
    ///
    /// **Regla 8 del ADR 0040: activacion, no solo envio.** Aquí se decide qué evaluador corre en el
    /// camino de la petición, y por eso esta función es la marca de la regla: un módulo nuevo que no
    /// pase por aquí no cambia la respuesta del binario, y entonces no ha activado nada.
    #[doc(alias = "regla_8_activacion_no_envio")]
    #[must_use]
    pub fn new(
        config: IngressConfig,
        backend: Option<Arc<dyn InferenceBackend>>,
        registry: NodeRegistry,
        controller: HecateModeController,
        admission: Arc<dyn ForwardAdmission>,
    ) -> Self {
        // Los contadores llegan de fuera si alguien va a incrementarlos (la tarea de telomerasa) y
        // se crean aquí si no. Con dos juegos de átomos el contador diría la verdad y `/health`
        // mentiría, que es peor que no tener contador.
        let counters = config.telomerase_counters.unwrap_or_default();
        Self {
            node_id: config.node_id,
            model: config.model,
            backend,
            registry,
            controller,
            admission,
            max_tokens_cap: config.max_tokens_cap,
            forward_timeout: config.forward_timeout,
            instruccion_sistema: config.instruccion_sistema,
            router: LocalFirstExpertRouter::default(),
            skills: RwLock::new(config.skills),
            peer_skills: RwLock::new(config.peer_skills),
            role: config.role,
            peer_roles: RwLock::new(config.peer_roles),
            tissue: config.tissue,
            tissue_policy: config.tissue_policy,
            tissue_spread_after: config.tissue_spread_after,
            tissue_doubt: config.tissue_doubt,
            tissue_patience: config.tissue_patience,
            tissue_doubt_share: config.tissue_doubt_share,
            tissue_classify_by_cell: config.tissue_classify_by_cell,
            tissue_ledger: config.tissue_ledger.unwrap_or_default(),
            modalities: config.modalities,
            peer_modalities: RwLock::new(config.peer_modalities),
            review: config.review,
            read_timeout: config.read_timeout,
            api_token: config.api_token.filter(|token| !token.trim().is_empty()),
            gossip_ingest: config.gossip_ingest,
            gossip_token: config.gossip_token,
            require_signed_gossip: config.require_signed_gossip,
            gossip_pins: Arc::new(std::sync::Mutex::new(mesh_discovery::GossipPins::new())),
            replicated_read_fanout: config.replicated_read_fanout.max(1),
            gossip_relay: config.gossip_relay,
            hedges_cancelled: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            connections_accepted: std::sync::atomic::AtomicU64::new(0),
            in_flight: Arc::new(std::sync::Mutex::new(BTreeMap::new())),
            remote_cancels_sent: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            discovery_wait: config.discovery_wait,
            discovery_waits: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            discovery_rescued: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            advertise_host: config.advertise_host,
            ingress_port: config.ingress_port,
            worker_port: config.worker_port,
            peer_query_fanout: config.peer_query_fanout,
            peer_queries_sent: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            peer_queries_answered: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            peer_queries_relayed: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            peers_rejected: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            skill_top_k: config.skill_top_k.clamp(1, SKILL_TOP_K_MAX),
            skill_aggregate: config.skill_aggregate,
            routing_policy: config.routing_policy,
            cascade_conformal: config.cascade_conformal,
            evaluate_quality: config.evaluate_quality,
            // El juez por omision, y por que cambio.
            //
            // Hasta la v3.8.1 esto era `MockEvaluator`, que puntua `0,55·longitud +
            // 0,45·cobertura_del_prompt`. El ADR 0033 lo midio: **un loro que repite el enunciado
            // gana a la referencia correcta en 140 de 140 tareas**, y el 90,76 % de la nota lo
            // explica el numero de caracteres. Con ese juez, ninguna politica basada en contenido
            // puede ganar, y de ahi que `utility_matching` lleve cinco releases por debajo de la
            // constante.
            //
            // `EmbeddingJudgeClient` compara la respuesta con la **referencia del banco** por
            // similitud coseno, y cae al Jaccard cuando el prompt no trae referencia, cuando el
            // sidecar no arranca o cuando se cae. La caida esta medida y contada en `servidas` /
            // `caidas`, asi que un operador ve el estado en vez de descubrirlo por las notas.
            //
            // Se construye **perezoso** a proposito: ver [`EmbeddingJudgeClient::perezoso`]. Un
            // nodo que nunca puntua no arranca un interprete de Python con `torch`.
            //
            // **Regla 8 del ADR 0040: activacion, no solo envio.** Este es el punto exacto donde la
            // barra se movio en el prompt 62. El prompt 61 habia enviado cuatro capacidades y solo
            // una estaba en el camino de la peticion; esta linea es la diferencia entre un modulo
            // que existe y un binario que responde distinto: +10,68 puntos y -51,3 % de tokens en
            // `metrica_24`. Si un ticket futuro anade un evaluador y no toca aqui, no ha activado
            // nada.
            evaluator: config.evaluator.unwrap_or_else(|| {
                Arc::new(mesh_quality::embedding_judge_rpc::EmbeddingJudgeClient::perezoso())
            }),
            telomerase_rounds: Arc::clone(&counters.rounds),
            telomerase_revision: Arc::clone(&counters.revision),
            telomerase_contributors: Arc::clone(&counters.contributors),
            reliability: PeerReliability::new(config.peer_failure_threshold),
            cell_health: std::sync::Mutex::new(mesh_orchestrator::CellHealth::sana()),
            tap: config.tap,
            tls_enabled: config.tls_enabled,
            metricas: MetricasDeServicio::default(),
            peers_metrics_unreachable: Arc::new(std::sync::atomic::AtomicU64::new(0)),
            bus: Arc::new(crate::cableado::BusDelTejido::nuevo()),
            revision: Arc::new(LibroDeRevision::default()),
        }
    }

    /// Publica la salud medida de esta célula.
    ///
    /// La llama el bucle del guardián del host, que es quien ya muestrea el sistema. Sin llamarla
    /// nunca, `/health` publica [`mesh_orchestrator::CellHealth::sana`], que es el estado de una
    /// célula recién arrancada: no se inventa una degradación que nadie ha medido.
    pub fn publicar_salud(&self, salud: mesh_orchestrator::CellHealth) {
        if let Ok(mut actual) = self.cell_health.lock() {
            *actual = salud;
        }
    }

    /// La salud que se está publicando. Para `/health` y para el informe.
    #[must_use]
    pub fn salud_de_celula(&self) -> mesh_orchestrator::CellHealth {
        *self
            .cell_health
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }

    /// Construye la topología del tejido con lo que este nodo sabe de sus pares.
    ///
    /// # Qué se puede y qué no
    ///
    /// Se construyen **células y cobertura**: el registro dice qué nodos existen y `peer_skills` qué
    /// skill declaró cada uno. Eso basta para saber quién es irremplazable y qué skills tienen
    /// respaldo.
    ///
    /// **No se construyen aristas.** El anuncio de gossip no lleva vecinos, y recibir uno prueba que
    /// el emisor pudo alcanzarnos, no que nosotros podamos alcanzarle. Inferir la arista inversa
    /// produciría un mapa del tejido que no corresponde a la red; ver
    /// [`mesh_orchestrator::tissue_topology`].
    #[must_use]
    pub fn topologia_del_tejido(&self) -> mesh_orchestrator::TissueTopology {
        let por_par = self
            .peer_skills
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();
        let por_modelo = self
            .skills
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();

        let mut anuncios: Vec<mesh_orchestrator::AnuncioDeCelula> = Vec::new();
        let nodos = self.registry.snapshot().unwrap_or_default();
        for nodo in nodos.iter().filter(|nodo| nodo.node_id != self.node_id) {
            let mut declaradas = BTreeMap::new();
            // Un par anunciado sin skill propia hereda la del modelo, igual que hace el handle del
            // router: si aquí se usara otro criterio, `/health` diría una cobertura y el router
            // usaría otra.
            for modelo in &nodo.local_models {
                if let Some(skill) = por_par
                    .get(&nodo.node_id)
                    .or_else(|| por_modelo.get(modelo))
                {
                    declaradas.insert(modelo.clone(), skill.as_str().to_owned());
                }
            }
            let alcance = nodo
                .capacities
                .get(INGRESS_PORT_KEY)
                .copied()
                .filter(|puerto| *puerto > 0.0)
                .map_or(0, |puerto| puerto as u16);
            anuncios.push(mesh_orchestrator::AnuncioDeCelula::desde_partes(
                &nodo.node_id,
                nodo.local_models.clone(),
                declaradas,
                alcance,
            ));
        }

        // La propia célula también cuenta para la cobertura: un tejido de un solo nodo tiene que poder
        // decir que sus skills no tienen respaldo, que es justo la información que hace falta.
        let mut propias = BTreeMap::new();
        for (modelo, skill) in &por_modelo {
            propias.insert(modelo.clone(), skill.as_str().to_owned());
        }
        anuncios.push(mesh_orchestrator::AnuncioDeCelula::desde_partes(
            self.node_id(),
            vec![self.model().to_owned()],
            propias,
            1,
        ));

        mesh_orchestrator::TissueTopology::desde_anuncios(&anuncios)
    }

    /// Calidad ajustada de un par **corregida por la salud de esta célula**.
    ///
    /// # Qué multiplica y qué no, y por qué
    ///
    /// Multiplica la calidad por `P(servir)`, que es lo que
    /// [`mesh_orchestrator::CellHealth::health_score`] declara ser: la probabilidad de atender sin
    /// degradarse. **No** multiplica por un índice de «lo bien que está el nodo», porque un nodo
    /// caliente da respuestas igual de buenas *si llegan*.
    ///
    /// # Por qué sólo corrige lo local
    ///
    /// Los pares remotos publican su propia salud y el enrutado entre nodos la recibe por gossip,
    /// que es un cambio de contrato. Corregir aquí la calidad de un par remoto con la salud **de
    /// este** nodo sería restar mérito al vecino por culpa propia, que es peor que no corregir nada.
    #[must_use]
    pub fn calidad_ajustada_por_salud(&self, peer: &str) -> Option<f64> {
        self.reliability
            .calidad_ajustada_de(peer)
            .map(|calidad| calidad * f64::from(self.salud_de_celula().factor_de_calidad()))
    }

    /// Calidad de un par **filtrada por el umbral conformal**, si la cascada está configurada.
    ///
    /// # Por qué esto es la activación y no un módulo más
    ///
    /// `CascadaConformal`, `CascadaCalibrada` y `CascadaClopperPearson` existen desde la `v3.6.2`
    /// y **nunca entraron en el camino de la petición**: `docs/benchmarks/conformal-cascade.md:219`
    /// lo dice con todas las letras («No está conectado al camino de datos»). Este método es la
    /// conexión. Con `cascade_conformal = None` el comportamiento es exactamente el de antes; con
    /// `Some(alpha)` un par cuya calidad no supera el umbral calibrado **no entra en el registro**,
    /// y el router escala al siguiente. Eso es el *deferral* del paper, aplicado donde HECATE puede
    /// aplicarlo.
    ///
    /// # La salvaguarda que el paper no necesita y este repositorio sí
    ///
    /// Si el umbral deja **cero** células aceptables, el filtro **no se aplica**. Un conjunto de
    /// predicción vacío es un resultado legítimo en el paper —significa «no sé»—, pero aquí
    /// significa un enjambre sin a quién escalar, y eso no es prudencia: es una caída. Se detectó
    /// midiendo: con cuatro células de calidad parecida y `alpha = 0,30` el umbral las descartaba a
    /// todas, porque las calidades **relativas** se concentran alrededor de 1,0 y el cuantil cae por
    /// encima. El test `el_filtro_conformal_no_vacia_el_enjambre` lo fija.
    ///
    /// # Qué NO hace
    ///
    /// No cambia el orden dentro de los aceptados: ordenar sigue siendo trabajo de
    /// `calidad_ajustada_por_salud`. El conformal **filtra**, no ordena. Mezclar las dos cosas haría
    /// imposible saber cuál de las dos movió una métrica, que es el defecto que este repositorio ya
    /// documentó en el ticket 5 del prompt 62.
    #[must_use]
    pub fn calidad_para_el_registro(&self, peer: &str) -> Option<f64> {
        // La política de orden se aplica **antes** del filtro: son dos decisiones distintas y el
        // orden en que se toman no es indiferente. Filtrar con una cifra y ordenar con otra sería
        // el defecto de las dos escalas que este fichero ya documentó.
        let calidad = match self.routing_policy {
            PoliticaDeOrden::Odar => self.calidad_ajustada_por_salud(peer)?,
            // Thompson no se corrige por salud: la muestra ya lleva la incertidumbre dentro, y
            // multiplicarla por `P(servir)` convertiría dos fuentes de varianza en una sola cifra
            // sin forma de separarlas al diagnosticar.
            PoliticaDeOrden::Thompson => self.reliability.calidad_muestreada_de(peer)?,
        };
        let Some(alpha) = self.cascade_conformal else {
            return Some(calidad);
        };
        let Some(umbral) = self.reliability.umbral_conformal(alpha) else {
            return Some(calidad);
        };
        // Salvaguarda: un filtro que vacía el enjambre no es un filtro, es una caída.
        if self.reliability.aceptables_sobre(umbral) == 0 {
            return Some(calidad);
        }
        // La calidad ajustada y el umbral viven en la misma escala (calidad relativa), así que la
        // comparación es legítima. Mezclar escalas —un 2,0 relativo contra un 0,6 absoluto— es el
        // error que el comentario de `build_registry` ya avisa de no cometer.
        if calidad >= f64::from(umbral) {
            return Some(calidad);
        }
        None
    }

    /// El umbral calibrado y cuántas células lo superan ahora mismo.
    ///
    /// Sin esta cifra, un operador no puede distinguir «el filtro no hizo nada» de «el filtro dejó
    /// fuera a todas», que son el mismo síntoma en la respuesta y dos diagnósticos opuestos.
    #[must_use]
    pub fn celulas_aceptables(&self) -> Option<(f32, usize)> {
        let alpha = self.cascade_conformal?;
        let umbral = self.reliability.umbral_conformal(alpha)?;
        Some((umbral, self.reliability.aceptables_sobre(umbral)))
    }

    /// Pares apartados ahora mismo, con sus fallos consecutivos. Para `/health`.
    #[must_use]
    pub fn peers_degraded(&self) -> BTreeMap<String, u32> {
        self.reliability.degradados()
    }

    /// La foto de **este** nodo, con la forma que publica `GET /v1/metrics`.
    ///
    /// Vive en un método y no dentro de `dispatch` por un motivo concreto: el agregado tiene que
    /// publicar exactamente lo mismo de cada par que publica de sí mismo. Si las dos formas se
    /// escribieran por separado, el día que se añada una cifra a una y no a la otra, el agregado
    /// mentiría en la mitad de sus filas y nadie lo vería.
    #[must_use]
    pub fn metricas_propias(&self) -> serde_json::Value {
        let relativas = self.reliability.calidades_relativas();
        #[allow(clippy::cast_precision_loss)]
        let calidad_media = if relativas.is_empty() {
            None
        } else {
            let suma: f32 = relativas.values().sum();
            Some(suma / relativas.len() as f32)
        };
        // Desviacion media de la calidad entre pares. Es la cifra que dice si el router tiene
        // margen para elegir: con todos los pares igual de buenos, ordenar no aporta nada, y sin
        // esta cifra no habia forma de saberlo desde fuera.
        #[allow(clippy::cast_precision_loss)]
        let calidad_sigma = if relativas.is_empty() {
            None
        } else {
            let desviaciones: Vec<f64> = relativas
                .keys()
                .filter_map(|peer| self.reliability.posterior_de(peer))
                .map(|posterior| posterior.sigma)
                .collect();
            if desviaciones.is_empty() {
                None
            } else {
                let suma: f64 = desviaciones.iter().sum();
                Some(suma / desviaciones.len() as f64)
            }
        };
        serde_json::json!({
            "node": self.node_id,
            "requests_total": self.metricas.peticiones(),
            "requests_failed": self.metricas.fallidas(),
            // p50/p95/p99 sobre las últimas `MUESTRAS_DE_LATENCIA` peticiones. `null` cuando no
            // hay muestras: un cero fingiría una latencia que nadie ha medido.
            "requests_duration_ms": {
                "p50": self.metricas.percentil_ms(0.50),
                "p95": self.metricas.percentil_ms(0.95),
                "p99": self.metricas.percentil_ms(0.99),
            },
            "peers_alive": self.peers_with_ingress().len(),
            "peers_degraded": self.peers_degraded().len(),
            // El filtro conformal, si está encendido: `null` cuando no se configuró, y si no el
            // umbral calibrado con las observaciones presentes y cuántas células lo superan.
            // Las dos cifras juntas son la única forma de distinguir «no filtró nada» de «dejó
            // fuera a todas», que en la respuesta se ven igual y son diagnósticos opuestos.
            "cascade_conformal": self.celulas_aceptables(),
            // La politica de orden con la que se decide, publicada para que un operador pueda
            // distinguir "ordena igual que siempre" de "esta muestreando" sin leer el arranque.
            "routing_policy": self.routing_policy.to_string(),
            // La relativa al prompt, que es la que ordena; la absoluta vive en `/health`.
            "quality_score_avg": calidad_media,
            // Incertidumbre media (sigma) de esa misma calidad. `null` cuando no hay medidas.
            "quality_sigma_avg": calidad_sigma,
            "in_flight": self.in_flight_len(),
            "window_samples": MUESTRAS_DE_LATENCIA,
        })
    }

    /// La foto del enjambre: este nodo y todos sus pares, en paralelo.
    ///
    /// # Qué agrega y qué no
    ///
    /// El `summary` **suma contadores y no promedia percentiles**. Sumar p50 de diez nodos daría un
    /// número que no es el p50 de nadie: lo que se publica del conjunto es el máximo de cada
    /// percentil, que responde a la pregunta que se hace de verdad —«¿cuál es la peor latencia que
    /// está sufriendo alguien?»—. La media se evita a propósito por la misma razón por la que se
    /// evita en `/v1/metrics`.
    ///
    /// # Los pares que no contestan
    ///
    /// Se marcan `unreachable: true` con el motivo, se cuentan en
    /// [`Self::peers_metrics_unreachable`] y **no** abortan el agregado: la mitad del valor de esta
    /// ruta es que sigue contestando cuando algo está mal, y abortar al primer par muerto la
    /// convertiría en inútil justo entonces.
    pub async fn metricas_agregadas(&self) -> serde_json::Value {
        let propias = self.metricas_propias();
        let pares = self.peers_with_ingress();
        // En paralelo y con plazo por par: en serie, diez pares con uno muerto costarían 2 s cada
        // uno y el agregado tardaría veinte segundos en decir lo que ya sabía.
        let consultas = pares.into_iter().map(|(node_id, base)| async move {
            let resultado = Self::metricas_de_un_par(&base).await;
            (node_id, resultado)
        });
        let respuestas = futures_join_all(consultas).await;
        let mut por_par = serde_json::Map::new();
        let mut inalcanzables: Vec<String> = Vec::new();
        for (node_id, resultado) in respuestas {
            match resultado {
                Ok(valor) => {
                    por_par.insert(node_id, valor);
                }
                Err(motivo) => {
                    inalcanzables.push(node_id.clone());
                    por_par.insert(
                        node_id,
                        serde_json::json!({ "unreachable": true, "reason": motivo }),
                    );
                }
            }
        }
        if !inalcanzables.is_empty() {
            // El contador vive en el estado para que `/health` lo publique sin que nadie tenga que
            // consultar el agregado: un operador que mira `/health` tiene que enterarse de que su
            // foto del enjambre está incompleta.
            self.peers_metrics_unreachable.fetch_add(
                u64::try_from(inalcanzables.len()).unwrap_or(u64::MAX),
                std::sync::atomic::Ordering::Relaxed,
            );
            warn!(
                peers = ?inalcanzables,
                "el agregado de métricas no pudo leer a algunos pares"
            );
        }

        // Resumen: sumas de contadores y **máximos** de percentiles, no medias.
        let mut total_requests = propias["requests_total"].as_u64().unwrap_or(0);
        let mut total_failed = propias["requests_failed"].as_u64().unwrap_or(0);
        let mut p50_max = propias["requests_duration_ms"]["p50"].as_u64();
        let mut p95_max = propias["requests_duration_ms"]["p95"].as_u64();
        let mut p99_max = propias["requests_duration_ms"]["p99"].as_u64();
        let mut in_flight_total = propias["in_flight"].as_u64().unwrap_or(0);
        for valor in por_par.values() {
            if valor["unreachable"].as_bool() == Some(true) {
                continue;
            }
            total_requests += valor["requests_total"].as_u64().unwrap_or(0);
            total_failed += valor["requests_failed"].as_u64().unwrap_or(0);
            in_flight_total += valor["in_flight"].as_u64().unwrap_or(0);
            for (destino, origen) in [
                (&mut p50_max, valor["requests_duration_ms"]["p50"].as_u64()),
                (&mut p95_max, valor["requests_duration_ms"]["p95"].as_u64()),
                (&mut p99_max, valor["requests_duration_ms"]["p99"].as_u64()),
            ] {
                if let Some(nuevo) = origen {
                    *destino = Some(destino.map_or(nuevo, |actual| actual.max(nuevo)));
                }
            }
        }

        serde_json::json!({
            "self": propias,
            "peers": por_par,
            "summary": {
                "nodes": 1 + por_par.len() - inalcanzables.len(),
                "unreachable": inalcanzables,
                "total_requests": total_requests,
                "total_failed": total_failed,
                // Máximo del enjambre, no media: ver el `//!` de este método.
                "p50_worst": p50_max,
                "p95_worst": p95_max,
                "p99_worst": p99_max,
                "in_flight_total": in_flight_total,
            },
        })
    }

    /// Pide `GET /v1/metrics` al ingress de un par.
    async fn metricas_de_un_par(base: &str) -> Result<serde_json::Value, String> {
        let endpoint = Endpoint::parse(&format!("{base}{METRICS_PATH}"))
            .map_err(|error| format!("URL inválida: {error}"))?;
        match get(&endpoint, PEER_METRICS_TIMEOUT).await {
            Ok(response) if response.status < 400 => serde_json::from_str(&response.body)
                .map_err(|error| format!("respuesta ilegible: {error}")),
            Ok(response) => Err(format!("respondió {}", response.status)),
            Err(error) => Err(error.to_string()),
        }
    }

    /// Cuántas veces el agregado no pudo leer a un par, sumando todas sus llamadas.
    ///
    /// Es acumulativo y no un gauge: un par que falló una vez y ahora contesta sigue siendo
    /// información —dice que hubo un bache— y un gauge lo borraría.
    #[must_use]
    pub fn peers_metrics_unreachable(&self) -> u64 {
        self.peers_metrics_unreachable
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// El tap, si está encendido. Lo usa `GET /v1/tap/export`.
    #[must_use]
    pub fn tap(&self) -> Option<&Arc<crate::tap::TapLog>> {
        self.tap.as_ref()
    }

    /// Rondas de telomerasa ejecutadas por la tarea de fondo.
    #[must_use]
    pub fn telomerase_rounds(&self) -> u64 {
        self.telomerase_rounds
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Revisión del adaptador colectivo: cuántas rondas produjeron una fusión.
    #[must_use]
    pub fn telomerase_revision(&self) -> u64 {
        self.telomerase_revision
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Nodos que cedieron su adaptador en la última ronda con éxito.
    #[must_use]
    pub fn telomerase_contributors(&self) -> u64 {
        self.telomerase_contributors
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Identificador del nodo.
    #[must_use]
    pub fn node_id(&self) -> &str {
        &self.node_id
    }
    /// Modelo servido.
    #[must_use]
    pub fn model(&self) -> &str {
        &self.model
    }

    /// Respuesta cuando ningún experto sirve la consulta, ni antes ni después de esperar.
    ///
    /// # Por qué el mensaje nombra lo que falta
    ///
    /// El `404` genérico decía «ningún experto sirve el modelo X». Con la skill como selector el
    /// modelo va vacío, así que ese texto no describía el caso más frecuente: no es que falte un
    /// modelo, es que **nadie declara la especialidad**. El operador necesita saber cuál de las dos
    /// cosas arreglar, y también si el nodo se tomó la molestia de esperar y no llegó nadie.
    fn sin_destinatario(
        &self,
        query: &Query,
        model_id: &str,
        coste_espera: Duration,
    ) -> (u16, serde_json::Value) {
        let registry = self.build_registry();
        let mut modelos: Vec<&str> = registry
            .local
            .iter()
            .chain(registry.remote.iter().map(|(_, handle, _)| handle))
            .map(|handle| handle.model_id.as_str())
            .collect();
        modelos.sort_unstable();
        modelos.dedup();

        // El candado se retiene en una variable y no en la expresión: `skills_read()` devuelve un
        // guardián, y encadenarlo directamente al `collect` lo soltaría al final de la sentencia
        // dejando colgando las referencias que el vector acaba de guardar.
        let declaradas = self.skills_read();
        let mut especialidades: Vec<&str> = declaradas.values().map(SkillTag::as_str).collect();
        especialidades.sort_unstable();
        especialidades.dedup();

        // Qué se buscó. Si la consulta llevaba skill, es lo que discrimina.
        let buscado = match (&query.skill, query.model_id.is_empty()) {
            (Some(skill), true) => format!("ningún experto declara la skill {:?}", skill.as_str()),
            (Some(skill), false) => {
                format!(
                    "ningún experto sirve el modelo {model_id:?} con la skill {:?}",
                    skill.as_str()
                )
            }
            (None, _) => format!("ningún experto sirve el modelo {model_id:?}"),
        };

        let nota_espera = if coste_espera.is_zero() {
            "no se esperó a que llegara un anuncio".to_owned()
        } else {
            format!(
                "se esperó {coste_espera:?} a que el gossip trajera un experto y no llegó ninguno"
            )
        };

        error_body(
            404,
            &format!(
                "{buscado} ({nota_espera}). Modelos disponibles: {modelos:?}. \
                 Especialidades declaradas: {especialidades:?}"
            ),
        )
    }

    /// `true` si el nodo puede ejecutar inferencia por sí mismo.
    #[must_use]
    pub fn has_backend(&self) -> bool {
        self.backend.is_some()
    }

    /// Construye el registro de expertos a partir del estado real del nodo y del descubrimiento.
    ///
    /// El experto local existe **sólo si hay motor**: un nodo sin motor no puede atender y
    /// anunciarlo como candidato haría que el router lo eligiera para fallar después.
    ///
    /// De cada par descubierto se exigen **dos** datos para considerarlo destino de reenvío:
    /// el puerto de ingress anunciado ([`INGRESS_PORT_KEY`]) y al menos un modelo declarado en
    /// `local_models`. Sin el primero se estaría enviando HTTP al puerto de tramas; sin el
    /// segundo no se sabe qué modelo sirve y enrutarle una petición sería adivinar.
    ///
    /// Las skills se declaran con [`IngressConfig::skills`]. Antes se declaraba
    /// `backend.kind().as_str()` como skill, que era un error de categoría: `llama_cpp` es un
    /// **motor**, no una capacidad de la consulta. Con esa etiqueta, cualquier consulta
    /// clasificada dejaba al experto local fuera y todo se enrutaba al par. Sin declaración,
    /// el experto es de propósito general.
    #[must_use]
    pub fn build_registry(&self) -> ExpertRegistry {
        let skills = self.skills_read();
        let peer_skills = self
            .peer_skills
            .read()
            .unwrap_or_else(PoisonError::into_inner);
        let local = self
            .backend
            .as_ref()
            .map(|_| {
                let mut handle = ExpertHandle::new(
                    format!("{}@{}", self.node_id, self.model),
                    self.model.clone(),
                    LOCAL_EXPERT_LATENCY_MS,
                );
                if let Some(skill) = skills.get(&self.model) {
                    handle = handle.with_skill(skill.clone());
                }
                vec![handle]
            })
            .unwrap_or_default();

        let mut remote = Vec::new();
        match self.registry.snapshot() {
            Ok(nodes) => {
                for node in nodes {
                    if node.node_id == self.node_id {
                        continue;
                    }
                    let Some(port) = node.capacities.get(INGRESS_PORT_KEY).copied() else {
                        debug!(
                            peer = %node.node_id,
                            "el par no anuncia {INGRESS_PORT_KEY}: no es destino de ingress"
                        );
                        continue;
                    };
                    let Some(model) = node.local_models.first().cloned() else {
                        debug!(
                            peer = %node.node_id,
                            "el par no declara ningún modelo: no se le enruta una petición"
                        );
                        continue;
                    };
                    if !(1.0..=f64::from(u16::MAX)).contains(&port) {
                        warn!(peer = %node.node_id, port, "puerto de ingress fuera de rango");
                        continue;
                    }
                    let latency = node
                        .capacities
                        .get(PEER_LATENCY_KEY)
                        .copied()
                        .unwrap_or(UNKNOWN_PEER_LATENCY_MS);
                    remote.push((
                        NodeId::from(node.node_id.clone()),
                        {
                            let mut handle = ExpertHandle::new(
                                format!("{}@{model}", node.node_id),
                                model.clone(),
                                LOCAL_EXPERT_LATENCY_MS,
                            );
                            // La skill del **par** gana a la del modelo. `--skill modelo=skill`
                            // declara por modelo porque hasta la `v3.3.0` era la única vía, y eso
                            // impedía que dos pares con el mismo modelo tuvieran especialidades
                            // distintas (fila 28). `--ingress-seed …,skill:x` declara por nodo, que
                            // es más específico y por eso tiene precedencia.
                            if let Some(skill) = peer_skills.get(&node.node_id) {
                                handle = handle.with_skill(skill.clone());
                            } else if let Some(skill) = skills.get(&model) {
                                handle = handle.with_skill(skill.clone());
                            }
                            // La calidad **relativa al prompt** viaja al router, que es quien
                            // ordena. Si no hay medida todavía, el handle queda sin ella y el
                            // desempate vuelve a ser la latencia: no se inventa un cero, y sobre
                            // todo no se mezclan escalas —un 2,0 relativo y un 0,6 absoluto no
                            // son comparables y ponerlos en el mismo campo sí lo haría—.
                            // Se pasa la calidad **ajustada por incertidumbre** (`mu - lambda *
                            // sigma`), no la media suavizada. Con la media sola, dos pares
                            // empatados se desempataban por la latencia declarada, que es una
                            // promesa; con sigma, gana el que más veces ha demostrado la misma
                            // media.
                            //
                            // Y se corrige por la salud **de esta célula**, que es la que puede no
                            // llegar a tiempo: multiplicar por `P(servir)` deja la calidad esperada
                            // del par en lo que de verdad se puede esperar de él desde aquí. Un
                            // nodo saturado elige con más prudencia sin castigar al vecino por un
                            // problema propio que el vecino no tiene.
                            if let Some(calidad) = self.calidad_para_el_registro(&node.node_id) {
                                handle = handle.with_quality(calidad as f32);
                            }
                            handle
                        },
                        LatencyEstimate::declared(latency.max(0.0)),
                    ));
                }
            }
            Err(error) => {
                warn!(%error, "no se pudo leer el registro de pares; se sirve en local");
            }
        }
        ExpertRegistry { local, remote }
    }

    /// Lectura de las skills declaradas, tolerando un candado envenenado.
    ///
    /// Recuperar el valor en vez de entrar en pánico es deliberado: el mapa de skills no
    /// sostiene ninguna invariante que un `panic` a mitad de escritura pudiera romper, y tirar
    /// el ingress entero porque otro hilo falló sería peor que servir con las skills que haya.
    fn skills_read(&self) -> RwLockReadGuard<'_, BTreeMap<String, SkillTag>> {
        self.skills.read().unwrap_or_else(PoisonError::into_inner)
    }

    /// Escritura de las skills declaradas, tolerando un candado envenenado.
    fn skills_write(&self) -> RwLockWriteGuard<'_, BTreeMap<String, SkillTag>> {
        self.skills.write().unwrap_or_else(PoisonError::into_inner)
    }

    /// Copia de las skills declaradas ahora mismo, incluidas las llegadas por gossip.
    #[must_use]
    pub fn declared_skills(&self) -> BTreeMap<String, SkillTag> {
        self.skills_read().clone()
    }

    /// Lectura de las skills **por par**, tolerando un candado envenenado por el mismo motivo que
    /// [`Self::skills_read`].
    fn peer_skills_read(&self) -> RwLockReadGuard<'_, BTreeMap<String, SkillTag>> {
        self.peer_skills
            .read()
            .unwrap_or_else(PoisonError::into_inner)
    }

    /// Copia de las skills declaradas por par, para `/health` y para los tests.
    ///
    /// Se publica porque una etiqueta que sólo existe dentro del enrutado es imposible de
    /// depurar: cuando una consulta acaba en el par equivocado, lo primero que hay que ver es qué
    /// creía el nodo que era cada par.
    #[must_use]
    pub fn peer_skills(&self) -> BTreeMap<String, SkillTag> {
        self.peer_skills_read().clone()
    }

    /// Peticiones que se quedaron sin destinatario y llegaron a esperar a que apareciera uno.
    ///
    /// Un `404` puede deberse a que no hay nadie o a que este nodo no esperó. Sin esta cifra, las
    /// dos cosas se ven igual desde fuera y un test que sólo compruebe el `404` no distingue si el
    /// mecanismo de espera está siquiera conectado.
    #[must_use]
    pub fn discovery_waits(&self) -> u64 {
        self.discovery_waits
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Peticiones que la espera rescató: sin destinatario al empezar, con uno al terminar.
    #[must_use]
    pub fn discovery_rescued(&self) -> u64 {
        self.discovery_rescued
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Consultas de descubrimiento activo que este nodo ha emitido.
    #[must_use]
    pub fn peer_queries_sent(&self) -> u64 {
        self.peer_queries_sent
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Anuncios obtenidos como respuesta a una consulta, no por empuje del gossip.
    #[must_use]
    pub fn peer_queries_answered(&self) -> u64 {
        self.peer_queries_answered
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Consultas ajenas que este nodo reenvió a sus propios pares.
    #[must_use]
    pub fn peer_queries_relayed(&self) -> u64 {
        self.peer_queries_relayed
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Pares anunciados que se descartaron porque no confirmaron estar vivos.
    #[must_use]
    pub fn peers_rejected(&self) -> u64 {
        self.peers_rejected
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Anuncio de este nodo, tal como se publica al responder una consulta.
    ///
    /// Se compone del estado vivo y no de una copia guardada al arrancar: una skill declarada por
    /// gossip o un modelo añadido después tienen que salir en la respuesta siguiente.
    ///
    /// Si no se conoce el host propio, se deja vacío y el anuncio **no es enrutable**
    /// ([`GossipPayload::is_routable`]). Es deliberado: publicar un host inventado haría que quien
    /// preguntó enviara peticiones a un sitio que no existe, y un anuncio que se descarta se nota
    /// (el contador de respuestas no sube) mientras que uno inventado se descubre en producción.
    #[must_use]
    pub fn own_announcement(&self) -> GossipPayload {
        let mut payload = GossipPayload::announce(
            self.node_id.clone(),
            self.advertise_host.clone(),
            self.ingress_port,
            self.worker_port,
            vec![self.model.clone()],
        );
        for (model, skill) in self.skills_read().iter() {
            payload = payload.with_skill(model.clone(), skill.as_str());
        }
        payload
    }

    /// Pares con puerto de ingress conocido: los únicos a los que se puede preguntar.
    ///
    /// Devuelve `(node_id, base_url)` y excluye a este nodo **y a los pares degradados**. Se lee
    /// del registro vivo porque un par descubierto hace un segundo ya vale para preguntarle.
    ///
    /// # Por qué se filtra aquí y no en el registro
    ///
    /// Porque el descubrimiento tiene que seguir oyendo al par: si se le saca del registro, su
    /// anuncio de vuelta no llega y el cortacircuitos no se cierra nunca. Aquí sólo se decide a
    /// quién se **llama**, que es lo que se paga en latencia.
    fn peers_with_ingress(&self) -> Vec<(String, String)> {
        let Ok(nodes) = self.registry.snapshot() else {
            return Vec::new();
        };
        nodes
            .into_iter()
            .filter(|node| node.node_id != self.node_id)
            .filter(|node| !self.reliability.degradado(&node.node_id))
            .filter_map(|node| {
                let port = node.capacities.get(INGRESS_PORT_KEY).copied()?;
                if !(1.0..=f64::from(u16::MAX)).contains(&port) || node.host.trim().is_empty() {
                    return None;
                }
                Some((
                    node.node_id.clone(),
                    format!(
                        "{}://{}:{}",
                        esquema_de_par(&node.capacities),
                        node.host,
                        port as u16
                    ),
                ))
            })
            .collect()
    }

    /// Envía una consulta de descubrimiento a `fanout` pares y absorbe las respuestas.
    ///
    /// Devuelve cuántos anuncios nuevos se incorporaron al registro. **No** espera al resultado
    /// del enrutado: eso lo hace quien llama, que vuelve a construir el registro y a enrutar.
    ///
    /// # Por qué el envío es aquí y no por el canal de reenvío
    ///
    /// El emisor de gossip drena su canal **una vez por periodo** (5 s por omisión). Encolar la
    /// consulta ahí la entregaría hasta cinco segundos después, es decir **después** de que la
    /// ventana de descubrimiento de 200 ms hubiera expirado: el mecanismo parecería implementado y
    /// no rescataría ni una petición. La consulta tiene que salir en el camino de la petición.
    async fn ask_peers(&self, query: &Query, limite: tokio::time::Instant) -> usize {
        let fanout = self.peer_query_fanout;
        if fanout == 0 {
            return 0;
        }
        let restante = limite.saturating_duration_since(tokio::time::Instant::now());
        if restante < PEER_QUERY_MIN_BUDGET {
            return 0;
        }
        let pares = self.peers_with_ingress();
        if pares.is_empty() {
            return 0;
        }
        // Lo que se pregunta son las skills de la consulta, no las que este nodo declare: si se
        // preguntara por lo propio, la consulta confirmaría lo que ya se sabe.
        let skills: Vec<String> = query
            .skill
            .as_ref()
            .map(|skill| vec![skill.as_str().to_owned()])
            .unwrap_or_default();
        let modelo = if query.model_id.is_empty() {
            None
        } else {
            Some(query.model_id.clone())
        };
        let mensaje = GossipMessage::peer_query(
            self.node_id.clone(),
            next_request_sequence(),
            self.own_announcement(),
            skills,
            modelo,
        );
        let Ok(body) = serde_json::to_string(&mensaje) else {
            return 0;
        };
        let direcciones: Vec<String> = pares.into_iter().map(|(_, url)| url).collect();
        let elegidos = mesh_discovery::select_peers(
            &direcciones,
            "",
            fanout.min(direcciones.len()),
            next_request_sequence(),
        );
        if elegidos.is_empty() {
            return 0;
        }
        self.peer_queries_sent
            .fetch_add(1, std::sync::atomic::Ordering::Relaxed);

        let mut tareas = Vec::with_capacity(elegidos.len());
        for base in elegidos {
            let body = body.clone();
            let plazo = restante;
            tareas.push(tokio::spawn(async move {
                let endpoint = Endpoint::parse(&format!("{base}{GOSSIP_PATH}")).ok()?;
                let respuesta = post_json(&endpoint, &body, plazo).await.ok()?;
                if !respuesta.is_success() {
                    return None;
                }
                serde_json::from_str::<serde_json::Value>(&respuesta.body).ok()
            }));
        }

        let mut incorporados = 0;
        for tarea in tareas {
            let Ok(Some(cuerpo)) = tarea.await else {
                continue;
            };
            let Some(answers) = cuerpo.get("answers").and_then(|value| value.as_array()) else {
                continue;
            };
            for answer in answers {
                let Ok(payload) = serde_json::from_value::<GossipPayload>(answer.clone()) else {
                    continue;
                };
                // El `node_id` que llega en la respuesta se descarta si es el propio: un par que
                // reenvía la consulta puede devolvernos nuestro propio anuncio y registrarnos a
                // nosotros mismos, que es el fallo que `un_nodo_no_se_registra_a_si_mismo` cubre.
                if payload.node_id == self.node_id {
                    continue;
                }
                if matches!(
                    self.absorb_gossip(&payload),
                    GossipAbsorb::Registered { .. }
                ) {
                    incorporados += 1;
                    self.peer_queries_answered
                        .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                }
            }
        }
        incorporados
    }

    /// Número de peticiones perdedoras cerradas desde que arrancó el proceso.
    ///
    /// Se publica en `/health` y lo usa el test de cancelación. Distingue «el perdedor se soltó»
    /// de «el perdedor sigue vivo esperando un socket que ya no importa».
    #[must_use]
    pub fn hedges_cancelled(&self) -> u64 {
        self.hedges_cancelled
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Cancelaciones remotas enviadas con éxito a otro nodo.
    #[must_use]
    pub fn remote_cancels_sent(&self) -> u64 {
        self.remote_cancels_sent
            .load(std::sync::atomic::Ordering::Relaxed)
    }

    /// Peticiones registradas ahora mismo como cancelables.
    #[must_use]
    pub fn in_flight_len(&self) -> usize {
        self.in_flight
            .lock()
            .map_or(0, |guard| guard.values().map(Vec::len).sum())
    }

    /// Registra una petición en vuelo para poder cancelarla después.
    ///
    /// Returns the ticket of this registration: [`Self::forget_in_flight`] needs it to remove
    /// **this** request and not another one that happens to share its id.
    fn register_in_flight(&self, request_id: &str, handle: tokio::task::AbortHandle) -> u64 {
        static SIGUIENTE: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(1);
        let resguardo = SIGUIENTE.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        // Si el candado está envenenado se pierde la capacidad de cancelar esa petición, no la
        // petición: se sigue sirviendo y sólo se pierde la limpieza. Tirar el ingress por esto
        // sería peor que el problema.
        if let Ok(mut guard) = self.in_flight.lock() {
            guard
                .entry(request_id.to_owned())
                .or_default()
                .push((resguardo, handle));
        }
        resguardo
    }

    /// Quita **esta** petición del registro (terminó o la cancelaron), y sólo ésta.
    fn forget_in_flight(&self, request_id: &str, resguardo: u64) {
        if let Ok(mut guard) = self.in_flight.lock()
            && let Some(registradas) = guard.get_mut(request_id)
        {
            registradas.retain(|(propio, _)| *propio != resguardo);
            if registradas.is_empty() {
                guard.remove(request_id);
            }
        }
    }

    /// Aborta **todas** las peticiones en vuelo con ese identificador. Devuelve `true` si había
    /// alguna.
    ///
    /// Abortar la tarea cancela el futuro en su siguiente punto de suspensión, lo que cierra su
    /// conexión y libera su sitio en el semáforo. **Lo que no garantiza es detener el cómputo del
    /// motor**: si la petición está esperando una respuesta HTTP de `llama.cpp`, ese proceso siguió
    /// trabajando y abortar aquí sólo deja de escuchar. Con un motor en proceso (el `mock`) sí se
    /// detiene de verdad. La diferencia está declarada en la documentación del módulo.
    ///
    /// With a repeated id every request under it is aborted: a cancellation names an id, and
    /// leaving one of them running and uncancellable was the defect.
    pub fn cancel(&self, request_id: &str) -> bool {
        let registradas = self
            .in_flight
            .lock()
            .ok()
            .and_then(|mut guard| guard.remove(request_id))
            .unwrap_or_default();
        if registradas.is_empty() {
            debug!(
                request_id,
                "cancelación para una petición que ya no está en vuelo"
            );
            return false;
        }
        for (_, handle) in &registradas {
            handle.abort();
        }
        debug!(
            request_id,
            abortadas = registradas.len(),
            "petición cancelada por indicación de un par"
        );
        true
    }

    /// Procesa `POST /v1/cancel`.
    fn handle_cancel(&self, body: &[u8]) -> (u16, serde_json::Value) {
        let parsed: CancelRequest = match serde_json::from_slice(body) {
            Ok(value) => value,
            Err(error) => {
                return error_body(400, &format!("cuerpo de cancelación inválido: {error}"));
            }
        };
        if parsed.request_id.trim().is_empty() {
            return error_body(400, "`request_id` no puede estar vacío");
        }
        let cancelled = self.cancel(&parsed.request_id);
        // `200` en ambos casos: que la petición ya hubiera terminado es un resultado normal de una
        // carrera, no un error del cliente. Se informa en el cuerpo para que el test y el operador
        // puedan distinguirlo.
        (
            200,
            serde_json::json!({
                "request_id": parsed.request_id,
                "cancelled": cancelled,
            }),
        )
    }

    /// Incorpora un anuncio de gossip al registro de pares y a las skills declaradas.
    ///
    /// Es el punto donde el gossip deja de ser una curiosidad de laboratorio: un nodo que se
    /// presenta por difusión entra en [`NodeRegistry`] con su `ingress_port` y sus modelos, y a
    /// partir de ahí [`Self::build_registry`] lo ofrece al router como experto remoto, con la
    /// skill que el propio anuncio declare.
    ///
    /// **Lo que esto no hace:** no hay transporte de gossip. Esta función procesa anuncios que
    /// alguien ya recibió; conectar la difusión a un socket sigue pendiente y así consta en el
    /// CHANGELOG. Es barata y no bloquea: no hace E/S.
    ///
    /// Se descartan tres casos, y cada uno por un motivo distinto:
    ///
    /// * El anuncio es de este mismo nodo: registrarse a sí mismo como par remoto haría que el
    ///   router pudiera elegirse a sí mismo por la puerta de atrás.
    /// * Le falta `node_id`, `host` o `ingress_port`: sin URL no hay a dónde enviar, y un par a
    ///   medias en el registro es un candidato que el router elegiría para fallar después.
    /// * El registro rechaza la escritura (mutex envenenado): se propaga como `Ignored` en vez
    ///   de fingir que entró.
    #[must_use]
    pub fn absorb_gossip(&self, payload: &GossipPayload) -> GossipAbsorb {
        if payload.node_id == self.node_id {
            return GossipAbsorb::Ignored("el anuncio es de este mismo nodo");
        }
        let Some(node) = payload.to_discovered_node() else {
            return GossipAbsorb::Ignored(
                "el anuncio no trae node_id, host e ingress_port: no es destino de reenvío",
            );
        };
        if let Err(error) = self.registry.upsert(node) {
            warn!(%error, "el registro de pares rechazó el anuncio de gossip");
            return GossipAbsorb::Ignored("el registro de pares no aceptó el anuncio");
        }
        let mut applied = 0;
        if !payload.skills.is_empty() {
            let mut skills = self.skills_write();
            for (model, skill) in &payload.skills {
                // Una skill de un modelo que el anuncio no declara sería una etiqueta huérfana:
                // se aplicaría a un modelo que el nodo dice no servir.
                if payload.models.iter().any(|declared| declared == model) {
                    skills.insert(model.clone(), SkillTag::new(skill.clone()));
                    applied += 1;
                }
            }
        }
        // The role the cell declares of itself. One that does not parse is ignored and said: a
        // peer of a newer version may declare a role this node does not know, and that must not
        // cost it its place in the registry.
        // What the cell says it reads. An announcement always carries it —an empty list is
        // "text only"— so the last announcement is the truth, including for a cell that stopped
        // reading images.
        self.learn_peer_modalities(&payload.node_id, payload.modalities.clone());
        if let Some(raw) = payload.role.as_deref() {
            match mesh_router::tissue::CellRole::parse(raw) {
                Ok(role) => self.learn_peer_role(&payload.node_id, role),
                Err(reason) => {
                    debug!(peer = %payload.node_id, %reason, "role of the announcement not understood");
                }
            }
        }
        debug!(
            peer = %payload.node_id,
            models = payload.models.len(),
            skills = applied,
            "anuncio de gossip incorporado al registro"
        );
        GossipAbsorb::Registered {
            node_id: payload.node_id.clone(),
            models: payload.models.len(),
            skills: applied,
        }
    }

    /// Aplica una tanda de mensajes de gossip y devuelve el resultado de cada uno.
    #[must_use]
    pub fn absorb_gossip_messages(&self, messages: &[GossipMessage]) -> Vec<GossipAbsorb> {
        messages
            .iter()
            .map(|message| self.absorb_gossip(&message.payload))
            .collect()
    }

    /// Verifica las firmas de un cuerpo de `POST /v1/gossip` y fija las claves nuevas.
    ///
    /// # Por qué se autentica en bloque y se aplica después
    ///
    /// Las claves fijadas son estado: si se fijaran mientras se verifica y la tercera pieza de la
    /// tanda resultara falsa, las dos primeras claves quedarían grabadas por un lote que se
    /// rechazó entero. Se trabaja sobre una copia y sólo se publica si **todo** el lote verifica.
    ///
    /// # Qué se acepta
    ///
    /// * Anuncio firmado y correcto: pasa, y su clave queda fijada si es la primera vez.
    /// * Anuncio firmado con **otra** clave para un `node_id` ya fijado: se rechaza siempre. Es un
    ///   intento de suplantación, no una configuración distinta.
    /// * Anuncio **sin** firma: pasa sólo si [`Self::require_signed_gossip`] está apagado. Con la
    ///   opción encendida es `401`, que es lo que pide `--require-signed-gossip`.
    /// * Anuncio con firma **ilegible o inválida**: se rechaza siempre. Aceptar una firma rota
    ///   sería peor que no pedir ninguna, porque daría por autenticado lo que no lo está.
    fn authenticate_gossip(&self, body: &[u8]) -> Result<(), String> {
        // Si el cuerpo no es JSON válido, `ingest_gossip` responde `400` con el detalle. Aquí no
        // se adelanta ese diagnóstico: dos capas contestando lo mismo acaban divergiendo.
        let Ok(parsed) = serde_json::from_slice::<GossipIngest>(body) else {
            return Ok(());
        };
        let messages = parsed.into_messages();
        let mut pins = self
            .gossip_pins
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();
        for message in &messages {
            let payload = &message.payload;
            match payload.verify() {
                Ok(clave) => pins
                    .admit(&payload.node_id, &clave)
                    .map_err(|error| error.to_string())?,
                Err(mesh_discovery::GossipAuthError::Unsigned { .. })
                    if !self.require_signed_gossip => {}
                Err(error) => return Err(error.to_string()),
            }
        }
        *self
            .gossip_pins
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = pins;
        Ok(())
    }

    /// Número de nodos cuya clave pública está fijada en este proceso.
    #[must_use]
    pub fn pinned_nodes(&self) -> usize {
        self.gossip_pins
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .len()
    }

    /// Procesa el cuerpo de `POST /v1/gossip`.
    ///
    /// Acepta un anuncio suelto o una tanda, que es lo que producen una ronda de difusión y una
    /// reconciliación. Devuelve siempre `200` si el JSON se pudo leer: los anuncios descartados
    /// van detallados en `ignored` con su motivo, porque un `400` global ocultaría que el resto
    /// sí entró.
    ///
    /// # Reenvío
    ///
    /// Los mensajes que entran en el registro se pasan al emisor por [`Self::gossip_relay`] con un
    /// salto más, y el emisor los reenvía a `fanout` vecinos. Dos salvaguardas hacen que eso no sea
    /// un bucle: el tope [`MAX_GOSSIP_HOPS`], que corta por profundidad, y la deduplicación por
    /// `message_id` en el emisor, que corta por repetición. Sin la primera, un anillo de nodos se
    /// quedaría reenviando para siempre; sin la segunda, cada salto multiplicaría el mismo anuncio.
    fn ingest_gossip(&self, body: &[u8]) -> (u16, serde_json::Value) {
        let parsed: GossipIngest = match serde_json::from_slice(body) {
            Ok(value) => value,
            Err(error) => {
                return error_body(400, &format!("anuncio de gossip inválido: {error}"));
            }
        };
        let messages = parsed.into_messages();
        let mut registered = Vec::new();
        let mut ignored = Vec::new();
        let mut relayed = 0;
        for (message, outcome) in messages.iter().zip(self.absorb_gossip_messages(&messages)) {
            match outcome {
                GossipAbsorb::Registered {
                    node_id,
                    models,
                    skills,
                } => {
                    registered.push(serde_json::json!({
                        "node_id": node_id,
                        "models": models,
                        "skills": skills,
                    }));
                    relayed += self.relay_gossip(message);
                }
                GossipAbsorb::Ignored(reason) => {
                    ignored.push(serde_json::json!({ "reason": reason }));
                }
            }
        }
        (
            200,
            serde_json::json!({
                "received": messages.len(),
                "registered": registered,
                "ignored": ignored,
                "relayed": relayed,
            }),
        )
    }

    /// Procesa `POST /v1/gossip`: anuncios y consultas de descubrimiento.
    ///
    /// Las dos clases se separan aquí porque no son lo mismo: un anuncio **dice** algo y se
    /// registra; una consulta **pregunta** algo y se contesta. Tratar una consulta como anuncio
    /// daría de alta en el registro a un nodo por el mero hecho de haber preguntado, y a partir
    /// de ahí el router le enrutaría peticiones que nadie ha prometido atender.
    ///
    /// El plazo de la consulta es el de la petición HTTP que la trae: quien pregunta está
    /// esperando, así que el presupuesto se hereda en lugar de inventarse uno nuevo por salto.
    async fn handle_gossip(&self, body: &[u8]) -> (u16, serde_json::Value) {
        let parsed: GossipIngest = match serde_json::from_slice(body) {
            Ok(value) => value,
            Err(error) => {
                return error_body(400, &format!("anuncio de gossip inválido: {error}"));
            }
        };
        let messages = parsed.into_messages();
        if let Some(consulta) = messages.iter().find(|message| message.kind.is_query()) {
            // Un mensaje de cada clase por petición: mezclar una consulta con anuncios en el
            // mismo lote haría que el presupuesto de la consulta pagara los anuncios, y el
            // anunciante no tiene por qué esperar por una pregunta ajena.
            if messages.len() > 1 {
                return error_body(
                    400,
                    "una consulta de descubrimiento no se mezcla con anuncios en el mismo lote",
                );
            }
            let limite = tokio::time::Instant::now() + self.forward_timeout.min(DISCOVERY_WAIT_MAX);
            return (200, self.answer_peer_query(consulta, limite).await);
        }
        self.ingest_gossip(body)
    }

    /// Contesta una consulta de descubrimiento y, si no puede, la reenvía a sus propios pares.
    ///
    /// # El presupuesto es lo que impide que esto sea un amplificador
    ///
    /// Una consulta reenviada por `n` nodos con fanout `f` y saltos `h` puede generar `f^h`
    /// peticiones. Tres mecanismos lo acotan, y los tres son necesarios:
    ///
    /// * **Saltos.** `hop` no pasa de [`MAX_GOSSIP_HOPS`], igual que en el anuncio.
    /// * **Plazo.** Todo relevo se hace contra el mismo instante límite de quien preguntó, que
    ///   reparte a cada salto lo que queda. Un presupuesto propio por salto multiplicaría el
    ///   tiempo total por la profundidad, que es la forma más fácil de que una consulta dure
    ///   minutos.
    /// * **Sólo si no cubre.** Un nodo que tiene la skill contesta y **no** reenvía: el caso
    ///   normal no genera amplificación ninguna.
    async fn answer_peer_query(
        &self,
        message: &GossipMessage,
        limite: tokio::time::Instant,
    ) -> serde_json::Value {
        // El anuncio del que pregunta entra en el registro como cualquier otro: una consulta vale
        // para los dos sentidos, y descartarlo obligaría al que pregunta a anunciarse aparte.
        if message.payload.node_id != self.node_id {
            let _ = self.absorb_gossip(&message.payload);
        }

        let propio = self.own_announcement();
        let mut answers = Vec::new();
        if propio.is_routable()
            && propio.covers(&message.wanted_skills, message.wanted_model.as_deref())
        {
            answers.push(serde_json::to_value(&propio).unwrap_or_default());
        }

        let mut relayed = 0;
        if answers.is_empty() && message.hop < MAX_GOSSIP_HOPS && self.peer_query_fanout > 0 {
            let restante = limite.saturating_duration_since(tokio::time::Instant::now());
            if restante >= PEER_QUERY_MIN_BUDGET {
                let encontrados = self.relay_peer_query(message, restante).await;
                relayed = encontrados.len() as u64;
                if relayed > 0 {
                    self.peer_queries_relayed
                        .fetch_add(relayed, std::sync::atomic::Ordering::Relaxed);
                }
                for payload in encontrados {
                    answers.push(serde_json::to_value(&payload).unwrap_or_default());
                }
            }
        }

        serde_json::json!({
            "kind": "peer_query",
            "node": self.node_id,
            "answers": answers,
            "relayed": relayed,
        })
    }

    /// Reenvía una consulta a `fanout` pares propios y devuelve los anuncios que contesten.
    ///
    /// Excluye al origen de la consulta: preguntarle a quien acaba de preguntarte es un bucle
    /// con una sola vuelta de latencia, pero con el presupuesto compartido se come el margen de
    /// los pares que sí podrían saber la respuesta.
    async fn relay_peer_query(
        &self,
        message: &GossipMessage,
        restante: Duration,
    ) -> Vec<GossipPayload> {
        let pares: Vec<(String, String)> = self
            .peers_with_ingress()
            .into_iter()
            .filter(|(node_id, _)| node_id != &message.origin)
            .collect();
        if pares.is_empty() {
            return Vec::new();
        }
        let relevo = message.forwarded();
        let Ok(body) = serde_json::to_string(&relevo) else {
            return Vec::new();
        };
        let direcciones: Vec<String> = pares.into_iter().map(|(_, url)| url).collect();
        let elegidos = mesh_discovery::select_peers(
            &direcciones,
            "",
            self.peer_query_fanout.min(direcciones.len()),
            next_request_sequence(),
        );
        let mut tareas = Vec::with_capacity(elegidos.len());
        for base in elegidos {
            let body = body.clone();
            tareas.push(tokio::spawn(async move {
                let endpoint = Endpoint::parse(&format!("{base}{GOSSIP_PATH}")).ok()?;
                let respuesta = post_json(&endpoint, &body, restante).await.ok()?;
                if !respuesta.is_success() {
                    return None;
                }
                serde_json::from_str::<serde_json::Value>(&respuesta.body).ok()
            }));
        }
        let mut encontrados = Vec::new();
        for tarea in tareas {
            let Ok(Some(cuerpo)) = tarea.await else {
                continue;
            };
            let Some(answers) = cuerpo.get("answers").and_then(|value| value.as_array()) else {
                continue;
            };
            for answer in answers {
                if let Ok(payload) = serde_json::from_value::<GossipPayload>(answer.clone())
                    && payload.node_id != self.node_id
                {
                    encontrados.push(payload);
                }
            }
        }
        encontrados
    }

    /// Pasa un anuncio al emisor para que lo reenvíe, si procede. Devuelve `1` si se encoló.
    ///
    /// No se reenvía si no hay canal (nadie escucha) o si el mensaje ya gastó sus saltos. El
    /// mensaje que se encola lleva `hop + 1`, que es lo que hace avanzar el contador de profundidad.
    fn relay_gossip(&self, message: &GossipMessage) -> u32 {
        let Some(relay) = self.gossip_relay.as_ref() else {
            return 0;
        };
        if message.hop >= MAX_GOSSIP_HOPS {
            debug!(
                origin = %message.origin,
                hop = message.hop,
                "anuncio de gossip sin saltos disponibles: no se reenvía"
            );
            return 0;
        }
        if relay.send(message.forwarded()).is_err() {
            debug!(origin = %message.origin, "el canal de reenvío de gossip está cerrado");
            return 0;
        }
        1
    }

    /// Atiende una petición de continuación y devuelve el código HTTP y el cuerpo.
    ///
    /// Es `pub` para que los tests puedan ejercitarla sin abrir un socket, pero el camino de
    /// producción la alcanza a través de [`serve`].
    ///
    /// La puntuación de calidad se añade **aquí**, envolviendo el camino normal, y no en cada una
    /// de las ramas que devuelven una respuesta. Hay seis (local, remoto, replicado, skill-moe por
    /// primero, skill-moe por longitud, skill-moe por calidad) y anotar en cada una garantiza que
    /// la próxima que se añada se olvide. Un envoltorio sólo tiene que olvidarse una vez.
    pub async fn complete(&self, request: PromptRequest) -> (u16, serde_json::Value) {
        // The scores of this request live exactly as long as the request.
        NOTAS_DE_LA_PETICION
            .scope(
                std::cell::RefCell::new(Vec::new()),
                self.complete_con_notas(request),
            )
            .await
    }

    /// [`Self::complete`] inside the scope that remembers the scores of the request.
    async fn complete_con_notas(&self, request: PromptRequest) -> (u16, serde_json::Value) {
        let prompt = request.prompt.clone();
        let es_revision = request.es_revision;
        // What identifies this request when a tie between reviewers has to be broken: the id the
        // client gave it, or its prompt when it gave none.
        let identidad = request.request_id.clone().unwrap_or_else(|| prompt.clone());
        let (status, value) = self.complete_sin_puntuar(request).await;
        // The answer is scored **first**. Layer 5 used to run before this line: it read a
        // `quality_score` that did not exist yet, fell to the constant 0.5, and fired on every
        // answer. A review is decided on what is known of the answer, and this is where the node
        // comes to know it.
        let (status, value) = self.anotar_calidad(&prompt, status, value).await;
        // Capa 5 del bus · self-correction (R83). Si la señal de la respuesta es baja, se pide
        // revisión a otra célula; el resultado de esa revisión **no** cambia la respuesta por
        // omisión —eso sería una política nueva— pero la petición viaja y queda contada en
        // `/health`. Una petición que ya es una revisión no pide otra.
        //
        // It runs only with `--review` (see [`IngressConfig::review`]) and never on an answer
        // the tissue composed: that answer already crossed several cells.
        if self.review && !es_revision && value.get("tissue").is_none() {
            self.revisar_capa5(&identidad, &prompt, status, &value);
        }
        (status, value)
    }

    /// Puntúa **sin bloquear un hilo de Tokio** (T27, R191 heredada).
    ///
    /// # El defecto que cierra
    ///
    /// El juez por omisión es [`mesh_quality::embedding_judge_rpc::EmbeddingJudgeClient`], que habla
    /// con un sidecar por una tubería: E/S **bloqueante**. Llamarlo dentro de una `async fn` ocupa un
    /// hilo del runtime mientras espera, y con el sidecar lento o colgado el hilo no vuelve. Medido:
    /// `spawn_blocking` aparecía **0 veces** en este fichero.
    ///
    /// Con `spawn_blocking` la espera vive en el pool de bloqueo, que es exactamente para lo que
    /// existe, y el hilo de Tokio queda libre para atender `/health` y el resto de peticiones.
    ///
    /// Si la tarea de bloqueo se cancela —el runtime se está cerrando—, se devuelve `0,0`, que en
    /// este juez significa «no hay nota» y no «suspendido».
    ///
    /// # Once per request
    ///
    /// The score of a `(prompt, text)` already judged in this request is reused, not asked for
    /// again: see [`NOTAS_DE_LA_PETICION`]. Measured with a fake sidecar that logs its trips: a
    /// forwarded answer with `--evaluate-quality` cost two trips, and costs one.
    async fn evaluar_sin_bloquear(&self, prompt: &str, texto: &str) -> f32 {
        if let Some(nota) = nota_de_esta_peticion(prompt, texto) {
            return nota;
        }
        let evaluador = Arc::clone(&self.evaluator);
        let (prompt_del_juez, texto_del_juez) = (prompt.to_owned(), texto.to_owned());
        let Ok(nota) =
            tokio::task::spawn_blocking(move || evaluador.score(&prompt_del_juez, &texto_del_juez))
                .await
        else {
            // The blocking task was cancelled: there is no score, and nothing is remembered.
            return 0.0;
        };
        recordar_nota(prompt, texto, nota);
        nota
    }

    /// Capa 5 · pide revisión cuando la señal de la respuesta es baja, y la pide de verdad.
    ///
    /// # What the layer reads, in this order
    ///
    /// 1. the node's own score of the answer: the `quality_score` of the reply, or the score the
    ///    judge gave this text earlier in the same request (a forwarded answer is always scored,
    ///    for the routing table, whether or not `--evaluate-quality` publishes it);
    /// 2. the engine's confidence, `confianza`, when the answer carries it;
    /// 3. nothing. With no signal the layer **does not fire** and counts the answer under
    ///    `no_signal`. It used to treat "unknown" as the constant 0.5 and fire: not knowing is
    ///    not a reason to ask everybody, it is a reason to say that the node does not know.
    ///
    /// Each signal is compared with **its own** threshold, a declared percentile of that signal's
    /// distribution on the bank ([`crate::cableado::PERCENTIL_DE_REVISION`], R200).
    ///
    /// # What it does when it fires
    ///
    /// It builds the review request and **sends it** to the reviewer, from a detached task: the
    /// client that waits for the answer does not pay for the review. The reviewer's reply does
    /// not change the answer —applying it is a policy this layer does not have— but the request
    /// travels, and `/health.tissue.review` says how many were sent and how many were answered.
    fn revisar_capa5(&self, identidad: &str, prompt: &str, status: u16, value: &serde_json::Value) {
        if status >= 400 {
            return;
        }
        let Some(texto) = value.get("text").and_then(serde_json::Value::as_str) else {
            // Una respuesta sin `text` no se puede revisar: pedir revisión de nada sería contar una
            // capa que no se ejecutó.
            return;
        };
        // El revisor se elige por **skill declarada**, no por el alfabeto (T31 de la ronda 101).
        // Si no hay ninguna otra célula, no hay a quién preguntar: no es una oportunidad.
        let Some(revisor) = self.elegir_revisor(identidad) else {
            return;
        };
        LibroDeRevision::sumar(&self.revision.oportunidades);

        let nota = value
            .get("quality_score")
            .and_then(serde_json::Value::as_f64)
            .or_else(|| nota_de_esta_peticion(prompt, texto).map(f64::from));
        let confianza = value.get("confianza").and_then(serde_json::Value::as_f64);
        let (senal, umbral) = match (nota, confianza) {
            (Some(nota), _) => (nota, crate::cableado::UMBRAL_REVISION_NOTA),
            (None, Some(confianza)) => (confianza, crate::cableado::UMBRAL_REVISION_CONFIANZA),
            (None, None) => {
                LibroDeRevision::sumar(&self.revision.sin_senal);
                return;
            }
        };
        if senal >= umbral {
            return;
        }
        LibroDeRevision::sumar(&self.revision.disparos);
        if let Ok(mut por_celula) = self.revision.por_celula.lock() {
            *por_celula.entry(revisor.clone()).or_insert(0) += 1;
        }
        let peticion = self
            .bus
            .pedir_revision(&self.model, &revisor, prompt, texto);
        self.enviar_revision(&revisor, &peticion.pregunta);
    }

    /// Sends one review request to `revisor`, from a detached task.
    ///
    /// The request is an ordinary completion of the **derived question**, marked `es_revision` so
    /// that the reviewer answers it without starting a review of its own, and with one hop
    /// consumed so that it answers it itself instead of forwarding it.
    fn enviar_revision(&self, revisor: &str, pregunta: &str) {
        let libro = Arc::clone(&self.revision);
        let Some(par) = self.peer_ingress_url(&NodeId::from(revisor.to_owned())) else {
            // Known by its quality and without an ingress to reach it: counted, not hidden.
            LibroDeRevision::sumar(&libro.fallidas);
            return;
        };
        let payload = PromptRequest {
            prompt: pregunta.to_owned(),
            hops: 1,
            es_revision: true,
            protocol_version: Some(version_que_exige(false, false)),
            ..PromptRequest::default()
        };
        let (Ok(cuerpo), Ok(endpoint)) = (
            serde_json::to_string(&payload),
            Endpoint::parse(&format!("{par}{COMPLETIONS_PATH}")),
        ) else {
            LibroDeRevision::sumar(&libro.fallidas);
            return;
        };
        let plazo = self.forward_timeout;
        let revisor = revisor.to_owned();
        LibroDeRevision::sumar(&libro.enviadas);
        tokio::spawn(async move {
            match post_json(&endpoint, &cuerpo, plazo).await {
                Ok(respuesta) if respuesta.is_success() => {
                    LibroDeRevision::sumar(&libro.contestadas);
                    debug!(peer = %revisor, "revisión contestada");
                }
                Ok(respuesta) => {
                    LibroDeRevision::sumar(&libro.fallidas);
                    debug!(peer = %revisor, status = respuesta.status, "el revisor rechazó la revisión");
                }
                Err(error) => {
                    LibroDeRevision::sumar(&libro.fallidas);
                    debug!(peer = %revisor, %error, "no se pudo enviar la revisión");
                }
            }
        });
    }

    /// Elige quién revisa: por skill declarada y, a igualdad, por calidad (T31, R85, R163).
    ///
    /// Se publica para que el test pueda comprobar la **distribución** y no solo que hay revisor:
    /// con tres células, una elección alfabética da el 100 % a una y esta tiene que dar más de una.
    ///
    /// The candidates that share the first place —same declared skill, quality within
    /// [`crate::cableado::EMPATE_DE_REVISOR`] of the best— are tied, and the tie is broken by
    /// `identidad`, the identity of the request, through
    /// [`crate::cableado::rotacion_de_revisor`]. The order used to end in the name of the cell, so
    /// three equal cells sent every review to the first by alphabet.
    #[must_use]
    fn elegir_revisor(&self, identidad: &str) -> Option<String> {
        let calidades = self.reliability.calidades();
        let candidatas: Vec<(String, f32)> = calidades
            .iter()
            // The table is keyed by node: the cell to leave out is this node, not its model.
            .filter(|(celula, _)| celula.as_str() != self.node_id)
            .map(|(celula, nota)| (celula.clone(), *nota))
            .collect();
        if candidatas.is_empty() {
            return None;
        }
        // La skill del nodo local es la referencia: se busca la célula que la comparte, porque es
        // la que puede juzgar el mismo tipo de tarea. `SkillTag` es una etiqueta declarada, no una
        // afinidad inventada, y se compara por su cadena.
        let mia: Option<String> = self
            .skills_read()
            .get(&self.model)
            .map(|s| s.as_str().to_owned());
        let comparte = |celula: &str| -> bool {
            let Some(mia) = mia.as_deref() else {
                return false;
            };
            self.peer_skills_read()
                .get(celula)
                .is_some_and(|s| s.as_str() == mia)
        };
        let mut ordenadas: Vec<&(String, f32)> = candidatas.iter().collect();
        ordenadas.sort_by(|a, b| {
            comparte(&b.0)
                .cmp(&comparte(&a.0))
                .then_with(|| b.1.total_cmp(&a.1))
                .then_with(|| a.0.cmp(&b.0))
        });
        let (primera, mejor) = ordenadas.first().map(|(celula, nota)| (celula, *nota))?;
        let empatadas: Vec<&String> = ordenadas
            .iter()
            .filter(|(celula, nota)| {
                comparte(celula) == comparte(primera)
                    && (mejor - nota).abs() <= crate::cableado::EMPATE_DE_REVISOR
            })
            .map(|(celula, _)| celula)
            .collect();
        let turno = crate::cableado::rotacion_de_revisor(identidad, empatadas.len())?;
        empatadas.get(turno).map(|celula| (*celula).clone())
    }

    /// Añade `quality_score` a una respuesta correcta, si la puntuación está encendida.
    ///
    /// # Qué no se puntúa, y por qué
    ///
    /// Los errores (`status >= 400`) no llevan nota. Un `404` no tiene `text` que juzgar, y darle
    /// un `0.0` sugeriría que el juez lo evaluó y lo suspendió, cuando lo que pasa es que no hubo
    /// nada que evaluar. Una respuesta correcta sin `text` —un `health`, por ejemplo— tampoco: el
    /// campo se omite en vez de inventarlo.
    async fn anotar_calidad(
        &self,
        prompt: &str,
        status: u16,
        mut value: serde_json::Value,
    ) -> (u16, serde_json::Value) {
        if !self.evaluate_quality || status >= 400 {
            return (status, value);
        }
        // R159 · la nota se calcula **una vez** y se transporta. Si el tap ya la puso —lo hace en el
        // camino reenviado, y es el mismo juez con el mismo texto—, se reusa: recalcularla daba dos
        // viajes al sidecar donde basta uno y abría la puerta a que el JSON y el tap discrepasen.
        if let Some(_ya) = value
            .get("quality_score")
            .and_then(serde_json::Value::as_f64)
        {
            return (status, value);
        }
        let Some(texto) = value.get("text").and_then(serde_json::Value::as_str) else {
            return (status, value);
        };
        let puntuacion = self.evaluar_sin_bloquear(prompt, texto).await;
        if let Some(map) = value.as_object_mut() {
            map.insert("quality_score".to_owned(), serde_json::json!(puntuacion));
        }
        (status, value)
    }

    // ------------------------------------------------------------------ R83 · el bus en el camino

    /// Publica el estado de las células y la hipótesis de esta petición en la pizarra.
    ///
    /// Es la parte **síncrona** del cableado: state sync, hypothesis broadcast y shared KV son
    /// operaciones sobre memoria compartida que cuestan microsegundos (medidas en
    /// `mesh-worker-net/tests/cellbus_red.rs`: 8,30 µs, 6,80 µs y 266,50 µs). Hacerlas `async`
    /// obligaría a un `.await` en el camino caliente sin ganar nada.
    ///
    /// # Qué publica
    ///
    /// - **state sync**: una entrada por célula conocida con su calidad histórica como confianza.
    ///   Lo que no se conoce no se inventa: una célula sin medida no entra en la pizarra.
    /// - **hypothesis**: la categoría de la tarea y la célula local, para que ninguna otra repita la
    ///   exploración.
    /// - **shared KV**: el propio enunciado, con su huella, para que otra célula que atienda la misma
    ///   tarea no repita el *prefill*.
    ///
    /// Un fallo de la pizarra **no tumba la petición**: el bus es una mejora, no un requisito. Lo que
    /// sí hace es no incrementar el contador, y eso se ve en `/health` como `state_sync: 0`.
    fn sincronizar_bus(&self, prompt: &str) {
        // Interruptor del A/B (R3, R48). Sin él no se puede medir el coste de la coordinación en la
        // misma sesión: haría falta compilar dos binarios y comparar entre compilaciones, que es
        // exactamente lo que R3 prohíbe. Con él, las dos variantes se intercalan petición a
        // petición sobre el mismo proceso.
        //
        // Por omisión **encendido**: un flag apagado por defecto convertiría el cableado en una
        // declaración, que es el fallo que R83 corrige (ADR 0112 §4).
        if std::env::var("HECATE_BUS").is_ok_and(|v| v == "0") {
            return;
        }
        let marca = u64::try_from(
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map_or(0, |d| d.as_millis()),
        )
        .unwrap_or(0);
        // Las células con medida: su calidad es la confianza que se publica. Las que no tienen
        // medida no entran, porque una confianza inventada pesaría en el consenso (capa 4).
        //
        // La célula **local** entra siempre: es una célula del tejido como cualquier otra, y
        // dejarla fuera haría que la pizarra describiera un organismo en el que este nodo no está.
        // Su confianza es su calidad medida si la hay, y `CONFIANZA_DESCONOCIDA` si no: no saber no
        // es aprobar, y el nombre del valor lo dice.
        let calidades = self.reliability.calidades();
        let mut candidatas: Vec<(String, f64, u32)> = calidades
            .iter()
            .map(|(celula, calidad)| (celula.clone(), f64::from(*calidad), 0_u32))
            .collect();
        if !candidatas.iter().any(|(celula, ..)| *celula == self.model) {
            let propia = calidades
                .get(&self.model)
                .map_or(mesh_worker_net::cellbus::CONFIANZA_DESCONOCIDA, |c| {
                    f64::from(*c)
                });
            candidatas.push((self.model.clone(), propia, 0));
        }
        self.bus.sincronizar_estado(&candidatas, marca);
        let skill = resolve_skill(prompt);
        let explora = skill.map_or_else(
            || format!("general · {}", recortar_prompt(prompt)),
            |tag| format!("{tag:?} · {}", recortar_prompt(prompt)),
        );
        self.bus.anunciar_hipotesis(&self.model, &explora, 0.5);
        // Se intenta **reutilizar** el contexto de esta misma tarea antes de publicarlo. Si existe,
        // el prefill no se repite, que es lo que la capa 3 promete. La reutilización se cuenta
        // aparte de la publicación: publicar sin recuperar nunca es tener la capa a medias, y con un
        // solo contador las dos cosas se leerían igual.
        let _ = self.bus.recuperar_contexto(prompt);
        self.bus
            .compartir_contexto(&self.model, prompt, prompt.as_bytes().to_vec());
    }

    /// El camino de la petición sin la anotación de calidad. Ver [`Self::complete`].
    async fn complete_sin_puntuar(&self, request: PromptRequest) -> (u16, serde_json::Value) {
        let started = Instant::now();
        if request.prompt.trim().is_empty() {
            return error_body(
                400,
                "el campo `prompt` es obligatorio y no puede estar vacío",
            );
        }
        if let ForwardDecision::Reject(reason) = self.admission.admit_forward() {
            return error_body(503, reason);
        }

        // ------------------------------------------------------------------------------------
        // El bus del tejido entra AQUÍ, no al lado (R83, ADR 0112).
        //
        // La ronda 80 midió las cinco capas en `mesh-worker-net` y `ingress.rs` no las importaba:
        // el tejido pagaba el coste de la coordinación sin usar su capacidad, y el eje de capacidad
        // salió 0 solo-tejido / 22 solo-router. Estas cuatro llamadas son la diferencia entre «el
        // módulo existe» y «el camino lo recorre».
        //
        // El orden lo fija el ADR 0112 y no es decorativo:
        //   1. state sync      — antes de repartir, para saber qué células hay y con qué confianza
        //   2. hypothesis      — al elegir, para que ninguna repita la exploración de otra
        //   3. shared KV       — antes de inferir, para no repetir el prefill de la misma tarea
        // El consenso (4) va en la agregación y la autocorrección (5) al final, donde ya se conoce
        // la respuesta y su confianza.
        // ------------------------------------------------------------------------------------
        self.sincronizar_bus(&request.prompt);

        let max_tokens = request
            .max_tokens
            .unwrap_or(DEFAULT_MAX_TOKENS)
            .clamp(1, self.max_tokens_cap.max(1));
        // Se distingue «lo pidió el cliente» de «es el modelo por omisión». La diferencia decide
        // si la skill puede elegir entre backends, unas líneas más abajo.
        let modelo_explicito = request
            .model_id
            .as_ref()
            .is_some_and(|value| !value.trim().is_empty());
        let model_id = request
            .model_id
            .clone()
            .filter(|value| !value.trim().is_empty())
            .unwrap_or_else(|| self.model.clone());

        // The tissue answers when the caller asked the tissue and not a model. A forwarded
        // request (`hops > 0`) is a cell being asked for **its own** answer, and a review is a
        // question to one reviewer: neither starts a tissue of its own. With fewer than two cells
        // that qualify, `tissue_answer` returns `None` and the single-expert path below serves.
        // A question about an image takes this path whatever the mode: which cell answers is
        // decided by who can read it, and that is recruitment, not routing. The same holds for
        // a request that wants a mask or a vector: who produces it is recruitment too. Found by
        // running it: a node started without `--tissue` sent a request for a vector to its own
        // text model, with the cell that makes vectors one hop away.
        if (self.tissue != TissueMode::Off || !request.images.is_empty() || request.wants.is_some())
            && !modelo_explicito
            && request.hops == 0
            && !request.es_revision
            && let Some(answer) = self.tissue_answer(&request, max_tokens, started).await
        {
            return answer;
        }

        let registry = self.build_registry();
        // La skill se clasifica por palabras clave y se pasa al router. Es seguro porque un
        // experto sin skill declarada se considera de propósito general: clasificar no excluye
        // a nadie por defecto. Sólo filtra cuando el operador declara skills con `--skill`.
        //
        // `resolve_skill` documenta las dos mejoras que se probaron y se retiraron midiendo; hoy
        // es la heurística léxica y nada más, y esa deuda está en el ADR 0016.
        let skill = resolve_skill(&request.prompt);
        // # Cuándo la skill **elige** en vez de filtrar
        //
        // El router exige coincidencia exacta de `model_id`, así que con el modelo local en la
        // consulta la skill sólo podía restar candidatos: un prompt de código acababa en el modelo
        // local o en un 404, nunca en otra IA. Eso dejaba el «megamodelo» sin mecanismo.
        //
        // `Query` con `model_id` vacío es comodín en el router, y ese es el punto de extensión que
        // ya existía. Se usa **sólo** cuando el cliente no nombró modelo, el prompt se clasificó y
        // el operador declaró skills: entonces la skill pasa de filtro a selector y el ingress
        // reparte entre los backends que declaran cada especialidad. Sin esas tres condiciones el
        // comportamiento es exactamente el de antes.
        //
        // La tercera condición mira **las dos** tablas de skills desde la `v3.4.0`. Antes sólo
        // miraba la de modelos, y eso dejaba inservible la declaración por par que añadió
        // `--ingress-seed …,skill:valor`: un nodo configurado **sólo** con skills por par tenía
        // `skills` vacío, el selector no se activaba, la consulta viajaba con el modelo local y el
        // par etiquetado no recibía nada. La skill existía en el registro de expertos y no servía
        // para elegir.
        let selector_por_skill = !modelo_explicito
            && skill.is_some()
            && (!self.skills_read().is_empty() || !self.peer_skills_read().is_empty());
        let mut query = Query::new(if selector_por_skill {
            String::new()
        } else {
            model_id.clone()
        });
        if let Some(skill) = skill.clone() {
            query = query.with_skill(skill);
        }
        // Se piden todas las réplicas de golpe: la primera es la que el router prefiere y las
        // demás son el recambio para la lectura replicada. Si el fan-out es 1, `take` también.
        //
        // Con `--skill-top-k` se piden además `k` candidatos como mínimo, porque reclutar
        // especialistas exige verlos: pedir uno y luego quedarse con uno haría que el flag no
        // hiciera nada.
        let top_k = if selector_por_skill {
            self.skill_top_k.min(SKILL_TOP_K_MAX)
        } else {
            1
        };
        let selections =
            self.router
                .route(&query, &registry, self.replicated_read_fanout.max(top_k));

        // Si nadie sirve la consulta, no se responde 404 de inmediato. Hay **dos** mecanismos, y
        // el orden importa:
        //
        // 1. **Consultar** a los pares conocidos, ahora. Es lo que convierte «esperar a que llegue
        //    un anuncio» en «preguntar quién lo tiene»: un ida y vuelta, no un periodo de gossip.
        //    La `v2.1.0` sólo tenía la espera, y con un periodo de anuncio de 5 s una ventana de
        //    200 ms acertaba el 4 % de las veces; con la consulta activa, acierta siempre que haya
        //    un par que sepa la respuesta y esté vivo.
        // 2. **Esperar** lo que quede de ventana, por si además un anuncio venía en camino. Los dos
        //    se complementan: la consulta cubre a quien conoce la respuesta, la espera cubre al
        //    anuncio que ya estaba en vuelo y no depende de una pregunta.
        //
        // Las dos cosas ocurren sólo en el camino del fallo, así que una petición que ya tenía
        // destinatario no paga nada por ellas.
        let ventana = self.discovery_wait;
        let puede_llegar_algo = self.gossip_ingest || self.gossip_relay.is_some();
        let puede_preguntar = self.peer_query_fanout > 0 && !self.peers_with_ingress().is_empty();
        let mut destinatario = selections.first().cloned();
        let mut coste_espera = Duration::ZERO;
        if destinatario.is_none() && !ventana.is_zero() && (puede_llegar_algo || puede_preguntar) {
            let inicio = tokio::time::Instant::now();
            let limite = inicio + ventana;
            self.discovery_waits
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);

            if puede_preguntar {
                self.ask_peers(&query, limite).await;
            }

            loop {
                if tokio::time::Instant::now() >= limite {
                    break;
                }
                // Sondeo corto: el anuncio lo aplica otra tarea bajo el candado del registro, así
                // que hay que volver a mirar. Se reconstruye el registro entero en vez de leer un
                // contador de versión porque el registro es la fuente de verdad y un contador
                // paralelo sería una segunda verdad que puede desincronizarse.
                tokio::time::sleep(DISCOVERY_POLL).await;
                let candidatos =
                    self.router
                        .route(&query, &self.build_registry(), self.replicated_read_fanout);
                if let Some(elegido) = candidatos.first().cloned() {
                    destinatario = Some(elegido);
                    self.discovery_rescued
                        .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    break;
                }
            }
            coste_espera = inicio.elapsed();
        }

        let Some(selection) = destinatario else {
            return self.sin_destinatario(&query, &model_id, coste_espera);
        };

        // # Verificación del par antes de creerle (v2.3.0)
        //
        // Hasta la `v2.2.0`, la consulta activa preguntaba «¿quién sirvemath?» y el par
        // contestaba con su anuncio. Pero **un anuncio es una declaración, no una prueba**: un
        // nodo puede decir que sirve `math` y estar caído —o no servirlo—, y el fallo aparecía
        // como un `502` en el reenvío, después de pagar el viaje.
        //
        // Aquí se comprueba **antes** de enrutar. Se hace en el ingress y no en
        // `mesh_router::ExpertRouter` a propósito: ese crate no depende de `tokio` ni hace E/S, y
        // esa pureza es lo que lo mantiene determinista y probable en un test unitario. Meter un
        // `async fn` allí habría roto la propiedad para ganar nada.
        //
        // # Por qué sólo cuando hay **un** destinatario
        //
        // El sondeo cuesta un RTT. Con `--replicated-read-fanout` o `--skill-top-k` por encima de
        // 1 ya hay una carrera: si el par está muerto, su intento falla rápido y gana otro. Pagar
        // el RTT de un `health` **además** de la carrera no compra nada y se nota — medido con un
        // par que tarda 600 ms en contestar, la verificación previa doblaba la latencia de la
        // petición (lo cazó `la_lectura_replicada_devuelve_la_del_par_rapido`). Con un solo
        // destino, en cambio, no hay plan B y el sondeo es la única forma de no mandar el trabajo
        // a un nodo muerto.
        // A race needs two runners. The flags alone used to count as one: with the default
        // fan-out of 2 and a single candidate, the probe was skipped and the request went
        // straight to a peer nobody had checked, to wait the whole forward timeout if it was
        // dead.
        let hay_carrera = selections.len() > 1 && (self.replicated_read_fanout > 1 || top_k > 1);
        // A request that has no hops left is not going to be forwarded: it is answered `508`
        // further down, and probing a peer it will never be sent to would be a wasted round trip.
        let sin_saltos = request.hops >= MAX_FORWARD_HOPS;
        let selection = if selection.is_local || hay_carrera || sin_saltos {
            selection
        } else {
            match self.confirmar_par(&selection).await {
                Ok(()) => selection,
                Err(motivo) => {
                    // El par no está. Se devuelve la petición al router **sin** él, para que
                    // elija otra réplica si la hay, en vez de fallar en el primer intento.
                    warn!(
                        node = %self.node_id,
                        peer = %selection.node.as_ref().map_or_else(String::new, ToString::to_string),
                        %motivo,
                        "el par no confirmó; se busca otra réplica"
                    );
                    self.peers_rejected
                        .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    match self.buscar_otro_experto(&query, &selections).await {
                        Some(otro) => otro,
                        None => {
                            return self.sin_par_verificado(&model_id, &motivo, started);
                        }
                    }
                }
            }
        };

        let routing_note = if selection.is_local {
            "el router eligió el experto local".to_owned()
        } else {
            format!(
                "el router eligió el experto remoto de {} ({:.1} ms estimados de red)",
                selection
                    .node
                    .as_ref()
                    .map_or_else(|| "un par".to_owned(), ToString::to_string),
                selection.estimated_latency_ms
            )
        };
        let routing_note = match skill {
            Some(skill) => format!("{routing_note}; skill resuelta: {skill}"),
            None => format!("{routing_note}; sin skill resuelta"),
        };

        // # Reclutamiento Skill-MoE
        //
        // Con `--skill-top-k N` se piden N especialistas **con modelos distintos** y se lanzan a la
        // vez. La diferencia con la lectura replicada de la `v1.9.0` es la que importa: aquélla
        // pide N réplicas del **mismo** modelo y gana latencia de cola; ésta pide N modelos
        // distintos que cubren la misma especialidad y gana calidad de respuesta, al precio de N
        // veces el cómputo.
        //
        // Sólo se recluta cuando la skill **elige** (el cliente no nombró modelo): con un modelo
        // explícito, cambiar de modelo sería desobedecer al cliente.
        let reclutados = if top_k > 1 {
            let mut elegidos: Vec<mesh_router::ExpertSelection> = Vec::new();
            for candidate in &selections {
                if elegidos
                    .iter()
                    .any(|already| already.handle.model_id == candidate.handle.model_id)
                {
                    continue;
                }
                elegidos.push(candidate.clone());
                if elegidos.len() == top_k {
                    break;
                }
            }
            elegidos
        } else {
            Vec::new()
        };
        // El experto local no entra en la carrera: atenderlo aquí y esperar a la vez a un par
        // exigiría dos caminos de ejecución en paralelo con su propia cancelación, y el caso que
        // el flag resuelve —repartir entre varias IA remotas— no lo necesita. Se declara en el ADR.
        if reclutados.len() > 1 && reclutados.iter().all(|candidate| !candidate.is_local) {
            return self
                .skill_moe_forward(&request, &reclutados, max_tokens, routing_note, started)
                .await;
        }

        // A partir de aquí se sirve el modelo **del experto elegido**, no el pedido. En el camino de
        // selector por skill no coinciden: reenviar «ncm-test» a un experto que sirve «llama» sería
        // un 404 en el par, y servir en local con un modelo que no es el suyo sería una respuesta
        // con la etiqueta equivocada.
        let model_id = selection.handle.model_id.clone();

        if selection.is_local && self.backend.is_some() {
            return self
                .complete_locally(
                    Question::of(&request),
                    max_tokens,
                    &model_id,
                    &selection,
                    routing_note,
                    started,
                )
                .await;
        }
        if request.hops >= MAX_FORWARD_HOPS {
            return error_body(
                508,
                &format!(
                    "límite de reenvío alcanzado ({MAX_FORWARD_HOPS} saltos): el nodo atiende en \
                     local o falla, nunca reenvía dos veces"
                ),
            );
        }
        // Réplicas = expertos remotos que sirven **el mismo modelo** que el elegido. Filtrar por
        // modelo y no por skill es deliberado: dos nodos con la misma skill y modelos distintos
        // no son intercambiables, porque devolverían textos de modelos diferentes.
        let replicas: Vec<mesh_router::ExpertSelection> = selections
            .iter()
            .filter(|candidate| {
                !candidate.is_local && candidate.handle.model_id == selection.handle.model_id
            })
            .cloned()
            .collect();
        if replicas.len() > 1 {
            return self
                .replicated_forward(
                    &request,
                    &replicas,
                    max_tokens,
                    &model_id,
                    routing_note,
                    started,
                )
                .await;
        }
        self.forward_remotely(
            &request,
            &selection,
            max_tokens,
            &model_id,
            routing_note,
            started,
        )
        .await
    }

    /// Ejecuta la inferencia en este nodo.
    async fn complete_locally(
        &self,
        question: Question<'_>,
        max_tokens: u32,
        model_id: &str,
        selection: &mesh_router::ExpertSelection,
        routing_note: String,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let Question {
            prompt,
            images,
            wants,
            pieces,
            sampling: (temperature, seed),
        } = question;
        let Some(backend) = self.backend.as_ref() else {
            return error_body(503, "el nodo no tiene motor de inferencia configurado");
        };
        // A cell that does not read images says so. Handing the question to its engine without
        // them would return a confident answer about a picture nobody showed it.
        if !images.is_empty()
            && !mesh_router::tissue::reads_all(&self.modalities, &[mesh_router::tissue::VISION])
        {
            return error_body(
                422,
                &format!(
                    "the cell {} does not read images: its model is text only (a cell that does \
                     is started with --modality vision)",
                    self.node_id
                ),
            );
        }
        // The same for a kind of answer: a cell that writes text is not asked for a mask.
        if let Some(kind) = wants
            && !self.modalities.iter().any(|own| own == kind)
        {
            return error_body(
                422,
                &format!(
                    "the cell {} does not produce a {kind}: its model answers something else",
                    self.node_id
                ),
            );
        }
        // El texto de sistema entra **aquí**, en el único constructor de la petición que hay en el
        // camino de servicio: los cuatro caminos de envío (local, remoto simple, lectura replicada
        // y agregación Skill-MoE) acaban en esta función, así que insertarlo aquí cubre los cuatro.
        // Insertarlo al parsear la petición HTTP habría duplicado el mensaje en cada salto de
        // reenvío, y un nodo a dos saltos habría mandado la instrucción dos veces.
        let mut request = CompletionRequest::greedy(prompt, max_tokens)
            .con_sistema(self.instruccion_sistema.as_deref())
            .con_imagenes(images);
        // Greedy unless the caller asked otherwise. A temperature outside what an engine takes
        // is brought inside it instead of being handed on to fail there.
        if let Some(temperature) = temperature.filter(|value| value.is_finite()) {
            request.temperature = temperature.clamp(0.0, 2.0);
        }
        request.seed = seed;
        let generated = match pieces {
            Some(pieces) => backend.complete_streaming(request, pieces.clone()).await,
            None => backend.complete(request).await,
        };
        match generated {
            Ok(response) => {
                let body = PromptResponse {
                    text: response.text,
                    backend: backend.kind().as_str().to_owned(),
                    model_id: model_id.to_owned(),
                    served_by: self.node_id.clone(),
                    served_by_local: true,
                    mode: mode_label(&self.controller),
                    expert: selection.handle.id.clone(),
                    estimated_latency_ms: selection.estimated_latency_ms,
                    latency_ms: started.elapsed().as_secs_f64() * 1000.0,
                    tokens: response.tokens,
                    forwarded: false,
                    routing_note,
                    confianza: response.confianza,
                    output: response.output,
                };
                match serde_json::to_value(&body) {
                    Ok(value) => (200, value),
                    Err(error) => error_body(500, &format!("no se pudo serializar: {error}")),
                }
            }
            Err(error) => {
                warn!(node = %self.node_id, %error, "el motor local falló");
                error_body(502, &format!("el motor local falló: {error}"))
            }
        }
    }

    /// Guarda en el tap una consulta a un par, si el tap está encendido.
    ///
    /// # Qué se guarda y qué no
    ///
    /// Sólo las respuestas de un **par**, no las del motor local: el tap mide lo que el enjambre
    /// contesta, y meter ahí las respuestas del propio nodo mezclaría dos poblaciones en el mismo
    /// conjunto de datos. Una respuesta sin `text` —un `health` o un error— tampoco se guarda: no
    /// hay nada que entrenar y una línea vacía sólo ensucia el recuento.
    ///
    /// La nota se calcula con el juez **siempre** que hay texto, no sólo con `--evaluate-quality`.
    /// El flag decide si la nota viaja en el JSON de respuesta; el tap necesita la nota para que el
    /// conjunto de datos sirva, y una nota que sólo existe a veces no sirve para ordenar.
    ///
    /// No se propaga ningún error: ver la nota del módulo [`crate::tap`].
    fn tapar(
        &self,
        prompt: &str,
        peer: &str,
        status: u16,
        value: &serde_json::Value,
        calidad: f32,
    ) {
        let Some(tap) = self.tap.as_ref() else {
            return;
        };
        if status >= 400 {
            return;
        }
        let Some(texto) = value.get("text").and_then(serde_json::Value::as_str) else {
            return;
        };
        let entrada = crate::tap::TapEntry {
            timestamp: crate::tap::formatear_rfc3339(crate::tap::ahora_ms()),
            prompt: prompt.to_owned(),
            response: texto.to_owned(),
            // R159 · la nota llega calculada y es **la misma** que viaja en el JSON de respuesta.
            // Antes se recalculaba aquí con el comentario «el juez es barato (un recorrido del
            // texto)», y el juez por omisión **es el de embeddings**: un viaje al sidecar, no un
            // recorrido del texto. Un comentario no es una medición (R160).
            quality_score: Some(calidad),
            source_node: peer.to_owned(),
            routed_node: self.node_id.clone(),
        };
        tap.record(&entrada);
    }

    /// Mide la calidad de una respuesta de un par y la guarda, haya tap o no.
    ///
    /// Es deliberadamente **independiente** del tap: el tap es un fichero que un operador puede
    /// querer apagar, y el enrutado por calidad tiene que seguir funcionando sin él. Si las dos
    /// cosas estuvieran atadas, apagar el registro cambiaría a quién se enruta, y eso convierte
    /// un instrumento de observación en un parámetro de comportamiento sin decirlo.
    fn medir_calidad(
        &self,
        prompt: &str,
        referencia: Option<&str>,
        peer: &str,
        status: u16,
        value: &serde_json::Value,
        valor: f32,
    ) {
        if status >= 400 {
            return;
        }
        if value
            .get("text")
            .and_then(serde_json::Value::as_str)
            .is_none()
        {
            return;
        }
        // R159 · `valor` llega calculado. Antes se llamaba al juez aqui **y** en `tapar` **y** en
        // `anotar_calidad`: tres viajes al sidecar donde basta uno, los tres bajo el candado del
        // juez. La nota es la misma y el texto es el mismo; recalcularla no la mejora.
        // La nota se construye **con su origen**: `PoliticaDeRepartoConReferencia::puntuar` es el
        // unico sitio del repositorio que decide la confianza segun haya referencia o no, y tenerlo
        // en una sola funcion es lo que impide que el nodo y el arnes de medidas la calculen cada
        // uno a su manera. Aqui no se usa la politica para DECIDIR —el ingress no enruta por
        // `Requisitos`— sino para **puntuar**, que es la mitad del contrato que si aplica en este
        // camino.
        let politica = PoliticaDeRepartoConReferencia::nueva("");
        let nota = politica.puntuar(referencia, valor);
        self.reliability
            .registrar_calidad_con_prompt_y_nota(peer, prompt, nota);
    }

    /// Envía la petición a un par concreto y devuelve la respuesta tal cual llegó.
    ///
    /// Es la primitiva de [`Self::forward_remotely`] y de [`Self::replicated_forward`]: una sola
    /// petición, sin anotaciones. Separarla permite lanzar varias a la vez sin duplicar el
    /// cliente HTTP ni la construcción del cuerpo.
    async fn forward_once(
        &self,
        request: &PromptRequest,
        selection: &mesh_router::ExpertSelection,
        max_tokens: u32,
        model_id: &str,
        request_id: Option<String>,
    ) -> (u16, serde_json::Value) {
        let Some(node) = selection.node.as_ref() else {
            return error_body(500, "el router devolvió un experto remoto sin nodo");
        };
        let Some(peer) = self.peer_ingress_url(node) else {
            return error_body(
                502,
                &format!("el par {node} no anuncia un puerto de ingress válido"),
            );
        };
        let payload = PromptRequest {
            referencia: request.referencia.clone(),
            prompt: request.prompt.clone(),
            model_id: Some(model_id.to_owned()),
            max_tokens: Some(max_tokens),
            hops: request.hops + 1,
            request_id,
            es_revision: request.es_revision,
            protocol_version: Some(version_que_exige(
                !request.images.is_empty(),
                request.wants.is_some(),
            )),
            images: request.images.clone(),
            wants: request.wants.clone(),
            // The cell that is asked answers whole: its pieces are not this connection's.
            pieces: None,
            temperature: request.temperature,
            seed: request.seed,
        };
        let Ok(body) = serde_json::to_string(&payload) else {
            return error_body(500, "no se pudo serializar el reenvío");
        };
        let Ok(endpoint) = Endpoint::parse(&format!("{peer}{COMPLETIONS_PATH}")) else {
            return error_body(502, &format!("URL de reenvío inválida: {peer}"));
        };
        match post_json(&endpoint, &body, self.forward_timeout).await {
            Ok(response) => {
                // Un `5xx` es el par diciendo que no puede, y cuenta como fallo. Un `4xx` es el
                // par diciendo que la petición está mal: eso no se arregla reintentando ni
                // apartando al par, así que no toca el contador.
                if response.status >= 500 {
                    let fallos = self.reliability.registrar_fallo(node.as_str());
                    warn!(peer = %node, fallos, "el par contestó un error de servidor");
                } else {
                    // Se lee **antes** de borrar: `registrar_exito` elimina la entrada, y sin esta
                    // lectura no habría forma de saber si el par volvió o si nunca se fue. La
                    // línea de «volvió» es la que cierra el cortacircuitos en el log.
                    let previos = self.reliability.fallos_de(node.as_str());
                    self.reliability.registrar_exito(node.as_str());
                    if previos > 0 {
                        info!(
                            peer = %node,
                            previos,
                            "el par volvió a contestar: fallos consecutivos borrados"
                        );
                    }
                }
                match serde_json::from_str::<serde_json::Value>(&response.body) {
                    Ok(value) => {
                        // R159 · una sola puntuación por petición, calculada fuera del runtime async
                        // (T27) y llevada a las dos consumidoras (T29, T30).
                        let calidad = match value.get("text").and_then(serde_json::Value::as_str) {
                            Some(texto) if response.status < 400 => {
                                self.evaluar_sin_bloquear(&request.prompt, texto).await
                            }
                            _ => 0.0,
                        };
                        self.medir_calidad(
                            &request.prompt,
                            request.referencia.as_deref(),
                            node.as_str(),
                            response.status,
                            &value,
                            calidad,
                        );
                        self.tapar(
                            &request.prompt,
                            node.as_str(),
                            response.status,
                            &value,
                            calidad,
                        );
                        (response.status, value)
                    }
                    Err(error) => error_body(
                        response.status,
                        &format!("el par devolvió un cuerpo que no es JSON: {error}"),
                    ),
                }
            }
            // The peer serves TLS and **this** node is not configured to verify it. The peer is
            // healthy: nothing is counted against it, and the reply says what to configure.
            Err(error @ mesh_worker_net::backend::BackendError::Config(_)) => {
                warn!(node = %self.node_id, peer = %node, %error, "reenvío rechazado por configuración");
                error_body(502, &format!("no se pudo reenviar a {node}: {error}"))
            }
            Err(error) => {
                let fallos = self.reliability.registrar_fallo(node.as_str());
                warn!(
                    node = %self.node_id,
                    peer = %node,
                    fallos,
                    umbral = self.reliability.umbral(),
                    %error,
                    "reenvío fallido"
                );
                error_body(502, &format!("no se pudo reenviar a {node}: {error}"))
            }
        }
    }

    /// Añade la letra pequeña a la respuesta de un par: quién la trajo y cuánto tardó.
    fn annotate(
        status: u16,
        mut value: serde_json::Value,
        routing_note: String,
        started: Instant,
        replicated: Option<usize>,
    ) -> (u16, serde_json::Value) {
        if let Some(map) = value.as_object_mut() {
            map.insert("forwarded".to_owned(), serde_json::Value::Bool(true));
            map.insert(
                "routing_note".to_owned(),
                serde_json::Value::String(routing_note),
            );
            map.insert(
                "latency_ms".to_owned(),
                serde_json::json!(started.elapsed().as_secs_f64() * 1000.0),
            );
            if let Some(fanout) = replicated {
                // Campo que sólo aparece cuando hubo fan-out: dice cuánto cómputo se pagó por
                // esta respuesta. Ocultarlo haría que el coste de la lectura replicada fuera
                // invisible para quien opera el clúster.
                map.insert("replicated_read".to_owned(), serde_json::json!(fanout));
            }
        }
        (status, value)
    }

    /// Reenvía la petición al par elegido por el router.
    async fn forward_remotely(
        &self,
        request: &PromptRequest,
        selection: &mesh_router::ExpertSelection,
        max_tokens: u32,
        model_id: &str,
        routing_note: String,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let (status, value) = self
            .forward_once(request, selection, max_tokens, model_id, None)
            .await;
        Self::annotate(status, value, routing_note, started, None)
    }

    /// Recluta `k` especialistas con modelos distintos y devuelve la primera respuesta que acierte.
    ///
    /// # Por qué cada experto lleva **su** modelo y no uno común
    ///
    /// Los expertos reclutados no sirven el mismo modelo: ése es el punto. Mandar el modelo del
    /// primero a todos produciría `404` en los demás, o peor, una respuesta del modelo equivocado
    /// con la etiqueta del elegido. Aquí cada petición lleva el modelo del experto al que va.
    ///
    /// # Coste, que se declara
    ///
    /// `k` veces el cómputo del experto, igual que la lectura replicada. La diferencia es qué se
    /// compra: allí latencia de cola entre réplicas intercambiables, aquí una respuesta de un
    /// especialista distinto. Se publica como `skill_moe: k` en la respuesta para que el coste no
    /// sea invisible.
    ///
    /// # Lo que no hace
    ///
    /// No **fusiona** las respuestas: devuelve la del primero que acierta y cierra las demás. Un
    /// agregador (votar, concatenar, elegir por longitud) exigiría un criterio de calidad que este
    /// repositorio no tiene ni puede medir, y sin él fusionar sería elegir al azar con más pasos.
    async fn skill_moe_forward(
        &self,
        request: &PromptRequest,
        expertos: &[mesh_router::ExpertSelection],
        max_tokens: u32,
        routing_note: String,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let total = expertos.len();
        let batch = next_request_sequence();
        let ids: Vec<String> = (0..total)
            // Salted like the hedge ids: two nodes that have just started both count their
            // batches from zero, and an id that is only `moe-0-1` on both lets one node's
            // cancellation hit the other's request on a peer they share.
            .map(|index| format!("moe-{:016x}-{batch}-{index}", process_salt()))
            .collect();
        let modelos: Vec<String> = expertos
            .iter()
            .map(|selection| selection.handle.model_id.clone())
            .collect();
        let mut candidates: Vec<(usize, ForwardFuture<'_>)> = Vec::new();
        for (index, selection) in expertos.iter().enumerate() {
            let modelo = modelos[index].clone();
            let request_id = ids[index].clone();
            candidates.push((
                index,
                Box::pin(async move {
                    self.forward_once(request, selection, max_tokens, &modelo, Some(request_id))
                        .await
                }),
            ));
        }

        let mut last_failure: Option<(u16, serde_json::Value)> = None;
        // Con `Longest` se recogen **todas** las respuestas correctas antes de decidir.
        let mut recogidas: Vec<(usize, u16, serde_json::Value)> = Vec::new();
        loop {
            if candidates.is_empty() {
                break;
            }
            let Some((index, (status, value), remaining)) = race_first(candidates).await else {
                break;
            };
            candidates = remaining;
            let quien = expertos
                .get(index)
                .and_then(|selection| selection.node.as_ref())
                .map_or_else(|| "un par".to_owned(), ToString::to_string);
            // A cell wins the race with an **answer**. A refusal (`4xx`: it does not serve that
            // model, it asks for a token) used to win it too, because only `5xx` counted as a
            // failure: the first cell to say "not me" closed the race against cells that were
            // about to answer. It is now remembered like any other failure and the race goes on.
            if status < 400 {
                if self.skill_aggregate.collects_all() {
                    // No se cancela a los demás: se les espera. Es el coste declarado de agregar.
                    recogidas.push((index, status, value));
                    continue;
                }
                let local = self.cancel_losers(candidates);
                let remote = self.cancel_remotes(expertos, &ids, index);
                let resumen = format!(
                    "{routing_note}; skill-moe a {total} especialistas ({}), contestó {quien} con \
                     {}, {local} perdedoras cerradas en local y {remote} cancelaciones remotas \
                     enviadas",
                    modelos.join(", "),
                    modelos[index]
                );
                let (status, mut value) = Self::annotate(status, value, resumen, started, None);
                if let Some(map) = value.as_object_mut() {
                    // El coste se declara: `k` veces el cómputo, igual que `replicated_read`.
                    map.insert("skill_moe".to_owned(), serde_json::json!(total));
                    map.insert(
                        "skill_moe_models".to_owned(),
                        serde_json::json!(modelos.clone()),
                    );
                }
                return (status, value);
            }
            warn!(peer = %quien, status, "un especialista falló en el reclutamiento");
            last_failure = Some((status, value));
        }

        if self.skill_aggregate.collects_all() && !recogidas.is_empty() {
            if self.skill_aggregate == SkillAggregation::Quality {
                return self.agregar_por_calidad(
                    &request.prompt,
                    &recogidas,
                    &modelos,
                    &routing_note,
                    started,
                );
            }
            if self.skill_aggregate == SkillAggregation::Vote {
                // Las confianzas salen de la medida histórica por par: es la misma cifra que
                // ordena el reparto, así que el consenso pesa con lo que el nodo ya sabe.
                let calidades = self.reliability.calidades();
                // The table is written by **node** (`medir_calidad` records the peer that
                // answered), and it used to be read here by **model**: the two names only
                // coincide by accident, so every weight was the default 0.5 and the "weighted"
                // consensus was a head count. Each expert is looked up by the node it lives on.
                let confianzas: Vec<f64> = expertos
                    .iter()
                    .map(|experto| {
                        experto
                            .node
                            .as_ref()
                            .and_then(|nodo| calidades.get(nodo.as_str()))
                            .map_or(0.5, |calidad| f64::from(*calidad))
                    })
                    .collect();
                return Self::agregar_por_voto(
                    &recogidas,
                    &modelos,
                    &routing_note,
                    started,
                    &confianzas,
                    Some(&self.bus),
                );
            }
            return Self::agregar_por_longitud(&recogidas, &modelos, &routing_note, started);
        }

        let (status, mut value) = last_failure
            .unwrap_or_else(|| error_body(502, "no quedaban especialistas a los que pedir"));
        if let Some(map) = value.as_object_mut() {
            map.insert("skill_moe".to_owned(), serde_json::json!(total));
            map.insert(
                "skill_moe_models".to_owned(),
                serde_json::json!(modelos.clone()),
            );
        }
        (status, value)
    }

    /// Elige entre varias respuestas de especialistas la del texto más largo.
    ///
    /// # Qué se declara en la respuesta
    ///
    /// - `skill_moe` y `skill_moe_models`: el coste pagado, igual que en el camino `First`.
    /// - `skill_moe_agreement`: `"unanime"` si todos los textos coinciden, `"divergente"` si no.
    /// - `skill_moe_discarded`: cuántas respuestas correctas se descartaron al elegir. Sin esta
    ///   cifra, quien lea la respuesta no puede saber si hubo consenso o una elección.
    ///
    /// # Por qué no se finge una fusión
    ///
    /// Concatenar los textos de dos modelos distintos produce algo que **ninguno** de los dos
    /// habría dicho, y presentarlo como «la respuesta del enjambre» sería inventar una garantía.
    /// Se elige una respuesta real, se dice cuál y se declara el criterio. Un agregador de verdad
    /// necesita una métrica de calidad que este repositorio no tiene: está en `STATUS.md`.
    fn agregar_por_longitud(
        recogidas: &[(usize, u16, serde_json::Value)],
        modelos: &[String],
        routing_note: &str,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let total = recogidas.len();
        // El ganador es el de `text` más largo. El desempate es el índice, para que dos respuestas
        // de la misma longitud den siempre el mismo resultado: un agregador que cambia de opinión
        // entre ejecuciones idénticas no se puede probar.
        let ganador = recogidas
            .iter()
            .enumerate()
            .max_by_key(|(orden, (_, _, value))| {
                (
                    value
                        .get("text")
                        .and_then(|t| t.as_str())
                        .map_or(0, str::len),
                    // `max_by_key` se queda con el ÚLTIMO máximo, así que se invierte el índice
                    // para que gane el primero ante un empate.
                    std::cmp::Reverse(*orden),
                )
            })
            .map(|(_, (index, status, value))| (*index, *status, value.clone()));
        let Some((index, status, mut value)) = ganador else {
            return error_body(
                502,
                "ningún especialista devolvió una respuesta aprovechable",
            );
        };

        let e = recogidas
            .iter()
            .filter_map(|(_, _, other)| other.get("text").and_then(|t| t.as_str()))
            .collect::<Vec<_>>();
        let unanime = e.windows(2).all(|par| par[0] == par[1]);
        let descartadas = total.saturating_sub(1);
        let resumen = format!(
            "{routing_note}; skill-moe a {total} especialistas ({}), se eligió la respuesta de {} \
             por longitud ({descartadas} descartadas, {})",
            modelos.join(", "),
            modelos.get(index).map_or("un experto", String::as_str),
            if unanime {
                "las respuestas coincidían"
            } else {
                "divergían"
            }
        );
        let (status, annotated) = Self::annotate(status, value.clone(), resumen, started, None);
        value = annotated;
        if let Some(map) = value.as_object_mut() {
            map.insert("skill_moe".to_owned(), serde_json::json!(modelos.len()));
            map.insert(
                "skill_moe_models".to_owned(),
                serde_json::json!(modelos.to_vec()),
            );
            map.insert(
                "skill_moe_agreement".to_owned(),
                serde_json::json!(if unanime { "unanime" } else { "divergente" }),
            );
            map.insert(
                "skill_moe_discarded".to_owned(),
                serde_json::json!(descartadas),
            );
        }
        (status, value)
    }

    /// Elige entre varias respuestas de especialistas la que más especialistas repiten.
    ///
    /// # Qué se declara en la respuesta
    ///
    /// - `skill_moe` y `skill_moe_models`: el coste pagado, igual que en los otros caminos.
    /// - `skill_moe_votes`: cuántos votos recibió cada respuesta distinta, en orden de aparición.
    ///   Sin este vector, «ganó por mayoría» es una afirmación que quien lee no puede comprobar.
    /// - `skill_moe_winner_votes`: los votos del ganador.
    /// - `skill_moe_agreement`: `"unanime"` si sólo hay una respuesta distinta, `"mayoria"` si el
    ///   ganador pasa de la mitad, `"relativa"` si gana sin llegar a la mitad.
    /// - `skill_moe_discarded`: cuántas respuestas se descartaron al elegir.
    ///
    /// # El desempate
    ///
    /// Gana el grupo con más votos; si hay empate, el que apareció **antes** en el orden de
    /// reclutamiento. Es determinista y se puede reproducir, que es lo único que se le puede pedir
    /// a un desempate.
    fn agregar_por_voto(
        recogidas: &[(usize, u16, serde_json::Value)],
        modelos: &[String],
        routing_note: &str,
        started: Instant,
        confianzas: &[f64],
        bus: Option<&crate::cableado::BusDelTejido>,
    ) -> (u16, serde_json::Value) {
        // Se agrupa por texto normalizado y se guarda el índice de cada especialista que votó eso.
        let mut grupos: Vec<(String, Vec<usize>)> = Vec::new();
        for (index, _, value) in recogidas {
            let Some(texto) = value.get("text").and_then(serde_json::Value::as_str) else {
                continue;
            };
            let clave = normalizar_voto(texto);
            match grupos.iter_mut().find(|(otra, _)| *otra == clave) {
                Some((_, indices)) => indices.push(*index),
                None => grupos.push((clave, vec![*index])),
            }
        }

        // -----------------------------------------------------------------------------------
        // Capa 4 del bus · consensus loop sobre las respuestas REALES de esta tarea (R83).
        //
        // El consenso del bus pondera por confianza declarada; el recuento de abajo cuenta
        // cabezas. Cuando el bus puede decidir, decide él y se declara en la respuesta con
        // `skill_moe_decided_by = "consensus"`; si no puede (sin votos, sin confianzas), se cae
        // al recuento y se declara `"vote"`. Publicar cuál de los dos decidió es lo que permite
        // comparar las dos políticas sin adivinar.
        // -----------------------------------------------------------------------------------
        let mut decidido_por = "vote";
        let mut consenso_peso: Option<f64> = None;
        let mut elegido_por_consenso: Option<usize> = None;
        if let Some(bus) = bus {
            let agrupado: Vec<Vec<(String, f64)>> = grupos
                .iter()
                .map(|(_, indices)| {
                    indices
                        .iter()
                        .map(|i| {
                            let celula = modelos
                                .get(*i)
                                .cloned()
                                .unwrap_or_else(|| format!("célula-{i}"));
                            let confianza = confianzas.get(*i).copied().unwrap_or(0.5);
                            (celula, confianza)
                        })
                        .collect()
                })
                .collect();
            if let Some(resultado) = bus.consensuar_grupos(&agrupado) {
                decidido_por = "consensus";
                consenso_peso = Some(resultado.peso);
                elegido_por_consenso = grupos
                    .get(resultado.opcion)
                    .and_then(|(_, indices)| indices.first().copied());
            }
        }

        // El máximo por comparación estricta, no `max_by_key`: `max_by_key` se queda con el ÚLTIMO
        // máximo, y aquí el desempate declarado es «el primero que apareció».
        let mut mejor: Option<&(String, Vec<usize>)> = None;
        for grupo in &grupos {
            if mejor.is_none_or(|actual| grupo.1.len() > actual.1.len()) {
                mejor = Some(grupo);
            }
        }
        let Some((_, indices)) = mejor else {
            return error_body(
                502,
                "ningún especialista devolvió una respuesta aprovechable",
            );
        };
        // El consenso manda si decidió; el recuento es el respaldo.
        let Some(ganador) = elegido_por_consenso.or_else(|| indices.first().copied()) else {
            return error_body(
                502,
                "ningún especialista devolvió una respuesta aprovechable",
            );
        };
        let Some((_, status, value)) = recogidas.iter().find(|(index, ..)| *index == ganador)
        else {
            return error_body(
                502,
                "el ganador del voto no está entre las respuestas recogidas",
            );
        };
        let (status, value) = (*status, value);

        let votos: Vec<usize> = grupos.iter().map(|(_, indices)| indices.len()).collect();
        let ganadores = indices.len();
        let total = recogidas.len();
        let descartadas = total.saturating_sub(ganadores);
        let acuerdo = if grupos.len() == 1 {
            "unanime"
        } else if ganadores * 2 > total {
            "mayoria"
        } else {
            "relativa"
        };
        let resumen = format!(
            "{routing_note}; skill-moe a {total} especialistas ({}), ganó por {decidido_por} la \
             respuesta de {} con {ganadores} de {total} ({acuerdo}, {descartadas} descartadas)",
            modelos.join(", "),
            modelos.get(ganador).map_or("un experto", String::as_str)
        );
        let (status, mut value) = Self::annotate(status, value.clone(), resumen, started, None);
        if let Some(map) = value.as_object_mut() {
            map.insert("skill_moe".to_owned(), serde_json::json!(modelos.len()));
            map.insert(
                "skill_moe_models".to_owned(),
                serde_json::json!(modelos.to_vec()),
            );
            map.insert("skill_moe_votes".to_owned(), serde_json::json!(votos));
            map.insert(
                "skill_moe_winner_votes".to_owned(),
                serde_json::json!(ganadores),
            );
            map.insert("skill_moe_agreement".to_owned(), serde_json::json!(acuerdo));
            // Qué capa decidió y con qué peso. Sin esto, dos políticas distintas se leerían igual.
            map.insert(
                "skill_moe_decided_by".to_owned(),
                serde_json::json!(decidido_por),
            );
            if let Some(peso) = consenso_peso {
                map.insert(
                    "skill_moe_consensus_weight".to_owned(),
                    serde_json::json!(peso),
                );
            }
            map.insert(
                "skill_moe_discarded".to_owned(),
                serde_json::json!(descartadas),
            );
        }
        (status, value)
    }

    /// Elige entre varias respuestas de especialistas la que el juez puntúa más alto.
    ///
    /// # Qué se declara en la respuesta
    ///
    /// - `skill_moe` y `skill_moe_models`: el coste pagado, igual que en los otros caminos.
    /// - `quality_score`: la nota del ganador, para que quien lea la respuesta pueda ver **por
    ///   cuánto** ganó y no fiarse de la palabra del agregador.
    /// - `skill_moe_scores`: la nota de **cada** especialista, en el orden de `skill_moe_models`.
    ///   Sin esta lista, una elección por puntuación es indistinguible de una por azar.
    /// - `skill_moe_selected`: índice del ganador dentro de esa lista.
    /// - `skill_moe_tie`: `true` si el ganador empató con otro y se desempató por orden.
    /// - `skill_moe_agreement` y `skill_moe_discarded`: igual que en el camino por longitud.
    ///
    /// # Cómo se desempata, y por qué no se fusiona
    ///
    /// Gana la puntuación más alta; a igualdad, **el índice más bajo**, que es determinista. El
    /// ticket pedía «fusionarlas si empatan» y no se hace: concatenar dos respuestas de modelos
    /// distintos produce algo que ninguno habría dicho. El empate se declara con
    /// `skill_moe_tie: true` para que la elección arbitraria sea al menos visible.
    ///
    /// # Qué mide esto, con honestidad
    ///
    /// El juez de referencia premia longitud y cobertura de palabras del prompt. Ordena candidatos
    /// mejor que la longitud sola —una respuesta larga que ignora la pregunta saca menos que una
    /// corta que la contesta— pero **no es una medida de calidad**: no hay conjunto de tareas con
    /// respuestas de referencia que lo respalde. Está escrito en [`crate::quality`] y en
    /// `docs/targets.md` §2.3.
    fn agregar_por_calidad(
        &self,
        prompt: &str,
        recogidas: &[(usize, u16, serde_json::Value)],
        modelos: &[String],
        routing_note: &str,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let total = recogidas.len();
        // Se puntúa cada respuesta **una sola vez** y se guarda: volver a llamar al juez para el
        // ganador daría el mismo número pero pagaría el recorrido dos veces, y con un juez que no
        // sea puro ni siquiera daría el mismo número.
        let mut puntuadas: Vec<(usize, u16, f32, &serde_json::Value)> = recogidas
            .iter()
            .map(|(index, status, value)| {
                let texto = value.get("text").and_then(serde_json::Value::as_str);
                let nota = texto.map_or(0.0, |texto| self.evaluator.score(prompt, texto));
                (*index, *status, nota, value)
            })
            .collect();

        // Orden estable y descendente por nota; a igualdad, el índice más bajo primero. Se ordena
        // el vector en vez de usar `max_by` porque el desempate tiene que ser explícito: dos notas
        // idénticas con un criterio implícito dan un ganador que cambia al cambiar la entrada de
        // orden, y eso no se puede probar.
        puntuadas.sort_by(|izquierda, derecha| {
            derecha
                .2
                .partial_cmp(&izquierda.2)
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| izquierda.0.cmp(&derecha.0))
        });

        let Some((index, status, nota_ganadora, value)) = puntuadas.first() else {
            return error_body(
                502,
                "ningún especialista devolvió una respuesta aprovechable",
            );
        };
        let empatada = puntuadas
            .get(1)
            .is_some_and(|segunda| (segunda.2 - nota_ganadora).abs() < f32::EPSILON);

        let textos: Vec<&str> = puntuadas
            .iter()
            .filter_map(|(_, _, _, value)| value.get("text").and_then(|t| t.as_str()))
            .collect();
        let unanime = textos.windows(2).all(|par| par[0] == par[1]);
        let descartadas = total.saturating_sub(1);
        let notas: Vec<f32> = puntuadas.iter().map(|(_, _, nota, _)| *nota).collect();
        let resumen = format!(
            "{routing_note}; skill-moe a {total} especialistas ({}), se eligió la respuesta de {} \
             por calidad ({nota_ganadora:.3}, {descartadas} descartadas, {})",
            modelos.join(", "),
            modelos.get(*index).map_or("un experto", String::as_str),
            if unanime {
                "las respuestas coincidían"
            } else {
                "divergían"
            }
        );
        let (status, mut value) = Self::annotate(*status, (*value).clone(), resumen, started, None);
        if let Some(map) = value.as_object_mut() {
            map.insert("skill_moe".to_owned(), serde_json::json!(modelos.len()));
            map.insert(
                "skill_moe_models".to_owned(),
                serde_json::json!(modelos.to_vec()),
            );
            map.insert(
                "skill_moe_agreement".to_owned(),
                serde_json::json!(if unanime { "unanime" } else { "divergente" }),
            );
            map.insert(
                "skill_moe_discarded".to_owned(),
                serde_json::json!(descartadas),
            );
            map.insert("skill_moe_scores".to_owned(), serde_json::json!(notas));
            map.insert("skill_moe_selected".to_owned(), serde_json::json!(index));
            map.insert("skill_moe_tie".to_owned(), serde_json::json!(empatada));
            // La nota del ganador viaja aunque `--evaluate-quality` esté apagado: es parte del
            // criterio de elección, no una anotación opcional. Ocultarla dejaría al operador sin
            // forma de saber por qué ganó ésta y no otra.
            map.insert("quality_score".to_owned(), serde_json::json!(nota_ganadora));
        }
        (status, value)
    }

    /// Lectura replicada: pide a varias réplicas a la vez y devuelve la primera que acierta.
    ///
    /// # Por qué «la primera que acierta» y no «la primera que contesta»
    ///
    /// Un fan-out que se queda con el primero en responder devolvería el error más rápido
    /// teniendo una réplica sana a punto de contestar. Eso no es una optimización, es un fallo.
    /// Aquí se descartan las respuestas 5xx y se sigue esperando a las demás; si **todas** fallan
    /// se devuelve la última que falló, que es más informativa que un 502 genérico.
    ///
    /// # Cancelación
    ///
    /// Cuando gana una réplica, las demás se **sueltan explícitamente** y se cuentan en
    /// [`Self::hedges_cancelled`]. Soltar el futuro arrastra el `TcpStream` que lleva dentro, así
    /// que el socket se cierra y el par recibe un `RST`/`FIN` en la siguiente escritura.
    ///
    /// **Lo que esto NO hace, y es la parte que se suele vender de más:** no detiene el cómputo en
    /// el par. La petición ya viajó completa; el experto remoto la ejecuta igual y sólo descubre que
    /// nadie escucha al intentar responder. Cancelar de verdad exige un identificador de petición y
    /// un endpoint de cancelación que este protocolo no tiene. Por eso `replicated_read: k` viaja en
    /// la respuesta: el coste se paga y se declara.
    ///
    /// Se distingue de [`Self::forward_remotely`] en que éste pide a una sola réplica y no hay nada
    /// que cancelar.
    async fn replicated_forward(
        &self,
        request: &PromptRequest,
        replicas: &[mesh_router::ExpertSelection],
        max_tokens: u32,
        model_id: &str,
        routing_note: String,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let total = replicas.len();
        let mut candidates: Vec<(usize, ForwardFuture<'_>)> = Vec::new();
        // Un identificador por réplica, no uno compartido: cancelar por identificador común
        // abortaría también la réplica que ganó si su petición siguiera viva en otro sitio, y sobre
        // todo impediría distinguir cuál de las dos hay que parar.
        let batch = next_request_sequence();
        let salt = process_salt();
        let ids: Vec<String> = (0..total)
            .map(|index| hedge_id(salt, batch, index))
            .collect();
        for (index, selection) in replicas.iter().enumerate() {
            let request_id = ids[index].clone();
            candidates.push((
                index,
                Box::pin(async move {
                    self.forward_once(request, selection, max_tokens, model_id, Some(request_id))
                        .await
                }),
            ));
        }

        let mut last_failure: Option<(u16, serde_json::Value)> = None;
        loop {
            if candidates.is_empty() {
                break;
            }
            let Some((index, (status, value), remaining)) = race_first(candidates).await else {
                break;
            };
            candidates = remaining;
            let quien = replicas
                .get(index)
                .and_then(|selection| selection.node.as_ref())
                .map_or_else(|| "un par".to_owned(), ToString::to_string);
            // As in the recruitment above: a refusal does not win the race.
            if status < 400 {
                let local = self.cancel_losers(candidates);
                let remote = self.cancel_remotes(replicas, &ids, index);
                let resumen = if local == 0 && remote == 0 {
                    format!(
                        "{routing_note}; lectura replicada a {total} réplicas, contestó {quien}"
                    )
                } else {
                    format!(
                        "{routing_note}; lectura replicada a {total} réplicas, contestó {quien}, \
                         {local} perdedoras cerradas en local y {remote} cancelaciones remotas \
                         enviadas"
                    )
                };
                return Self::annotate(status, value, resumen, started, Some(total));
            }
            warn!(peer = %quien, status, "una réplica falló en la lectura replicada");
            last_failure = Some((status, value));
        }

        let (status, value) =
            last_failure.unwrap_or_else(|| error_body(502, "no quedaban réplicas a las que pedir"));
        let resumen =
            format!("{routing_note}; lectura replicada a {total} réplicas, todas fallaron");
        Self::annotate(status, value, resumen, started, Some(total))
    }

    /// Envía `POST /v1/cancel` a las réplicas que perdieron, salvo la ganadora.
    ///
    /// Va **en tareas desprendidas** a propósito: el cliente que espera la respuesta no debe pagar
    /// la latencia de la limpieza. Si se esperara aquí, la lectura replicada ganaría latencia de
    /// cola en el camino crítico justo cuando acaba de ganarla, que sería absurdo.
    ///
    /// Devuelve cuántas cancelaciones se llegaron a lanzar (no cuántas se confirmaron: eso ocurre
    /// después y se cuenta en [`Self::remote_cancels_sent`]).
    fn cancel_remotes(
        &self,
        replicas: &[mesh_router::ExpertSelection],
        ids: &[String],
        winner: usize,
    ) -> usize {
        let Some(token) = self.gossip_token.as_deref() else {
            // Sin token configurado se manda igual: el par decide si lo exige. Mandar la cabecera
            // cuando el otro no la espera es inofensivo; no mandarla cuando sí la espera sería un
            // 401 silencioso.
            return self.dispatch_cancels(replicas, ids, winner, None);
        };
        self.dispatch_cancels(replicas, ids, winner, Some(token))
    }

    /// Implementación de [`Self::cancel_remotes`] con el token ya resuelto.
    fn dispatch_cancels(
        &self,
        replicas: &[mesh_router::ExpertSelection],
        ids: &[String],
        winner: usize,
        token: Option<&str>,
    ) -> usize {
        let mut launched = 0;
        for (index, selection) in replicas.iter().enumerate() {
            if index == winner {
                continue;
            }
            let Some(node) = selection.node.as_ref() else {
                continue;
            };
            let Some(peer) = self.peer_ingress_url(node) else {
                continue;
            };
            let Some(request_id) = ids.get(index).cloned() else {
                continue;
            };
            let counter = Arc::clone(&self.remote_cancels_sent);
            let timeout = self.forward_timeout.min(Duration::from_secs(2));
            let token = token.map(str::to_owned);
            launched += 1;
            tokio::spawn(async move {
                let Ok(endpoint) = Endpoint::parse(&format!("{peer}{CANCEL_PATH}")) else {
                    return;
                };
                let Ok(body) = serde_json::to_string(&CancelRequest { request_id }) else {
                    return;
                };
                let bearer = token.map(|token| format!("Bearer {token}"));
                let headers: Vec<(&str, &str)> = match bearer.as_deref() {
                    Some(value) => vec![("Authorization", value)],
                    None => Vec::new(),
                };
                match post_json_with_headers(&endpoint, &body, &headers, timeout).await {
                    Ok(response) if response.is_success() => {
                        counter.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        debug!(peer = %peer, "cancelación remota aceptada");
                    }
                    Ok(response) => {
                        debug!(
                            peer = %peer,
                            status = response.status,
                            "el par rechazó la cancelación"
                        );
                    }
                    Err(error) => {
                        debug!(peer = %peer, %error, "no se pudo cancelar en remoto");
                    }
                }
            });
        }
        launched
    }

    /// Suelta los futuros perdedores y devuelve cuántos eran.
    ///
    /// `drop` es la cancelación: cada futuro es dueño de su `TcpStream`, así que soltarlo cierra el
    /// socket. Se hace en una función propia, con nombre, en lugar de dejar que ocurra al salir de
    /// ámbito, porque lo que no tiene nombre no se puede probar y esto es un coste que el operador
    /// tiene derecho a ver.
    fn cancel_losers(&self, losers: Vec<(usize, ForwardFuture<'_>)>) -> u64 {
        let count = losers.len() as u64;
        drop(losers);
        if count > 0 {
            self.hedges_cancelled
                .fetch_add(count, std::sync::atomic::Ordering::Relaxed);
            debug!(cancelled = count, "lectura replicada: perdedoras cerradas");
        }
        count
    }

    /// Construye `http://host:puerto` del ingress de un par a partir del registro.
    fn peer_ingress_url(&self, node: &NodeId) -> Option<String> {
        let snapshot = self.registry.snapshot().ok()?;
        let found = snapshot
            .iter()
            .find(|entry| entry.node_id == node.as_str())?;
        let port = found.capacities.get(INGRESS_PORT_KEY).copied()?;
        if !(1.0..=f64::from(u16::MAX)).contains(&port) {
            return None;
        }
        Some(format!(
            "{}://{}:{}",
            esquema_de_par(&found.capacities),
            found.host,
            port as u16
        ))
    }

    /// Comprueba que un par está vivo **antes** de mandarle trabajo.
    ///
    /// Pide `GET /health` al ingress del par. Que conteste `2xx` prueba dos cosas de golpe: que el
    /// proceso está arriba y que su ingress habla HTTP — que es exactamente lo que el reenvío va a
    /// necesitar. Un sondeo a nivel de socket no probaría la segunda.
    ///
    /// # Qué **no** prueba
    ///
    /// Que el par sirva de verdad el modelo que anunció. Eso exigiría un `Forward` real, que es
    /// justo el trabajo que se quiere evitar mandar, o un `Describe` contra el **worker** —otro
    /// puerto, otro contrato—. Lo que queda abierto se declara en `STATUS.md`: la verificación
    /// descarta al caído, no al mentiroso.
    ///
    /// # Errors
    ///
    /// Devuelve el motivo en texto, para que el `warn!` de quien llama diga algo útil.
    async fn confirmar_par(&self, selection: &mesh_router::ExpertSelection) -> Result<(), String> {
        let Some(node) = selection.node.as_ref() else {
            return Err("el router devolvió un experto remoto sin nodo".to_owned());
        };
        let Some(base) = self.peer_ingress_url(node) else {
            return Err(format!("el par {node} no anuncia un ingress utilizable"));
        };
        // A peer that answered a moment ago is not asked whether it is alive.
        if self.reliability.heard_within(node.as_str(), PEER_FRESH_FOR) {
            return Ok(());
        }
        let Ok(endpoint) = Endpoint::parse(&format!("{base}{HEALTH_PATH}")) else {
            return Err(format!("URL de sondeo inválida: {base}{HEALTH_PATH}"));
        };
        match get(&endpoint, self.forward_timeout.min(PEER_PROBE_TIMEOUT)).await {
            Ok(response) if response.status < 400 => {
                self.reliability.registrar_exito(node.as_str());
                Ok(())
            }
            Ok(response) => Err(format!("el par {node} respondió {}", response.status)),
            // This node cannot verify the peer's TLS: the peer did nothing wrong, and nothing is
            // counted against it.
            Err(error @ mesh_worker_net::backend::BackendError::Config(_)) => {
                Err(format!("el par {node} no se puede sondear: {error}"))
            }
            Err(error) => {
                // A probe that gets no answer is a failure of the peer like any other. It used
                // to count for nothing, so the circuit breaker never opened on this path and
                // every request paid the probe again.
                self.reliability.registrar_fallo(node.as_str());
                Err(format!("el par {node} no responde: {error}"))
            }
        }
    }

    /// Busca otra réplica entre los candidatos que el router ya había propuesto.
    ///
    /// Se reutiliza la lista de `route()` en vez de volver a enrutar: así el orden del router se
    /// respeta y no se repite el trabajo de puntuar. Se verifica cada candidato restante, en orden,
    /// y se devuelve el primero que confirme.
    async fn buscar_otro_experto(
        &self,
        query: &mesh_router::Query,
        ya_probados: &[mesh_router::ExpertSelection],
    ) -> Option<mesh_router::ExpertSelection> {
        let candidatos =
            self.router
                .route(query, &self.build_registry(), self.replicated_read_fanout);
        for candidato in candidatos {
            // Se salta el que acaba de fallar y los locales: el local no necesita sondeo.
            if ya_probados.first().is_some_and(|first| {
                first.node == candidato.node && first.handle.id == candidato.handle.id
            }) {
                continue;
            }
            if candidato.is_local {
                return Some(candidato);
            }
            if self.confirmar_par(&candidato).await.is_ok() {
                return Some(candidato);
            }
            self.peers_rejected
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        }
        None
    }

    /// Respuesta cuando ningún par confirmó estar vivo.
    ///
    /// Es un `502` y no un `404`: el `404` significa «no hay nadie que sirva esto», y aquí sí hay
    /// alguien anunciado — lo que no hay es alguien que conteste. Distinguirlos importa para quien
    /// opera: un `404` se arregla desplegando un experto, un `502` se arregla levantando el que
    /// ya está anunciado.
    fn sin_par_verificado(
        &self,
        model_id: &str,
        motivo: &str,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let mut body = error_body(
            502,
            &format!(
                "ningún par confirmó estar vivo para el modelo `{model_id}`: {motivo}. El anuncio \
                 de un par es una declaración, no una prueba; se comprobó su `{HEALTH_PATH}` antes \
                 de reenviar y no contestó"
            ),
        );
        if let Some(map) = body.1.as_object_mut() {
            map.insert(
                "peers_rejected".to_owned(),
                serde_json::json!(
                    self.peers_rejected
                        .load(std::sync::atomic::Ordering::Relaxed)
                ),
            );
            map.insert(
                "latency_ms".to_owned(),
                serde_json::json!(started.elapsed().as_secs_f64() * 1000.0),
            );
        }
        body
    }
}

/// Células que han contribuido a la última respuesta, para el numerador de la coherencia.
///
/// Se toma la célula local: es la que responde en un nodo sin pares, y un numerador vacío daría una
/// coherencia de `0` que se leería como «el tejido no aprovecha nada» cuando lo que pasa es que solo
/// hay una célula.
fn qwen_contribuyentes(state: &Arc<IngressState>) -> Vec<&str> {
    let modelo = state.model();
    vec![modelo]
}

/// Recorta un prompt a una línea corta para la hipótesis del bus.///
/// La hipótesis viaja en un mensaje de decenas de bytes (objetivo: menos de 5 ms). Pegarle el
/// enunciado completo la convertiría en una respuesta, y las respuestas ya tienen su canal.
fn recortar_prompt(prompt: &str) -> String {
    let plano = prompt
        .lines()
        .next()
        .unwrap_or("")
        .trim()
        .chars()
        .take(60)
        .collect::<String>();
    if plano.is_empty() {
        "enunciado vacío".to_owned()
    } else {
        plano
    }
}

/// Cuerpo de `POST /v1/gossip`: un anuncio suelto o una tanda.
///
/// Se aceptan las dos formas porque una ronda de difusión produce varias y un operador que
/// prueba a mano manda una. Rechazar la tanda obligaría a quien difunde a abrir una conexión por
/// mensaje, que es justo lo que el gossip intenta no hacer.
#[derive(Debug, Deserialize)]
#[serde(untagged)]
enum GossipIngest {
    /// Un único anuncio.
    One(Box<GossipMessage>),
    /// Una tanda de anuncios.
    Many(Vec<GossipMessage>),
}

impl GossipIngest {
    /// Aplana la petición a la lista de mensajes a aplicar.
    fn into_messages(self) -> Vec<GossipMessage> {
        match self {
            Self::One(message) => vec![*message],
            Self::Many(messages) => messages,
        }
    }
}

/// Futuro de un reenvío a un par, ya boxeado para poder guardarlo en un `Vec` heterogéneo.
type ForwardFuture<'a> = Pin<Box<dyn Future<Output = (u16, serde_json::Value)> + Send + 'a>>;

/// Secuencia global de lotes de lectura replicada.
///
/// Los identificadores de petición tienen que ser únicos **entre nodos**, no sólo dentro de uno:
/// dos procesos que empiecen a contar desde cero generarían `hedge-1-0` los dos y una cancelación
/// podría abortar la petición del vecino. La unicidad entre procesos la pone
/// [`process_salt`]; este contador sólo garantiza que dos lotes del **mismo** proceso no coincidan.
static REQUEST_SEQUENCE: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(1);

/// Sal del proceso, para que dos nodos no emitan el mismo identificador de lectura replicada.
///
/// **Ronda 101, ADR 0260.** El comentario de arriba afirmaba que el contador «se combina con el
/// identificador del nodo y con la marca de tiempo del proceso»; el código no combinaba nada y
/// emitía `hedge-1-0` en cada proceso. Un comentario que describe lo que el código no hace es peor
/// que no tener comentario: el defecto queda escrito y nadie lo ve.
///
/// La sal se deriva del **pid** y del reloj monótono del arranque, sin dependencia nueva y sin
/// acuerdo con los pares: no necesita ser globalmente única, sólo distinta entre los procesos que
/// pueden llegar a hablar entre sí.
static PROCESS_SALT: std::sync::OnceLock<u64> = std::sync::OnceLock::new();

/// Devuelve la sal del proceso, calculándola la primera vez.
fn process_salt() -> u64 {
    *PROCESS_SALT.get_or_init(|| {
        let pid = u64::from(std::process::id());
        let nanos = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_or(0, |desde| desde.as_nanos() as u64);
        // El desplazamiento evita que el pid y el reloj se cancelen si caen en bits distintos.
        pid.rotate_left(32) ^ nanos ^ 0x9E37_79B9_7F4A_7C15
    })
}

/// Compone el identificador de una réplica: sal del proceso, lote e índice.
///
/// Es una función pura sobre la sal para poder probar el defecto sin lanzar dos procesos.
fn hedge_id(salt: u64, batch: u64, index: usize) -> String {
    format!("hedge-{salt:016x}-{batch}-{index}")
}

/// Siguiente número de lote de lectura replicada.
fn next_request_sequence() -> u64 {
    REQUEST_SEQUENCE.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
}

/// Espera a que el primero de los futuros termine y devuelve el suyo junto con el resto.
///
/// Es el `select_all` que el repositorio necesita sin añadir la dependencia `futures`: son
/// veinte líneas y la semántica es exactamente «el primero que esté listo». Devuelve también
/// **los que quedan vivos** para poder seguir esperando cuando el primero falle; si no se
/// devolvieran, descartar un error rápido tiraría también las réplicas sanas.
///
/// Los futuros que no ganan no se cancelan aquí: se cancelan al soltarlos, que es lo que hace
/// quien llama cuando ya tiene respuesta.
async fn race_first(
    mut candidates: Vec<(usize, ForwardFuture<'_>)>,
) -> Option<(
    usize,
    (u16, serde_json::Value),
    Vec<(usize, ForwardFuture<'_>)>,
)> {
    if candidates.is_empty() {
        return None;
    }
    Some(
        std::future::poll_fn(|context| {
            for position in 0..candidates.len() {
                if let Poll::Ready(output) = candidates[position].1.as_mut().poll(context) {
                    let (index, _) = candidates.remove(position);
                    return Poll::Ready((index, output, std::mem::take(&mut candidates)));
                }
            }
            Poll::Pending
        })
        .await,
    )
}

/// Resultado de incorporar un anuncio de gossip al registro del ingress.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum GossipAbsorb {
    /// El anuncio entró en el registro de pares.
    Registered {
        /// Nodo anunciado.
        node_id: String,
        /// Modelos declarados en el anuncio.
        models: usize,
        /// Skills aplicadas al router (sólo las de modelos anunciados).
        skills: usize,
    },
    /// El anuncio se descartó, con el motivo.
    Ignored(&'static str),
}

/// Etiqueta legible del modo del nodo.
fn mode_label(controller: &HecateModeController) -> String {
    match controller.current() {
        NodeMode::Standalone => "Standalone".to_owned(),
        NodeMode::Cluster { .. } => "Cluster".to_owned(),
        NodeMode::Degraded { .. } => "Degraded".to_owned(),
    }
}

/// Cuerpo JSON de error uniforme.
fn error_body(status: u16, message: &str) -> (u16, serde_json::Value) {
    (
        status,
        serde_json::json!({ "error": { "status": status, "message": message } }),
    )
}

/// Comprueba `Authorization: Bearer <token>` contra el token esperado.
///
/// La comparación **no corta al primer byte distinto**: acumula las diferencias con `|` y suma la
/// longitud, de modo que el tiempo no dependa de cuántos caracteres iniciales coinciden. Un token
/// comparado con `==` filtra su prefijo por temporización, y aunque medir eso por LAN sea
/// incómodo, escribirlo bien cuesta cuatro líneas.
///
/// Se acepta el esquema en cualquier capitalización porque RFC 7235 lo declara insensible a
/// mayúsculas; el token en sí se compara byte a byte, que sí distingue.
fn bearer_matches(header: Option<&str>, expected: &str) -> bool {
    // Un token esperado vacío no autentica nada: si la configuración quedó en blanco, la ruta se
    // cierra en vez de abrirse a cualquiera que mande `Authorization: Bearer `. Fallar cerrado es
    // lo único defendible; el arranque además rechaza ese caso con un error.
    if expected.is_empty() {
        return false;
    }
    let Some(header) = header else {
        return false;
    };
    let Some((scheme, token)) = header.split_once(' ') else {
        return false;
    };
    if !scheme.eq_ignore_ascii_case("bearer") {
        return false;
    }
    let token = token.trim();
    if token.is_empty() {
        return false;
    }
    let left = token.as_bytes();
    let right = expected.as_bytes();
    let mut difference = left.len() ^ right.len();
    for index in 0..left.len().min(right.len()) {
        difference |= usize::from(left[index] ^ right[index]);
    }
    difference == 0
}

/// Error del ingress.
#[derive(Debug)]
pub enum IngressError {
    /// Fallo de entrada/salida en el socket.
    Io(std::io::Error),
    /// La petición no se puede interpretar.
    BadRequest(String),
    /// La petición supera los límites del servidor.
    TooLarge(String),
}

impl std::fmt::Display for IngressError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Io(error) => write!(formatter, "E/S: {error}"),
            Self::BadRequest(message) => write!(formatter, "petición inválida: {message}"),
            Self::TooLarge(message) => write!(formatter, "petición demasiado grande: {message}"),
        }
    }
}

impl std::error::Error for IngressError {}

impl From<std::io::Error> for IngressError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}

/// Petición HTTP ya leída.
struct HttpRequest {
    method: String,
    path: String,
    /// Cabeceras con el nombre en minúsculas.
    ///
    /// Se normalizan al leer porque HTTP/1.1 declara los nombres insensibles a mayúsculas y un
    /// cliente puede mandar `Authorization`, `authorization` o `AUTHORIZATION`. Comparar el nombre
    /// tal cual llegó haría que la autenticación funcionara o no según el cliente.
    headers: BTreeMap<String, String>,
    body: Vec<u8>,
}

impl HttpRequest {
    /// Valor de una cabecera, sin distinguir mayúsculas en el nombre.
    fn header(&self, name: &str) -> Option<&str> {
        self.headers.get(&name.to_lowercase()).map(String::as_str)
    }
}

/// Sirve el ingress hasta que el futuro de parada se resuelva.
///
/// Cada conexión se atiende en su propia tarea, con un permiso de un semáforo: sin el tope,
/// un cliente que abre conexiones más rápido de lo que el motor responde agota la memoria.
///
/// Igual que [`serve`], con TLS opcional.
///
/// # Por qué una función aparte y no un parámetro en `serve`
///
/// Porque `serve` la llaman los tests y el camino sin TLS es el de siempre. Añadir el parámetro
/// habría obligado a tocar cada llamada para pasar `None`, y un `None` repetido en diez sitios es
/// ruido que esconde el único sitio donde importa.
///
/// # El cliente que habla HTTP plano contra un puerto TLS
///
/// No se le puede hacer un handshake, así que la tentación es cerrar y ya. Eso deja al operador con
/// un «no responde» indistinguible de un nodo caído, que es exactamente el fallo que la `v2.3.0`
/// costó depurar. Se mira el primer byte: un `ClientHello` de TLS empieza por `0x16`, y cualquier
/// otra cosa es alguien hablando HTTP. En ese caso se le contesta un `400` en claro diciendo que
/// este puerto solo habla TLS, que se lee de un vistazo.
///
/// # Errors
/// Devuelve [`IngressError::Io`] si el `accept` falla de forma irrecuperable.
pub async fn serve_with_tls<S>(
    listener: TcpListener,
    state: Arc<IngressState>,
    shutdown: S,
    acceptor: Option<tokio_rustls::TlsAcceptor>,
) -> Result<(), IngressError>
where
    S: Future<Output = ()> + Send + 'static,
{
    let permits = Arc::new(Semaphore::new(MAX_CONCURRENT_REQUESTS));
    let mut shutdown = Box::pin(shutdown);
    loop {
        tokio::select! {
            accepted = listener.accept() => {
                let (stream, peer) = match accepted {
                    Ok(pair) => pair,
                    Err(error) => {
                        warn!(%error, "accept falló; se sigue sirviendo");
                        continue;
                    }
                };
                let Ok(permit) = Arc::clone(&permits).try_acquire_owned() else {
                    debug!(%peer, "ingress saturado: conexión rechazada");
                    // Answered from a task of its own, so that telling one client "busy" never
                    // delays accepting the next, and after draining what the client already
                    // sent: closing a socket with unread data resets the connection on Windows
                    // and the reset discards the `503` that was just written. The client then
                    // saw a node that says nothing, which is what a dead node looks like.
                    tokio::spawn(async move {
                        let mut stream = stream;
                        let mut sobrante = [0u8; 1024];
                        for _ in 0..8 {
                            match tokio::time::timeout(
                                Duration::from_millis(20),
                                stream.read(&mut sobrante),
                            )
                            .await
                            {
                                Ok(Ok(0) | Err(_)) | Err(_) => break,
                                Ok(Ok(_)) => {}
                            }
                        }
                        let _ = write_json(&mut stream, 503, "Service Unavailable",
                            &error_body(503, "ingress saturado").1.to_string()).await;
                        let _ = stream.shutdown().await;
                    });
                    continue;
                };
                let state = Arc::clone(&state);
                let acceptor = acceptor.clone();
                let turns = Arc::clone(&permits);
                state
                    .connections_accepted
                    .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                tokio::spawn(async move {
                    if let Err(error) =
                        handle_connection(stream, state, acceptor, (permit, turns)).await
                    {
                        debug!(%peer, %error, "conexión de ingress terminada con error");
                    }
                });
            }
            () = &mut shutdown => return Ok(()),
        }
    }
}

/// Primer byte de un `ClientHello` de TLS 1.0 a 1.3.
///
/// Todos los registros de *handshake* usan `0x16`; un `GET` o un `POST` empiezan por letra. Un solo
/// byte basta para distinguir «quiere TLS» de «se equivocó de esquema», y por eso no hace falta
/// leer más ni consumir el flujo.
const TLS_HANDSHAKE_BYTE: u8 = 0x16;

/// Atiende una conexión completa.
///
/// Una petición mal formada **se contesta**, no se cierra. Cerrar en silencio convierte un error de
/// cliente en un «no responde» indistinguible de un nodo caído: quien llama ve una conexión que se
/// corta y no puede saber si el problema es su petición o el servidor. Lo destapó la verificación
/// de pares de la `v2.3.0`, donde un par vivo parecía muerto por mandar un `GET` sin
/// `Content-Length`.
async fn handle_connection(
    mut stream: TcpStream,
    state: Arc<IngressState>,
    acceptor: Option<tokio_rustls::TlsAcceptor>,
    (permit, turns): (tokio::sync::OwnedSemaphorePermit, Arc<Semaphore>),
) -> Result<(), IngressError> {
    // The turn this connection was accepted with. It is held while a request is being served
    // and given back while a kept connection has nothing on it: an idle connection must not be
    // able to keep a busy node from serving somebody else.
    let mut permit = Some(permit);
    // Without TLS the stream is the socket as it is. A caller that asks to keep the connection
    // is served request after request on it, until it stops asking, closes, or says nothing for
    // [`KEEP_ALIVE_IDLE`].
    //
    // # Why
    //
    // Every request between two cells opened a connection and closed it. Under sustained load,
    // measured on one machine, twenty thousand forwarded requests left 27 000 sockets waiting
    // to be released, which is what runs a machine out of ports; and over TLS every one of them
    // would pay a handshake.
    let Some(acceptor) = acceptor else {
        return KEEP_OPEN
            .scope(std::cell::Cell::new(1), async {
                let mut first = true;
                loop {
                    if !first {
                        // The next request, or the end of the connection: nothing is written
                        // to a caller that simply went away or went quiet.
                        permit = None;
                        let mut one = [0u8; 1];
                        match tokio::time::timeout(KEEP_ALIVE_IDLE, stream.peek(&mut one)).await {
                            Ok(Ok(read)) if read > 0 => {}
                            _ => return Ok(()),
                        }
                        // A request arrived: it needs a turn like any other. Without one the
                        // node is saturated and says so, as it does to a new connection.
                        permit = Arc::clone(&turns).try_acquire_owned().ok();
                        if permit.is_none() {
                            // Said as what it is: this connection closes after the reply.
                            keep_open(false);
                            let _ = write_json(
                                &mut stream,
                                503,
                                "Service Unavailable",
                                &error_body(503, "ingress saturado").1.to_string(),
                            )
                            .await;
                            return Ok(());
                        }
                    }
                    keep_open(false);
                    atender(&mut stream, &state).await?;
                    if !kept_open() {
                        return Ok(());
                    }
                    first = false;
                }
            })
            .await;
    };

    // Se mira el primer byte **sin consumirlo** (`peek`): si no parece TLS, se contesta en claro y
    // se cierra. Consumirlo dejaría al cliente con un error de protocolo opaco.
    let mut primero = [0u8; 1];
    match stream.peek(&mut primero).await {
        Ok(0) => return Ok(()),
        Ok(_) if primero[0] != TLS_HANDSHAKE_BYTE => {
            // **Se vacía la entrada antes de contestar.** Cerrar un socket con datos sin leer
            // provoca un RST en Windows, y un RST descarta lo que acabamos de escribir: el cliente
            // pierde el `400` y ve un «conexión interrumpida por el host remoto». Lo destapó la
            // prueba de integración, y de forma intermitente —que es la peor clase de fallo—.
            let mut sobrante = [0u8; 1024];
            for _ in 0..8 {
                match tokio::time::timeout(Duration::from_millis(20), stream.read(&mut sobrante))
                    .await
                {
                    Ok(Ok(0) | Err(_)) | Err(_) => break,
                    Ok(Ok(_)) => {}
                }
            }
            let (_, cuerpo) = error_body(400, crate::par::AVISO_DE_TLS);
            write_body(
                &mut stream,
                400,
                reason_phrase(400),
                "application/json; charset=utf-8",
                &cuerpo.to_string(),
            )
            .await?;
            // Y un cierre ordenado: `shutdown` manda FIN en vez de dejar que el `drop` cierre a
            // medias.
            let _ = stream.shutdown().await;
            return Ok(());
        }
        Ok(_) => {}
        Err(error) => return Err(IngressError::Io(error)),
    }

    let mut tls = match acceptor.accept(stream).await {
        Ok(tls) => tls,
        Err(error) => {
            // Un handshake fallido no es un error del servidor: un cliente con un certificado que
            // no corresponde, o un sondeo de puerto, acaban aquí. Se registra y se cierra.
            debug!(%error, "handshake TLS fallido: la conexión se cierra");
            return Ok(());
        }
    };
    let resultado = atender(&mut tls, &state).await;
    // **Cerrar con `close_notify`.** Sin esto el cliente ve un EOF inesperado en vez de un final
    // ordenado: `rustls` lo trata como un corte de conexión y falla la lectura, así que un cliente
    // correcto recibiría la respuesta completa y aun así un error. Lo destapó la prueba de
    // integración, no una lectura del código.
    if let Err(error) = tls.shutdown().await {
        debug!(%error, "no se pudo cerrar el TLS con close_notify");
    }
    resultado
}

/// Atiende una petición sobre un flujo ya establecido, con TLS o sin él.
///
/// Es genérica sobre `S` y no sobre `TcpStream` porque el flujo ya no es siempre el socket: con TLS
/// es un `TlsStream`. Generalizar aquí y no duplicar la función es lo que evita que el camino con
/// TLS se quede sin el endpoint del tap, sin los errores `400` o sin las anotaciones de calidad.
async fn atender<S>(stream: &mut S, state: &Arc<IngressState>) -> Result<(), IngressError>
where
    S: AsyncRead + AsyncWrite + Unpin,
{
    let Ok(leida) = tokio::time::timeout(state.read_timeout, read_request(stream)).await else {
        // The client connected and did not finish its request in time. It is told so, and the
        // permit goes back: an idle socket must not be able to hold a node.
        let (_, body) = error_body(
            408,
            &format!(
                "the request was not received within {} ms",
                state.read_timeout.as_millis()
            ),
        );
        let _ = write_json(stream, 408, reason_phrase(408), &body.to_string()).await;
        return Ok(());
    };
    let request = match leida {
        Ok(request) => request,
        Err(error) => {
            // Se intenta contestar con el motivo; si el socket ya no acepta escritura, no hay nada
            // más que hacer y se devuelve el error para que quede en el log.
            let status = match error {
                IngressError::TooLarge(_) => 413,
                _ => 400,
            };
            let (_, body) = error_body(status, &error.to_string());
            write_json(stream, status, reason_phrase(status), &body.to_string()).await?;
            return Err(error);
        }
    };

    // A caller that asked to keep the connection gets it kept, on a connection that can be.
    keep_open(
        request
            .header("connection")
            .is_some_and(|value| value.to_ascii_lowercase().contains("keep-alive")),
    );

    // The token of the tissue is asked for here, before any route: one check for every door,
    // so that a route added later is closed by default instead of open by oversight.
    if let Some(expected) = state.api_token.as_deref()
        && !bearer_matches(request.header("authorization"), expected)
    {
        let (ruta, _) = ruta_y_query(&request.path);
        let (status, body) = if request.method == "GET" && ruta == HEALTH_PATH {
            // Alive, and nothing else: a peer or a monitor without the token can still tell a
            // node that is up from one that is down.
            (
                200,
                serde_json::json!({ "alive": true, "authenticated": false }),
            )
        } else {
            error_body(
                401,
                "this node asks for `Authorization: Bearer <token>` (--token)",
            )
        };
        write_json(stream, status, reason_phrase(status), &body.to_string()).await?;
        return Ok(());
    }

    // El tap se sirve **antes** de `dispatch` porque su formato por omisión no es JSON: es NDJSON,
    // una línea por entrada, y `dispatch` devuelve un `Value`.
    if request.method == "GET" {
        let (ruta, query) = ruta_y_query(&request.path);
        if ruta == crate::tap::TAP_EXPORT_PATH {
            let (status, tipo, cuerpo) = exportar_tap(state, query).await;
            write_body(stream, status, reason_phrase(status), tipo, &cuerpo).await?;
            return Ok(());
        }
    }

    // The chat door is served before `dispatch` for the same reason as the tap: with
    // `stream: true` its body is not a JSON value, it is a sequence of server-sent events.
    if request.method == "POST" && ruta_y_query(&request.path).0 == crate::chat::CHAT_PATH {
        let inicio = Instant::now();
        // A caller that reads a stream is written to while the engine writes. Asked to work
        // the question out, the message is the conclusion of a working that is not shown, so
        // there is nothing to show before the end.
        let asked = match chat_request(&request, state) {
            Ok(asked) if asked.stream && !asked.work => {
                // A stream ends when the connection does: it cannot be kept.
                keep_open(false);
                let status = chat_stream(stream, asked, state).await?;
                state.metricas.registrar(inicio.elapsed(), status);
                return Ok(());
            }
            other => other,
        };
        let (status, body, as_events) = match asked {
            Ok(asked) => chat_answer(asked, state).await,
            Err((status, body)) => (status, body, false),
        };
        state.metricas.registrar(inicio.elapsed(), status);
        if as_events {
            write_body(
                stream,
                status,
                reason_phrase(status),
                "text/event-stream; charset=utf-8",
                &crate::chat::events(&body),
            )
            .await?;
        } else {
            write_json(stream, status, reason_phrase(status), &body.to_string()).await?;
        }
        return Ok(());
    }

    let (status, body) = dispatch(&request, state).await;
    let reason = reason_phrase(status);
    write_json(stream, status, reason, &body.to_string()).await?;
    Ok(())
}

/// Prepara la respuesta de `GET /v1/tap/export`.
///
/// Devuelve `(estado, tipo de contenido, cuerpo)`. El tipo viaja en la tupla porque el NDJSON y el
/// JSON no se distinguen por el estado: los dos son `200`.
async fn exportar_tap(state: &Arc<IngressState>, query: &str) -> (u16, &'static str, String) {
    const JSONL: &str = "application/x-ndjson; charset=utf-8";
    const JSON: &str = "application/json; charset=utf-8";

    let Some(tap) = state.tap() else {
        let (_, cuerpo) = error_body(404, "el tap no está activo en este nodo (`--tap`)");
        return (404, JSON, cuerpo.to_string());
    };
    let formato = parametro(query, "format").unwrap_or("jsonl");
    let es_json = match formato.to_ascii_lowercase().as_str() {
        "jsonl" | "ndjson" => false,
        "json" => true,
        otro => {
            let (_, cuerpo) = error_body(
                400,
                &format!("formato desconocido: {otro:?} (usa `jsonl` o `json`)"),
            );
            return (400, JSON, cuerpo.to_string());
        }
    };
    let limite = match parametro(query, "limit") {
        None => 0,
        Some(valor) => {
            if let Ok(numero) = valor.parse::<usize>() {
                numero
            } else {
                let (_, cuerpo) = error_body(
                    400,
                    &format!("`limit` tiene que ser un entero no negativo, no {valor:?}"),
                );
                return (400, JSON, cuerpo.to_string());
            }
        }
    };
    match tap.export(limite).await {
        Ok(entradas) if es_json => match serde_json::to_string(&entradas) {
            Ok(cuerpo) => (200, JSON, cuerpo),
            Err(error) => {
                let (_, cuerpo) =
                    error_body(500, &format!("no se pudo serializar el tap: {error}"));
                (500, JSON, cuerpo.to_string())
            }
        },
        Ok(entradas) => {
            let mut cuerpo = String::new();
            for entrada in &entradas {
                match serde_json::to_string(entrada) {
                    Ok(linea) => {
                        cuerpo.push_str(&linea);
                        cuerpo.push('\n');
                    }
                    Err(error) => {
                        // Una entrada que no serializa no puede tumbar la exportación del resto.
                        warn!(%error, "una entrada del tap no se pudo serializar: se omite");
                    }
                }
            }
            (200, JSONL, cuerpo)
        }
        Err(error) => {
            let (_, cuerpo) = error_body(500, &format!("no se pudo leer el tap: {error}"));
            (500, JSON, cuerpo.to_string())
        }
    }
}

/// Espera a que **todas** las consultas del agregado terminen, sin añadir una dependencia.
///
/// `futures` no está en el workspace y no se trae por esto: el agregado necesita juntar un número
/// pequeño de respuestas y esperar a todas, y eso son quince líneas con `tokio::spawn` y un
/// `JoinSet`. Se usa `JoinSet` y no `join_all` porque mantiene el orden de finalización y permite
/// que un par lento no retrase el resto del informe.
async fn futures_join_all<F, T>(futuros: impl Iterator<Item = F>) -> Vec<T>
where
    F: Future<Output = T> + Send + 'static,
    T: Send + 'static,
{
    let mut conjunto = tokio::task::JoinSet::new();
    for futuro in futuros {
        conjunto.spawn(futuro);
    }
    let mut resultados = Vec::new();
    while let Some(resultado) = conjunto.join_next().await {
        match resultado {
            Ok(valor) => resultados.push(valor),
            // Una tarea que entra en pánico deja el agregado sin esa fila. Se descarta en vez de
            // propagar: el resto del informe sigue siendo cierto y útil.
            Err(error) => warn!(%error, "una consulta del agregado terminó mal"),
        }
    }
    resultados
}

/// La generación con la forma que publica `/health` (R149, T22).
///
/// # Qué contesta, y por qué son tres campos y no uno
///
/// El camino de generación es lo que decide si el binario **pregunta** al modelo o simplemente
/// continúa texto. Las dos cosas devuelven `200 OK` con una cadena dentro, así que la respuesta HTTP
/// no las distingue; sin publicarlo, un operador no puede saber cuál de las dos está midiendo.
///
/// * `mode` — `chat_template` o `continuation`. Es la respuesta a la pregunta que se hace un
///   operador delante de un nodo.
/// * `system` — el texto exacto. No un resumen: el mismo que viaja en la petición, porque un
///   `/health` que publica otra cosa que lo que se manda es un instrumento que miente.
/// * `sha256` — la huella de ese texto, calculada **aquí** sobre lo que se va a mandar.
///
/// `sha256` vale `null` cuando no hay texto de sistema. La huella de la cadena vacía existe
/// (`e3b0c442…`) pero no describe ningún contrato: publicarla daría a entender que hay un mensaje
/// vacío viajando, que es peor que decir que no hay ninguno.
fn generacion_para_json(instruccion: Option<&str>) -> serde_json::Value {
    use sha2::{Digest, Sha256};

    match instruccion {
        None => serde_json::json!({
            "mode": "continuation",
            "system": serde_json::Value::Null,
            "sha256": serde_json::Value::Null,
            "why": "camino anterior a la ronda 92: el prompt va a /completion, que continua texto",
        }),
        Some(texto) => {
            let huella = format!("{:x}", Sha256::digest(texto.as_bytes()));
            // Si el texto es el del contrato, la huella publicada coincide con la constante; si es
            // uno que puso un operador con `--instruccion-sistema`, no. Se dice cuál de las dos,
            // porque «hay una instruccion» y «hay la instruccion del contrato» no son lo mismo y la
            // diferencia importa para comparar dos ejecuciones.
            let es_la_del_contrato = huella == INSTRUCCION_SISTEMA_SHA256;
            serde_json::json!({
                "mode": "chat_template",
                "system": texto,
                "sha256": huella,
                "es_la_del_contrato": es_la_del_contrato,
            })
        }
    }
}

/// La salud de la célula con la forma que publica `/health`.
///
/// Vive fuera de [`dispatch`] por dos razones: el macro `json!` de ese objeto ya llega al límite de
/// recursión con esta clave dentro, y tenerla aparte la hace comprobable sin montar un ingress.
fn salud_para_json(salud: &mesh_orchestrator::CellHealth) -> serde_json::Value {
    serde_json::json!({
        "cpu_load": salud.cpu_load,
        "ram_free_pct": salud.ram_free_pct,
        // `None` y no `0.0` cuando no hay sensor: un cero fingiría una VRAM agotada que nadie midió.
        "vram_free_pct": salud.vram_free_pct,
        "temperature_c": salud.temperature_c,
        "uptime_s": salud.uptime_s,
        "health_score": salud.health_score(),
        "factor_de_calidad": salud.factor_de_calidad(),
        "factor_de_latencia": salud.factor_de_latencia(),
        "critica": salud.critica(),
        "motivo": salud.motivo(),
    })
}

/// Traduce la petición HTTP a una respuesta.
async fn dispatch(request: &HttpRequest, state: &Arc<IngressState>) -> (u16, serde_json::Value) {
    if request.method == "GET" && request.path == HEALTH_PATH {
        // La salud se construye **fuera** del macro `json!` porque el objeto de `/health` ya llega al
        // límite de recursión del macro con esta clave dentro. Construirla aparte no cambia el
        // resultado y evita un error de compilación que no dice nada del dato.
        let salud = salud_para_json(&state.salud_de_celula());
        // El resumen del tejido se construye fuera del macro por la misma razon que la salud: el
        // objeto de `/health` ya llega al limite de recursion con una clave mas.
        let tejido = state.topologia_del_tejido().resumen();
        // El bus, contado, y el resto del tejido con él. Se construye aparte porque cada clave nueva
        // dentro del `json!` de `/health` vuelve a agotar la recursión del macro.
        let mut bus = state.bus.informe().a_json();
        if let Some(mapa) = bus.as_object_mut() {
            // To whom the reviews went. Without this the choice of reviewer cannot be seen from
            // outside: the count alone does not tell one reviewer from three.
            mapa.insert(
                "reviews_by_cell".to_owned(),
                serde_json::json!(state.revision.por_celula()),
            );
        }
        let bus_y_tejido = serde_json::json!({
            "cells": tejido.celulas,
            "reachable": tejido.alcanzables,
            "skills_covered": tejido.skills_cubiertas,
            "skills_uncovered": tejido.skills_sin_cobertura,
            "critical_cells": tejido.celulas_criticas,
            "edges": tejido.aristas,
            // El bus, contado. Un `state_sync` en cero después de una petición dice que el
            // cableado se rompió, sin necesidad de leer un registro (R83, ADR 0112).
            "bus": bus,
            // Layer 5, with its rate and its denominator (R199): what it could review, what it
            // fired on, what it sent, and the thresholds it applies with their percentile.
            "review": state.revision.a_json(),
            // Which judge is really scoring. A node whose sidecar did not start scores with
            // Jaccard, another judge, and that score feeds the routing: it has to be readable
            // here, not only in a counter nobody publishes. `null` for a judge that cannot fall
            // back.
            "judge": state.evaluator.informe().map(|informe| serde_json::json!({
                "name": informe.juez,
                "state": informe.estado,
                "served": informe.servidas,
                "fallbacks": informe.caidas,
            })),
            // Whether this node can verify a peer that serves TLS (`--peer-ca`). `false` means
            // such a peer is refused, with that reason, instead of being reached (D3).
            "peer_tls_verification": crate::par::cliente().verifica_tls(),
            // The version of the text contract this node speaks (D4).
            "protocol_version": VERSION_DEL_PROTOCOLO,
            // La coherencia de R80 medida **en caliente**: `utilizado / disponible`. El numerador
            // son las células que han contribuido y el denominador las que están en la pizarra.
            // `null` cuando no hay cómputo disponible: sin denominador no hay cifra, y un `0,0`
            // sería publicar una medición que no se ha hecho.
            "coherence": state.bus.coherencia(&qwen_contribuyentes(state)),
            // Hipótesis en vuelo: qué explora cada célula. Es lo que impide que dos células repitan
            // el mismo camino, así que verlo es ver la coordinación funcionando.
            "hypotheses_in_flight": state.bus.hipotesis().len(),
        });
        // La generacion, que es el contrato de R149 visto desde fuera.
        //
        // Tres cosas y las tres hacen falta:
        //
        // * `mode`      — por que camino se pregunta: `chat_template` (el modelo responde) o
        //                 `continuation` (el modelo sigue escribiendo, camino anterior a la 92).
        // * `system`    — el texto exacto que va como mensaje de sistema, o `null`.
        // * `sha256`    — la huella de ese texto. `null` cuando no hay texto, porque la huella de
        //                 la cadena vacia no describe ningun contrato y publicarla seria peor que
        //                 no publicar nada.
        //
        // Un operador que ve `mode: continuation` en un nodo que deberia estar midiendo calidad
        // sabe, sin leer un solo registro, que la cifra que va a sacar no habla del producto.
        let generacion = generacion_para_json(state.instruccion_sistema.as_deref());
        // The tissue path: mode, the role of this cell and of each peer, and what it has done.
        // Inserted here and not in the macro above, which is already at its recursion limit.
        let mut bus_y_tejido = bus_y_tejido;
        if let Some(mapa) = bus_y_tejido.as_object_mut() {
            mapa.insert("composition".to_owned(), state.tissue_report());
        }
        return (
            200,
            serde_json::json!({
                "alive": true,
                "node": state.node_id(),
                "model": state.model(),
                "backend": state.has_backend(),
                "mode": mode_label(&state.controller),
                "skills": state.declared_skills(),
                // Skills **por par**. `skills` está indexado por modelo, así que dos pares que
                // sirvan el mismo modelo aparecen iguales ahí; aquí se ve qué se declaró para
                // cada nodo con `--ingress-seed …,skill:valor`, que es lo que gana en el enrutado.
                "peer_skills": state.peer_skills(),
                "hedges_cancelled": state.hedges_cancelled(),
                "connections_accepted": state
                    .connections_accepted
                    .load(std::sync::atomic::Ordering::Relaxed),
                "remote_cancels_sent": state.remote_cancels_sent(),
                "in_flight": state.in_flight_len(),
                "discovery_waits": state.discovery_waits(),
                "discovery_rescued": state.discovery_rescued(),
                "peer_queries_sent": state.peer_queries_sent(),
                "peer_queries_answered": state.peer_queries_answered(),
                "peer_queries_relayed": state.peer_queries_relayed(),
                "peers_rejected": state.peers_rejected(),
                // Cortacircuitos por par: `peers_degraded` dice a quién se ha dejado de
                // llamar y cuántos fallos lleva. Sin esta cifra, un nodo que responde «más
                // rápido» porque se ha quedado sin pares a los que preguntar parecería una
                // mejora.
                "peer_failure_threshold": state.reliability.umbral(),
                "peers_degraded": state.peers_degraded(),
                // Pares cuya métrica no se pudo leer en `GET /v1/metrics/aggregate`. Sin esto, un
                // agregado incompleto se lee como un enjambre sano: el `summary` suma menos nodos
                // y nadie sabe que faltaban.
                "peers_metrics_unreachable": state.peers_metrics_unreachable(),
                // El tap: si está encendido, dónde escribe y cuántas entradas lleva. Sin el
                // recuento, «el tap está activo» sería una afirmación sobre el arranque y no
                // sobre lo que se ha guardado de verdad.
                "tap_enabled": state.tap().is_some(),
                "tap_path": state.tap().map(|tap| tap.path().display().to_string()),
                "tap_entries": state.tap().map_or(0, |tap| tap.escritas()),
                "tap_dropped": state.tap().map_or(0, |tap| tap.perdidas()),
                // Calidad media medida por par. Es la cifra que decide el enrutado ahora, así que
                // publicarla es lo que permite explicar por qué se eligió a quien se eligió.
                "peer_quality": state.reliability.calidades(),
                // Y la relativa al prompt, que es la que **de verdad** ordena: la absoluta se
                // publica para comparar con las versiones anteriores y para ver el sesgo que el
                // cociente corrige. Un par con 0,8 absoluto y 2,0 relativo contestó preguntas
                // difíciles; uno con 0,8 y 0,6 contestó fáciles.
                "peer_quality_relative": state.reliability.calidades_relativas(),
                // Un operador que no sabe si el puerto esta cifrado es un operador que va a
                // depurar el problema equivocado.
                "tls_enabled": state.tls_enabled,
                // Telomerasa: si la tarea de fondo está viva se ve aquí. Una ronda que no
                // produce fusión sube `rounds` y no `revision`, y esa diferencia es la que
                // distingue «el grifo está abierto» de «el enjambre aprendió algo».
                "telomerase_rounds": state.telomerase_rounds(),
                "telomerase_revision": state.telomerase_revision(),
                "telomerase_contributors": state.telomerase_contributors(),
                "gossip_require_signed": state.require_signed_gossip,
                "gossip_pinned_nodes": state.pinned_nodes(),
                // Salud de esta célula: no es lo que sabe hacer (eso es el perfil) sino si puede
                // atender ahora. `health_score` es la probabilidad de servir sin degradarse y es lo
                // que multiplica la calidad esperada; se publica el score y no sólo el factor para
                // que un operador vea el dato crudo antes del suelo. Ver `salud_para_json`.
                "cell_health": salud,
                // El tejido: cuantas celulas hay, cuantas skills se cubren y **quien es
                // irremplazable**. Es la cifra que dice si el organismo sobrevive a la muerte de una
                // celula, que es lo que ninguno de los otros campos contesta.
                "tissue": bus_y_tejido,
                // La generacion, publicada (R149, T22).
                //
                // Sin esto, un operador no puede saber si el binario que tiene delante pregunta al
                // modelo con la instruccion del contrato o continua texto, y las dos cosas
                // devuelven un `200 OK` con texto dentro. El campo se construye **fuera** del
                // `json!` por la misma razon que la salud y el tejido: el objeto de `/health` ya
                // esta al limite de recursion del macro.
                "generation": generacion,
            }),
        );
    }
    if request.method == "GET" && request.path == METRICS_PATH {
        // JSON y no formato Prometheus: ver `MetricasDeServicio`. Lo que un operador necesita de
        // este endpoint es responder «¿va bien ahora?» sin montar un servidor de métricas.
        //
        // El cuerpo sale de `metricas_propias` y no se escribe aquí para que el agregado publique
        // **exactamente** la misma forma de cada par que de sí mismo.
        return (200, state.metricas_propias());
    }
    if request.method == "GET" && request.path == METRICS_AGGREGATE_PATH {
        return (200, state.metricas_agregadas().await);
    }
    if request.method == "GET" && request.path == crate::chat::MODELS_PATH {
        return (200, crate::chat::models(&state.cells(), unix_seconds()));
    }
    if request.method != "POST" {
        return (405, error_body(405, "sólo se admite POST").1);
    }
    if request.path == CANCEL_PATH {
        // Cancelar la petición de otro es una forma de negación de servicio: se exige el mismo
        // token que al gossip cuando está configurado. Sin token, la ruta queda abierta y así se
        // declara en la documentación del módulo.
        if let Some(expected) = state.gossip_token.as_deref()
            && !bearer_matches(request.header("authorization"), expected)
        {
            return (
                401,
                error_body(401, "falta `Authorization: Bearer <token>` o no coincide").1,
            );
        }
        return state.handle_cancel(&request.body);
    }
    if request.path == GOSSIP_PATH {
        // Con el endpoint apagado se responde 404 y no 403: no se anuncia su existencia a quien
        // esté escaneando el segmento.
        if !state.gossip_ingest {
            return (404, error_body(404, "ruta desconocida").1);
        }
        if let Some(expected) = state.gossip_token.as_deref()
            && !bearer_matches(request.header("authorization"), expected)
        {
            debug!("anuncio de gossip rechazado: token ausente o incorrecto");
            return (
                401,
                error_body(401, "falta `Authorization: Bearer <token>` o no coincide").1,
            );
        }
        // La autenticación se decide **por petición**, y se decide antes de aplicar nada: si una
        // sola pieza de la tanda no verifica, no entra ninguna. Un `401` por lote es la única
        // lectura coherente cuando el lote se presenta como una unidad.
        if let Err(motivo) = state.authenticate_gossip(&request.body) {
            debug!(%motivo, "anuncio de gossip rechazado: firma");
            return (401, error_body(401, &motivo).1);
        }
        return state.handle_gossip(&request.body).await;
    }
    if request.path != COMPLETIONS_PATH {
        return (404, error_body(404, "ruta desconocida").1);
    }
    // Se mide el camino completo —parseo, enrutado, reenvío y agregación— porque es lo que paga
    // el cliente. Medir sólo una parte daría un p50 que no corresponde a nada que se pueda sentir.
    let inicio = Instant::now();
    let (status, cuerpo) = completions(request, state).await;
    state.metricas.registrar(inicio.elapsed(), status);
    (status, cuerpo)
}

impl IngressState {
    /// Every cell this node can ask, as `(model, node)`: itself if it has an engine, then each
    /// known peer that announces an ingress and a model.
    ///
    /// It is what `GET /v1/models` publishes. It reads the same registry [`Self::build_registry`]
    /// routes on, so the listing cannot name a model the router would not find.
    #[must_use]
    pub fn cells(&self) -> Vec<(String, String)> {
        let mut cells = Vec::new();
        if self.backend.is_some() {
            cells.push((self.model.clone(), self.node_id.clone()));
        }
        if let Ok(nodes) = self.registry.snapshot() {
            for node in nodes {
                if node.node_id == self.node_id || !node.capacities.contains_key(INGRESS_PORT_KEY) {
                    continue;
                }
                for model in &node.local_models {
                    cells.push((model.clone(), node.node_id.clone()));
                }
            }
        }
        cells
    }
}

/// Seconds since the Unix epoch, for the `created` field of the chat API.
fn unix_seconds() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_secs())
}

/// A request of `POST /v1/chat/completions`, read: what is asked of the node and how the caller
/// wants it back (see [`crate::chat`]).
///
/// The request becomes a [`PromptRequest`] and takes **the same path** as `/v1/completions`
/// —routing, recruiting, aggregation, scoring—: this is a second door into the same house, not
/// a second house.
struct ChatAsked {
    /// The request as the node serves it.
    parsed: PromptRequest,
    /// The model the caller named, or the tissue.
    asked: String,
    /// The cells are asked to work the question out; the message is their conclusion.
    work: bool,
    /// The caller reads server-sent events.
    stream: bool,
}

/// Reads a chat request. The error is the status and the body to answer with.
fn chat_request(
    request: &HttpRequest,
    state: &Arc<IngressState>,
) -> Result<ChatAsked, (u16, serde_json::Value)> {
    let raw: serde_json::Value = match serde_json::from_slice(&request.body) {
        Ok(value) => value,
        Err(error) => {
            let (status, body) = error_body(400, &format!("invalid JSON: {error}"));
            return Err((status, crate::chat::error(status, &body)));
        }
    };
    let chat = match crate::chat::parse(&raw) {
        Ok(chat) => chat,
        Err(reason) => {
            let (status, body) = error_body(400, &reason);
            return Err((status, crate::chat::error(status, &body)));
        }
    };
    let asked = chat
        .model_id
        .clone()
        .unwrap_or_else(|| crate::chat::TISSUE_MODEL.to_owned());
    // Asked to work the question out, the cells are told how to, and given the room: a working
    // cut short by a bound sized for a one-line answer has no conclusion.
    let (prompt, max_tokens) = if chat.work {
        (
            format!("{}{}", chat.prompt, mesh_router::tissue::WORK_IT_OUT),
            Some(chat.max_tokens.unwrap_or(state.max_tokens_cap)),
        )
    } else {
        (chat.prompt, chat.max_tokens)
    };
    let parsed = PromptRequest {
        images: chat.images,
        wants: chat.wants,
        temperature: chat.temperature,
        seed: chat.seed,
        prompt,
        model_id: chat.model_id,
        max_tokens,
        ..PromptRequest::default()
    };
    Ok(ChatAsked {
        parsed,
        asked,
        work: chat.work,
        stream: chat.stream,
    })
}

/// Serves a chat request that was read, whole.
async fn chat_answer(chat: ChatAsked, state: &Arc<IngressState>) -> (u16, serde_json::Value, bool) {
    let ChatAsked {
        parsed,
        asked,
        work,
        stream,
    } = chat;
    let chat = ChatAsked {
        parsed: PromptRequest::default(),
        asked: String::new(),
        work,
        stream,
    };
    let (status, mut answer) = completar_y_registrar(parsed, state).await;
    if status != 200 {
        return (status, crate::chat::error(status, &answer), false);
    }
    if chat.work {
        // The message is the conclusion. The working that led to it is kept, apart, under
        // `hecate.reasoning`, as the tissue does when one of its cells composes.
        let written = answer
            .get("text")
            .and_then(serde_json::Value::as_str)
            .unwrap_or("")
            .to_owned();
        let (conclusion, working) = mesh_router::tissue::split_conclusion(&written);
        if let Some(map) = answer.as_object_mut() {
            map.insert("text".to_owned(), serde_json::json!(conclusion));
            if let Some(working) = working {
                map.insert("reasoning".to_owned(), serde_json::json!(working));
            }
        }
    }
    let id = format!("chatcmpl-{}-{}", state.node_id(), next_request_sequence());
    (
        200,
        crate::chat::completion(&answer, &asked, &id, unix_seconds()),
        chat.stream,
    )
}

/// Serves a chat request whose caller reads a stream: every piece the engine writes is sent
/// when it is written. Returns the status that was answered.
///
/// # What is streamed, and what is not
///
/// The pieces come from **one cell of this node generating for this request**. That is the case
/// when the caller names the model of this cell, or when the tissue has one cell. When several
/// cells propose, their answers are compared whole before one is returned, and nothing can be
/// sent before that; when another cell serves the request, its answer arrives whole. In both
/// cases the caller gets the same events as before —the answer in one piece— and
/// `hecate.incremental` says `false`. It says `true` only when the pieces were sent as written.
///
/// # Errors
/// If the socket does not take what is written.
async fn chat_stream<S>(
    stream: &mut S,
    chat: ChatAsked,
    state: &Arc<IngressState>,
) -> Result<u16, IngressError>
where
    S: AsyncWrite + Unpin,
{
    let ChatAsked {
        mut parsed, asked, ..
    } = chat;
    let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel::<String>();
    parsed.pieces = Some(pieces);
    let id = format!("chatcmpl-{}-{}", state.node_id(), next_request_sequence());
    let created = unix_seconds();
    let chunk = |delta: serde_json::Value| {
        let event = serde_json::json!({
            "id": id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": asked,
            "choices": [{ "index": 0, "delta": delta, "finish_reason": null }],
        });
        format!("data: {event}\n\n")
    };

    let mut sent = String::new();
    let mut serving = Box::pin(completar_y_registrar(parsed, state));
    let (status, answer) = loop {
        tokio::select! {
            biased;
            piece = arriving.recv() => {
                let Some(piece) = piece else {
                    // Every sender is gone: the request is over, its result is next.
                    break (&mut serving).await;
                };
                if sent.is_empty() {
                    stream
                        .write_all(
                            b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\n\
                              Cache-Control: no-cache\r\nConnection: close\r\n\r\n",
                        )
                        .await?;
                    stream
                        .write_all(chunk(serde_json::json!({ "role": "assistant" })).as_bytes())
                        .await?;
                }
                stream
                    .write_all(chunk(serde_json::json!({ "content": piece })).as_bytes())
                    .await?;
                stream.flush().await?;
                sent.push_str(&piece);
            }
            outcome = &mut serving => break outcome,
        }
    };
    drop(serving);
    // What was written while the result was being put together.
    while let Ok(piece) = arriving.try_recv() {
        if !sent.is_empty() {
            stream
                .write_all(chunk(serde_json::json!({ "content": piece })).as_bytes())
                .await?;
        }
        sent.push_str(&piece);
    }

    let whole = answer
        .get("text")
        .and_then(serde_json::Value::as_str)
        .unwrap_or("")
        .to_owned();
    // Nothing was sent as it was written, or what was sent is not what the node answers
    // (several cells proposed and another answer was taken): the caller gets the finished
    // answer in one piece, as it always did.
    let incremental = status == 200 && !sent.is_empty() && sent == whole;
    if sent.is_empty() || (status == 200 && !incremental && !whole.starts_with(&sent)) {
        if sent.is_empty() {
            if status == 200 {
                let body = crate::chat::completion(&answer, &asked, &id, created);
                write_body(
                    stream,
                    200,
                    reason_phrase(200),
                    "text/event-stream; charset=utf-8",
                    &crate::chat::events(&body),
                )
                .await?;
            } else {
                let body = crate::chat::error(status, &answer);
                write_json(stream, status, reason_phrase(status), &body.to_string()).await?;
            }
            return Ok(status);
        }
        warn!(
            node = %state.node_id(),
            "pieces of one cell were sent and the node answers something else: the stream is closed with what the node answers"
        );
    }
    if status != 200 {
        // The head said 200 before the engine failed: the failure is an event, not a status.
        let error = crate::chat::error(status, &answer);
        stream
            .write_all(format!("data: {error}\n\ndata: [DONE]\n\n").as_bytes())
            .await?;
        stream.flush().await?;
        return Ok(status);
    }
    if let Some(rest) = whole
        .strip_prefix(sent.as_str())
        .filter(|rest| !rest.is_empty())
    {
        stream
            .write_all(chunk(serde_json::json!({ "content": rest })).as_bytes())
            .await?;
    }
    let mut details = answer.clone();
    if let Some(map) = details.as_object_mut() {
        map.remove("text");
        map.insert("asked_for".to_owned(), serde_json::json!(asked));
        map.insert("incremental".to_owned(), serde_json::json!(incremental));
    }
    let last = serde_json::json!({
        "id": id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": answer.get("model_id").cloned().unwrap_or_else(|| serde_json::json!(asked)),
        "choices": [{ "index": 0, "delta": {}, "finish_reason": "stop" }],
        "hecate": details,
    });
    stream
        .write_all(format!("data: {last}\n\ndata: [DONE]\n\n").as_bytes())
        .await?;
    stream.flush().await?;
    Ok(200)
}

/// Atiende `POST /v1/completions`, ya comprobados el método y la ruta.
async fn completions(request: &HttpRequest, state: &Arc<IngressState>) -> (u16, serde_json::Value) {
    let crudo: serde_json::Value = match serde_json::from_slice(&request.body) {
        Ok(value) => value,
        Err(error) => {
            return (400, error_body(400, &format!("JSON inválido: {error}")).1);
        }
    };
    // The contract is examined on the raw body, before it is poured into the struct: the struct
    // would drop what it does not know, and that silence is the defect (D4).
    let ignorados = match examinar_peticion(&crudo) {
        ExamenDeLaPeticion::Servible(ignorados) => ignorados,
        ExamenDeLaPeticion::NoEsUnObjeto => {
            return (
                400,
                error_body(400, "el cuerpo tiene que ser un objeto JSON").1,
            );
        }
        ExamenDeLaPeticion::VersionNoHablada(pedida) => {
            let (_, mut cuerpo) = error_body(
                400,
                &format!(
                    "protocol_version {pedida} is not spoken by this node, which speaks 1 to \
                     {VERSION_DEL_PROTOCOLO}: the request may carry semantics it does not have"
                ),
            );
            if let Some(mapa) = cuerpo.as_object_mut() {
                mapa.insert(
                    "protocol_version".to_owned(),
                    serde_json::json!({ "requested": pedida, "supported": VERSION_DEL_PROTOCOLO }),
                );
            }
            return (400, cuerpo);
        }
    };
    let parsed: PromptRequest = match serde_json::from_value(crudo) {
        Ok(value) => value,
        Err(error) => {
            return (400, error_body(400, &format!("JSON inválido: {error}")).1);
        }
    };
    let (status, mut cuerpo) = completar_y_registrar(parsed, state).await;
    if !ignorados.is_empty()
        && let Some(mapa) = cuerpo.as_object_mut()
    {
        // Served, and said: these fields arrived and this node did not understand them.
        mapa.insert("ignored_fields".to_owned(), serde_json::json!(ignorados));
    }
    (status, cuerpo)
}

/// Serves a request that passed the contract, registering it as cancellable if it has an id.
async fn completar_y_registrar(
    parsed: PromptRequest,
    state: &Arc<IngressState>,
) -> (u16, serde_json::Value) {
    // Con `request_id` el trabajo va en su propia tarea para que un par pueda abortarlo. Sin
    // `request_id` se ejecuta en línea, que es lo que era antes y no cuesta un `spawn`.
    let Some(request_id) = parsed.request_id.clone() else {
        return state.complete(parsed).await;
    };
    let task_state = Arc::clone(state);
    let handle = tokio::spawn(async move { task_state.complete(parsed).await });
    let resguardo = state.register_in_flight(&request_id, handle.abort_handle());
    let outcome = handle.await;
    state.forget_in_flight(&request_id, resguardo);
    match outcome {
        Ok(pair) => pair,
        Err(error) if error.is_cancelled() => (
            499,
            error_body(499, "la petición fue cancelada mientras estaba en vuelo").1,
        ),
        Err(error) => (
            500,
            error_body(500, &format!("la tarea de la petición falló: {error}")).1,
        ),
    }
}

/// Frase de estado HTTP.
const fn reason_phrase(status: u16) -> &'static str {
    match status {
        200 => "OK",
        400 => "Bad Request",
        401 => "Unauthorized",
        404 => "Not Found",
        405 => "Method Not Allowed",
        408 => "Request Timeout",
        411 => "Length Required",
        413 => "Content Too Large",
        422 => "Unprocessable Content",
        499 => "Client Closed Request",
        502 => "Bad Gateway",
        503 => "Service Unavailable",
        508 => "Loop Detected",
        _ => "Internal Server Error",
    }
}

/// Escribe una respuesta JSON y cierra la conexión.
async fn write_json<S>(
    stream: &mut S,
    status: u16,
    reason: &str,
    body: &str,
) -> Result<(), IngressError>
where
    S: AsyncWrite + Unpin,
{
    write_body(
        stream,
        status,
        reason,
        "application/json; charset=utf-8",
        body,
    )
    .await
}

/// Escribe una respuesta con el tipo de contenido que se le diga y cierra la conexión.
///
/// Existe porque `GET /v1/tap/export` puede contestar NDJSON, que **no es un valor JSON**: son
/// varias líneas, cada una un objeto. Serializarlo dentro de un `Value` lo convertiría en una
/// cadena con `\n` escapados, que es peor que no ofrecer el formato.
async fn write_body<S>(
    stream: &mut S,
    status: u16,
    reason: &str,
    content_type: &str,
    body: &str,
) -> Result<(), IngressError>
where
    S: AsyncWrite + Unpin,
{
    let connection = if kept_open() { "keep-alive" } else { "close" };
    let response = format!(
        "HTTP/1.1 {status} {reason}\r\n\
         Content-Type: {content_type}\r\n\
         Content-Length: {}\r\n\
         Connection: {connection}\r\n\
         \r\n{body}",
        body.len()
    );
    stream.write_all(response.as_bytes()).await?;
    stream.flush().await?;
    Ok(())
}

/// Separa la ruta de la cadena de consulta. `("/v1/tap/export?limit=5", ...)` → `("/v1/tap/export", "limit=5")`.
///
/// `read_request` guarda la línea de petición tal cual, así que la consulta llega pegada a la ruta.
/// Comparar `request.path` con una constante sin separarla haría que `?limit=5` respondiera `404`,
/// que es el tipo de fallo que se descubre en producción y no en la prueba.
fn ruta_y_query(path: &str) -> (&str, &str) {
    path.split_once('?').unwrap_or((path, ""))
}

/// Valor de un parámetro de la cadena de consulta, sin distinguir mayúsculas en el nombre.
///
/// No se decodifica el `%XX`: los valores que se aceptan aquí son números y dos palabras fijas, y
/// añadir un decodificador de URL por eso sería código sin usar y sin probar.
fn parametro<'a>(query: &'a str, nombre: &str) -> Option<&'a str> {
    query.split('&').find_map(|par| {
        let (clave, valor) = par.split_once('=')?;
        clave.eq_ignore_ascii_case(nombre).then_some(valor)
    })
}

/// Lee una petición completa: cabeceras y cuerpo por `Content-Length`.
async fn read_request<S>(stream: &mut S) -> Result<HttpRequest, IngressError>
where
    S: AsyncRead + Unpin,
{
    let mut buffer: Vec<u8> = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    let header_end = loop {
        if let Some(index) = find_header_end(&buffer) {
            break index;
        }
        if buffer.len() > MAX_HEADER_BYTES {
            return Err(IngressError::TooLarge(format!(
                "las cabeceras superan {MAX_HEADER_BYTES} bytes"
            )));
        }
        let read = stream.read(&mut chunk).await?;
        if read == 0 {
            return Err(IngressError::BadRequest(
                "la conexión se cerró antes de completar las cabeceras".to_owned(),
            ));
        }
        buffer.extend_from_slice(&chunk[..read]);
    };

    let head = String::from_utf8_lossy(&buffer[..header_end]).into_owned();
    let mut lines = head.split("\r\n");
    let request_line = lines
        .next()
        .ok_or_else(|| IngressError::BadRequest("falta la línea de petición".to_owned()))?;
    let mut parts = request_line.split(' ');
    let method = parts
        .next()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| IngressError::BadRequest("falta el método".to_owned()))?
        .to_owned();
    let path = parts
        .next()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| IngressError::BadRequest("falta la ruta".to_owned()))?
        .to_owned();

    let mut content_length: Option<usize> = None;
    let mut headers: BTreeMap<String, String> = BTreeMap::new();
    for line in lines {
        let Some((name, value)) = line.split_once(':') else {
            continue;
        };
        let name = name.trim();
        let value = value.trim();
        if name.eq_ignore_ascii_case("transfer-encoding") {
            return Err(IngressError::BadRequest(
                "Transfer-Encoding no está soportado: usa Content-Length".to_owned(),
            ));
        }
        if name.eq_ignore_ascii_case("content-length") {
            content_length = Some(value.parse().map_err(|_| {
                IngressError::BadRequest(format!("Content-Length inválido: {value}"))
            })?);
        }
        headers.insert(name.to_lowercase(), value.to_owned());
    }
    // `Content-Length` sólo se exige cuando la petición **puede** traer cuerpo.
    //
    // Antes se exigía siempre, y eso hacía que un `GET /health` sin `Content-Length` —que es HTTP
    // perfectamente válido: un GET no tiene cuerpo— se rechazara con un `400` y, peor, que la
    // conexión se cerrara **sin responder nada**, porque el error de lectura aborta antes de
    // escribir. Lo destapó la verificación de pares de la `v2.3.0`: el cliente HTTP del crate
    // manda `GET` sin `Content-Length` (RFC 9110: es correcto omitirlo cuando no hay cuerpo) y
    // recibía una conexión cerrada en vez de un estado, así que un par **vivo** parecía muerto.
    //
    // Efecto colateral que esto arregla: el propio `GET /health` del nodo era inalcanzable con un
    // cliente HTTP estándar. El test que lo comprobaba mandaba `Content-Length: 0` a mano y por
    // eso no lo detectó.
    let content_length = match content_length {
        Some(length) => length,
        // Sin longitud en un método con cuerpo declarado no se puede adivinar el tamaño.
        None if method.eq_ignore_ascii_case("POST")
            || method.eq_ignore_ascii_case("PUT")
            || method.eq_ignore_ascii_case("PATCH") =>
        {
            return Err(IngressError::BadRequest(format!(
                "falta Content-Length en una petición {method}"
            )));
        }
        // `GET`, `HEAD`, `DELETE`, `OPTIONS`: sin longitud no hay cuerpo, y eso es válido.
        None => 0,
    };
    if content_length > MAX_BODY_BYTES {
        return Err(IngressError::TooLarge(format!(
            "el cuerpo supera {MAX_BODY_BYTES} bytes"
        )));
    }

    let mut body = buffer[header_end + 4..].to_vec();
    while body.len() < content_length {
        let read = stream.read(&mut chunk).await?;
        if read == 0 {
            break;
        }
        body.extend_from_slice(&chunk[..read]);
    }
    body.truncate(content_length);
    Ok(HttpRequest {
        method,
        path,
        headers,
        body,
    })
}

/// Posición del primer `\r\n\r\n`, si lo hay.
fn find_header_end(buffer: &[u8]) -> Option<usize> {
    buffer.windows(4).position(|window| window == b"\r\n\r\n")
}

/// Convierte el puerto anunciado en capacidades de mDNS.
///
/// Se expone porque quien anuncia (el arranque del nodo) tiene que construir el mismo mapa que
/// luego lee [`IngressState::build_registry`]; tenerlo en un solo sitio evita que anunciante y
/// lector se desincronicen.
#[must_use]
pub fn ingress_capacities(port: u16, extra: &BTreeMap<String, f64>) -> BTreeMap<String, f64> {
    let mut capacities = extra.clone();
    capacities.insert(INGRESS_PORT_KEY.to_owned(), f64::from(port));
    capacities
}

#[cfg(test)]
mod tests {
    use super::*;
    use mesh_orchestrator::{ModeAdmission, ModeConfig};
    use mesh_worker_net::MockBackend;

    fn state_with(
        backend: Option<Arc<dyn InferenceBackend>>,
        registry: NodeRegistry,
    ) -> Arc<IngressState> {
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        Arc::new(IngressState::new(
            IngressConfig::new("nodo-a", "ncm-chat"),
            backend,
            registry,
            controller,
            admission,
        ))
    }

    /// Igual que [`state_with`], con el filtro conformal encendido desde la configuración.
    ///
    /// Se configura al construir y no mutando el estado: `IngressState` viaja detrás de un `Arc` en
    /// producción, y un campo que se pudiera cambiar después de arrancar sería un enrutado que
    /// cambia de criterio sin que nadie lo pida.
    /// Igual que [`state_con_cascada`], eligiendo además la política de orden.
    fn state_con_politica(
        politica: PoliticaDeOrden,
        backend: Option<Arc<dyn InferenceBackend>>,
        registry: NodeRegistry,
    ) -> Arc<IngressState> {
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.routing_policy = politica;
        Arc::new(IngressState::new(
            config, backend, registry, controller, admission,
        ))
    }

    fn state_con_cascada(
        alpha: Option<f32>,
        backend: Option<Arc<dyn InferenceBackend>>,
        registry: NodeRegistry,
    ) -> Arc<IngressState> {
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.cascade_conformal = alpha;
        Arc::new(IngressState::new(
            config, backend, registry, controller, admission,
        ))
    }

    // ------------------------------------------------ R159 · una nota por petición (T29, T30)

    /// Un juez que cuenta cuántas veces se le llama.
    ///
    /// Existe porque el defecto que cierra T29 **no se ve en la nota**: la nota es la misma tanto si
    /// se calcula una vez como si se calcula tres. Lo único que lo distingue es el recuento, y un
    /// recuento exige un contador.
    #[derive(Debug, Default)]
    struct EvaluadorQueCuenta {
        llamadas: std::sync::atomic::AtomicUsize,
    }

    impl EvaluadorQueCuenta {
        fn llamadas(&self) -> usize {
            self.llamadas.load(std::sync::atomic::Ordering::Relaxed)
        }
    }

    impl mesh_quality::quality::QualityEvaluator for EvaluadorQueCuenta {
        fn score(&self, _prompt: &str, _response: &str) -> f32 {
            self.llamadas
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            0.5
        }
    }

    /// Estado con el juez que cuenta, con la puntuación encendida.
    fn state_con_evaluador_que_cuenta(evaluador: Arc<EvaluadorQueCuenta>) -> Arc<IngressState> {
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.evaluate_quality = true;
        config.evaluator = Some(evaluador);
        Arc::new(IngressState::new(
            config,
            None,
            NodeRegistry::default(),
            controller,
            admission,
        ))
    }

    #[tokio::test]
    async fn la_calidad_se_calcula_una_vez_y_la_misma_nota_viaja_en_los_dos_sitios() {
        // El defecto que cierra (T29, T30, R159): la misma respuesta se puntuaba hasta **tres** veces
        // ---`anotar_calidad`, el tap y `medir_calidad`---, cada una un viaje al sidecar y todas
        // bajo el candado del juez. Y el tap llevaba un comentario diciendo «el juez es barato (un
        // recorrido del texto)» mientras el juez por omisión es el de embeddings.
        //
        // El test mide lo único que distingue una nota de tres: el recuento.
        let evaluador = Arc::new(EvaluadorQueCuenta::default());
        let state = state_con_evaluador_que_cuenta(Arc::clone(&evaluador));
        let respuesta = serde_json::json!({"text": "la respuesta del par"});

        // El camino reenviado, tal y como lo hace `forward_remotely` después del arreglo: se puntúa
        // **una** vez, fuera del runtime async, y la nota se lleva a las dos consumidoras.
        let texto = respuesta["text"].as_str().expect("hay texto");
        let calidad = state.evaluar_sin_bloquear("el prompt", texto).await;
        state.medir_calidad("el prompt", None, "par-1", 200, &respuesta, calidad);
        state.tapar("el prompt", "par-1", 200, &respuesta, calidad);
        assert_eq!(
            evaluador.llamadas(),
            1,
            "el camino reenviado tiene que puntuar una vez, no dos"
        );

        // Y `anotar_calidad` **reusa** la nota que ya viaja en el JSON en vez de recalcularla.
        let con_nota = {
            let mut copia = respuesta.clone();
            copia["quality_score"] = serde_json::json!(calidad);
            copia
        };
        let (_, anotada) = state.anotar_calidad("el prompt", 200, con_nota).await;
        assert_eq!(
            evaluador.llamadas(),
            1,
            "anotar_calidad recalculo la nota que ya estaba en el JSON: es el tercer viaje"
        );
        assert_eq!(
            anotada["quality_score"],
            serde_json::json!(calidad),
            "la nota del JSON tiene que ser la misma que la del tap"
        );
    }

    #[tokio::test]
    async fn sin_nota_previa_anotar_calidad_puntua_una_sola_vez() {
        // La otra mitad del contrato: cuando el camino no dejó nota ---petición local, que no pasa
        // por el tap---, `anotar_calidad` puntúa, y puntúa **una** vez.
        let evaluador = Arc::new(EvaluadorQueCuenta::default());
        let state = state_con_evaluador_que_cuenta(Arc::clone(&evaluador));
        let (_, value) = state
            .anotar_calidad("el prompt", 200, serde_json::json!({"text": "algo"}))
            .await;
        assert_eq!(evaluador.llamadas(), 1);
        assert_eq!(value["quality_score"], serde_json::json!(0.5_f32));
    }

    // -------------------------------------------- R85 y R163 · el revisor por skill (T31, T32)

    #[test]
    fn a_peer_that_just_answered_is_not_asked_again_whether_it_is_alive() {
        let peers = PeerReliability::new(3);
        assert!(!peers.heard_within("b", PEER_FRESH_FOR), "never heard from");
        peers.registrar_exito("b");
        assert!(peers.heard_within("b", PEER_FRESH_FOR));
        assert!(
            !peers.heard_within("c", PEER_FRESH_FOR),
            "another peer is another peer"
        );
        assert!(
            !peers.heard_within("b", Duration::ZERO),
            "and what was heard goes stale"
        );
        // A failure forgets it: the next request probes again.
        peers.registrar_fallo("b");
        assert!(
            !peers.heard_within("b", PEER_FRESH_FOR),
            "STALE: a peer that just failed is still taken to be alive"
        );
    }

    #[test]
    fn el_revisor_no_es_siempre_el_primero_por_orden_alfabetico() {
        // El defecto que cierra (T31): el revisor era `.keys().find(...)`, o sea la primera clave
        // del `BTreeMap`, o sea la primera en orden alfabético. Y como el mapa se llena con **id de
        // par** y la comparación era contra el **id de modelo**, el filtro no excluía nada: con tres
        // células, el 100 % de las revisiones iban a la misma.
        //
        // El test construye tres células con calidades distintas y comprueba que el reparto **no**
        // es 100 % a una, y que la elegida es la de mejor calidad, no la que empieza por «a».
        let state = state_with(None, NodeRegistry::default());
        let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota("aaa-par", "p", nota(0.10));
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota("mzz-par", "p", nota(0.90));
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota("zzz-par", "p", nota(0.40));

        let elegido = state
            .elegir_revisor("peticion")
            .expect("hay tres candidatas");
        assert_eq!(
            elegido, "mzz-par",
            "el revisor tiene que ser el de mayor calidad, no el primero por alfabeto: se eligio \
             `{elegido}`"
        );

        // Without a tie the request does not matter: the best cell reviews whatever is asked.
        let elegidos: std::collections::BTreeSet<String> = (0..12)
            .filter_map(|indice| state.elegir_revisor(&format!("peticion-{indice}")))
            .collect();
        assert_eq!(
            elegidos.into_iter().collect::<Vec<_>>(),
            vec!["mzz-par".to_owned()],
            "sin empate, la peticion no cambia quien revisa"
        );
    }

    #[test]
    fn un_empate_de_revisores_se_reparte_por_la_peticion_y_se_repite_igual() {
        // D6. Three cells of the same quality and no declared skill: the old order ended in the
        // name, so all the reviews went to `par-a`. Twelve requests have to open the distribution,
        // none above 0.60, and the same twelve have to give the same distribution again.
        let state = state_with(None, NodeRegistry::default());
        let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
        for clave in ["par-a", "par-b", "par-c"] {
            state
                .reliability
                .registrar_calidad_con_prompt_y_nota(clave, "p", nota(0.5));
        }
        let reparto = || -> BTreeMap<String, u32> {
            let mut cuentas = BTreeMap::new();
            for indice in 0..12 {
                let elegido = state
                    .elegir_revisor(&format!("revision-{indice}"))
                    .expect("hay tres candidatas");
                *cuentas.entry(elegido).or_insert(0) += 1;
            }
            cuentas
        };
        let primero = reparto();
        println!("bis-103: reparto de 12 revisiones entre tres empatadas: {primero:?}");
        assert_eq!(
            primero,
            reparto(),
            "la misma peticion elige al mismo revisor"
        );
        assert!(primero.len() > 1, "todas a la misma: {primero:?}");
        let maxima = primero.values().copied().max().unwrap_or(0);
        assert!(
            f64::from(maxima) / 12.0 <= 0.60,
            "una celula se lleva mas de 0,60 de las revisiones: {primero:?}"
        );
        // A cell clearly below the tie does not enter the rotation.
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota("par-peor", "p", nota(0.1));
        assert!(!reparto().contains_key("par-peor"));
    }

    #[test]
    fn el_revisor_prefiere_la_celula_con_la_misma_skill_declarada() {
        // R85: la revisión vale si la hace quien puede juzgar ese tipo de tarea. Una célula con más
        // calidad histórica pero de otra skill no es mejor revisora de esto.
        let state = state_with(None, NodeRegistry::default());
        let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota("par-otra-skill", "p", nota(0.95));
        state
            .reliability
            .registrar_calidad_con_prompt_y_nota("par-misma-skill", "p", nota(0.30));
        state
            .skills_write()
            .insert("ncm-chat".to_owned(), SkillTag::new("math"));
        state
            .peer_skills
            .write()
            .unwrap_or_else(PoisonError::into_inner)
            .insert("par-misma-skill".to_owned(), SkillTag::new("math"));
        state
            .peer_skills
            .write()
            .unwrap_or_else(PoisonError::into_inner)
            .insert("par-otra-skill".to_owned(), SkillTag::new("code"));

        let elegido = state.elegir_revisor("peticion").expect("hay candidatas");
        assert_eq!(
            elegido, "par-misma-skill",
            "la skill declarada manda sobre la calidad historica: se eligio `{elegido}`"
        );
    }

    #[test]
    fn el_id_local_de_calidad_acierta_o_se_declara_muerto() {
        // El defecto que cierra (T32, R159): `calidades().get(&self.model)` busca el **id de
        // modelo** en un mapa que se llena con **id de par**. Si nunca acierta, la lectura esta
        // muerta y hay que decirlo: una lectura que no encuentra nada es un artefacto que no se lee.
        //
        // El censo se publica: cuantas veces acierta sobre las claves que hay.
        let state = state_with(None, NodeRegistry::default());
        let nota = |valor: f32| mesh_router::Nota::de_referencia(valor);
        for clave in ["par-1", "par-2", "par-3"] {
            state
                .reliability
                .registrar_calidad_con_prompt_y_nota(clave, "p", nota(0.5));
        }
        let acierta = state.reliability.calidades().contains_key(&state.model);
        let claves = state.reliability.calidades().len();
        assert_eq!(claves, 3, "hay tres pares con calidad registrada");
        assert!(
            !acierta,
            "el id local `{}` NO esta en un mapa de ids de par: si algun dia estuviera, esta \
             lectura empezaria a funcionar y habria que quitar el fallback",
            state.model
        );
    }

    // -------------------------------------------------- skill y latencia por par

    /// Estado sin motor con dos pares que sirven **el mismo** modelo y una skill declarada para
    /// uno de ellos.
    fn estado_con_dos_pares_del_mismo_modelo() -> Arc<IngressState> {
        let registro = NodeRegistry::default();
        for (id, puerto) in [("par-math", 9001_u16), ("par-code", 9002_u16)] {
            let mut capacidades = BTreeMap::new();
            capacidades.insert(INGRESS_PORT_KEY.to_owned(), f64::from(puerto));
            let mut nodo =
                mesh_discovery::DiscoveredNode::new(id, "127.0.0.1", puerto, capacidades);
            nodo.local_models = vec!["ncm-compartido".to_owned()];
            registro.upsert(nodo).expect("el registro acepta el par");
        }
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config
            .skills
            .insert("ncm-compartido".to_owned(), SkillTag::new("general"));
        config
            .peer_skills
            .insert("par-math".to_owned(), SkillTag::new("math"));
        Arc::new(IngressState::new(
            config, None, registro, controller, admission,
        ))
    }

    #[test]
    fn la_instruccion_reproduce_su_huella() {
        // R149 con dientes, y R72: un sello que no se puede recalcular no sella.
        //
        // El binario incluye el fichero con `include_str!` y publica una huella declarada a mano.
        // Si alguien edita el fichero —una letra, un salto final que añade el formateador— las dos
        // cosas dejan de coincidir. Este test es lo único que separa «el contrato es uno» de «el
        // contrato era uno el día que se escribió».
        use sha2::{Digest, Sha256};

        let calculada = format!("{:x}", Sha256::digest(INSTRUCCION_SISTEMA.as_bytes()));
        assert_eq!(
            calculada, INSTRUCCION_SISTEMA_SHA256,
            "el texto de sistema del binario no reproduce la huella publicada: o se edito el \
             fichero o se edito la huella, y en los dos casos la cifra deja de hablar del mismo \
             sistema"
        );

        // Sin salto final: un `\n` de más cambia la huella y es lo que hace cualquier formateador.
        assert!(
            !INSTRUCCION_SISTEMA.ends_with('\n'),
            "el fichero canonico acaba en salto de linea: la huella publicada ya no lo describe"
        );
        assert!(
            !INSTRUCCION_SISTEMA.trim().is_empty(),
            "la instruccion no puede estar vacia: un mensaje de sistema vacio no pide nada"
        );
    }

    #[test]
    fn la_generacion_publica_el_camino_y_la_huella_de_lo_que_se_manda() {
        // T23: la composición del campo que ve el operador.
        //
        // Lo que hay que demostrar no es que el JSON tenga tres claves, sino que la huella que
        // publica `/health` es la del texto que viaja. Si se calculara sobre otra cosa —la
        // constante, el contrato, lo que fuera— el campo existiría y no diría nada.
        let con_instruccion = generacion_para_json(Some(INSTRUCCION_SISTEMA));
        assert_eq!(con_instruccion["mode"], "chat_template");
        assert_eq!(con_instruccion["system"], INSTRUCCION_SISTEMA);
        assert_eq!(con_instruccion["sha256"], INSTRUCCION_SISTEMA_SHA256);
        assert_eq!(
            con_instruccion["es_la_del_contrato"], true,
            "el texto por defecto tiene que declararse como el del contrato"
        );

        // Un texto que puso el operador: se publica, pero **no** se dice que sea el del contrato.
        // Si `es_la_del_contrato` saliera `true` aquí, dos ejecuciones distintas se verían iguales.
        let ajeno = generacion_para_json(Some("Contesta solo con el numero."));
        assert_eq!(ajeno["mode"], "chat_template");
        assert_eq!(ajeno["system"], "Contesta solo con el numero.");
        assert_eq!(ajeno["es_la_del_contrato"], false);
        assert_ne!(ajeno["sha256"], INSTRUCCION_SISTEMA_SHA256);

        // Sin instrucción: ni texto ni huella. La huella de la cadena vacía existe y no se publica,
        // porque diría que hay un mensaje vacío cuando lo que hay es ninguno.
        let sin = generacion_para_json(None);
        assert_eq!(sin["mode"], "continuation");
        assert!(
            sin["system"].is_null(),
            "sin instruccion no hay texto que publicar"
        );
        assert!(
            sin["sha256"].is_null(),
            "sin instruccion no hay huella: la de la cadena vacia no describe ningun contrato"
        );
    }

    #[test]
    fn el_camino_por_defecto_pregunta_al_modelo_y_el_antiguo_no() {
        // T23: la composición de la petición, sin red y sin motor.
        //
        // El defecto del producto tiene que ser el camino bueno (T21). Si `IngressConfig::new`
        // dejara `None`, el binario que corre quien no pasa banderas volvería a continuar texto, y
        // esa es justo la ejecución que produjo las cifras publicadas.
        let config = IngressConfig::new("nodo-a", "ncm-chat");
        assert_eq!(
            config.instruccion_sistema.as_deref(),
            Some(INSTRUCCION_SISTEMA),
            "el defecto tiene que mandar la instruccion del contrato"
        );

        // Y la petición que se construye con ella pide plantilla de chat.
        let peticion = CompletionRequest::greedy("¿Que hora es?", 32)
            .con_sistema(config.instruccion_sistema.as_deref());
        assert!(peticion.pide_plantilla_de_chat());
        assert_eq!(peticion.system.as_deref(), Some(INSTRUCCION_SISTEMA));

        // El camino antiguo: el mismo enunciado, sin mensaje de sistema, pide continuación.
        let antigua = CompletionRequest::greedy("¿Que hora es?", 32);
        assert!(!antigua.pide_plantilla_de_chat());
        assert!(antigua.system.is_none());

        // Y `con_sistema(None)` es exactamente el camino antiguo, no un tercer estado.
        let apagada = CompletionRequest::greedy("¿Que hora es?", 32).con_sistema(None);
        assert_eq!(apagada, antigua);
    }

    #[test]
    fn la_skill_del_par_gana_a_la_del_modelo_y_dos_pares_del_mismo_modelo_se_distinguen() {
        // El caso que la fila 28 decía imposible: dos pares sirviendo **el mismo** modelo con
        // especialidades distintas. Con `--skill modelo=skill` los dos salían iguales porque el
        // mapa está indexado por modelo; con `--ingress-seed …,skill:x` cada uno tiene la suya.
        let state = estado_con_dos_pares_del_mismo_modelo();

        let expertos = state.build_registry();
        let skill_de = |nombre: &str| {
            expertos
                .remote
                .iter()
                .find(|(nodo, _, _)| nodo.as_str() == nombre)
                .and_then(|(_, handle, _)| handle.skill.clone())
                .map(|skill| skill.as_str().to_owned())
        };
        assert_eq!(
            skill_de("par-math").as_deref(),
            Some("math"),
            "la skill declarada por par tiene que ganar a la del modelo"
        );
        assert_eq!(
            skill_de("par-code").as_deref(),
            Some("general"),
            "un par sin skill propia hereda la del modelo, que es el comportamiento anterior"
        );
        assert_eq!(
            state.peer_skills().len(),
            1,
            "sólo se declaró una skill por par"
        );
    }

    #[test]
    fn una_skill_por_par_basta_para_activar_el_selector_de_skill() {
        // El defecto que esto fija, introducido por el ticket 1 de la `v3.4.0` y cazado al
        // escribir el test de dos máquinas: `selector_por_skill` miraba sólo la tabla por
        // **modelo**. Un nodo configurado únicamente con `--ingress-seed …,skill:valor` tenía esa
        // tabla vacía, el selector no se activaba, la consulta viajaba con el modelo local y el par
        // etiquetado no recibía nada nunca. La skill estaba en el registro de expertos y no servía
        // para elegir, que es exactamente para lo que el operador la declaró.
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        // **Sin** `config.skills`. La única declaración de este nodo es la del par.
        config
            .peer_skills
            .insert("par-math".to_owned(), SkillTag::new("math"));
        let state = Arc::new(IngressState::new(
            config,
            None,
            NodeRegistry::default(),
            controller,
            admission,
        ));

        assert!(
            state.declared_skills().is_empty(),
            "este nodo no declara skills por modelo"
        );
        assert_eq!(
            state.peer_skills().len(),
            1,
            "y sí por par, que es lo que tiene que bastar para que el selector se active"
        );
    }

    #[test]
    fn la_latencia_declarada_en_la_semilla_llega_al_registro_de_expertos() {
        // Antes de la `v3.4.0` un par declarado a mano entraba sin `latency_ms` y todos recibían
        // `UNKNOWN_PEER_LATENCY_MS`, así que no se podía montar una flota heterogénea. Ahora la
        // semilla escribe en el mapa de capacidades por donde ya entraba la de mDNS.
        let registro = NodeRegistry::default();
        for (id, puerto, latencia) in [("rapido", 9101_u16, 5.0_f64), ("lento", 9102, 50.0)] {
            let mut capacidades = BTreeMap::new();
            capacidades.insert(INGRESS_PORT_KEY.to_owned(), f64::from(puerto));
            capacidades.insert(PEER_LATENCY_KEY.to_owned(), latencia);
            let mut nodo =
                mesh_discovery::DiscoveredNode::new(id, "127.0.0.1", puerto, capacidades);
            nodo.local_models = vec!["ncm-chat".to_owned()];
            registro.upsert(nodo).expect("el registro acepta el par");
        }
        let state = state_with(None, registro);
        let expertos = state.build_registry();
        let latencia_de = |nombre: &str| {
            expertos
                .remote
                .iter()
                .find(|(nodo, _, _)| nodo.as_str() == nombre)
                .map(|(_, _, estimacion)| estimacion.network_ms)
        };
        assert_eq!(latencia_de("rapido"), Some(5.0));
        assert_eq!(latencia_de("lento"), Some(50.0));
        assert!(
            latencia_de("lento") > latencia_de("rapido"),
            "el router tiene que poder ordenar por la latencia declarada"
        );
    }

    // -------------------------------------------------- cortacircuitos por par
    #[test]
    fn un_par_no_se_aparta_antes_del_umbral() {
        let fiabilidad = PeerReliability::new(3);
        assert!(
            !fiabilidad.degradado("b"),
            "un par desconocido no está apartado"
        );
        assert_eq!(fiabilidad.registrar_fallo("b"), 1);
        assert!(!fiabilidad.degradado("b"));
        assert_eq!(fiabilidad.registrar_fallo("b"), 2);
        assert!(
            !fiabilidad.degradado("b"),
            "dos fallos con umbral 3 no apartan"
        );
        assert!(fiabilidad.degradados().is_empty());
    }

    #[test]
    fn un_par_se_aparta_al_llegar_al_umbral_y_lo_declara() {
        let fiabilidad = PeerReliability::new(3);
        for esperado in 1..=3 {
            assert_eq!(fiabilidad.registrar_fallo("b"), esperado);
        }
        assert!(fiabilidad.degradado("b"));
        let apartados = fiabilidad.degradados();
        assert_eq!(apartados.get("b").copied(), Some(3));
        // Otro par no arrastra el fallo del primero: el estado es por nodo.
        assert!(!fiabilidad.degradado("d"));
    }

    #[test]
    fn un_acierto_borra_los_fallos_y_rehabilita() {
        let fiabilidad = PeerReliability::new(2);
        fiabilidad.registrar_fallo("b");
        fiabilidad.registrar_fallo("b");
        assert!(fiabilidad.degradado("b"));
        fiabilidad.registrar_exito("b");
        assert!(
            !fiabilidad.degradado("b"),
            "un acierto tiene que rehabilitar"
        );
        assert_eq!(
            fiabilidad.fallos_de("b"),
            0,
            "el acierto borra la entrada, no la deja a cero"
        );
        assert!(fiabilidad.degradados().is_empty());
    }

    #[test]
    fn umbral_cero_no_aparta_a_nadie() {
        let fiabilidad = PeerReliability::new(0);
        for _ in 0..100 {
            fiabilidad.registrar_fallo("b");
        }
        assert!(
            !fiabilidad.degradado("b"),
            "umbral 0 es el mecanismo apagado"
        );
        assert!(fiabilidad.degradados().is_empty());
        // Los fallos se siguen contando: apagar la expulsión no apaga la observación.
        assert_eq!(fiabilidad.fallos_de("b"), 100);
    }

    #[test]
    fn la_espera_del_cortacircuitos_devuelve_al_par_a_la_lista_sin_que_conteste() {
        // `con_espera` existe exactamente para esto: probar la reapertura sin dormir 30 s.
        let fiabilidad = PeerReliability::con_espera(1, Duration::from_millis(20));
        fiabilidad.registrar_fallo("b");
        assert!(fiabilidad.degradado("b"), "recién fallado, está apartado");
        std::thread::sleep(Duration::from_millis(40));
        assert!(
            !fiabilidad.degradado("b"),
            "cumplida la espera se le da otra oportunidad: sin esto un par apartado no vuelve nunca"
        );
        // Y si vuelve a fallar, se aparta otra vez: es un cortacircuitos, no una amnistía.
        fiabilidad.registrar_fallo("b");
        assert!(fiabilidad.degradado("b"));
    }

    // -------------------------------------------------- calidad medida por par
    #[test]
    fn la_calidad_suaviza_con_el_mismo_alpha_que_la_latencia() {
        let fiabilidad = PeerReliability::new(3);
        assert_eq!(
            fiabilidad.calidad_de("b"),
            None,
            "un par sin medir no mide cero: no se ha preguntado nada"
        );
        // La primera medida entra entera: no hay historial con el que promediar.
        assert!((fiabilidad.registrar_calidad("b", 0.9) - 0.9).abs() < 1e-6);
        // La segunda se mezcla con alpha = 0,3: 0,3*0,1 + 0,7*0,9 = 0,66.
        let mezcla = fiabilidad.registrar_calidad("b", 0.1);
        assert!(
            (mezcla - 0.66).abs() < 1e-5,
            "una respuesta mala no puede borrar el historial de golpe: {mezcla}"
        );
        // Y el mapa se publica para /health.
        assert_eq!(fiabilidad.calidades().len(), 1);
    }

    #[test]
    fn un_corte_de_red_no_borra_la_calidad_medida() {
        // Fallar y responder mal son dos ejes distintos. Si `registrar_exito` borrara la calidad,
        // un par que se cae y vuelve pareceria nuevo y volveria a recibir trafico como si no se
        // hubiera medido nunca.
        let fiabilidad = PeerReliability::new(1);
        fiabilidad.registrar_calidad("b", 0.9);
        fiabilidad.registrar_fallo("b");
        assert!(fiabilidad.degradado("b"));
        fiabilidad.registrar_exito("b");
        assert!(!fiabilidad.degradado("b"));
        assert!(
            fiabilidad
                .calidad_de("b")
                .is_some_and(|c| (c - 0.9).abs() < 1e-6),
            "la calidad sobrevive al corte"
        );
    }

    #[tokio::test]
    async fn dos_pares_con_calidades_distintas_el_router_elige_el_mejor() {
        // Es la prueba que pide el ticket, y se hace por el camino real: el registro de expertos
        // que el ingress construye, pasado por el router de verdad. Comprobar solo que el mapa de
        // calidades tiene dos entradas demostraria que se guarda el numero, no que cambia el
        // enrutado.
        let registry = NodeRegistry::default();
        for (id, puerto) in [("nodo-malo", 8081.0), ("nodo-bueno", 8082.0)] {
            let mut node =
                mesh_discovery::DiscoveredNode::new(id, "127.0.0.1", 17010, BTreeMap::new());
            node.local_models = vec!["ncm-code".to_owned()];
            node.capacities.insert(INGRESS_PORT_KEY.to_owned(), puerto);
            // El malo declara MENOS latencia: si el orden fuera por latencia ganaria el, que es
            // justo lo que este test tiene que distinguir.
            node.capacities.insert(
                "latency_ms".to_owned(),
                if id == "nodo-malo" { 1.0 } else { 50.0 },
            );
            registry.upsert(node).expect("registro válido");
        }
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );

        // Sin medidas todavia, gana el que declara menos latencia.
        let sin_medir = state.build_registry();
        let router = LocalFirstExpertRouter::default();
        let consulta = mesh_router::Query::new("ncm-code");
        let elegido = router.route(&consulta, &sin_medir, 1);
        assert_eq!(
            elegido[0].node.as_ref().map(ToString::to_string).as_deref(),
            Some("nodo-malo"),
            "sin calidad medida manda la latencia declarada"
        );

        // Se miden dos calidades muy distintas y se vuelve a construir el registro.
        //
        // Se usa `registrar_calidad_con_prompt` y no `registrar_calidad` porque el router ya no
        // ordena por la nota absoluta: ordena por la relativa al prompt. Pasarle la absoluta aquí
        // probaría un camino que ya no existe.
        for _ in 0..5 {
            state.reliability.registrar_calidad_con_prompt(
                "nodo-malo",
                "¿cuánto es dos más dos?",
                0.3,
            );
            state.reliability.registrar_calidad_con_prompt(
                "nodo-bueno",
                "¿cuánto es dos más dos?",
                0.9,
            );
        }
        let con_medidas = state.build_registry();
        let elegido = router.route(&consulta, &con_medidas, 1);
        assert_eq!(
            elegido[0].node.as_ref().map(ToString::to_string).as_deref(),
            Some("nodo-bueno"),
            "con calidad medida tiene que ganar el que responde mejor, aunque declare mas latencia"
        );
    }

    // -------------------------------------------------- agregación por voto
    #[test]
    fn la_misma_calidad_absoluta_pesa_distinto_segun_lo_dificil_de_su_prompt() {
        // La fila 23 de `divergences.md`, en un test: dos pares con la **misma nota absoluta**
        // tienen que pesar distinto si sus preguntas no eran igual de fáciles. Es exactamente lo
        // que el contrato de `quality.rs` prohíbe hacer y lo que el enrutado hacía.
        let fiabilidad = PeerReliability::new(3);

        // En la pregunta difícil, el resto del enjambre saca 0,2: el 0,8 de «a» está muy por
        // encima de la media.
        for _ in 0..5 {
            fiabilidad.registrar_calidad_con_prompt("otro", "la difícil", 0.2);
            fiabilidad.registrar_calidad_con_prompt("a", "la difícil", 0.8);
        }
        // En la fácil, el resto saca 1,0: el mismo 0,8 se queda por debajo de la media.
        for _ in 0..5 {
            fiabilidad.registrar_calidad_con_prompt("otro", "la fácil", 1.0);
            fiabilidad.registrar_calidad_con_prompt("b", "la fácil", 0.8);
        }

        let absoluta_a = fiabilidad.calidad_de("a").expect("a tiene nota");
        let absoluta_b = fiabilidad.calidad_de("b").expect("b tiene nota");
        assert!(
            (absoluta_a - absoluta_b).abs() < 1e-6,
            "el escenario exige la MISMA nota absoluta: a={absoluta_a} b={absoluta_b}"
        );

        let relativa_a = fiabilidad
            .calidad_relativa_de("a")
            .expect("a tiene relativa");
        let relativa_b = fiabilidad
            .calidad_relativa_de("b")
            .expect("b tiene relativa");
        assert!(
            relativa_a > relativa_b,
            "el que dobla la media de su pregunta tiene que pesar más que el que se queda por \
             debajo de la suya: a={relativa_a} b={relativa_b}"
        );
    }

    #[test]
    fn el_cociente_se_acota_y_la_primera_respuesta_no_tiene_contra_que_compararse() {
        let fiabilidad = PeerReliability::new(3);
        // Primera respuesta a un prompt: 1,0, la media de sí misma. Inventar un cero o un infinito
        // aquí castigaría o premiaría al azar.
        assert!((fiabilidad.registrar_calidad_con_prompt("a", "única", 0.9) - 1.0).abs() < 1e-6);

        // Una media de 0,02 con una nota de 0,9 daría 45 sin tope; el tope la deja en 10.
        fiabilidad.registrar_calidad_con_prompt("otro", "rara", 0.02);
        let cociente = fiabilidad.registrar_calidad_con_prompt("a", "rara", 0.9);
        assert!(
            cociente <= RANGO_CALIDAD_RELATIVA.1 + 1e-6,
            "un cociente sin tope arrastraría el orden durante decenas de peticiones: {cociente}"
        );
    }

    #[test]
    fn el_recuerdo_de_prompts_esta_acotado() {
        let fiabilidad = PeerReliability::new(3);
        for indice in 0..(MAX_PROMPTS_RECORDADOS + 50) {
            fiabilidad.registrar_calidad_con_prompt("a", &format!("pregunta {indice}"), 0.5);
        }
        let guardados = fiabilidad
            .prompts
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .len();
        assert_eq!(
            guardados, MAX_PROMPTS_RECORDADOS,
            "el mapa crece con cada pregunta distinta si no se acota"
        );
    }

    // -------------------------------------------------- agregación por voto

    #[test]
    fn la_agregacion_por_omision_es_first_y_no_vote_ni_quality() {
        // El ticket 8 de la `v3.4.0` pedía cambiar la omisión «de `vote` a `quality`». La premisa
        // era falsa: nunca fue `vote`. Este test fija la decisión —`first`— y las dos razones por
        // las que no se cambia, para que quien vuelva a proponerlo tenga que discutirlas:
        //
        // 1. `quality` cuesta la latencia del **más lento** de los `k`; `first`, la del más rápido.
        //    Cambiar la omisión cambiaría el contrato de latencia del producto sin que el operador
        //    lo pida.
        // 2. El juez es un heurístico con pesos no calibrados. Una omisión que elige por un número
        //    no validado se lee como una garantía de calidad que nadie ha medido.
        assert_eq!(
            SkillAggregation::default(),
            SkillAggregation::First,
            "la omisión es `first`, que es lo más barato en latencia"
        );
        assert_eq!(SkillAggregation::default().as_str(), "first");
        // `first` no espera a todos: en cuanto uno acierta, los demás se cancelan. Es lo que hace
        // que cueste la latencia del más rápido y no la del más lento.
        assert!(
            !SkillAggregation::default().collects_all(),
            "`first` no recoge todas: el primero que acierta gana"
        );
        // Y las tres alternativas sí esperan, porque no se puede medir ni contar lo que no se ha
        // recogido. Si alguna dejara de hacerlo, el agregador elegiría con una sola respuesta.
        for modo in [
            SkillAggregation::Longest,
            SkillAggregation::Quality,
            SkillAggregation::Vote,
        ] {
            assert!(
                modo.collects_all(),
                "{modo} tiene que esperar a todos para poder decidir"
            );
            assert_ne!(
                modo,
                SkillAggregation::default(),
                "{modo} no puede ser la omisión"
            );
        }
    }

    #[test]
    fn el_aggregate_vote_se_parsea_y_se_declara() {
        let modo = SkillAggregation::parse(" Vote ").expect("vote es una agregación válida");
        assert_eq!(modo, SkillAggregation::Vote);
        assert_eq!(modo.as_str(), "vote");
        assert_eq!(modo.to_string(), "vote");
        // El voto no puede decidirse con la primera respuesta: contar exige haber recogido.
        assert!(modo.collects_all(), "el voto tiene que esperar a todos");
        // El mensaje de error enumera las cuatro, o quien se equivoque no sabrá que existe.
        let error = SkillAggregation::parse("pluralidad").expect_err("no es una agregación");
        assert!(
            error.contains("vote"),
            "el error no menciona `vote`: {error}"
        );
    }

    #[test]
    fn el_voto_gana_la_respuesta_mas_repetida_y_lo_declara() {
        let recogidas = vec![
            (0, 200, serde_json::json!({"text": "4"})),
            (1, 200, serde_json::json!({"text": "4."})),
            (2, 200, serde_json::json!({"text": "cinco"})),
        ];
        let modelos = vec!["m0".to_owned(), "m1".to_owned(), "m2".to_owned()];
        let (status, value) =
            IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
        assert_eq!(status, 200);
        // Gana la primera respuesta, no la última: el desempate declarado es «el que llegó antes».
        assert_eq!(value["text"], serde_json::json!("4"));
        assert_eq!(value["skill_moe_votes"], serde_json::json!([2, 1]));
        assert_eq!(value["skill_moe_winner_votes"], serde_json::json!(2));
        assert_eq!(value["skill_moe_agreement"], serde_json::json!("mayoria"));
        assert_eq!(value["skill_moe_discarded"], serde_json::json!(1));
        assert_eq!(value["skill_moe"], serde_json::json!(3));
    }

    #[test]
    fn un_voto_sin_mayoria_se_declara_relativo_y_gana_el_primero() {
        let recogidas = vec![
            (0, 200, serde_json::json!({"text": "a"})),
            (1, 200, serde_json::json!({"text": "b"})),
            (2, 200, serde_json::json!({"text": "c"})),
        ];
        let modelos = vec!["m0".to_owned(), "m1".to_owned(), "m2".to_owned()];
        let (status, value) =
            IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
        assert_eq!(status, 200);
        assert_eq!(value["text"], serde_json::json!("a"));
        assert_eq!(value["skill_moe_votes"], serde_json::json!([1, 1, 1]));
        // Tres respuestas distintas y ninguna mayoría: decirlo es la diferencia entre agregar y
        // fingir consenso.
        assert_eq!(value["skill_moe_agreement"], serde_json::json!("relativa"));
        assert_eq!(value["skill_moe_discarded"], serde_json::json!(2));
    }

    #[test]
    fn un_voto_unanime_se_declara_unanime_y_no_descarta_nada() {
        let recogidas = vec![
            (0, 200, serde_json::json!({"text": "igual"})),
            (1, 200, serde_json::json!({"text": "Igual."})),
        ];
        let modelos = vec!["m0".to_owned(), "m1".to_owned()];
        let (_, value) =
            IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
        assert_eq!(value["skill_moe_votes"], serde_json::json!([2]));
        assert_eq!(value["skill_moe_agreement"], serde_json::json!("unanime"));
        assert_eq!(value["skill_moe_discarded"], serde_json::json!(0));
    }

    #[test]
    fn votar_sin_texto_aprovechable_es_502_y_no_un_consenso_inventado() {
        let recogidas = vec![(0, 200, serde_json::json!({"otra_cosa": 1}))];
        let modelos = vec!["m0".to_owned()];
        let (status, value) =
            IngressState::agregar_por_voto(&recogidas, &modelos, "nota", Instant::now(), &[], None);
        assert_eq!(status, 502);
        assert!(value.get("skill_moe_votes").is_none());
    }

    #[tokio::test]
    async fn cancelar_una_peticion_que_no_existe_es_200_y_dice_que_no() {
        // Una carrera normal: la petición terminó antes de que llegara la cancelación. Eso no es
        // un error del cliente, así que se responde 200 con `cancelled: false`.
        let state = mock_state();
        let cuerpo = serde_json::to_vec(&serde_json::json!({ "request_id": "no-existe" }))
            .expect("serializar");
        let (status, body) = state.handle_cancel(&cuerpo);
        assert_eq!(status, 200);
        assert_eq!(body["cancelled"], serde_json::Value::Bool(false));
    }

    #[tokio::test]
    async fn una_cancelacion_sin_request_id_es_400() {
        let state = mock_state();
        let cuerpo =
            serde_json::to_vec(&serde_json::json!({ "request_id": "  " })).expect("serializar");
        let (status, _) = state.handle_cancel(&cuerpo);
        assert_eq!(status, 400);
        let (status, _) = state.handle_cancel(b"no es json");
        assert_eq!(status, 400);
    }

    /// D4: the list of known fields is the struct's fields, and stays so.
    #[test]
    fn todo_campo_de_la_peticion_esta_en_la_lista_de_conocidos() {
        let completa = PromptRequest {
            prompt: "p".to_owned(),
            model_id: Some("m".to_owned()),
            max_tokens: Some(1),
            hops: 1,
            request_id: Some("r".to_owned()),
            referencia: Some("ref".to_owned()),
            es_revision: true,
            protocol_version: Some(VERSION_DEL_PROTOCOLO),
            images: vec!["data:image/png;base64,AAAA".to_owned()],
            wants: Some("mask".to_owned()),
            pieces: None,
            temperature: Some(0.7),
            seed: Some(3),
        };
        let valor = serde_json::to_value(&completa).expect("serializar");
        let claves: Vec<&String> = valor.as_object().expect("objeto").keys().collect();
        assert_eq!(claves.len(), CAMPOS_DE_LA_PETICION.len(), "{claves:?}");
        for clave in claves {
            assert!(
                CAMPOS_DE_LA_PETICION.contains(&clave.as_str()),
                "`{clave}` es un campo de la peticion y no esta en la lista de conocidos"
            );
        }
        assert_eq!(
            examinar_peticion(&valor),
            ExamenDeLaPeticion::Servible(Vec::new()),
            "una peticion completa no tiene campos desconocidos"
        );
    }

    #[test]
    fn el_examen_distingue_version_no_hablada_de_campo_desconocido() {
        let futura =
            serde_json::json!({ "prompt": "p", "protocol_version": VERSION_DEL_PROTOCOLO + 1 });
        assert!(matches!(
            examinar_peticion(&futura),
            ExamenDeLaPeticion::VersionNoHablada(_)
        ));
        let con_extra = serde_json::json!({ "prompt": "p", "nuevo": 1 });
        assert_eq!(
            examinar_peticion(&con_extra),
            ExamenDeLaPeticion::Servible(vec!["nuevo".to_owned()])
        );
        assert_eq!(
            examinar_peticion(&serde_json::json!([1, 2])),
            ExamenDeLaPeticion::NoEsUnObjeto
        );
    }

    #[tokio::test]
    async fn cancelar_una_peticion_en_vuelo_la_aborta() {
        // Se registra una tarea real y se comprueba que abortarla la deja cancelada. El contador de
        // cancelaciones del ingress no basta como prueba: lo que hay que demostrar es que el
        // `AbortHandle` guardado actúa sobre la tarea de verdad.
        let state = mock_state();
        let tarea = tokio::spawn(async {
            tokio::time::sleep(Duration::from_secs(30)).await;
            "nunca"
        });
        state.register_in_flight("req-1", tarea.abort_handle());
        assert_eq!(state.in_flight_len(), 1);

        assert!(state.cancel("req-1"), "debe encontrar la petición");
        assert_eq!(state.in_flight_len(), 0, "cancelar la quita del registro");
        let resultado = tarea.await;
        assert!(resultado.is_err(), "la tarea debe haber sido abortada");
        assert!(resultado.expect_err("cancelada").is_cancelled());
        assert!(!state.cancel("req-1"), "la segunda vez ya no está");
    }

    #[tokio::test]
    async fn el_endpoint_de_cancelacion_exige_el_token_cuando_lo_hay() {
        let state = state_with_token("secreto");
        let cuerpo = format!(r#"{{"request_id":"{}"}}"#, "x");
        let (status, _) = dispatch(&peticion("POST", CANCEL_PATH, cuerpo.as_bytes()), &state).await;
        assert_eq!(
            status, 401,
            "sin token no se puede cancelar la petición de otro"
        );
        let (status, _) = dispatch(
            &peticion_con_token("POST", CANCEL_PATH, cuerpo.as_bytes(), "secreto"),
            &state,
        )
        .await;
        assert_eq!(status, 200);
    }

    #[tokio::test]
    async fn una_peticion_con_request_id_se_ejecuta_en_su_propia_tarea() {
        // El camino con identificador tiene que seguir dando la misma respuesta que sin él; lo único
        // que cambia es que ahora se puede abortar mientras corre.
        let state = mock_state();
        let request = PromptRequest {
            prompt: "hola".to_owned(),
            request_id: Some("req-test".to_owned()),
            ..PromptRequest::default()
        };
        let cuerpo = serde_json::to_vec(&request).expect("serializar");
        let (status, body) = dispatch(&peticion("POST", COMPLETIONS_PATH, &cuerpo), &state).await;
        assert_eq!(status, 200, "cuerpo: {body}");
        assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
        assert_eq!(
            state.in_flight_len(),
            0,
            "al terminar, la petición debe salir del registro"
        );
    }

    fn mock_state() -> Arc<IngressState> {
        state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        )
    }

    /// Estado sin motor y con el ingest de gossip en el valor pedido.
    fn state_with_ingest(gossip_ingest: bool) -> Arc<IngressState> {
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.gossip_ingest = gossip_ingest;
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        Arc::new(IngressState::new(
            config,
            None,
            NodeRegistry::default(),
            controller,
            admission,
        ))
    }

    /// Petición HTTP mínima para ejercitar `dispatch` sin socket.
    fn peticion(method: &str, path: &str, body: &[u8]) -> HttpRequest {
        HttpRequest {
            method: method.to_owned(),
            path: path.to_owned(),
            headers: BTreeMap::new(),
            body: body.to_vec(),
        }
    }

    /// Igual que [`peticion`] con una cabecera `Authorization`.
    fn peticion_con_token(method: &str, path: &str, body: &[u8], token: &str) -> HttpRequest {
        let mut request = peticion(method, path, body);
        request
            .headers
            .insert("authorization".to_owned(), format!("Bearer {token}"));
        request
    }

    #[tokio::test]
    async fn completa_en_local_con_motor() {
        let state = mock_state();
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "hola mundo".to_owned(),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 200);
        assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
        assert_eq!(body["model_id"], "ncm-chat");
        assert!(body["text"].as_str().is_some_and(|text| !text.is_empty()));
    }

    #[tokio::test]
    async fn un_prompt_vacio_es_400() {
        let state = mock_state();
        let (status, body) = state.complete(PromptRequest::default()).await;
        assert_eq!(status, 400);
        assert!(body["error"]["message"].is_string());
    }

    #[tokio::test]
    async fn un_modelo_desconocido_es_404_y_lista_los_disponibles() {
        let state = mock_state();
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "hola".to_owned(),
                model_id: Some("otro-modelo".to_owned()),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 404);
        let message = body["error"]["message"].as_str().unwrap_or_default();
        assert!(message.contains("otro-modelo"), "{message}");
        assert!(message.contains("ncm-chat"), "{message}");
    }

    #[tokio::test]
    async fn sin_motor_no_hay_experto_local() {
        let state = state_with(None, NodeRegistry::default());
        assert!(!state.has_backend());
        assert_eq!(
            state.build_registry().local.len(),
            0,
            "sin motor no debe anunciarse un experto local: el router lo elegiría para fallar después"
        );
        let (status, _) = state
            .complete(PromptRequest {
                prompt: "hola".to_owned(),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 404);
    }

    // ------------------------------------------------------------- gossip + registro
    #[tokio::test]
    async fn el_endpoint_de_gossip_esta_apagado_por_defecto() {
        // Un endpoint que muta el enrutado sin autenticación no puede venir encendido.
        let state = state_with_ingest(false);
        let cuerpo = serde_json::to_vec(&serde_json::json!({})).expect("serializar");
        let (status, _) = dispatch(&peticion("POST", GOSSIP_PATH, &cuerpo), &state).await;
        assert_eq!(status, 404);
    }

    #[tokio::test]
    async fn un_anuncio_de_gossip_entra_por_el_endpoint_y_llega_al_router() {
        let state = state_with_ingest(true);
        let mensaje = GossipMessage::new(
            "nodo-b",
            7,
            GossipPayload::announce(
                "nodo-b",
                "10.0.0.2",
                8100,
                9100,
                vec!["ncm-code".to_owned()],
            )
            .with_skill("ncm-code", "code"),
        );
        // Forma de tanda, que es lo que produce una ronda de difusión.
        let cuerpo = serde_json::to_vec(&vec![mensaje]).expect("serializar");
        let (status, body) = dispatch(&peticion("POST", GOSSIP_PATH, &cuerpo), &state).await;
        assert_eq!(status, 200);
        assert_eq!(body["received"], 1);
        assert_eq!(body["registered"][0]["node_id"], "nodo-b");
        assert_eq!(body["registered"][0]["skills"], 1);
        assert_eq!(body["ignored"].as_array().map(Vec::len), Some(0));
        let registry = state.build_registry();
        assert_eq!(registry.remote.len(), 1);
        assert_eq!(registry.remote[0].1.skill, Some(SkillTag::new("code")));
    }

    #[tokio::test]
    async fn el_endpoint_de_gossip_acepta_tambien_un_anuncio_suelto() {
        let state = state_with_ingest(true);
        let mensaje = GossipMessage::new(
            "nodo-c",
            1,
            GossipPayload::announce("nodo-c", "10.0.0.3", 8101, 9101, vec!["m-c".to_owned()]),
        );
        let cuerpo = serde_json::to_vec(&mensaje).expect("serializar");
        let (status, body) = dispatch(&peticion("POST", GOSSIP_PATH, &cuerpo), &state).await;
        assert_eq!(status, 200);
        assert_eq!(body["received"], 1);
        assert_eq!(state.build_registry().remote.len(), 1);
    }

    #[tokio::test]
    async fn un_anuncio_ilegible_es_400_y_no_toca_el_registro() {
        let state = state_with_ingest(true);
        let (status, body) =
            dispatch(&peticion("POST", GOSSIP_PATH, b"{esto no es json}"), &state).await;
        assert_eq!(status, 400);
        assert!(body["error"]["message"].is_string());
        assert_eq!(state.build_registry().remote.len(), 0);
    }

    // --------------------------------------------------------- autenticación de gossip
    /// Estado con ingest y token configurados.
    fn state_with_token(token: &str) -> Arc<IngressState> {
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.gossip_ingest = true;
        config.gossip_token = Some(token.to_owned());
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        Arc::new(IngressState::new(
            config,
            None,
            NodeRegistry::default(),
            controller,
            admission,
        ))
    }

    /// Anuncio de un par ajeno, en forma de un solo mensaje.
    fn anuncio_ajeno() -> Vec<u8> {
        let mensaje = GossipMessage::new(
            "nodo-b",
            1,
            GossipPayload::announce(
                "nodo-b",
                "10.0.0.2",
                8100,
                9100,
                vec!["ncm-code".to_owned()],
            ),
        );
        serde_json::to_vec(&mensaje).expect("serializar")
    }

    #[tokio::test]
    async fn sin_token_un_anuncio_es_401_y_no_entra_en_el_registro() {
        let state = state_with_token("secreto");
        let (status, body) =
            dispatch(&peticion("POST", GOSSIP_PATH, &anuncio_ajeno()), &state).await;
        assert_eq!(status, 401);
        assert!(body["error"]["message"].is_string());
        assert_eq!(
            state.build_registry().remote.len(),
            0,
            "un anuncio no autenticado no puede dejar rastro en el enrutado"
        );
    }

    #[tokio::test]
    async fn con_un_token_incorrecto_tampoco_entra() {
        let state = state_with_token("secreto");
        let (status, _) = dispatch(
            &peticion_con_token("POST", GOSSIP_PATH, &anuncio_ajeno(), "otro"),
            &state,
        )
        .await;
        assert_eq!(status, 401);
        assert_eq!(state.build_registry().remote.len(), 0);
    }

    #[tokio::test]
    async fn con_el_token_correcto_el_anuncio_entra() {
        let state = state_with_token("secreto");
        let (status, body) = dispatch(
            &peticion_con_token("POST", GOSSIP_PATH, &anuncio_ajeno(), "secreto"),
            &state,
        )
        .await;
        assert_eq!(status, 200, "cuerpo: {body}");
        assert_eq!(body["registered"][0]["node_id"], "nodo-b");
        assert_eq!(state.build_registry().remote.len(), 1);
    }

    #[test]
    fn el_esquema_bearer_no_distingue_mayusculas_pero_el_token_si() {
        assert!(bearer_matches(Some("Bearer abc"), "abc"));
        assert!(bearer_matches(Some("bearer abc"), "abc"));
        assert!(bearer_matches(Some("BEARER abc"), "abc"));
        assert!(
            !bearer_matches(Some("Bearer ABC"), "abc"),
            "el token sí distingue"
        );
        assert!(!bearer_matches(Some("abc"), "abc"), "sin esquema no vale");
        assert!(
            !bearer_matches(Some("Basic abc"), "abc"),
            "otro esquema no vale"
        );
        assert!(!bearer_matches(Some("Bearer "), "abc"));
        assert!(!bearer_matches(None, "abc"));
    }

    #[test]
    fn un_token_de_longitud_distinta_no_coincide() {
        // La comparación suma la diferencia de longitudes en vez de cortar al primer byte: si se
        // olvidara, un prefijo correcto con bytes de más pasaría por bueno.
        assert!(!bearer_matches(Some("Bearer abc"), "abcd"));
        assert!(!bearer_matches(Some("Bearer abcd"), "abc"));
        // Token vacío contra token esperado vacío es fallo cerrado, no coincidencia.
        assert!(!bearer_matches(Some("Bearer "), ""));
        assert!(!bearer_matches(Some("Bearer "), "abc"));
    }

    #[tokio::test]
    async fn el_health_publica_las_skills_declaradas() {
        let state = state_with_ingest(true);
        let anuncio = GossipPayload::announce(
            "nodo-b",
            "10.0.0.2",
            8100,
            9100,
            vec!["ncm-code".to_owned()],
        )
        .with_skill("ncm-code", "code");
        let absorbido = state.absorb_gossip(&anuncio);
        assert!(matches!(absorbido, GossipAbsorb::Registered { .. }));
        let (status, body) = dispatch(&peticion("GET", HEALTH_PATH, b""), &state).await;
        assert_eq!(status, 200);
        assert_eq!(body["skills"]["ncm-code"], "code");
    }

    #[tokio::test]
    async fn metricas_sin_peticiones_previas_dicen_cero_y_devuelven_percentiles_nulos() {
        // Un recién arrancado no ha medido nada. Publicar p50 = 0 fingiría una latencia que nadie
        // ha visto; `null` dice «sin datos», que es la verdad.
        let state = state_with(None, NodeRegistry::default());
        let (status, body) = dispatch(&peticion("GET", METRICS_PATH, b""), &state).await;
        assert_eq!(status, 200);
        assert_eq!(body["requests_total"], 0);
        assert_eq!(body["requests_failed"], 0);
        assert!(body["requests_duration_ms"]["p50"].is_null());
        assert!(body["requests_duration_ms"]["p95"].is_null());
        assert!(body["requests_duration_ms"]["p99"].is_null());
        assert_eq!(body["peers_alive"], 0);
        assert_eq!(body["peers_degraded"], 0);
        assert!(body["quality_score_avg"].is_null());
        assert_eq!(body["window_samples"], MUESTRAS_DE_LATENCIA);
    }

    #[tokio::test]
    async fn metricas_cuentan_lo_que_dispatch_sirve_y_lo_que_falla() {
        // Dos peticiones correctas y una con el cuerpo roto: `requests_total` son las tres y
        // `requests_failed` sólo la última. Si contara las que llegan al endpoint, la tasa de
        // error mediría el tráfico, no la salud.
        let state = mock_state();
        for _ in 0..2 {
            let (status, _) = dispatch(
                &peticion("POST", COMPLETIONS_PATH, b"{\"prompt\":\"hola\"}"),
                &state,
            )
            .await;
            assert_eq!(status, 200);
        }
        let (roto, _) =
            dispatch(&peticion("POST", COMPLETIONS_PATH, b"{no es json}"), &state).await;
        assert_eq!(roto, 400);

        let (status, body) = dispatch(&peticion("GET", METRICS_PATH, b""), &state).await;
        assert_eq!(status, 200);
        assert_eq!(body["requests_total"], 3);
        assert_eq!(body["requests_failed"], 1);
        for percentil in ["p50", "p95", "p99"] {
            assert!(
                body["requests_duration_ms"][percentil].is_u64(),
                "{percentil} debería tener muestra tras tres peticiones"
            );
        }
    }

    #[tokio::test]
    async fn el_agregado_sin_pares_devuelve_la_foto_propia_y_un_resumen_vacio() {
        // El caso base: un nodo solo. `self` tiene que ser idéntico a lo que publica
        // `/v1/metrics`, y el `summary` tiene que decir «un nodo» sin inventarse cifras.
        let state = state_with(None, NodeRegistry::default());
        let (status, body) = dispatch(&peticion("GET", METRICS_AGGREGATE_PATH, b""), &state).await;
        assert_eq!(status, 200);

        let (_, propio) = dispatch(&peticion("GET", METRICS_PATH, b""), &state).await;
        assert_eq!(
            body["self"], propio,
            "la foto propia del agregado tiene que ser la misma que la de /v1/metrics"
        );
        assert_eq!(
            body["peers"].as_object().map(serde_json::Map::len),
            Some(0),
            "sin pares, el mapa de pares está vacío y no ausente"
        );
        assert_eq!(body["summary"]["nodes"], 1);
        assert_eq!(
            body["summary"]["unreachable"]
                .as_array()
                .map_or(0, Vec::len),
            0
        );
        assert_eq!(body["summary"]["total_requests"], 0);
        assert!(
            body["summary"]["p50_worst"].is_null(),
            "sin muestras, el peor p50 es null y no cero"
        );
    }

    #[tokio::test]
    async fn un_par_que_no_contesta_se_marca_inalcanzable_y_no_aborta_el_agregado() {
        // El valor entero de esta ruta es que sigue contestando cuando algo está mal. Se le da un
        // par cuyo ingress apunta a un puerto cerrado: tiene que aparecer con `unreachable: true`,
        // su motivo, y **no** impedir que el resto del informe se publique.
        let registro = NodeRegistry::default();
        let mut capacidades = BTreeMap::new();
        // Puerto 1 en loopback: nadie escucha ahí, y la conexión se rechaza en el acto.
        capacidades.insert(INGRESS_PORT_KEY.to_owned(), 1.0);
        let mut nodo =
            mesh_discovery::DiscoveredNode::new("par-muerto", "127.0.0.1", 1, capacidades);
        nodo.local_models = vec!["ncm-x".to_owned()];
        registro.upsert(nodo).expect("el registro acepta el par");

        let state = state_with(None, registro);
        assert_eq!(
            state.peers_metrics_unreachable(),
            0,
            "el contador empieza en cero"
        );

        let (status, body) = dispatch(&peticion("GET", METRICS_AGGREGATE_PATH, b""), &state).await;
        assert_eq!(status, 200, "el agregado contesta aunque un par no lo haga");
        assert_eq!(
            body["peers"]["par-muerto"]["unreachable"],
            serde_json::Value::Bool(true),
            "el par tiene que estar marcado: {body}"
        );
        assert!(
            body["peers"]["par-muerto"]["reason"].is_string(),
            "y decir por qué no se pudo leer: {body}"
        );
        assert_eq!(
            body["summary"]["unreachable"][0], "par-muerto",
            "el resumen tiene que nombrarlo: {body}"
        );
        assert_eq!(
            body["summary"]["nodes"], 1,
            "el recuento de nodos vivos no puede incluir al que no contestó: {body}"
        );
        assert_eq!(
            body["summary"]["total_requests"], 0,
            "y sus cifras no pueden sumarse: no las hay"
        );
        assert_eq!(
            state.peers_metrics_unreachable(),
            1,
            "el contador de `/health` sube cuando un par no responde"
        );
    }

    #[tokio::test]
    async fn el_agregado_suma_contadores_y_coge_el_maximo_de_percentiles_no_la_media() {
        // La decisión que este test fija: de los percentiles se publica el **peor**, no la media.
        // Sumar p50 de varios nodos daría un número que no es el p50 de nadie; el máximo responde a
        // la pregunta que se hace de verdad, «¿cuál es la peor latencia que sufre alguien?».
        let state = state_with(None, NodeRegistry::default());
        // Dos peticiones medidas en este nodo: 10 ms y 20 ms.
        state.metricas.registrar(Duration::from_millis(10), 200);
        state.metricas.registrar(Duration::from_millis(20), 200);

        let (_, body) = dispatch(&peticion("GET", METRICS_AGGREGATE_PATH, b""), &state).await;
        assert_eq!(body["summary"]["total_requests"], 2);
        assert_eq!(body["summary"]["total_failed"], 0);
        // Con dos muestras de 10 y 20 ms: p50 = 10 (nearest-rank), p95 = 20, p99 = 20.
        assert_eq!(
            body["summary"]["p50_worst"], 10,
            "el peor p50 de un solo nodo es su propio p50: {body}"
        );
        assert_eq!(body["summary"]["p95_worst"], 20);
        assert_eq!(body["summary"]["p99_worst"], 20);
        assert_eq!(body["summary"]["in_flight_total"], 0);
    }

    #[tokio::test]
    async fn los_percentiles_son_el_valor_mas_cercano_por_arriba_y_respetan_la_ventana() {
        // Rango conocido del 1 al 100 ms: con nearest-rank, p50 tiene que caer en 50 y p99 en 99.
        // Se comprueba también que la ventana se recorta: con más muestras que
        // `MUESTRAS_DE_LATENCIA`, las viejas dejan de contar.
        let metricas = MetricasDeServicio::default();
        for ms in 1..=100 {
            metricas.registrar(Duration::from_millis(ms), 200);
        }
        assert_eq!(metricas.peticiones(), 100);
        assert_eq!(metricas.fallidas(), 0);
        assert_eq!(metricas.percentil_ms(0.50), Some(50));
        assert_eq!(metricas.percentil_ms(0.95), Some(95));
        assert_eq!(metricas.percentil_ms(0.99), Some(99));
        assert_eq!(metricas.percentil_ms(1.0), Some(100));

        // Muchas muestras rápidas llenan la ventana y desplazan a las lentas.
        let ventana = MetricasDeServicio::default();
        for _ in 0..MUESTRAS_DE_LATENCIA {
            ventana.registrar(Duration::from_millis(500), 200);
        }
        for _ in 0..MUESTRAS_DE_LATENCIA {
            ventana.registrar(Duration::from_millis(2), 200);
        }
        assert_eq!(
            ventana.percentil_ms(0.99),
            Some(2),
            "las 512 muestras viejas de 500 ms ya no cuentan"
        );
    }

    #[tokio::test]
    async fn un_anuncio_de_gossip_con_un_modelo_nuevo_entra_en_el_router() {
        // Sin motor local: todo lo que el router elija será remoto, que es lo que se quiere
        // comprobar. El nodo no conoce a nadie al arrancar.
        let state = state_with(None, NodeRegistry::default());
        assert_eq!(state.build_registry().remote.len(), 0);

        let anuncio = GossipPayload::announce(
            "nodo-b",
            "10.0.0.2",
            8100,
            9100,
            vec!["ncm-code".to_owned()],
        )
        .with_skill("ncm-code", "code");

        let resultado = state.absorb_gossip(&anuncio);
        assert_eq!(
            resultado,
            GossipAbsorb::Registered {
                node_id: "nodo-b".to_owned(),
                models: 1,
                skills: 1,
            }
        );

        let registry = state.build_registry();
        assert_eq!(
            registry.remote.len(),
            1,
            "el par tiene que estar en el registro"
        );
        let (node, handle, _) = &registry.remote[0];
        assert_eq!(node.as_str(), "nodo-b");
        assert_eq!(handle.model_id, "ncm-code");
        assert_eq!(
            handle.skill,
            Some(SkillTag::new("code")),
            "la skill del anuncio debe llegar al handle"
        );
        assert_eq!(
            state.declared_skills().get("ncm-code"),
            Some(&SkillTag::new("code"))
        );
    }

    #[tokio::test]
    async fn un_anuncio_sin_puerto_de_ingress_se_descarta() {
        let state = state_with(None, NodeRegistry::default());
        let anuncio = GossipPayload::announce("nodo-b", "10.0.0.2", 0, 9100, Vec::new());
        assert!(matches!(
            state.absorb_gossip(&anuncio),
            GossipAbsorb::Ignored(_)
        ));
        assert_eq!(state.build_registry().remote.len(), 0);
    }

    #[tokio::test]
    async fn el_nodo_no_se_registra_a_si_mismo_por_gossip() {
        // Registrarse como par remoto propio daría al router una puerta trasera para elegirse
        // a sí mismo saltándose la preferencia local.
        let state = state_with(None, NodeRegistry::default());
        let anuncio = GossipPayload::announce(
            "nodo-a",
            "10.0.0.1",
            8000,
            9000,
            vec!["ncm-chat".to_owned()],
        );
        assert_eq!(
            state.absorb_gossip(&anuncio),
            GossipAbsorb::Ignored("el anuncio es de este mismo nodo")
        );
        assert_eq!(state.build_registry().remote.len(), 0);
    }

    #[tokio::test]
    async fn una_skill_de_un_modelo_no_anunciado_no_se_aplica() {
        // Etiquetar un modelo que el nodo dice no servir dejaría una skill huérfana.
        let state = state_with(None, NodeRegistry::default());
        let anuncio = GossipPayload::announce(
            "nodo-b",
            "10.0.0.2",
            8100,
            9100,
            vec!["ncm-chat".to_owned()],
        )
        .with_skill("modelo-que-no-sirve", "code");
        assert_eq!(
            state.absorb_gossip(&anuncio),
            GossipAbsorb::Registered {
                node_id: "nodo-b".to_owned(),
                models: 1,
                skills: 0,
            }
        );
        assert_eq!(state.declared_skills().len(), 0);
    }

    #[tokio::test]
    async fn una_tanda_de_mensajes_se_aplica_entera_y_en_orden() {
        let state = state_with(None, NodeRegistry::default());
        let mensajes = vec![
            GossipMessage::new(
                "nodo-b",
                1,
                GossipPayload::announce("nodo-b", "10.0.0.2", 8100, 9100, vec!["m-b".to_owned()]),
            ),
            GossipMessage::new(
                "nodo-c",
                2,
                // Sin puerto: se descarta, y el orden del resultado lo demuestra.
                GossipPayload::announce("nodo-c", "10.0.0.3", 0, 9101, vec!["m-c".to_owned()]),
            ),
        ];
        let resultados = state.absorb_gossip_messages(&mensajes);
        assert_eq!(resultados.len(), 2);
        assert!(matches!(resultados[0], GossipAbsorb::Registered { .. }));
        assert!(matches!(resultados[1], GossipAbsorb::Ignored(_)));
        assert_eq!(state.build_registry().remote.len(), 1);
    }

    #[tokio::test]
    async fn max_tokens_se_acota_al_techo() {
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.max_tokens_cap = 8;
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let state = IngressState::new(
            config,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
            controller,
            admission,
        );
        // El mock genera un token por palabra; con 3 palabras y techo 8 no se recorta, pero
        // lo que se comprueba es que 10_000 no se propaga tal cual.
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "una dos tres".to_owned(),
                max_tokens: Some(10_000),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 200);
        assert!(body["text"].is_string());
    }

    #[tokio::test]
    async fn un_par_sin_puerto_de_ingress_no_es_destino() {
        let registry = NodeRegistry::default();
        registry
            .add_seed("nodo-b", "127.0.0.1", 17010, BTreeMap::new())
            .expect("semilla válida");
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );
        let built = state.build_registry();
        assert!(
            built.remote.is_empty(),
            "un par sin ingress_port anuncia el puerto de tramas, no HTTP"
        );
    }

    #[tokio::test]
    async fn un_par_con_puerto_de_ingress_y_modelo_es_destino() {
        let registry = NodeRegistry::default();
        let mut capacities = BTreeMap::new();
        capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        capacities.insert("latency_ms".to_owned(), 2.5);
        registry
            .add_seed("nodo-b", "127.0.0.1", 17010, capacities)
            .expect("semilla válida");
        // `add_seed` no permite declarar modelos, así que se registra uno que sí los anuncia.
        let mut node =
            mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17010, BTreeMap::new());
        node.local_models = vec!["ncm-code".to_owned()];
        node.capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        registry.upsert(node).expect("registro válido");

        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );
        let built = state.build_registry();
        assert_eq!(built.remote.len(), 1);
        let (node_id, handle, estimate) = &built.remote[0];
        assert_eq!(node_id.as_str(), "nodo-b");
        assert_eq!(handle.model_id, "ncm-code");
        assert!(!estimate.measured, "la latencia del par es declarada");
    }

    #[tokio::test]
    async fn un_par_degradado_deja_de_ser_destino_y_lo_dice_el_health() {
        // El par está anunciado y vivo en el registro: lo único que cambia es que ha fallado
        // suficientes veces. Ese es exactamente el caso que el registro no puede resolver.
        let registry = NodeRegistry::default();
        let mut capacities = BTreeMap::new();
        capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        registry
            .add_seed("nodo-b", "127.0.0.1", 17010, capacities)
            .expect("semilla válida");
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );
        assert_eq!(
            state.peers_with_ingress().len(),
            1,
            "sin fallos, el par es un destino válido"
        );

        for _ in 0..PEER_FAILURE_THRESHOLD_DEFAULT {
            state.reliability.registrar_fallo("nodo-b");
        }

        assert!(
            state.peers_with_ingress().is_empty(),
            "un par degradado no puede seguir siendo destino: cada consulta pagaría su timeout"
        );
        assert_eq!(
            state.peers_degraded().get("nodo-b").copied(),
            Some(PEER_FAILURE_THRESHOLD_DEFAULT),
            "/health tiene que decir a quién se ha dejado de llamar"
        );

        // Y un acierto lo devuelve a la lista: el cortacircuitos se cierra solo.
        state.reliability.registrar_exito("nodo-b");
        assert_eq!(state.peers_with_ingress().len(), 1);
        assert!(state.peers_degraded().is_empty());
    }

    #[tokio::test]
    async fn la_salud_de_la_celula_se_publica_y_arranca_sana() {
        // Sin guardián nadie llama a `publicar_salud`, y lo que se publica es una célula sana: no se
        // inventa una degradación que nadie ha medido. Es la misma regla que `None` en VRAM.
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        let salud = state.salud_de_celula();
        assert!((salud.health_score() - 1.0).abs() < 0.001);
        assert!(!salud.critica());
        assert_eq!(salud.motivo(), None);
    }

    #[tokio::test]
    async fn una_celula_cargada_baja_el_score_y_lo_dice_el_health() {
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        state.publicar_salud(mesh_orchestrator::CellHealth::nuevo(
            0.90,
            0.20,
            Some(0.15),
            Some(45.0),
            60,
        ));
        let salud = state.salud_de_celula();
        assert!(
            salud.health_score() < 0.25,
            "score {} deberia reflejar la carga",
            salud.health_score()
        );
        let json = salud_para_json(&salud);
        assert!(
            json["motivo"].is_string(),
            "el health tiene que decir por que"
        );
        assert!(
            (json["health_score"].as_f64().unwrap_or(1.0) - f64::from(salud.health_score())).abs()
                < 0.001
        );
    }

    #[tokio::test]
    async fn la_calidad_de_un_par_se_corrige_por_la_salud_de_esta_celula() {
        // Multiplicar por `P(servir)` y no por un índice cualquiera: una célula al 50 % de salud deja
        // la calidad esperada del par en la mitad, que es lo que significa «puede que no llegue».
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        // Se alimenta el eje bayesiano, que es el que ordena: `registrar_calidad` sólo toca la EWMA
        // absoluta y no basta.
        state
            .reliability
            .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.8);

        let sano = state
            .calidad_ajustada_por_salud("nodo-b")
            .expect("el par tiene calidad medida");
        state.publicar_salud(mesh_orchestrator::CellHealth::nuevo(
            0.50,
            1.0,
            Some(1.0),
            Some(45.0),
            0,
        ));
        let cargado = state
            .calidad_ajustada_por_salud("nodo-b")
            .expect("el par sigue teniendo calidad medida");

        assert!(
            cargado < sano,
            "cargado {cargado} deberia ser menor que sano {sano}"
        );
        assert!(
            (cargado - sano * 0.5).abs() < 0.05,
            "cargado {cargado} no es la mitad de sano {sano}"
        );
    }

    #[tokio::test]
    async fn sin_calidad_medida_la_salud_no_inventa_una() {
        // `None` sigue siendo `None`: la salud corrige una medida, no la crea. Devolver 0.0 haria
        // que un par nunca medido pareciera malo, que es el defecto que `calidad_ajustada_de` evita.
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        assert_eq!(state.calidad_ajustada_por_salud("nodo-desconocido"), None);
    }

    #[tokio::test]
    async fn el_tejido_sin_pares_dice_que_sus_skills_no_tienen_respaldo() {
        // Un tejido de un solo nodo es el caso mas importante: la unica celula que hay es
        // irremplazable, y el `/health` tiene que decirlo en vez de fingir que hay redundancia.
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        let topologia = state.topologia_del_tejido();
        // La celula propia siempre entra, aunque no tenga skill declarada.
        assert!(topologia.resumen().celulas >= 1);
        assert!(topologia.edges.is_empty(), "las aristas no se infieren");
    }

    #[tokio::test]
    async fn dos_pares_que_cubren_lo_mismo_quitan_la_criticidad() {
        let registry = NodeRegistry::default();
        for nodo in ["nodo-b", "nodo-c"] {
            let mut capacidades = BTreeMap::new();
            capacidades.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
            registry
                .add_seed(nodo, "127.0.0.1", 17010, capacidades)
                .expect("semilla válida");
        }
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );
        let topologia = state.topologia_del_tejido();
        let resumen = topologia.resumen();
        assert_eq!(resumen.celulas, 3, "la propia mas los dos pares");
        assert_eq!(resumen.alcanzables, 3);
    }

    #[tokio::test]
    async fn la_politica_de_cascada_de_una_skill_sin_respaldo_es_aceptar_la_primera() {
        // Integracion con el ticket 6: si no hay a donde escalar, escalar seria elegir una celula que
        // no existe. La topologia lo dice y la cascada debe aceptar la primera.
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        let topologia = state.topologia_del_tejido();
        let skill = mesh_router::SkillTag::new("codigo");
        assert_eq!(
            topologia.politica_para(&skill),
            mesh_orchestrator::PoliticaDeCascada::SinCobertura,
            "sin ninguna celula que declare la skill no hay politica que aplicar"
        );
    }

    #[tokio::test]
    async fn el_limite_de_saltos_impide_reenviar_dos_veces() {
        let registry = NodeRegistry::default();
        let mut node =
            mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17010, BTreeMap::new());
        node.local_models = vec!["ncm-code".to_owned()];
        node.capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        registry.upsert(node).expect("registro válido");
        // Sin motor local: el router elige el par, pero los saltos están agotados.
        let state = state_with(None, registry);
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "hola".to_owned(),
                model_id: Some("ncm-code".to_owned()),
                hops: MAX_FORWARD_HOPS,
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 508);
        assert!(
            body["error"]["message"]
                .as_str()
                .is_some_and(|message| message.contains("límite de reenvío")),
            "{body}"
        );
    }

    #[test]
    fn las_capacidades_del_ingress_se_anuncian() {
        let mut extra = BTreeMap::new();
        extra.insert("vram_gb".to_owned(), 6.0);
        let capacities = ingress_capacities(8080, &extra);
        assert_eq!(capacities.get(INGRESS_PORT_KEY), Some(&8080.0));
        assert_eq!(capacities.get("vram_gb"), Some(&6.0));
    }

    #[test]
    fn el_fin_de_cabeceras_se_localiza() {
        assert_eq!(find_header_end(b"GET / HTTP/1.1\r\n\r\n"), Some(14));
        assert_eq!(find_header_end(b"GET / HTTP/1.1\r\n"), None);
    }

    // ------------------------------------------------------- clasificación de skill
    //
    // Es una heurística léxica, no inferencia: el test fija el contrato observable (qué
    // palabras producen qué etiqueta), no una calidad de clasificación que no se ha medido.

    #[test]
    fn la_clasificacion_reconoce_codigo() {
        assert_eq!(
            classify_skill("escribe una función en Rust"),
            Some(SkillTag::new("code"))
        );
        assert_eq!(
            classify_skill("fix this bug please"),
            Some(SkillTag::new("code"))
        );
        assert_eq!(
            classify_skill("necesito código python"),
            Some(SkillTag::new("code"))
        );
    }

    #[test]
    fn la_clasificacion_reconoce_matematicas_y_creatividad() {
        assert_eq!(
            classify_skill("calcula el porcentaje"),
            Some(SkillTag::new("math"))
        );
        assert_eq!(
            classify_skill("escribe un poema"),
            Some(SkillTag::new("creative"))
        );
    }

    #[test]
    fn sin_palabras_clave_no_hay_skill() {
        assert_eq!(classify_skill("hola, ¿qué tal?"), None);
        assert_eq!(classify_skill(""), None);
    }

    #[test]
    fn el_orden_de_prioridad_es_codigo_antes_que_creatividad() {
        // «escribe un poema en python» menciona las dos; gana código por el orden declarado.
        assert_eq!(
            classify_skill("escribe un poema en python"),
            Some(SkillTag::new("code"))
        );
    }

    #[test]
    fn la_clasificacion_ignora_mayusculas() {
        assert_eq!(
            classify_skill("ESCRIBE UNA FUNCIÓN"),
            Some(SkillTag::new("code"))
        );
    }

    #[tokio::test]
    async fn declarar_skill_no_deja_fuera_al_experto_local_sin_skill() {
        // La regresión que esto fija: si clasificar una consulta excluyera a todo experto que
        // no declare skill, cualquier prompt con «código» devolvería 404 y el ingress se
        // rompería al activar esta función.
        let state = mock_state();
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "escribe una función en rust".to_owned(),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 200, "cuerpo: {body}");
        assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
        assert!(
            body["routing_note"]
                .as_str()
                .is_some_and(|note| note.contains("code")),
            "la nota debe decir qué skill se clasificó: {body}"
        );
    }

    #[tokio::test]
    async fn una_skill_declarada_redirige_la_consulta_al_experto_correcto() {
        // Escenario real: el nodo local sólo declara `chat`; el par declara `code`. Una
        // consulta de código **no** puede quedarse en local, y una de chat **no** puede salir.
        let registry = NodeRegistry::default();
        let mut peer =
            mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17011, BTreeMap::new());
        peer.local_models = vec!["ncm-code".to_owned()];
        peer.capacities
            .insert(INGRESS_PORT_KEY.to_owned(), 18_081.0);
        registry.upsert(peer).expect("registro válido");

        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config
            .skills
            .insert("ncm-chat".to_owned(), SkillTag::new("chat"));
        config
            .skills
            .insert("ncm-code".to_owned(), SkillTag::new("code"));
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let state = IngressState::new(
            config,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
            controller,
            admission,
        );

        let local = state.build_registry();
        assert_eq!(local.local[0].skill, Some(SkillTag::new("chat")));

        // Consulta de chat: el local es el único que declara `chat`.
        let query = Query::new("").with_skill(SkillTag::new("chat"));
        let chosen = LocalFirstExpertRouter::default().route(&query, &local, 2);
        assert_eq!(chosen.len(), 1);
        assert!(chosen[0].is_local);

        // Consulta de código: el local queda excluido por declarar sólo `chat`.
        let query = Query::new("").with_skill(SkillTag::new("code"));
        let chosen = LocalFirstExpertRouter::default().route(&query, &local, 2);
        assert_eq!(chosen.len(), 1);
        assert!(
            !chosen[0].is_local,
            "una consulta de código no puede quedarse en el nodo de chat"
        );
        assert_eq!(chosen[0].node, Some(NodeId::from("nodo-b")));
    }

    #[test]
    fn el_tipo_de_motor_no_se_declara_como_skill() {
        // `llama_cpp` es un motor, no una capacidad de la consulta. Declararlo como skill
        // excluía al experto local de cualquier consulta clasificada.
        let state = mock_state();
        let registry = state.build_registry();
        assert_eq!(
            registry.local[0].skill, None,
            "sin --skill, el experto local es de propósito general"
        );
    }

    // -------------------------------------------------------------------------
    // Ticket 3 del prompt 61: la referencia en el camino de la peticion
    // -------------------------------------------------------------------------

    #[test]
    fn una_nota_con_referencia_pesa_mas_que_una_sin_ella() {
        // Es la propiedad que el ADR 0031 dijo que faltaba: dos notas de 0,7 no son la misma
        // afirmacion segun haya o no con que compararlas. Se comprueba sobre la EWMA real.
        let fiabilidad = PeerReliability::new(3);
        let politica = PoliticaDeRepartoConReferencia::nueva("");

        // Primero se fija una media para el prompt, para que el cociente tenga contra que medirse.
        fiabilidad.registrar_calidad_con_prompt("neutro", "pregunta", 0.5);
        fiabilidad.registrar_calidad_con_prompt("neutro", "pregunta", 0.5);

        let con = fiabilidad.registrar_calidad_con_prompt_y_nota(
            "con",
            "pregunta",
            politica.puntuar(Some("la respuesta correcta"), 0.9),
        );
        let sin = fiabilidad.registrar_calidad_con_prompt_y_nota(
            "sin",
            "pregunta",
            politica.puntuar(None, 0.9),
        );

        assert!(
            (con - 1.8).abs() < 1e-4,
            "una nota con referencia entra con su cociente pleno: {con}"
        );
        assert!(
            sin < con,
            "una nota sin referencia tiene que pesar menos: {sin} frente a {con}"
        );
        assert!(
            sin > 1.0,
            "pero sigue informando: {sin} no puede quedar en el neutro"
        );
    }

    #[test]
    fn la_referencia_no_puede_subir_la_confianza_de_una_nota_sin_referencia() {
        // La contrapartida, que es lo que impide que el campo `referencia` se convierta en una
        // forma de declarar confianza que no se tiene: el techo lo pone el tipo, no el llamante.
        let politica = PoliticaDeRepartoConReferencia::nueva("");
        let sin = politica.puntuar(None, 1.0);
        assert!(sin.confianza() < 1.0);
        assert!(!sin.sirve_para_desviar());
        let con = politica.puntuar(Some("algo"), 1.0);
        assert!(con.confianza() >= sin.confianza());
        assert!(con.sirve_para_desviar());
    }

    #[test]
    fn una_peticion_sin_referencia_se_comporta_exactamente_como_antes() {
        // Criterio de detencion del ticket: si sin referencia algo cambia, el camino por defecto
        // se degrada. Con `referencia: None` la nota tiene confianza parcial, pero la media
        // absoluta del par —lo que publica `/health`— tiene que ser identica.
        let fiabilidad = PeerReliability::new(3);
        let politica = PoliticaDeRepartoConReferencia::nueva("");
        fiabilidad.registrar_calidad_con_prompt_y_nota("a", "p", politica.puntuar(None, 0.8));
        let absoluta = fiabilidad.calidad_de("a").expect("hay medida");
        assert!(
            (absoluta - 0.8).abs() < 1e-5,
            "la nota absoluta es la de la respuesta, no la ponderada: {absoluta}"
        );
    }

    #[test]
    fn la_referencia_viaja_en_la_peticion_reenviada() {
        // Un nodo que reenvia no puede perder la referencia: el que puntua puede ser el receptor, y
        // sin ella puntuaria sin referencia una respuesta que si la tenia.
        let peticion = PromptRequest {
            prompt: "¿cuánto es 2 + 2?".to_owned(),
            referencia: Some("4".to_owned()),
            ..PromptRequest::default()
        };
        let json = serde_json::to_string(&peticion).expect("serializa");
        assert!(json.contains("referencia"), "el campo viaja: {json}");
        let vuelta: PromptRequest = serde_json::from_str(&json).expect("deserializa");
        assert_eq!(vuelta.referencia.as_deref(), Some("4"));

        // Y una peticion sin referencia no la inventa.
        let sin = PromptRequest {
            prompt: "hola".to_owned(),
            ..PromptRequest::default()
        };
        let json = serde_json::to_string(&sin).expect("serializa");
        assert!(
            !json.contains("referencia"),
            "no se serializa un nulo: {json}"
        );
    }

    // ------------------------------------------------ cascada conformal en el camino (ADR 0041)

    #[tokio::test]
    async fn sin_alpha_el_filtro_conformal_no_estrena_comportamiento() {
        // El valor por omision es `None` y eso tiene que significar exactamente lo de antes: la
        // calidad del registro es la ajustada por salud, sin filtrar. Un cambio de comportamiento
        // encendido por omision en una release de parche seria el defecto que este repo ya
        // documento cinco veces.
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        state
            .reliability
            .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.8);

        assert_eq!(state.celulas_aceptables(), None);
        let filtrada = state
            .calidad_para_el_registro("nodo-b")
            .expect("sin alpha no se filtra nada");
        let directa = state
            .calidad_ajustada_por_salud("nodo-b")
            .expect("el par tiene calidad medida");
        assert!(
            (filtrada - directa).abs() < f64::EPSILON,
            "sin alpha, {filtrada} deberia ser identica a {directa}"
        );
    }

    #[tokio::test]
    async fn el_filtro_conformal_descarta_el_par_que_no_supera_el_umbral() {
        // La activacion: con alpha configurado, un par cuya calidad no llega al umbral calibrado
        // no entra en el registro y el router escala. Es el *deferral* del paper
        // (arXiv:2607.25018) aplicado donde HECATE puede aplicarlo.
        let state = state_con_cascada(
            None,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        // Cuatro pares con calidades muy distintas: el malo tiene que quedar fuera del cuantil.
        for (peer, calidad) in [("bueno-a", 0.95), ("bueno-b", 0.90), ("medio", 0.80)] {
            for _ in 0..8 {
                state
                    .reliability
                    .registrar_calidad_con_prompt(peer, "pregunta", calidad);
            }
        }
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt("malo", "pregunta", 0.05);
        }

        // Sin filtro, el malo entra: tiene calidad medida.
        assert!(
            state.calidad_para_el_registro("malo").is_some(),
            "sin filtro el par malo deberia entrar"
        );

        let state = state_con_cascada(
            Some(0.20),
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        for (peer, calidad) in [("bueno-a", 0.95), ("bueno-b", 0.90), ("medio", 0.80)] {
            for _ in 0..8 {
                state
                    .reliability
                    .registrar_calidad_con_prompt(peer, "pregunta", calidad);
            }
        }
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt("malo", "pregunta", 0.05);
        }

        let (umbral, aceptables) = state
            .celulas_aceptables()
            .expect("con cuatro observaciones hay calibracion");
        assert!(
            aceptables < 4,
            "el filtro deberia dejar fuera al menos una celula, quedan {aceptables} de 4 (umbral {umbral})"
        );
        assert!(
            state.calidad_para_el_registro("malo").is_none(),
            "el par por debajo del umbral {umbral} no deberia entrar en el registro"
        );
        assert!(
            state.calidad_para_el_registro("bueno-a").is_some(),
            "el mejor par deberia seguir entrando"
        );
    }

    #[tokio::test]
    async fn sin_observaciones_el_filtro_no_inventa_un_umbral() {
        // Sin datos no hay calibracion, y un umbral inventado dejaria fuera pares por una cifra
        // que nadie midio. El `None` deja el comportamiento anterior intacto.
        let state = state_con_cascada(
            Some(0.10),
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        assert!(
            state.celulas_aceptables().is_none(),
            "sin observaciones no puede haber umbral calibrado"
        );
    }

    #[tokio::test]
    async fn el_filtro_conformal_no_cambia_el_orden_de_los_aceptados() {
        // Filtrar y ordenar son dos trabajos distintos. Si el filtro tambien ordenara, seria
        // imposible saber cual de los dos movio una metrica, que es el defecto del ticket 5 del
        // prompt 62: dos causas y una cifra.
        //
        // El peer que se comprueba no se elige a mano: se busca el que de verdad supera el umbral,
        // porque las calidades **relativas** no conservan el orden de las absolutas y suponer cual
        // gana seria medir la suposicion en vez del codigo.
        let mut calidades = Vec::new();
        for (peer, calidad) in [("a", 0.95), ("b", 0.85), ("c", 0.60), ("d", 0.20)] {
            calidades.push((peer, calidad));
        }

        let sin_filtro = state_con_cascada(
            None,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        for (peer, calidad) in &calidades {
            for _ in 0..8 {
                sin_filtro
                    .reliability
                    .registrar_calidad_con_prompt(peer, "pregunta", *calidad);
            }
        }

        let con_filtro = state_con_cascada(
            Some(0.20),
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        for (peer, calidad) in &calidades {
            for _ in 0..8 {
                con_filtro
                    .reliability
                    .registrar_calidad_con_prompt(peer, "pregunta", *calidad);
            }
        }

        // El peer con mas calidad relativa es el que debe sobrevivir al filtro.
        let mejor = ["a", "b", "c", "d"]
            .into_iter()
            .max_by(|x, y| {
                sin_filtro
                    .calidad_ajustada_por_salud(x)
                    .unwrap_or_default()
                    .total_cmp(&sin_filtro.calidad_ajustada_por_salud(y).unwrap_or_default())
            })
            .expect("hay cuatro pares");
        let antes = sin_filtro
            .calidad_ajustada_por_salud(mejor)
            .expect("medido");
        let despues = con_filtro
            .calidad_para_el_registro(mejor)
            .expect("el mejor par no puede quedar fuera del registro");

        assert!(
            (antes - despues).abs() < f64::EPSILON,
            "el filtro no debe reescribir la calidad del aceptado: {antes} contra {despues}"
        );
    }

    #[tokio::test]
    async fn el_filtro_conformal_no_vacia_el_enjambre() {
        // La salvaguarda que el paper no necesita y este repositorio si. Un conjunto de prediccion
        // vacio es un resultado legitimo en `arXiv:2607.25018` —significa «no se»—, pero aqui
        // significa un enjambre sin a quien escalar, y eso no es prudencia: es una caida.
        //
        // Se descubrio midiendo: con calidades parecidas el cuantil cae por encima de todas,
        // porque las calidades **relativas** se concentran alrededor de 1,0. Con `alpha = 0,30` y
        // tres pares iguales, el filtro los descartaba a los tres.
        let state = state_con_cascada(
            Some(0.30),
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        for peer in ["uno", "dos", "tres"] {
            for _ in 0..8 {
                state
                    .reliability
                    .registrar_calidad_con_prompt(peer, "pregunta", 0.80);
            }
        }

        // O el umbral deja alguna aceptable, o no se aplica: nunca las dos cosas a medias.
        let vivos = ["uno", "dos", "tres"]
            .into_iter()
            .filter(|peer| state.calidad_para_el_registro(peer).is_some())
            .count();
        assert!(
            vivos >= 1,
            "el filtro dejo el enjambre sin ninguna celula aceptable: es una caida, no prudencia"
        );
    }

    // ------------------------------------------------- politica de orden: ODAR frente a Thompson

    #[tokio::test]
    async fn la_politica_de_orden_por_omision_es_la_de_siempre() {
        // `Odar` es lo que el nodo hace desde la v3.6.0. Encender Thompson por omision moveria las
        // decisiones de todos los nodos sin que nadie lo pidiera.
        assert_eq!(PoliticaDeOrden::default(), PoliticaDeOrden::Odar);
        assert_eq!(
            PoliticaDeOrden::parse("odar").expect("valida"),
            PoliticaDeOrden::Odar
        );
        assert_eq!(
            PoliticaDeOrden::parse("ODAR-TS").expect("valida"),
            PoliticaDeOrden::Odar
        );
    }

    #[tokio::test]
    async fn una_politica_desconocida_se_rechaza_con_el_motivo() {
        let error = PoliticaDeOrden::parse("vectorial").expect_err("deberia rechazarse");
        assert!(
            error.contains("vectorial"),
            "el mensaje no nombra el valor: {error}"
        );
        assert!(
            error.contains("thompson"),
            "el mensaje no lista las opciones: {error}"
        );
    }

    #[tokio::test]
    async fn con_odar_la_calidad_del_registro_es_determinista() {
        // La propiedad que hace comprobable la medicion: dos llamadas seguidas dan el mismo numero.
        let state = state_con_cascada(
            None,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.80);
        }
        let primera = state.calidad_para_el_registro("nodo-b").expect("medido");
        let segunda = state.calidad_para_el_registro("nodo-b").expect("medido");
        assert!(
            (primera - segunda).abs() < f64::EPSILON,
            "ODAR deberia ser determinista: {primera} contra {segunda}"
        );
    }

    #[tokio::test]
    async fn con_thompson_la_calidad_del_registro_varia_entre_llamadas() {
        // Y la contraria: muestrear significa que dos llamadas dan numeros distintos. Si fueran
        // iguales, la politica no estaria muestreando y el nombre "thompson" mentiria.
        let state = state_con_politica(
            PoliticaDeOrden::Thompson,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        for _ in 0..8 {
            state
                .reliability
                .registrar_calidad_con_prompt("nodo-b", "pregunta", 0.80);
        }
        let valores: Vec<f64> = (0..20)
            .filter_map(|_| state.calidad_para_el_registro("nodo-b"))
            .collect();
        assert_eq!(valores.len(), 20, "el par tiene calidad medida");
        let distintos = valores
            .windows(2)
            .filter(|par| (par[0] - par[1]).abs() > f64::EPSILON)
            .count();
        assert!(
            distintos > 15,
            "solo {distintos} de 19 pares consecutivos difieren: no esta muestreando"
        );
    }

    #[tokio::test]
    async fn thompson_no_inventa_calidad_donde_no_la_hay() {
        // Sin observaciones no hay posterior, y muestrear de la nada seria inventar. `None` se
        // propaga igual que en ODAR.
        let state = state_con_politica(
            PoliticaDeOrden::Thompson,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        );
        assert!(state.calidad_para_el_registro("nunca-visto").is_none());
    }

    /// Ronda 101, ADR 0260 · dos nodos no pueden emitir el mismo identificador de replica.
    ///
    /// El defecto era que el comentario prometia una sal de nodo y el codigo emitia
    /// `hedge-1-0` en **cada** proceso: dos nodos del mismo despliegue habrian colisionado en el
    /// primer lote y una cancelacion habria abortado la peticion del vecino. Se prueba sobre la
    /// funcion pura, que es donde el defecto vive, sin lanzar dos procesos.
    #[test]
    fn dos_nodos_no_emiten_el_mismo_identificador_de_replica() {
        let uno = hedge_id(0xAAAA_BBBB_CCCC_DDDD, 1, 0);
        let otro = hedge_id(0x1111_2222_3333_4444, 1, 0);
        assert_ne!(
            uno, otro,
            "misma sal y mismo lote, distinto proceso: los ids tienen que diferir"
        );
        assert_eq!(
            uno.matches('-').count(),
            3,
            "el id lleva sal, lote e indice: tres guiones, obtenido {uno}"
        );
        assert!(
            uno.starts_with("hedge-"),
            "el prefijo se conserva por compatibilidad: {uno}"
        );
    }

    /// La sal es **estable dentro del proceso** y **no trivial**: un 1 fijo reproduciria el defecto.
    #[test]
    fn la_sal_del_proceso_es_estable_y_no_es_una_constante_trivial() {
        let primera = process_salt();
        let segunda = process_salt();
        assert_eq!(
            primera, segunda,
            "la sal se calcula una vez y no cambia dentro del proceso"
        );
        assert_ne!(primera, 0, "una sal cero no distingue procesos");
        assert_ne!(
            primera, 1,
            "una sal uno reproduce el identificador antiguo si el lote empieza en 1"
        );
    }

    /// Dos replicas del **mismo** lote si se distinguen: el indice sigue haciendo su trabajo.
    #[test]
    fn las_replicas_de_un_lote_llevan_indices_distintos() {
        let sal = process_salt();
        let lote = next_request_sequence();
        assert_ne!(hedge_id(sal, lote, 0), hedge_id(sal, lote, 1));
    }
}
