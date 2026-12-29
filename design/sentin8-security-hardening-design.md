# Sentin8 Security Hardening - Program Design

> Audience: maintainers and reviewers of the platform group. This program
> design specifies the target state that closes the findings of the platform
> security review, the fix for each finding, and the backlog stories that
> track them. Service-level detail lands in each affected repo's `DESIGN.md`
> in the same change as its code.

---

## 1. Summary

The platform's security model (`SECURITY.md`) rests on certificate-only
workload identity, one identity plane, live authorization, and
database-enforced tenant isolation. The review found places where the code
does not yet hold those lines. This document closes them at their target
state:

- The certificate authority issues server certificates only to an
  authenticated workload that is entitled to the hostname.
- A first-boot workload can enroll only the identities its own service owns.
- The BFF accepts cookie-authenticated requests only from the app origin it
  serves.
- No handler builds SQL from tenant input.
- No service starts on a placeholder key or silently weakens encryption at
  rest.
- Rate limiting keys on a client address the client cannot choose.
- A workload can read only the secrets it is a declared consumer of.
- No service answers a credentialed browser request from an origin it does
  not serve.
- A service targets a filesystem path, a socket or a URL only after the
  platform admits it.

Evidence levels used below: **Confirmed** means the behaviour was read in the
code at the cited location. **Assumed** means the design depends on a fact
that was not verified and is listed in §7. A second pass over the same code
(§3.22) added F17 - F22 and marked three of the original findings
incomplete. Live verification of those fixes added F23 and F24 (§3.22.7,
§3.22.8). All findings in this document are implemented; F17's two open
items were closed together with the rest (§3.22.1).

---

## 2. Findings Map

| # | Finding | Severity | Evidence | Owning repos | Section |
|---|---|---|---|---|---|
| F1 | Platform CA hands a certificate and private key for any fleet hostname to an unauthenticated caller | Critical | Confirmed | `sentin8-acme`, `sentin8-sdk` | §3.1 |
| F2 | BFF reflects any origin with credentials; cookies are `SameSite=None`; no origin check | High | Confirmed | `sentin8-bff` | §3.3 |
| F3 | Bootstrap enrollment secret is fleet-shared and mints any workload name | High | Confirmed | `sentin8-captain`, `sentin8-acme`, `sentin8-sdk`, `sentin8-cli` | §3.2 |
| F4 | Tenant-authored `SequenceStep` key is interpolated into SQL | High | Confirmed (injection); cross-tenant reach inferred | `sentin8-flow` | §3.4 |
| F5 | BFF falls back to a hardcoded session-encryption key | High | Confirmed | `sentin8-bff` | §3.5 |
| F6 | ACME record ids are joined into file paths unvalidated | Medium | Confirmed (code); not executed | `sentin8-acme` | §3.6 |
| F7 | Sign-in rate limiting trusts a client-supplied address header | Medium | Confirmed | `sentin8-auth`, `sentin8-sdk`, `sentin8-proxy` | §3.7 |
| F8 | TOTP secrets fall back to XOR with a public-derived key | Medium | Confirmed | `sentin8-auth` | §3.8 |
| F9 | Any workload with the read scope resolves any secret in any env | Medium | Confirmed | `sentin8-secrets` | §3.9 |
| F10 | `SECURITY DEFINER` functions without a pinned `search_path` | Medium | Confirmed | `sentin8-cli`, service `sql/` | §3.10 |
| F11 | Non-constant-time comparison of an HMAC and of the enrollment claim | Low | Confirmed | `sentin8-storage`, `sentin8-acme` | §3.11 |
| F12 | `POST /acme/revoke-cert` is unauthenticated, revokes nothing, and emits a caller-controlled event | Low | Confirmed | `sentin8-acme` | §3.1 |
| F13 | Console front admits any signed-in user with an email | Low | Confirmed | `sentin8-console-auth` | §3.12 |
| F14 | Permissive CORS on the Captain and Proxy management APIs | Low | Confirmed | `sentin8-captain`, `sentin8-proxy` | §3.13 |
| F15 | No private-address filtering on outbound fetches to tenant-supplied URLs | Low | Grep only; fetch sites traced in §3.14 (residual: F22) | `sentin8-sdk`, consumers | §3.14 |
| F16 | Inert `sentin8_bypass_rls()` term in RLS policies; two services omit the context-initialized term | Info | Confirmed (fail-closed today) | service `sql/` | §3.15 |
| F17 | Any origin can read the Auth session credential: the shared service shell applies permissive CORS to every service, `__session` is `SameSite=None` on the parent domain, and `GET /v1/session` echoes the token, which is also the CSRF value | High | Confirmed (live header-only probe and recorded cookie attributes; browser path not executed). Fixed: shell CORS default-deny, `/v1/session` returns a derived `csrf_token`, `__session` `SameSite=Lax`; verified live and by conformance test. | `sentin8-sdk`, `sentin8-auth` | §3.17 |
| F18 | SMS modem registration accepts an unvalidated filesystem path or TCP address and the service opens it | Medium | Confirmed (code read) | `sentin8-sms` | §3.18 |
| F19 | Auth still falls back to `SENTIN8_AUTH_DEV_INSECURE_KEY` and a hardcoded context-signing key when the master key is absent | Medium | Confirmed (code read; the master key is set in the active profile) | `sentin8-auth`, `hotel8-meta` | §3.19 |
| F20 | Two `POST /v1/internal/*` routes authenticate nothing (Acme `schedules/run`, App `steps/execute`) | Low | Confirmed (code read) | `sentin8-acme`, `sentin8-app` | §3.20 |
| F21 | Auth schema: two tables have no RLS, one lacks `FORCE`, and a retired table keeps plaintext key columns | Low | Confirmed (statement scan of every `sql/*.sql`) | `sentin8-auth` | §3.21 |
| F22 | `smtp_relay` delivers to a tenant-supplied `gateway_url` through the unguarded HTTP client | Medium | Confirmed (code read) | `sentin8-post` | §3.14 |
| F23 | The egress guard does not inspect a literal-IP host, so a tenant-configured target such as `https://127.0.0.1:9999/...` connects without ever reaching the interior-address check | High | Confirmed (live dispatch reached connect against loopback; hyper-util skips the resolver for literal IPs). Fixed: `validate_target` refuses forbidden literal hosts; verified live a loopback gateway is refused. | `sentin8-sdk`, `sentin8-post` | §3.22.7 |
| F24 | Sys `GET /v1/org/{org_id}/memberships` reads Auth tables unqualified under a search path that excludes `auth` (500 `relation "users" does not exist`); the membership-removal deletes are silently discarded | Medium | Confirmed (live 500; zero `auth` grants for the sys role). Fixed: auth owner endpoints; sys routes through them; verified live 200. | `sentin8-sys` | §3.22.8 |
| F25 | Tenant org/env roles inherit the platform-admin marker and operator-only servic escopes through role nesting: `sentin8:sys:admin`, `sentin8:sys:policy:*`, `sentin8:captain:admin`, `sentin8:proxy:admin`, `sentin8:cli:admin`, `sentin8:delegate` are nested under `sentin8:org:owner`, `sentin8:org:admin` and `sentin8:env:admin` | Critical | Confirmed (live DB closure: a pure tenant org owner resolves 55 roles whose permissions include the marker; 28 owners-group members and 30 env admins affected; 42 tenant envs carry a `sentin8:sys:admin` role) | `sentin8-sys`, `sentin8-auth` | §3.23.1 |
| F26 | Any holder of `sentin8:auth:admin:write` on a tenant env can create a role with arbitrary permissions (including the marker) and self-assign it | Critical | Confirmed (code: `create_role` / `update_role` / `provision_role` validate only the name; `fetch_role_scopes` expands any role's permissions into the JWT and userinfo) | `sentin8-auth` | §3.23.2 |
| F27 | Sys `delete_org` has no org-membership authorization, and `revoke_invitation` has no org check: every tenant org owner holds `sentin8:sys:org:admin` / `sentin8:sys:memberships:admin` through provisioning | High | Confirmed (code: every sibling handler calls `authorize_org`; these two do not) | `sentin8-sys` | §3.23.3 |
| F28 | Cross-env authorization keys on scope presence (`is_org_admin()` / `is_env_admin()`) although scopes are global strings, not env-bound: an env admin of env A is admitted to any `target_env_id` | High | Confirmed (code: `sentin8-func/src/tenancy.rs`, `sentin8-storage/src/admin_ui.rs`) | `sentin8-func`, `sentin8-storage` | §3.23.4 |
| F29 | Sys cross-tenant lookup endpoints (`auth-domain`, `app-custom-domain`, `app-instance/scopes`, `app-instance/auth-mode`, `resolve/hostname`) accept any holder of `sentin8:sys:instances:read`, which env provisioning grants to every env admin, and return any env's metadata | High | Confirmed (code + scope grant in `provision_env_realm_tx`) | `sentin8-sys` | §3.23.5 |
| F30 | Auth's admin pre-filter treats `sentin8:dash:admin`, `sentin8:sys:org:admin`, `sentin8:sys:env:admin` as platform-admin equivalent, and `create_user` allows a cross-env `env_id` on `is_platform_admin()` | Medium | Confirmed (code: `sentin8or_auth.rs`, `admin.rs`) | `sentin8-auth` | §3.23.6 |
| F31 | Func proxy-back executes a caller-supplied `callback_config` URL (and bearer) through an unguarded HTTP client with no target check | Medium | Confirmed (code: `runtime.rs` host-function dispatch and client construction; any `sentin8:func:execute` holder) | `sentin8-func` | §3.23.7 |
| F32 | Push provider adapter builds `https://{host}/3/device` from the tenant-configured `host` with an unguarded client | Medium | Confirmed (code: `delivery_relay.rs` provider config read, `adapters.rs` client construction) | `sentin8-push` | §3.23.8 |
| F33 | BFF `clear_sentin8_auth_cookie` still emits `SameSite=None` while the cookie it clears is `SameSite=Lax` | Low | Confirmed (code: `sentin8-bff/src/session.rs`) | `sentin8-bff` | §3.23.9 |
| F34 | The Auth consent flow carries the session credential (`session_token`, which is also the CSRF credential) in the consent page URL query and in the consent-accounts API query | Low | Confirmed (code: `oauth.rs` consent redirect, `sentin8-auth-ui` consent page and API client, `handlers.rs` `ConsentAccountsQuery`) | `sentin8-auth`, `sentin8-auth-ui` | §3.23.10 |

---

## 3. Design

### 3.1 Authenticated, entitled certificate issuance (F1, F12)

#### Current behaviour

- `/acme/new-account`, `/acme/new-order`, `/acme/authz/{id}`,
  `/acme/challenge/{id}`, `/acme/order/{id}`, `/acme/order/{id}/finalize`,
  `/acme/cert/{id}` and `/acme/revoke-cert` take plain JSON with no caller
  authentication (`sentin8-acme/src/server.rs`, `sentin8-acme/src/acme.rs`).
- `new_order` treats `accountId` as optional; `challenge_ready` marks an
  internal hostname valid with no proof; `finalize_order` ignores the CSR and
  its reuse path returns the existing certificate id for the hostname;
  `get_cert` returns the chain plus the stored private key.
- Every service obtains its server certificate through exactly this flow
  (`request_cert_from_acme` in `sentin8-sdk/tls/tls/src/certs.rs`), so the
  fix changes the certificate authority and the SDK fetcher together.

#### Target state

Local issuance is a certificate-authenticated internal protocol with
ACME-shaped resources. The caller's identity is its workload client
certificate, the same identity every other platform call uses.

```mermaid
sequenceDiagram
    participant W as Workload TLS layer
    participant A as Sentin8 Acme
    participant S as Sentin8 Sys

    W->>A: mTLS handshake presenting CN=m2m-{service}-tls
    W->>A: POST /acme/new-order (hostname)
    A->>A: verified certificate subject present, else 401
    A->>S: resolve hostname (tenant plane only, static for platform plane)
    S-->>A: mapping with owning service
    A->>A: entitled(workload, hostname), else 403
    A-->>W: order bound to workload
    W->>A: POST /acme/challenge/{id}, POST /acme/order/{id}/finalize
    A->>A: record.workload equals caller, else 403
    W->>A: GET /acme/cert/{id}
    A-->>W: chain and key, only to the bound workload
```

Rules:

1. **Authentication.** Every `/acme/*` route except `GET /acme/directory`
   requires the TLS-injected `X-Sentin8-Client-Cert-Subject` of a
   platform-CA-verified `CN=m2m-{workload}` certificate. No certificate is a
   `401`. `GET /v1/ca/root.crt`, `GET /v1/ca/intermediate.crt`, `GET /crl`,
   `GET /.well-known/acme-challenge/{token}` and `GET /v1/health` stay public.
2. **Entitlement.** `entitled(workload, hostname)` holds when one of:
   - the hostname resolves (static platform mapping, else the Sys owner API
     already used by `is_fleet_owned`) to a mapping whose service, in dash
     form, is `D`, and the workload is `{D}-tls`;
   - the workload is the ingress bridge identity (`sentin8-proxy-tls`) and the
     hostname is fleet-owned - the bridge terminates TLS for every hostname
     it fronts;
   - the hostname is a built-in local form (loopback, `.localhost`, `.local`,
     RFC 1918 literal) and the caller is any authenticated `-tls` workload.
   The existing fleet-ownership and internal/external classification checks
   remain and run first.
3. **Record binding.** Order, authorization and certificate metadata carry
   the ordering `workload`. Every read, challenge notify, finalize and
   download compares it to the caller and answers `403` on mismatch.
4. **Reuse-before-mint** returns an existing certificate only when its
   metadata `workload` equals the caller. Instances of one service keep
   sharing a leaf; two different workloads never share a private key.
5. **Key delivery** is unchanged in format (combined PEM) and now reaches
   only the bound workload.
6. **Accounts are removed.** The workload certificate is the account. The
   `new-account` route, the accounts directory, and the `accountId` /
   `keyThumbprint` fields are deleted; the SDK fetcher stops calling
   `new-account` (its result is unused today).
7. **`POST /acme/revoke-cert` is removed.** Revocation is the Shield-gated
   admin route `POST /v1/admin/certificates/{id}/revoke`. No caller of the
   removed route exists in the SDK or CLI.
8. **Disabled workloads.** Acme boot-loads the workload registry map
   (`m2m:workloads`) and refuses a workload whose record is `enabled=false`.
9. The OpenAPI descriptions that say "JWS-verified" are corrected to describe
   certificate authentication.

#### Changes by repo

| Repo | Change |
|---|---|
| `sentin8-acme` | Identity extraction + entitlement gate on the issuance routes; `workload` on order/authz/cert metadata; reuse scoped by workload; account and revoke routes removed; renewal sweep preserves the binding; events carry `workload`. |
| `sentin8-sdk` (`tls`) | `request_cert_from_acme` takes the service identity and builds its client with the `{dash}-tls` pair from `ensure_workload_certificate` (the transport `HostContextResolver` already builds for the Sys resolve call); the `new-account` step is dropped. |
| `sentin8-proxy`, `sentin8-web`, every service | No code change beyond the SDK tag; they reach Acme only through the SDK. |

#### Compatibility

- The Acme and SDK changes are one wire contract. A service on the previous
  SDK tag cannot obtain or renew a certificate from the new Acme. The fleet
  is stopped, every group is rebuilt on the new SDK tag, and the fleet is
  started (§5).
- Cold boot is unaffected in order: Acme self-issues its own leaf and its own
  `-tls` pair; every other service mints its `-tls` pair through
  `POST /v1/client-cert` (§3.2) before its first server-certificate order;
  platform-plane hostnames resolve statically with no Sys dependency.
- Vertical services do not call Acme directly (confirmed by search across
  the vertical groups); they need only the new SDK tag.

#### Verification

- Unit: `entitled()` truth table (own service, other service, bridge,
  built-in local, external).
- Integration: unauthenticated order `401`; workload A ordering workload B's
  hostname `403`; workload A downloading workload B's certificate id `403`;
  reuse returns the same leaf to a second instance of the same workload and a
  fresh leaf to a different workload.
- Fleet: full cold boot reaches `Platform ready`; a rolling `make upgrade` of
  one service re-fetches its leaf.

### 3.2 Service-scoped bootstrap enrollment (F3)

#### Current behaviour

- Captain injects one raw enrollment secret into every child process
  (`sentin8-captain/src/catalog.rs`, `sentin8-captain/src/bootstrap.rs`).
- `issue_client_cert` admits a caller that presents that secret and mints
  `CN=m2m-{service_name}` for any requested name; the `sub == service_name`
  rule applies only to the bearer path. `days` is caller-chosen up to 3650.
  The claim is compared with `==` (`sentin8-acme/src/acme.rs`).
- The SDK documents a declared-workload pinning set (`m2m:declared` in
  `sentin8-sdk/identity/workload-registry`); Acme does not consult it.

#### Target state

A child process never holds the raw secret. It holds a claim that is valid
only for its own service, and Acme mints only workloads that service owns.

```mermaid
sequenceDiagram
    participant C as Sentin8 Captain
    participant W as Spawned service
    participant A as Sentin8 Acme
    participant R as Workload registry

    C->>C: claim = HMAC-SHA256 over the secret and the service_type
    C->>W: env SENTIN8_BOOTSTRAP_ENROLLMENT=claim, SENTIN8_BOOTSTRAP_SERVICE=service_type
    W->>A: POST /v1/client-cert (workload name, claim, service_type)
    A->>A: recompute claim from the current sealed record, constant-time compare
    A->>A: record fresh (captain re-stamp TTL), else 401
    A->>R: owner of the requested workload
    R-->>A: owning service
    A->>A: owner equals claimed service_type, else 403
    A-->>W: client certificate, lifetime capped
```

Rules:

1. **Claim.** `claim = hex(HMAC-SHA256(secret, "sentin8-enroll-v1|" +
   service_type))`. Captain computes it at each spawn site and injects it as
   `SENTIN8_BOOTSTRAP_ENROLLMENT`, with `SENTIN8_BOOTSTRAP_SERVICE` naming
   the service. The raw secret stays in Captain's sealed record and the
   fleet-published `captain:enrollment:{ip}` records.
2. **Freshness** stays anchored on the record (Captain's re-stamp), exactly
   as today, so a long-running process can still mint a lazily needed
   identity. The claim deliberately carries no timestamp.
3. **Verification.** Acme recomputes the claim for the presented service from
   the current record (local sealed file, then the fleet records) and
   compares in constant time.
4. **Name authorization.** The requested workload must be owned by the
   claimed service according to the registry map. A registry miss is a `403`
   (fail-closed); the persisted registry cache file covers a Valkey outage.
5. **Lifetime.** `days` is clamped to the configured leaf lifetime on every
   admission channel. The SDK never sends `days`.
6. **CLI.** The CLI already unseals the record with the master key; it
   derives the claim for its own service identity instead of exporting the
   raw secret.
7. **Valkey ACL.** Only the Captain and Acme identities may read
   `captain:enrollment:*`.

Residual trust: a compromised service process can mint only its own
service's workloads. Captain remains the trust anchor for process identity.

#### Changes by repo

| Repo | Change |
|---|---|
| `sentin8-sdk` (`config::bootstrap`) | Claim derivation function, `ENV_ENROLLMENT_SERVICE`, shared constant-time verify. |
| `sentin8-sdk` (`m2m`) | `issue_client_certificate` forwards the service header next to the claim. |
| `sentin8-sdk` (`workload-registry`) | Registry record exposes the owning service (§7 A2). |
| `sentin8-captain` | Both spawn sites and Captain's own environment inject the derived claim and service; the raw secret is no longer exported. |
| `sentin8-acme` | Bootstrap branch of `issue_client_cert`: recompute, constant-time compare, owner check, lifetime clamp. |
| `sentin8-cli` | `ensure_bootstrap_enrollment_for_mint` derives its claim; enroll publishes the owning service in the registry record. |

#### Compatibility

Same wire-contract coupling as §3.1: Captain, Acme, the CLI and every service
move together on one SDK tag. A service on the previous tag presents the
wrong claim shape and is refused.

#### Verification

- Unit: claim derivation vectors; verify rejects a claim for another service.
- Integration: service A minting a workload owned by service B `403`;
  unknown workload `403`; `days=3650` yields the capped lifetime.
- Fleet: cold boot; a second machine's first-boot mint through the fleet
  record path.

### 3.3 BFF origin gate (F2)

#### Current behaviour

- CORS is `AllowOrigin::mirror_request()` with `allow_credentials(true)`,
  unconditionally (`sentin8-bff/src/server.rs`).
- `bff-session` and `bff-pkce` are `SameSite=None`
  (`sentin8-bff/src/session.rs`, `sentin8-bff/src/handlers.rs`).
- No `Origin` or `Sec-Fetch-Site` check exists, including on `/ws` and
  `/subscribe`. The CSRF token is readable from `GET /auth/session` and
  `x-bff-csrf` is an allowed CORS header, so a foreign origin whose request
  carries the cookie can read data and perform mutations.

#### Target state

A BFF host serves exactly one app origin. The BFF host is always
`bff.{app_host}` (the derivation already used in `session.rs`, `dcr.rs` and
`handlers.rs`), so the allowed origin is derived at runtime with no
configuration: `https://{app_host}`.

```mermaid
flowchart TD
    R["Request to bff.{app_host}"] --> B{"Bearer session token?"}
    B -- yes --> OK["Proceed (not an ambient credential)"]
    B -- no --> O{"Origin header present?"}
    O -- no --> M{"State-changing method, /ws, or /subscribe?"}
    M -- yes --> D["403 origin required"]
    M -- no --> OK
    O -- yes --> E{"Origin equals https://{app_host}?"}
    E -- yes --> OK
    E -- no --> D2["403 origin not allowed"]
```

Rules:

1. **CORS** allows exactly the derived app origin. The CORS layer sits inside
   the TLS context middleware so it reads the authoritative
   `X-Sentin8-Hostname`.
2. **Origin middleware** enforces the flowchart above for every
   cookie-authenticated request. Top-level navigations (`/auth/login`,
   `/auth/callback`) carry no `Origin` and are unaffected.
3. **Cookies** `bff-session` and `bff-pkce` become `SameSite=Lax`. The app
   origin and its BFF host are same-site, and the OAuth callback is a
   top-level navigation, so both keep working (§7 A4).
4. Bearer-authenticated native clients are unaffected.
5. Auth's `__session` cookie keeps `SameSite=None`: the OIDC session
   management frame and silent authentication depend on it.

#### Changes by repo

`sentin8-bff` only: CORS predicate, origin middleware, cookie attributes.
`sentin8-flutter` needs no change (it already calls `https://{bffDomain}`
with `credentials: 'include'` from the app origin).

#### Verification

- Integration: credentialed request with a foreign `Origin` gets no CORS
  grant and a `403`; WebSocket upgrade with a foreign `Origin` `403`; app
  origin passes.
- E2E: the full `sentin8-e2e` UI suite and one vertical web suite.

### 3.4 Flow sequence step without dynamic SQL (F4)

#### Current behaviour

`execute_sequence` builds `sentin8_flow_seq_{key}` from the tenant-authored
step `config.key`, replacing only `-`, and interpolates it into
`CREATE SEQUENCE` and `SELECT nextval('...')`
(`sentin8-flow/src/steps_generic.rs`). The database error text is returned in
the step result. The sequence is schema-global, so two tenants using the same
key share a counter. The tenant context is set outside a transaction, so it
does not apply to the statements that follow.

#### Target state

No runtime DDL and no interpolated identifiers. Counters are rows.

```sql
CREATE TABLE flow.sequences (
    env_id  UUID   NOT NULL,
    key     TEXT   NOT NULL CHECK (key ~ '^[a-z0-9_]{1,64}$'),
    value   BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (env_id, key)
);
-- ENABLE + FORCE ROW LEVEL SECURITY, standard env_id policies.
```

- The step runs one statement inside a tenant transaction:
  `INSERT ... VALUES ($1, $2, 1) ON CONFLICT (env_id, key) DO UPDATE SET
  value = flow.sequences.value + 1 RETURNING value`.
- `key` is validated against the same pattern when the workflow is created
  and again at execution; a violation is a `400` at creation.
- Step failures return a fixed message and the correlation id, never the
  database error text.
- The `sentin8_flow_seq_*` naming and its description are removed from
  `sentin8-flow/DESIGN.md`.

#### Compatibility

No reference to the `SequenceStep` kind exists outside `sentin8-flow` in the
platform or the vertical groups. Counters become per-env, which is the
behaviour the step's comment already states.

#### Verification

- Unit: key pattern accept/reject table.
- Integration: two envs with the same key count independently; a key with a
  quote is rejected at workflow creation; concurrent increments are gapless
  per env.

### 3.5 BFF session-encryption key is mandatory (F5)

`SENTIN8_BFF_ENCRYPTION_KEY` has no default. `BffConfig::from_env` refuses to
start when the variable is unset, empty, shorter than 32 bytes, or equal to
the former placeholder string (`sentin8-bff/src/config.rs`). The variable is
already set in the operator environment files, so a correctly configured
fleet is unaffected. Changing the value invalidates existing sessions.

Verification: boot test for each refusal case.

### 3.6 ACME record identifiers (F6)

Every path parameter used to build a file path under the Acme data directory
(`order_id`, authorization id, `cert_id`, challenge id) must match
`^[A-Za-z0-9_-]{1,64}$` before use; anything else is a `404`. One helper in
`sentin8-acme/src/config.rs` returns the record path and asserts it stays
under its directory. This is independent of §3.1 and has no caller impact:
the SDK only uses identifiers Acme returned (§7 A5).

Verification: unit test with `..%2F` and absolute-path inputs.

### 3.7 Trusted client address (F7)

#### Current behaviour

- `extract_client_ip` takes the leftmost `X-Forwarded-For`
  (`sentin8-auth/src/bot_protection.rs`). Nothing in the SDK or the proxy
  sets or strips that header, so the client chooses its own rate-limit
  bucket.
- A client that sends no such header lands in the single `unknown` bucket.
  With the default per-IP limit, a handful of requests per minute from one
  anonymous client exhausts that bucket for every honest client.
- The proxy routes internal sources by L4 passthrough and external sources
  through the L7 bridge (`sentin8-proxy/src/traffic_split.rs`); neither
  conveys the client address to the service.

#### Target state

`X-Sentin8-Client-Ip` joins the TLS-injected context header set. The TLS
layer strips any client-supplied copy and injects the authoritative value.

```mermaid
flowchart TD
    C["Connection accepted by the service TLS layer"] --> P{"PROXY protocol v2 header from a registered proxy instance address?"}
    P -- yes --> A1["client address = PROXY header source"]
    P -- no --> T["client address = TCP peer address"]
    A1 --> H{"Peer certificate is the ingress bridge identity and request carries a forwarded address?"}
    T --> H
    H -- yes --> A2["client address = forwarded address"]
    H -- no --> I["Inject X-Sentin8-Client-Ip"]
    A2 --> I
```

Rules:

1. **L4 passthrough.** The proxy prepends a PROXY protocol v2 header to the
   spliced backend connection. The TLS acceptor accepts that header only when
   the TCP peer is a registered proxy instance; a header from any other peer
   closes the connection.
2. **L7 bridge.** The proxy sends the client address in a forwarded-address
   header on its certificate-authenticated backend connection. The TLS layer
   honours it only when the peer certificate is the ingress bridge identity.
3. **Otherwise** the TCP peer address is used.
4. **Auth** keys its per-address limiter on `X-Sentin8-Client-Ip` and never
   reads `X-Forwarded-For` or `X-Real-IP`. The `unknown` bucket no longer
   exists.

#### Changes by repo

| Repo | Change |
|---|---|
| `sentin8-sdk` (`tls`) | PROXY v2 parse with the registered-peer check; header constant added to the strip-and-inject set; bridge-identity forwarded-address rule. |
| `sentin8-proxy` | PROXY v2 header on L4 splices; forwarded-address header on L7 upstream requests. |
| `sentin8-auth` | `extract_client_ip` reads the injected header only. |

#### Compatibility

The SDK and proxy changes must ship before Auth stops reading the forwarded
header chain; with the injected header absent every client would share one
bucket. No vertical reads `X-Forwarded-For`.

#### Verification

- Unit: PROXY v2 parser; trust decision table.
- Integration: a forged header from a non-proxy peer is ignored or the
  connection closed; two external clients get independent buckets.

### 3.8 TOTP secrets always use the envelope (F8)

`encrypt_secret` returns an error when the at-rest master key is absent or
sealing fails; enrollment answers `503` instead of storing a weakened value.
`xor_encrypt_secret`, `xor_decrypt_secret` and `derive_mfa_key` are deleted;
`decrypt_secret` accepts only the envelope form. The
`SENTIN8_AUTH_DEV_INSECURE_KEY` fallback is removed; tests set
`SENTIN8_AUTH_MASTER_KEY` (`sentin8-auth/src/mfa.rs`). The comment in that
file says enterprise connections share the fallback; the same rule applies
there (§7 A6).

Verification: enrollment without a master key fails; stored bytes always
carry the envelope marker.

### 3.9 Secrets are resolved only by declared consumers (F9)

#### Current behaviour

On the certificate path of `POST /v1/secrets/resolve`, any workload holding
`sentin8:secrets:secret:read` chooses the env through
`x-sentin8-target-env-id` and may resolve any secret name in it
(`sentin8-secrets/src/handlers.rs`). There is no per-secret restriction.

#### Target state

```sql
-- secrets.secrets gains:
consumers TEXT[] NOT NULL DEFAULT '{}'   -- service identities, e.g. 'sentin8:post'
```

- **Certificate path:** the caller's service identity (from its registry
  record) must be an element of the secret's `consumers`; otherwise `403`.
  The tenant selector header keeps its meaning - it is the platform tenancy
  contract and is not changed.
- **Write path:** `PUT /v1/secrets/{name}` accepts `consumers`; the admin
  form gains the field. An empty list means no workload can resolve the
  secret on the certificate path.
- **Read audit** rows record the caller's real service identity instead of
  the constant `sentin8:secrets`.
- Every flow that stores a secret for a service names that service as
  consumer. Known consumers found by search: Post gateway credentials, Push
  provider tokens, SMS SIM PIN, AI provider credentials, Flow caller
  credentials, and in the vertical groups `bank8-payments`,
  `exchange8-gateway`, `openfin8-eu`.

#### Compatibility

A secret with no consumer entry stops resolving for workloads. Seeds, admin
forms and vertical init paths that create secrets must set consumers in the
same change, or the dependent delivery path fails closed.

#### Verification

- Integration: consumer resolves; non-consumer workload with the read scope
  `403`; cross-env selector still works for a declared consumer.

Open point (still open): the bearer path of the same route
(`sentin8-secrets/src/handlers.rs:885`) returns the plaintext to any caller
that passes the `secret:read` policy, while `GET /v1/secrets/{name}/reveal`
requires `secret:admin`. The consumer binding is checked only when the request
carried a workload certificate, so the target state above ("a workload
resolves a secret only when its service is a declared consumer") does not yet
hold for a bearer caller. Whether the bearer path should refuse user tokens
depends on who calls it today (§7 A7).

### 3.10 `SECURITY DEFINER` hygiene (F10)

#### Current behaviour

Every RLS helper in `sentin8-cli/src/migrations/platform.sql` and
`public_helpers.sql` is `SECURITY DEFINER` with no `SET search_path`, and at
least ten service-owned functions are the same. `sentin8_current_org_id`
calls `sentin8_current_env_id()` unqualified, and `sentin8_db_service` holds
`CREATE ON SCHEMA db`, so a compromised DB-service role can shadow the inner
function and run SQL as the function owner.

#### Target state

1. Helpers that only read or write `app.*` settings become
   `SECURITY INVOKER` (the default): `sentin8_set_tenant_context`,
   `sentin8_clear_tenant_context`, `sentin8_context_initialized`,
   `sentin8_current_env_id`, `sentin8_current_subject_id`,
   `sentin8_current_sentin8_auth_user_id`, `sentin8_is_env_admin`,
   `sentin8_has_scope`, `sentin8_current_token_tp`.
2. Functions that need elevated reads keep `SECURITY DEFINER` with
   `SET search_path = pg_catalog, public` (platform) or
   `SET search_path = pg_catalog, {schema}, public` (service-owned), and
   every object they reference is schema-qualified.
3. A check script fails `make test` when a `.sql` file declares
   `SECURITY DEFINER` without a `SET search_path` in the same statement.

#### Compatibility

Applied by re-running database bootstrap and each group's init, then a fleet
start. Functionally neutral when each body's references are qualified; each
service-owned function body is reviewed before pinning.

#### Verification

- The check script; the Auth conformance and each service's integration
  suite under the per-service role.

### 3.11 Constant-time comparisons (F11)

`SignedUrlCodec::verify` (`sentin8-storage/src/storage.rs`) verifies with the
MAC's constant-time verify instead of comparing encoded strings. The
enrollment claim comparison is covered by §3.2. No behaviour change.

**Re-audit status: not fixed.** `sentin8-storage/src/storage.rs:109` still
compares the decoded signature with `presented.as_slice() != &expected[..]`.
The comparison is not constant-time, and an early exit on the length check
remains. Replace it with the MAC's `verify_slice(&presented)` (Hmac's
constant-time equality) and drop the manual length and byte loop.

### 3.12 Console front admits operators only (F13)

`flow::complete` requires `email_verified = true` and a platform-admin
authorization on the signed-in identity (the `sys:admin` scope on the issued
token) before it issues the console session
(`sentin8-console-auth/src/flow.rs`). The seed grants that role to the
operators who use the console.

### 3.13 Management API CORS (F14)

`CorsLayer::very_permissive()` is removed from the Captain HTTP API and the
Proxy management API. Both are bearer-gated and have no browser caller (the
dashboard reaches services through the BFF).

### 3.14 Outbound fetch guard for tenant-supplied URLs (F15)

One SDK helper builds the HTTP client for any URL that originates from tenant
input (`jwks_uri`, `request_uri`, `sector_identifier_uri`, webhook targets,
logout and notification endpoints, provider base URLs, app `backend_url`). It
requires `https`, disables redirects, caps size and time, and refuses
loopback, private, link-local and unique-local addresses after DNS
resolution. An explicit allow list (`SENTIN8_EGRESS_ALLOW_CIDRS`, empty by
default) admits ranges an operator deliberately serves tenants from; the
conformance rig, whose test clients live on local addresses, sets it.

The fetch sites were found by search only. The first step of this story is
the site inventory.

#### Fetch-site inventory (implemented)

| Service | Site | Guard |
|---|---|---|
| `sentin8-auth` | `oauth.rs` `fetch_external_jwks` (client `jwks_uri`) | `guarded_client` |
| `sentin8-auth` | `oauth.rs` `fetch_request_object` (client `request_uri`) | `guarded_client` |
| `sentin8-auth` | `oauth.rs` issuer discovery (token-exchange `iss`) | `guarded_client` |
| `sentin8-auth` | `overlays.rs` directory JWKS | `guarded_client` |
| `sentin8-auth` | `enterprise_connections.rs` IdP token endpoint, IdP JWKS, OIDC discovery | `guarded_client` |
| `sentin8-auth` | `dcr.rs` `sector_identifier_uri` | `guarded_client` |
| `sentin8-auth` | `webhooks.rs` webhook relay | `guarded_client` |
| `sentin8-auth` | `rp_metadata.rs` RP metadata URI | `guarded_client` |
| `sentin8-auth` | `backchannel_logout.rs` logout URI | `guarded_client` |
| `sentin8-auth` | `ciba.rs` client notification endpoint | `guarded_client` |
| `sentin8-auth` | `handlers.rs` branding `font_url` | `guarded_client` |
| `sentin8-auth` | `wallet.rs` status-list and identifier-list URIs | `guarded_client` |
| `sentin8-ai` | `server.rs` provider client (mTLS branch + fallback) | `build_mtls_streaming_client_egress_guarded` / `guarded_client` |
| `sentin8-ai` | `agent_gateway.rs` MCP server URL | `apply_egress_guard` over its own timeout builder |
| `sentin8-flow` | `steps_generic.rs` `HTTPStep` / `HTTPAsyncStep` `url` | `guarded_client` via the shared helper |
| `sentin8-post` | `providers_http.rs` provider `base_url` | `guarded_client` for a tenant value; the platform-domain fallback is fleet-owned |
| `sentin8-post` | `providers_http.rs` `smtp_relay` `gateway_url` | **not guarded** - tenant value sent with `http_client(20)` and the tenant's bearer credential; see §3.22 F22 |

The guard is `sentin8::middleware::outbound_fetch` over a custom
`reqwest::dns::Resolve`, so the address decision is made on the address the
connection will use. Two carve-outs, both derived, never configured:
a platform-plane hostname (`is_fleet_hostname`) is an in-fleet call and is
admitted whatever its address; and a tenant target on a forbidden address
needs `SENTIN8_EGRESS_ALLOW_CIDRS` (`apply_egress_guard` / `guarded_client`).
The conformance rig sets that variable in `start-conformance`.

### 3.15 RLS policy text uniformity (F16)

`sentin8_bypass_rls()` always returns `FALSE`; its term is removed from every
policy and the function is dropped, so a later redefinition cannot open every
policy at once. The Cron and Secrets policies gain the
`sentin8_context_initialized()` term every other service uses. Both are
fail-closed today; this is a consistency change.

**Re-audit status: fixed.** A statement-level scan of all `sql/*.sql` finds
no `sentin8_bypass_rls` term outside the drop statements and the test
reference. The same scan lists residual RLS gaps in the Auth schema (F21,
§3.22).

### 3.16 Supervisor binary resolution (§3.16)

The CLI located `sentin8-captain` with a working-directory-relative path
(`../sentin8-captain/target/<profile>/sentin8-captain`), which only resolves
when the CLI is invoked from `sentin8-cli/` - as the group Makefile does. Run
from the group root, the path is wrong, and `captain restart` stops the
supervisor and then fails to find its replacement, leaving the fleet without
a supervisor.

The binary path is resolved from the group layout anchored at the CLI's own
executable, not the caller's working directory: the CLI walks up from
`current_exe()` to the group root (the directory holding `sentin8-cli/` and
`sentin8-captain/`), then selects `sentin8-captain/target/<profile>/`. The
profile order is unchanged (active profile first). A pre-flight check fails
before any supervisor is signalled when the resolved binary is missing, so a
restart can never stop the fleet without a replacement.

### 3.22 Re-audit findings (F17 - F24)

A second pass verified every finding above against the code and re-read the
shared layers the first pass missed (the service shell, the Auth schema and
the SMS, App and Post fetch paths). Findings F17 - F22 are what it added.
F23 and F24 came out of verifying those fixes against the running fleet.
All are implemented and live-verified; F17's two open items were closed
(§3.22.1).

#### 3.22.1 Cross-origin read of the Auth session credential (F17, High)

The first pass removed permissive CORS from the Captain and Proxy management
APIs (§3.13) but not from the shared service shell every service boots
through.

- **Permissive CORS on every shell service.** `sentin8-sdk/shell/shell/src/lib.rs:1010`
  and `:1059` apply `CorsLayer::very_permissive()` to every service router
  (Auth, Sys, Storage, ...). `very_permissive()` allows any origin, reflects
  it, and sets `Access-Control-Allow-Credentials: true`.
- **Auth's cookie is sent cross-site on the parent domain.**
  `sentin8-auth/src/sessions.rs:288` issues `__session` with
  `Domain=.{registrable}; SameSite=None; Secure; HttpOnly`. The parent-domain
  scope sends the cookie to every subdomain under it, and `SameSite=None`
  sends it on cross-site requests too, so a page on any origin triggers the
  browser to attach it.
- **The session endpoint returns the credential.** `GET /v1/session`
  (`sentin8-auth/src/handlers.rs:648`) returns `SessionInfo` with
  `session_token: Some(s.token_id.clone())` at `:678`. `token_id` is the
  bearer credential itself: `extract_session_token` (`:2212`) accepts it as
  `Authorization: Bearer <token_id>` as well as from the cookie. The same
  value is the CSRF header (`check_csrf`, `:2247`), so read access gives write
  access.

```mermaid
sequenceDiagram
    participant E as Foreign page (any origin)
    participant B as Browser
    participant A as Sentin8 Auth
    E->>B: fetch("https://auth.{domain}/v1/session", credentials: "include")
    B->>B: no CORS preflight (simple GET), attach __session (SameSite=None)
    B->>A: GET /v1/session with Cookie
    A-->>B: 200, Allow-Origin: <foreign>, Allow-Credentials: true
    B-->>E: body.session_token
    E->>A: any session-authenticated call with Bearer <token>, X-Sentin8-CSRF <token>
```

Confirmed on the running fleet with a header-only probe (no browser): a GET
with `Origin: https://evil.example` returns `Access-Control-Allow-Origin:
https://evil.example` and `Access-Control-Allow-Credentials: true`, and the
preflight echoes the requested headers. The body check used the e2e test
operator's recorded `.tmp/storage-state.json` cookie: the response returned
`session_token` equal to the cookie value. The full browser exploit was not
executed.

Target state:

1. The shell's permissive CORS layer is replaced by the platform CORS helper
   (`sentin8::middleware::cors::cors_config`) pinned to the service's own
   origin(s), matching the BFF rule (§3.3). Services that have no browser
   caller (most of the fleet) get no CORS layer at all.
   **Implemented** - the shell applies `cors_config(&shell.cors_origins)`
   with an empty default (deny by default); a service opts in with
   `with_cors_origins`. No platform browser surface makes a cross-origin
   request to a shell service (Dash goes through the BFF; the auth-ui is
   same-origin), so the default-deny posture is what the fleet runs.
2. `GET /v1/session` stops echoing `session_token`. The browser keeps it from
   the sign-in response body, or the sign-in flow moves the CSRF value to a
   non-credential double-submit cookie.
   **Implemented** - `GET /v1/session` no longer returns `session_token`; it
   returns a derived `csrf_token` (`sessions::csrf_token_for`: an HMAC of the
   session token id under a key derived from `SENTIN8_AUTH_MASTER_KEY` with
   domain separation `sentin8-auth-csrf-v1|`). `check_csrf` compares the
   `X-Sentin8-CSRF` header against that derived value in constant time and
   fails closed (403) when the master key is absent; Bearer callers stay
   exempt. The sign-in response also carries `csrf_token`; the auth-ui reads
   it from the response and `/v1/session`. The session credential is never a
   valid CSRF value (a conformance test asserts it is refused).
3. `__session` is `SameSite=Strict` on the auth origin unless a flow proves
   a cross-site need (the OIDC session-management frame and silent
   authentication are same-site subresources of the auth host, so `Strict` or
   `Lax` is expected to work; §7 A4 applies the same check to the BFF
   cookies).
   **Implemented** - `__session` is `HttpOnly; Secure; SameSite=Lax` (the BFF
   posture, §3.3). The OIDC session-management frame and silent
   authentication are same-site subresources of the auth host, so `Lax` works
   for them while refusing the cross-site request the finding described.

#### 3.22.2 SMS modem target is tenant-supplied and opened unchecked (F18, Medium)

`POST /v1/admin/modems` (`sentin8-sms/src/admin_ui.rs:405`) accepts
`transport` `serial` or `tcp` with an unvalidated `device_path` or `tcp_addr`
for an env admin (`WRITE_SCOPES`, `:87`, includes `sentin8:sms:modem:write`).
The worker opens it verbatim: `TcpTransport::connect(tcp_addr)`
(`sentin8-sms/src/transport.rs:212`) or the serial device path. A tenant
admin can therefore make the fleet service open any host path or dial any
address (including interior control-plane addresses the egress guard §3.14
refuses for HTTP targets).

Target state: the modem target is an operator-declared, environment-bound
asset validated at registration and again before open - a TCP address must be
a registered modem host (or the operator allow list `SENTIN8_EGRESS_ALLOW_CIDRS`
range), and the device path must live under a configured device root. A
refused target fails the row, not the open.

#### 3.22.3 Auth retains an insecure key fallback (F19, Medium)

§3.8 removed the dev-insecure fallback from the TOTP and enterprise secrets.
Two other Auth paths still hold it:

- `dev_master_key_enabled()` (`sentin8-auth/src/jwks.rs:147`) returns a
  deterministic signing key when `SENTIN8_AUTH_DEV_INSECURE_KEY` is set and
  `SENTIN8_AUTH_MASTER_KEY` is absent.
- `context_key()` (`sentin8-auth/src/login_page.rs:100`) falls back to that
  env var and then to the literal `sentin8-auth-dev-context-key` when the
  master key is unset.

The active profile (`.env.oidf.prod`) sets `SENTIN8_AUTH_MASTER_KEY`, so
neither fallback is reachable in this fleet. The target state is the §3.8
rule applied to these two call sites: fail closed. The same toggle exists in
`hotel8-meta` (`hotel8/hotel8-meta/src/master_key.rs:32`), a vertical, and is
tracked with the vertical groups when they are re-audited.

#### 3.22.4 Internal routes that authenticate nothing (F20, Low)

- `POST /v1/internal/schedules/run` on Acme
  (`sentin8-acme/src/server.rs:53`, handler `acme.rs:2173`) takes no
  credentials and runs `sweep()` - a renewal pass that re-issues every leaf
  landing inside the expiry window.
- `POST /v1/internal/steps/execute` on App (`sentin8-app/src/server.rs:221`,
  handler `handlers.rs:3059`) takes no credentials and runs a step stub; the
  KYC stub returns `pass` unconditionally, so an unauthenticated caller can
  obtain a `pass` result.

The design's trigger chain (events, not internal HTTP) makes a bare internal
route unnecessary. Target state: both routes require a cert-bound M2M caller
with the owning service's write scope (or are removed in favour of the
existing schedule and flow paths). The remaining `/v1/internal/*` routes were
checked and authenticate their caller.

#### 3.22.5 Auth schema RLS gaps (F21, Low)

The §3.15 scan also lists, in `sentin8-auth/sql/init.sql`:

| Table | Gap |
|---|---|
| `auth.webhook_attempts` (line 2118) | policy `USING (true) WITH CHECK (true)`, no RLS enabled |
| `auth.actor_revocations` (line 2113) | policy `USING (true) WITH CHECK (true)`, no RLS enabled |
| `auth.role_nesting` (line 1928) | `ENABLE` without `FORCE` |
| `auth.m2m_dcr_credentials` (line 646) | retired, unused by code, still granted to the service role, plaintext `client_secret` and `key_pem` columns |

`webhook_attempts` reads are tenant-filtered in the handler
(`webhooks.rs:445`), so this is defence-in-depth. Target state: `ENABLE` and
`FORCE` RLS on the two tables with the platform-context or env policies the
rest of the schema uses; `FORCE` on `role_nesting`; drop
`auth.m2m_dcr_credentials` and its grant (greenfield - no migration). The
drop is an unconditional `DROP TABLE IF EXISTS ... CASCADE` at the retired
table's former position in `sql/init.sql`, mirroring the
`auth.enterprise_connections` precedent, so a re-applied init on an
already-provisioned database removes the table and every grant; the
migration content hash re-applies the file after a rebuild
(`sentin8-auth/src/registration.rs` embeds `sql/init.sql` at compile time).

Two platform tables keep `USING (true)` deliberately and are recorded for
completeness: `infer.models` (platform-scoped registry, DESIGN §3) and
`sys.environment_operation_contracts`.

#### 3.22.6 `smtp_relay` gateway URL is unguarded (F22, Medium - closes F15)

The §3.14 inventory marked the `smtp_relay` provider as guarded. It is not:
`sentin8-post/src/providers_http.rs:521` reads `gateway_url` from the
tenant's provider config and `:527` builds the client with `http_client(20)`
(plain `reqwest::Client::builder().timeout(..)`, `providers.rs:195`) - the
unguarded helper the other adapters use only for platform-owned URLs. The
request also sends the tenant's `secret_ref` bearer token to that address.
Target state: build the `smtp_relay` client through `guarded_client`, as the
provider `base_url` path already does (`workload_mtls_client`,
`build_mtls_client_egress_guarded`).

#### 3.22.7 Egress guard does not inspect a literal-IP host (F23, High)

Live verification of F22 found the guard incomplete for literal IP addresses.
`validate_target` (`sentin8-sdk/core/middleware/src/outbound_fetch.rs:312`)
checks only the scheme and an empty-host rejection, and `GuardedResolver`
(`:263`) performs the interior-address refusal inside a DNS resolution. When
the URL host is a literal IP, there is no resolution to intercept:
hyper-util's `HttpConnector::call_async`
(`hyper-util/src/client/legacy/connect/http.rs:631-633`) short-circuits with
`SocketAddrs::try_parse(host, port)` and connects without consulting the
configured resolver at all. A tenant-configured target such as
`https://127.0.0.1:9999/send` therefore dials loopback (verified live: the
`smtp_relay` dispatch reached connect against `127.0.0.1:9999` instead of
being refused). Every `guarded_client()` and `apply_egress_guard()` caller is
affected, and the SMS `tcp_addr` path only escaped because it validates the
target eagerly with `address_allowed` (`:241`).

Target state: the interior-address refusal happens at request time for every
target, literal or resolved - an `https`-only, literal-IP-forbidding check
that runs before the connector for any IP host, alongside the existing
post-resolution refusal, so a forbidden literal address cannot reach connect.

**Implemented (`SECH-23`).** `validate_target` parses the host and refuses a
literal address that is not admitted (forbidden range, or the operator allow
list) as an `Address` error before any connector runs; `fetch_with` validates
its URL too, so an already-built guarded client cannot skip the check. Every
guarded-client request site in auth, post, flow and ai validates its
tenant-supplied target eagerly. Unit tests cover the refusal (dotted quad,
loopback, private, link-local, IPv6, decimal and hex forms) and the
allow-list admission. Verified live: a loopback `https` gateway is refused
with `literal-address target 127.0.0.1 is a refused (interior) address`.

#### 3.22.8 Sys memberships handler reads Auth tables across the schema boundary (F24, Medium)

`GET /v1/org/{org_id}/memberships` (`sentin8-sys/src/handlers.rs:3481`)
returns 500 `relation "users" does not exist`. The handler queries `users`,
`user_roles`, `roles`, `group_members` and `groups` unqualified after joining
them to `sys.environments`; those tables live in schema `auth`, but
`sentin8_sys_service` has `search_path = sys, sentin8, public`, no `USAGE` on
schema `auth` and no `TABLE` privilege there (its grants cover `sys` only).
The query cannot resolve. The endpoint was never exercised before the e2e
suite's `sentin8ors` page reached it (0 requests in the sys log for the three
previous days, 2 today, both 500), so the defect is latent rather than a
regression. The same file also deletes from those tables unqualified in the
membership-removal and env/org teardown paths (`:1290-1339`, `:2033-2062`,
`:3582-3610`), and the removal path ignores the result (`let _ =`), so those
deletes are silently no-ops.

This also violates the platform rule that a service never touches another
service's tables (sys DESIGN §1: "sys never touches another service's
tables"; the access model is provisioned through auth's membership API).

Target state: sys learns org membership through auth's owner API - a
membership list scoped to an org (auth already exposes
`GET /v1/admin/memberships` for the caller's env and the
`/v1/admin/provision/*` writer surface) - and membership removal is expressed
as an auth owner-API call rather than a cross-schema DELETE. No unqualified
read or write of an `auth` relation remains in sys, and a membership-removal
failure surfaces rather than being discarded.

**Implemented (`SECH-24`).** Auth exposes three owner endpoints:
`GET /v1/admin/provision/org_memberships` resolves the org's members from
RBAC under the SYSTEM context, `POST /v1/admin/provision/membership_remove`
removes one user's role and group memberships across the org's envs plus its
per-org groups at SYSTEM_ENV_ID, and `POST /v1/admin/provision/teardown`
removes the access model of an env or an org. Sys `list_memberships`,
`remove_membership`, `delete_org` and `delete_env` call them (the provisioner
grows `org_memberships`, `remove_membership`, `teardown_env`, `teardown_org`
and a target-env-less GET). No unqualified `auth` relationship reference
remains in sys, and a removal failure surfaces. Verified live:
`GET /v1/org/{id}/memberships` returns 200 with the org member and the
removal route answers 204.

### 3.23 Third re-audit findings (F25 - F34)

A third pass re-verified F1 - F24 and the §3.22 fixes and re-read the
platform's authorization and role-hierarchy code against the live database.
It found a critical privilege-escalation cluster (F25 - F30), two
unguarded tenant-supplied egress sites (F31, F32), and two defense-in-depth
gaps (F33, F34). Every finding is recorded here; the stories are in §6.

#### 3.23.1 Tenant roles inherit platform operator scopes (F25, Critical)

`provision_org_access_tx` (`sentin8-sys/src/handlers.rs`) and
`provision_env_realm_tx` nest `platform_admin_roles()` and every row of
`sys.vertical_admin_scopes` under the tenant roles `sentin8:org:owner`,
`sentin8:org:admin` and `sentin8:env:admin`. The runtime registry contains
the platform services' admin roles, including the `sentin8:sys:admin` role
whose permissions are the `sentin8:sys:admin` marker scope plus
`sentin8:sys:policy:read` / `sentin8:sys:policy:write`, and the
operator-only fleet roles `sentin8:captain:admin`, `sentin8:proxy:admin`,
`sentin8:keys:admin`, `sentin8:cli:admin` and `sentin8:delegate`.

Verified in the live database: the recursive role closure of a pure tenant
org owner (no platform group, no direct platform role) resolves 55 roles
whose permissions include `sentin8:sys:admin`; all 28 owners-group members
and all 30 tenant `sentin8:env:admins` members are affected; 42 tenant envs
carry their own `sentin8:sys:admin` role with the marker permissions.

16. A tenant role never carries the platform-admin marker scope or an
    operator-only service admin scope; those are nested only under the
    platform operator chain in the SYSTEM env (F25, F26).
17. A role's permission set is validated at write time; a non-platform-admin
    cannot attach the marker or an operator-only scope to a role (F26).
18. A mutating or deleting handler on an org-owned record performs the
    org-membership check, never the scope check alone (F27).
19. A scope grants access only inside the caller's own env; crossing an env
    boundary requires membership in the target env or platform-admin status
    (F28).
20. A cross-tenant metadata lookup is an M2M-only surface (F29).
21. A tenant-supplied target is validated before any outbound request,
    including func proxy-back targets and push provider hosts (F31, F32).
22. A credential is never placed in a URL query string (F34).
Because `is_platform_admin()` is `has_scope("sentin8:sys:admin")` in every
service, the marker is the platform-admin bypass: `sentin8-sys`
`authorize_org` returns `Ok` for any org, `sentin8-auth` skips the
org-membership check, the Shield admin surfaces of `db`, `stat`, `post`
and `app` admit the caller, and the JWT `scope` claim (merged from
`fetch_role_scopes`) plus the live userinfo scope set both carry it.

Target state: operator-only roles and scopes are nested only under the
platform operator chain (`sentin8:org:sys:admin` -> `sentin8:sys:admin`)
in `SYSTEM_ENV_ID`. A tenant role in any realm never carries the marker
scope or an operator-only service admin scope. Auth enforces the boundary
when a role is written or nested, and sys's tenant provisioning never
offers an operator-only role.

#### 3.23.2 Role permissions are unvalidated (F26, Critical)

`sentin8-auth` `create_role`, `update_role` and `provision_role` validate
only the role name; `permissions` are stored verbatim. A caller holding
`sentin8:auth:admin:write` for a tenant env (every tenant org owner does
through provisioning) can create a role with `sentin8:sys:admin` and
assign it to themselves, after which `fetch_role_scopes` expands it into
the JWT and userinfo and `is_platform_admin()` is true everywhere.

Target state: a non-platform-admin cannot create, update or assign a role
carrying the marker or an operator-only scope; those scopes are written
only inside the platform-operator chain in `SYSTEM_ENV_ID` by a platform
admin.

#### 3.23.3 Sys org deletion and invitation revocation lack the org check (F27, High)

`sentin8-sys` `delete_org` calls `require_policy` and then deletes by id;
every sibling lifecycle handler (`archive_org`, `update_org`, `create_env`,
`delete_env`, `archive_env`) additionally calls `authorize_org`.
`revoke_invitation` takes only an invitation id (no org) and updates under
the SYSTEM context without an org-membership check. Through provisioning,
every tenant org owner holds `sentin8:sys:org:admin` and
`sentin8:sys:memberships:admin`, so any org owner can delete another org or
revoke another org's invitation.

Target state: `delete_org` calls `authorize_org(&a, id, ...)` like its
siblings; `revoke_invitation` resolves the invitation's org under the
SYSTEM context and calls `authorize_org`.

#### 3.23.4 Cross-env authorization is scope-only (F28, High)

`sentin8-func/src/tenancy.rs` `resolve_env` and
`sentin8-storage/src/admin_ui.rs` `resolve_env_id` admit a caller to any
`target_env_id` when the token carries `sentin8:sys:env:admin`,
`sentin8:sys:org:admin` or `sentin8:sys:admin`. Scopes are global strings,
not env-bound: an env admin of env A is therefore admitted to env B, after
which the handler sets the tenant context to the target env and reads or
writes its rows. `provision_env_realm_tx` grants `sentin8:sys:env:admin`
to every env admin.

Target state: cross-env access requires a role or group in the target env
(resolved through the auth owner API, the same predicate as
`has_org_env_access` / `authorize_org`), or a platform admin. The scope
alone never crosses an env boundary.

**Implemented (`SECH-28`).** The shared predicate is
`AuthContext::authorize_target_env(target_env)` in `sentin8-sdk`
(`identity/auth-client`): a target env is authorized when it is the token's
own env, the caller is a platform admin, the caller is an enrolled
certificate workload (a machine identity acting for a tenant), or the
token is **delegated** (minted for the target env by the Delegation
Gateway after its `may_act` env-access check). A plain user token from env
A can never reach env B; to act in another env the caller presents a
delegated token whose `env_id` is that env. Every service that accepts
`target_env_id` (or a `x-sentin8-target-env-id` header/body `env_id`)
replaces its scope-only or missing cross-env check with the helper:

| Family | Services | Rule today |
|---|---|---|
| Query `target_env_id` | `ai`, `cron`, `flow`, `func`, `post`, `stat`, `storage`, `secrets`, `keys`, `sign`, `sms`, `infer` | helper after the scope gate; own env / platform admin / cert workload / delegated only |
| Header `x-sentin8-target-env-id` / body `env_id` | `post`, `push`, `secrets`, `keys`, `sms` | header/body selector honored only for a cert workload; otherwise the token env |

The CLI's `call` path switches to a delegated token for a tenant `--env`
(`cli-delegator` workload, the same identity `signin` already uses) so
`--env` cross-env admin calls keep working under the new rule; the
platform-env default keeps the user token. A tenant admin who has no role
in the target env is now refused on every one of these surfaces instead of
reaching it on scope presence alone. `db` and `app` already probe
membership and stay as they are.

#### 3.23.5 Sys cross-tenant lookups admit every env admin (F29, High)

`sentin8-sys` `get_env_auth_domain`, `get_app_custom_domain`,
`get_instance_scopes`, `get_instance_auth_mode` and `resolve_hostname`
require only `sentin8:sys:instances:read`, which
`provision_env_realm_tx` grants to every env admin (and the BFF's M2M
workload carries). Each accepts an arbitrary `env_id` or hostname and
returns that env's auth domain, custom domain, OAuth scopes or hostname
mapping with no caller-env check and no M2M-only gate.

Target state: these are M2M-only surfaces (the BFF delegator and the
TLS resolver workload), as `get_tenant_snapshot` already is: a user token
is refused, and a platform admin caller is admitted.

#### 3.23.6 Auth admin pre-filter treats tenant admin scopes as platform admin (F30, Medium)

`sentin8or_auth.rs` computes its admin pre-filter as
`sentin8:dash:admin || sentin8:sys:admin || sentin8:sys:org:admin ||
sentin8:sys:env:admin`, and `admin.rs` `create_user` permits a cross-env
`env_id` when `is_platform_admin()` is true. With F25 fixed the membership
check remains the only cross-org wall; the pre-filter should accept only
`sentin8:auth:admin:read` / `write` and the platform marker.

Target state: only `sentin8:sys:admin` is treated as the platform-admin
bypass; `sentin8:sys:org:admin` and `sentin8:sys:env:admin` remain
object-scoped grants decided by the membership check, never a bypass.

#### 3.23.7 Func proxy-back target is unchecked (F31, Medium)

`sentin8-func/src/runtime.rs` builds its proxy-back client with a plain
`reqwest::Client::builder()` and executes the URL resolved from the
execute request's `callback_config` (`base_url` + path, or
`HostFunctionTarget::Explicit { url }`) with the supplied bearer. Any
holder of `sentin8:func:execute` (granted to tenant env admins by
provisioning) can make func POST to any URL, including loopback and
interior addresses.

Target state: the proxy-back target is validated with `validate_target`
and rides the egress-guarded client; an explicit target must resolve to
an owner the platform admits, not an arbitrary URL.

#### 3.23.8 Push provider host is unchecked (F32, Medium)

`sentin8-push/src/delivery_relay.rs` reads the tenant provider config's
`host` and `sentin8-push/src/adapters.rs` builds
`https://{host}/3/device` and posts through an unguarded client.

Target state: the APNs host is validated (an allow list of Apple push
hosts, or the egress guard with the operator allow list) and the adapter
uses the egress-guarded client, matching §3.14.

#### 3.23.9 BFF cookie-clear attribute mismatch (F33, Low)

`sentin8-bff/src/session.rs` `clear_sentin8_auth_cookie` emits
`SameSite=None` while the `__session` cookie it clears is `SameSite=Lax`.
The clear cookie should mirror the cookie it replaces.

#### 3.23.10 Consent flow puts the session credential in a URL (F34, Low)

`sentin8-auth/src/oauth.rs` builds the consent page redirect with
`session_token` in the query string, the auth-ui consent page reads it
from the query, and `GET /v1/auth/consent/accounts` takes it as a query
parameter. The session token is the bearer credential and the CSRF
credential, so query placement leaks it to logs, history and referrers.

Target state: the consent page authenticates from the same-site
`__session` cookie (the auth-ui is served from the auth host) and the
accounts endpoint authenticates from the cookie/bearer and requires the
CSRF header, never a `session_token` query parameter.

**Implemented (`SECH-34`).** `GET /v1/auth/consent/accounts` and the
consent proxy (`/v1/auth/consent/ui|approve|deny`) authenticate from the
`__session` cookie or a Bearer session token (`extract_session_token`), not
a query parameter; the approve/deny mutations also require `check_csrf`.
`POST /oauth/authorize/continue` resolves the session from the cookie or
Bearer and falls back to the body `session_token` only for a caller that
sends neither (the conformance rig sends `Authorization: Bearer`). The
auth-ui consent page drops `session_token` from its URL, and its three
calls (consent UI/accounts, authorize continue) ride the cookie plus the
`X-Sentin8-CSRF` header armed at sign-in / `GET /v1/session`. No consent
or authorize-continue request carries the session credential in a URL.

---

## 4. Invariants Added

1. The certificate authority never signs or returns key material to a caller
   it has not authenticated by workload certificate and found entitled to the
   hostname.
2. No two different workloads hold the same server private key.
3. A spawned process never holds the raw enrollment secret.
4. A cookie-authenticated BFF request with a foreign `Origin` is refused.
5. No SQL text contains a value derived from tenant input.
6. No service starts with a default or placeholder key.
7. A rate-limit key is never a client-supplied header value.
8. A workload resolves a secret only when its service is a declared consumer.
9. Every `SECURITY DEFINER` function pins its `search_path`.
10. No service answers a credentialed browser request from an origin it does
    not serve (F17).
11. A user-supplied credential is never returned in a response body (F17).
12. A service opens a filesystem path, socket or URL only after the platform
    admits the target (F18, F22).
13. No service starts on a fallback or hardcoded key in any signing path
    (F19).
14. An interior address is refused whether the target names it as a literal IP
    or resolves to it (F23).
15. A service reads or writes another service's records only through that
    service's owner API, never its tables (F24).

---

## 5. Delivery Constraints

- **One SDK tag for §3.1, §3.2 and the SDK half of §3.7.** These change
  contracts between the SDK and Acme, Captain and the proxy. The SDK moves by
  one patch component; every group re-pins the tag and rebuilds.
- **No mixed fleet.** A service on the previous SDK tag cannot obtain a
  certificate or enroll. The fleet is stopped, all groups are built, and the
  fleet is started; a rolling upgrade across the tag boundary is not
  supported.
- **Independent changes.** §3.3, §3.4, §3.5, §3.6, §3.8, §3.11, §3.12, §3.13
  and §3.15 each touch one service and carry no cross-service contract.
- **The shell CORS change (F17) moves the SDK.** Replacing
  `CorsLayer::very_permissive()` in the shared shell changes the SDK, so it
  ships on the same patch-tag cadence as §3.1/§3.2; services are rebuilt
  against it.
- **Schema changes** (§3.4, §3.9, §3.10, §3.15, F21) edit the `CREATE` statements
  and are applied by re-running bootstrap and init.

---

## 6. Backlog

Rows use the root `backlog.md` format.

| ID | Priority | Estimate | Description | Status |
|----|----------|----------|-------------|--------|
| SECH-1 | P0 | L | Certificate-authenticated, entitled issuance: every `/acme/*` issuance route requires a verified workload certificate, `entitled(workload, hostname)` gates orders, order/authz/cert records bind to the ordering workload, reuse is scoped by workload, the account and `revoke-cert` routes are removed, and the SDK fetcher presents the `{dash}-tls` pair. Design: `design/sentin8-security-hardening-design.md` §3.1 | Done |
| SECH-2 | P0 | L | Service-scoped bootstrap enrollment: Captain injects `HMAC(secret, service_type)` instead of the raw secret, Acme recomputes in constant time, mints only workloads the claimed service owns per the registry map, and clamps `days` to the leaf lifetime; the CLI derives its own claim. Design: `design/sentin8-security-hardening-design.md` §3.2 | Done |
| SECH-3 | P0 | M | BFF origin gate: CORS allows only `https://{app_host}`, an origin middleware refuses foreign-origin cookie requests (including `/ws` and `/subscribe`), and `bff-session` / `bff-pkce` become `SameSite=Lax`. Design: `design/sentin8-security-hardening-design.md` §3.3 | Done |
| SECH-4 | P0 | S | Flow sequence step without dynamic SQL: `flow.sequences (env_id, key, value)` with RLS replaces runtime `CREATE SEQUENCE`, the step key is pattern-validated at creation and execution, and step failures no longer return database error text. Design: `design/sentin8-security-hardening-design.md` §3.4 | Done |
| SECH-5 | P1 | S | BFF refuses to start without a real `SENTIN8_BFF_ENCRYPTION_KEY` (unset, empty, short, or the placeholder). Design: `design/sentin8-security-hardening-design.md` §3.5 | Done |
| SECH-6 | P1 | S | Acme record identifiers are pattern-validated and the record-path helper asserts containment under its directory. Design: `design/sentin8-security-hardening-design.md` §3.6 | Done |
| SECH-7 | P1 | L | Trusted client address: `X-Sentin8-Client-Ip` joins the TLS-injected header set (PROXY protocol v2 from registered proxy instances on L4, forwarded address from the bridge identity on L7, TCP peer otherwise); Auth rate limiting keys on it and stops reading `X-Forwarded-For`. Design: `design/sentin8-security-hardening-design.md` §3.7 | Done |
| SECH-8 | P1 | S | TOTP secrets always use the envelope: no XOR path, no insecure-key environment fallback, enrollment fails when the master key is absent. Design: `design/sentin8-security-hardening-design.md` §3.8 | Done |
| SECH-9 | P1 | M | Secrets consumer binding: `secrets.secrets.consumers`, certificate-path resolve refused for a non-consumer service, `PUT` and the admin form carry consumers, read audit records the real caller service, and every secret-creating flow names its consumer. Design: `design/sentin8-security-hardening-design.md` §3.9 | Done |
| SECH-10 | P1 | M | `SECURITY DEFINER` hygiene: setting-only RLS helpers become invoker functions, remaining definer functions pin `search_path` and qualify their references, and a check script fails `make test` on an unpinned definer function. Design: `design/sentin8-security-hardening-design.md` §3.10 | Done |
| SECH-11 | P2 | S | Storage signed-URL verification uses the MAC's constant-time verify. Design: `design/sentin8-security-hardening-design.md` §3.11 | Done |
| SECH-12 | P2 | S | Console front requires a verified email and platform-admin authorization before issuing a session; the seed grants it to console operators. Design: `design/sentin8-security-hardening-design.md` §3.12 | Done |
| SECH-13 | P2 | S | Remove permissive CORS from the Captain HTTP API and the Proxy management API. Design: `design/sentin8-security-hardening-design.md` §3.13 | Done |
| SECH-14 | P2 | M | Outbound fetch guard: inventory every fetch of a tenant-supplied URL, route each through one SDK helper (https only, no redirects, size and time caps, private-address refusal, operator allow list). Design: `design/sentin8-security-hardening-design.md` §3.14 | Done |
| SECH-15 | P3 | S | RLS policy text uniformity: drop the inert `sentin8_bypass_rls()` term and function; add the context-initialized term to the Cron and Secrets policies. Design: `design/sentin8-security-hardening-design.md` §3.15 | Done |
| SECH-16 | P3 | S | Remove the three tracked scratch logs at the platform group root and ignore the pattern. Design: `design/sentin8-security-hardening-design.md` §7 | Done |
| CLI-1 | P1 | S | Supervisor binary resolution: `captain restart` and `captain start` resolve the supervisor binary from the group layout anchored at the CLI executable rather than the caller's working directory, and restart pre-flights the replacement before stopping a running fleet. Design: `design/sentin8-security-hardening-design.md` §3.16 | Done |
| SECH-17 | P0 | L | Cross-origin session read (F17): the shared service shell's permissive CORS layer is replaced by a per-service origin allow list; `GET /v1/session` stops echoing the session token (the CSRF credential); `__session` moves off `SameSite=None`; the browser flow is verified against the OIDC session-management frame. Design: `design/sentin8-security-hardening-design.md` §3.22.1 | Done |
| SECH-18 | P1 | M | SMS modem target validation (F18): `POST /v1/admin/modems` validates `tcp_addr` against registered modem hosts or the egress allow list and `device_path` against a configured device root, at registration and before open. Design: `design/sentin8-security-hardening-design.md` §3.22.2 | Done |
| SECH-19 | P1 | S | Auth key fallbacks removed (F19): `dev_master_key_enabled` and `context_key` fail closed like §3.8; the same toggle is tracked for `hotel8-meta` in the vertical groups. Design: `design/sentin8-security-hardening-design.md` §3.22.3 | Done |
| SECH-20 | P2 | S | Unauthenticated internal routes (F20): Acme `POST /v1/internal/schedules/run` and App `POST /v1/internal/steps/execute` require a cert-bound M2M caller with the owning service's write scope. Design: `design/sentin8-security-hardening-design.md` §3.22.4 | Done |
| SECH-21 | P3 | S | Auth schema RLS gaps (F21): `ENABLE` + `FORCE` RLS on `auth.webhook_attempts` and `auth.actor_revocations`, `FORCE` on `auth.role_nesting`, drop `auth.m2m_dcr_credentials` and its grant. Design: `design/sentin8-security-hardening-design.md` §3.22.5 | Done |
| SECH-22 | P1 | S | F22 / F15 residual: the `smtp_relay` client uses the egress guard for the tenant-supplied `gateway_url`. Design: `design/sentin8-security-hardening-design.md` §3.22.6 | Done |
| SECH-23 | P0 | M | Egress guard literal-IP bypass (F23): the interior-address refusal runs before the connector for any literal-IP host, not only after DNS resolution, so a tenant target like `https://127.0.0.1:9999/...` is refused. Design: `design/sentin8-security-hardening-design.md` §3.22.7 | Done |
| SECH-24 | P1 | M | Sys cross-schema membership read (F24): `GET /v1/org/{org_id}/memberships` resolves members through auth's owner API (no unqualified `auth` reads) and membership removal goes through the owner API instead of a discarded cross-schema DELETE. Design: `design/sentin8-security-hardening-design.md` §3.22.8 | Done |
| SECH-11b | P2 | S | F11 reopen: `SignedUrlCodec::verify` still compares with `!=` (`storage.rs:109`); use the MAC's constant-time verify. Design: `design/sentin8-security-hardening-design.md` §3.11 | Done |
| SECH-9b | P1 | S | F9 residual: the bearer path of `POST /v1/secrets/resolve` skips the consumer binding; decide A7 and enforce it. Design: `design/sentin8-security-hardening-design.md` §3.9 | Done |

---

## 7. Assumptions and Open Questions

Each assumption is confirmed before the story that depends on it starts.

| ID | Assumption or question | Affects |
|---|---|---|
| A1 | The Acme listener requests a client certificate on every handshake while still admitting certificate-less first-boot callers of `POST /v1/client-cert`, independent of the `SENTIN8_TLS_CLIENT_AUTH` posture. | §3.1 |
| A2 | The registry record's `service_type` names the service that owns the workload. If it names something else, enroll publishes an explicit owner field. Enroll writes the record before the service's first spawn. | §3.2 |
| A3 | The operator "request certificate" action in the Acme admin surface uses a Shield-gated admin route, not the public `/acme/*` routes. | §3.1 |
| A4 | No BFF flow depends on its cookies being sent on a cross-site subresource or cross-site POST. Confirmed by the e2e suites before the cookie change ships. | §3.3 |
| A5 | Upstream-relayed order identifiers match the identifier pattern. | §3.6 |
| A6 | Enterprise connections use the same XOR fallback as TOTP secrets (stated in a code comment, not read). | §3.8 |
| A7 | Which callers use the bearer path of `POST /v1/secrets/resolve`, and whether user tokens should be refused there in favour of the admin reveal route. | §3.9 |
| A8 | Every hostname a service orders resolves to that same service in the host mapping (including app and `bff.` hostnames); otherwise the entitlement rule gains the missing case. | §3.1 |
| A9 | The registered proxy instance addresses are available to the TLS acceptor from the in-process service-discovery snapshot. | §3.7 |
| A10 | The OIDC session-management frame and silent authentication still work when `__session` leaves `SameSite=None` (both are same-site subresources of the auth host); the e2e suite and one OAuth login confirm before the cookie change ships. Confirmed: `__session` is now `SameSite=Lax` and the e2e browser suites pass. | F17 (§3.22.1) |
| A11 | The browser-side F17 exploit (a real page on a foreign origin reading the session body) is reproducible before the fix; the probe recorded so far is header-level plus the e2e cookie attributes. | F17 (§3.22.1) |
| Q1 | Server private keys are generated and stored by the certificate authority. Moving key generation to the requesting workload (a real CSR) would remove leaf keys from the authority's disk; it needs post-quantum CSR support in the SDK and is not part of this design. | - |
| Q2 | The root CA key is online and unencrypted at rest (owner-only file mode). Offline or sealed root storage is not part of this design. | - |

Coverage note: the messaging, AI and inference services received only a
shallow review pass, and the event bus, function sandbox, scheduler,
statistics, dashboard, shared UI package and CLI were not re-verified after
the first pass. They may hold findings this design does not cover. The
second pass (§3.22) re-read the shared service shell, the Auth schema and
the SMS, App and Post fetch paths, and confirmed the remaining findings in
this document; it did not extend coverage to the vertical groups (the
`hotel8-meta` key fallback is noted in §3.22.3).

---

## 8. Implementation Status

Every story in this design is implemented and unit-tested. The re-audit
findings (§3.22) are implemented and were verified against the running
fleet through live verification. The two F17 items (§3.22.1) and F23/F24,
which live verification added, are also implemented and verified (§3.22.7,
§3.22.8). One row per design section:

| Section | Where | Notes |
|---|---|---|
| §3.1 | `sentin8-acme` (`src/acme.rs`, `src/issuance.rs`, `src/state.rs`, `src/server.rs`), `sentin8-sdk` (`tls/src/certs.rs`, `tls/src/resolver.rs`) | Issuance is certificate-authenticated: every `/acme/*` issuance route reads the TLS-injected `X-Sentin8-Client-Cert-Subject` (401 without it), `entitled(workload, hostname)` gates orders (the owning service's hostname, the ingress bridge, a built-in local form), records bind to the ordering workload (403 on mismatch), reuse is scoped by workload, the account and `revoke-cert` routes are removed, and the SDK fetcher presents the `{dash}-tls` pair and drops the `new-account` step. Acme's router applies `context_middleware` so the client-certificate headers are injected. |
| §3.2 | `sentin8-sdk` (`core/config/src/bootstrap.rs`, `identity/m2m/src/lib.rs`), `sentin8-captain` (`src/catalog.rs`, `src/main.rs`), `sentin8-acme` (`src/acme.rs`), `sentin8-cli/src/auth.rs` | Captain injects a per-service claim `hex(HMAC-SHA256(secret, "sentin8-enroll-v1|" + service_type))` plus `SENTIN8_BOOTSTRAP_SERVICE` instead of the raw secret; Acme recomputes it in constant time, mints only workloads the claimed service owns (registry-backed, fail-closed), and clamps `days` to the leaf lifetime; the CLI derives its own `sentin8:cli` claim. |
| §3.3 | `sentin8-bff` (`src/origin.rs`, `src/server.rs`, `src/session.rs`, `src/handlers.rs`) | Origin gate middleware, CORS predicate on `https://{app_host}` (falls back to the `Host` header because the CORS layer runs outside the TLS context middleware), `bff-session` and `bff-pkce` now `SameSite=Lax`. |
| §3.4 | `sentin8-flow` (`sql/init.sql`, `src/steps_generic.rs`, `src/handlers.rs`, `DESIGN.md`, `BUSINESS.md`) | `flow.sequences` table with RLS; key validated at workflow creation (400) and execution; step failures return fixed messages, never database text. |
| §3.5 | `sentin8-bff/src/config.rs` | Refuses to start when `SENTIN8_BFF_ENCRYPTION_KEY` is unset, short, or the retired placeholder. |
| §3.6 | `sentin8-acme` (`src/config.rs`, `src/acme.rs`, `src/admin_ui.rs`) | `safe_order_path` / `safe_authz_path` / `safe_cert_dir` validate `[A-Za-z0-9_-]{1,64}` and assert the join stays under its directory; non-record ids are 404. |
| §3.7 | `sentin8-sdk` (`tls/src/proxy_protocol.rs`, `tls/src/context.rs`, `tls/src/resolver.rs`), `sentin8-proxy` (`src/pipe.rs`, `src/tls_proxy.rs`, `src/header_injector.rs`, `src/server.rs`), `sentin8-auth/src/bot_protection.rs` | `X-Sentin8-Client-Ip` joins the TLS-injected header set: PROXY protocol v2 from a registered proxy instance on L4, the bridge-identity forwarded-address header on L7, the TCP peer otherwise. Auth keys its rate limiter on it and stops reading `X-Forwarded-For` / `X-Real-Ip`. |
| §3.8 | `sentin8-auth` (`src/mfa.rs`, `src/webhooks.rs`, `src/enterprise_connections.rs`, `DESIGN.md`) | Envelope-only helpers take an explicit master key; XOR path, dev-insecure key, and legacy fallback removed; missing key is a 503 at write and a hard failure at read. |
| §3.9 | `sentin8-secrets` (`sql/init.sql`, `src/handlers.rs`, `src/admin_ui.rs`, `DESIGN.md`), `sentin8-cli/src/secrets.rs`, `sentin8-secrets/sdk/crates/secrets/src/client.rs` | `secrets.secrets.consumers TEXT[]` (default `{}`); `POST /v1/secrets/resolve` refuses a non-consumer workload with 403; the tenant selector stays an operator-only path; `PUT` and the admin form carry consumers; the read audit records the real caller service; the client SDK gains `put_with_consumers`. **Re-audit (now fixed)** - the consumer check runs on both resolve paths (certificate and M2M bearer); a user or delegated token is refused 403 there and reveals through the audited admin reveal route; the CLI `resolve` action moved to that admin reveal route. Tracked as `SECH-9b`. |
| §3.10 | `sentin8-cli/src/migrations/platform.sql`, `public_helpers.sql`, `vertical_substrate.sql`, service `sql/` files, `scripts/check-security-definer.py`, root `Makefile` | Setting-only RLS helpers are `SECURITY INVOKER`; every remaining `SECURITY DEFINER` function pins `search_path = <schema>, public, pg_temp`; `sentin8_outbox_unrelayed_envs` resolves the calling role's schema from `pg_roles.rolconfig` (via `session_user`); `make lint-security-definer` runs the check script in `make test`. |
| §3.11 | `sentin8-storage/src/storage.rs`, `DESIGN.md` | Signed-URL verification compares the decoded HMAC bytes, not the encoded strings. **Re-audit: now fixed** - `Hmac::verify_slice` replaces the `!=` compare (`storage.rs`); tracked as `SECH-11b`. |
| §3.12 | `sentin8-console-auth` (`src/identity.rs`, `src/flow.rs`, `src/server.rs`, `DESIGN.md`) | Requires `sys:admin` scope on the issued token and a verified email; session and pending cookies gained `Secure`. |
| §3.13 | `sentin8-captain/src/server.rs`, `sentin8-proxy/src/server.rs` | Permissive CORS layers removed from both management APIs. |
| §3.14 | `sentin8-sdk` (`core/middleware/src/outbound_fetch.rs`, `core/middleware/src/mtls.rs`), `sentin8-auth`, `sentin8-ai`, `sentin8-flow`, `sentin8-post`, `sentin8-captain` (env propagation), root `Makefile` (`start-conformance`) | One egress guard (`guarded_client` / `apply_egress_guard`) requires `https`, disables redirects, caps size and time, and refuses loopback, private, link-local, unique-local and reserved addresses after DNS resolution; `SENTIN8_EGRESS_ALLOW_CIDRS` admits operator-chosen ranges. The fetch-site inventory is in §3.14. **Re-audit: now fixed** - `smtp_relay` validates and sends its `gateway_url` through the egress guard, and the SNS region is validated (F22, §3.22.6, `SECH-22`). |
| §3.15 | service `sql/*.sql`, `sentin8-cli/src/migrations/{platform,public_helpers}.sql` | The `sentin8_bypass_rls()` term is removed from every policy and the function is dropped (platform database and bootstrap); the Cron and Secrets policies gain the `sentin8_context_initialized()` term. |
| §3.16 | `sentin8-cli/src/captain.rs` | `group_root()` anchors the supervisor search at `current_exe()` instead of the caller's working directory; `captain restart` pre-flights the replacement binary and refuses to stop a running fleet when it is missing. |
| §3.22 | `sentin8-sdk` (`shell/shell/src/lib.rs`, `core/middleware/src/outbound_fetch.rs`), `sentin8-acme`, `sentin8-app`, `sentin8-auth`, `sentin8-storage`, `sentin8-post`, `sentin8-secrets`, `sentin8-cli`, `sentin8-sms` | Re-audit findings F17 - F24 (`SECH-17` - `SECH-24`), `SECH-9b`, `SECH-11b`. Implemented and live-verified: shell CORS is default-deny with an opt-in `with_cors_origins` allow list (F17 - `GET /v1/session` returns a derived `csrf_token` and never the session token; `__session` is `SameSite=Lax`); SMS modem target validation (F18; loopback `tcp_addr`, out-of-root and `..` `device_path` refused); Auth key fallbacks fail closed (F19); Acme `schedules/run` and App `steps/execute` authenticated with owner-granted scopes (F20; both 401 unauthenticated); Auth schema RLS on `webhook_attempts`/`actor_revocations`/`role_nesting` and the retired `m2m_dcr_credentials` dropped (F21; verified in the live database after re-applying the init migration); `smtp_relay` egress guard + SNS region validation (F22; the http scheme and the unresolved credential paths refused); storage constant-time MAC verify (`SECH-11b`; valid URL serves, tampered signature 403); secrets consumer binding on the bearer path (`SECH-9b`; user token on the machine route 403, operator admin reveal 200). Open: none. The `GET /v1/session` token echo and `__session` `SameSite=Lax` items (F17) are implemented, and the egress guard's literal-IP bypass (F23, `SECH-23`) and the sys cross-schema membership read (F24, `SECH-24`) are also implemented and live-verified (F23: a loopback `https` gateway is refused before connect; F24: the org memberships endpoint answers 200 and its removal route 204). |

The delivery constraint in §5 still applies to a cross-tree deployment: §3.1,
§3.2 and §3.7 change SDK-to-service wire contracts, so a production rollout
moves the SDK by one patch tag, stops the fleet, rebuilds every group and
starts it again. In this development tree the per-repo `[patch]` SDK overrides
resolve the sibling `sentin8-sdk` checkout, so the platform services link the
updated SDK directly.

Implementation notes:

- **§3.1/§3.2 identity:** the `{dash}-tls` workload is minted lazily by the
  TLS resolver's Sys-resolve transport; platform services declare it in
  `m2m_grants` (e.g. `sentin8-auth-tls`, `sentin8-keys-tls`). The entitlement
  rule derives the owning service from the host mapping and the workload
  naming convention; a mapping miss is a refusal.
- **§3.7 client address:** the PROXY v2 hop (proxy L4 splice to backend) and
  the bridge-identity forwarded-address header are one SDK + proxy change; a
  new service linking an older published SDK tag cannot present these headers.
- A new platform service repo must carry the tree-root SDK `[patch]` section
  (see any sibling's `Cargo.toml`), otherwise it links the published tag and
  cannot present the §3.2 enrollment claim. The §3.7 consequence is the same
  binary gap: the published-tag acceptor cannot parse the PROXY v2 preamble,
  so the proxy's L4 splice to that service dies with a TLS decode error and
  the service is unreachable through the ingress even though it reports
  `Active`. `sentin8-command`, `sentin8-infer` and `sentin8-sms` had no
  `[patch]` section and were exactly this case; all three now carry it.
- The proxy `domain_resolver` unit tests require `SENTIN8_DOMAIN` to be
  unset in the test process (they use a fixture domain); this is pre-existing
  and unrelated to §3.13.
- **Re-audit (§3.22):** a second pass against the code confirmed 13 of the 16
  original findings and CLI-1 in full, found §3.9, §3.11 and §3.14
  incomplete, and added F17 - F22. The F17 evidence is a header-only probe
  against the running fleet plus the recorded e2e cookie attributes; the
  browser exploit path is not executed, and the fix must re-check the OIDC
  session-management frame before `__session` leaves `SameSite=None`.
- **Live verification of §3.22:** the rebuilt services were rolled through
  Captain and probed against the running fleet; the auth init migration was
  re-applied through `vertical enroll` (the content-hash ledger re-applies an
  edited `sql/init.sql` once the binary embedding it is rebuilt). The full
  e2e suite passed except the pre-existing `command.spec` failure and an
  intermittent `sys.spec` 500 that led to F24. Two findings came out of this
  pass and are recorded in §3.22.7 and §3.22.8: the egress guard's
  literal-IP bypass (F23) and the sys memberships handler reading Auth tables
  across the schema boundary (F24).
