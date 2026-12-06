//! A request that another cell answers: forwarding it, replicating it, and combining what the
//! experts of a skill answered.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed. These are the paths a request
//! takes when the cell that received it is not the one that answers: one forward
//! (`forward_once`, `forward_remotely`), the same request to several cells and the first or the
//! best of them (`replicated_forward`, `skill_moe_forward` and its three ways of combining),
//! the cancellation of the ones that lost, and the check that a peer is who the registry says.

use super::{
    Arc, CANCEL_PATH, COMPLETIONS_PATH, CancelRequest, Duration, Endpoint, ForwardFuture,
    HEALTH_PATH, INGRESS_PORT_KEY, IngressState, Instant, NodeId, Noted, PEER_FRESH_FOR,
    PEER_PROBE_TIMEOUT, PromptRequest, SkillAggregation, debug, error_body, esquema_de_par, get,
    hedge_id, info, next_request_sequence, normalizar_voto, post_json, post_json_with_headers,
    process_salt, race_first, said_by, version_que_exige, warn,
};

impl IngressState {
    /// Envía la petición a un par concreto y devuelve la respuesta tal cual llegó.
    ///
    /// Es la primitiva de [`Self::forward_remotely`] y de [`Self::replicated_forward`]: una sola
    /// petición, sin anotaciones. Separarla permite lanzar varias a la vez sin duplicar el
    /// cliente HTTP ni la construcción del cuerpo.
    pub(super) async fn forward_once(
        &self,
        request: &PromptRequest,
        selection: &mesh_router::ExpertSelection,
        max_tokens: u32,
        model_id: &str,
        request_id: Option<String>,
    ) -> (u16, serde_json::Value) {
        self.forward_once_written(request, selection, max_tokens, model_id, request_id, None)
            .await
    }

    /// Asks a peer for its answer piece by piece and returns the reply a whole answer would
    /// have been: every piece goes to `pieces` as it arrives, and the body is put together
    /// from the last event of the stream and the text of the pieces.
    ///
    /// A peer that does not stream answers whole and is read as it always was. A peer that
    /// says it failed while it answered is a reply with its status and its reason. A stream
    /// that is cut, or that ends without its last event, is an error of the transport, and
    /// one with an event that cannot be read is an error of the protocol: what was read of
    /// either is not an answer.
    async fn post_for_pieces(
        &self,
        endpoint: &Endpoint,
        body: &str,
        pieces: &tokio::sync::mpsc::UnboundedSender<String>,
    ) -> Result<mesh_worker_net::backend::http::HttpResponse, mesh_worker_net::backend::BackendError>
    {
        use mesh_worker_net::backend::BackendError;
        use mesh_worker_net::backend::http::HttpResponse;
        let mut asked: serde_json::Value = serde_json::from_str(body)
            .map_err(|error| BackendError::Protocol(error.to_string()))?;
        asked["stream"] = serde_json::json!(true);
        let mut text = String::new();
        let mut last: Option<serde_json::Value> = None;
        let mut failure: Option<serde_json::Value> = None;
        // An event that could not be read. It may have carried a piece: the text put together
        // without it is not known to be the answer, and is not returned as one.
        let mut unread = false;
        // The event that closes the answer was read: nothing of the answer comes after it.
        let mut closed = false;
        let mut on_event = |event: &str| {
            let Ok(chunk) = serde_json::from_str::<serde_json::Value>(event) else {
                unread = true;
                return;
            };
            if chunk.get("error").is_some() {
                failure = Some(chunk);
                return;
            }
            // An event of the stream is an object with its choices; anything else is not one
            // this node can say it read.
            if !chunk
                .get("choices")
                .is_some_and(serde_json::Value::is_array)
            {
                unread = true;
                return;
            }
            match chunk.pointer("/choices/0/delta/content") {
                Some(serde_json::Value::String(piece)) => {
                    if closed {
                        // A piece after the answer was closed: not passed on, and the
                        // stream is not an answer.
                        unread = true;
                    } else if !piece.is_empty() {
                        text.push_str(piece);
                        // Whoever read the pieces stopped reading: the answer is still put
                        // together.
                        let _ = pieces.send(piece.clone());
                    }
                }
                None | Some(serde_json::Value::Null) => {}
                Some(_) => unread = true,
            }
            if chunk
                .pointer("/choices/0/finish_reason")
                .is_some_and(|reason| !reason.is_null())
            {
                closed = true;
                match chunk.get("hecate") {
                    Some(details) if details.is_object() => last = Some(details.clone()),
                    // It closes the answer and does not say how it was made.
                    _ => unread = true,
                }
            }
        };
        let outcome = crate::par::post_json_events(
            endpoint,
            &asked.to_string(),
            self.forward_timeout,
            &mut on_event,
        )
        .await;
        if let Some(failure) = failure {
            // The peer ends such a stream without its last event, which the transport reads
            // as a cut: what the peer said is the reply, whatever the transport made of it.
            let status = failure
                .pointer("/error/code")
                .and_then(serde_json::Value::as_u64)
                .and_then(|code| u16::try_from(code).ok())
                .filter(|code| (400..=599).contains(code))
                .unwrap_or(502);
            let message = failure
                .pointer("/error/message")
                .and_then(serde_json::Value::as_str)
                .unwrap_or("the peer failed while it answered");
            let mut reply = error_body(status, message).1;
            // What kind of failure the peer said it was travels with it.
            if let (Some(kind), Some(said)) = (
                failure.pointer("/error/kind").cloned(),
                reply
                    .get_mut("error")
                    .and_then(serde_json::Value::as_object_mut),
            ) {
                said.insert("kind".to_owned(), kind);
            }
            return Ok(HttpResponse {
                status,
                body: reply.to_string(),
                retry_after: None,
            });
        }
        let response = outcome?;
        if !response.is_success() || !response.body.is_empty() {
            // Refused, or a peer that does not stream: the reply is whole, as it always was.
            return Ok(response);
        }
        if unread {
            return Err(BackendError::Protocol(
                "the stream of the peer carried an event that could not be read: what was put \
                 together of it may lack a piece"
                    .to_owned(),
            ));
        }
        let Some(mut details) = last.filter(serde_json::Value::is_object) else {
            return Err(BackendError::Transport(
                "the stream of the peer ended without the event that closes an answer".to_owned(),
            ));
        };
        if let Some(map) = details.as_object_mut() {
            // What the door adds for a caller of the chat API, and is not of the answer.
            map.remove("asked_for");
            map.remove("incremental");
            map.insert("text".to_owned(), serde_json::json!(text));
        }
        Ok(HttpResponse {
            status: response.status,
            body: details.to_string(),
            retry_after: None,
        })
    }

    /// [`Self::forward_once`], and with `written` the peer is asked for its answer piece by
    /// piece: each goes there as it arrives ([`Self::post_for_pieces`]).
    pub(super) async fn forward_once_written(
        &self,
        request: &PromptRequest,
        selection: &mesh_router::ExpertSelection,
        max_tokens: u32,
        model_id: &str,
        request_id: Option<String>,
        written: Option<&tokio::sync::mpsc::UnboundedSender<String>>,
    ) -> (u16, serde_json::Value) {
        let Some(node) = selection.node.as_ref() else {
            return error_body(500, "the router returned a remote expert without a node");
        };
        let Some(peer) = self.peer_ingress_url(node) else {
            return error_body(
                502,
                &format!("the peer {node} announces no valid ingress port"),
            );
        };
        // A proposal for the tissue is not scored here: the tissue compares what its cells
        // said and never reads this score, and every proposal waited for the judge, one at a
        // time under its lock, before it counted. With a tap the score is part of what the
        // tap records, and it is kept.
        let unscored = self.tap.is_none()
            && request_id
                .as_deref()
                .is_some_and(|id| id.starts_with("tissue-"));
        let payload = PromptRequest {
            stop: request.stop.clone(),
            session: request.session.clone(),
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
            held_for: request.held_for.clone(),
            // Only beside the question it is about: alone it asks nothing, and a node of an
            // older version would be sent a field it does not know.
            held_whole: request.held_whole && request.held_for.is_some(),
            // The cell that is asked answers whole: its pieces are not this connection's.
            pieces: None,
            // Nor what it is doing: that is said to whoever asked the tissue.
            progress: None,
            temperature: request.temperature,
            seed: request.seed,
            // Carried as the caller said it: absent unless it asked one model by name and
            // said it does not read the confidence.
            confidence: request.confidence,
            // Said by `post_for_pieces` when the answer is read piece by piece, and by
            // nothing else: what the caller of this node asked is not what is asked of a peer.
            stream: false,
        };
        let Ok(body) = serde_json::to_string(&payload) else {
            return error_body(500, "the answer could not be serialized el reenvío");
        };
        let Ok(endpoint) = Endpoint::parse(&format!("{peer}{COMPLETIONS_PATH}")) else {
            return error_body(
                502,
                &format!("the address to forward to is not valid: {peer}"),
            );
        };
        let sent = Instant::now();
        let outcome = match written {
            Some(pieces) => self.post_for_pieces(&endpoint, &body, pieces).await,
            None => post_json(&endpoint, &body, self.forward_timeout).await,
        };
        match outcome {
            Ok(response) => {
                // Un `5xx` es el par diciendo que no puede, y cuenta como fallo. Un `4xx` es el
                // par diciendo que la petición está mal: eso no se arregla reintentando ni
                // apartando al par, así que no toca el contador.
                let noted = self.reliability.note_reply(
                    node.as_str(),
                    response.status,
                    &response.body,
                    sent,
                );
                match noted {
                    // The peer is there and its service said "later", after its own tries:
                    // a failure of this request, said to the caller as it came, and the peer
                    // is left alone for a short time. Neither counted against it nor for it.
                    Noted::Busy(ocupado) => {
                        warn!(peer = %node, ocupado, "the peer's service is busy: it is left alone for a moment");
                    }
                    // The peer was reached and its model wrote nothing: a failure of this
                    // request, said to the caller as it came, and nothing of whether the
                    // peer is there. Neither counted against it nor for it.
                    Noted::Nothing(vacios) => {
                        warn!(peer = %node, vacios, "the peer's model spent its room and wrote nothing");
                    }
                    Noted::Failed(fallos) if response.status >= 500 => {
                        warn!(peer = %node, fallos, "the peer answered a server error");
                    }
                    Noted::Failed(fallos) => {
                        warn!(peer = %node, fallos, status = response.status, "the peer refused this node");
                    }
                    // The request is one the peer cannot take: nothing of the peer.
                    Noted::Refused => {
                        debug!(peer = %node, status = response.status, "the peer refused the request");
                    }
                    // La línea de «volvió» es la que cierra el cortacircuitos en el log.
                    Noted::Answered(previos) if previos > 0 => {
                        info!(
                            peer = %node,
                            previos,
                            "the peer answers again: its failures in a row are forgotten"
                        );
                    }
                    Noted::Answered(_) => {}
                }
                // A failure with a kind goes on to whoever asked this node with the name of
                // the peer that said it: it is of that peer, and not of this node.
                let passed_on =
                    serde_json::from_str::<serde_json::Value>(&response.body).map(|value| {
                        match noted {
                            // (a refusal that came with its own status has no kind and
                            // goes on as it came)
                            Noted::Busy(_) | Noted::Nothing(_) | Noted::Refused => {
                                said_by(value, node.as_str())
                            }
                            Noted::Failed(_) | Noted::Answered(_) => value,
                        }
                    });
                match passed_on {
                    Ok(value) if unscored => (response.status, value),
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
                        &format!("the peer returned a body that is not JSON: {error}"),
                    ),
                }
            }
            // The peer serves TLS and **this** node is not configured to verify it. The peer is
            // healthy: nothing is counted against it, and the reply says what to configure.
            Err(error @ mesh_worker_net::backend::BackendError::Config(_)) => {
                warn!(node = %self.node_id, peer = %node, %error, "reenvío rechazado por configuración");
                error_body(
                    502,
                    &format!("the request could not be forwarded to {node}: {error}"),
                )
            }
            Err(error) => {
                let fallos = self.reliability.registrar_fallo(node.as_str());
                warn!(
                    node = %self.node_id,
                    peer = %node,
                    fallos,
                    umbral = self.reliability.umbral(),
                    %error,
                    "the forward failed"
                );
                error_body(
                    502,
                    &format!("the request could not be forwarded to {node}: {error}"),
                )
            }
        }
    }

    /// Añade la letra pequeña a la respuesta de un par: quién la trajo y cuánto tardó.
    pub(super) fn annotate(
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
    pub(super) async fn forward_remotely(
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
    pub(super) async fn skill_moe_forward(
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

        let (status, mut value) =
            last_failure.unwrap_or_else(|| error_body(502, "no specialist was left to ask"));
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
    pub(super) fn agregar_por_longitud(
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
            return error_body(502, "no specialist returned an answer that can be used");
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
    pub(super) fn agregar_por_voto(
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
            return error_body(502, "no specialist returned an answer that can be used");
        };
        // El consenso manda si decidió; el recuento es el respaldo.
        let Some(ganador) = elegido_por_consenso.or_else(|| indices.first().copied()) else {
            return error_body(502, "no specialist returned an answer that can be used");
        };
        let Some((_, status, value)) = recogidas.iter().find(|(index, ..)| *index == ganador)
        else {
            return error_body(
                502,
                "the winner of the vote is not among the answers gathered",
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
    pub(super) fn agregar_por_calidad(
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
            return error_body(502, "no specialist returned an answer that can be used");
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
    pub(super) async fn replicated_forward(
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
    pub(super) fn cancel_remotes(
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
    pub(super) fn dispatch_cancels(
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
                        debug!(peer = %peer, "the peer took the cancellation");
                    }
                    Ok(response) => {
                        debug!(
                            peer = %peer,
                            status = response.status,
                            "the peer refused the cancellation"
                        );
                    }
                    Err(error) => {
                        debug!(peer = %peer, %error, "could not cancel at the peer");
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
    pub(super) fn cancel_losers(&self, losers: Vec<(usize, ForwardFuture<'_>)>) -> u64 {
        let count = losers.len() as u64;
        drop(losers);
        if count > 0 {
            self.hedges_cancelled
                .fetch_add(count, std::sync::atomic::Ordering::Relaxed);
            debug!(
                cancelled = count,
                "replicated read: the losing requests were closed"
            );
        }
        count
    }

    /// Construye `http://host:puerto` del ingress de un par a partir del registro.
    pub(super) fn peer_ingress_url(&self, node: &NodeId) -> Option<String> {
        // The one node, not a copy of every node the registry holds to find it in: this is
        // asked for every cell of another machine, every round, and for every cancel.
        let found = self.registry.get(node.as_str()).ok()??;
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
    pub(super) async fn confirmar_par(
        &self,
        selection: &mesh_router::ExpertSelection,
    ) -> Result<(), String> {
        let Some(node) = selection.node.as_ref() else {
            return Err("the router returned a remote expert without a node".to_owned());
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
                self.reliability.registrar_sondeo(node.as_str());
                Ok(())
            }
            Ok(response) => Err(format!("el par {node} respondió {}", response.status)),
            // This node cannot verify the peer's TLS: the peer did nothing wrong, and nothing is
            // counted against it.
            Err(error @ mesh_worker_net::backend::BackendError::Config(_)) => {
                Err(format!("the peer {node} cannot be probed: {error}"))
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
    pub(super) async fn buscar_otro_experto(
        &self,
        query: &mesh_router::Query,
        ya_probados: &[mesh_router::ExpertSelection],
    ) -> Option<mesh_router::ExpertSelection> {
        let candidatos = self.route_past_the_set_aside(
            query,
            &self.build_registry(),
            self.replicated_read_fanout,
        );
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
    pub(super) fn sin_par_verificado(
        &self,
        model_id: &str,
        motivo: &str,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let mut body = error_body(
            502,
            &format!(
                "no peer confirmed it is alive for the model `{model_id}`: {motivo}. What a peer announces is a claim, not a proof; its `{HEALTH_PATH}` was checked before forwarding and it did not answer"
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
