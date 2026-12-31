# sentin8/ - Platform Group

> Autonomous, Quantum-Safe, Ultra-Low-Latency Enterprise Core

> The Sentin8 platform: identity (Auth/Prox), bus, storage, cron, flow,
> func, dash, ai, infer, CLI, captain, Flutter SDK. All repositories are
> independent git repos; this folder is a plain group directory (RS §4.4).

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs/read-3aa757.svg)](https://sentin8.dev/docs/)
[![Website](https://img.shields.io/badge/website-sentin8.dev-1a73e8.svg)](https://sentin8.dev)

The Sentin8 platform: the shared library workspace (`sentin8-sdk`), the two
starters (`sentin8-cli`, `sentin8-captain`), the platform services, the
Flutter package and platform apps, e2e, and packaging. Every repository in
this folder is an **independent git repo**; this folder is a plain group
directory (RS §4.4).

> **This group owns the dev infrastructure**: `docker-compose.yml` here is
> the single compose file for the whole tree - all vertical groups consume
> this PostgreSQL 18 + Valkey over localhost (RS §2.2.1). Both data planes
> run **certificate identity** (group DESIGN.md §3.1, §3.2): TLS-only,
> client-cert authentication, no data-plane passwords - `make infra-tls`
> mints the server leaves + operator pairs and seeds `pg_hba.conf`/
> `pg_ident.conf` BEFORE `make infra-up`.

## Layout

| Repo | Role |
|---|---|
| `sentin8-sdk` | THE shared workspace: all platform crates + service SDK crates + facade crate `sentin8` (tag `sdk-v0.1.0`) |
| `sentin8-cli` | Starter: platform bootstrap (`db bootstrap` → platform.sql), composable enrollment, captain control |
| `sentin8-captain` | Starter: process supervisor, health-gated tier spawning (D6) |
| `sentin8-{svc}` | Platform services: auth, acme, proxy, bus, db, storage, post, push, sms, stat, secrets, keys, sign, func, cron, flow, ai, infer, command, sys, app, bff, web |
| `sentin8-flutter` | Shared Flutter package (native + web infra) |
| `sentin8-site-engine` | `@sentin8/site-engine` - the shared Docusaurus engine (theme, components, harvester, site scaffolder) behind sentin8.dev + every `{vertical}.dev` site (WEB) |
| `sentin8-site` | The public platform website at sentin8.dev (Docusaurus on the site engine; harvests the unit repos' docs trios) |
| `sentin8-auth-ui`, `sentin8-dash` | Platform Flutter apps |
| `sentin8-e2e` | Playwright cross-service suites |
| `sentin8-packaging` | deb split + vendored registry |

## Quickstart

```bash
make infra-up      # TLS-only PG 18 + Valkey (infra-tls mint → compose up)
make build         # sdk -> flutter bundles -> starters -> services (DAG order)
make start         # cold boot: provision-on-boot converges the platform
                   # registration (roles, identity rows, ACL/grant rows),
                   # then boots the platform core
```

`make enroll` stays as the manual convergence surface (composable, RS §6) -
`make start` runs the same pass automatically on every cold boot
(provision-on-boot, CLI DESIGN §4.2), so identity rows survive any reset
without remembering to enroll each repo.

### Operator environment profiles

Operating postures live as complete profile files at the tree root
(`.env.local`, `.env.oidf.staging`, `.env.oidf.prod`); `.env` is a symlink to
the active one, so every consumer (Makefiles, compose, `dotenvy`, the e2e
loader) keeps reading the single `.env` path. Design: `DESIGN.md` §3.4.

```bash
make -C .. env-list              # profiles + the active one
make -C .. env-show              # profile, domain, ACME issuer
make -C .. env-use ENV=oidf.prod # activate a profile (refuses while a fleet runs)
```

A domain change is a fleet reset, not an override: `make stop`,
`dev-destroy.sh`, `make enroll`, `make start`.

### Optional: the pgAdmin console

`make infra-up` also brings up a loopback-only pgAdmin 4 behind the
`sentin8-console-auth` forward-auth front at
`http://127.0.0.1:5051/` (skip it with `PGADMIN_DISABLE=1`). Sign-in is
platform SSO - there is no console password anyone can use. The front
performs the FAPI authorization-code round trip against this tree's auth
(PAR + PKCE + DPoP), opens the pgAdmin session through pgAdmin's `webserver`
auth source, and proxies the console behind a signed cookie. Every URL it
uses derives from `SENTIN8_DOMAIN` in the tree-root `.env`.

```bash
make infra-pgadmin              # (re)configure SSO + start the console
make infra-pgadmin-sso-reset    # re-register after a domain or port change
make infra-reset-pgadmin        # wipe console state (re-reads servers.json)
```

The generated state lives under `~/.sentin8/console-auth/` (the state home)
and is gitignored. It is revalidated on every run: a stored registration is
reused only when its recorded domain/redirect still match AND the recorded
issuer still answers discovery - otherwise it is re-registered. The same
directory carries `config_system.py` (pgAdmin's webserver-auth config) and
`bootstrap-password` (the image's first-boot check; its `internal` auth
source is disabled, so it cannot sign in). Design: `DESIGN.md` §3.2.5.

A single-repo team never needs this folder's Makefile - clone e.g.
`sentin8-auth` alone; `cargo build` fetches the SDK pin and builds. Vertical
groups are built from their own group folders; vertical services ride the
captain via `SENTIN8_CAPTAIN_CATALOG_PATHS` (root .env) - this group never
builds or references a vertical (AGENTS rule 1).

## The core appliance (dev split-plane)

Vertical development against a stable, dockerized core (group DESIGN §3.3,
captain DESIGN §11.11):

```bash
make core-up       # core fleet + PG + Valkey in ONE container,
                   # published on 127.0.0.1 only (443/5432/6379/18000)
                   # then: make enroll  (bootstraps + enrolls the virgin DB)
# verticals run on the HOST exactly as today (same DSNs, same DNS)
```

- Verticals keep their identical workflow: `*.local.sentin8.dev` still
  resolves to 127.0.0.1; PG/Valkey DSNs stay `localhost`.
- Hand a core service to the host for debugging (gdb, hot rebuilds):
  stop it on the appliance, start it on the host, traffic follows the
  registry (both directions verified live):
  ```bash
  export SENTIN8_CORE_APPLIANCE_IP=127.0.0.1   # enable per-key routing
  sentin8-cli captain stop-instance 127.0.0.1:8005   # auth leaves docker
  sentin8-cli captain start sentin8:auth             # spawns on the HOST
  sentin8-cli captain upgrade-instance 172.22.216.164:8003   # host rebuild loop
  # reverse: stop-instance <host-key> + start sentin8:auth -> back in docker
  ```
- The appliance captain's control socket is bind-mounted out
  (`${XDG_RUNTIME_DIR:-{tree}/tmp}/sentin8/core-sock/captain.sock`) - the host CLI drives it with
  kernel-proven peer credentials, no device-flow sign-in for lifecycle ops.
- `make start` refuses while the appliance is up (double-boot guard).
  First boot converges in waves - captain's last-resort respawner parks
  and retries storm-timed-out services until the fleet is fully Active.

> Group docs: `README.md` (this file) - overview; `DESIGN.md` - the group's
> detailed design; `BUSINESS.md` - business requirements. Service-level
> docs live in each service repo. Design of record for the split:
> `../design/sentin8-repository-split-design.md`.

Sentin8:Command is the tenant environment command center: [business requirements](sentin8-command/BUSINESS.md), [architecture overview](sentin8-command/README.md), and [detailed design](sentin8-command/DESIGN.md). Command owns shared tenant configuration conversations, plans, approvals, and recovery; AI is an optional inference dependency.

---

**Architecture & Design:** sentin8 and its underlying concepts were designed by [Hamid Jahanzad](https://www.linkedin.com/in/hamidjahanzad/).
