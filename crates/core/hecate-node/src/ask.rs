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
            "--want" => {
                want = mesh_router::tissue::parse_wanted(take("--want")?)
                    .map_err(|why| format!("--want: {why}"))?;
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
fn present_token(args: &AskArgs) {
    let token = args
        .token
        .clone()
        .or_else(|| std::env::var("HECATE_TOKEN").ok());
    // The client of the process is set once; a second call in the same process is a no-op,
    // and a subcommand runs once.
    let _ = par::configurar(par::ClienteDePares::default().con_token(token));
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
    present_token(&parsed);
    let mut prompt = parsed.prompt.clone();
    if prompt.trim().is_empty() {
        std::io::stdin().read_to_string(&mut prompt)?;
    }
    if prompt.trim().is_empty() {
        return Err("nothing to ask: write the prompt after the flags, or pipe it in".into());
    }
    let endpoint = Endpoint::parse(&format!("{}{}", parsed.node, crate::chat::CHAT_PATH))?;
    let body = request_body(&parsed, prompt.trim()).to_string();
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

/// `hecate-node tissue`: what the tissue can be asked for, seen from one node.
///
/// # Errors
/// When no node is named, it cannot be reached or it answers an error.
pub async fn tissue(args: &[String]) -> crate::CliResult {
    let fallback = std::env::var(NODE_VARIABLE).ok();
    let parsed = parse_args(args, fallback.as_deref())?;
    present_token(&parsed);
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

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn words(line: &str) -> Vec<String> {
        line.split_whitespace().map(str::to_owned).collect()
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
