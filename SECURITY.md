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
| No PHP, ASP, JSP, CGI or any server-side language in the published tree | `tools/web/security-check.mjs` fails the build on any such file |
| No Cloudflare Functions, no `_worker.js`, no `_middleware.js` | same gate, plus `wrangler pages dev` reports `No Functions` |
| No injection sink in the bundle | no `innerHTML`, `outerHTML`, `document.write`, `eval`, `new Function` or `javascript:` URL anywhere |
| No form, so nothing posts anywhere | the gate rejects `<form>` in any document |
| No third-party request | `Content-Security-Policy` with `default-src 'none'` and `connect-src 'none'`, plus `tools/web/external-check.mjs` |
| No inline script except one hash-pinned bootstrap | `script-src 'self' 'sha256-…'`, verified by `tools/web/csp-hash.mjs` |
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

## Supported versions

Fixes land on `main` and in the next tag. The version currently published on the
site is the one in `[workspace.package] version` of `Cargo.toml`.
