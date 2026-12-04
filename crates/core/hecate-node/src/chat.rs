//! The front door of the tissue: an OpenAI-compatible chat API.
//!
//! # The defect it closes
//!
//! The tissue had no way in and no way out of its own. A node answered `POST /v1/completions`
//! with a dialect only HECATE speaks, so nothing that already exists —an editor, a chat client,
//! an SDK— could call it, and "calling the tissue" meant writing a client for one node. An
//! organism that cannot be asked a question as one organism is, from outside, a set of processes.
//!
//! # What this module is
//!
//! Three things every client of a language model already knows how to use:
//!
//! * `POST /v1/chat/completions` — a conversation in, an answer out, in the shape the OpenAI API
//!   made a de facto standard. **Any node** serves it, and the node decides which cells answer:
//!   the caller names the tissue, not a machine.
//! * `GET /v1/models` — what the tissue can be asked for: itself (`hecate`) and every model a
//!   reachable cell serves.
//! * `stream: true` — the answer as server-sent events.
//!
//! The functions here are pure: they translate bodies. The sockets and the routing stay in
//! `ingress.rs`, and that is what lets every rule below be tested without starting a node.
//!
//! # The model name is how the caller chooses between the tissue and a cell
//!
//! `"model": "hecate"` (or no model at all) asks **the tissue**: the node is free to route, to
//! recruit several cells and to compose. Any other name asks for **that model**, wherever it
//! lives, and the node does not substitute another one: swapping models behind the caller's back
//! would be disobeying it.
//!
//! # What the streaming is, said plainly
//!
//! When **one cell of this node** generates the answer and nothing can take that answer's
//! place —the caller named its model, the tissue has one cell, or a tissue of several put the
//! question to one cell of this node with no cell waiting in reserve— every piece is sent when
//! the engine writes it, and `hecate.incremental` says `true`. When several cells propose,
//! their answers are compared whole before one is returned, and when another cell serves the
//! request its answer arrives whole: the caller then gets the same framing with the finished
//! answer in one piece, and `hecate.incremental` says `false`, so that nobody measures a
//! latency this endpoint did not have for that request.
//!
//! When the tissue asks one cell of this node and its answer **may still be replaced** (a
//! reserve waits for it to fail or to doubt), what it writes is sent as it is written in
//! events with an empty `delta`, under `hecate.writing`: `cell`, `attempt`, `piece` (its
//! number, from 0) and `text`. It is not the answer. A client of the standard API adds up
//! deltas and cannot give one back, so it is sent none until the answer is taken, whole; a
//! client that reads `hecate.writing` can show the text and put the answer in its place.

use serde_json::{Value, json};

/// Path of the chat endpoint.
pub const CHAT_PATH: &str = "/v1/chat/completions";

/// Path of the model listing.
pub const MODELS_PATH: &str = "/v1/models";

/// The name under which the whole tissue is asked, instead of one model.
pub const TISSUE_MODEL: &str = "hecate";

/// A chat request, reduced to what the node needs to serve it.
#[derive(Debug, Clone, PartialEq)]
pub struct ChatRequest {
    /// The conversation rendered as one prompt.
    pub prompt: String,
    /// The model the caller named, or `None` when it asked the tissue.
    pub model_id: Option<String>,
    /// Upper bound of new tokens, if the caller gave one.
    pub max_tokens: Option<u32>,
    /// Whether the caller wants server-sent events.
    pub stream: bool,
    /// The images of the conversation, each as the URL the caller gave (`data:` or an address).
    pub images: Vec<String>,
    /// The sampling temperature asked for (`temperature`). `None`: the cells answer greedily.
    pub temperature: Option<f64>,
    /// The seed of the sampling (`seed`).
    pub seed: Option<u64>,
    /// The kind of answer asked for when it is not text (`"modalities": ["mask"]`): `mask`,
    /// `vector` or `action`. `None` for an answer in words.
    pub wants: Option<String>,
    /// Whether the cells are to work the question out before answering (`reasoning_effort`).
    pub work: bool,
    /// The conversation the request belongs to: the standard's `user`, when the caller sends it.
    pub session: Option<String>,
    /// The texts at which the answer is cut: the standard's `stop`, one text or a list.
    pub stop: Vec<String>,
    /// The standard's `logprobs`, when the caller wrote it. `Some(false)`: it said it reads no
    /// probabilities, and a model asked by name need not be asked for them. Absent, as most
    /// clients leave it, nothing changes.
    pub confidence: Option<bool>,
}

/// Whether a `reasoning_effort` asks the cells to work the question out.
///
/// It is the parameter the standard API already has for this. Absent, `none` and `minimal` are
/// "answer directly"; anything else —`low`, `medium`, `high`— is "work it out". The cells here
/// have one way of working a question out, so the three are the same request.
#[must_use]
pub fn asks_to_work(effort: Option<&str>) -> bool {
    effort.is_some_and(|effort| {
        let effort = effort.trim().to_ascii_lowercase();
        !effort.is_empty() && effort != "none" && effort != "minimal"
    })
}

/// Whether a model name means "the tissue decides".
#[must_use]
pub fn asks_the_tissue(model: &str) -> bool {
    let model = model.trim();
    model.is_empty() || model.eq_ignore_ascii_case(TISSUE_MODEL) || model == "auto"
}

/// Reads one message's `content`: its text, and the images it carries.
///
/// The standard allows a string or a list of typed parts. Text parts are joined; an `image_url`
/// part is kept as the URL it carries, for a cell that reads images. A part of any other type is
/// refused **by name**, because dropping it in silence and answering about the rest would be
/// answering a different question.
fn content_of(content: &Value, images: &mut Vec<String>) -> Result<String, String> {
    match content {
        Value::Null => Ok(String::new()),
        Value::String(text) => Ok(text.clone()),
        Value::Array(parts) => {
            let mut pieces: Vec<&str> = Vec::new();
            for part in parts {
                let kind = part.get("type").and_then(Value::as_str).unwrap_or("");
                match kind {
                    "text" => {
                        let Some(text) = part.get("text").and_then(Value::as_str) else {
                            return Err("a `text` content part has no `text` string".to_owned());
                        };
                        pieces.push(text);
                    }
                    "image_url" => {
                        // `{"image_url": {"url": "…"}}` is the standard; a bare string is accepted
                        // because some clients send it.
                        let url = part
                            .pointer("/image_url/url")
                            .or_else(|| part.get("image_url"))
                            .and_then(Value::as_str)
                            .filter(|url| !url.trim().is_empty());
                        let Some(url) = url else {
                            return Err("an `image_url` content part has no `url`".to_owned());
                        };
                        images.push(url.to_owned());
                    }
                    other => {
                        return Err(format!(
                            "a content part of type `{other}` cannot be served yet: no cell of \
                             this tissue declares that it reads it"
                        ));
                    }
                }
            }
            Ok(pieces.join("\n"))
        }
        other => Err(format!(
            "`content` has to be a string or a list of parts, not {other}"
        )),
    }
}

/// Renders a conversation as the single prompt a cell receives.
///
/// One user message travels **verbatim**: it is the overwhelmingly common case, and wrapping it
/// in a transcript would change what every cell is asked and therefore every measurement taken
/// through this door. A longer conversation becomes a transcript that ends with the turn the
/// model has to take.
fn render(messages: &[(String, String)]) -> String {
    if let [(role, text)] = messages
        && role == "user"
    {
        return text.clone();
    }
    let mut prompt = String::new();
    for (role, text) in messages {
        let speaker = match role.as_str() {
            "system" | "developer" => "System",
            "assistant" => "Assistant",
            "tool" => "Tool",
            _ => "User",
        };
        prompt.push_str(speaker);
        prompt.push_str(": ");
        prompt.push_str(text);
        prompt.push_str("\n\n");
    }
    prompt.push_str("Assistant:");
    prompt
}

/// Parses the body of `POST /v1/chat/completions`.
///
/// # Errors
/// A sentence for the caller when the body is not a chat request this node can serve.
pub fn parse(body: &Value) -> Result<ChatRequest, String> {
    let Some(object) = body.as_object() else {
        return Err("the body has to be a JSON object".to_owned());
    };
    let Some(raw) = object.get("messages").and_then(Value::as_array) else {
        return Err("`messages` is required and has to be a list".to_owned());
    };
    let mut messages: Vec<(String, String)> = Vec::with_capacity(raw.len());
    let mut images: Vec<String> = Vec::new();
    for (index, message) in raw.iter().enumerate() {
        let Some(role) = message.get("role").and_then(Value::as_str) else {
            return Err(format!("messages[{index}] has no `role`"));
        };
        let before = images.len();
        let text = content_of(message.get("content").unwrap_or(&Value::Null), &mut images)
            .map_err(|reason| format!("messages[{index}]: {reason}"))?;
        if text.trim().is_empty() && images.len() == before {
            // An assistant turn that only called a tool has no text. It adds nothing to a prompt.
            continue;
        }
        messages.push((role.to_owned(), text));
    }
    if messages.is_empty() {
        return Err("`messages` carries no text to answer".to_owned());
    }

    let model_id = object
        .get("model")
        .and_then(Value::as_str)
        .filter(|model| !asks_the_tissue(model))
        .map(|model| model.trim().to_owned());
    // `max_completion_tokens` is the current name and `max_tokens` the one most clients still
    // send. A value beyond `u32` is clamped: the node applies its own ceiling afterwards.
    let max_tokens = object
        .get("max_completion_tokens")
        .or_else(|| object.get("max_tokens"))
        .and_then(Value::as_u64)
        .map(|tokens| u32::try_from(tokens).unwrap_or(u32::MAX));
    let stream = object
        .get("stream")
        .and_then(Value::as_bool)
        .unwrap_or(false);

    // `modalities` is the standard's name for the kinds of output a caller asks for. `text` is
    // what every request asks for; one other kind asks the tissue for the cell that produces it.
    let mut wants: Option<String> = None;
    if let Some(asked) = object.get("modalities").filter(|value| !value.is_null()) {
        let Some(kinds) = asked.as_array() else {
            return Err("`modalities` has to be a list of kinds of answer".to_owned());
        };
        for kind in kinds {
            let Some(kind) = kind.as_str() else {
                return Err("`modalities` has to be a list of names".to_owned());
            };
            let Some(kind) = mesh_router::tissue::parse_wanted(kind)
                .map_err(|why| format!("`modalities`: {why}"))?
            else {
                continue;
            };
            if wants.as_ref().is_some_and(|already| *already != kind) {
                return Err(
                    "`modalities` asks for more than one kind of answer besides text: ask once \
                     for each"
                        .to_owned(),
                );
            }
            wants = Some(kind);
        }
    }

    Ok(ChatRequest {
        stop: match object.get("stop") {
            Some(Value::String(one)) => vec![one.clone()],
            Some(Value::Array(several)) => several
                .iter()
                .filter_map(Value::as_str)
                .map(str::to_owned)
                .collect(),
            _ => Vec::new(),
        },
        session: object
            .get("user")
            .and_then(Value::as_str)
            .map(str::trim)
            .filter(|user| !user.is_empty())
            .map(str::to_owned),
        wants,
        confidence: object.get("logprobs").and_then(Value::as_bool),
        temperature: object.get("temperature").and_then(Value::as_f64),
        seed: object.get("seed").and_then(Value::as_u64),
        prompt: render(&messages),
        model_id,
        max_tokens,
        stream,
        images,
        work: asks_to_work(object.get("reasoning_effort").and_then(Value::as_str)),
    })
}

/// Wraps what the node answered in the standard chat shape.
///
/// Everything HECATE says about **how** the answer was produced —which cell served it, whether it
/// was forwarded, how many were recruited, the quality note— travels under `hecate`, untouched.
/// A standard client ignores the key; an operator reads in it what the tissue did.
///
/// `usage` is not published: the node knows how many tokens were generated and reports them under
/// `hecate.tokens`, but it does not count the prompt's, and a `prompt_tokens: 0` would be a
/// measurement nobody made.
#[must_use]
pub fn completion(answer: &Value, asked_model: &str, id: &str, created: u64) -> Value {
    let text = answer.get("text").and_then(Value::as_str).unwrap_or("");
    let model = answer
        .get("model_id")
        .and_then(Value::as_str)
        .unwrap_or(asked_model);
    let mut details = answer.clone();
    if let Some(map) = details.as_object_mut() {
        // The text is the message; carrying it twice doubles the body for nothing.
        map.remove("text");
        map.insert("asked_for".to_owned(), json!(asked_model));
    }
    json!({
        "id": id,
        "object": "chat.completion",
        "created": created,
        "model": model,
        "choices": [{
            "index": 0,
            "message": { "role": "assistant", "content": text },
            "finish_reason": "stop",
        }],
        "hecate": details,
    })
}

/// Translates the node's error body into the standard one.
///
/// The standard nests `message`, `type` and `code` under `error`; clients read `error.message`
/// and branch on the HTTP status. The node's own status is kept as `code`.
#[must_use]
pub fn error(status: u16, answer: &Value) -> Value {
    let message = answer
        .pointer("/error/message")
        .and_then(Value::as_str)
        .unwrap_or("the node could not serve the request");
    let kind = if (400..500).contains(&status) {
        "invalid_request_error"
    } else {
        "server_error"
    };
    let mut translated = json!({ "error": { "message": message, "type": kind, "code": status } });
    // What the node said the failure was (`error.kind`) is kept beside the standard fields:
    // a node that asked another reads it, a client of the standard does not look at it.
    if let (Some(said), Some(error)) = (
        answer.pointer("/error/kind").cloned(),
        translated.get_mut("error").and_then(Value::as_object_mut),
    ) {
        error.insert("kind".to_owned(), said);
    }
    translated
}

/// Serializes a finished chat completion as server-sent events.
///
/// Two chunks and the terminator: the first carries the role and the whole text, the second
/// closes the choice and carries the `hecate` details. See the module note on what this
/// streaming is and is not.
#[must_use]
pub fn events(finished: &Value) -> String {
    let text = finished
        .pointer("/choices/0/message/content")
        .and_then(Value::as_str)
        .unwrap_or("");
    let head = |delta: Value, finish: Value| {
        json!({
            "id": finished.get("id").cloned().unwrap_or(Value::Null),
            "object": "chat.completion.chunk",
            "created": finished.get("created").cloned().unwrap_or(Value::Null),
            "model": finished.get("model").cloned().unwrap_or(Value::Null),
            "choices": [{ "index": 0, "delta": delta, "finish_reason": finish }],
        })
    };
    let first = head(json!({ "role": "assistant", "content": text }), Value::Null);
    let mut last = head(json!({}), json!("stop"));
    if let Some(map) = last.as_object_mut() {
        let mut details = finished.get("hecate").cloned().unwrap_or_else(|| json!({}));
        if let Some(inner) = details.as_object_mut() {
            inner.insert("incremental".to_owned(), json!(false));
        }
        map.insert("hecate".to_owned(), details);
    }
    format!("data: {first}\n\ndata: {last}\n\ndata: [DONE]\n\n")
}

/// The body of `GET /v1/models`.
///
/// `cells` is `(model, node)` for every cell this node can reach, itself included. The tissue is
/// listed first under [`TISSUE_MODEL`]; each model appears once, with the nodes that serve it,
/// because the caller chooses a model and the tissue chooses the node.
#[must_use]
pub fn models(cells: &[(String, String)], created: u64) -> Value {
    let mut data = vec![json!({
        "id": TISSUE_MODEL,
        "object": "model",
        "created": created,
        "owned_by": "hecate",
        "description": "the tissue: the node routes, recruits and composes across its cells",
        "cells": cells.len(),
    })];
    let mut seen: Vec<&str> = Vec::new();
    for (model, _) in cells {
        if seen.contains(&model.as_str()) {
            continue;
        }
        seen.push(model);
        let nodes: Vec<&str> = cells
            .iter()
            .filter(|(other, _)| other == model)
            .map(|(_, node)| node.as_str())
            .collect();
        data.push(json!({
            "id": model,
            "object": "model",
            "created": created,
            "owned_by": "hecate",
            "served_by": nodes,
        }));
    }
    json!({ "object": "list", "data": data })
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[test]
    fn one_user_message_travels_verbatim() {
        let body =
            json!({ "model": "hecate", "messages": [{ "role": "user", "content": "2+2?" }] });
        let request = parse(&body).expect("a chat request");
        assert_eq!(request.prompt, "2+2?");
        assert_eq!(
            request.model_id, None,
            "`hecate` asks the tissue, not a model"
        );
        assert!(!request.stream);
    }

    #[test]
    fn where_to_stop_and_which_conversation_it_is_are_read_from_the_standard_fields() {
        let ask = |extra: Value| {
            let mut body = json!({
                "model": "hecate",
                "messages": [{ "role": "user", "content": "One line, please." }],
            });
            for (key, value) in extra.as_object().expect("an object") {
                body[key.as_str()] = value.clone();
            }
            parse(&body).expect("a request")
        };
        assert_eq!(
            ask(json!({ "stop": "
" }))
            .stop,
            ["
"]
        );
        assert_eq!(
            ask(json!({ "stop": ["
", "END"] }))
            .stop,
            [
                "
", "END"
            ]
        );
        assert!(
            ask(json!({})).stop.is_empty(),
            "nobody asked to stop anywhere"
        );
        assert_eq!(
            ask(json!({ "user": " chat-7 " })).session.as_deref(),
            Some("chat-7")
        );
        assert_eq!(ask(json!({ "user": "" })).session, None);
    }

    #[test]
    fn a_conversation_becomes_a_transcript_that_ends_on_the_models_turn() {
        let body = json!({
            "model": "qwen2.5-3b",
            "max_tokens": 40,
            "stream": true,
            "messages": [
                { "role": "system", "content": "Be brief." },
                { "role": "user", "content": [{ "type": "text", "text": "Hi" }] },
                { "role": "assistant", "content": "Hello." },
                { "role": "user", "content": "And now?" },
            ],
        });
        let request = parse(&body).expect("a chat request");
        assert_eq!(
            request.prompt,
            "System: Be brief.\n\nUser: Hi\n\nAssistant: Hello.\n\nUser: And now?\n\nAssistant:"
        );
        assert_eq!(request.model_id.as_deref(), Some("qwen2.5-3b"));
        assert_eq!(request.max_tokens, Some(40));
        assert!(request.stream);
    }

    #[test]
    fn a_reasoning_effort_asks_the_cells_to_work_the_question_out() {
        for (effort, work) in [
            (Some("medium"), true),
            (Some("high"), true),
            (Some(" Low "), true),
            (Some("none"), false),
            (Some("minimal"), false),
            (Some(""), false),
            (None, false),
        ] {
            assert_eq!(asks_to_work(effort), work, "{effort:?}");
        }
        let body = json!({
            "reasoning_effort": "medium",
            "messages": [{ "role": "user", "content": "17 + 25?" }],
        });
        assert!(parse(&body).expect("request").work);
    }

    #[test]
    fn the_current_name_of_the_token_bound_wins_and_a_huge_value_is_clamped() {
        let body = json!({
            "max_tokens": 5,
            "max_completion_tokens": 9_000_000_000_u64,
            "messages": [{ "role": "user", "content": "x" }],
        });
        assert_eq!(parse(&body).expect("request").max_tokens, Some(u32::MAX));
    }

    #[test]
    fn an_image_travels_with_the_question_and_an_unknown_part_is_refused_by_name() {
        let body = json!({ "messages": [{ "role": "user", "content": [
            { "type": "text", "text": "what is this?" },
            { "type": "image_url", "image_url": { "url": "data:image/png;base64,AAAA" } },
        ] }] });
        let request = parse(&body).expect("a question about an image");
        assert_eq!(request.prompt, "what is this?");
        assert_eq!(
            request.images,
            vec!["data:image/png;base64,AAAA".to_owned()]
        );

        // A turn that is only an image is still a turn.
        let only = json!({ "messages": [{ "role": "user", "content": [
            { "type": "image_url", "image_url": "https://example.com/a.png" },
        ] }] });
        assert_eq!(parse(&only).expect("an image alone").images.len(), 1);

        // The kind of answer wanted, in the standard's own field.
        let asks = |kinds: Value| {
            parse(&json!({ "modalities": kinds, "messages": [{ "role": "user", "content": "x" }] }))
        };
        assert_eq!(request.wants, None, "nobody asked for anything but words");
        assert_eq!(
            (request.temperature, request.seed),
            (None, None),
            "greedy unless asked"
        );
        let sampled = parse(&json!({
            "temperature": 0.7, "seed": 11,
            "messages": [{ "role": "user", "content": "x" }],
        }))
        .expect("a sampled request");
        assert_eq!((sampled.temperature, sampled.seed), (Some(0.7), Some(11)));
        assert_eq!(asks(json!(["text"])).expect("text").wants, None);
        assert_eq!(
            asks(json!(["mask"])).expect("a mask").wants.as_deref(),
            Some("mask")
        );
        assert_eq!(
            asks(json!(["text", "Vector"]))
                .expect("text and a vector")
                .wants
                .as_deref(),
            Some("vector")
        );
        assert_eq!(asks(Value::Null).expect("null is absent").wants, None);
        assert!(
            asks(json!(["mask", "vector"])).is_err(),
            "one kind at a time"
        );
        assert!(asks(json!(["hologram"])).is_err(), "a kind nobody knows");
        assert!(asks(json!("mask")).is_err(), "a list is expected");

        let audio = json!({ "messages": [{ "role": "user", "content": [
            { "type": "input_audio", "input_audio": { "data": "AAAA" } },
        ] }] });
        let reason = parse(&audio).expect_err("no cell reads audio");
        assert!(reason.contains("input_audio"), "{reason}");
        assert!(reason.contains("messages[0]"), "{reason}");
        assert!(
            parse(&json!({ "messages": [{ "role": "user", "content": [
            { "type": "image_url" } ] }] }))
            .is_err()
        );
    }

    #[test]
    fn a_body_without_text_to_answer_is_refused() {
        for body in [
            json!([]),
            json!({}),
            json!({ "messages": [] }),
            json!({ "messages": [{ "role": "user", "content": "   " }] }),
            json!({ "messages": [{ "content": "no role" }] }),
        ] {
            assert!(parse(&body).is_err(), "{body} has nothing to answer");
        }
    }

    #[test]
    fn the_answer_keeps_what_the_tissue_did_under_its_own_key() {
        let answer = json!({
            "text": "4", "model_id": "llama-3.2-3b", "served_by": "cell-b", "tokens": 1,
            "forwarded": true,
        });
        let wrapped = completion(&answer, TISSUE_MODEL, "chatcmpl-1", 7);
        assert_eq!(wrapped["choices"][0]["message"]["content"], json!("4"));
        assert_eq!(wrapped["choices"][0]["message"]["role"], json!("assistant"));
        assert_eq!(
            wrapped["model"],
            json!("llama-3.2-3b"),
            "the model that answered"
        );
        assert_eq!(wrapped["hecate"]["served_by"], json!("cell-b"));
        assert_eq!(wrapped["hecate"]["asked_for"], json!(TISSUE_MODEL));
        assert!(
            wrapped["hecate"].get("text").is_none(),
            "the text travels once"
        );
        assert!(
            wrapped.get("usage").is_none(),
            "no token count nobody measured"
        );
    }

    #[test]
    fn the_events_carry_the_text_then_close_and_say_they_are_not_incremental() {
        let answer = json!({ "text": "hola", "model_id": "m", "served_by": "a" });
        let stream = events(&completion(&answer, "m", "chatcmpl-9", 3));
        let frames: Vec<&str> = stream.split("\n\n").filter(|f| !f.is_empty()).collect();
        assert_eq!(frames.len(), 3, "{stream}");
        assert_eq!(frames[2], "data: [DONE]");
        let first: Value = serde_json::from_str(frames[0].trim_start_matches("data: ")).unwrap();
        let last: Value = serde_json::from_str(frames[1].trim_start_matches("data: ")).unwrap();
        assert_eq!(first["object"], json!("chat.completion.chunk"));
        assert_eq!(first["choices"][0]["delta"]["content"], json!("hola"));
        assert!(first["choices"][0]["finish_reason"].is_null());
        assert_eq!(last["choices"][0]["finish_reason"], json!("stop"));
        assert_eq!(last["hecate"]["incremental"], json!(false));
        assert_eq!(last["hecate"]["served_by"], json!("a"));
    }

    #[test]
    fn an_error_takes_the_standard_shape_and_keeps_the_status() {
        let node = json!({ "error": { "status": 503, "message": "ingress saturado" } });
        let translated = error(503, &node);
        assert_eq!(translated["error"]["message"], json!("ingress saturado"));
        assert_eq!(translated["error"]["type"], json!("server_error"));
        assert_eq!(translated["error"]["code"], json!(503));
        assert!(translated["error"].get("kind").is_none());
        assert_eq!(
            error(400, &json!({}))["error"]["type"],
            json!("invalid_request_error")
        );
        // What the node said the failure was travels beside the standard fields.
        let node = json!({ "error": { "status": 502, "message": "x", "kind": "wrote_nothing" } });
        let translated = error(502, &node);
        assert_eq!(translated["error"]["kind"], json!("wrote_nothing"));
        assert_eq!(translated["error"]["type"], json!("server_error"));
        assert_eq!(translated["error"]["code"], json!(502));
    }

    #[test]
    fn the_listing_names_the_tissue_first_and_each_model_once_with_its_nodes() {
        let cells = vec![
            ("llama-3.2-3b".to_owned(), "laptop".to_owned()),
            ("qwen2.5-3b".to_owned(), "jetson".to_owned()),
            ("llama-3.2-3b".to_owned(), "jetson".to_owned()),
        ];
        let listing = models(&cells, 1);
        let data = listing["data"].as_array().expect("a list");
        assert_eq!(data.len(), 3);
        assert_eq!(data[0]["id"], json!(TISSUE_MODEL));
        assert_eq!(data[0]["cells"], json!(3));
        assert_eq!(data[1]["id"], json!("llama-3.2-3b"));
        assert_eq!(data[1]["served_by"], json!(["laptop", "jetson"]));
        assert_eq!(data[2]["served_by"], json!(["jetson"]));
    }
}
