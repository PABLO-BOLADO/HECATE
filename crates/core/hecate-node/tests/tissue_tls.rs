//! Between machines a tissue with a token speaks a TLS made from the token, with nothing else
//! set up; on one machine the door is as it was.
//!
//! # The defect
//!
//! What two nodes said to each other crossed in the clear unless the operator made
//! certificates and named them at every node, and the token of the tissue went with every
//! request. On one machine none of it left the loopback; a second machine does.
//!
//! # What is measured
//!
//! Real nodes on this machine, one of them with its door at the machine's address on its
//! network and not at the loopback: what reaches that door comes "from another machine" as far
//! as the door can tell.
//!
//! * a node reaches a peer at that address with the token alone, and the peer answers;
//! * the same request in the clear, with the right token in it, is turned away there;
//! * a node that holds another token does not reach it;
//! * `hecate-node ask` reaches it with the token and not without;
//! * with `--plain-lan` everything is as before.
//!
//! A machine with no address on a network cannot run these, and says so.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::net::{IpAddr, SocketAddr};
use std::process::Command;
use std::time::Duration;

use bis_comun::{arrancar, intentar_arrancar_en};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

const PLAZO: Duration = Duration::from_secs(60);
const SECRET: &str = "a-token-of-the-tissue-made-long-enough";

/// The address of this machine on its network, if it has one.
fn on_the_network() -> Option<IpAddr> {
    let socket = std::net::UdpSocket::bind("0.0.0.0:0").ok()?;
    // Nothing is sent: connecting a datagram socket only asks the system which of its
    // addresses it would use.
    socket.connect("192.0.2.1:9").ok()?;
    let address = socket.local_addr().ok()?.ip();
    (!address.is_loopback() && !address.is_unspecified()).then_some(address)
}

fn a_door_on_the_network(address: IpAddr) -> SocketAddr {
    SocketAddr::new(address, mesh_worker_net::testing::free_port())
}

/// One request in the clear, with a bearer token. The status and the parsed body.
async fn in_the_clear(
    node: SocketAddr,
    body: &serde_json::Value,
    token: &str,
) -> Option<(u16, serde_json::Value)> {
    let body = body.to_string();
    let request = format!(
        "POST /v1/completions HTTP/1.1\r\nHost: {node}\r\nContent-Length: {}\r\n\
         Content-Type: application/json\r\nAuthorization: Bearer {token}\r\n\
         Connection: close\r\n\r\n{body}",
        body.len()
    );
    let work = async {
        let mut stream = tokio::net::TcpStream::connect(node).await.ok()?;
        stream.write_all(request.as_bytes()).await.ok()?;
        let mut raw = Vec::new();
        stream.read_to_end(&mut raw).await.ok()?;
        let text = String::from_utf8_lossy(&raw).into_owned();
        let (head, body) = text.split_once("\r\n\r\n")?;
        let status = head.split_whitespace().nth(1)?.parse().ok()?;
        Some((status, serde_json::from_str(body).unwrap_or_default()))
    };
    tokio::time::timeout(PLAZO, work).await.ok().flatten()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_peer_on_the_network_is_reached_with_the_token_alone_and_not_in_the_clear() {
    let Some(address) = on_the_network() else {
        eprintln!("NOT RUN: this machine has no address on a network");
        return;
    };
    let door = a_door_on_the_network(address);
    let peer = intentar_arrancar_en(
        "cell-b",
        "model-b",
        door,
        &["--mock-backend", "--token", SECRET],
        &[],
    )
    .await
    .expect("the peer starts");
    let node = arrancar(
        "cell-a",
        "model-a",
        &[
            "--token",
            SECRET,
            "--ingress-seed",
            &format!("cell-b=http://{door},model-b"),
        ],
        &[],
    )
    .await;

    // Asked on this machine, in the clear and with the token, as any local client asks; what
    // it needs of the peer crosses to the network address.
    let ask = serde_json::json!({ "prompt": "Hello.", "model_id": "model-b" });
    let (status, reply) = in_the_clear(node.ingress, &ask, SECRET)
        .await
        .expect("the node answers");
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["served_by"], serde_json::json!("cell-b"), "{reply}");
    assert_eq!(reply["forwarded"], serde_json::json!(true), "{reply}");

    // The same question put to the peer in the clear from "another machine", with the right
    // token in it: turned away before it is read as a question.
    let (status, reply) = in_the_clear(door, &ask, SECRET)
        .await
        .expect("the peer says why");
    assert_eq!(status, 400, "IN THE CLEAR: {reply}");
    assert!(reply.get("text").is_none(), "IN THE CLEAR: {reply}");
    assert!(reply.to_string().contains("TLS"), "it says why: {reply}");
    drop((node, peer));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_with_another_token_does_not_reach_it() {
    let Some(address) = on_the_network() else {
        eprintln!("NOT RUN: this machine has no address on a network");
        return;
    };
    let door = a_door_on_the_network(address);
    let peer = intentar_arrancar_en(
        "cell-b",
        "model-b",
        door,
        &["--mock-backend", "--token", SECRET],
        &[],
    )
    .await
    .expect("the peer starts");
    let stranger = arrancar(
        "cell-x",
        "model-x",
        &[
            "--token",
            "another-token-of-another-tissue-as-long",
            "--ingress-seed",
            &format!("cell-b=http://{door},model-b"),
        ],
        &[],
    )
    .await;
    let ask = serde_json::json!({ "prompt": "Hello.", "model_id": "model-b" });
    let (status, reply) = in_the_clear(
        stranger.ingress,
        &ask,
        "another-token-of-another-tissue-as-long",
    )
    .await
    .expect("the stranger answers its own caller");
    assert_ne!(status, 200, "A STRANGER WAS SERVED: {reply}");
    assert_ne!(
        reply["served_by"],
        serde_json::json!("cell-b"),
        "A STRANGER WAS SERVED: {reply}"
    );
    drop((stranger, peer));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_terminal_client_reaches_a_node_on_the_network_with_the_token() {
    let Some(address) = on_the_network() else {
        eprintln!("NOT RUN: this machine has no address on a network");
        return;
    };
    let door = a_door_on_the_network(address);
    let node = intentar_arrancar_en(
        "cell-b",
        "model-b",
        door,
        &["--mock-backend", "--token", SECRET],
        &[],
    )
    .await
    .expect("the node starts");
    let url = format!("http://{door}");
    let binary = env!("CARGO_BIN_EXE_hecate-node");
    let with = Command::new(binary)
        .args(["ask", "--node", &url, "--token", SECRET, "Hello."])
        .env_remove("HECATE_TOKEN")
        .env_remove("HECATE_PLAIN_LAN")
        .output()
        .expect("run ask");
    assert!(
        with.status.success(),
        "{}",
        String::from_utf8_lossy(&with.stderr)
    );
    let without = Command::new(binary)
        .args(["ask", "--node", &url, "Hello."])
        .env_remove("HECATE_TOKEN")
        .env_remove("HECATE_PLAIN_LAN")
        .output()
        .expect("run ask");
    assert!(!without.status.success(), "without the token it is refused");
    drop(node);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_old_way_is_kept_for_who_asks_for_it() {
    let Some(address) = on_the_network() else {
        eprintln!("NOT RUN: this machine has no address on a network");
        return;
    };
    let door = a_door_on_the_network(address);
    let peer = intentar_arrancar_en(
        "cell-b",
        "model-b",
        door,
        &["--mock-backend", "--token", SECRET, "--plain-lan"],
        &[],
    )
    .await
    .expect("the peer starts");
    let ask = serde_json::json!({ "prompt": "Hello." });
    let (status, reply) = in_the_clear(door, &ask, SECRET)
        .await
        .expect("the peer answers");
    assert_eq!(status, 200, "{reply}");
    let (status, _) = in_the_clear(door, &ask, "a guess")
        .await
        .expect("the peer answers");
    assert_eq!(status, 401);
    drop(peer);
}

#[test]
fn a_token_made_by_the_machine_is_long_and_never_the_same() {
    let binary = env!("CARGO_BIN_EXE_hecate-node");
    let one = Command::new(binary).arg("token").output().expect("run");
    let other = Command::new(binary).arg("token").output().expect("run");
    let (one, other) = (
        String::from_utf8_lossy(&one.stdout).trim().to_owned(),
        String::from_utf8_lossy(&other.stdout).trim().to_owned(),
    );
    assert!(one.len() >= 43, "{one}");
    assert_ne!(one, other);
}

/// Runs `hecate-node ask` against `door` with `token`: whether it was answered, and by whom.
fn asked_with(door: SocketAddr, token: &str, model: &str) -> (bool, String) {
    let ran = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args(["ask", "--node", &format!("http://{door}"), "--token", token])
        .args(["--model", model, "--json", "Hello."])
        .env_remove("HECATE_TOKEN")
        .env_remove("HECATE_TOKEN_OLD")
        .env_remove("HECATE_PLAIN_LAN")
        .output()
        .expect("run ask");
    (
        ran.status.success(),
        String::from_utf8_lossy(&ran.stdout).into_owned(),
    )
}

/// What `/health` of the node at `door`, on this machine, says of its token.
fn token_in_health(door: SocketAddr, token: &str) -> serde_json::Value {
    use std::io::{Read as _, Write as _};
    let mut stream = std::net::TcpStream::connect(door).expect("the door is there");
    write!(
        stream,
        "GET /health HTTP/1.1\r\nHost: {door}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"
    )
    .expect("asked");
    let mut reply = String::new();
    stream.read_to_string(&mut reply).expect("answered");
    let body = reply
        .find('{')
        .zip(reply.rfind('}'))
        .map_or("", |(from, to)| &reply[from..=to]);
    let health: serde_json::Value =
        serde_json::from_str(body).unwrap_or_else(|_| panic!("health is not JSON: {reply}"));
    health["tissue"]["token"].clone()
}

const OLD: &str = "the-token-the-tissue-is-leaving-long-enough";
const NEW: &str = "the-token-the-tissue-is-moving-to-as-long..";

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_token_is_changed_one_node_at_a_time_and_the_tissue_is_never_stopped() {
    let Some(address) = on_the_network() else {
        eprintln!("NOT RUN: this machine has no address on a network");
        return;
    };
    // Three nodes "on other machines", at three steps of the change: one not yet moved, one
    // moving, one that has finished. And one on this machine that has not been moved either.
    let before = a_door_on_the_network(address);
    let between = a_door_on_the_network(address);
    let after = a_door_on_the_network(address);
    let not_yet = intentar_arrancar_en(
        "cell-old",
        "model-old",
        before,
        &["--mock-backend", "--token", OLD],
        &[],
    )
    .await
    .expect("the node not yet moved starts");
    let moving = intentar_arrancar_en(
        "cell-both",
        "model-both",
        between,
        &["--mock-backend", "--token", NEW, "--token-old", OLD],
        &[],
    )
    .await
    .expect("the node that is moving starts");
    let finished = intentar_arrancar_en(
        "cell-new",
        "model-new",
        after,
        &["--mock-backend", "--token", NEW],
        &[],
    )
    .await
    .expect("the node that has finished starts");
    let beside = arrancar("cell-beside", "model-beside", &["--token", OLD], &[]).await;
    // A node that is moving, asked on this machine, with every other as its peer.
    let node = arrancar(
        "cell-a",
        "model-a",
        &[
            "--token",
            NEW,
            "--token-old",
            OLD,
            "--ingress-seed",
            &format!("cell-old=http://{before},model-old"),
            "--ingress-seed",
            &format!("cell-both=http://{between},model-both"),
            "--ingress-seed",
            &format!("cell-new=http://{after},model-new"),
            "--ingress-seed",
            &format!("cell-beside=http://{},model-beside", beside.ingress),
        ],
        &[],
    )
    .await;

    // It reaches all of them: the one that holds only the old token, the one that holds
    // both, the one that holds only the new, and the one beside it on this machine that
    // answers `401` to the new token. Its own callers may hold either.
    for (model, cell, token) in [
        ("model-old", "cell-old", NEW),
        ("model-both", "cell-both", OLD),
        ("model-new", "cell-new", NEW),
        ("model-beside", "cell-beside", OLD),
    ] {
        let ask = serde_json::json!({ "prompt": "Hello.", "model_id": model });
        let (status, reply) = in_the_clear(node.ingress, &ask, token)
            .await
            .expect("the node answers");
        assert_eq!(status, 200, "{model}: {reply}");
        assert_eq!(reply["served_by"], serde_json::json!(cell), "{reply}");
    }
    let ask = serde_json::json!({ "prompt": "Hello." });
    let (status, _) = in_the_clear(node.ingress, &ask, "a guess")
        .await
        .expect("the node answers");
    assert_eq!(status, 401, "a third token is nobody's");

    // How a person sees where the change is: the node that is moving says it still takes
    // the old token, the one beside it that has not moved holds the token the other is
    // leaving, and neither token is shown.
    let (of_moving, of_beside) = (
        token_in_health(node.ingress, NEW),
        token_in_health(beside.ingress, OLD),
    );
    assert_eq!(
        of_moving["takes_the_old_token"],
        serde_json::json!(true),
        "{of_moving}"
    );
    assert_eq!(
        of_beside["takes_the_old_token"],
        serde_json::json!(false),
        "{of_beside}"
    );
    assert_eq!(
        of_moving["leaving"], of_beside["mark"],
        "{of_moving} {of_beside}"
    );
    assert_ne!(of_moving["mark"], of_beside["mark"]);
    assert!(!of_moving.to_string().contains(NEW) && !of_moving.to_string().contains(OLD));

    // From another machine: the node that is moving is reached with either token.
    assert!(
        asked_with(between, OLD, "model-both").0,
        "the old token, while it changes"
    );
    assert!(
        asked_with(between, NEW, "model-both").0,
        "the new token, while it changes"
    );
    // The one not yet moved knows only the old; the one that has finished only the new: when
    // the last node has finished, whoever holds the old token is outside.
    assert!(asked_with(before, OLD, "model-old").0);
    assert!(!asked_with(before, NEW, "model-old").0);
    assert!(asked_with(after, NEW, "model-new").0);
    assert!(
        !asked_with(after, OLD, "model-new").0,
        "THE OLD TOKEN STILL OPENS A NODE THAT HAS LEFT IT"
    );
    drop((node, beside, finished, moving, not_yet));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_a_node_announces_reaches_a_node_on_another_machine() {
    let Some(address) = on_the_network() else {
        eprintln!("NOT RUN: this machine has no address on a network");
        return;
    };
    // The listener is told of nobody. The announcer is told of the listener and announces
    // itself: over the tissue's TLS the token is not sent, and the door of announcements
    // asked for it (4.17.0 turned every announcement between machines away).
    let listener_door = a_door_on_the_network(address);
    let announcer_door = a_door_on_the_network(address);
    let listener = intentar_arrancar_en(
        "cell-b",
        "model-b",
        listener_door,
        &["--mock-backend", "--token", SECRET, "--gossip-ingest"],
        &[],
    )
    .await
    .expect("the listener starts");
    let announcer = intentar_arrancar_en(
        "cell-a",
        "model-a",
        announcer_door,
        &[
            "--mock-backend",
            "--token",
            SECRET,
            "--gossip-emit",
            "--gossip-interval-ms",
            "200",
            "--gossip-host",
            &address.to_string(),
            "--ingress-seed",
            &format!("cell-b=http://{listener_door},model-b"),
        ],
        &[],
    )
    .await
    .expect("the announcer starts");
    let started = std::time::Instant::now();
    let mut served = String::new();
    while started.elapsed() < Duration::from_secs(30) {
        let (answered, reply) = asked_with(listener_door, SECRET, "model-a");
        if answered && reply.contains("cell-a") {
            served = reply;
            break;
        }
        tokio::time::sleep(Duration::from_millis(500)).await;
    }
    assert!(
        served.contains("cell-a"),
        "NOT HEARD: the listener never learnt of the node that announced itself to it"
    );
    drop((announcer, listener));
}
