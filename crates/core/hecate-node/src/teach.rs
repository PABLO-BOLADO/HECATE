//! `hecate-node teach`: a tissue is checked on questions whose answers are known, from the
//! binary and not from a script that measures it.
//!
//! # The defect
//!
//! What a tissue knows of its cells it learns from questions that come with their answer
//! (`referencia` in the request): which cell was right, on what kind of question. Nothing in
//! the product sent such questions. The script that measures the tissue did, and it taught
//! the tissue better than anybody who only had the binary could: on a bank never asked, a
//! tissue checked on every kind of question it was then asked was right on 134 tasks of 160
//! where its best cell alone was right on 130, and the same tissue checked on three kinds
//! and a little of a fourth was right on 128 (report, 23.64). A person with the binary could
//! not reproduce the first of the two.
//!
//! # What it does
//!
//! ```text
//! hecate-node teach --node http://127.0.0.1:8080 examples.json
//! hecate-node teach --node http://127.0.0.1:8080 --per-kind 10 examples.json
//! ```
//!
//! The file holds questions with their answers: a JSON list, or one JSON object a line, each
//! with `question` (or `prompt`) and `answer` (or `reference`, `referencia`), and optionally
//! `kind` (or `categoria`). An object with a list under `tasks` or `tareas` is read as that
//! list. Each is asked of the tissue with its answer beside it; every cell that proposes is
//! checked against it, and what the node then holds of each cell is printed.
//!
//! `--per-kind N` asks at most `N` of every kind, in the order of the file: a tissue checked
//! on one kind of question and asked another has been checked on nothing that matters.
//!
//! Each question is asked with words after it that let a cell work the answer out and end on
//! it ([`WORKING`]), and with room to do so ([`ROOM`]): a cell checked on a bare final answer
//! is checked on less than it can do. Asked as the file wrote them, nine real cells were
//! right on 19 of 80 at best and the tissue then asked one cell alone (report, 23.69).
//! `--as-written` asks the questions exactly as the file has them.
//!
//! The answers stay in the node that was asked and in what it keeps of its cells; nothing of
//! the file is sent anywhere else (the vision's point 13).

use std::collections::BTreeMap;
use std::time::Duration;

use serde_json::{Value, json};

use crate::par::{self, Endpoint};

/// What follows every question unless `--as-written`: room to work, and the answer alone at
/// the end, where the node looks for it.
pub const WORKING: &str =
    " Work it out step by step, then write the final answer alone on the last line, in this form:
Answer: <final answer>";

/// New tokens of every answer unless `--max-tokens` says otherwise or `--as-written`.
pub const ROOM: u32 = 512;

/// One question with its answer.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Example {
    /// What is asked.
    pub question: String,
    /// What is right.
    pub answer: String,
    /// The kind of question, when the file says.
    pub kind: Option<String>,
}

/// The most questions `teach` has with a node at a time: more than the slots of any tissue
/// a file of examples is meant for, and few enough that a slip of the hand floods nothing.
pub const AT_ONCE_MOST: usize = 64;

/// What the command line of `teach` asked for.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TeachArgs {
    /// Base URL of the node, without a path.
    pub node: String,
    /// The token of the tissue, when the node asks for one.
    pub token: Option<String>,
    /// At most this many of every kind.
    pub per_kind: Option<usize>,
    /// Upper bound of new tokens of every answer.
    pub max_tokens: Option<u32>,
    /// Ask every question exactly as the file has it.
    pub as_written: bool,
    /// How many questions are being asked at a time.
    pub at_once: usize,
    /// How long to wait for each answer.
    pub timeout: Duration,
    /// The file of examples.
    pub file: String,
}

/// Parses the arguments of `teach`.
///
/// # Errors
/// A sentence for the operator when an option has no value, a number does not parse, or the
/// node or the file is not named.
pub fn parse_args(args: &[String], fallback_node: Option<&str>) -> Result<TeachArgs, String> {
    let mut node = fallback_node.map(str::to_owned);
    let mut token = None;
    let mut per_kind = None;
    let mut max_tokens = None;
    let mut as_written = false;
    let mut at_once = 1usize;
    let mut timeout = crate::ask::DEFAULT_TIMEOUT;
    let mut file = None;
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        let mut take = |flag: &str| {
            rest.next()
                .map(String::as_str)
                .ok_or_else(|| format!("{flag} needs a value"))
        };
        let number = |flag: &str, raw: &str| {
            raw.parse::<u64>()
                .ok()
                .filter(|value| *value > 0)
                .ok_or_else(|| format!("{flag} has to be a positive whole number, not {raw:?}"))
        };
        match arg.as_str() {
            "--node" => node = Some(take("--node")?.to_owned()),
            "--token" => token = Some(take("--token")?.to_owned()),
            "--per-kind" => {
                let value = number("--per-kind", take("--per-kind")?)?;
                per_kind = Some(usize::try_from(value).unwrap_or(usize::MAX));
            }
            "--max-tokens" => {
                let value = number("--max-tokens", take("--max-tokens")?)?;
                max_tokens = Some(u32::try_from(value).unwrap_or(u32::MAX));
            }
            "--as-written" => as_written = true,
            "--at-once" => {
                let value = number("--at-once", take("--at-once")?)?;
                at_once = usize::try_from(value)
                    .ok()
                    .filter(|many| *many <= AT_ONCE_MOST)
                    .ok_or_else(|| format!("--at-once takes 1 to {AT_ONCE_MOST}, not {value}"))?;
            }
            "--timeout-s" => {
                timeout = Duration::from_secs(number("--timeout-s", take("--timeout-s")?)?);
            }
            word if word.starts_with("--") => {
                return Err(format!(
                    "{word} is not an option of teach (see hecate-node --help)"
                ));
            }
            word if file.is_none() => file = Some(word.to_owned()),
            word => {
                return Err(format!(
                    "one file of examples at a time: {word} is a second"
                ));
            }
        }
    }
    let Some(node) = node.filter(|node| !node.trim().is_empty()) else {
        return Err(format!(
            "which node? pass --node http://host:port or set {} (any node of the tissue will do)",
            crate::ask::NODE_VARIABLE
        ));
    };
    let Some(file) = file else {
        return Err(
            "teach with what? name a file of questions with their answers (a JSON list, or \
             one JSON object a line, each with `question` and `answer`)"
                .to_owned(),
        );
    };
    Ok(TeachArgs {
        node: node.trim().trim_end_matches('/').to_owned(),
        token,
        per_kind,
        max_tokens,
        as_written,
        at_once,
        timeout,
        file,
    })
}

/// The first of these keys that holds text or a number, as text.
fn said(entry: &Value, keys: &[&str]) -> Option<String> {
    keys.iter().find_map(|key| match entry.get(key) {
        Some(Value::String(text)) if !text.trim().is_empty() => Some(text.clone()),
        Some(Value::Number(number)) => Some(number.to_string()),
        Some(Value::Bool(flag)) => Some(flag.to_string()),
        _ => None,
    })
}

/// Reads a file of examples: a JSON list, an object with the list under `tasks` or `tareas`,
/// or one JSON object a line.
///
/// # Errors
/// A sentence for the operator that says which entry has no question or no answer, or that
/// the file is none of the three.
pub fn examples(text: &str) -> Result<Vec<Example>, String> {
    let entries: Vec<Value> = match serde_json::from_str::<Value>(text) {
        Ok(Value::Array(entries)) => entries,
        Ok(Value::Object(map)) => {
            let listed = ["tasks", "tareas", "examples"]
                .iter()
                .find_map(|key| map.get(*key).and_then(Value::as_array).cloned());
            match listed {
                Some(entries) => entries,
                None => vec![Value::Object(map)],
            }
        }
        Ok(_) => return Err("the file is JSON and neither a list nor an object".to_owned()),
        Err(_) => {
            let mut entries = Vec::new();
            for (index, line) in text.lines().enumerate() {
                if line.trim().is_empty() {
                    continue;
                }
                entries.push(serde_json::from_str::<Value>(line).map_err(|error| {
                    format!(
                        "line {} is not JSON ({error}); the file is neither a JSON list nor one \
                         JSON object a line",
                        index + 1
                    )
                })?);
            }
            entries
        }
    };
    let mut out = Vec::with_capacity(entries.len());
    for (index, entry) in entries.iter().enumerate() {
        let question = said(entry, &["question", "prompt"])
            .ok_or_else(|| format!("example {} has no `question`", index + 1))?;
        let answer = said(entry, &["answer", "reference", "referencia"])
            .ok_or_else(|| format!("example {} has no `answer`", index + 1))?;
        out.push(Example {
            question,
            answer,
            kind: said(entry, &["kind", "categoria", "category"]),
        });
    }
    if out.is_empty() {
        return Err("the file holds no example".to_owned());
    }
    Ok(out)
}

/// At most `per_kind` of every kind, in the order given. Examples of no kind are one kind.
#[must_use]
pub fn spread(examples: Vec<Example>, per_kind: Option<usize>) -> Vec<Example> {
    let Some(limit) = per_kind else {
        return examples;
    };
    let mut taken: BTreeMap<Option<String>, usize> = BTreeMap::new();
    examples
        .into_iter()
        .filter(|example| {
            let count = taken.entry(example.kind.clone()).or_insert(0);
            *count += 1;
            *count <= limit
        })
        .collect()
}

/// The request one example is asked with: the question, and its answer beside it.
#[must_use]
pub fn request_body(example: &Example, max_tokens: Option<u32>, as_written: bool) -> Value {
    let (question, room) = if as_written {
        (example.question.clone(), max_tokens)
    } else {
        (
            format!("{}{WORKING}", example.question.trim_end()),
            max_tokens.or(Some(ROOM)),
        )
    };
    let mut body = json!({ "prompt": question, "referencia": example.answer });
    if let (Some(tokens), Some(map)) = (room, body.as_object_mut()) {
        map.insert("max_tokens".to_owned(), json!(tokens));
    }
    body
}

/// `hecate-node teach`.
///
/// # Errors
/// When the arguments do not parse, the file cannot be read, or the node answers none of the
/// examples.
pub async fn teach(args: &[String]) -> crate::CliResult {
    let fallback = std::env::var(crate::ask::NODE_VARIABLE).ok();
    let parsed = parse_args(args, fallback.as_deref())?;
    let token = parsed
        .token
        .clone()
        .or_else(|| std::env::var("HECATE_TOKEN").ok());
    let _ = par::configurar(par::of_a_command(token)?);
    let text = std::fs::read_to_string(&parsed.file)
        .map_err(|error| format!("{}: {error}", parsed.file))?;
    let all = examples(&text).map_err(|why| format!("{}: {why}", parsed.file))?;
    let read = all.len();
    let chosen = spread(all, parsed.per_kind);
    let kinds: std::collections::BTreeSet<&str> = chosen
        .iter()
        .filter_map(|example| example.kind.as_deref())
        .collect();
    eprintln!(
        "{} examples of {read} in the file{}",
        chosen.len(),
        if kinds.is_empty() {
            String::new()
        } else {
            format!(", of {} kinds", kinds.len())
        }
    );
    let endpoint = Endpoint::parse(&format!(
        "{}{}",
        parsed.node,
        crate::ingress::COMPLETIONS_PATH
    ))?;
    let mut asked = 0usize;
    let mut last_failure: Option<String> = None;
    // `--at-once` questions are with the node at a time: a node whose cells have free slots
    // is taught in a fraction of the time, and what it learns is the same.
    let mut done = 0usize;
    // The questions being asked are in a set that ends them when `teach` is ended: none goes
    // on asking behind a command that has returned.
    for together in chosen.chunks(parsed.at_once.clamp(1, AT_ONCE_MOST)) {
        let mut asking = tokio::task::JoinSet::new();
        for example in together {
            let body = request_body(example, parsed.max_tokens, parsed.as_written).to_string();
            let endpoint = endpoint.clone();
            let timeout = parsed.timeout;
            asking.spawn(async move { par::post_json(&endpoint, &body, timeout).await });
        }
        while let Some(one) = asking.join_next().await {
            match one {
                Ok(Ok(response)) if response.status == 200 => asked += 1,
                Ok(Ok(response)) => {
                    last_failure = Some(format!("{} answered {}", parsed.node, response.status));
                }
                Ok(Err(error)) => {
                    last_failure = Some(format!("{} did not answer: {error}", parsed.node));
                }
                Err(error) => {
                    last_failure = Some(format!("a question was not asked: {error}"));
                }
            }
            done += 1;
            if done.is_multiple_of(10) || done == chosen.len() {
                eprintln!("asked {done} of {}", chosen.len());
            }
        }
    }
    if asked == 0 {
        return Err(last_failure
            .unwrap_or_else(|| "no example was asked".to_owned())
            .into());
    }
    if let Some(failure) = last_failure {
        eprintln!(
            "{} of {} were not answered; the last: {failure}",
            chosen.len() - asked,
            chosen.len()
        );
    }
    // What the node now holds of each cell: the same lines as `tissue --catalogue`.
    let catalogue = Endpoint::parse(&format!(
        "{}{}",
        parsed.node,
        crate::ingress::CATALOGUE_PATH
    ))?;
    match par::get(&catalogue, Duration::from_secs(10)).await {
        Ok(response) if response.status == 200 => {
            let value: Value = serde_json::from_str(&response.body).unwrap_or_default();
            for line in crate::ask::catalogue_lines(&value) {
                println!("{line}");
            }
        }
        _ => eprintln!("taught; the catalogue of {} could not be read", parsed.node),
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used)]
    use super::*;

    fn words(line: &[&str]) -> Vec<String> {
        line.iter().map(|word| (*word).to_owned()).collect()
    }

    #[test]
    fn the_file_is_a_list_a_bank_or_a_line_each() {
        let list = r#"[{"question": "2+2?", "answer": 4, "kind": "sums"}]"#;
        let bank = r#"{"seed": 1, "tareas": [{"prompt": "2+2?", "referencia": "4", "categoria": "sums"}]}"#;
        let lines = "{\"question\": \"2+2?\", \"answer\": \"4\", \"kind\": \"sums\"}\n\n";
        let expected = vec![Example {
            question: "2+2?".to_owned(),
            answer: "4".to_owned(),
            kind: Some("sums".to_owned()),
        }];
        assert_eq!(examples(list).unwrap(), expected);
        assert_eq!(examples(bank).unwrap(), expected);
        assert_eq!(examples(lines).unwrap(), expected);
    }

    #[test]
    fn an_example_without_its_answer_is_said_by_its_place() {
        let why = examples(r#"[{"question": "a", "answer": "b"}, {"question": "c"}]"#).unwrap_err();
        assert!(why.contains("example 2") && why.contains("answer"), "{why}");
        assert!(examples("[]").is_err());
        assert!(examples("not json at all").unwrap_err().contains("line 1"));
    }

    #[test]
    fn so_many_of_every_kind_in_the_order_of_the_file() {
        let example = |question: &str, kind: Option<&str>| Example {
            question: question.to_owned(),
            answer: "x".to_owned(),
            kind: kind.map(str::to_owned),
        };
        let all = vec![
            example("a1", Some("a")),
            example("a2", Some("a")),
            example("a3", Some("a")),
            example("b1", Some("b")),
            example("n1", None),
            example("n2", None),
        ];
        let questions = |examples: Vec<Example>| -> Vec<String> {
            examples
                .into_iter()
                .map(|example| example.question)
                .collect()
        };
        assert_eq!(questions(spread(all.clone(), Some(1))), ["a1", "b1", "n1"]);
        assert_eq!(questions(spread(all.clone(), None)).len(), 6);
        assert_eq!(
            questions(spread(all, Some(2))),
            ["a1", "a2", "b1", "n1", "n2"]
        );
    }

    #[test]
    fn the_answer_travels_beside_the_question() {
        let example = Example {
            question: "2+2?".to_owned(),
            answer: "4".to_owned(),
            kind: None,
        };
        let body = request_body(&example, Some(64), true);
        assert_eq!(body["prompt"], json!("2+2?"));
        assert_eq!(body["referencia"], json!("4"));
        assert_eq!(body["max_tokens"], json!(64));
        assert!(
            request_body(&example, None, true)
                .get("max_tokens")
                .is_none()
        );
        // Unless told to ask as written: room to work, and where the answer goes.
        let working = request_body(&example, None, false);
        assert_eq!(working["max_tokens"], json!(ROOM));
        assert!(
            working["prompt"]
                .as_str()
                .is_some_and(|prompt| prompt.starts_with(&example.question)
                    && prompt.ends_with("Answer: <final answer>"))
        );
        assert_eq!(working["referencia"], body["referencia"]);
    }

    #[test]
    fn the_arguments_name_a_node_and_one_file() {
        let parsed = parse_args(
            &words(&["--per-kind", "10", "--node", "http://h:1/", "f.json"]),
            None,
        )
        .unwrap();
        assert_eq!(parsed.node, "http://h:1");
        assert_eq!(parsed.per_kind, Some(10));
        assert_eq!(parsed.file, "f.json");
        assert!(
            parse_args(&words(&["f.json"]), None)
                .unwrap_err()
                .contains("which node")
        );
        assert!(
            parse_args(&words(&["--node", "http://h:1"]), None)
                .unwrap_err()
                .contains("teach with what")
        );
        assert!(
            parse_args(&words(&["a.json", "b.json"]), Some("http://h:1"))
                .unwrap_err()
                .contains("second")
        );
        assert!(parse_args(&words(&["--per-kind", "0", "a.json"]), Some("http://h:1")).is_err());
        assert!(
            parse_args(&words(&["--what", "a.json"]), Some("http://h:1"))
                .unwrap_err()
                .contains("not an option")
        );
    }
}
