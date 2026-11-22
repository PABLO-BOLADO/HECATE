//! What happens to an answer after it was given: its score, the review by another cell and the
//! state the cell publishes on the bus.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed. The judge runs off the request
//! path (`evaluar_sin_bloquear`), an answer below the review threshold is sent to a reviewer
//! chosen among the peers (`revisar_capa5`, `enviar_revision`, `elegir_revisor`), the score is
//! written into the reply (`anotar_calidad`) and the bus is told (`sincronizar_bus`).

use super::{
    Arc, COMPLETIONS_PATH, Endpoint, IngressState, LibroDeRevision, NodeId, PromptRequest, debug,
    nota_de_esta_peticion, post_json, recordar_nota, recortar_prompt, resolve_skill,
    version_que_exige,
};

impl IngressState {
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
    pub(super) async fn evaluar_sin_bloquear(&self, prompt: &str, texto: &str) -> f32 {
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
    pub(super) fn revisar_capa5(
        &self,
        identidad: &str,
        prompt: &str,
        status: u16,
        value: &serde_json::Value,
    ) {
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
    pub(super) fn enviar_revision(&self, revisor: &str, pregunta: &str) {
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
    pub(super) fn elegir_revisor(&self, identidad: &str) -> Option<String> {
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
    pub(super) async fn anotar_calidad(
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
    pub(super) fn sincronizar_bus(&self, prompt: &str) {
        // Interruptor del A/B (R3, R48). Sin él no se puede medir el coste de la coordinación en la
        // misma sesión: haría falta compilar dos binarios y comparar entre compilaciones, que es
        // exactamente lo que R3 prohíbe. Con él, las dos variantes se intercalan petición a
        // petición sobre el mismo proceso.
        //
        // Por omisión **encendido**: un flag apagado por defecto convertiría el cableado en una
        // declaración, que es el fallo que R83 corrige (ADR 0112 §4).
        // Read once: the environment does not change under a running node, and this is on
        // the path of every request.
        static BUS_OFF: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
        if *BUS_OFF.get_or_init(|| std::env::var("HECATE_BUS").is_ok_and(|v| v == "0")) {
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
}
