//! What a cell remembers of how its peers behaved: who failed and is set aside for a while,
//! who was asked how often, how good each one's answers were and how sure that estimate is.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed. The router reads these records
//! to decide whom a request is sent to; nothing here sends anything.

use super::{
    BTreeMap, BayesianPeerEstimator, DECAIMIENTO_LENTO, Duration, Instant, LAMBDA_INCERTIDUMBRE,
    PEER_DEMOTION_COOLDOWN, SEMILLA_MUESTREO, refused_the_request, refuses_this_node, said_busy,
    said_of_another, said_refused, wrote_nothing,
};

/// What the reply of a peer to a request said of the peer ([`PeerReliability::note_reply`]).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Noted {
    /// Its service is busy: how many times it has said so, each after the wait of the last.
    Busy(u32),
    /// Its model spent its room and wrote nothing: how many times in a row.
    Nothing(u32),
    /// It failed, or refused this node: how many failures in a row.
    Failed(u32),
    /// It refused the request as one it cannot take: nothing of the peer is counted and
    /// nothing is forgotten.
    Refused,
    /// It answered: the failures in a row it had, now forgotten.
    Answered(u32),
}

/// Lo que se sabe de un par: cuántos fallos lleva seguidos y cuándo fue el último.
#[derive(Debug, Clone, Copy)]
pub(super) struct FallosDelPar {
    pub(super) consecutivos: u32,
    pub(super) ultimo: Instant,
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
pub(super) struct MediaDelPrompt {
    pub(super) suma: f32,
    pub(super) cuenta: u32,
    pub(super) ultimo: Instant,
}

impl MediaDelPrompt {
    pub(super) fn nueva() -> Self {
        Self {
            suma: 0.0,
            cuenta: 0,
            ultimo: Instant::now(),
        }
    }

    /// Media de las notas vistas hasta ahora, o `None` si aún no hay ninguna.
    pub(super) fn media(&self) -> Option<f32> {
        if self.cuenta == 0 {
            None
        } else {
            #[allow(clippy::cast_precision_loss)]
            Some(self.suma / self.cuenta as f32)
        }
    }

    pub(super) fn anotar(&mut self, nota: f32) {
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
    pub(super) umbral: u32,
    pub(super) espera: Duration,
    pub(super) fallos: std::sync::Mutex<BTreeMap<String, FallosDelPar>>,
    /// The answers of nothing each peer gave in a row ([`Self::registrar_vacio`]): a count
    /// of its own, which the failures neither add to nor read.
    pub(super) vacios: std::sync::Mutex<BTreeMap<String, FallosDelPar>>,
    /// The answers "busy" each peer gave in a row ([`Self::registrar_ocupado`]): a count of
    /// its own too, which neither the failures nor the answers of nothing add to or read.
    pub(super) ocupados: std::sync::Mutex<BTreeMap<String, FallosDelPar>>,
    /// Calidad media de las respuestas de cada par, suavizada por EWMA.
    ///
    /// Es lo que convierte el tap en algo que **cambia el enrutado** en vez de quedarse en un
    /// fichero. Sin esta cifra, el tap sería un cuaderno: se escribe y no se lee.
    ///
    /// Es la nota **absoluta**. Se publica en `/health` y **no** decide el enrutado: para ordenar
    /// hace falta [`Self::calidad_relativa_de`].
    pub(super) calidad: std::sync::Mutex<BTreeMap<String, f32>>,
    /// Calidad **relativa al prompt** de cada par, suavizada por EWMA. Es la que ordena.
    pub(super) calidad_relativa: std::sync::Mutex<BTreeMap<String, f32>>,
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
    pub(super) bayes: std::sync::Mutex<BTreeMap<String, BayesianPeerEstimator>>,
    /// Notas acumuladas por prompt, para poder calcular la media contra la que se relativiza.
    ///
    /// Acotado a [`MAX_PROMPTS_RECORDADOS`]: sin tope crecería con cada pregunta distinta que
    /// atienda el nodo, y esto vive en el proceso que sirve.
    pub(super) prompts: std::sync::Mutex<BTreeMap<String, MediaDelPrompt>>,
    /// Generador con semilla para el muestreo de Thompson.
    ///
    /// Con semilla declarada y no `thread_rng` a propósito: el mismo arnés tiene que dar las mismas
    /// muestras en dos ejecuciones, o la medición no es comprobable. Ver
    /// [`Self::calidad_muestreada_de`].
    pub(super) muestreo: std::sync::Mutex<mesh_router::GeneradorLineal>,
    /// When each peer last answered —a probe or a request—. A peer heard from a moment ago is
    /// not probed again before the next request ([`PEER_FRESH_FOR`]).
    pub(super) heard: std::sync::Mutex<BTreeMap<String, Instant>>,
}

/// How many answers of nothing in a row count as one failure in a row, for leaving a peer
/// alone ([`PeerReliability::registrar_vacio`]). More than one: a model that thinks writes
/// nothing now and then while its service is well (one answer in ten, in the runs of report
/// 23.115), and with several questions at once two or three of those fall together.
pub const EMPTY_ANSWERS_FOR_ONE_FAILURE: u32 = 2;

/// How long a peer is left alone after the first time it said it is busy
/// ([`PeerReliability::registrar_ocupado`]); doubled each time it says so again with no
/// answer between, up to the wait of a peer that broke.
pub const FIRST_WAIT_OF_A_BUSY_PEER: Duration = Duration::from_secs(1);

/// How long a peer is taken to be alive without asking it again, once it answered.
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
            vacios: std::sync::Mutex::new(BTreeMap::new()),
            ocupados: std::sync::Mutex::new(BTreeMap::new()),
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

    /// Notes that the peer was reached and its model wrote nothing, and returns how many such
    /// answers it has given in a row.
    ///
    /// It is not a failure: the count of failures is neither added to nor forgotten, and a
    /// peer is not set aside for one or two of these as for a peer that broke. It is not
    /// nothing either: a peer that only ever writes nothing would be asked first for ever,
    /// each question paying its room before another cell is asked. After
    /// [`EMPTY_ANSWERS_FOR_ONE_FAILURE`] times the threshold of failures in a row, with no
    /// answer between, it is left alone for the same wait as a peer that broke, and asked
    /// again after it. An answer forgets the count ([`Self::registrar_exito`]).
    pub fn registrar_vacio(&self, peer: &str) -> u32 {
        let mut vacios = self
            .vacios
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let entrada = vacios.entry(peer.to_owned()).or_insert(FallosDelPar {
            consecutivos: 0,
            ultimo: Instant::now(),
        });
        entrada.consecutivos = entrada.consecutivos.saturating_add(1);
        entrada.ultimo = Instant::now();
        entrada.consecutivos
    }

    /// Whether `peer` is left alone now for the answers of nothing it gave in a row
    /// ([`Self::registrar_vacio`]). Never with the mechanism off.
    #[must_use]
    pub fn left_alone_for_writing_nothing(&self, peer: &str) -> bool {
        self.umbral != 0
            && self
                .vacios
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .get(peer)
                .is_some_and(|entrada| self.apartado_por_vacios(entrada))
    }

    /// Whether an entry of the answers of nothing has reached what a peer is left alone for.
    fn apartado_por_vacios(&self, entrada: &FallosDelPar) -> bool {
        entrada.consecutivos >= self.umbral.saturating_mul(EMPTY_ANSWERS_FOR_ONE_FAILURE)
            && entrada.ultimo.elapsed() < self.espera
    }

    /// Notes what the reply of `peer` to a request sent at `sent` says of the peer, and
    /// returns it: the one place where a reply is read for that, whichever path asked.
    ///
    /// A service that is busy and a model that wrote nothing are told by the kind their node
    /// gives them (`said_busy`, `wrote_nothing`) and each has its own count; a kind that a
    /// node passes on from another (`said_of_another`) is not of this peer, and is the
    /// failure it always was. Any other `5xx` is the peer saying it cannot, and is a failure
    /// in a row; so is a refusal of this node (`refuses_this_node`: its token, or a model
    /// the peer does not serve), which the next request will get too. A refusal of the
    /// request (`refused_the_request`, or the kind a node gives the refusal of its own
    /// engine, `said_refused`) says nothing of the peer: nothing is counted and nothing
    /// forgotten. Anything else is an answer.
    pub fn note_reply(&self, peer: &str, status: u16, body: &str, sent: Instant) -> Noted {
        let reply = serde_json::from_str::<serde_json::Value>(body).ok();
        // A refusal of the request is about the request, whoever is named as having said it.
        if reply
            .as_ref()
            .is_some_and(|reply| said_refused(status, reply))
        {
            return Noted::Refused;
        }
        let own = reply.filter(|reply| !said_of_another(reply, peer));
        if own.as_ref().is_some_and(|reply| said_busy(status, reply)) {
            Noted::Busy(self.registrar_ocupado(peer, sent))
        } else if own
            .as_ref()
            .is_some_and(|reply| wrote_nothing(status, reply))
        {
            Noted::Nothing(self.registrar_vacio(peer))
        } else if status >= 500 || refuses_this_node(status) {
            Noted::Failed(self.registrar_fallo(peer))
        } else if refused_the_request(status) {
            Noted::Refused
        } else {
            // Read before it is forgotten: whether the peer came back or never left.
            let before = self.fallos_de(peer);
            self.registrar_exito(peer);
            Noted::Answered(before)
        }
    }

    /// Notes that the peer, asked at `sent`, was reached and said its service is busy (asked
    /// too fast, or overloaded) after the tries of its own client, and returns how many
    /// times it has said so, each to a request sent after the wait of the one before.
    ///
    /// It is not a failure: a service that says "later" is there, and the count of failures
    /// is neither added to nor forgotten. The peer is left alone for a short time, so that
    /// the questions of that time go to another cell at once instead of each waiting for the
    /// same "later": [`FIRST_WAIT_OF_A_BUSY_PEER`] the first time, doubled each time it says
    /// so again with no answer between, and never longer than the wait of a peer that broke.
    /// After that time it is asked again; an answer forgets the count
    /// ([`Self::registrar_exito`]).
    ///
    /// A "busy" to a request that was sent before the end of that wait says nothing new,
    /// whenever it arrives: it is of the requests that were on their way when the peer
    /// first said so, the same word heard again. It neither adds to the count nor begins
    /// the wait anew, or four requests sent at once would make four times of one and the
    /// first wait would be eight seconds.
    pub fn registrar_ocupado(&self, peer: &str, sent: Instant) -> u32 {
        let mut ocupados = self
            .ocupados
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let entrada = ocupados.entry(peer.to_owned()).or_insert(FallosDelPar {
            consecutivos: 0,
            ultimo: Instant::now(),
        });
        let asked_again_from = entrada
            .ultimo
            .checked_add(Self::wait_of_a_busy_peer(entrada.consecutivos, self.espera));
        if entrada.consecutivos > 0 && asked_again_from.is_none_or(|from| sent < from) {
            return entrada.consecutivos;
        }
        entrada.consecutivos = entrada.consecutivos.saturating_add(1);
        entrada.ultimo = Instant::now();
        entrada.consecutivos
    }

    /// How long a peer that said it is busy `times` in a row is left alone: the first wait
    /// doubled each time after the first, and at most `longest`.
    #[must_use]
    pub fn wait_of_a_busy_peer(times: u32, longest: Duration) -> Duration {
        FIRST_WAIT_OF_A_BUSY_PEER
            .saturating_mul(2_u32.saturating_pow(times.saturating_sub(1)))
            .min(longest)
    }

    /// Whether `peer` is left alone now because it said it is busy
    /// ([`Self::registrar_ocupado`]). Never with the mechanism off.
    #[must_use]
    pub fn left_alone_for_being_busy(&self, peer: &str) -> bool {
        self.umbral != 0
            && self
                .ocupados
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .get(peer)
                .is_some_and(|entrada| self.apartado_por_ocupado(entrada))
    }

    /// Whether an entry of the answers "busy" is still within the time its peer is left
    /// alone for.
    fn apartado_por_ocupado(&self, entrada: &FallosDelPar) -> bool {
        entrada.consecutivos > 0
            && entrada.ultimo.elapsed()
                < Self::wait_of_a_busy_peer(entrada.consecutivos, self.espera)
    }

    /// Whether `peer` is left alone now without having failed: for the answers of nothing
    /// it gave in a row or because it said it is busy. It is not down; asked first, it would
    /// cost each question what it cost the last.
    #[must_use]
    pub fn left_alone(&self, peer: &str) -> bool {
        self.left_alone_for_writing_nothing(peer) || self.left_alone_for_being_busy(peer)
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
        self.vacios
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(peer);
        self.ocupados
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .remove(peer);
        self.heard
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .insert(peer.to_owned(), Instant::now());
    }

    /// Notes that the peer answered a probe of whether it is there.
    ///
    /// It is heard from, and nothing it did is forgotten: not its failures in a row, nor the
    /// answers of nothing or the answers "busy" it gave. That a peer is there says nothing of
    /// whether it answers what it is asked; only an answer to a request does
    /// ([`Self::registrar_exito`]), and a peer set aside is tried again when its time is over,
    /// as on the path of the tissue, which has no probe.
    ///
    /// A probe used to forget the failures in a row. On the path of one model asked by name
    /// the node probes a peer it has not heard from for a moment before each request, so a
    /// peer whose process was up and failed every question never reached three, was never set
    /// aside there, and another node that served the same model was never asked before it.
    pub fn registrar_sondeo(&self, peer: &str) {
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

    pub(super) fn registrar_calidad_con_prompt_y_confianza(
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
        let por_fallos = self.lock().get(peer).is_some_and(|entrada| {
            entrada.consecutivos >= self.umbral && entrada.ultimo.elapsed() < self.espera
        });
        por_fallos || self.left_alone(peer)
    }

    /// Los pares apartados **ahora**, con sus fallos. Para `/health`.
    #[must_use]
    pub fn degradados(&self) -> BTreeMap<String, u32> {
        if self.umbral == 0 {
            return BTreeMap::new();
        }
        let mut apartados: BTreeMap<String, u32> = self
            .lock()
            .iter()
            .filter(|(_, entrada)| {
                entrada.consecutivos >= self.umbral && entrada.ultimo.elapsed() < self.espera
            })
            .map(|(peer, entrada)| (peer.clone(), entrada.consecutivos))
            .collect();
        // And those left alone for writing nothing, with how many times in a row; a peer
        // set aside for its failures is listed with those.
        for (peer, entrada) in self
            .vacios
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
        {
            if self.apartado_por_vacios(entrada) {
                apartados
                    .entry(peer.clone())
                    .or_insert(entrada.consecutivos);
            }
        }
        // And those left alone because they said they are busy, with how many times in a row.
        for (peer, entrada) in self
            .ocupados
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
        {
            if self.apartado_por_ocupado(entrada) {
                apartados
                    .entry(peer.clone())
                    .or_insert(entrada.consecutivos);
            }
        }
        apartados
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
    pub(super) fn lock(&self) -> std::sync::MutexGuard<'_, BTreeMap<String, FallosDelPar>> {
        self.fallos
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }
}
