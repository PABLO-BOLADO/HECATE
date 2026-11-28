//! The TLS of a tissue: what two machines that hold the same token speak to each other, with
//! nothing else for the operator to do.
//!
//! # Why it exists
//!
//! Between machines everything crossed in the clear unless the operator made certificates and
//! named them at every node, and the token of the tissue was sent to every peer as it is. A
//! tissue of one machine never left the loopback; a second machine does (report, 23.51).
//!
//! # What it is
//!
//! Every node that holds the token derives **the same certificate authority** from it, makes
//! itself a certificate signed by that authority when it starts, and accepts from another
//! machine only a caller that presents one: TLS 1.3 on both sides, verified on both sides.
//! Nothing is exchanged beforehand and nothing is kept on disk. Two outside reviewers, asked
//! blind which of three designs to build first, both said this one, and both said what it is
//! not, which is written here so that nobody takes it for more.
//!
//! # What it is not
//!
//! * **It tells the tissue from the rest, not one node from another.** Whoever holds the token
//!   can make a certificate for any node. A machine that is lost, or a guest who had the token,
//!   is shut out by changing the token on every node and by nothing else.
//! * **It is as strong as the token.** Whoever can connect to a node sees a certificate, and can
//!   try tokens against it at his own pace without asking the node again. The derivation is
//!   slow on purpose and that only raises the cost of each try: a short or a memorable token
//!   is found. [`looks_weak`] says so when the node starts.
//! * It says nothing of what a member of the tissue announces: gossip is as it was.
//!
//! # Dates and names
//!
//! The certificates are valid from 1975 to 4096 and carry one fixed name, [`NAME`]: a board
//! with no clock and a machine whose address changes are verified like any other. The name
//! says "a node of this tissue" and not which.

use std::sync::Arc;

use tokio_rustls::TlsAcceptor;
use tokio_rustls::rustls::pki_types::{CertificateDer, PrivateKeyDer, PrivatePkcs8KeyDer};
use tokio_rustls::rustls::server::WebPkiClientVerifier;
use tokio_rustls::rustls::{ClientConfig, RootCertStore, ServerConfig};

/// The one name every certificate of a tissue carries and every node verifies.
pub const NAME: &str = "tissue.hecate";

/// What the authority is derived with: the token is the secret, this says what it is for. A
/// change here makes another authority, and nodes on either side of it do not know each other.
const PURPOSE: &[u8] = b"hecate tissue authority v1";

/// How many rounds of the derivation. It is paid once, when a node starts.
const ROUNDS: u32 = 600_000;

/// The PKCS#8 of an Ed25519 private key is these bytes and then its 32-byte seed.
const ED25519_PKCS8_HEAD: [u8; 16] = [
    0x30, 0x2e, 0x02, 0x01, 0x00, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x04, 0x22, 0x04, 0x20,
];

/// Under how many characters a token is said to be weak. A token made by a machine with 128
/// bits in it is 22 characters in base 64 and 32 in hexadecimal.
const SHORT_TOKEN: usize = 22;

/// What a node of the tissue speaks TLS with: how it accepts a caller from another machine,
/// and how it calls one.
#[derive(Clone)]
pub struct Identity {
    /// Accepts only a caller with a certificate of the tissue's authority.
    pub acceptor: TlsAcceptor,
    /// Verifies the peer against the tissue's authority and presents this node's certificate.
    pub client: Arc<ClientConfig>,
}

impl std::fmt::Debug for Identity {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("Identity(of the tissue)")
    }
}

/// A token made to be used: 32 bytes of the system's randomness, as text.
///
/// # Errors
///
/// When the system gives no randomness.
pub fn a_new_token() -> Result<String, String> {
    use base64::Engine as _;
    let mut bytes = [0u8; 32];
    ring::rand::SecureRandom::fill(&ring::rand::SystemRandom::new(), &mut bytes)
        .map_err(|_| "the system gave no randomness to make a token with".to_owned())?;
    Ok(base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(bytes))
}

/// Whether a token is too short to keep out someone who tries tokens against a certificate.
#[must_use]
pub fn looks_weak(token: &str) -> bool {
    token.trim().chars().count() < SHORT_TOKEN
}

/// The seed of the tissue's authority: the same for every node that holds `token`.
fn seed_of(token: &str) -> [u8; 32] {
    let mut seed = [0u8; 32];
    let rounds = std::num::NonZeroU32::new(ROUNDS).unwrap_or(std::num::NonZeroU32::MIN);
    ring::pbkdf2::derive(
        ring::pbkdf2::PBKDF2_HMAC_SHA256,
        rounds,
        PURPOSE,
        token.trim().as_bytes(),
        &mut seed,
    );
    seed
}

/// The identity of a node of the tissue whose token is `token`.
///
/// # Errors
///
/// A sentence for the operator when a certificate cannot be made or loaded; it does not happen
/// for any token.
pub fn of(token: &str) -> Result<Identity, String> {
    while_it_changes(token, None)
}

fn said(what: &str, error: &dyn std::fmt::Display) -> String {
    format!("the tissue's TLS: {what}: {error}")
}

/// The key of the authority of the tissue whose token is `token`.
fn authority_key_of(token: &str) -> Result<rcgen::KeyPair, String> {
    let seed = seed_of(token);
    let mut pkcs8 = ED25519_PKCS8_HEAD.to_vec();
    pkcs8.extend_from_slice(&seed);
    rcgen::KeyPair::from_pkcs8_der_and_sign_algo(
        &PrivatePkcs8KeyDer::from(pkcs8),
        &rcgen::PKCS_ED25519,
    )
    .map_err(|error| said("the authority's key", &error))
}

/// A mark of the tissue whose token is `token`, to tell one token from another without
/// showing either: sixteen hex digits of the authority's public key, which every peer of the
/// tissue sees anyway. Two nodes with the same mark hold the same token.
///
/// # Errors
/// As [`of`]; it does not happen for any token.
pub fn mark_of(token: &str) -> Result<String, String> {
    use std::fmt::Write as _;
    let key = authority_key_of(token)?;
    let digest = ring::digest::digest(&ring::digest::SHA256, key.public_key_raw());
    let mut mark = String::with_capacity(16);
    for byte in &digest.as_ref()[..8] {
        let _ = write!(mark, "{byte:02x}");
    }
    Ok(mark)
}

/// What the certificate of an authority says, whoever signs it.
fn authority_says() -> Result<rcgen::CertificateParams, String> {
    let mut authority = rcgen::CertificateParams::new(Vec::<String>::new())
        .map_err(|error| said("the authority", &error))?;
    authority.is_ca = rcgen::IsCa::Ca(rcgen::BasicConstraints::Constrained(0));
    authority.key_usages = vec![
        rcgen::KeyUsagePurpose::KeyCertSign,
        rcgen::KeyUsagePurpose::DigitalSignature,
    ];
    authority.distinguished_name = rcgen::DistinguishedName::new();
    authority
        .distinguished_name
        .push(rcgen::DnType::CommonName, "hecate tissue");
    Ok(authority)
}

/// The identity of a node while the token of its tissue is being changed from `old` to
/// `token`, or of a node whose token is `token` when `old` is `None`.
///
/// # Why a node holds two tokens for a while
///
/// The only remedy for a machine that is lost, or for a guest who was given the token, was to
/// stop every node and start each with another token: a tissue made not to depend on any one
/// node had to be taken down whole to shut one out (report, 23.63). With this a tissue is
/// moved to another token one node at a time, each restarted twice and the tissue never
/// stopped:
///
/// 1. each node is started again with the new token and the old one beside it
///    (`--token <new> --token-old <old>`);
/// 2. when every node has been, each is started again with the new one alone.
///
/// # How a node with both is known to every other
///
/// It holds one certificate, signed by the authority of the new token, and sends with it the
/// new authority's own certificate **signed by the old one**. A node that holds only the new
/// token verifies the first against its authority and ignores the second. A node that holds
/// only the old one, of this version or of 4.17, follows the second to the authority it
/// knows. And the node with both accepts a certificate of either authority. So at no step
/// are there two nodes of the tissue that cannot speak to each other, whatever the order
/// they are restarted in.
///
/// # What it does not do
///
/// While one node still holds the old token beside the new one, whoever holds the old token
/// is a member of the tissue as before: the old token is shut out when the **last** node has
/// been started without it, and not a moment sooner. Nothing here tells a node that the
/// others have finished; the operator is who knows.
///
/// # Errors
///
/// A sentence for the operator when a certificate cannot be made or loaded; it does not happen
/// for any token.
pub fn while_it_changes(token: &str, old: Option<&str>) -> Result<Identity, String> {
    let authority_key = authority_key_of(token)?;
    let authority = authority_says()?
        .self_signed(&authority_key)
        .map_err(|error| said("the authority's certificate", &error))?;
    // The authority being left, and this one's certificate as that one signs it.
    let leaving = match old.filter(|old| old.trim() != token.trim()) {
        Some(old) => {
            let old_key = authority_key_of(old)?;
            let old_authority = authority_says()?
                .self_signed(&old_key)
                .map_err(|error| said("the certificate of the authority being left", &error))?;
            let crossed = authority_says()?
                .signed_by(&authority_key, &old_authority, &old_key)
                .map_err(|error| said("signing the new authority with the old", &error))?;
            Some((old_authority, crossed))
        }
        None => None,
    };

    // This node's own key, new at every start and never written down.
    let own_key = rcgen::KeyPair::generate().map_err(|error| said("this node's key", &error))?;
    let mut own = rcgen::CertificateParams::new(vec![NAME.to_owned()])
        .map_err(|error| said("this node's certificate", &error))?;
    own.distinguished_name = rcgen::DistinguishedName::new();
    own.distinguished_name
        .push(rcgen::DnType::CommonName, "a node of the tissue");
    own.extended_key_usages = vec![
        rcgen::ExtendedKeyUsagePurpose::ServerAuth,
        rcgen::ExtendedKeyUsagePurpose::ClientAuth,
    ];
    let own = own
        .signed_by(&own_key, &authority, &authority_key)
        .map_err(|error| said("signing this node's certificate", &error))?;

    let mut chain: Vec<CertificateDer<'static>> = vec![own.der().clone()];
    if let Some((_, crossed)) = leaving.as_ref() {
        chain.push(crossed.der().clone());
    }
    let key = || PrivateKeyDer::Pkcs8(PrivatePkcs8KeyDer::from(own_key.serialize_der()));
    let mut roots = RootCertStore::empty();
    roots
        .add(authority.der().clone())
        .map_err(|error| said("trusting the authority", &error))?;
    if let Some((old_authority, _)) = leaving.as_ref() {
        roots
            .add(old_authority.der().clone())
            .map_err(|error| said("trusting the authority being left", &error))?;
    }
    let roots = Arc::new(roots);
    let provider = || Arc::new(tokio_rustls::rustls::crypto::ring::default_provider());

    let verifier = WebPkiClientVerifier::builder_with_provider(Arc::clone(&roots), provider())
        .build()
        .map_err(|error| said("verifying callers", &error))?;
    let server = ServerConfig::builder_with_provider(provider())
        .with_protocol_versions(&[&tokio_rustls::rustls::version::TLS13])
        .map_err(|error| said("the version of TLS", &error))?
        .with_client_cert_verifier(verifier)
        .with_single_cert(chain.clone(), key())
        .map_err(|error| said("this node's certificate at the door", &error))?;
    let client = ClientConfig::builder_with_provider(provider())
        .with_protocol_versions(&[&tokio_rustls::rustls::version::TLS13])
        .map_err(|error| said("the version of TLS", &error))?
        .with_root_certificates(roots)
        .with_client_auth_cert(chain, key())
        .map_err(|error| said("this node's certificate towards its peers", &error))?;
    Ok(Identity {
        acceptor: TlsAcceptor::from(Arc::new(server)),
        client: Arc::new(client),
    })
}

/// How this process accepts a caller from another machine, once `serve` has said so.
static DOOR: std::sync::OnceLock<TlsAcceptor> = std::sync::OnceLock::new();

/// Makes the door of this process speak the tissue's TLS to other machines.
pub fn open_the_door_with(acceptor: TlsAcceptor) {
    let _ = DOOR.set(acceptor);
}

/// How the door accepts a caller from another machine, when the tissue has its own TLS.
#[must_use]
pub fn door() -> Option<&'static TlsAcceptor> {
    DOOR.get()
}

/// What a caller from another machine is told, in the clear and with `400`, when it did not
/// speak the tissue's TLS to a node that does.
pub const NOTICE: &str = "this node speaks the tissue's TLS to other machines: call it from a \
                          node or a command of the tissue that holds the same --token, or from \
                          this machine itself; `--plain-lan` at the node keeps the old way";

/// Whether `host` is this machine itself: what is said to it never leaves the machine.
#[must_use]
pub fn is_this_machine(host: &str) -> bool {
    let host = host.trim_start_matches('[').trim_end_matches(']');
    host.eq_ignore_ascii_case("localhost")
        || host
            .parse::<std::net::IpAddr>()
            .is_ok_and(|address| address.is_loopback())
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    use tokio_rustls::TlsConnector;
    use tokio_rustls::rustls::pki_types::ServerName;

    /// One exchange between a door of `server` and a caller of `client`: what the caller read.
    async fn exchange(server: &Identity, client: Arc<ClientConfig>) -> Result<String, String> {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let acceptor = server.acceptor.clone();
        let door = tokio::spawn(async move {
            let (socket, _) = listener.accept().await.unwrap();
            let mut stream = acceptor.accept(socket).await.map_err(|e| e.to_string())?;
            let mut heard = [0u8; 5];
            stream
                .read_exact(&mut heard)
                .await
                .map_err(|e| e.to_string())?;
            stream
                .write_all(b"heard")
                .await
                .map_err(|e| e.to_string())?;
            let _ = stream.shutdown().await;
            Ok::<_, String>(())
        });
        let socket = tokio::net::TcpStream::connect(address).await.unwrap();
        let name = ServerName::try_from(NAME).unwrap();
        let said = async {
            let mut stream = TlsConnector::from(client)
                .connect(name, socket)
                .await
                .map_err(|e| e.to_string())?;
            stream
                .write_all(b"hello")
                .await
                .map_err(|e| e.to_string())?;
            let mut reply = String::new();
            stream
                .read_to_string(&mut reply)
                .await
                .map_err(|e| e.to_string())?;
            Ok::<_, String>(reply)
        }
        .await;
        let at_the_door = door.await.unwrap();
        said.and_then(|reply| at_the_door.map(|()| reply))
    }

    #[tokio::test]
    async fn two_nodes_with_the_same_token_know_each_other_and_no_other_does() {
        let token = "a token made by a machine, long enough";
        let (one, other) = (of(token).unwrap(), of(token).unwrap());
        // Two nodes, each with a key of its own, and nothing exchanged beforehand.
        assert_eq!(
            exchange(&one, Arc::clone(&other.client)).await.as_deref(),
            Ok("heard")
        );
        assert_eq!(
            exchange(&other, Arc::clone(&one.client)).await.as_deref(),
            Ok("heard")
        );
        // A node of another tissue is not served, and does not take this one for its own.
        let stranger = of("another token, of another tissue....").unwrap();
        assert!(exchange(&one, Arc::clone(&stranger.client)).await.is_err());
        assert!(exchange(&stranger, Arc::clone(&one.client)).await.is_err());
    }

    #[tokio::test]
    async fn a_node_with_both_tokens_speaks_to_the_old_and_to_the_new_and_they_not_to_each_other() {
        let (old, new) = (
            "the token the tissue is leaving, long enough",
            "the token the tissue is moving to, as long..",
        );
        let before = of(old).unwrap();
        let after = of(new).unwrap();
        let between = while_it_changes(new, Some(old)).unwrap();
        let again = while_it_changes(new, Some(old)).unwrap();
        for (door, caller, what) in [
            (
                &between,
                &before,
                "a node not yet moved calls one that is moving",
            ),
            (
                &before,
                &between,
                "a node that is moving calls one not yet moved",
            ),
            (
                &between,
                &after,
                "a node that has finished calls one that is moving",
            ),
            (
                &after,
                &between,
                "a node that is moving calls one that has finished",
            ),
            (&between, &again, "two nodes that are moving"),
        ] {
            assert_eq!(
                exchange(door, Arc::clone(&caller.client)).await.as_deref(),
                Ok("heard"),
                "{what}"
            );
        }
        // The old token alone and the new one alone are two tissues: when the last node has
        // left the old one, whoever holds it is outside.
        assert!(exchange(&after, Arc::clone(&before.client)).await.is_err());
        assert!(exchange(&before, Arc::clone(&after.client)).await.is_err());
        // And a third token is nobody to a node that holds two.
        let stranger = of("another token, of another tissue....").unwrap();
        assert!(
            exchange(&between, Arc::clone(&stranger.client))
                .await
                .is_err()
        );
        assert!(
            exchange(&stranger, Arc::clone(&between.client))
                .await
                .is_err()
        );
    }

    #[tokio::test]
    async fn a_caller_with_no_certificate_is_not_served() {
        let node = of("a token made by a machine, long enough").unwrap();
        // It takes any server and presents nothing: it knows no token.
        let nobody = ClientConfig::builder_with_provider(Arc::new(
            tokio_rustls::rustls::crypto::ring::default_provider(),
        ))
        .with_safe_default_protocol_versions()
        .unwrap()
        .dangerous()
        .with_custom_certificate_verifier(Arc::new(AnyServer))
        .with_no_client_auth();
        assert!(exchange(&node, Arc::new(nobody)).await.is_err());
    }

    #[test]
    fn the_authority_is_the_same_for_one_token_and_another_for_another() {
        assert_eq!(seed_of("one token"), seed_of("  one token\n"));
        assert_ne!(seed_of("one token"), seed_of("one tokem"));
    }

    #[test]
    fn a_short_token_is_said_to_be_weak() {
        assert!(looks_weak("s3cret"));
        assert!(!looks_weak("3q2-7wEAAAAAAAAAAAAAAA"));
    }

    #[test]
    fn this_machine_is_told_from_another() {
        for own in ["127.0.0.1", "localhost", "::1", "[::1]"] {
            assert!(is_this_machine(own), "{own}");
        }
        for other in ["192.168.1.20", "board.local", "10.0.0.2"] {
            assert!(!is_this_machine(other), "{other}");
        }
    }

    /// A caller that takes any server: only for asking whether a door serves one that
    /// presents no certificate.
    #[derive(Debug)]
    struct AnyServer;

    impl tokio_rustls::rustls::client::danger::ServerCertVerifier for AnyServer {
        fn verify_server_cert(
            &self,
            _: &CertificateDer<'_>,
            _: &[CertificateDer<'_>],
            _: &ServerName<'_>,
            _: &[u8],
            _: tokio_rustls::rustls::pki_types::UnixTime,
        ) -> Result<
            tokio_rustls::rustls::client::danger::ServerCertVerified,
            tokio_rustls::rustls::Error,
        > {
            Ok(tokio_rustls::rustls::client::danger::ServerCertVerified::assertion())
        }

        fn verify_tls12_signature(
            &self,
            _: &[u8],
            _: &CertificateDer<'_>,
            _: &tokio_rustls::rustls::DigitallySignedStruct,
        ) -> Result<
            tokio_rustls::rustls::client::danger::HandshakeSignatureValid,
            tokio_rustls::rustls::Error,
        > {
            Ok(tokio_rustls::rustls::client::danger::HandshakeSignatureValid::assertion())
        }

        fn verify_tls13_signature(
            &self,
            _: &[u8],
            _: &CertificateDer<'_>,
            _: &tokio_rustls::rustls::DigitallySignedStruct,
        ) -> Result<
            tokio_rustls::rustls::client::danger::HandshakeSignatureValid,
            tokio_rustls::rustls::Error,
        > {
            Ok(tokio_rustls::rustls::client::danger::HandshakeSignatureValid::assertion())
        }

        fn supported_verify_schemes(&self) -> Vec<tokio_rustls::rustls::SignatureScheme> {
            tokio_rustls::rustls::crypto::ring::default_provider()
                .signature_verification_algorithms
                .supported_schemes()
        }
    }
}
