//! What two nodes say to each other, made smaller before it crosses the network.
//!
//! The vision's point 15 asks for compression between nodes, and its point 7 for a tissue over
//! any network, a slow one included. What crosses between two cells of a tissue is text: a
//! question, an answer, and —when cells that disagree look again— every cell's working. That
//! text is JSON and prose, and it deflates to a third or a quarter of its size.
//!
//! # The form
//!
//! A packed body is itself a small JSON document:
//!
//! ```text
//! {"packed":"deflate+base64","data":"<the body, deflated, in base64>"}
//! ```
//!
//! It is text because the clients of this node carry bodies as text. A node that receives a
//! packed request unpacks it, serves it, and packs its reply the same way.
//!
//! A node packs only for a peer that **said it unpacks**: every node publishes the form in its
//! `/health`, which is what a node reads when it meets a peer and when it learns from the
//! others. A peer that never said so —an older node, or one not met yet— is sent everything as
//! it is. And if a peer that said so refuses a packed body with `400`, the body is sent as it
//! was and the peer is forgotten ([`crate::par`]). No version is raised.
//!
//! # What is not packed
//!
//! A body under [`WORTH_PACKING`] bytes, and one that does not come out smaller. A stream of
//! events is not a body and is left alone.

use std::collections::BTreeSet;
use std::sync::Mutex;
use std::sync::atomic::{AtomicU64, Ordering};

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use serde_json::{Value, json};

/// The name of the form, as it travels.
pub const FORM: &str = "deflate+base64";

/// Bodies shorter than this are sent as they are: the envelope would eat what is gained.
pub const WORTH_PACKING: usize = 512;

/// What a packed body starts with. Checked before anything is parsed.
const OPENING: &str = "{\"packed\":";

/// Bodies this node packed before sending them to a peer.
static PACKED: AtomicU64 = AtomicU64::new(0);
/// Their size before packing, in bytes.
static BEFORE: AtomicU64 = AtomicU64::new(0);
/// Their size as sent, in bytes.
static AFTER: AtomicU64 = AtomicU64::new(0);

/// Packs a body, or `None` when it is too short or would not come out smaller.
#[must_use]
pub fn pack(body: &str) -> Option<String> {
    if body.len() < WORTH_PACKING {
        return None;
    }
    let deflated = miniz_oxide::deflate::compress_to_vec(body.as_bytes(), 6);
    // Written by hand so that `packed` comes first: it is what [`is_packed`] looks at. Base64
    // and the name of the form need no escaping.
    let packed = format!(
        "{OPENING}\"{FORM}\",\"data\":\"{}\"}}",
        STANDARD.encode(deflated)
    );
    (packed.len() < body.len()).then_some(packed)
}

/// Whether a body is in the packed form. Cheap: it looks at how the body starts.
#[must_use]
pub fn is_packed(body: &[u8]) -> bool {
    body.starts_with(OPENING.as_bytes())
}

/// Unpacks a body in the packed form. It never returns more than `limit` bytes: a small packed
/// body must not be able to make a node hold an enormous one.
///
/// # Errors
/// A sentence that says what was wrong with the body: not JSON, another form, not base64, not
/// deflate, larger than `limit`, or not text.
pub fn unpack(body: &[u8], limit: usize) -> Result<String, String> {
    let value: Value =
        serde_json::from_slice(body).map_err(|error| format!("a packed body is JSON: {error}"))?;
    let form = value.get("packed").and_then(Value::as_str).unwrap_or("");
    if form != FORM {
        return Err(format!(
            "this node unpacks `{FORM}`, not `{form}`: send the body as it is"
        ));
    }
    let data = value
        .get("data")
        .and_then(Value::as_str)
        .ok_or("a packed body carries its content in `data`")?;
    let deflated = STANDARD
        .decode(data)
        .map_err(|error| format!("`data` is not base64: {error}"))?;
    let inflated = miniz_oxide::inflate::decompress_to_vec_with_limit(&deflated, limit)
        .map_err(|error| format!("`data` does not inflate within {limit} bytes: {error:?}"))?;
    String::from_utf8(inflated).map_err(|_| "what was packed is not text".to_owned())
}

/// The peers (`host`, `port`) that said, in their `/health`, that they unpack this form.
static UNPACKING: Mutex<BTreeSet<(String, u16)>> = Mutex::new(BTreeSet::new());

/// Whether a peer is known to unpack. A peer that never said so is sent everything as it is.
#[must_use]
pub fn peer_unpacks(host: &str, port: u16) -> bool {
    UNPACKING
        .lock()
        .is_ok_and(|peers| peers.contains(&(host.to_owned(), port)))
}

/// Reads from a peer's `/health` whether it unpacks, and remembers it for that address.
pub fn learn_from_health(host: &str, port: u16, health: &Value) {
    let unpacks = health["between_nodes"]["form"].as_str() == Some(FORM);
    if let Ok(mut peers) = UNPACKING.lock() {
        if unpacks {
            peers.insert((host.to_owned(), port));
        } else {
            peers.remove(&(host.to_owned(), port));
        }
    }
}

/// Forgets that a peer unpacks: it refused a packed body and took it as it was.
pub fn forget_peer(host: &str, port: u16) {
    if let Ok(mut peers) = UNPACKING.lock() {
        peers.remove(&(host.to_owned(), port));
    }
}

/// Notes one body this node packed for a peer: its size before and as sent.
pub fn count(before: usize, after: usize) {
    PACKED.fetch_add(1, Ordering::Relaxed);
    BEFORE.fetch_add(before as u64, Ordering::Relaxed);
    AFTER.fetch_add(after as u64, Ordering::Relaxed);
}

/// What this node has packed for its peers since it started, as `/health` publishes it.
#[must_use]
pub fn published() -> Value {
    json!({
        "form": FORM,
        "bodies_packed": PACKED.load(Ordering::Relaxed),
        "bytes_before": BEFORE.load(Ordering::Relaxed),
        "bytes_sent": AFTER.load(Ordering::Relaxed),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn a_second_look() -> String {
        let working = "First the list is filtered and the even numbers are kept. Then each of \
                       them is squared and the squares are added up, which gives 220. ";
        json!({
            "prompt": format!("Several assistants answered the same question. {}", working.repeat(12)),
            "max_tokens": 1024,
            "hops": 1,
        })
        .to_string()
    }

    #[test]
    fn what_cells_say_to_each_other_comes_back_as_it_was_and_much_smaller() {
        let body = a_second_look();
        let packed = pack(&body).expect("a long body is packed");
        assert!(is_packed(packed.as_bytes()));
        assert!(
            packed.len() * 3 < body.len(),
            "NOT SMALLER: {} bytes became {}",
            body.len(),
            packed.len()
        );
        assert_eq!(unpack(packed.as_bytes(), 1 << 20).expect("unpacks"), body);
    }

    #[test]
    fn a_short_body_and_one_that_would_not_shrink_are_left_alone() {
        assert_eq!(pack("{\"prompt\":\"2+2\"}"), None);
        // Nothing repeats in it: deflate and base64 together make it longer.
        let mut state = 0x2545_F491_u32;
        let noise: String = (0..WORTH_PACKING * 2)
            .map(|_| {
                state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                char::from(b'!' + u8::try_from((state >> 24) % 90).unwrap_or(0))
            })
            .collect();
        assert_eq!(pack(&noise), None);
        assert!(!is_packed(b"{\"prompt\":\"hello\"}"));
    }

    #[test]
    fn a_small_packed_body_cannot_make_a_node_hold_an_enormous_one() {
        let enormous = "a".repeat(4 << 20);
        let packed = pack(&enormous).expect("packs to almost nothing");
        assert!(packed.len() < 16 * 1024);
        let refused = unpack(packed.as_bytes(), 1 << 20).expect_err("over the limit");
        assert!(refused.contains("does not inflate within"), "{refused}");
    }

    #[test]
    fn another_form_and_a_broken_body_are_said_not_guessed() {
        let other = unpack(br#"{"packed":"zstd","data":"AAAA"}"#, 1024).expect_err("another form");
        assert!(other.contains("send the body as it is"), "{other}");
        assert!(unpack(br#"{"packed":"deflate+base64"}"#, 1024).is_err());
        assert!(unpack(br#"{"packed":"deflate+base64","data":"***"}"#, 1024).is_err());
        assert!(unpack(br#"{"packed":"deflate+base64","data":"AAAA"}"#, 1024).is_err());
    }
}

#[cfg(test)]
mod peers {
    use super::*;

    #[test]
    fn a_peer_is_packed_for_only_after_it_said_it_unpacks() {
        assert!(!peer_unpacks("203.0.113.9", 8080));
        learn_from_health("203.0.113.9", 8080, &json!({ "status": "ok" }));
        assert!(
            !peer_unpacks("203.0.113.9", 8080),
            "an older node says nothing"
        );
        learn_from_health(
            "203.0.113.9",
            8080,
            &json!({ "between_nodes": published() }),
        );
        assert!(peer_unpacks("203.0.113.9", 8080));
        assert!(
            !peer_unpacks("203.0.113.9", 8081),
            "another door of the same machine"
        );
        forget_peer("203.0.113.9", 8080);
        assert!(!peer_unpacks("203.0.113.9", 8080));
    }
}
