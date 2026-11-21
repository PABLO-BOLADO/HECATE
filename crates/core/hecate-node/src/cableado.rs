//! El bus del tejido **dentro del camino de la petición** · R83 · [ADR 0112].
//!
//! # El fallo que este módulo existe para no repetir
//!
//! La ronda 80 entregó [`mesh_worker_net::cellbus`] con veinte tests unitarios, tres de integración,
//! cinco capas y 5/5 dentro de su objetivo de latencia. Y el eje de capacidad salió **0 solo-tejido /
//! 22 solo-router** (`p = 4,77e-07`), porque `ingress.rs` **no lo importaba**: la coordinación estaba
//! al lado del camino, no dentro. Un router que paga cinco capas de sobrecoste y no usa ninguna.
//!
//! Este módulo es la pieza que faltaba. No reimplementa las capas —viven en `mesh_worker_net`— las
//! **ejecuta** en el punto del camino HTTP que le corresponde a cada una, y **las cuenta**.
//!
//! # Por qué cuenta
//!
//! [R83](crate) prohíbe declarar una capa entregada porque el símbolo existe. El contador es la
//! prueba mínima: si `state_sync` está en cero después de una petición, la capa no se ejecutó, y eso
//! se ve en `/health` sin leer el código.
//!
//! # Qué **no** hace
//!
//! No decide el reparto ni elige la célula. Eso sigue en `ingress`. El bus **publica**, **vota** y
//! **pide revisión**; quien reparte es el router. Mezclar las dos cosas convertiría el bus en un
//! segundo orquestador, y R7 lo prohíbe.
//!
//! [ADR 0112]: ../../../docs/adr/0112-cell-bus-in-ingress.md

use std::sync::Mutex;
use std::sync::atomic::{AtomicU64, Ordering};

use mesh_worker_net::cellbus::{
    ContextoCompartido, EstadoCelula, Hipotesis, PeticionRevision, Pizarra, ResultadoConsenso,
    Voto, consensuar, huella_de,
};

/// The percentile of its signal's distribution below which an answer is sent to review.
///
/// # Why a percentile and not a number (R200)
///
/// Until prompt 102-bis the threshold was the absolute `0.7`, "the bar of a resolved answer".
/// Measured on the 840 answers of the bank, `0.7` is the **92nd percentile** of the node's own
/// score: reading the real score, the layer would still have sent nine answers of every ten to
/// review. A threshold is a cut of a distribution, and it has to say which one.
///
/// The two constants below are this percentile of the two signals the review can read, taken by
/// `scripts/bis102-revision.py` and published in `examples/bis102-revision.json`. The test
/// `umbral` fails if the constants and the artifact disagree.
///
/// **Provisional.** The median reviews the worse half of the bank. The prompt asks for the value
/// round 102 measures on its curve; when it exists, it replaces this number and the script is
/// run again.
pub const PERCENTIL_DE_REVISION: u8 = 50;

/// Review threshold for the node's own score (`quality_score`): its
/// [`PERCENTIL_DE_REVISION`]th percentile on the bank. Dimensionless, in `[0, 1]`.
pub const UMBRAL_REVISION_NOTA: f64 = 0.389_823;

/// Review threshold for the engine's confidence (`confianza`, `exp(mean token logprob)`): its
/// [`PERCENTIL_DE_REVISION`]th percentile on the bank. Dimensionless, in `(0, 1]`.
pub const UMBRAL_REVISION_CONFIANZA: f64 = 0.718_241;

/// Two reviewer candidates whose historical quality differs by no more than this are **tied**.
///
/// The quality of a peer is a mean of judge scores in `[0, 1]`. One hundredth is below what the
/// judge resolves between two answers, so a difference that small is not a reason to send every
/// review to the same cell.
pub const EMPATE_DE_REVISOR: f32 = 0.01;

/// The place, among `empatadas` tied candidates, that the request `identidad` rotates to.
///
/// # Why a hash and not a counter or a history
///
/// With three cells of equal skill and quality the choice fell on the first by name, always: 36 of
/// 36 reviews went to one cell. The tie is broken by the **request**, not by what the node
/// remembers: the first eight bytes of the SHA-256 of the request's identity, as a big-endian
/// integer, modulo the number of tied candidates. The same request always rotates to the same
/// place —it is reproducible, not random— and nothing is learnt from past answers, so this is not
/// a router: it only decides among candidates the declared order already left equal.
///
/// Returns `None` when there is nobody to choose from.
#[must_use]
pub fn rotacion_de_revisor(identidad: &str, empatadas: usize) -> Option<usize> {
    use sha2::{Digest, Sha256};
    if empatadas == 0 {
        return None;
    }
    let huella = Sha256::digest(identidad.as_bytes());
    let mut cabeza = [0_u8; 8];
    cabeza.copy_from_slice(&huella[..8]);
    let cuantas = u64::try_from(empatadas).ok()?;
    usize::try_from(u64::from_be_bytes(cabeza) % cuantas).ok()
}

/// Las cinco capas, contadas.
///
/// Se publica en `/health` bajo `tissue.bus`. Un operador que vea `state_sync: 0` después de una
/// petición sabe que el cableado se rompió sin tener que leer ningún registro.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct InformeBus {
    /// Veces que se publicó el estado de una célula en la pizarra.
    pub state_sync: u64,
    /// Veces que una célula anunció qué explora.
    pub hypothesis: u64,
    /// Veces que se compartió contexto ya calculado.
    pub shared_kv: u64,
    /// Veces que el contexto compartido se **reutilizó** en una tarea con la misma huella.
    ///
    /// Publicar contexto en cada petición sin recuperarlo nunca es tener la capa a medias. Son dos
    /// hechos distintos y se publican por separado.
    pub shared_kv_reused: u64,
    /// Consensos ejecutados sobre respuestas reales.
    pub consensus_loop: u64,
    /// Revisiones pedidas a otra célula.
    pub self_correction: u64,
    /// Células distintas que han publicado estado.
    pub celulas: u64,
}

impl InformeBus {
    /// Cuántas de las cinco capas se ejecutaron al menos una vez.
    #[must_use]
    pub fn capas_ejecutadas(&self) -> usize {
        [
            self.state_sync,
            self.hypothesis,
            self.shared_kv,
            self.consensus_loop,
            self.self_correction,
        ]
        .iter()
        .filter(|n| **n > 0)
        .count()
    }

    /// Las cinco capas con su nombre y su cuenta, en el orden del ADR 0108.
    #[must_use]
    pub fn por_capa(&self) -> [(&'static str, u64); 5] {
        [
            ("state_sync", self.state_sync),
            ("hypothesis_broadcast", self.hypothesis),
            ("shared_kv", self.shared_kv),
            ("consensus_loop", self.consensus_loop),
            ("self_correction", self.self_correction),
        ]
    }

    /// Nombre de la capa que menos veces se ejecutó, o `None` si las cinco corrieron.
    ///
    /// Es lo que un operador quiere saber de un vistazo: **cuál falta**. Sin esto, la tabla de cinco
    /// números obliga a compararlos a ojo cada vez.
    #[must_use]
    pub fn capa_que_falta(&self) -> Option<&'static str> {
        self.por_capa()
            .into_iter()
            .find(|(_, cuenta)| *cuenta == 0)
            .map(|(nombre, _)| nombre)
    }

    /// Representación para `/health`.
    #[must_use]
    pub fn a_json(&self) -> serde_json::Value {
        serde_json::json!({
            "state_sync": self.state_sync,
            "hypothesis_broadcast": self.hypothesis,
            "shared_kv": self.shared_kv,
            "shared_kv_reused": self.shared_kv_reused,
            "consensus_loop": self.consensus_loop,
            "self_correction": self.self_correction,
            "cells_on_board": self.celulas,
            "layers_run": self.capas_ejecutadas(),
            // Qué capa no se ha ejecutado todavía. Un operador necesita saber cuál falta, no
            // comparar cinco números a ojo.
            "missing_layer": self.capa_que_falta(),
        })
    }
}

/// El bus del tejido, tal como lo ve el ingress.
///
/// Es `Send + Sync` sin `async`: las cinco capas son operaciones sobre memoria compartida de
/// microsegundos (medidas en `cellbus_red.rs`), y hacerlas `async` obligaría a `.await` en el camino
/// caliente sin ganar nada. Lo que sí es asíncrono —pedir la respuesta a otra célula— lo hace el
/// ingress y le pasa el resultado aquí ya resuelto.
#[derive(Debug)]
pub struct BusDelTejido {
    pizarra: Mutex<Pizarra>,
    contexto: Mutex<Option<ContextoCompartido>>,
    state_sync: AtomicU64,
    hypothesis: AtomicU64,
    shared_kv: AtomicU64,
    shared_kv_reused: AtomicU64,
    consensus_loop: AtomicU64,
    self_correction: AtomicU64,
    /// States and hypotheses taken from the boards of other nodes.
    from_peers: AtomicU64,
}

impl Default for BusDelTejido {
    fn default() -> Self {
        Self::nuevo()
    }
}

impl BusDelTejido {
    /// Bus vacío.
    #[must_use]
    pub fn nuevo() -> Self {
        Self {
            pizarra: Mutex::new(Pizarra::nueva()),
            contexto: Mutex::new(None),
            state_sync: AtomicU64::new(0),
            hypothesis: AtomicU64::new(0),
            shared_kv: AtomicU64::new(0),
            shared_kv_reused: AtomicU64::new(0),
            consensus_loop: AtomicU64::new(0),
            self_correction: AtomicU64::new(0),
            from_peers: AtomicU64::new(0),
        }
    }

    /// The board of this node as it travels to its peers: the last state of every cell it
    /// knows and the last hypotheses announced.
    ///
    /// # Why it exists
    ///
    /// The bus never left the process: every node kept a board of its own, and "the cells
    /// synchronise their state" was true of the cells one node had heard of. A node now
    /// publishes its board in `/health` and takes what its peers publish
    /// ([`Self::absorber`]), so that what one door knows of a cell is known at the others.
    #[must_use]
    pub fn exportar(&self) -> serde_json::Value {
        /// The hypotheses that travel: the last ones, not the whole history of a node.
        const HYPOTHESES_SENT: usize = 32;
        let Ok(pizarra) = self.pizarra.lock() else {
            return serde_json::json!({});
        };
        let cells: Vec<serde_json::Value> = pizarra
            .estados()
            .iter()
            .map(|estado| {
                serde_json::json!({
                    "cell": estado.celula,
                    "confidence": estado.confianza,
                    "tokens": estado.tokens,
                    "at_ms": estado.marca_ms,
                })
            })
            .collect();
        let known = pizarra.hipotesis();
        let hypotheses: Vec<serde_json::Value> = known
            .iter()
            .skip(known.len().saturating_sub(HYPOTHESES_SENT))
            .map(|hipotesis| {
                serde_json::json!({
                    "cell": hipotesis.celula,
                    "explores": hipotesis.explora,
                    "confidence": hipotesis.confianza,
                })
            })
            .collect();
        serde_json::json!({
            "cells": cells,
            "hypotheses": hypotheses,
            "from_peers": self.from_peers.load(Ordering::Relaxed),
        })
    }

    /// Takes the board of a peer: the state of a cell that is newer than the one held replaces
    /// it, and a hypothesis not held yet is added. Returns how many entries were taken.
    pub fn absorber(&self, board: &serde_json::Value) -> usize {
        let Ok(mut pizarra) = self.pizarra.lock() else {
            return 0;
        };
        let mut taken = 0_usize;
        for cell in board["cells"].as_array().into_iter().flatten() {
            let (Some(name), Some(confidence), Some(at)) = (
                cell["cell"].as_str(),
                cell["confidence"].as_f64(),
                cell["at_ms"].as_u64(),
            ) else {
                continue;
            };
            let tokens = cell["tokens"]
                .as_u64()
                .and_then(|tokens| u32::try_from(tokens).ok())
                .unwrap_or(0);
            // Only what is newer: a board that travels round the tissue must not put an old
            // state back over the one a node has just published.
            let newer = pizarra
                .estados()
                .iter()
                .find(|held| held.celula == name)
                .is_none_or(|held| at > held.marca_ms);
            if newer
                && pizarra.publicar_estado(EstadoCelula::nuevo(
                    name.to_owned(),
                    confidence,
                    tokens,
                    at,
                ))
            {
                taken += 1;
            }
        }
        for hypothesis in board["hypotheses"].as_array().into_iter().flatten() {
            let (Some(cell), Some(explores), Some(confidence)) = (
                hypothesis["cell"].as_str(),
                hypothesis["explores"].as_str(),
                hypothesis["confidence"].as_f64(),
            ) else {
                continue;
            };
            let held = pizarra
                .hipotesis()
                .iter()
                .any(|known| known.celula == cell && known.explora == explores);
            if !held {
                pizarra.publicar_hipotesis(Hipotesis {
                    celula: cell.to_owned(),
                    explora: recortar(explores, 160),
                    confianza: confidence.clamp(0.0, 1.0),
                });
                taken += 1;
            }
        }
        drop(pizarra);
        self.from_peers.fetch_add(taken as u64, Ordering::Relaxed);
        taken
    }

    /// **Capa 1 · state sync.** Publica el estado de las células candidatas antes de repartir.
    ///
    /// `candidatas` son `(celula, confianza, tokens)`. La confianza se acota en `[0,1]` dentro de
    /// [`EstadoCelula::nuevo`]: un modelo que declare `1,3` no puede pesar más que otro por un error
    /// de escala.
    ///
    /// Devuelve cuántos estados entraron. Un cero significa que la pizarra rechazó todos por ser
    /// viejos, o que no había ninguno que publicar.
    ///
    /// # Por qué el contador sube aunque no entre nada
    ///
    /// La primera versión solo contaba las publicaciones efectivas y el test de integración la
    /// tumbó: **un nodo sin pares nunca publica nada, así que `state_sync` quedaba en cero y no se
    /// podía distinguir «la capa no corre» de «la capa corre y no hay células»**. Son dos fallos
    /// distintos y el operador necesita saber cuál tiene. El contador mide **ejecuciones de la
    /// capa**; cuántas células hay lo dice `cells_on_board`.
    pub fn sincronizar_estado(&self, candidatas: &[(String, f64, u32)], marca_ms: u64) -> usize {
        let Ok(mut pizarra) = self.pizarra.lock() else {
            return 0;
        };
        let mut entrados = 0usize;
        for (celula, confianza, tokens) in candidatas {
            let estado = EstadoCelula::nuevo(celula.clone(), *confianza, *tokens, marca_ms);
            if pizarra.publicar_estado(estado) {
                entrados += 1;
            }
        }
        drop(pizarra);
        self.state_sync.fetch_add(1, Ordering::Relaxed);
        entrados
    }

    /// **Capa 2 · hypothesis broadcast.** Anuncia qué explora una célula, antes de devolver.
    ///
    /// El anuncio se acota a lo que cabe en un mensaje: la primera frase del camino explorado. Una
    /// hipótesis de 4 KiB no es una pista, es una respuesta, y esa ya viaja por su propio canal.
    pub fn anunciar_hipotesis(&self, celula: &str, explora: &str, confianza: f64) -> bool {
        let Ok(mut pizarra) = self.pizarra.lock() else {
            return false;
        };
        pizarra.publicar_hipotesis(Hipotesis {
            celula: celula.to_owned(),
            explora: recortar(explora, 160),
            confianza: confianza.clamp(0.0, 1.0),
        });
        drop(pizarra);
        self.hypothesis.fetch_add(1, Ordering::Relaxed);
        true
    }

    /// **Capa 3 · shared KV.** Publica el contexto de la tarea para que otra célula no repita el
    /// *prefill*.
    ///
    /// Lleva la **huella** del prompt: un contexto sin huella se podría servir a la tarea equivocada
    /// y el fallo no sería una excepción, sería una respuesta que habla de otro enunciado.
    pub fn compartir_contexto(&self, origen: &str, prompt: &str, bytes: Vec<u8>) -> u64 {
        let huella = huella_de(prompt);
        let contexto = ContextoCompartido {
            origen: origen.to_owned(),
            huella,
            bytes,
        };
        let Ok(mut guardado) = self.contexto.lock() else {
            return huella;
        };
        *guardado = Some(contexto);
        drop(guardado);
        self.shared_kv.fetch_add(1, Ordering::Relaxed);
        huella
    }

    /// **Capa 3 · shared KV.** Recupera el contexto **si y solo si** la huella coincide.
    ///
    /// Devolver el contexto de otra tarea sería el peor fallo posible: silencioso, plausible y falso.
    /// Por eso la comprobación de huella es obligatoria y no una optimización.
    ///
    /// Cuenta la **reutilización** aparte de la publicación: son dos hechos distintos. Un nodo que
    /// publica contexto en cada petición y nunca lo recupera tiene la capa a medias, y sin dos
    /// contadores eso se leería como que la capa funciona.
    #[must_use]
    pub fn recuperar_contexto(&self, prompt: &str) -> Option<Vec<u8>> {
        let guardado = self.contexto.lock().ok()?;
        let contexto = guardado.as_ref()?;
        if contexto.huella != huella_de(prompt) {
            return None;
        }
        let bytes = contexto.bytes.clone();
        drop(guardado);
        self.shared_kv_reused.fetch_add(1, Ordering::Relaxed);
        Some(bytes)
    }

    /// **Capa 4 · consensus loop** sobre opciones **ya agrupadas**: varias células pueden apoyar la
    /// misma opción y entonces su confianza se suma.
    ///
    /// Es la forma que usa `agregar_por_voto` de `ingress`: allí lo que se agrupa es el **texto**, y
    /// dos células que dicen lo mismo votan a la misma opción. Se separa del método anterior porque
    /// son dos preguntas distintas —«¿qué respuesta?» y «¿cuántas células coinciden?»— y mezclarlas
    /// haría que el que agrupa decidiera el ganador sin que el consenso lo viera.
    pub fn consensuar_grupos(&self, grupos: &[Vec<(String, f64)>]) -> Option<ResultadoConsenso> {
        if grupos.is_empty() {
            return None;
        }
        let mut votos: Vec<Voto> = Vec::new();
        for (opcion, apoyo) in grupos.iter().enumerate() {
            for (celula, confianza) in apoyo {
                votos.push(Voto {
                    celula: celula.clone(),
                    opcion,
                    confianza: confianza.clamp(0.0, 1.0),
                });
            }
        }
        let resultado = consensuar(&votos, false)?;
        self.consensus_loop.fetch_add(1, Ordering::Relaxed);
        Some(resultado)
    }

    /// **Capa 5 · self correction.** Pide a otra célula que revise una respuesta de confianza baja.
    ///
    /// `pregunta` **no** es «revísalo»: es una pregunta derivada cuya respuesta se puede comprobar,
    /// que es lo que *Chain-of-Verification* (arXiv:2309.11495) demuestra que reduce alucinación.
    /// Aquí se construye a partir del propio prompt, sin inventar contenido.
    pub fn pedir_revision(
        &self,
        solicitante: &str,
        revisor: &str,
        prompt: &str,
        respuesta: &str,
    ) -> PeticionRevision {
        let peticion = PeticionRevision {
            solicitante: solicitante.to_owned(),
            revisor: revisor.to_owned(),
            pregunta: pregunta_derivada(prompt),
            respuesta: recortar(respuesta, 512),
        };
        self.self_correction.fetch_add(1, Ordering::Relaxed);
        peticion
    }

    /// Coherencia de R80 sobre el estado publicado: `utilizado / disponible`.
    ///
    /// `None` si no hay cómputo disponible; devolver `0,0` sería publicar una medición no hecha.
    #[must_use]
    pub fn coherencia(&self, contribuyentes: &[&str]) -> Option<f64> {
        let pizarra = self.pizarra.lock().ok()?;
        pizarra.coherencia(contribuyentes)
    }

    /// Células con estado vivo en la pizarra.
    #[must_use]
    pub fn celulas(&self) -> Vec<String> {
        match self.pizarra.lock() {
            Ok(pizarra) => pizarra.celulas().iter().map(|c| (*c).to_owned()).collect(),
            Err(_) => Vec::new(),
        }
    }

    /// Hipótesis publicadas: `(célula, explora, confianza)`.
    #[must_use]
    pub fn hipotesis(&self) -> Vec<(String, String, f64)> {
        match self.pizarra.lock() {
            Ok(pizarra) => pizarra
                .hipotesis()
                .iter()
                .map(|h| (h.celula.clone(), h.explora.clone(), h.confianza))
                .collect(),
            Err(_) => Vec::new(),
        }
    }

    /// La cuenta de las cinco capas.
    #[must_use]
    pub fn informe(&self) -> InformeBus {
        let celulas = self.celulas().len();
        InformeBus {
            state_sync: self.state_sync.load(Ordering::Relaxed),
            hypothesis: self.hypothesis.load(Ordering::Relaxed),
            shared_kv: self.shared_kv.load(Ordering::Relaxed),
            shared_kv_reused: self.shared_kv_reused.load(Ordering::Relaxed),
            consensus_loop: self.consensus_loop.load(Ordering::Relaxed),
            self_correction: self.self_correction.load(Ordering::Relaxed),
            #[allow(clippy::cast_possible_truncation)]
            celulas: celulas as u64,
        }
    }

    /// Los cinco mensajes que el bus sabe transportar, para que el test unitario pueda exigir que
    /// están cubiertos sin copiar la lista.
    #[cfg(test)]
    #[must_use]
    pub fn capas_declaradas() -> [&'static str; 5] {
        use mesh_worker_net::cellbus::MensajeBus;
        [
            MensajeBus::Estado(EstadoCelula::nuevo("x", 0.0, 0, 0)).capa(),
            MensajeBus::Hipotesis(Hipotesis {
                celula: String::new(),
                explora: String::new(),
                confianza: 0.0,
            })
            .capa(),
            MensajeBus::Contexto(ContextoCompartido {
                origen: String::new(),
                huella: 0,
                bytes: Vec::new(),
            })
            .capa(),
            MensajeBus::Voto(Voto {
                celula: String::new(),
                opcion: 0,
                confianza: 0.0,
            })
            .capa(),
            MensajeBus::Revision(PeticionRevision {
                solicitante: String::new(),
                revisor: String::new(),
                pregunta: String::new(),
                respuesta: String::new(),
            })
            .capa(),
        ]
    }
}

/// Recorta `texto` a `max` bytes sin partir un carácter.
fn recortar(texto: &str, max: usize) -> String {
    if texto.len() <= max {
        return texto.to_owned();
    }
    let mut corte = max;
    while corte > 0 && !texto.is_char_boundary(corte) {
        corte -= 1;
    }
    texto[..corte].to_owned()
}

/// Pregunta derivada y comprobable a partir del enunciado, para la capa 5.
///
/// No es «¿está bien?». Es «¿qué respuesta produce el enunciado si se resuelve por el camino más
/// corto?», que se puede contrastar contra la respuesta original. Cuando el enunciado no da pie a una
/// pregunta derivada, se usa la genérica y **se declara** en el propio texto.
fn pregunta_derivada(prompt: &str) -> String {
    let recortado = recortar(prompt.trim(), 120);
    if recortado.is_empty() {
        return "¿la respuesta es coherente con un enunciado vacío?".to_owned();
    }
    format!(
        "Resuelve el enunciado por el camino más corto y responde solo con el resultado: {recortado}"
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn las_cinco_capas_estan_declaradas_y_no_se_repiten() {
        let capas = BusDelTejido::capas_declaradas();
        assert_eq!(capas.len(), 5);
        let mut vistas = Vec::new();
        for capa in capas {
            assert!(!capa.is_empty(), "una capa sin nombre no se puede auditar");
            assert!(
                !vistas.contains(&capa),
                "la capa {capa} está declarada dos veces"
            );
            vistas.push(capa);
        }
    }

    #[test]
    fn el_informe_empieza_a_cero() {
        let bus = BusDelTejido::nuevo();
        let informe = bus.informe();
        assert_eq!(informe.capas_ejecutadas(), 0);
        assert_eq!(informe.state_sync, 0);
        assert_eq!(informe.celulas, 0);
    }

    #[test]
    fn state_sync_publica_las_candidatas_y_cuenta() {
        let bus = BusDelTejido::nuevo();
        let candidatas = vec![
            ("qwen2.5-3b".to_owned(), 0.8, 120),
            ("llama-3.2-3b".to_owned(), 1.7, 90),
        ];
        assert_eq!(bus.sincronizar_estado(&candidatas, 1_000), 2);
        let informe = bus.informe();
        assert_eq!(informe.state_sync, 1);
        assert_eq!(informe.celulas, 2);
        assert_eq!(informe.capas_ejecutadas(), 1);
    }

    #[test]
    fn la_confianza_se_acota_en_la_frontera() {
        let bus = BusDelTejido::nuevo();
        bus.sincronizar_estado(&[("célula".to_owned(), 1.9, 10)], 1);
        // El consenso no puede elegir siempre porque un modelo devuelva 1,9.
        let coherencia = bus.coherencia(&["célula"]);
        assert_eq!(coherencia, Some(1.0));
    }

    #[test]
    fn un_estado_viejo_no_pisa_al_nuevo_pero_la_capa_cuenta_las_dos_veces() {
        let bus = BusDelTejido::nuevo();
        assert_eq!(
            bus.sincronizar_estado(&[("a".to_owned(), 0.9, 10)], 2_000),
            1
        );
        assert_eq!(
            bus.sincronizar_estado(&[("a".to_owned(), 0.1, 99)], 1_000),
            0
        );
        assert_eq!(
            bus.informe().state_sync,
            2,
            "la capa se ejecutó dos veces; que una tanda fuera vieja es un dato, no una no-ejecución"
        );
    }

    #[test]
    fn sin_candidatas_la_capa_cuenta_igual_y_lo_dice() {
        // Es el caso del nodo sin pares: la capa corre, la pizarra queda vacía y las dos cosas se
        // distinguen porque el contador sube y `cells_on_board` no.
        let bus = BusDelTejido::nuevo();
        assert_eq!(bus.sincronizar_estado(&[], 1), 0);
        let informe = bus.informe();
        assert_eq!(informe.state_sync, 1);
        assert_eq!(informe.celulas, 0);
    }

    #[test]
    fn hypothesis_se_recorta_y_cuenta() {
        let bus = BusDelTejido::nuevo();
        let larga = "x".repeat(500);
        assert!(bus.anunciar_hipotesis("qwen2.5-3b", &larga, 0.6));
        let hipotesis = bus.hipotesis();
        assert_eq!(hipotesis.len(), 1);
        assert_eq!(hipotesis[0].1.len(), 160);
        assert_eq!(bus.informe().hypothesis, 1);
    }

    #[test]
    fn shared_kv_solo_devuelve_el_contexto_de_la_misma_tarea() {
        let bus = BusDelTejido::nuevo();
        bus.compartir_contexto("qwen2.5-3b", "calcula 2+2", vec![1, 2, 3]);
        assert_eq!(bus.recuperar_contexto("calcula 2+2"), Some(vec![1, 2, 3]));
        // Otra tarea no hereda el contexto: sería una respuesta que habla de otro enunciado.
        assert_eq!(bus.recuperar_contexto("calcula 7*8"), None);
        assert_eq!(bus.informe().shared_kv, 1);
    }

    #[test]
    fn sin_votos_no_hay_consenso() {
        let bus = BusDelTejido::nuevo();
        assert!(bus.consensuar_grupos(&[]).is_none());
        assert_eq!(bus.informe().consensus_loop, 0);
    }

    #[test]
    fn el_consenso_pondera_por_confianza_y_no_por_mayoria() {
        let bus = BusDelTejido::nuevo();
        // Tres células mediocres dicen A; una buena dice B. Gana B.
        let grupos = vec![
            vec![
                ("mediocre-1".to_owned(), 0.2),
                ("mediocre-2".to_owned(), 0.2),
                ("mediocre-3".to_owned(), 0.2),
            ],
            vec![("buena".to_owned(), 0.95)],
        ];
        let resultado = bus.consensuar_grupos(&grupos).expect("hay votos");
        assert_eq!(resultado.opcion, 1, "0,95 > 0,2+0,2+0,2");
        assert!((resultado.peso - 0.95).abs() < 1e-9);
        assert_eq!(bus.informe().consensus_loop, 1);
    }

    #[test]
    fn un_empate_se_rompe_por_indice_menor_y_no_por_llegada() {
        let bus = BusDelTejido::nuevo();
        let grupos = vec![vec![("a".to_owned(), 0.5)], vec![("b".to_owned(), 0.5)]];
        let resultado = bus.consensuar_grupos(&grupos).expect("hay votos");
        assert_eq!(resultado.opcion, 0);
    }

    #[test]
    fn la_revision_lleva_una_pregunta_derivada_comprobable() {
        let bus = BusDelTejido::nuevo();
        let peticion = bus.pedir_revision("a", "b", "¿cuánto es 2+2?", "4");
        assert_ne!(
            peticion.pregunta, "",
            "una revisión sin pregunta no se puede comprobar"
        );
        assert!(peticion.pregunta.contains("2+2"));
        assert_eq!(peticion.revisor, "b");
        assert_eq!(bus.informe().self_correction, 1);
    }

    #[test]
    fn una_revision_con_enunciado_vacio_no_inventa_contenido() {
        let bus = BusDelTejido::nuevo();
        let peticion = bus.pedir_revision("a", "b", "   ", "4");
        assert_ne!(
            peticion.pregunta, "",
            "un enunciado vacío tampoco puede dejar la pregunta vacía"
        );
    }

    #[test]
    fn la_coherencia_sin_computo_disponible_no_se_inventa() {
        let bus = BusDelTejido::nuevo();
        assert_eq!(bus.coherencia(&["nadie"]), None);
    }

    #[test]
    fn el_recorte_no_parte_caracteres_multibyte() {
        let texto = "á".repeat(200);
        let recortado = recortar(&texto, 161);
        assert!(recortado.is_char_boundary(recortado.len()));
        assert!(recortado.len() <= 161);
    }
}
