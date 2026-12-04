//! `hecate-node ask` and `hecate-node tissue`: the tissue from a terminal.
//!
//! # Why the binary carries its own client
//!
//! Until now, asking a running node a question meant writing an HTTP request by hand. The way out
//! of the tissue existed —an endpoint— and nothing came through it without `curl` and the JSON of
//! a dialect. These two subcommands are the shortest path from a prompt to an answer and from
//! "what is out there?" to a list:
//!
//! ```text
//! hecate-node ask --node http://192.168.1.20:8080 "Explain what a mutex is"
//! hecate-node tissue --node http://192.168.1.20:8080
//! hecate-node ask --image photo.png "What is in this picture?"
//! hecate-node ask --image photo.png --want mask "0.5, 0.5"
//! ```
//!
//! `--node` is **any** node of the tissue: the one that receives the question decides which cells
//! answer it. `HECATE_NODE` in the environment saves repeating it.
//!
//! They speak the standard chat API of [`crate::chat`] through the same client the nodes use to
//! reach each other ([`crate::par`]), so a node that serves TLS is reached the same way.

use std::fmt::Write as _;
use std::io::Read;
use std::time::Duration;

use serde_json::{Value, json};

use crate::par::{self, Endpoint};

/// Environment variable with the node to ask when `--node` is not given.
pub const NODE_VARIABLE: &str = "HECATE_NODE";

/// How long `ask` waits for an answer unless `--timeout-s` says otherwise.
///
/// Generous on purpose: a recruited tissue on small hardware answers in tens of seconds, and a
/// client that gives up first leaves the cells computing an answer nobody reads.
pub const DEFAULT_TIMEOUT: Duration = Duration::from_secs(300);

/// What the command line of `ask` asked for.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AskArgs {
    /// Base URL of the node, without a path.
    pub node: String,
    /// The model to ask for, or `None` for the tissue.
    pub model: Option<String>,
    /// Upper bound of new tokens.
    pub max_tokens: Option<u32>,
    /// How long to wait.
    pub timeout: Duration,
    /// Print the whole JSON reply instead of the text.
    pub json: bool,
    /// The token of the tissue, when the node asks for one.
    pub token: Option<String>,
    /// Ask the cells to work the question out before answering (`--think`).
    pub think: bool,
    /// The kind of answer wanted when it is not text (`--want vector`).
    pub want: Option<String>,
    /// Print the answer as it is written instead of when it is finished (`--stream`).
    pub stream: bool,
    /// Files of the pictures the question is about (`--image`, once per picture).
    pub images: Vec<String>,
    /// The prompt. Empty means "read it from standard input".
    pub prompt: String,
}

/// Parses the arguments of `ask`. `fallback_node` is the value of [`NODE_VARIABLE`], if any.
///
/// Everything that is not a flag is the prompt, joined with spaces, so the prompt does not have
/// to be quoted as a single argument.
///
/// # Errors
/// A sentence for the operator when a flag has no value, a number does not parse or no node is
/// named anywhere.
pub fn parse_args(args: &[String], fallback_node: Option<&str>) -> Result<AskArgs, String> {
    let mut node = fallback_node.map(str::to_owned);
    let mut model = None;
    let mut max_tokens = None;
    let mut timeout = DEFAULT_TIMEOUT;
    let mut json = false;
    let mut token = None;
    let mut think = false;
    let mut want = None;
    let mut stream = false;
    let mut images = Vec::new();
    let mut words: Vec<&str> = Vec::new();
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        let mut take = |flag: &str| {
            rest.next()
                .map(String::as_str)
                .ok_or_else(|| format!("{flag} needs a value"))
        };
        match arg.as_str() {
            "--node" => node = Some(take("--node")?.to_owned()),
            "--model" => model = Some(take("--model")?.to_owned()),
            "--token" => token = Some(take("--token")?.to_owned()),
            "--max-tokens" => {
                let raw = take("--max-tokens")?;
                max_tokens =
                    Some(raw.parse::<u32>().map_err(|_| {
                        format!("--max-tokens has to be a whole number, not {raw:?}")
                    })?);
            }
            "--timeout-s" => {
                let raw = take("--timeout-s")?;
                let seconds = raw
                    .parse::<u64>()
                    .ok()
                    .filter(|seconds| *seconds > 0)
                    .ok_or_else(|| {
                        format!("--timeout-s has to be a positive number, not {raw:?}")
                    })?;
                timeout = Duration::from_secs(seconds);
            }
            "--json" => json = true,
            "--think" => think = true,
            "--stream" => stream = true,
            "--image" => images.push(take("--image")?.to_owned()),
            "--want" => {
                want = mesh_router::tissue::parse_wanted(take("--want")?)
                    .map_err(|why| format!("--want: {why}"))?;
            }
            // A word that looks like an option and is none of them is a slip of the hand,
            // not part of the question: sent on, it was asked of the tissue as text.
            word if word.starts_with("--") && !word.contains(char::is_whitespace) => {
                return Err(format!(
                    "{word} is not an option of ask (see hecate-node --help); a question that starts with it goes in quotes with the rest of its words"
                ));
            }
            word => words.push(word),
        }
    }
    let Some(node) = node.filter(|node| !node.trim().is_empty()) else {
        return Err(format!(
            "which node? pass --node http://host:port or set {NODE_VARIABLE} (any node of the \
             tissue will do)"
        ));
    };
    Ok(AskArgs {
        node: node.trim().trim_end_matches('/').to_owned(),
        model: model.filter(|model| !crate::chat::asks_the_tissue(model)),
        max_tokens,
        timeout,
        json,
        token,
        think,
        want,
        stream,
        images,
        prompt: words.join(" "),
    })
}

/// The body `ask` posts to the chat endpoint.
#[must_use]
pub fn request_body(args: &AskArgs, prompt: &str) -> Value {
    let mut body = json!({
        "model": args.model.as_deref().unwrap_or(crate::chat::TISSUE_MODEL),
        "messages": [{ "role": "user", "content": prompt }],
    });
    if let (Some(tokens), Some(map)) = (args.max_tokens, body.as_object_mut()) {
        map.insert("max_tokens".to_owned(), json!(tokens));
    }
    if let (true, Some(map)) = (args.think, body.as_object_mut()) {
        map.insert("reasoning_effort".to_owned(), json!("medium"));
    }
    if let (Some(kind), Some(map)) = (args.want.as_deref(), body.as_object_mut()) {
        map.insert("modalities".to_owned(), json!([kind]));
    }
    body
}

/// A picture as it travels in a request: the bytes of its file inside a `data:` URL.
///
/// # Why the terminal carries pictures
///
/// The tissue answers questions about pictures and returns masks, and from a terminal neither
/// could be asked: `ask` sent words and nothing else, so the only way to show a cell a picture
/// was to write the base64 and the JSON of the chat dialect by hand.
///
/// # Errors
/// A sentence for the operator when the file is not a picture this command knows how to name.
pub fn picture_url(path: &str, bytes: &[u8]) -> Result<String, String> {
    let extension = std::path::Path::new(path)
        .extension()
        .and_then(|extension| extension.to_str())
        .map(str::to_ascii_lowercase);
    let kind = match extension.as_deref() {
        Some("png") => "image/png",
        Some("jpg" | "jpeg") => "image/jpeg",
        Some("webp") => "image/webp",
        Some("gif") => "image/gif",
        Some("bmp") => "image/bmp",
        _ => {
            return Err(format!(
                "--image {path}: not a picture this command can name (png, jpg, webp, gif, bmp)"
            ));
        }
    };
    if bytes.is_empty() {
        return Err(format!("--image {path}: the file is empty"));
    }
    Ok(format!(
        "data:{kind};base64,{}",
        mesh_worker_net::backend::pytorch::base64(bytes)
    ))
}

/// The same request, about these pictures: the user turn becomes the text followed by one part
/// per picture, which is how the chat dialect carries them.
#[must_use]
pub fn with_pictures(mut body: Value, pictures: &[String]) -> Value {
    if pictures.is_empty() {
        return body;
    }
    let text = body["messages"][0]["content"]
        .as_str()
        .unwrap_or("")
        .to_owned();
    let mut parts = Vec::with_capacity(pictures.len() + 1);
    if !text.is_empty() {
        parts.push(json!({ "type": "text", "text": text }));
    }
    parts.extend(
        pictures
            .iter()
            .map(|url| json!({ "type": "image_url", "image_url": { "url": url } })),
    );
    body["messages"][0]["content"] = Value::Array(parts);
    body
}

/// The catalogue of a tissue, one line per cell and one per kind of question it has a
/// measured strongest cell for.
#[must_use]
pub fn catalogue_lines(catalogue: &Value) -> Vec<String> {
    let empty = Vec::new();
    let mut lines = Vec::new();
    for cell in catalogue["cells"].as_array().unwrap_or(&empty) {
        let text = |key: &str| cell[key].as_str().unwrap_or("?").to_owned();
        let measured = match (cell["right"].as_u64(), cell["checked"].as_u64()) {
            (Some(right), Some(checked)) if checked > 0 => {
                format!("right {right} of {checked} checked")
            }
            _ => "never checked".to_owned(),
        };
        let mut line = format!(
            "{}  {}  [{}]  {measured}",
            text("node"),
            text("model"),
            text("role")
        );
        for strength in cell["strengths"].as_array().unwrap_or(&empty) {
            if let (Some(kind), Some(right), Some(checked)) = (
                strength["kind"].as_str(),
                strength["right"].as_u64(),
                strength["checked"].as_u64(),
            ) {
                let _ = write!(line, "; {kind} {right}/{checked}");
            }
        }
        lines.push(line);
    }
    if let Some(strongest) = catalogue["strongest"].as_object() {
        for (kind, cell) in strongest {
            lines.push(format!(
                "strongest at {kind}: {} ({})",
                cell["node"].as_str().unwrap_or("?"),
                cell["model"].as_str().unwrap_or("?")
            ));
        }
    }
    lines
}

/// One line that says who answered and how, from the `hecate` details of a reply.
///
/// It goes to standard error, so that `hecate-node ask … > answer.txt` keeps only the answer.
#[must_use]
pub fn provenance(reply: &Value) -> String {
    let details = &reply["hecate"];
    let text = |key: &str| details.get(key).and_then(Value::as_str);
    let mut line = format!(
        "[{} · {}",
        text("served_by").unwrap_or("?"),
        reply.get("model").and_then(Value::as_str).unwrap_or("?")
    );
    // What the tissue did, when the answer came from more than one cell.
    let tissue = &details["tissue"];
    if let Some(path) = tissue.get("composition").and_then(Value::as_str) {
        let cells = tissue["proposers"].as_array().map_or(0, Vec::len);
        let generations = tissue
            .get("generations")
            .and_then(Value::as_u64)
            .unwrap_or(0);
        let _ = write!(
            line,
            " · tissue: {path}, {cells} cells, {generations} generations"
        );
    }
    if let Some(cells) = details.get("skill_moe").and_then(Value::as_u64) {
        let _ = write!(line, " · {cells} cells recruited");
    }
    if details.get("forwarded").and_then(Value::as_bool) == Some(true) {
        line.push_str(" · forwarded");
    }
    if let Some(ms) = details.get("latency_ms").and_then(Value::as_f64) {
        let _ = write!(line, " · {ms:.0} ms");
    }
    if let Some(tokens) = details.get("tokens").and_then(Value::as_u64) {
        let _ = write!(line, " · {tokens} tokens");
    }
    // What came beside the text: the answer itself is in `--json`, here it is only named.
    let output = &details["output"];
    for (key, unit) in [
        ("mask", "runs"),
        ("vector", "numbers"),
        ("action", "numbers"),
    ] {
        if let Some(values) = output.get(key).and_then(Value::as_array) {
            let _ = write!(line, " · {key} of {} {unit} (see --json)", values.len());
        }
    }
    line.push(']');
    line
}

/// Makes this process present the token of the tissue: `--token`, or `HECATE_TOKEN`.
fn present_token(args: &AskArgs) -> Result<(), String> {
    let token = args
        .token
        .clone()
        .or_else(|| std::env::var("HECATE_TOKEN").ok());
    // The client of the process is set once; a second call in the same process is a no-op,
    // and a subcommand runs once.
    let _ = par::configurar(par::of_a_command(token)?);
    Ok(())
}

/// Reads the reply of a node: its status and its JSON, or the reason it is neither.
fn read_reply(node: &str, outcome: Result<(u16, String), String>) -> Result<Value, String> {
    let (status, body) = outcome.map_err(|reason| format!("{node} did not answer: {reason}"))?;
    let value: Value = serde_json::from_str(&body)
        .map_err(|_| format!("{node} answered {status} with something that is not JSON"))?;
    if status != 200 {
        let message = value
            .pointer("/error/message")
            .and_then(Value::as_str)
            .unwrap_or("no reason given");
        return Err(format!("{node} answered {status}: {message}"));
    }
    Ok(value)
}

/// `hecate-node ask`.
///
/// # Errors
/// When the arguments do not parse, the node cannot be reached or it answers an error.
pub async fn ask(args: &[String]) -> crate::CliResult {
    let fallback = std::env::var(NODE_VARIABLE).ok();
    let parsed = parse_args(args, fallback.as_deref())?;
    present_token(&parsed)?;
    let mut pictures = Vec::with_capacity(parsed.images.len());
    for path in &parsed.images {
        let bytes = std::fs::read(path).map_err(|error| format!("--image {path}: {error}"))?;
        pictures.push(picture_url(path, &bytes)?);
    }
    let mut prompt = parsed.prompt.clone();
    // A picture alone is a question; words are read from standard input only when there is
    // neither.
    if prompt.trim().is_empty() && pictures.is_empty() {
        // Read from a pipe, not from a person: at a terminal with nothing piped in, reading
        // would wait for ever and say nothing of what it waits for.
        if std::io::IsTerminal::is_terminal(&std::io::stdin()) {
            return Err("nothing to ask: write the prompt after the flags, or pipe it in".into());
        }
        std::io::stdin().read_to_string(&mut prompt)?;
    }
    if prompt.trim().is_empty() && pictures.is_empty() {
        return Err("nothing to ask: write the prompt after the flags, or pipe it in".into());
    }
    let endpoint = Endpoint::parse(&format!("{}{}", parsed.node, crate::chat::CHAT_PATH))?;
    let mut body = with_pictures(request_body(&parsed, prompt.trim()), &pictures);
    if parsed.stream && !parsed.json {
        return ask_streaming(&parsed, &endpoint, body).await;
    }
    let body = {
        if let Some(map) = body.as_object_mut() {
            map.remove("stream");
        }
        body.to_string()
    };
    let outcome = par::post_json(&endpoint, &body, parsed.timeout)
        .await
        .map(|response| (response.status, response.body))
        .map_err(|error| error.to_string());
    let reply = read_reply(&parsed.node, outcome)?;
    if parsed.json {
        println!("{}", serde_json::to_string_pretty(&reply)?);
        return Ok(());
    }
    println!(
        "{}",
        reply
            .pointer("/choices/0/message/content")
            .and_then(Value::as_str)
            .unwrap_or("")
    );
    eprintln!("{}", provenance(&reply));
    Ok(())
}

/// One step of the tissue's work, as a line for a person.
fn progress_line(step: &Value) -> String {
    let names = |value: &Value| {
        value
            .as_array()
            .map(|cells| {
                cells
                    .iter()
                    .filter_map(Value::as_str)
                    .collect::<Vec<_>>()
                    .join(", ")
            })
            .unwrap_or_default()
    };
    if let Some(cells) = step.get("asked") {
        return format!("asked: {}", names(cells));
    }
    if let Some(cell) = step.get("answered").and_then(Value::as_str) {
        let ms = step.get("ms").and_then(Value::as_u64).unwrap_or(0);
        let how = if step.get("with_an_answer") == Some(&json!(true)) {
            "answered"
        } else {
            "gave no answer"
        };
        return format!("{cell} {how} ({ms} ms)");
    }
    if let Some(cell) = step.get("composing").and_then(Value::as_str) {
        return format!("{cell} composes one answer out of the ones that disagree");
    }
    if let Some(cells) = step.get("looking_again") {
        return format!("the cells disagree; looking again: {}", names(cells));
    }
    step.to_string()
}

/// Asks and prints each piece of the answer when it arrives.
///
/// What is printed as it is written is what the node sends as it is written: when one cell
/// generates the answer, its pieces; when several cells are compared first, the whole answer at
/// once. The line under the answer says which of the two it was.
///
/// What one cell writes while its answer may still be replaced (`hecate.writing`) is shown
/// beside the answer, on the error output where the steps of the tissue go, and never as the
/// answer: the answer is what is printed on the standard output, whole, when it is taken.
async fn ask_streaming(args: &AskArgs, endpoint: &Endpoint, mut body: Value) -> crate::CliResult {
    use std::io::Write as _;
    if let Some(map) = body.as_object_mut() {
        map.insert("stream".to_owned(), json!(true));
    }
    let mut last: Option<Value> = None;
    let mut failure: Option<String> = None;
    // The cell and the attempt whose writing is being shown, if a line of it is open. The
    // node numbers attempts apart from one another; the cell is kept beside it so that two
    // writers are never one line, whoever numbers them.
    let mut writing: Option<(String, u64)> = None;
    let mut on_event = |event: &str| {
        let Ok(chunk) = serde_json::from_str::<Value>(event) else {
            return;
        };
        if let Some(message) = chunk.pointer("/error/message").and_then(Value::as_str) {
            failure = Some(message.to_owned());
        }
        if let Some(piece) = chunk.pointer("/hecate/writing") {
            // What a cell writes that may still be replaced: beside the answer, not in it.
            let attempt = piece.get("attempt").and_then(Value::as_u64).unwrap_or(0);
            let cell = piece
                .get("cell")
                .and_then(Value::as_str)
                .unwrap_or("a cell");
            if writing
                .as_ref()
                .is_none_or(|(of, number)| of != cell || *number != attempt)
            {
                if writing.is_some() {
                    eprintln!();
                }
                eprint!("· {cell} writes (not yet the answer): ");
                writing = Some((cell.to_owned(), attempt));
            }
            eprint!(
                "{}",
                piece.get("text").and_then(Value::as_str).unwrap_or("")
            );
            let _ = std::io::stderr().flush();
            return;
        }
        if writing.take().is_some() {
            eprintln!();
        }
        if let Some(piece) = chunk
            .pointer("/choices/0/delta/content")
            .and_then(Value::as_str)
        {
            print!("{piece}");
            let _ = std::io::stdout().flush();
        }
        if let Some(step) = chunk.pointer("/hecate/progress") {
            // What the tissue is doing, beside the answer and not in it.
            eprintln!("· {}", progress_line(step));
        } else if chunk.get("hecate").is_some() {
            last = Some(chunk);
        }
    };
    let outcome =
        par::post_json_events(endpoint, &body.to_string(), args.timeout, &mut on_event).await;
    // A stream that ended while a cell was writing leaves that line open.
    if writing.is_some() {
        eprintln!();
    }
    println!();
    // A node that fails while it answers says so in an event and ends the stream without
    // its last event: what it said is the reason, and not that the stream was cut.
    if let Some(message) = failure {
        return Err(format!("{} failed while answering: {message}", args.node).into());
    }
    let response = outcome.map_err(|error| format!("{} did not answer: {error}", args.node))?;
    if !(200..300).contains(&response.status) {
        let message = serde_json::from_str::<Value>(&response.body)
            .ok()
            .and_then(|value| {
                value
                    .pointer("/error/message")
                    .and_then(Value::as_str)
                    .map(str::to_owned)
            })
            .unwrap_or_else(|| "no reason given".to_owned());
        return Err(format!("{} answered {}: {message}", args.node, response.status).into());
    }
    if !response.body.is_empty() {
        // Asked for a stream, the node answered whole: no event was read, and the body is
        // the answer. Printed as one, or said to be unreadable; never passed over in silence.
        let whole: Value = serde_json::from_str(&response.body)
            .map_err(|error| format!("{} answered what is not JSON: {error}", args.node))?;
        let text = whole
            .pointer("/choices/0/message/content")
            .and_then(Value::as_str)
            .ok_or_else(|| format!("{} answered without a message", args.node))?;
        println!("{text}");
        eprintln!("{} · in one piece", provenance(&whole));
        return Ok(());
    }
    if let Some(last) = last {
        let written = if last.pointer("/hecate/incremental") == Some(&json!(true)) {
            "as it was written"
        } else {
            "in one piece"
        };
        eprintln!("{} · {written}", provenance(&last));
    }
    Ok(())
}

/// `hecate-node tissue`: what the tissue can be asked for, seen from one node.
///
/// # Errors
/// When no node is named, it cannot be reached or it answers an error.
pub async fn tissue(args: &[String]) -> crate::CliResult {
    let fallback = std::env::var(NODE_VARIABLE).ok();
    let parsed = parse_args(args, fallback.as_deref())?;
    present_token(&parsed)?;
    if args.iter().any(|arg| arg == "--catalogue") {
        let endpoint = Endpoint::parse(&format!(
            "{}{}",
            parsed.node,
            crate::ingress::CATALOGUE_PATH
        ))?;
        let outcome = par::get(&endpoint, Duration::from_secs(10))
            .await
            .map(|response| (response.status, response.body))
            .map_err(|error| error.to_string());
        let catalogue = read_reply(&parsed.node, outcome)?;
        if parsed.json {
            println!("{}", serde_json::to_string_pretty(&catalogue)?);
        } else {
            for line in catalogue_lines(&catalogue) {
                println!("{line}");
            }
        }
        return Ok(());
    }
    let endpoint = Endpoint::parse(&format!("{}{}", parsed.node, crate::chat::MODELS_PATH))?;
    let outcome = par::get(&endpoint, Duration::from_secs(10))
        .await
        .map(|response| (response.status, response.body))
        .map_err(|error| error.to_string());
    let listing = read_reply(&parsed.node, outcome)?;
    if parsed.json {
        println!("{}", serde_json::to_string_pretty(&listing)?);
        return Ok(());
    }
    let empty = Vec::new();
    let data = listing["data"].as_array().unwrap_or(&empty);
    for entry in data {
        let id = entry.get("id").and_then(Value::as_str).unwrap_or("?");
        if let Some(cells) = entry.get("cells").and_then(Value::as_u64) {
            println!(
                "{id}  (the tissue: {cells} cells reachable from {})",
                parsed.node
            );
            continue;
        }
        let nodes: Vec<&str> = entry["served_by"]
            .as_array()
            .unwrap_or(&empty)
            .iter()
            .filter_map(Value::as_str)
            .collect();
        println!("{id}  served by {}", nodes.join(", "));
    }
    Ok(())
}

/// `hecate-node leave`: the cell at `--node` is told to leave the tissue.
///
/// # Errors
/// When no node is named, it cannot be reached or it answers an error.
pub async fn leave(args: &[String]) -> crate::CliResult {
    let fallback = std::env::var(NODE_VARIABLE).ok();
    let parsed = parse_args(args, fallback.as_deref())?;
    present_token(&parsed)?;
    let endpoint = Endpoint::parse(&format!("{}{}", parsed.node, crate::ingress::LEAVE_PATH))?;
    let outcome = par::post_json(&endpoint, "{}", Duration::from_secs(10))
        .await
        .map(|response| (response.status, response.body))
        .map_err(|error| error.to_string());
    let reply = read_reply(&parsed.node, outcome)?;
    if parsed.json {
        println!("{}", serde_json::to_string_pretty(&reply)?);
    } else {
        println!(
            "{} is leaving the tissue",
            reply
                .get("node")
                .and_then(Value::as_str)
                .unwrap_or("the cell")
        );
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn words(line: &str) -> Vec<String> {
        line.split_whitespace().map(str::to_owned).collect()
    }

    #[test]
    fn a_mistyped_option_is_refused_and_not_asked_as_a_question() {
        let slip = parse_args(&words("--node http://a:1 --stram hi"), None);
        assert!(slip.is_err_and(|why| why.contains("--stram")));
        // A question that happens to start with two dashes is one argument with its words.
        let question = vec![
            "--node".to_owned(),
            "http://a:1".to_owned(),
            "--force does what in git?".to_owned(),
        ];
        assert!(parse_args(&question, None).is_ok());
    }

    #[test]
    fn the_catalogue_is_read_one_line_a_cell_and_one_a_kind() {
        let catalogue = serde_json::json!({
            "cells": [
                { "node": "laptop", "model": "qwen2.5-3b", "role": "multipotential",
                  "checked": 80, "right": 63,
                  "strengths": [{ "kind": "code", "checked": 17, "right": 14 }] },
                { "node": "board", "model": "granite-3.0-3b-a800m", "role": "specialist:math",
                  "checked": null, "right": null, "strengths": [] },
            ],
            "strongest": { "code": { "node": "laptop", "model": "qwen2.5-3b" } },
        });
        assert_eq!(
            catalogue_lines(&catalogue),
            [
                "laptop  qwen2.5-3b  [multipotential]  right 63 of 80 checked; code 14/17",
                "board  granite-3.0-3b-a800m  [specialist:math]  never checked",
                "strongest at code: laptop (qwen2.5-3b)",
            ]
        );
    }

    #[test]
    fn everything_that_is_not_a_flag_is_the_prompt() {
        let parsed = parse_args(
            &words("--node http://10.0.0.2:8080/ what is --max-tokens 32 a mutex --json"),
            None,
        )
        .expect("arguments");
        assert_eq!(parsed.node, "http://10.0.0.2:8080", "no trailing slash");
        assert_eq!(parsed.prompt, "what is a mutex");
        assert_eq!(parsed.max_tokens, Some(32));
        assert!(parsed.json);
        assert_eq!(parsed.model, None);
        assert_eq!(parsed.timeout, DEFAULT_TIMEOUT);
    }

    #[test]
    fn the_environment_names_the_node_and_the_flag_overrides_it() {
        let from_env = parse_args(&words("hi"), Some("http://a:1")).expect("arguments");
        assert_eq!(from_env.node, "http://a:1");
        let from_flag =
            parse_args(&words("--node http://b:2 hi"), Some("http://a:1")).expect("arguments");
        assert_eq!(from_flag.node, "http://b:2");
    }

    #[test]
    fn without_a_node_the_error_says_how_to_name_one() {
        let reason = parse_args(&words("hi"), None).expect_err("no node");
        assert!(
            reason.contains("--node") && reason.contains(NODE_VARIABLE),
            "{reason}"
        );
    }

    #[test]
    fn a_flag_without_its_value_and_a_bad_number_are_refused() {
        assert!(parse_args(&words("--node"), None).is_err());
        assert!(parse_args(&words("--node http://a:1 --max-tokens many"), None).is_err());
        assert!(parse_args(&words("--node http://a:1 --timeout-s 0"), None).is_err());
    }

    #[test]
    fn naming_the_tissue_as_the_model_is_asking_the_tissue() {
        let parsed = parse_args(&words("--node http://a:1 --model hecate hi"), None).expect("args");
        assert_eq!(parsed.model, None);
        let body = request_body(&parsed, "hi");
        assert_eq!(body["model"], json!("hecate"));
        assert_eq!(body["messages"][0]["content"], json!("hi"));
        assert!(body.get("max_tokens").is_none());
        assert!(
            body.get("reasoning_effort").is_none(),
            "nobody asked to think"
        );
        let wanting = parse_args(&words("--node http://a:1 --want vector hi"), None).expect("args");
        assert_eq!(
            wanting.prompt, "hi",
            "the kind wanted is not part of the prompt"
        );
        assert_eq!(
            request_body(&wanting, "hi")["modalities"],
            json!(["vector"])
        );
        assert!(
            body.get("modalities").is_none(),
            "nobody asked for anything but text"
        );
        assert!(parse_args(&words("--node http://a:1 --want hologram hi"), None).is_err());
        assert!(
            provenance(&json!({ "hecate": { "output": { "vector": [0.1, 0.2, 0.3] } } }))
                .contains("vector of 3 numbers")
        );
        let showing = parse_args(
            &words("--node http://a:1 --image a.png --image b.JPG what is this"),
            None,
        )
        .expect("args");
        assert_eq!(showing.images, ["a.png", "b.JPG"]);
        assert_eq!(
            showing.prompt, "what is this",
            "a file is not part of the prompt"
        );
        let url = picture_url("b.JPG", &[1, 2, 3]).expect("a jpeg");
        assert_eq!(url, "data:image/jpeg;base64,AQID");
        assert!(picture_url("notes.txt", &[1]).is_err(), "not a picture");
        assert!(picture_url("a.png", &[]).is_err(), "an empty file");
        let shown = with_pictures(
            request_body(&showing, "what is this"),
            std::slice::from_ref(&url),
        );
        assert_eq!(
            shown["messages"][0]["content"],
            json!([
                { "type": "text", "text": "what is this" },
                { "type": "image_url", "image_url": { "url": url } },
            ])
        );
        assert_eq!(
            with_pictures(request_body(&showing, ""), std::slice::from_ref(&url))["messages"][0]["content"],
            json!([{ "type": "image_url", "image_url": { "url": url } }]),
            "a picture alone is a question"
        );
        assert_eq!(
            with_pictures(body.clone(), &[])["messages"][0]["content"],
            json!("hi"),
            "without pictures the request is what it was"
        );
        let streaming = parse_args(&words("--node http://a:1 --stream hi"), None).expect("args");
        assert!(streaming.stream);
        assert_eq!(streaming.prompt, "hi");
        assert!(!showing.stream, "whole unless asked");
        let thinking = parse_args(&words("--node http://a:1 --think hi"), None).expect("args");
        assert_eq!(
            thinking.prompt, "hi",
            "the flag is not part of the question"
        );
        assert_eq!(
            request_body(&thinking, "hi")["reasoning_effort"],
            json!("medium")
        );
    }

    #[test]
    fn the_provenance_line_says_who_answered_and_what_it_cost() {
        let reply = json!({
            "model": "qwen2.5-3b",
            "hecate": { "served_by": "jetson", "forwarded": true, "skill_moe": 3,
                        "latency_ms": 812.4, "tokens": 17 },
        });
        assert_eq!(
            provenance(&reply),
            "[jetson · qwen2.5-3b · 3 cells recruited · forwarded · 812 ms · 17 tokens]"
        );
        assert_eq!(provenance(&json!({})), "[? · ?]");
        let composed = json!({
            "model": "llama-3.2-3b",
            "hecate": { "served_by": "laptop", "tissue": {
                "composition": "majority", "generations": 3,
                "proposers": [{}, {}, {}],
            } },
        });
        assert_eq!(
            provenance(&composed),
            "[laptop · llama-3.2-3b · tissue: majority, 3 cells, 3 generations]"
        );
    }

    #[test]
    fn an_error_reply_becomes_a_sentence_with_the_nodes_reason() {
        let body = json!({ "error": { "message": "no cell serves `x`", "code": 404 } });
        let reason = read_reply("http://a:1", Ok((404, body.to_string()))).expect_err("an error");
        assert!(
            reason.contains("404") && reason.contains("no cell serves `x`"),
            "{reason}"
        );
        assert!(read_reply("http://a:1", Ok((200, "<html>".to_owned()))).is_err());
        assert!(read_reply("http://a:1", Err("refused".to_owned())).is_err());
    }
}
