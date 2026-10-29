# Security policy

## Reporting a vulnerability

Use GitHub's private vulnerability reporting, which is enabled on this
repository:

<https://github.com/PABLO-BOLADO/HECATE/security/advisories/new>

Do not open a public issue for a vulnerability, and do not paste credentials or
exploit details into a public thread. Reports go through the advisory form
above, which is private until a fix is published.

Please include the affected component, the version or commit, the steps to
reproduce and the impact you observed.

## What is not covered

The site is one surface. The rest of the project is ordinary software and is
reviewed as such:

- The Rust control plane and the Python data plane bind to loopback by default.
  Exposing them to a network is an explicit, documented decision per deployment.
- There is no authentication layer in HECATE. Do not put an unauthenticated
  `hecate-node` on a public interface.
- Credentials never live in this repository. Any deploy credential is an environment
  variable on the operator's machine, never a file under version control.

### Transport encryption, as of `v3.2.0`

| Surface | Encrypted | Authenticated peer |
| --- | --- | --- |
| Ingress HTTP (`--ingress`) | **Yes**, with `--tls-cert` / `--tls-key`. Off by default | With `--tls-client-ca`: client certificate required. Off by default |
| Gossip route (`POST /v1/gossip`) | Only when TLS is on | Yes: ed25519 signature |
| Data plane frames (`--listen`) | Only with `--transport quic` (QUIC carries TLS 1.3) | Optional certificate (`--quic-cert`) |

Two consequences worth stating plainly, because a table can be read as a promise:

1. **TLS on the ingress is off unless the operator turns it on.** A prompt sent to a node started
   without `--tls-cert` travels in clear text on the LAN. `/health` reports `tls_enabled` so the
   operator can check instead of assume.
2. **Client authentication is off unless the operator turns it on**, and turning it on requires
   mTLS — see below.

### Mutual TLS on the ingress, as of `v3.2.0`

```bash
hecate-node serve ... --tls-cert nodo.crt --tls-key nodo.key --tls-client-ca clientes-ca.crt
```

With `--tls-client-ca`, the server asks for a client certificate during the handshake and rejects
any client that cannot present one chaining to that CA. Without the flag, nothing changes: the
port is encrypted and open to anyone who can reach it.

What this buys: **the port stops being open to anyone on the LAN.** What it does **not** buy:

- **No per-user authorisation.** `rustls` validates the chain and does not look at the *subject*.
  Every certificate issued by the same CA is equally valid, with the same permissions. Anything
  finer has to be built on top; this does not pretend to be it.
- **No protection against a stolen client key.** The certificate is the identity; whoever holds the
  key is that client.
- **No protection if the CA itself is the attacker's.** A CA you did not intend to trust, trusted,
  authenticates whoever it likes.

Operational notes, measured rather than assumed:

- **TLS 1.3 completes the client handshake before the server rejects it.** A client with no
  certificate sees a successful `connect()` and then an alert or a silent close on the first
  request. Do not build a health check that only tests the handshake.
- **A leaf certificate passed as `--tls-client-ca` is accepted when loading.** `webpki` treats
  whatever it is given as a trust anchor and does not check `basicConstraints`. The mistake is
  silent until the first client tries to authenticate; it is tested and documented in
  `crates/core/hecate-node/src/tls.rs` rather than papered over.
- `--tls-client-ca` **without** `--tls-cert`/`--tls-key` refuses to start. Mutual TLS needs a
  server certificate to offer.

The client certificate must carry `extendedKeyUsage = clientAuth`; `webpki` checks the usage and not
only the chain.

Decision and reopening conditions in [ADR 0021](docs/adr/0021-tls-ingress.md).

## Supported versions

Fixes land on `main` and in the next tag. The version currently published on the
site is the one in `[workspace.package] version` of `Cargo.toml`.
