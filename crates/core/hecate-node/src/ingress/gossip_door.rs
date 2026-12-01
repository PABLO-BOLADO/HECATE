//! What a cell hears from the others: announcements of gossip and the questions a peer asks
//! when it looks for an expert.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed. An announcement is checked
//! (token, signature, pinned key), taken into the registry of peers and passed on; a peer's
//! question "who serves this model?" is answered from the registry or relayed one hop further.

use super::{
    DISCOVERY_WAIT_MAX, Duration, Endpoint, GOSSIP_PATH, GossipAbsorb, GossipIngest, GossipMessage,
    GossipPayload, IngressState, MAX_GOSSIP_HOPS, PEER_QUERY_MIN_BUDGET, SkillTag, debug,
    error_body, next_request_sequence, post_json, warn,
};

/// Whether a list of what a cell reads carries the word a cell of 4.19.0 said it was beyond
/// the network with. Read still; no longer written.
pub(super) fn said_among_what_it_reads(kinds: &[String]) -> bool {
    kinds.iter().any(|kind| kind == mesh_router::tissue::BEYOND)
}

impl IngressState {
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
        // Who is in the tissue changes with the membership in hand, from here to the end.
        let mut membership = self.membership();
        if payload.leaving {
            if payload.node_id.trim().is_empty() {
                return GossipAbsorb::Ignored("a farewell that does not say whose it is");
            }
            let known = self.forget_in(&mut membership, &payload.node_id, Some(payload.born));
            if known {
                super::info!(
                    node = %self.node_id, cell = %payload.node_id,
                    "a cell said it is leaving: it is no longer asked"
                );
            }
            return GossipAbsorb::Left {
                node_id: payload.node_id.clone(),
                known,
            };
        }
        if !payload.is_routable() {
            return GossipAbsorb::Ignored(
                "el anuncio no trae node_id, host e ingress_port: no es destino de reenvío",
            );
        }
        // Not one its process sent before it said farewell; and a cell that had gone and is
        // heard again is back, at the address the operator gave for it if he gave one.
        if let Err(reason) = self.admit_in(&mut membership, payload) {
            return GossipAbsorb::Ignored(reason);
        }
        let Some(node) = payload.to_discovered_node() else {
            return GossipAbsorb::Ignored(
                "el anuncio no trae node_id, host e ingress_port: no es destino de reenvío",
            );
        };
        self.note_arrival(&payload.node_id);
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
        self.learn_peer_beyond(
            &payload.node_id,
            payload.beyond || said_among_what_it_reads(&payload.modalities),
        );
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
    pub(super) fn authenticate_gossip(&self, body: &[u8]) -> Result<(), String> {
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
    pub(super) fn ingest_gossip(&self, body: &[u8]) -> (u16, serde_json::Value) {
        let parsed: GossipIngest = match serde_json::from_slice(body) {
            Ok(value) => value,
            Err(error) => {
                return error_body(
                    400,
                    &format!("the gossip announcement is not valid: {error}"),
                );
            }
        };
        let messages = parsed.into_messages();
        let mut registered = Vec::new();
        let mut ignored = Vec::new();
        let mut left = Vec::new();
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
                GossipAbsorb::Left { node_id, known } => {
                    // Passed on whether or not this node knew the cell: it may be the only
                    // way to a node that did. A message is passed on once, and no further
                    // than an announcement.
                    relayed += self.relay_gossip(message);
                    if known {
                        left.push(node_id);
                    }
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
                "left": left,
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
    pub(super) async fn handle_gossip(&self, body: &[u8]) -> (u16, serde_json::Value) {
        let parsed: GossipIngest = match serde_json::from_slice(body) {
            Ok(value) => value,
            Err(error) => {
                return error_body(
                    400,
                    &format!("the gossip announcement is not valid: {error}"),
                );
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
                    "a discovery query does not go in the same batch as announcements",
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
    pub(super) async fn answer_peer_query(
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
    pub(super) async fn relay_peer_query(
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
    pub(super) fn relay_gossip(&self, message: &GossipMessage) -> u32 {
        let Some(relay) = self.gossip_relay.as_ref() else {
            return 0;
        };
        if message.hop >= MAX_GOSSIP_HOPS {
            debug!(
                origin = %message.origin,
                hop = message.hop,
                "an announcement with no hops left: it is not passed on"
            );
            return 0;
        }
        if relay.send(message.forwarded()).is_err() {
            debug!(origin = %message.origin, "el canal de reenvío de gossip está cerrado");
            return 0;
        }
        1
    }
}
