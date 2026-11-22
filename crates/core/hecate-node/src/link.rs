//! The door of a cell over another kind of link: WiFi, Bluetooth, mobile, LoRa.
//!
//! The vision's point 7: the tissue runs over whatever network there is. The transports for
//! those links (`mesh_worker_net::wifi`, `bluetooth`, `movil`) segment a message to what the
//! link carries, number the pieces and put them together at the other end; they were offered
//! only to the plane that moves tensors, and no question between two cells ever crossed them.
//!
//! Here a cell can open its door over one of them as well (`--link <kind>`), and a cell that
//! was told to prefer that link (`--prefer-link <kind>`) asks its peers through it once it has
//! read, in a peer's `/health`, that the peer listens there. What crosses is what crosses the
//! ordinary door: one request, one reply, byte for byte, each as one message of the link.
//!
//! # What is not exercised
//!
//! The medium. There is no radio on the machine these transports were written on, and each of
//! them says so (`radio_ejercida()` is `false`): the segmenting, the numbering and the
//! reassembly run over a local socket. What is shown here is that a question between two cells
//! survives being cut into the pieces such a link carries; what a real radio does to it has not
//! been seen.

use std::collections::BTreeMap;
use std::net::SocketAddr;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use mesh_worker_net::backend::BackendError;
use mesh_worker_net::backend::http::{self, HttpResponse};
use mesh_worker_net::{TransportConnector, TransportListener};
use serde_json::{Value, json};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

use crate::ingress::IngressState;

/// A kind of link a cell's door can be opened over, besides the ordinary one.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Link {
    /// WiFi: the frame of Ethernet, with lost pieces sent again one by one.
    Wifi,
    /// Bluetooth Low Energy: fourteen bytes of a message at a time.
    Bluetooth,
    /// A mobile link: a small frame and some loss.
    Mobile,
    /// LoRa: datagrams of 255 bytes, each acknowledged and sent again when it is not.
    Lora,
}

/// How long a LoRa datagram waits for its acknowledgement, and how many times it is sent
/// again: the values the data plane uses for the same transport.
const LORA_ACKNOWLEDGED_WITHIN: Duration = Duration::from_millis(200);
const LORA_SENT_AGAIN: u32 = 5;

/// How long one request and its reply may take over a link before the door moves on.
const CONVERSATION: Duration = Duration::from_secs(120);

/// The most a reply or a request that crosses a link may weigh.
const LARGEST_MESSAGE: usize = 32 * 1024 * 1024;

/// Messages this node sent over a link, by link.
static SENT: Mutex<BTreeMap<Link, u64>> = Mutex::new(BTreeMap::new());
/// Requests this node served over a link.
static SERVED: AtomicU64 = AtomicU64::new(0);
/// The link this node prefers to ask its peers through, if it was told one.
static PREFERRED: Mutex<Option<Link>> = Mutex::new(None);
/// The link this node's own door is open over, and its port there, once it is.
static LISTENING: Mutex<Option<(Link, u16)>> = Mutex::new(None);
/// The peers (`host`, port of their ordinary door) known to listen on a link, and where.
static PEERS: Mutex<BTreeMap<(String, u16), (Link, u16)>> = Mutex::new(BTreeMap::new());

impl Link {
    /// Reads `wifi`, `bluetooth` (or `ble`) or `mobile`.
    ///
    /// # Errors
    /// A sentence for the operator when the word names no link.
    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "wifi" => Ok(Self::Wifi),
            "bluetooth" | "ble" => Ok(Self::Bluetooth),
            "mobile" | "movil" => Ok(Self::Mobile),
            "lora" => Ok(Self::Lora),
            other => Err(format!(
                "{other:?} is not a link: use `wifi`, `bluetooth`, `mobile` or `lora`"
            )),
        }
    }

    /// The name of the link, as it is published.
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Wifi => "wifi",
            Self::Bluetooth => "bluetooth",
            Self::Mobile => "mobile",
            Self::Lora => "lora",
        }
    }

    fn connector(self) -> Box<dyn TransportConnector> {
        match self {
            Self::Wifi => Box::new(mesh_worker_net::wifi::WifiConnector),
            Self::Bluetooth => Box::new(mesh_worker_net::bluetooth::BtConnector::nuevo()),
            Self::Mobile => Box::new(mesh_worker_net::movil::MovilConnector),
            Self::Lora => Box::new(mesh_worker_net::udp::UdpConnector::new(
                mesh_worker_net::udp::Mtu::LoRa,
                LORA_ACKNOWLEDGED_WITHIN,
                LORA_SENT_AGAIN,
            )),
        }
    }

    async fn listener(self, address: SocketAddr) -> Result<Box<dyn TransportListener>, String> {
        let said = |error: mesh_worker_net::TransportError| error.to_string();
        Ok(match self {
            Self::Wifi => Box::new(
                mesh_worker_net::wifi::WifiListener::bind(address)
                    .await
                    .map_err(said)?,
            ),
            Self::Bluetooth => Box::new(
                mesh_worker_net::bluetooth::BtListener::bind(address)
                    .await
                    .map_err(said)?,
            ),
            Self::Mobile => Box::new(
                mesh_worker_net::movil::MovilListener::bind(address)
                    .await
                    .map_err(said)?,
            ),
            Self::Lora => Box::new(
                mesh_worker_net::udp::UdpListener::bind(address, mesh_worker_net::udp::Mtu::LoRa)
                    .map_err(said)?,
            ),
        })
    }
}

/// Tells this node which link to ask its peers through, when they listen on it.
pub fn prefer(link: Link) {
    if let Ok(mut preferred) = PREFERRED.lock() {
        *preferred = Some(link);
    }
}

/// Reads from a peer's `/health` the link it listens on, and remembers it for that address.
pub fn learn_from_health(host: &str, port: u16, health: &Value) {
    let found = health["link"]["name"]
        .as_str()
        .and_then(|name| Link::parse(name).ok())
        .zip(
            health["link"]["port"]
                .as_u64()
                .and_then(|port| u16::try_from(port).ok()),
        );
    if let Ok(mut peers) = PEERS.lock() {
        match found {
            Some(link) => {
                peers.insert((host.to_owned(), port), link);
            }
            None => {
                peers.remove(&(host.to_owned(), port));
            }
        }
    }
}

/// The link and the address to reach a peer through, when this node prefers a link and the
/// peer is known to listen on that one.
#[must_use]
pub fn towards(host: &str, port: u16) -> Option<(Link, SocketAddr)> {
    let preferred = (*PREFERRED.lock().ok()?)?;
    let (link, link_port) = *PEERS.lock().ok()?.get(&(host.to_owned(), port))?;
    if link != preferred {
        return None;
    }
    let address = std::net::ToSocketAddrs::to_socket_addrs(&(host, link_port))
        .ok()?
        .next()?;
    Some((link, address))
}

/// One request and its reply over a link: the request as one message, the reply as another.
///
/// # Errors
/// [`BackendError::Transport`] when the link fails or the peer does not answer in time;
/// [`BackendError::Protocol`] when what came back is not a reply.
pub async fn exchange(
    link: Link,
    peer: SocketAddr,
    request: &str,
    deadline: Duration,
) -> Result<HttpResponse, BackendError> {
    let failed = |error: mesh_worker_net::TransportError| {
        BackendError::Transport(format!(
            "the {} link to {peer} failed: {error}",
            link.name()
        ))
    };
    let over_the_link = async {
        let mut stream = link.connector().connect(peer).await.map_err(failed)?;
        stream
            .send_frame(request.as_bytes())
            .await
            .map_err(failed)?;
        let reply = stream.recv_frame().await.map_err(failed)?;
        let _ = stream.close().await;
        Ok::<Vec<u8>, BackendError>(reply)
    };
    let reply = tokio::time::timeout(deadline, over_the_link)
        .await
        .map_err(|_| {
            BackendError::Transport(format!(
                "the peer did not answer over the {} link in {} ms",
                link.name(),
                deadline.as_millis()
            ))
        })??;
    if let Ok(mut sent) = SENT.lock() {
        *sent.entry(link).or_default() += 1;
    }
    // What came back is the reply of the ordinary door, byte for byte: it is read by the same
    // reader, from memory.
    let (mut here, mut there) = tokio::io::duplex(request.len().max(reply.len()) + 4096);
    tokio::spawn(async move {
        let mut asked = Vec::new();
        let _ = there.read_buf(&mut asked).await;
        let _ = there.write_all(&reply).await;
        let _ = there.shutdown().await;
    });
    http::intercambiar_sobre(&mut here, request).await
}

/// Opens the door of this cell over a link and serves what arrives, until the process ends.
///
/// # Errors
/// A sentence for the operator when the link cannot be listened on.
pub async fn serve(
    link: Link,
    address: SocketAddr,
    state: Arc<IngressState>,
) -> Result<u16, String> {
    let listener = link.listener(address).await?;
    let port = listener
        .local_addr()
        .map_err(|error| error.to_string())?
        .port();
    if let Ok(mut listening) = LISTENING.lock() {
        *listening = Some((link, port));
    }
    tokio::spawn(async move {
        loop {
            let Ok(mut stream) = listener.accept().await else {
                tokio::time::sleep(Duration::from_millis(50)).await;
                continue;
            };
            // One conversation at a time: these links share one socket among whoever is
            // talking, and a second listener on it would take the pieces of the first.
            let conversation = async {
                let Ok(request) = stream.recv_frame().await else {
                    return;
                };
                // The request is served by the door the node always had, from memory.
                let (mut asked, mut served) = tokio::io::duplex(LARGEST_MESSAGE);
                if asked.write_all(&request).await.is_err() {
                    return;
                }
                let _ = crate::ingress::serve_one(&mut served, &state).await;
                drop(served);
                let mut reply = Vec::new();
                if asked.read_to_end(&mut reply).await.is_ok()
                    && stream.send_frame(&reply).await.is_ok()
                {
                    SERVED.fetch_add(1, Ordering::Relaxed);
                }
            };
            let _ = tokio::time::timeout(CONVERSATION, conversation).await;
            let _ = stream.close().await;
        }
    });
    Ok(port)
}

/// What this node has sent and served over links, as `/health` publishes it.
#[must_use]
pub fn published() -> Value {
    let sent: serde_json::Map<String, Value> = SENT
        .lock()
        .map(|sent| {
            sent.iter()
                .map(|(link, count)| (link.name().to_owned(), json!(count)))
                .collect()
        })
        .unwrap_or_default();
    let listening = LISTENING.lock().ok().and_then(|listening| *listening);
    json!({
        // The link this cell's door is open over, and where: what a peer reads to ask there.
        "name": listening.map(|(link, _)| link.name()),
        "port": listening.map(|(_, port)| port),
        "sent": sent,
        "served": SERVED.load(Ordering::Relaxed),
        "radio_exercised": false,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_link_is_named_and_a_peer_is_reached_through_it_only_when_it_listens_there() {
        assert_eq!(Link::parse("WiFi"), Ok(Link::Wifi));
        assert_eq!(Link::parse("ble"), Ok(Link::Bluetooth));
        assert_eq!(Link::parse("mobile").map(Link::name), Ok("mobile"));
        assert!(Link::parse("smoke").is_err());
        // A peer that says nothing of a link is asked through its ordinary door.
        learn_from_health("203.0.113.7", 8080, &json!({ "alive": true }));
        prefer(Link::Wifi);
        assert_eq!(towards("203.0.113.7", 8080), None);
        // One that listens on the link this node prefers is asked there.
        learn_from_health(
            "203.0.113.7",
            8080,
            &json!({ "link": { "name": "wifi", "port": 9080 } }),
        );
        let (link, address) = towards("203.0.113.7", 8080).expect("it listens there");
        assert_eq!((link, address.port()), (Link::Wifi, 9080));
        // One that listens on another link is not: a cell is not asked over a link it has not.
        learn_from_health(
            "203.0.113.8",
            8080,
            &json!({ "link": { "name": "bluetooth", "port": 9081 } }),
        );
        assert_eq!(towards("203.0.113.8", 8080), None);
    }
}
