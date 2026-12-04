//! The chat door: `/v1/chat/completions` and `/v1/completions` as the standard clients speak
//! them, answered by the same paths as the door of the node itself.
//!
//! Moved out of `ingress.rs` as it was; nothing in it changed. A chat request is read into the
//! node's own request, answered whole (`chat_answer`) or as a stream of events (`chat_stream`),
//! and written back in the shape those clients expect.

use super::{
    Arc, AsyncWrite, AsyncWriteExt, ExamenDeLaPeticion, HttpRequest, IngressError, IngressState,
    PromptRequest, VERSION_DEL_PROTOCOLO, completar_y_registrar, error_body, examinar_peticion,
    next_request_sequence, reason_phrase, warn, write_body, write_json,
};

/// Seconds since the Unix epoch, for the `created` field of the chat API.
pub(super) fn unix_seconds() -> u64 {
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
pub(super) struct ChatAsked {
    /// The request as the node serves it.
    pub(super) parsed: PromptRequest,
    /// The model the caller named, or the tissue.
    pub(super) asked: String,
    /// The cells are asked to work the question out; the message is their conclusion.
    pub(super) work: bool,
    /// The caller reads server-sent events.
    pub(super) stream: bool,
}

/// Reads a chat request. The error is the status and the body to answer with.
pub(super) fn chat_request(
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
        stop: chat.stop,
        session: chat.session,
        images: chat.images,
        wants: chat.wants,
        temperature: chat.temperature,
        seed: chat.seed,
        confidence: chat.confidence,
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
pub(super) async fn chat_answer(
    chat: ChatAsked,
    state: &Arc<IngressState>,
) -> (u16, serde_json::Value, bool) {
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

/// The head of a stream of events.
const STREAM_HEAD: &[u8] = b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\n\
                             Cache-Control: no-cache\r\nConnection: close\r\n\r\n";

/// Serves a chat request whose caller reads a stream: every piece the engine writes is sent
/// when it is written. Returns the status that was answered.
///
/// # What is streamed, and what is not
///
/// The pieces come from **one cell of this node generating for this request**. That is the case
/// when the caller names the model of this cell, when the tissue has one cell, and when a
/// tissue of several puts the question to one cell of this node and nothing can take that
/// answer's place (no cell waits in reserve). When several cells propose, their answers are
/// compared whole before one is returned, and nothing can be sent before that; when another
/// cell serves the request, its answer arrives whole. In both cases the caller gets the answer
/// in one piece and `hecate.incremental` says `false`. It says `true` only when the pieces
/// were sent as written.
///
/// When the tissue asks one cell of this node and its answer may still be replaced —a
/// reserve waits for it to fail or to doubt—, what the cell writes is sent as it is written
/// under `hecate.writing` (the cell, the attempt, the number of the piece, its text), in
/// events with an empty `delta`: **it is not the answer**, which still arrives whole. A
/// client of the standard API sees none of it; one that knows it can show the writing and
/// put the answer in its place.
///
/// Pieces that were sent as the answer and are not the start of what the node answers end
/// the stream as an error: a caller cannot give a piece back, and is not told that all went
/// well with a text in its hands that is not the answer.
///
/// What a tissue of several cells does send while it works is **what it is doing**: an event
/// when cells are asked, one when each answers, one when a cell composes. They are events of
/// the same shape with an empty `delta` and the step under `hecate.progress`, so a client that
/// reads only the text sees none of it and its connection is not silent for the whole of the
/// tissue's work. They are not the answer and say nothing of what it will be.
///
/// # Errors
/// If the socket does not take what is written.
pub(super) async fn chat_stream<S>(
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
    let (progress, mut steps) = tokio::sync::mpsc::unbounded_channel::<serde_json::Value>();
    parsed.progress = Some(progress);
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

    let step = |mut what: serde_json::Value| {
        // What a cell writes that may still be replaced is not a step of the tissue's work:
        // it has a name of its own, so that a client that shows steps does not print it.
        let hecate = match what.get_mut("writing").map(serde_json::Value::take) {
            Some(writing) => serde_json::json!({ "writing": writing }),
            None => serde_json::json!({ "progress": what }),
        };
        let event = serde_json::json!({
            "id": id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": asked,
            "choices": [{ "index": 0, "delta": {}, "finish_reason": null }],
            "hecate": hecate,
        });
        format!("data: {event}\n\n")
    };

    let mut sent = String::new();
    // Whether the head of the stream is written: after it, whatever happens is an event.
    let mut opened = false;
    let mut steps_open = true;
    let mut serving = Box::pin(completar_y_registrar(parsed, state));
    let (status, answer) = loop {
        tokio::select! {
            biased;
            what = steps.recv(), if steps_open => {
                let Some(what) = what else {
                    steps_open = false;
                    continue;
                };
                if !opened {
                    stream.write_all(STREAM_HEAD).await?;
                    stream
                        .write_all(chunk(serde_json::json!({ "role": "assistant" })).as_bytes())
                        .await?;
                    opened = true;
                }
                stream.write_all(step(what).as_bytes()).await?;
                stream.flush().await?;
            }
            piece = arriving.recv() => {
                let Some(piece) = piece else {
                    // Every sender is gone: the request is over, its result is next.
                    break (&mut serving).await;
                };
                if !opened {
                    stream.write_all(STREAM_HEAD).await?;
                    stream
                        .write_all(chunk(serde_json::json!({ "role": "assistant" })).as_bytes())
                        .await?;
                    opened = true;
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
    // The steps the tissue took while the result was being put together: the last cell to
    // answer says so in the same instant the answer is ready.
    while let Ok(what) = steps.try_recv() {
        if !opened {
            stream.write_all(STREAM_HEAD).await?;
            stream
                .write_all(chunk(serde_json::json!({ "role": "assistant" })).as_bytes())
                .await?;
            opened = true;
        }
        stream.write_all(step(what).as_bytes()).await?;
    }
    // What was written while the result was being put together. Only what was sent counts
    // as sent: an answer short enough to be whole before any piece of it was read left its
    // pieces here, they were counted and never written, and the caller got a stream with no
    // head and no words (found by an outside reviewer, report 23.51). With nothing sent the
    // answer goes whole, below.
    while let Ok(piece) = arriving.try_recv() {
        if sent.is_empty() {
            continue;
        }
        stream
            .write_all(chunk(serde_json::json!({ "content": piece })).as_bytes())
            .await?;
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
        if sent.is_empty() && opened && status == 200 {
            // The steps of the tissue were sent: the head is written, the answer follows it.
            let body = crate::chat::completion(&answer, &asked, &id, created);
            stream
                .write_all(crate::chat::events(&body).as_bytes())
                .await?;
            stream.flush().await?;
            return Ok(200);
        }
        if sent.is_empty() && !opened {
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
        // Not when the two are the same text but for the blanks around it: an engine that
        // trims what it wrote answered what it sent, and there is nothing more to send. Only
        // then: pieces that were all blanks are the start of no answer in particular (an
        // outside reader: with "starts with", blanks sent passed for any answer, and the
        // answer was then never sent).
        if !sent.is_empty() && whole.trim() != sent.trim() {
            // The caller added up pieces that are not the start of the answer and cannot
            // give them back. Closing the stream as if all went well left a wrong text in
            // its hands with nothing said: it is an error, and says what the answer is not.
            warn!(
                node = %state.node_id(),
                "pieces of one cell were sent and the node answers something else: the stream ends as an error"
            );
            let error = crate::chat::error(
                502,
                &serde_json::json!({ "error": { "message":
                    "the text sent so far is not the answer: another answer was taken after pieces of this one were sent",
                } }),
            );
            // No last event: `[DONE]` says a stream ended as it should.
            stream
                .write_all(format!("data: {error}\n\n").as_bytes())
                .await?;
            stream.flush().await?;
            return Ok(502);
        }
    }
    if status != 200 {
        // The head said 200 before the engine failed: the failure is an event, not a status.
        // And the stream ends there, without the last event of one that ended well: a client
        // that takes `[DONE]` for "all of it arrived" was told so after an error (two of
        // three outside readers, each apart; report 23.108).
        let error = crate::chat::error(status, &answer);
        stream
            .write_all(format!("data: {error}\n\n").as_bytes())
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

/// A request to the door between cells that asks for its answer piece by piece
/// (`"stream": true`), as the node serves a stream. `None`: it does not ask for one, or the
/// contract refuses it, and the door answers it whole as it always did, refusal included.
///
/// # Why it exists
///
/// A cell of another node answered whole, always: nothing read a stream from a peer. A
/// tissue asked on one node whose cell for the question lives on another sent its caller
/// nothing until that cell had finished. The node asked now reads the cell's stream and
/// passes it on by the rule it follows for a cell of its own
/// ([`IngressState::written_as_it_is`]). What travels is the stream the chat door writes,
/// its last event carrying everything the whole answer carries but the text.
pub(super) fn completions_stream(request: &HttpRequest) -> Option<ChatAsked> {
    let raw: serde_json::Value = serde_json::from_slice(&request.body).ok()?;
    if raw.get("stream").and_then(serde_json::Value::as_bool) != Some(true) {
        return None;
    }
    // A field this node does not understand is said to whoever sent it (`ignored_fields`, D4),
    // and a stream has nowhere to say it: such a request is answered whole, where it is said.
    match examinar_peticion(&raw) {
        ExamenDeLaPeticion::Servible(ignored) if ignored.is_empty() => {}
        _ => return None,
    }
    let parsed: PromptRequest = serde_json::from_value(raw).ok()?;
    if !parsed.stream {
        return None;
    }
    let asked = parsed
        .model_id
        .clone()
        .unwrap_or_else(|| crate::chat::TISSUE_MODEL.to_owned());
    Some(ChatAsked {
        parsed,
        asked,
        work: false,
        stream: true,
    })
}

/// Atiende `POST /v1/completions`, ya comprobados el método y la ruta.
pub(super) async fn completions(
    request: &HttpRequest,
    state: &Arc<IngressState>,
) -> (u16, serde_json::Value) {
    let crudo: serde_json::Value = match serde_json::from_slice(&request.body) {
        Ok(value) => value,
        Err(error) => {
            return (
                400,
                error_body(400, &format!("the body is not valid JSON: {error}")).1,
            );
        }
    };
    // The contract is examined on the raw body, before it is poured into the struct: the struct
    // would drop what it does not know, and that silence is the defect (D4).
    let ignorados = match examinar_peticion(&crudo) {
        ExamenDeLaPeticion::Servible(ignorados) => ignorados,
        ExamenDeLaPeticion::NoEsUnObjeto => {
            return (400, error_body(400, "the body has to be a JSON object").1);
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
            return (
                400,
                error_body(400, &format!("the body is not valid JSON: {error}")).1,
            );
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
