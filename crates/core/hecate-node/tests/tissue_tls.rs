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
