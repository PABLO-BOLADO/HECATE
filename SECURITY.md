# Security policy

## Reporting a vulnerability

Use GitHub's private vulnerability reporting, which is enabled on this
repository:

<https://github.com/PABLO-BOLADO/HECATE/security/advisories/new>

Do not open a public issue for a vulnerability, and do not paste credentials or
exploit details into a public thread. Reports go through the advisory form
above, which is private until a fix is published.

Please include the affected component, the version or commit, the steps to
reproduce and the impact you observed. If the report concerns
`hecateforge.com`, say so explicitly: the site and the runtime are two
different attack surfaces.

## What the public site is

`hecateforge.com` is a **static** site: HTML, CSS and JavaScript files served by
Cloudflare Pages. It has no server-side runtime.

That is not a claim, it is enforced and measured:

| Property | How it is enforced |
| --- | --- |
| No PHP, ASP, JSP, CGI or any server-side language in the published tree | the site repository's `security-check.mjs` fails its build on any such file |
| No Cloudflare Functions, no `_worker.js`, no `_middleware.js` | same gate, in PABLO-BOLADO/HECATE_FORGE_WEB where the site is built |
| No injection sink in the bundle | no `innerHTML`, `outerHTML`, `document.write`, `eval`, `new Function` or `javascript:` URL anywhere |
| No form, so nothing posts anywhere | the gate rejects `<form>` in any document |
| No third-party request | `Content-Security-Policy` with `default-src 'none'` and `connect-src 'none'`, plus `external-check.mjs` in the site repository |
| No inline script except one hash-pinned bootstrap | `script-src 'self' 'sha256-…'`, verified by `csp-hash.mjs` in the site repository |
| No inline style, no inline event handler | `style-src 'self'`, and the gate rejects `on*=` attributes |
| Every internal link is same-origin or GitHub, always with `rel="noopener"` | the gate checks every `<a>` |

The usual PHP vulnerability classes (file inclusion, unserialize, uploaded
executables, `eval` of request data) cannot exist on this site because there is
no PHP interpreter and no request handler. This is a structural property, not a
hardening step.

## Response headers in production

Verified against `https://hecateforge.com/`:

```
Content-Security-Policy: default-src 'none'; script-src 'self' 'sha256-…'; style-src 'self';
  img-src 'self' data:; font-src 'none'; connect-src 'none'; object-src 'none';
  worker-src 'none'; manifest-src 'self'; base-uri 'none'; form-action 'none';
  frame-ancestors 'none'; upgrade-insecure-requests
Strict-Transport-Security: max-age=63072000; includeSubDomains
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Resource-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
Permissions-Policy: accelerometer=(), autoplay=(), bluetooth=(), camera=(), display-capture=(),
  encrypted-media=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), midi=(),
  payment=(), publickey-credentials-get=(), screen-wake-lock=(), serial=(), usb=(),
  xr-spatial-tracking=()
```

Zone settings on `hecateforge.com`: SSL mode `Full (strict)`, *Always Use
HTTPS* on, minimum TLS `1.2`, and a 301 from `www` to the apex.

## What is not covered by the site

The site is one surface. The rest of the project is ordinary software and is
reviewed as such:

- The Rust control plane and the Python data plane bind to loopback by default.
  Exposing them to a network is an explicit, documented decision per deployment.
- There is no authentication layer in HECATE. Do not put an unauthenticated
  `hecate-node` on a public interface.
- Credentials never live in this repository. Deploy authentication is the
  operator's Wrangler session or a token in the environment.

### Transport encryption, as of `v3.2.0`

| Surface | Encrypted | Authenticated peer |
| --- | --- | --- |
| Ingress HTTP (`--ingress`) | **Yes**, with `--tls-cert` / `--tls-key`. Off by default | With `--tls-client-ca`: client certificate required. Off by default |
| Gossip route (`POST /v1/gossip`) | Only when TLS is on | Yes: ed25519 signature |
| Data plane frames (`--listen`) | Only with `--transport quic` (QUIC carries TLS 1.3) | Optional certificate (`--quic-cert`) |
| Public site (`hecateforge.com`) | Yes, Cloudflare *Full (strict)* | n/a (static) |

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
