# sentin8/ Platform Group - Detailed Design

> Autonomous, Quantum-Safe, Ultra-Low-Latency Enterprise Core

> **Audience**: maintainers and architects modifying the platform group.
> For the overview read `README.md`; for business scope read `BUSINESS.md`.
> The repository-split design of record is
> `../design/sentin8-repository-split-design.md` (RS).

## 1. Scope & Context

The platform group owns the entire **shared plane** of the tree: the SDK
workspace (`sentin8-sdk`), the starters, the platform services, the
Flutter package + platform apps, e2e, and packaging. It is the bottom of
the repo DAG - vertical groups consume it exclusively through the
`sentin8` facade git pin (RS §2.3), never through local paths.

```mermaid
graph TD
    subgraph GROUP["sentin8/ group folder (plain dir, RS 4.4)"]
        SDK["sentin8-sdk (tag sdk-v0.1.0)<br/>core + identity + tls + bus + shield<br/>+ shell + sdk-crates + facade"]
        CLI["sentin8-cli"]
        CAPT["sentin8-captain"]
        SVCS["the sentin8-{svc} platform services"]
        FLUT["sentin8-flutter + apps"]
        E2E["sentin8-e2e"]
        PACK["sentin8-packaging"]
    end
    SDK --> CLI
    SDK --> CAPT
    SDK --> SVCS
    SDK --> FLUT
    SDK --> PACK
    CLI -->|execs binaries, never links| SVCS
    CAPT -->|spawns binaries, never links| SVCS
```

### 1.1 Domain units - Verticals and Extensions

The tree has three concepts. The platform group defines them here; every other
document references this section instead of restating it.

| Concept | What it is | Who it serves |
|---|---|---|
| **Sentin8** | The platform: the shared plane every domain unit runs on (identity, TLS, bus, storage, shield, dash, bff, AI, the in-fleet model runtime) | Every domain unit |
| **Vertical** | A business domain sold as its own product line, under its own brand and regulatory regime | A market outside the company |
| **Extension** | A domain that extends the platform's own operation rather than addressing an external market | The organisation that operates Sentin8 |

The classification test is about the **market**, not the shape:

> A domain unit is a **Vertical** when its customers are outside the
> organisation operating Sentin8. It is an **Extension** when that
> organisation is its user. Same mechanism, different market.

A service-management unit is the reference Extension: the operator uses it to
run the services it delivers. A banking unit is the reference Vertical: it is
sold to a bank.

```mermaid
graph TD
    subgraph PLAT["Sentin8 - the platform (shared plane)"]
        SDK["sentin8-sdk"]
        CORE["identity · tls · bus · storage<br/>shield · dash · bff · auth · ai<br/>infer · command center"]
    end
    subgraph DOM["Domain units (all built by vertical init / enroll)"]
        subgraph VERT["Verticals - external markets"]
            V1["vertical A"]
            V2["vertical B"]
            VN["... other verticals"]
        end
        subgraph EXT["Extensions - the operator's own operation"]
            S["extension"]
        end
    end
    V1 -->|"sentin8 facade pin only"| SDK
    V2 --> SDK
    VN --> SDK
    S --> SDK
    S -.->|"operated by the same organisation"| PLAT
```

**Kind is declared, never inferred.** The two classes are structurally
identical - both own a database, a service set, an SDK facade, apps, and
registration fragments, and both are created by `vertical init` / `vertical
enroll`. Nothing in the shape of a repo reveals its class, so it is data:

- the group's registration declares `"kind": "vertical" | "extension"`
  (`VerticalRegistry::kind`, applied to every `sys.vertical_services` row at
  enroll);
- the documentation declares it in the unit's doc titles, e.g.
  `# example - Detailed Design Document (Extension)`.

**Kind and status are orthogonal.** A planned domain unit carries its kind and a
status separately; do not invent a third class for "not built yet". A planned
Vertical holds only its design corpus until its services ship.

**Naming rules.**

1. The umbrella term for "either one" is **domain unit**. Do not use "vertical"
   as the neutral word.
2. The **enrollment mechanism keeps the name "vertical"**: `vertical init`,
   `vertical enroll`, `vertical-registry.json`, `sys.vertical_services`. Those
   identifiers address both classes and are not renamed.
3. **"Extension" is title-case and means this class only.** Tenant-authored
   logic - code a customer deploys into the platform - is called an **edge
   function** (Sentin8:Func / WASM), never an "extension".

## 2. Runtime Architecture

Boot & run order follows RS §5 (design of record): captain spawns before
any service; tiers are health-gated (D6: each tier waits for `Active`,
bounded by `SENTIN8_CAPTAIN_TIER_GATE_TIMEOUT`, default 60s).

```
tier 1  acme            tier 4  db storage post cron stat secrets keys func flow ai infer command
tier 2  auth, proxy     tier 5  sys, app
tier 3  bus             tier 6  bff, web
```

Hard boot dependencies (fatal): PostgreSQL for every service; Valkey for
`bus`, `stat`, `bff`, `captain` (proxy degrades to poll). Everything
cross-service is fail-open at boot (outbox rows park; DCR retries every
3s in background).

## 3. The Infrastructure Contract (§2.2.1)

`docker-compose.yml` in THIS folder is the single dev infra for the whole
tree - PostgreSQL 18 (the platform DB `sentin8` + one database per
vertical, created by `sentin8-cli vertical init`) and Valkey (streams,
captain registry, MemBus, session store). Vertical groups carry **no**
compose files; their services reach the same localhost endpoints. This
mirrors production ownership: the platform operates the data plane.

Both infra images are **PQ-capable by base OS**: PostgreSQL runs
`pgvector/pgvector:pg18-trixie` (Debian 13, OpenSSL 3.5.x) and Valkey
runs `valkey/valkey:9-alpine` (OpenSSL 3.5.x) - both parse ML-DSA-65 /
SLH-DSA certificate chains and negotiate the X25519MLKEM768 TLS group
(acme DESIGN "CA families per mode"). The image choice is a
TLS-verification requirement, not a preference: the bookworm-based
`pgvector:pg18` tag ships OpenSSL 3.0, which cannot parse PQ signatures
at all. The infra TLS MATERIAL mints through the ACTIVE mode's family
 the sqlx transport is native-tls (system OpenSSL 3.5.x),
which parses and presents ML-DSA-65 client keys and verifies ML-DSA
chains - a client on the shared stack can do PQ TLS to the data plane.

### 3.1 Valkey certificate identity (auth DESIGN §4.3f)

The Valkey plane runs on **certificate identity** - the same Acme-issued
workload certificate that authenticates service→service calls (§4.3f)
also authenticates service→Valkey connections:

```mermaid
sequenceDiagram
    participant W as Service (cert CN=m2m-{workload})
    participant V as Valkey 9 (tls-auth-clients yes)
    participant E as vertical enroll
    E->>V: ACL SETUSER m2m-{workload} ~<key patterns> +<commands>
    E->>V: ACL SETUSER m2m-registry-writer ~m2m:* +hset…
    W->>V: TLS handshake (client cert, Acme Root CA)
    V->>V: CN → ACL user (same name) - no secret
    V-->>W: connection authorized as that user
```

- **Transport**: the TLS listener presents an Acme server cert; clients
  present their workload cert; `tls-auth-clients yes` - no certificate,
  no connection. The plaintext listener is retained ONLY on the container
  loopback for the local control path (captain, dev tooling).
- **Authentication**: Valkey 9 maps the client cert's CN to the ACL user
  of the same name. Workload names keep their colons (`m2m-sentin8:sys`)
  - verified accepted by ACL usernames. There are NO Valkey secrets.
- **Authorization**: `vertical enroll` provisions per-workload ACL users
  from the same service fragment that declares PG roles and registry-map
  entries (key patterns + command allowlists; zero core vertical
  knowledge, §4.14). The single `m2m-registry-writer` user is the ONLY
  identity with write rights on `m2m:workloads`/`m2m:declared` - the
  token-free authorization record is not writable by any service.
- **Client**: the SDK ships ONE cert-presenting Valkey client factory
  (`sentin8_middleware::valkey_client(workload)`); every
  client-construction site in the tree routes through it, passing the
  `service_type` each service already hardcodes in its `main.rs`. The
  default ACL user is reduced to read-only infra keys and the local
  control path.
- **GLIDE**: the client engine is **Valkey GLIDE** (`valkey-glide`,
  imported as `glide`) - the platform's mandated Valkey client. The
  factory constructs `GlideClient` with `TlsConfig::SecureTls`, the
  public CA chain (`tls_ca_cert`), and the workload's m2m pair
  (`client_identity`) - glide-core owns reconnection and backoff
  natively, absorbing the retry scaffolding the previous
  ConnectionManager-based client needed. The factory/membus/registry/
  discovery/metrics surfaces keep their method shapes (GLIDE mirrors
  the typed-command API) so call sites migrate mechanically.
- **URL derivation **: a Valkey URL under certificate
  identity is pure structure - scheme + host + port; the client
  certificate authenticates and the per-workload ACL namespaces
  authorize, so no secret component exists. The URL the SDK factory
  receives DERIVES from the plane: `sentin8_config::
  service_valkey_url()` builds `valkeys://{SENTIN8_VALKEY_HOST}:
  {SENTIN8_VALKEY_PORT}/0` (defaults `localhost:6379`). The `/0` suffix
  is explicit-but-inert - `valkey_client`'s `parse_host_port` discards
  the number and GLIDE connects at its default DB 0; the historical
  `SENTIN8_{AUTH,BFF,STAT}_VALKEY_URL=/1|/2|/3` lines were
  inoperative and are retired. Logical-DB isolation was never the
  mechanism - the ACL key namespaces (`~{ns}:*` per workload, §3.1
  authorization) are and remain the only isolation boundary. Call
  sites resolve: explicit `{SERVICE}_VALKEY_URL` env var (override)
  → else the derived URL; the four Valkey env lines retire from the
  operator `.env` (captain propagates the host/port vars instead).

### 3.2 PostgreSQL certificate identity

The PostgreSQL plane runs on the SAME certificate-identity model as
Valkey §3.1 - the Acme-issued workload certificate authenticates the
service→PostgreSQL connection; there are no database passwords. The
mapping from certificate identity to PostgreSQL role is
**registration-driven**, provisioned by `vertical enroll` from each
service's own `--print-registration --section=pg_roles` fragment, so the
platform core carries zero knowledge of future verticals (§4.14) - the
enroll loop that already creates the role also binds the cert identity
to it, in the same pass.

```mermaid
sequenceDiagram
    participant E as vertical enroll
    participant PG as PostgreSQL 18 (hostssl + cert + map)
    participant W as Service (cert CN=m2m-{workload})
    E->>PG: CREATE ROLE {role} LOGIN (no password) NOBYPASSRLS
    E->>PG: pg_ident.conf: map certident {pguser} m2m-{workload}
    W->>W: ensure_workload_certificate (Acme pair, ClientAuth EKU)
    W->>PG: SSLRequest → TLS handshake (client cert, VerifyFull vs CA chain)
    PG->>PG: cert auth: CN m2m-{workload} → map lookup → {role}
    PG-->>W: connection authorized as {role} - no password
```

- **Transport**: TLS-only, mirroring Valkey. `ssl=on` with the Acme
  server leaf (`postgres-server.crt`/`.key`, CN `infra-postgres`,
  SANs `localhost` + loopback IPs - same profile as `infra-valkey`),
  `hostssl` only in `pg_hba.conf` (no `host` lines at all), and the
  client cert REQUIRED (`clientcert=verify-full` semantics via the
  `cert` auth method). A plaintext listener does not exist; sqlx's
  `PgSslMode::VerifyFull` refuses downgrade.
- **Authentication**: `pg_hba.conf` uses the `cert` method - the
  connection's PostgreSQL role is decided purely by the certificate.
  `pg_ident.conf` carries one `pgm` map whose rows are written by
  `vertical enroll` (and `db bootstrap` for platform roles) as plain
  text rows - PostgreSQL parses both files only at startup and on SIGHUP
  (`pg_reload_conf()`), so the enroll write ARMS the map by running
  `SELECT pg_reload_conf()` over the operator identity right after the
  write (a written-but-never-reloaded row is dead). The
  `pg_hba_file_rules`/`pg_ident_file_mappings` views re-parse for
  display only - they are NOT evidence of the active parse.
- **Authorization**: unchanged from DBX - roles stay `NOBYPASSRLS`,
  RLS stays mandatory, per-database CONNECT remains revoked from
  vertical roles. Certificate identity REPLACES the SCRAM placeholder
  password; it adds nothing to authorization.
- **Identity binding is vertical-agnostic**: the map row derives from
  the service's declared `PgRole.role` + the workload name the service
  already self-describes (`service_type` in the registration JSON).
  Enroll creates role + map row in one pass; `example_ledger_service`
  binds to `m2m-example:ledger` without any platform code knowing
  `example` exists.
- **Client**: `sentin8_config::pg_pool::connect` becomes the single
  cert-presenting factory (mirroring `sentin8_middleware::valkey_client`)
  - every DB connect site in the tree routes through it. It resolves
  the workload pair (`SENTIN8_M2M_CREDENTIALS_DIR`, infra-tls fallback
  for fixed identities) and the public CA chain, builds
  `PgConnectOptions` with `VerifyFull` + root CA + client identity,
  and REJECTS DSNs carrying a password component - a password-bearing
  DSN is a misconfiguration, not a degraded mode.
- **SQLX transport (native-tls)**: every workspace `Cargo.toml` enables
  sqlx's `tls-native-tls` feature - the PG transport runs on the system
  OpenSSL (3.5.x on both the dev host and the appliance runtime), not
  on rustls. Rationale sqlx 0.8's rustls features hardcode
  their crypto provider (`ring` or `aws-lc-rs`) with NO public injection
  API - ring cannot parse ML-DSA-65 client keys or verify ML-DSA chains,
  so a rustls-based sqlx transport structurally cannot serve the
  exclusive posture. The system OpenSSL parses ML-DSA-65 private keys
  (verified live: `openssl pkey` on the exclusive family's material) and
  builds ML-DSA/X25519MLKEM768 handshakes - the same library family the
  PostgreSQL server itself terminates TLS with, making the link's two
  halves one crypto stack. The full contract is unchanged:
  `PgConnectOptions` feeds the root CA, client identity, and
  `VerifyFull` through `native_tls::Identity::from_pkcs8` (PEM cert
  stack + PKCS#8 PEM key - the exact format the m2m mint loop writes).
  Every OTHER TLS surface in the fleet (sentin8-tls service plane,
  reqwest outbound HTTPS, valkey-glide) keeps the platform's own
  PQ provider (its `install_platform_provider`).
  sqlx 0.8 compiles NO TLS support without a TLS feature; DSNs may gain
  `sslmode=verify-full`.
- **DSN derivation **: under certificate identity a
  service DSN is PURE STRUCTURE - role + host + database, no secret -
  so every service's DSN derives from the `service_type` it already
  hardcodes in `main.rs`: `sentin8_config::service_database_url(
  service_type)` builds `postgres://{role}@{host}:{port}/{vertical}`
  (role = canonical identity with `:`→`_` + `_service`, `:worker`
  segments resolving to the parent role; database =
  `expected_database_name` - the vertical, VDC §VDC.3; host/port from
  `SENTIN8_PG_HOST`/`SENTIN8_PG_PORT`, defaults `localhost`/`5432`).
  `ShellConfig::from_env` resolution order: explicit
  `{SERVICE}_DATABASE_URL` env var (override, highest precedence) →
  else the derived DSN. The wrong-database guard stays as the
  belt-and-suspenders check on whatever resolved. Consequence: a
  vertical needs ZERO DSN lines in the operator `.env` (the per-service
  `*_DATABASE_URL` blocks are retired from `.env`/`.env.example`;
  captain's catalog-declared `database_env_vars` propagation stays as
  the override channel for custom topologies), and a future vertical
  wires its database plane by enrolling alone (§4.14 parity).
- **Boot order**: `make infra-tls` (offline mint: postgres server leaf +
  `postgres-ops` operator pair + pg_hba/pg_ident seed files) →
  `make infra-up` (PostgreSQL starts TLS-only) → `db bootstrap` /
  `vertical init` (roles + map rows) → `make start` (fleet).
- **Provision-on-boot**: the cold-boot `make start` path converges the
  platform's declarative enrollment (roles + `pgm` certificate-identity
  rows + Valkey ACL users + M2M grant rows) idempotently BEFORE spawning
  the fleet (CLI DESIGN §4.2) - the identity plane self-heals after any
  `{state_dir}/secrets` reset inside the boot the operator already runs; a
  manual `make enroll` remains the operator's convergence surface.
- **Bootstrap tier**: `db bootstrap` and operator tooling connect as
  the DDL-only superuser via the `postgres-ops` infra pair (CN
  `m2m-postgres-ops`, an operator-held identity like `valkey-admin`)
  mapped to role `sentin8`; `DATABASE_URL`'s password component is
  retired.
- **Shield substrate grants (platform DB)**: the Shield runtime's
  sync-reload-on-empty-coverage self-heal (`shield/src/runtime.rs`) may
  run INSIDE any platform service's request path - it seeds the env's
  template policy sets through the CALLING service's own pool + role
  (`sentin8_set_tenant_context` + `INSERT INTO sys.policy_sets`). The
  enroll platform-grants block therefore converges
  `GRANT SELECT, INSERT, UPDATE ON sys.policy_sets` to every
  `sentin8_%_service` platform role (mirroring the vertical substrate's
  loop - auth's provisioning endpoint exercises it at env
  creation, before the event-driven env-init refresh lands).
- **Client cert EKU**: the m2m workload pairs already carry `ClientAuth`
  EKU (`sign_client_leaf`) - PostgreSQL's client-cert verification
  accepts them unchanged.

#### 3.2.1 Files on disk (target state)

| File | Owner | Purpose |
|---|---|---|
| `{secrets}/infra-tls/postgres-server.crt/.key` | `make infra-tls` | PostgreSQL TLS server leaf |
| `{secrets}/infra-tls/postgres-ops.crt/.key` | `make infra-tls` | Operator/DDL identity (map → `sentin8` superuser) |
| `{secrets}/infra-tls/pg_hba.conf` | `make infra-tls` | TLS-only HBA (hostssl+cert, local trust) |
| `{secrets}/infra-tls/pg_ident.conf` | `make infra-tls` + enroll | CN→role map (`pgm`), registration-driven |
| `{secrets}/acme-ca/root-ca.crt` | `make infra-tls` | Published root+intermediate chain |
| `{secrets}/m2m-credentials/{workload}.crt/.key` | m2m mint loop | Per-workload client pairs |

#### 3.2.2 Boot & tooling paths

- `sentin8-cli db bootstrap` presents the `postgres-ops` pair via the
  SDK factory.
- `vertical init` / `vertical enroll` / `dev-destroy.sh` use the same
  `postgres-ops` identity for the maintenance connection (the same role
  the bootstrap tier uses today - passwordless now).
- **Platform census convergence**: the fixed plane's `pgm` rows
  (operator + every platform service role) re-converge on EVERY
  `db bootstrap` / `vertical enroll` pass (`platform_pg_ident_rows`
  + the pass-collected rows) - the map self-heals after any
  `{state_dir}/secrets` reset without a fleet-wide re-init. The fragment set is
  DERIVED, never listed: `make enroll` and the boot pass both enumerate
  the binary prefix's repos and enroll whichever carry
  `service-registration.json` - a new platform repo joins both the
  enroll surface and the boot provisioning by existing, no inventory to
  forget (the list-staleness class is structurally gone).
- The compose healthcheck stays `pg_isready` (no auth performed).
- `sentin8-cli infra` status line connects via the factory as the
  `postgres-ops` identity (read-only summary).
- sqlx compile-time macros (`sqlx::query!`) are NOT affected - every
  repo ships committed `.sqlx` offline caches; builds never connect.

#### 3.2.3 Rejected alternatives

- **PostgreSQL 18 OAuth (OAUTHBEARER)** - requires an
  `oauth_validator_libraries` module (does not exist in the repo, is
  not shipped by the image) and sqlx has no OAUTHBEARER client support.
  mTLS achieves the same per-service role isolation with the existing
  Acme plane.
- **mTLS transport + SCRAM password** - keeps a shared plaintext secret
  on every role, defeating the point of certificate identity (the
  Valkey precedent set: no secrets on the data plane).
- **Static per-service `pg_ident.conf` rows in core** - reintroduces
  per-service knowledge into the platform, violating §4.14. The map is
  registration-driven.

#### 3.2.4 Renewal

Workload pairs (30d) and infra leaves (90d) renew inside their existing
windows (`ensure_workload_certificate` 7-day window; infra 14-day). Pools
re-handshake on reconnect; `pg_hba.conf`/`pg_ident.conf` changes arm on
the next SIGHUP (every CLI write reloads), so rotation never needs a
server restart.

#### 3.2.5 pgAdmin console (dev operator surface)

pgAdmin 4 is an optional **convenience plane** in front of the SAME
local PostgreSQL instance. It is never a data plane: it holds no
authoritative state, and its removal changes nothing about the fleet. It
is opt-in (`compose --profile pgadmin`, or `PGADMIN_DISABLE=1` to skip),
runs loopback-only on `127.0.0.1:${CONSOLE_AUTH_PORT:-5051}` through the
`sentin8-console-auth` front (pgAdmin itself listens on loopback), and
carries no hostname, no CA leaf, and no DNS name.

Three hops exist and their credentials are deliberately different:

| Hop | Identity | Material |
|---|---|---|
| Browser → `console-auth` | platform SSO (OpenID Connect authorization code) | DCR-registered public DPoP client, minted per tree |
| `console-auth` → pgAdmin | `webserver` auth source assertion | per-tree shared secret (`X-Pgadmin-Webserver-Secret`) + trusted bridge peer |
| pgAdmin → PostgreSQL | certificate identity (§3.2) | `m2m-postgres-ops` leaf, `sslmode=verify-full` |

##### Forward-auth front, no OIDC client in pgAdmin

pgAdmin holds no OIDC client. `sentin8-console-auth` performs the whole
FAPI 2.0 round trip (PAR + PKCE + DPoP) with the platform's own
relying-party client and asserts the operator's email to pgAdmin through
the `webserver` authentication source pgAdmin ships for this shape.
pgAdmin's image default (`AUTHENTICATION_SOURCES = ["internal"]`) is
replaced by `/etc/pgadmin/config_system.py`, the LAST config layer
(`evaluate_config`: `config_distro` → `config_local` → `config_system`).
That file is generated by `sentin8-console-auth/scripts/seed.sh` into
`{state_dir}/console-auth/` (mode 0600) and declares:

```
AUTHENTICATION_SOURCES = ["webserver"]
WEBSERVER_REMOTE_USER_FROM_HEADER = True
WEBSERVER_REMOTE_USER = "Remote-User"
WEBSERVER_SHARED_SECRET = <per-tree secret>
WEBSERVER_SHARED_SECRET_HEADER = "X-Pgadmin-Webserver-Secret"
WEBSERVER_TRUSTED_PROXIES = [127.0.0.1/32, ::1/128, 172.16.0.0/12, ::ffff:172.16.0.0/108]
WEBSERVER_AUTO_CREATE_USER = True
```

`SERVER_MODE` must be `True`: pgAdmin registers the auth modules only in
server mode, and in desktop mode the webserver source is not loaded at
all. The identity header is `Remote-User` (not `REMOTE_USER`): Werkzeug
normalizes header names to Title-Case-with-hyphens, so the literal CGI
spelling never matches. `WEBSERVER_TRUSTED_PROXIES` carries the
IPv4-mapped CIDR as well because Docker presents a bridge peer as
`::ffff:172.x.x.x`, which Python classifies as IPv6.

##### The webserver handshake

The assertion headers alone do not authenticate an ordinary request:
pgAdmin consults the `webserver` source only through
`POST /authenticate/login`. A request carrying the correct
`Remote-User` and secret to `GET /browser/` is anonymous and answers
`302 /login?next=/browser/`. The front therefore runs the handshake once
per console session at `/callback`:

```mermaid
sequenceDiagram
    autonumber
    participant Op as Operator browser
    participant CA as console-auth
    participant PG as pgAdmin
    participant Auth as Sentin8:Auth

    Op->>CA: GET /login
    CA->>Auth: PAR (client_id, redirect_uri, scope, PKCE, DPoP)
    Auth-->>CA: request_uri
    CA-->>Op: 302 /oauth/authorize?request_uri=...
    Op->>Auth: sign-in
    Auth-->>Op: 302 /callback?code&state
    Op->>CA: GET /callback?code&state
    CA->>Auth: POST /oauth/token (code + verifier + DPoP)
    Auth-->>CA: access_token (scope sys:admin)
    CA->>Auth: GET /oauth/userinfo
    Auth-->>CA: email + email_verified
    CA->>PG: POST /authenticate/login (email=<operator>) + assertion headers + browser User-Agent
    PG->>PG: webserver source: create/load user row (role 2)
    PG-->>CA: Set-Cookie: pga4_session=<id>
    CA->>CA: seal email + pga4_session id into s8_console_session (HMAC)
    CA-->>Op: 302 / + Set-Cookie: s8_console_session
```

The pgAdmin session id travels inside the front's own signed cookie -
never in the browser's cookie jar. On every proxied request the front:

1. verifies `s8_console_session` (HMAC + expiry) and refuses an anonymous
   request with `302 /login` before touching pgAdmin;
2. strips every inbound client cookie and injects
   `Cookie: pga4_session=<id>` plus the assertion headers
   (`Remote-User`, `X-Pgadmin-Webserver-Secret`);
3. strips `X-Forwarded-For`/`X-Real-IP` from the hop: pgAdmin's
   `ENHANCED_COOKIE_PROTECTION` (flask_paranoid) hashes
   `peer + X-Forwarded-For + User-Agent` into the session and invalidates
   any request that hashes differently; the handshake therefore carries
   the browser's `User-Agent` too, so both sides match;
4. strips every upstream `Set-Cookie`, so the browser never receives
   pgAdmin's `pga4_session`, and refreshes its own sealed cookie instead;
5. on an upstream `401`, `403`, or a redirect to `/login` (the pgAdmin
   session expired), re-runs the handshake once and replays the request
   with the refreshed session cookie.

The front's upstream is explicit: `CONSOLE_AUTH_UPSTREAM`, default
`http://pgadmin:80` (the compose service name). `PGADMIN_PORT` names only
the host-publish port of the pgAdmin container and is not reused as an
upstream address.

##### The bootstrap credential

pgAdmin's `/entrypoint.sh` exits 1 on first boot (no
`/var/lib/pgadmin/pgadmin4.db`) unless both `PGADMIN_DEFAULT_EMAIL` and
`PGADMIN_DEFAULT_PASSWORD_FILE` (or the plain password) are set. Those
variables exist only to satisfy that image check:

- `seed.sh` generates `{state_dir}/console-auth/bootstrap-password`
  (32 random bytes, mode 0600) when missing;
- `docker-compose.yml` sets
  `PGADMIN_DEFAULT_EMAIL=console-bootstrap@${SENTIN8_DOMAIN}` and
  `PGADMIN_DEFAULT_PASSWORD_FILE=/etc/pgadmin/bootstrap-password`;
- the resulting row uses `auth_source = internal`, which is absent from
  `AUTHENTICATION_SOURCES` (`["webserver"]`). A sign-in attempt with that
  credential is rejected and lands back on `/login`; it is not a console
  credential and cannot sign anyone in.

##### The fleet server preload (a per-operator row, not a shared one)

`infra/pgadmin/servers.json` pre-registers the fleet server (certificate
identity, `verify-full`). It is loaded twice, for two different users:

1. The image entrypoint imports it on first boot under the bootstrap user
   (`console-bootstrap@${SENTIN8_DOMAIN}`).
2. `make infra-pgadmin` imports it again for the configured operator after
   `add-external-user` creates that row, through pgAdmin's supported
   surface:

   ```
   setup.py load-servers /pgadmin4/servers.json \
       --user <operator> --auth-source webserver --replace
   ```

A **shared** server (`"Shared": true`) cannot carry this identity.
pgAdmin's `create_shared_server` strips the client-file connection
parameters (`sslcert`, `sslkey`, `sslrootcert`, `passfile` are in
`SENSITIVE_CONN_KEYS`) and leaves each non-owner's `username` to a
per-user `shared_username` that starts NULL, so the connect handler
answers `"Please enter the server details to connect"`. The preload is
therefore a plain per-user server row, with no sharing.

Two further pgAdmin server-mode rules shape the connection parameters:

- **Certificate paths are confined to a storage directory.**
  `get_complete_file_path` joins every `sslcert`/`sslkey`/`sslrootcert`/
  `passfile` value under `storage/<user>/` and refuses anything that
  resolves outside it; a plain `/certs/...` value becomes
  `storage/<user>/certs/...` and connection fails with `root certificate
  file ... does not exist`. The platform directories are declared as
  pgAdmin shared storage instead - `PGADMIN_CONFIG_SHARED_STORAGE` in the
  compose env:

  ```python
  SHARED_STORAGE = [
      {"name": "sentin8-tls", "path": "/certs", "restricted_access": True},
      {"name": "sentin8-ca", "path": "/ca", "restricted_access": True},
      {"name": "sentin8-console", "path": "/etc/pgadmin", "restricted_access": True},
  ]
  ```

  and the parameters name them as `<name>:/file`
  (`sentin8-tls:/postgres-ops.crt`, `sentin8-ca:/root-ca.crt`).
  `restricted_access: True` keeps the directories read-only for the
  operator.
- **pgAdmin demands a password source before it attempts a connection.**
  The connect handler prompts (HTTP 428) unless `save_password`, a
  `passfile`, a `passexec` command, or a `service` is set. A certificate
  identity has no password, so `servers.json` carries a `passfile` that
  points at an empty file in the console state directory
  (`sentin8-console:/pgadmin.passfile`, rendered by `seed.sh`, mode 0600).
  libpq accepts an empty passfile when the server asks for no password.
- **`ConnectionParameters` must not carry `dbname`.** pgAdmin seeds the
  connection string with the database the operator selected and then
  copies every `ConnectionParameters` key over it, so a `dbname` there
  pins every database to that one. `host`, `port` and `user` are already
  the server's first-class fields; the parameter map holds only the
  client-file and TLS keys.

`make infra-reset-pgadmin` wipes the pgadmin volume and the next
`make infra-pgadmin` re-reads `servers.json` (the entrypoint preload and
the operator preload).

##### The domain is derived, never stored

`SENTIN8_DOMAIN` is the single source of truth and it lives in the
tree-root `.env`. Its readers must never diverge:

1. `sentin8-console-auth/scripts/seed.sh` - performs DCR against
   `https://auth.ops.sys.${SENTIN8_DOMAIN}/oauth/register`, writes
   `{state_dir}/console-auth/client.json` keyed to that domain and
   redirect URI, and renders `config_system.py` beside it.
2. `docker-compose.yml` - receives `SENTIN8_DOMAIN` through
   `--env-file ../.env` and uses it for the console-auth auth-host route
   (below) and the bootstrap email.
3. PostgreSQL itself - untouched; the console's DB name and role are
   constants from §3.2.

The generated registration is invalidated in two independent ways, so a
domain switch can never silently leave a dead client behind:

- **Declarative guard** - `client.json` records `domain` and
  `redirect_uri`; a mismatch re-registers.
- **Live issuer probe** - before reuse the script fetches the stored
  `auth_base`'s `/.well-known/openid-configuration`; any non-200
  re-registers.

##### Why the auth host needs an explicit route

The dev wildcard zone maps `*.local.sentin8.dev` to `127.0.0.1`.
That is correct for the HOST, and wrong for a container, where
`127.0.0.1` is the container's own loopback:

```
host:      auth.ops.sys.local.sentin8.dev -> 127.0.0.1      (ingress :443)
container: auth.ops.sys.local.sentin8.dev -> 127.0.0.1      (itself - refused)
```

The SSO round trip straddles both worlds, so each half resolves
differently:

```mermaid
graph TD
    subgraph host["HOST (operator's browser + ingress)"]
        B["Browser<br/>127.0.0.1:5051"]
        P["sentin8-proxy :443<br/>SNI router"]
        A["sentin8-auth<br/>auth.ops.sys.DOMAIN"]
        P -->|"SNI + L7 mapping"| A
    end
    subgraph front["CONTAINER sentin8-console-auth (bridge netns)"]
        CA["console-auth<br/>PAR + token + userinfo"]
    end
    subgraph console["CONTAINER sentin8-pgadmin (bridge netns)"]
        PG["pgAdmin 4<br/>webserver auth source"]
    end
    D[("PostgreSQL")]
    B -->|"GET /login"| CA
    B -->|"302 to authorize URL (host DNS)"| P
    CA -->|"token / userinfo<br/>extra_hosts: DOMAIN -> host gateway"| P
    CA -->|"POST /authenticate/login<br/>Remote-User + secret"| PG
    PG -->|"hostssl cert identity<br/>postgres:5432"| D
```

The `console-auth` service carries the explicit `extra_hosts` entry
pointing the auth host at the docker host gateway, rendered from the same
`SENTIN8_DOMAIN` in required form (`${SENTIN8_DOMAIN:?...}`) so a missing
`.env` fails the compose run loudly instead of producing a hostless entry
that 421s at sign-in. pgAdmin itself makes no outbound auth calls and
needs no auth route, no CA bundle override, and no OIDC config.

##### Failure modes

| Symptom | Cause | Recovery |
|---|---|---|
| `You need to define the PGADMIN_DEFAULT_EMAIL and PGADMIN_DEFAULT_PASSWORD...`, restart loop | first-boot bootstrap credential or bootstrap password file missing | `make infra-pgadmin` (seed writes the password; compose passes the file) |
| `PermissionError: /var/lib/pgadmin/pgadmin4.db`, restart loop | volume owned by a foreign uid (the image runs as uid 5050) | `make infra-pgadmin` re-chowns to the image's uid |
| `502 console unavailable` at the front | front cannot reach `CONSOLE_AUTH_UPSTREAM` | both services must share the compose network; the default is `http://pgadmin:80` |
| Every request bounces to `/login` | pgAdmin session expired or handshake rejected | front re-runs the handshake; persistent failure means trusted-proxy CIDR or shared secret mismatch (`make infra-pgadmin` reseeds both) |
| 421 Misdirected Request on discovery | stale generated domain | `make infra-pgadmin` (live probe re-registers) |
| `Connection refused` / TLS failure on the token exchange | container cannot reach the ingress, or CA anchor missing | console-auth `extra_hosts` route; `CONSOLE_AUTH_CA_PEM` |
| Empty server list after sign-in | the operator has no preloaded server row | `make infra-pgadmin` (runs the per-operator `load-servers` preload) |
| `Please enter the server details to connect` | the entry is shared, so pgAdmin stripped its certificate parameters and username | do not share the server: the operator gets their own preloaded row |
| `root certificate file ... does not exist` on connect | the certificate path is not in a declared pgAdmin shared storage | compose `PGADMIN_CONFIG_SHARED_STORAGE` + `<name>:/file` parameter syntax |
| A prompt for connection details after sign-in | pgAdmin requires a password source before connecting; a certificate has none | the `passfile` parameter in `servers.json` (`seed.sh` writes the empty file) |
| Every database shows the same tables (`sentin8`) | `ConnectionParameters` carried `dbname`, which pgAdmin copies over the selected database in the connection string | keep `dbname` out of `ConnectionParameters` (it is `MaintenanceDB` on the server) |
| Signed in but cannot manage the server | operator row is pgAdmin `User` (role 2), promotion ran before pgAdmin finished starting | `make infra-pgadmin` waits for pgAdmin health, then promotes |

##### Invariants

1. No static console credential can sign in. The bootstrap credential
   satisfies only the image's first-boot check and its auth source
   (`internal`) is not in `AUTHENTICATION_SOURCES`.
2. The console domain always equals `SENTIN8_DOMAIN` from the tree-root
   `.env`; no script, compose file, or generated file may name a domain
   literal.
3. Generated state lives only under `{state_dir}/console-auth/`
   (gitignored runtime state, mode 0600), never in a tracked file.
4. The console is reachable only on host loopback; it is never routed
   through the ingress.
5. The console never relaxes a security posture. pgAdmin's bundled
   oauth2 source cannot satisfy `fapi_2` (its authlib has no PAR client),
   so the FAPI round trip is done by the front and the console receives
   the identity through the `webserver` source.
6. The pgAdmin session id (`pga4_session`) lives only inside the front's
   signed cookie; the browser never holds it.
7. The console's database identity is a client certificate only. The
   preloaded server is never shared (pgAdmin strips certificate parameters
   for non-owners), and its parameters name the platform certificate
   directories through pgAdmin's declared shared storage.
8. Selecting a database always connects to THAT database: `dbname` never
   appears in `ConnectionParameters`.

### 3.3 The core appliance profile (COREAP - dev/test split-plane)

The dev split-plane: the platform core runs in ONE
docker container on the dev host, verticals run as host processes.
Composed as a second compose project (`docker-compose.core.yml`, project
`sentin8core`) NEXT TO the base infra, sharing the same TLS material tree
and secrets contract. The base `docker-compose.yml` remains the single-
machine localhost profile - the appliance is opt-in and never starts
implicitly.

- **Services in one container, one netns**: postgres + valkey + a `core`
  machine container (captain + the platform binaries, bind-mounted
  from the group's `sentin8-*/target/release` trees - no image build).
  The runtime is RELEASE-ONLY (no dev-profile appliance: the appliance
  is the platform-under-test, its runtime profile never mixes with the
  host dev loop's debug builds). The binaries surface as the
  installed-package shape: the entrypoint (root) links each mounted
  release binary into `/usr/bin/sentin8-{service}` before dropping to
  uid 1000, and the appliance captain execs `/usr/bin/sentin8-captain`;
  binary paths are enrollment-recorded (the appliance's enroll
  resolves each service against its mounted repo dir and the captain
  reads `captain:binary:{service_type}`; web apps ride the same-recorded
  `sentin8-web` with `--web-root`). The machine identity is
  `SENTIN8_CAPTAIN_LOCAL_IP=127.0.0.1`: inside the container loopback is
  its own netns, and the four published entry ports make the plane
  reachable from the host - `443` (proxy ingress), `5432` (postgres),
  `6379` (valkey), `18000` (captain API). The service port range is
  NEVER published: that is what keeps host ports free so a handed-off
  core service can bind them on the host.
- **Published-port loopback binding**: every `ports:` entry is pinned to
  `127.0.0.1` - the appliance is a dev loopback plane, never a LAN
  exposure; the TLS posture is unchanged (cert SANs already cover
  `localhost/127.0.0.1/::1`).
- **Two captains, one registry** (captain DESIGN §11.11): the host
  captain (host LAN IP) supervises verticals + handed-off core services;
  the appliance captain (`127.0.0.1`) supervises the core fleet. Distinct
  machine identities in the shared Valkey keep the fleet invariants
  (leader lock, singletons, TTLs) honest. The in-container proxy
  round-robins registry rows, so a service stopped in the appliance and
  placed on the host (or back) is picked up by the next request - the
  hand-off dev loop for debugging a core service on the host.
- **Env contract (compose `environment:` - visible to EVERY in-container
  process)**: the whole appliance contract rides the compose
  `environment:` block, so `docker exec` sessions (the in-container
  CLI) render the same plane the services see - the infra probes in
  `captain services` need the cert identities + DSNs exactly like a
  service does. The block carries: `SENTIN8_SECRETS_DIR`
  (`/mnt/host-secrets`), `SENTIN8_M2M_CREDENTIALS_DIR`, the cert-path
  vars (`SENTIN8_TLS_CA_PEM`/`SENTIN8_TLS_CLIENT_CA_PEM` - the mounted
  public chain), `SENTIN8_VALKEY_HOST`/`SENTIN8_PG_HOST`,
  `VALKEY_URL`/`DATABASE_URL` (the compose service names
  `sentin8core-valkey`/`sentin8core-postgres`), and the per-service DSNs
  (`SENTIN8_{SVC}_DATABASE_URL`, `..._POLICY_DATABASE_URL`) the SDK's
  hardcoded `sentin8_app@localhost` fallbacks would otherwise resolve to
  the HOST view. The entrypoint sources the operator `.env` (bind-mounted
  read-only) for the OPERATOR-owned values (acme data dir, feature
  flags, knobs) and fills only what the operator env left unset
  (fill-when-unset: an operator-set value wins, compose values win only
  as defaults). Appliance-owned runtime paths the operator env cannot
  name (`SENTIN8_RUN_DIR`/`SENTIN8_LOG_DIR` on the per-appliance /run + /var/log
  volume, `SENTIN8_CAPTAIN_SOCK` on the host-bind-mounted socket dir,
  `SENTIN8_APP_DIR_HOST_PREFIX`/`..._LOCAL_PREFIX` for the split-plane
  remap, `SENTIN8_AUTH_UI_DIR`) stay entrypoint exports.
- **Bridge netns + service-name dialing (the verified model)**: postgres
  and valkey run as sibling containers on the appliance's bridge
  network, each publishing its port on host loopback; the machine
  container dials them BY COMPOSE SERVICE NAME. The TLS server leaves
  carry those names as SANs - `make infra-tls` gains
  `INFRA_SANS=sentin8core-postgres,sentin8core-valkey` and the mint is
  SAN-coverage-aware (a leaf missing a requested name re-mints; acme
  `--ensure-infra-tls --infra-sans=...`). A shared-netns variant
  (`network_mode: service:core`) was tried and REJECTED in live E2E:
  every machine-container restart strands the infra listeners in the
  old netns (join happens at infra start), and a restartable supervisor
  container makes that fatal.
- **Host-side control (the bind-mounted socket)**: the appliance's
  captain UDS socket lives on a host-bind-mounted dir
  (`${XDG_RUNTIME_DIR}/sentin8/core-sock/captain.sock` - the docker.sock pattern), so the HOST
  CLI drives the appliance captain with kernel-proven peer credentials
  - no device-flow bearer for lifecycle ops. The CLI's per-key routing
  (CLI DESIGN §4.3) prefers this socket for appliance keys
  (`SENTIN8_CORE_APPLIANCE_IP` + `SENTIN8_CORE_CAPTAIN_SOCK`), falling
  back to the bearer-gated published API (`:18000`).
- **Boot convergence (the verified contract)**: the container boot is a
  connection storm (every service × main+policy pools, TLS+cert-auth
  handshakes through the bridge). `SENTIN8_PG_ACQUIRE_TIMEOUT_S=30`
  (the SDK's pool acquire knob) + the respawner's 3s spawn stagger ride
  the storm out inside one spawn wave; captain's last-resort respawner
  (30s heartbeat in the appliance) converges the fleet to fully Active
  on its own - `core-up` waits for container health and prints status;
  no manual action needed. `make core-up` builds RELEASE
  (`RELEASE=--release`) - the appliance runtime profile is release and
  its mount points carry only `$repo/target/release` binaries.
- **Guards**: the platform group's `make start` refuses while the
  appliance container is up (the double-boot guard - two auth instances
  round-robining is a valid scale-out but never a dev intent);
  `core-down` stops the container fleet gracefully first
  (`SENTIN8_SENTIN8_CAPTAIN_URL` pointed at the appliance, captain stop),
  then `compose down -v` (the volume is disposable dev state; the
  bootstrap converge rides `make enroll` on the next `core-up`, the
  bootstrap-if-needed gate owns it).

### 3.4 Operator environment profiles

The tree-root `.env` is the single configuration input: every group and
service Makefile sources it, `docker compose` receives it through
`--env-file`, the Rust shell/CLI load it with `dotenvy::dotenv()`, and
the e2e engine resolves the tree root by requiring a `.env` beside
`sentin8/`. Switching operating postures therefore switches ONE file and
touches no consumer.

Profiles are complete env files at the tree root named `.env.<profile>`
(`.env.local`, `.env.oidf.staging`, `.env.oidf.prod`). `.env` itself is
a symlink to the active profile, so every consumer keeps reading the
same path; the symlink target is the active profile name.

| Profile | Domain | ACME issuer | Purpose |
|---|---|---|---|
| `.env.local` | `local.sentin8.dev` | platform CA (`FORCE_INTERNAL=true`) | everyday dev loop |
| `.env.oidf.staging` | `oidf.sentin8.dev` | Let's Encrypt staging | conformance rig iteration |
| `.env.oidf.prod` | `oidf.sentin8.dev` | Let's Encrypt production (`acme-v02`) | certification campaign |

Switching is owned by the tree-root Makefile:

```bash
make env-list             # list the profiles and the active one
make env-show             # resolved symlink target + domain + issuer
make env-use ENV=oidf.prod
```

`env-use` refuses while a fleet is running (captain PID alive in
`{run_dir}/captain.pid`, or the core appliance container up): a running fleet
keeps the env it booted with, and a domain change is a fleet reset, not
an override. A domain switch stays the operator flow:
`make stop`, `dev-destroy.sh`, `make enroll`, `make start`.

Profile files carry secrets (`SENTIN8_AUTH_MASTER_KEY` and friends) and
stay operator-local: `.gitignore` excludes `/.env.*` except
`/.env.example`.

### 3.5 Runtime, log, and state paths

`.run/` was a catch-all runtime directory, gitignored but non-standard. It
becomes a conventional local-development layout, mirroring the Debian
package's FHS contract. Every platform service and every vertical follows
the same tree, resolved through the `sentin8-config` helpers (never a
literal in a service):

| Artifact | Local development | Debian production (`systemd`) |
|---|---|---|
| Logs | `{tree}/logs/<service>.log` (gitignored) | `/var/log/sentin8/` (`journald` or logrotate file) |
| PID + control socket | `${XDG_RUNTIME_DIR:-{tree}/tmp}/sentin8/` | `/run/sentin8/` (`RuntimeDirectory`; the unit is `Type=simple`) |
| Config / env | `{tree}/.env` | `/etc/sentin8/sentin8.env` |
| Persistent state | `~/.sentin8/` (`secrets/`, `storage/`, `acme/`, caches, console material) | `/var/lib/sentin8/` (`StateDirectory`) |

`<app>` is the platform, not a service: one captain supervises the whole
tree (platform plus every vertical), so there is one PID and one socket,
`~/.sentin8`-rooted runtime state, and per-service log files keyed by the
service type (`bank8:branch.log`).

| Env var | Dev default (resolved when unset) | Prod default |
|---|---|---|
| `SENTIN8_RUN_DIR` | `${XDG_RUNTIME_DIR}/sentin8` else `{tree}/tmp/sentin8` | `/run/sentin8` |
| `SENTIN8_LOG_DIR` | `{tree}/logs` | `/var/log/sentin8` |
| `SENTIN8_STATE_DIR` | `$HOME/.sentin8` | `/var/lib/sentin8` |
| `SENTIN8_SECRETS_DIR` | `{state_dir}/secrets` | `/var/lib/sentin8/secrets` |
| `SENTIN8_M2M_CREDENTIALS_DIR` | `{secrets}/m2m-credentials` | `/var/lib/sentin8/secrets/m2m-credentials` |
| `SENTIN8_STORAGE_LOCAL_ROOT` | `{state_dir}/storage` (`storage_dir()`) | `/var/lib/sentin8/storage` |

`SENTIN8_ACME_DATA_DIR` stays an operator-pinned value (`~/.sentin8/acme` in
the profiles, `/var/lib/sentin8/acme` in the package) and the persisted
Valkey-outage caches live in `{state_dir}/cache` (`cache_dir()`), since they
are durable across a restart. The helpers stay env-overridable, so a profile
(`.env.<profile>`) can pin an explicit path where a deployment differs. The
existing state under `.run/secrets/`, `.run/storage`, and the profile's path
lines move to `~/.sentin8/` once; `logs/` and `tmp/` are disposable and
gitignored.

Makefiles that pinned `$(TREE_ROOT)/.run` stop overriding the directories
with a tree literal. The pin resolves the same dev layout the helpers derive:
`SENTIN8_RUN_DIR="$(if $(XDG_RUNTIME_DIR),$(XDG_RUNTIME_DIR)/sentin8,$(TREE_ROOT)/tmp/sentin8)"`,
`SENTIN8_LOG_DIR="$(TREE_ROOT)/logs"`,
`SENTIN8_CAPTAIN_SOCK="$(SENTIN8_RUN_DIR)/captain.sock"`, secrets and long-lived
state under `$(HOME)/.sentin8`. A service Makefile, a group Makefile, and a
direct `cargo run` therefore resolve the same `run_dir`/`log_dir`/
`captain_sock`/`state_dir`; every service and every vertical follows the same
layout through the SDK helpers.

## 4. Data Model

The platform owns database `sentin8`, schema-per-service (`auth`, `bus`,
`sys`, …), RLS on every tenant table, plus the enroll-provisioned per-
vertical databases (each vertical's own DB). The CLI repo owns
`migrations/platform.sql` (roles, schemas, grants); each service repo owns
its `sql/init.sql` (schema + outbox + audit journal). Per-repo `.sqlx`
offline caches are committed - consumer builds need no live PG.

## 5. Cross-Cutting Concerns

- **Auth**: every service verifies Sentin8:Auth tokens; platform workloads
  authenticate by certificate (auth DESIGN §4.3f - the TLS handshake presents
  the Acme-issued pair; the registry map authorizes) via the `sentin8-m2m`
  crate in the SDK.
- **Shield**: authorization step-5 engine `sentin8-shield` (renamed from
  `sentin8-policy`, RS §2.4) - policy-as-data terms unchanged.
- **Eventing**: producers write local `{service}.outbox`; post-commit
  relays push to Bus `POST /v1/produce`. D1 removed the last direct
  `bus.inbox` writer (acme); D4 made 429/408 retryable.
- **Enrollment**: composable - every repo ships
  `service-registration.json`; `sentin8-cli vertical enroll <path>…`
  merges fragments per vertical (RS §6).

## 6. Failure Modes & Recovery

A Bus outage parks outbox rows locally (retry + backoff, capped at
`RELAY_MAX_ATTEMPTS`, manual replay after). A Sys outage parks audit
journal rows. Acme unavailability delays only first-TLS-handshakes
(negative-cache backoff). Captain's tier gate degrades to proceed-with-
warning on timeout - never a boot hang (D6).

## 7. Invariants

- Starters link no service binary - they exec/spawn them .
- A service repo's `Cargo.toml` carries zero path deps .
- The SDK plane contains no service binary and no registration file
  .
- The group folder is a plain directory - never a git repo or workspace.
- **One domain per fleet.** The proxy serves exactly the
  configured `SENTIN8_DOMAIN` root: the tenant-shape path rejects a
  hostname outside it (or the built-in local forms) before any suffix
  split, matching acme (which signs only the configured root) and
  `sentin8-tls` (whose resolver is suffix-exact).
- **A certificate is issued only for a name the fleet owns.**
  The on-demand SNI resolver never fetches for an undeclared hostname, and
  acme's local order path refuses a name outside the configured root that
  the owner API does not resolve and that is not a built-in local form
  (acme DESIGN §4.1). The proxy refuses an unmapped SNI before
  terminating TLS, so no edge handshake reaches the resolver either.
- **A cached leaf serves only the exposure class it was minted for.**
  A platform-CA leaf answers a hostname only while its declared exposure is
  `internal`; an unmanaged browser does not trust the platform root. The
  exposure rides the `Mapping` the resolver already
  fetches from Sys (`GET /v1/resolve/hostname`), which reads the same
  `tls:exposure` map acme does. **No leaf is deleted on an exposure flip**:
  the ineligible class stays on disk for a flip back, and the on-demand
  path mints the other class into its own directory (acme DESIGN §4.1b,
  sdk tls README §6.5).
- **Every internal identity is post-quantum; the edge is a compatibility
  boundary.** The certificate family is a property of the PLANE, never of
  the transport mode (acme DESIGN §4.1d): a service hostname, workload mTLS
  pair, infra pair, or ACME's own `-tls` pair is always minted from the PQ
  chain (SLH-DSA root / ML-DSA-65 intermediate + leaves); a browser-reached
  name is ECDSA because Chromium on this build cannot verify an ML-DSA
  chain (measured live). `SENTIN8_TLS_PQ_MODE` selects only key-exchange
  groups and TLS versions (TLS 1.3 only; `classical` is retired), and the
  JWT signing family is its own selection
  (auth DESIGN §9a.9a) - one knob never selects a strength posture for
  three independent surfaces. Both CA hierarchies are always ensured and
  both roots are published in the platform CA bundle.
- **Registration is restart-free.** A vertical enrolled while the fleet
  runs must be resolvable, routable and mintable with no service
  restarted: `vertical enroll` merges the catalog into the live captain
  and the platform's per-service caches re-derive from it
  (`SENTIN8_TLS_PLATFORM_LABELS` is live catalog state, stamped on every
  spawn - captain DESIGN §2.0), while any label a cache does not carry
  falls through to the owner API (`GET /v1/resolve/hostname`) instead of
  being fabricated (sdk DESIGN "tls → platform-plane resolver"). A cache
  that misses is a cost; a cache that answers for what it does not know
  is a defect (sentin8 backlog TLSLABEL-1).

## 8. Testing Strategy

SDK + starters: unit suites in-repo (`make test`). Services: each repo's
own unit/integration suites (auth 193, captain 14 tests green at split).
Cross-service flows: `sentin8-e2e` (Playwright, UI-only per AGENTS.md).

## 9. Open Questions

- (D7 owner-API conversions) - see the split design.

## 10. The AI-First Programme - cross-service design

The agent plane (`sentin8:ai`) shipped its first complete slice: a bounded
multi-turn loop with native tool calling, human approval, per-iteration
budgets, holder-scoped conversations, and provider credentials resolved
through Sentin8:Secrets. This section is the **programme** view: the
capabilities an enterprise AI platform is expected to offer, which of them
the platform owns, how each lands on the existing planes, and in what order.
Per-service detail lives in each service's `DESIGN.md`; this section states
the cross-service contract and the sequencing, and is the entry point for
the work.

### 10.1 Design rules this programme must not break

Every item below is constrained by the platform's existing laws. They are
restated here because an AI feature is the easiest place to violate them
quietly:

1. **No per-request cross-service calls in a handler.** New edges are one-way
   and seed on cold start or cache miss - never inside a request handler
   (AGENTS.md rule 3). An agent loop that calls another service to answer is a
   design defect, not a feature.
2. **Owner-first data access.** A service reads its own schema. Cross-schema
   reads are declared `cross_schema_grants`, never blanket grants
   (principles §6.6a).
3. **The event is the default trigger.** A reaction to a domain change is a
   Bus event consumed by its owner. An internal HTTP endpoint is reserved for
   synchronous read-your-writes, blocking validation, and the proxy-back
   contracts (AGENTS.md "event-driven execution").
4. **Shield decides, the scope claim pre-filters.** No service may
   authorize itself outside the policy engine. A new gate is a policy set,
   evaluated live (principles §5.2).
5. **`env_id` is the sole tenant key; RLS is mandatory and forced.** New AI
   tables are holder-scoped or env-scoped and carry
   `FORCE ROW LEVEL SECURITY` (principles §4.3).
6. **Secrets are references.** Model credentials, MCP server credentials, and
   webhook signing secrets are `secrets://` references resolved per use
   (ai `DESIGN.md` §4.6).
7. **Target state only.** No phase flags, no `_V2` toggles, no transitional
   defaults (AGENTS.md "target state only").

### 10.2 The capability map

Each column names the owning service and the plane the capability rides on.
"No new service" is a deliberate outcome: the platform's four platonic planes
already carry this work.

```mermaid
graph TD
    subgraph AI["sentin8:ai - the agent plane"]
        LOOP["bounded agent loop<br/>(turns, tools, approvals)"]
        EVAL["evaluation plane"]
        MEM["memory plane"]
        RES["residency gate"]
        SCHEMA["structured output"]
        COST["cost attribution"]
    end
    subgraph EDGE["protocol edges"]
        MCP["MCP client (egress)"]
        MCPI["MCP server (ingress)"]
        A2A["A2A facade"]
    end
    subgraph PLATFORM["platform planes"]
        FUNC["sentin8:func<br/>tool execution"]
        FLOW["sentin8:flow<br/>composition"]
        BFF["sentin8:bff<br/>SSE delivery"]
        BUS["sentin8:bus<br/>change signals"]
        SHIELD["Shield<br/>authorization"]
        SEC["sentin8:secrets<br/>credentials"]
        STAT["sentin8:stat<br/>metrics"]
        INFER["sentin8:infer<br/>in-fleet model runtime"]
    end
    LOOP --> FUNC
    LOOP --> FLOW
    LOOP --> SCHEMA
    LOOP --> RES
    LOOP --> COST
    LOOP --> MCP
    LOOP -->|OpenAI-compatible provider route| INFER
    MCP --> FUNC
    MCPI --> FUNC
    A2A --> LOOP
    LOOP -.->|turn:delta| BFF
    LOOP -->|run:completed| BUS
    BUS -.->|consume| MEM
    BUS -.->|consume| COST
    RES --> SHIELD
    MCP --> SEC
    EVAL --> LOOP
    COST --> STAT
```

| # | Capability | Owner | Plane | New service |
|---|---|---|---|---|
| 1 | MCP egress (consume external tool servers) | `ai` | tool registry + `secrets` | no |
| 2 | MCP ingress (platform as an MCP server) | `func` | tool execution | no |
| 3 | Token-level agent streaming | `ai` + `bff` | Bus SSE | no |
| 4 | Data residency per provider | `ai` | Shield policy | no |
| 5 | Multi-agent composition | `flow` | composition | no |
| 6 | Agent interop (A2A) | `ai` | protocol facade | no |
| 7 | Long-term memory | `ai` | Bus consumer + pgvector | no |
| 8 | Evaluation practice (judge + CI gate) | `ai` | inference | no |
| 9 | AI Act evidence pack | `ai` | audit journal | no |
| 10 | Injection defence (layered) | `ai` | tool boundary | no |
| 11 | Cost attribution and chargeback | `ai` + the billing vertical | Bus + billing API | no |
| 12 | OTLP observability | SDK middleware | traces | no |
| 13 | Sovereign inference (AI inference answered inside the deployment) | `infer` | own schema + Storage artifacts | yes - `sentin8:infer` |

### 10.3 Sequencing and the reason for the order

The order is a dependency order, not a value ranking. Each step's reason is
"what breaks if this comes first".

```mermaid
flowchart LR
    A["12. structured output<br/>12. streaming deltas"] --> B["1. MCP egress"]
    B --> C["8. evaluation"]
    C --> D["4. residency"]
    D --> E["7. memory"]
    E --> F["5/6. multi-agent + A2A"]
    F --> G["9/11/12. evidence, billing, OTel"]
    B --> H["2. MCP ingress"]
```

1. **Structured output + streaming deltas** first: both are small, both fix a
   place where the platform currently reports something it does not do, and
   neither depends on anything else.
2. **MCP egress** next: it changes the *tool surface*, which everything
   downstream assumes is stable.
3. **Evaluation** after the surface settles: judge metrics over a moving tool
   set are meaningless.
4. **Residency** before **memory**: retrieval must not be able to cross a
   border that the provider gate forbids.
5. **Memory** before **multi-agent**: a delegating agent needs the context it
   inherits to be correct.
6. **Multi-agent / A2A** last among the capabilities: it exposes everything
   above to external partners, so it must not ship over an unstable contract.
7. **Evidence, billing, OTel** are projections of data the earlier steps
   produce. They are cheap once the data exists and untestable before it.

**MCP ingress is sequenced early despite low value-ranking** because it is the
cheapest expression of the platform's differentiator: an external agent's tool
call arrives as a Shield-authorized, RLS-scoped, audit-journaled operation
(§10.4).

### 10.4 Why this is an AI platform and not a model wrapper

The differentiator is not the loop - every framework has one. It is that the
agent plane lives *inside* an authorization and tenancy substrate:

| Property | Consequence |
|---|---|
| Every tool call is a Shield decision against live roles | Revoking a role revokes the agent's ability mid-conversation, with no token reissue |
| Every tool call writes `ai.tool_calls` + `ai.audit_journal` | "What did the agent do, on whose authority" is a query, not an investigation |
| Conversations and memory are holder-scoped under forced RLS | One user's agent cannot read another's history, even with a valid token |
| Provider credentials are `secrets://` references | No key material in any table, log, or event |
| Approvals are a runtime gate, not a policy document | Human oversight is *enforced*, which is what makes the AI Act evidence real (§10.5) |

The programme's job is to make that differential **legible** - through MCP
ingress, an A2A facade, and an evidence pack - rather than latent.

### 10.5 What "AI-first enterprise" obliges, and what this platform already has

| Obligation | Where it lives today | Gap |
|---|---|---|
| Identifiable subject for every AI action | `ai.runs.agent_token_jti` = caller `jti`; audit `act` chain | - |
| Human oversight (enforced) | `ai.approvals` + `AwaitingApproval` stop reason | evidence export |
| Data minimisation | `strip_pii_deep` on tool results | outbound prompt redaction |
| Purpose limitation | `ai.agents` bound to one prompt + tool set + policy | model card per agent |
| Record-keeping | `ai.audit_journal` (never pruned) | Annex IV report |
| Accuracy and robustness | `ai.evaluations` (exact/substring only) | judge metrics + regression baseline |
| Transparency | prompt registry is versioned and immutable | agent card surfacing |

The pattern is consistent: **the substrate is built, the reporting is not.**
That is why §10.3's tail is cheap and why the head is where the risk sits.

### 10.6 Known cross-service defects this programme closes

Recorded here because they are the reason two items are P0 rather than
feature work:

- **`sentin8:ai:turn:delta` is emitted into the void.** The event reaches the
  Bus; the BFF's stream-family map (`subscribe/mod.rs`
  `event_type_to_stream_family`) has no `"ai"` arm, so `is_bus_sourced`
  returns false and the relay drops it. The BFF `DESIGN.md` §4 "Subscriptions"
  already documents the intended path. The code does not implement it.
- **The agent loop ignores `output_schema`.** `/v1/chat` validates the
  response against the prompt's schema; `conversation.rs` and `turn.rs`
  contain no reference to it. A tenant that configures a schema on an agent
  prompt receives unvalidated prose, silently.
- **Delta fan-out is tenant-wide, not run-scoped.** The Bus consumer's
  per-user filter keys on a `user_id` field; `turn:delta` carries `run_id` and
  `conversation_id` but no `user_id`, so a user-scoped event would reach every
  session in the env. The first delivery step must add run-scoped routing
  (see `sentin8:bff` `DESIGN.md` §4).

---

**Architecture & Design:** sentin8 and its underlying concepts were designed by [Hamid Jahanzad](https://www.linkedin.com/in/hamidjahanzad/).
