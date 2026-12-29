# AGENTS.md - Operating Rules for AI Agents

This file defines how AI agents (Copilot, subagents, etc.) must operate inside
this workspace. Add new rules below; keep existing rules intact.

<!-- AGENTS-DIGEST-START -->
## Platform Rules Digest

The binding rule set, restated compactly. This block is the embeddable
source of truth: every domain-unit group (`{group}/AGENTS.md` in each
vertical and extension repo) carries it verbatim - verified by
`scripts/check-agents-md.sh`. The sections below the digest expand these
rules; when the digest and a long section disagree, the long section wins
and the digest is repaired.

- **English only** in all communication and all written artifacts.
- **No em/en-dash** (U+2014/U+2013) in any repo artifact - use a spaced
  plain hyphen. Range and compound hyphens keep plain `-`.
- **No machine-absolute paths** (`/home/...`, `/Users/...`, drive letters)
  in any artifact - repo-relative or runtime-resolved references only;
  dependency pins by git tag, never local path deps or `[patch]` shims.
- **Scratch files only under `/tmp/`** (system temp, never tracked); never
  pipe raw output into the transcript - redirect to a `/tmp/` file, then
  read a small window.
- **Terminal discipline**: no `!` inside double quotes; check every
  command's result before continuing; chain defensively.
- **Design-first**: no implementation without a design-doc update + a
  `backlog.md` story + the service `README.md`/`DESIGN.md`/`BUSINESS.md`
  refresh, in the same change as the code. Comments reference `DESIGN.md`.
- **Documentation follows `documents.md`**: greenfield, reality over plans,
  no migrations/history/dates in docs, rustdoc standard for public items.
- **No service counts and no implementation-language names** in doc/site
  prose ("eleven services", "Rust service", "Built with Rust" badges are
  banned); literal make targets, file names, and code-fence hints are fine.
- **Target state only** - no phases, waves, transitional defaults, or
  partial ships.
- **SDK version discipline**: platform SDK is `1.0.x`; only the patch
  component changes without owner approval; pins propagate by git tag.
- **Event names**: `vertical:service:resource:operation`, colon-separated,
  no dots. Scope names follow the same shape.
- **Zero vertical references in the platform group**; verticals never touch
  the platform database; every cross-service edge rides one of the four
  planes (`acme`/`auth`/`sys`/`bus`), one-way, never on the request path.
- **Restarts/deploys only via the group Makefile wrappers** (Sentin8:Captain
  under the hood); no `pkill`/`kill`/direct CLI when a make target exists.
- **Compile only via make targets** (`make build` at group root, the
  service repo's `make build`); never run `cargo build/check/clippy`
  directly; a warning-emitting build is not acceptable.
- **No migration code** - greenfield; change the `CREATE TABLE` schema and
  structs, re-run init; `sqlx::query!` caches are committed per repo.
- **E2E is UI-only** through the browser + BFF proxy; no direct SQL, no
  direct backend calls, no auth bypass in tests.
- **Tenant isolation is mandatory**: RLS + `FORCE ROW LEVEL SECURITY` on
  every tenant table, `set_tenant_context` awaited on the same connection,
  explicit `env_id` filters, Shield (`sentin8-policy`) decides authorization
  from live-resolved roles, `scope` only pre-filters.
- **Persistence via Sentin8:DB / Sentin8:Storage only**; secrets as
  references; capped connection pools; each service its own schema, its own
  PostgreSQL role - cross-schema reads declared `cross_schema_grants`,
  never blanket.
- **Service data access order**: membus refresh → Bus event → owner HTTP
  API; never another service's tables; events self-contained in payload;
  triggers declared in `vertical-registry.json`, registered at enroll.
- **Domains derive from `SENTIN8_DOMAIN`** - nothing hardcoded; Sentin8:Proxy
  is the single ingress; post-quantum TLS exclusive via `sentin8-tls`.
- **Flutter**: one shared package (`sentin8/sentin8-flutter`); apps never
  call backends directly - always `Bff8ApiClient` through Sentin8:BFF.
- **Group repos**: services/apps are sibling child repos, facade SDKs are
  separate tag-pinned git repos; registration via `catalog.json` +
  `service-registration.json` + the binary's `--print-registration`, applied
  by `sentin8-cli vertical init` / `vertical enroll`.
<!-- AGENTS-DIGEST-END -->

---

## Verticals and Extensions Index

Every domain-unit group below is a family of sibling git repos, orchestrated
by its root `Makefile`, with its own `AGENTS.md` (the binding rule file for
work opened in that repo, carrying the digest above verbatim). `kind` follows
the domain-unit taxonomy (vertical / extension / design-stage); the deep
group docs are `{group}/README.md` + `DESIGN.md` + `BUSINESS.md`.

| Group | Kind | Org | VERSION | SDK facade (current tag) | Registry files | E2E suite | Agents file |
|---|---|---|---|---|---|---|---|
| `sentin8/` | platform | `Sentin8` | syncs `sdk-v1.0.6` | `sentin8/sentin8-sdk` (one workspace) | per-repo `build-info` + enroll | `sentin8/sentin8-e2e` | `sentin8/AGENTS.md` (synced copy of this file) |
| `bank8/` | vertical | `Bank8-dev` | `1.0.0` | `bank8-sdk` `bank8-v1.0.1` | `catalog.json` | `bank8-e2e` (web + Android/Patrol) | `bank8/AGENTS.md` |
| `bill8/` | vertical | `commerce8` | `1.0.0` | `bill8-sdk` `bill8-v1.0.1` | `catalog.json` | none yet | `bill8/AGENTS.md` |
| `chain8/` | vertical | `Chain8-dev` | `1.0.0` | `chain8-sdk` `chain8-v1.0.0` | `catalog.json` | `chain8-e2e` | `chain8/AGENTS.md` |
| `email8/` | vertical | `Email8-dev` | `1.0.0` | `email8-sdk` `email8-v1.0.3` | `catalog.json` | `email8-e2e` | `email8/AGENTS.md` |
| `exchange8/` | vertical | `Exchange8-dev` | `1.0.0` | `exchange8-sdk` `exchange8-v1.0.2` | `catalog.json` | none yet | `exchange8/AGENTS.md` |
| `health8/` | design-stage | - | - | - | none (docs only) | none | `health8/AGENTS.md` |
| `hotel8/` | vertical | `Hotel8` | `1.0.0` | `hotel8-sdk` `hotel8-v1.0.2` | `catalog.json` | none yet | `hotel8/AGENTS.md` |
| `openfin8/` | vertical | `OpenFin8` | none (by intent) | links `bank8-sdk` (no own facade yet) | `catalog.json`, `site-openfin8.json` | `openfin8-e2e` (Canada journey) | `openfin8/AGENTS.md` |
| `real8/` | vertical | `Real-8` | `1.0.0` | `real8-sdk` `real8-v1.0.0` | `catalog.json` | none yet | `real8/AGENTS.md` |
| `serv8/` | extension | `serv-8` | `1.0.0` | `serv8-sdk` `serv8-sdk-v1.3.0` | `vertical-registry.json` (`kind: extension`), `catalog.json`, `registry.md` | `serv8-e2e` (`guard` no-backdoor gate) | `serv8/AGENTS.md` |
| `trade8/` | vertical | `Trade8-dev` | `1.0.0` | `trade8-sdk` `trade8-v1.0.2` | `catalog.json` | none yet | `trade8/AGENTS.md` |
| `wallet8/` | vertical | `Wallet8-dev` | `1.0.0` | `wallet8-sdk` `wallet8-v1.0.3` (+ `wallet8-flutter`) | `catalog.json` | `wallet8-e2e` | `wallet8/AGENTS.md` |
| `dev8/` | extension | `Dev8-dev` | `1.0.0` | `dev8-sdk` `dev8-v1.0.1` | `vertical-registry.json` (`kind: extension`), `catalog.json`, `registry.md` | `dev8-e2e` (guard no-backdoor gate) | `dev8/AGENTS.md` |
| `simul8/` | extension | `Simul8-dev` | `1.0.0` | `simul8-sdk` (facade + shared simulator runtime) | `vertical-registry.json` (`kind: extension`), `catalog.json`, `registry.md` | `simul8-e2e` | `simul8/AGENTS.md` |

The aggregation root `Makefile` (this repo) builds and boots the tree in DAG
order: platform group first, then the group list it declares
(`VERTICALS`), each group `make build`-ing SDK → services. Groups not in
that list are driven by their own root `Makefile` (fleet start/stop/enroll
per group).

---

## Absolute platform rules (user-reinforced 2026-09-27)

1. **Zero vertical references in the core platform (sentin8 workspace).**
   No `BANK8_*`/`HOTEL8_*` env vars, DSNs, roles, catalog entries, script
   lists, or code in `sentin8/`. Vertical config lives in the vertical's own
   workspace (its `.env`/catalog, sourced by the operator/vertical scripts).
   Core scripts must stay vertical-agnostic (e.g. drop databases generically,
   never by hardcoded vertical name).

2. **Verticals NEVER access the sentin8 database - not even read-only.**
   Rejected design: `{vertical}_tls_ingress` minimal routing role +
   `BANK8_TLS_DATABASE_URL` - a vertical process holding ANY platform-DB
   connection (any role) is a violation. Consequence: `sentin8-tls` must be
   DATABASE-FREE: the embedded HostContextResolver resolves via
   the Sys owner API `GET /v1/resolve/hostname` (M2M scope
   `sentin8:sys:instances:read`, per-service `-tls` workload) + TTL cache -
   uniform for platform AND vertical services. No `{service}_service`-role
   routing-table grants for the library path.

Never reintroduce vertical-specific DSNs/env/roles in core; never give a
vertical process a platform-DB DSN.

3. **Runtime dependency discipline - the zero-dependency target.** Every
   cross-service edge is (a) one of the four platonic planes
   (`acme`=certs, `auth`=identity, `sys`=domain-truth, `bus`=durable
   change-signals), (b) strictly one-way (the producer/owner never calls
   back - a cycle is a defect, not an access path), and (c) NEVER on the
   per-request path: request handlers serve from local state
   (boot-loaded, TTL-cached, MemBus-refreshed). Owner APIs are seeded
   on cold start / cache miss only, behind Shield M2M gates, failing
   open with bounded backoff - never inside a handler. New edges must be
   justified in the service `DESIGN.md` (naming the plane and the
   guarantee: "what breaks without it, and what its fallback is") and
   appear in the dependency ledger before code. If a handler
   would need to call another service synchronously to answer, that is
   a design defect: move the data to the caller's plane (event refresh,
   owner-API seed) first.

## Language - English only

All communication with the user (explanations, summaries, questions) and all
written artifacts (code comments, commit messages, design docs, backlog
entries, log messages) MUST be in **English**. No other languages, even if the
user writes in another language.

## No em-dash in documentation or code comments

NEVER use the em-dash (U+2014) or en-dash (U+2013) range/pause glyph
inside any written artifact that lands in the repo: code comments (Rust `//`,
`///`, `//!`), design/business docs (`README.md`, `DESIGN.md`, `BUSINESS.md`),
changelogs, commit messages, and backlog entries. Use a plain hyphen with a
space on both sides (`text - text`) for the same pause/appositive meaning.
Existing em/en-dashes are scrubbed on sight: when touching a file, replace
them in the lines you are already editing; for a bulk pass, run a tree-wide
conversion (every long dash rewritten to ' - ' on the lines it appears on).
Ranges like `3-5` and compound names like `X25519MLKEM768` keep their plain
hyphen - this rule bans only the long-dash punctuation glyphs.

---

## No machine-absolute paths in artifacts

NEVER embed a machine-specific absolute path (anything matching `/home/…`,
`/Users/…`, a drive letter, or this tree's own root resolved on the writing
machine) in any written artifact that lands in a repo: code, docs, agent
files, scripts, configs, Makefiles, or backlog entries. Artifacts must be
portable to any clone location. Reference paths relative to the unit's own
root (`catalog.json`, `{group}-e2e/`, `../AGENTS.md`) or derive them at
runtime (`$(PWD)`, `$(CURDIR)`, git toplevel resolution). The one permitted
form: a documented runtime-resolved variable assigned from the environment,
never a literal. Dev-tree path overrides ([patch] entries to a local
workspace) are also banned - dependency pins go by git tag, never path.

---

## Temporary files - always under `/tmp/`

All temporary files, scratch output, command redirects, and debug artifacts
MUST be created under `/tmp/` (the system temporary directory). It is shared by
every repository on the machine and is never tracked by git, so scratch files
never dirty a working tree. Never create scratch files at the repo root, in a
service directory, or inside the source tree.

```bash
mkdir -p /tmp
<command> > /tmp/something.txt 2>&1
tail -n 200 /tmp/something.txt
```

- Use `/tmp/` only (never the repo root, a service directory, or
  `.run/logs/`). Pick a descriptive name (e.g. `/tmp/bff-build.log`), prefix
  it with the unit when several repos are in play (e.g. `/tmp/bank8-ledger-
  build.log`), reuse it across follow-ups, and `rm` large files when done.
- A repository's own `.tmp/` directory is tool-owned runtime state (e2e
  fixtures, conformance capture, CLI homes) - tooling may still write there,
  but never use it for agent scratch.
- Never `cat` a multi-MB file into the conversation - use a small `tail`/`head`
  window.
- Never pipe command output directly into the transcript - redirect to a
  `/tmp/` file first, then read a small window from it.

---

## Terminal discipline - bash history expansion + error catching

1. **Never put `!` inside double-quoted strings** in shell commands. Bash
   history expansion interprets `!` even in non-interactive usage here and
   fails the whole command with `bash: !: event not found`. Use single
   quotes for any string containing `!`, or drop the `!` (e.g. write the
   message without it). When a command must contain `!`, prefix the command
   with `set +H` to disable history expansion for the session.
2. **Check every command's result before continuing.** If a tool call
   returns an error (exit code, `bash: event not found`, usage error), do
   NOT proceed on assumptions or re-run blind variants - read the exact
   error, fix the quoting/syntax, and re-run. A failed command that goes
   unnoticed poisons every subsequent step that depends on it.
3. Chain defensively (`cmd || { echo failed; exit 1; }`) when a later step
   depends on the previous one actually having run.

---

## Design-first - no implementation without design + backlog

Never implement code changes (Rust, SQL, Dart, Makefile, config) without first
updating the relevant design doc(s) and the root `backlog.md`. The workflow is:

1. **Design doc** - add or update the section in the appropriate
   service/crate `DESIGN.md` (Detailed Design Document) that describes the
   feature, endpoint, table, pattern, or architectural change. Include the
   "why", the data model, the API surface, and the security implications.
2. **Backlog** - add a story to the root `backlog.md` (the platform's single
   backlog) with an ID, priority (`P0`-`P3`), estimate (`S`/`M`/`L`), and a
   one-line description referencing the design section. Per-unit `BACKLOG.md`
   files no longer exist.
3. **Code** - only after both design and backlog are written, implement the
   code changes described in the design and tracked in the backlog.

If a user asks to implement something that has no design or backlog entry,
**propose the design first** (as text in the conversation), get confirmation,
then update the design doc and the backlog, then implement. Do not skip steps 1
and 2 - they are not optional, even for "small" changes.

4. **Service documentation** - for every proposed change, update the affected
   service/crate `README.md` (overview), `DESIGN.md` (Detailed Design
   Document), and `BUSINESS.md` (Business Requirements Document) **according
   to `documents.md`** (spec mirrored in full below under
   "Documentation Specification - `documents.md`"): refresh every affected
   section (architecture, data model, API surface, cross-cutting concerns,
   invariants, business capabilities) and its Mermaid diagrams in the same
   change as the design/backlog update - the documents never trail the code.
5. **Code** - only after design, backlog, and the service documentation are
   written, implement the code changes described in the design and tracked in
   the backlog. Code comments reference the relevant `DESIGN.md` section, never
   backlog tickets. When a story is implemented, mark it done in
   `backlog.md` (move to a "Done" note or strike the row) in the same change.

---

## SDK version discipline - keep it aligned, patch-only

The `sentin8-sdk` version is `1.0.x` (major `1`, minor `0`, patch `x`). The
SDK's major and minor version ALWAYS stay aligned with the rest of the
platform's version carriers - and they are NOT yours to change:

1. **Only the PATCH component may change** (`1.0.x` -> `1.0.(x+1)`), and
   only when a change genuinely needs it.
2. **A major or minor bump (`1.0` -> `1.1`, or `1` -> `2`) requires the
   owner's explicit permission.** Never bump `major` or `minor` on your
   own. If a change seems to need one, surface the question and stop -
   release-lane decisions (`REL-*`) belong to the operator, not the coding
   agent. The one exception this rule codifies: the historical `0.x` ->
   `1.0.0` platform wave was owner-directed end to end.
3. Bumps propagate in lockstep: an owner-approved major/minor change rides
   the whole platform's version carriers in the same change (manifests,
   pins, tags, lockfile re-resolutions - its cascade shape). Patch
   moves stay surgical: change the one version field that needs it, leave
   the carriers alone.

---

## Target state only - no phases, waves, or staged rollouts

NEVER implement a feature in "Phase 1 / Phase 2" stages, waves, or
incremental rollouts. Every feature is implemented **once, at its final
target state**, and any temporary fallback (dev path, compatibility shim,
transition mode) is a defect to be removed, not a milestone to ship.

Rules:
1. **Design the target state.** The design doc describes how the system
   works when complete - never an intermediate state.
2. **Implement it complete or not at all.** If a component a feature needs
   is missing (e.g. an issuance endpoint, a config flag), build it in the
   same change. Do not ship a partial version "for now" with a plan to
   upgrade it later.
3. **No transitional defaults.** Code paths, config, and env vars describe
   the finished system only. There is no "pre-phase" behavior, no
   `*_PHASE_2` toggles, no dual-mode defaults.
4. **Rationale:** a staged "temporary" path ships with users on it, its
   failure modes become load-bearing, and removing it later costs more
   than building the real thing once (2026-09-22: the M2M private_key_jwt
   "Phase 1" became the de-facto platform identity, spawning the plaintext
   file-cache + DCR-storm class of incidents).

---

## Event naming convention

All Sentin8:Bus event names MUST use the format `vertical:service:resource:operation`
with ALL segments separated by colons (`:`). No dots (`.`) in event names.

**Correct**: `sentin8:auth:user:created`, `example:ledger:account:updated`, `example:pms:reservation:created`

**Wrong**: `sentin8:auth.user.created`, `example:ledger.account.updated`

The first segment is the vertical/domain (`sentin8` or a vertical's own), the second
is the service (`auth`, `ledger`, `pms`), followed by resource and operation segments.
This matches the OAuth scope naming convention (`{vertical}:{service}:{resource}:{action}`).

---

## No vertical references in sentin8 services

Sentin8 platform services (`sentin8/`) must NEVER reference vertical-specific
tables, services, or logic (e.g. `{vertical}_provider_profiles`,
`{vertical}_ledger_accounts`, `{vertical}_*`). The platform emits
`sentin8:sys:service:updated` events via Sentin8:Bus - vertical services
consume these events and perform their own per-tenant initialization
(seeding internal accounts, registering provider profiles, etc.). This is the **event-driven env-init pattern** -
This is the zero-compile-time-vertical-knowledge rule.

---

## Service restarts and code-change reloads

Restart services **only** through Sentin8:Captain - via the group-root or
service-repo Makefile wrappers when one exists, otherwise the CLI verbs
(`sentin8-cli captain start|stop|restart|upgrade-instance|...`). Never
`pkill`, `kill <pid>`, or `Ctrl+C` a fleet process. Bypassing
Sentin8:Captain leaves stale `Active` entries in the Valkey registry and
breaks Sentin8:TLS round-robin.

```bash
# group root (each group Makefile exposes its own set):
make status                    # fleet status
make stop                      # stop the group's fleet
make start                     # start the group's fleet (idempotent when captain is up)
make start RELEASE=--release   # release profile

# a service repo (per-service wrappers, platform and groups):
make status                    # discover the KEY=<ip:port>
make upgrade                   # rolling, zero-downtime swap of THIS service (preferred)
make restart                   # hard restart of THIS service
make stop                      # graceful stop of THIS service
```

- `captain upgrade-instance` = start new → wait `Active` → drain old (10s) →
  stop old. For a single instance with no siblings, upgrade a sibling first
  or plan a low-traffic window.
- For Sentin8:Captain itself (its binary changed), use
  `sentin8-cli captain restart` - the one exception where the CLI is used directly.
- Fleet-profile wrappers: any profiled group target takes `-release`/`-debug`
  suffixes (`make start-release`, `make build-debug`).

Reference: each group/service `Makefile`, and `sentin8/sentin8-captain/DESIGN.md`
(drain/upgrade lifecycle).

---

## Code compilation

Build **only** via the Makefile targets - the group root's
`make build` (DAG order: SDK → services), a repo's own `make build`, or the
profile wrappers (`build-release` / plain `build` for dev). Never run
`cargo build`/`cargo check`/`cargo clippy` directly; group Makefiles stamp
builds (`SENTIN8_BUILD_PROFILE`, `SENTIN8_GIT_SHA`) and wire the offline
`sqlx` caches that direct cargo invocations would miss. A warning-emitting
build is not acceptable - always fix warnings (unused imports/vars → prefix
`_`, dead code, unused `ref`).

## Debug dev-mode - build debug, run/upgrade on one profile

For development iterations (debugging, `dbg!`/`println!` traces, fast
incremental builds), use the debug pipeline - never mix profiles in a running
fleet (design `sentin8/sentin8-captain/DESIGN.md`):

```bash
make build-debug                     # group build (dev profile)
make start-debug                     # start the group under a debug-profile enrollment
make build-debug && make upgrade     # per service repo: rolling upgrade of rebuilt instances
```

- Upgrades spawn from the enrollment-recorded binary paths, so the profile
  the fleet was last enrolled under decides which binaries a
  `captain start`/upgrade uses - a re-enroll after `make build-debug`
  refreshes them. A release-enrolled fleet keeps spawning release binaries
  until re-enrolled.
- To switch the fleet between debug and release: `make stop` first, then
  `make start` / `make start-debug`. No mixed-profile fleets.
- Debug builds compile code only; Flutter web assets are
  profile-independent and shared with the release build.

## No migration code - this is a new platform

This is a new platform with no production data. Never write database
migration code (no `ALTER TABLE ... RENAME COLUMN`, no `ALTER TABLE ...
ADD COLUMN IF NOT EXISTS` as a migration step, no backward-compat
fallbacks for old column names). Just change the `CREATE TABLE` schema
in the init/seed SQL and the structs to match. Old data is
disposable - re-run `make infra-up` / `vertical init` to recreate.

- `sqlx::query!` needs a live PostgreSQL connection - ensure `make infra-up`
  first; if the DB is saturated, `make stop` to free connections.
- The offline `.sqlx/` caches are committed per service repo (group builds
  run `SQLX_OFFLINE=true`; regenerate with a repo's `sqlx-prepare` target
  where present).
- Never delete or re-add per-service `build.rs` files - `sentin8-build-info`
  handles the build hash centrally.

Reference: each group `Makefile` (targets `build`, `build-sdk`,
`build-services`); per-service `Makefile` (`build`, `test`).

---

## E2E tests - UI only, no direct DB/backend access

E2E UI tests (the `*-e2e` Playwright suites - `{group}/{group}-e2e/` and
`sentin8/sentin8-e2e/`) MUST interact with the platform exactly
like a real human user - through the browser UI and the BFF proxy API. Never
use `psql`, direct SQL, direct database writes, or direct backend HTTP calls
(except the BFF proxy) to set up test state.

This means:
- **No `psql`** or direct database queries in test setup, fixtures, or helpers.
- **No direct SQL** to create orgs, environments, assign roles, enable
  services, or insert any data. All of these must go through the UI flows
  (sign-up, create org, create env, enable features) or the BFF proxy API
  (`/proxy/sys/v1/...`, `/proxy/auth/v1/...`).
- **No bypassing authorization** - the test user must acquire permissions
  through real flows (e.g. org creation grants org-admin), not via SQL
  `INSERT INTO sentin8_auth_user_roles`.
- **No `execSync('psql ...')`** in any file under `tests/ui/` or their
  fixtures.

If a test setup step is not possible through the UI/API today, that is a
product gap that must be fixed in the backend (add an API endpoint or UI
flow), not worked around with direct SQL.

---

## Must-Follow Design Patterns

These are the canonical, non-negotiable design patterns of the platform.
Every AI coder must follow them. The deep design docs are per-repo
`DESIGN.md` files: the platform contract in `sentin8/DESIGN.md`, each
platform service in `sentin8/sentin8-{service}/DESIGN.md`, each domain unit
in `{group}/DESIGN.md` plus `{group}/{group}-{service}/DESIGN.md`, and
program designs under `design/`. These rules are the binding summary; a
service `DESIGN.md` may tighten them, never loosen them.

### Identity & authorization

- **Single identity plane.** Sentin8:Auth is the *only* issuer, JWKS authority,
  and authentication authority. No service mints its own sessions, API keys,
  service credentials, or JWKS documents. All services verify Sentin8:Auth-issued
  tokens. Cross-tenant trust (system→env) is brokered by the Delegation Gateway
  (Sentin8:BFF) via cert-bound M2M tokens - never by a service minting its own
  token.
- **No realm.** There is no `realm` field on users or tokens. A user is a user -
  what distinguishes a platform operator from a bank teller from a retail customer
  is their RBAC assignments (roles, groups, scopes), not a realm tag. M2M tokens
  are distinguished by `token_tp: "m2m"`. Authorization is decided by
  `sentin8-policy` (§5.2) against live-resolved roles; the JWT `scope` claim is a
  pre-filter + RLS feed, never the decision. `env_id` is globally unique across
  the platform.
- **Token families.** Use the right token for the job: user (all authenticated
  user access), ID, refresh (rotated/revocable), M2M (`client_credentials`,
  cert-bound by default via RFC 8705 `cnf`), API-client, actor (time-boxed,
  audited), delegated (BFF-issued, `token_tp: "delegated"`, `act` claims the
  originating user).
- **M2M tokens are certificate-bound by default.** A stolen token without the
  private key is useless. Use the shared `sentin8-m2m` crate
  (`crates/sentin8-m2m`) for cached token sourcing + DCR registration
  (`register_or_load_m2m_client()`), never hand-rolled token fetching.
- **`scope` is the pre-filter + RLS feed, not the decision.** The JWT carries
  `scope` (union of requested + role/group scopes) as a coarse gate for downstream
  consumers (RLS context `app.scopes`, coarse pre-filters). The authorization
  *decision* is Shield's (`sentin8-policy`), against roles resolved
  LIVE from Sentin8:Auth - no `roles`/`groups` claim in the JWT, and role changes
  take effect on the next request without token expiry.
- **Platform admin is permission-based, not identity-based.** `is_platform_admin`
  is set when `scope` contains `sys:admin`. Check
  `has_scope("sys:admin")`; never query group/role tables at request time.
- **Granular scopes only.** No broad `{service}:admin`/`{service}:read`/`{service}:write`.
  Scopes are `{vertical}:{service}:{resource}:{action}` (e.g. `sentin8:post:gateway:write`).
  Nested roles (`sentin8_auth_role_nesting`) provide the hierarchy.
- **Shield is the engine's only name.** The embedded declarative-policy engine
  (`sentin8-policy`, re-exported as `sentin8_policy::shield`) is branded
  **Shield**. Never refer to the engine by its vendor name in code, docs, UI,
  or comments - say Shield ("Shield policies", "Shield-gated", "Shield schema").
  The vendor name appears only in the manifest dependency mapping and the
  generated lockfile.
- **Standard authorization pipeline** (8 steps):
  extract bearer → verify (issuer/signature/expiry/audience/token type) → resolve
  tenant → feature gate → **authorize via `sentin8-policy` (Shield - RBAC + ABAC +
  ReBAC, roles resolved LIVE, §5.2)** → set RLS context → execute → emit audit.
  There is no per-service JWT scope *check* in handlers - the JWT `scope` claim is
  a coarse pre-filter + RLS context feed, never the decision. Requests that cannot
  resolve a valid tenant context must be **rejected**, never silently defaulted.

### Tenant isolation & RLS (mandatory hardening)

- **RLS is mandatory on every tenant data table.** `ENABLE ROW LEVEL SECURITY` +
  `FORCE ROW LEVEL SECURITY`. Standard policy matches `env_id` (globally unique).
  `org_id` is not needed on env-scoped tables - it remains only on platform-level
  tables (`sys.organizations`, `sys.environments`, `sys.branding` in `db sentin8`).
- **`set_tenant_context` must be `async` and `.await`ed.** It runs
  `SELECT sentin8_set_tenant_context(...)` - if not awaited, the SQL never
  executes and RLS is silently non-functional.
- **Context must be set on the SAME connection as the data query.** The setting
  is transaction-local (`set_config(..., true)`). Acquire a connection, set
  context on it, query on the same one - never set on pool connection A and query
  on pool connection B.
- **Explicit `WHERE env_id = $N` clauses are defense-in-depth,
  not a replacement for RLS.** Every handler querying tenant tables must include
  them from token claims. RLS is the backstop; the explicit clause is primary.
- **Connect via PostgreSQL 18 OAuth with per-service scopes, to the service's
  own vertical database - never a shared `NOBYPASSRLS`/superuser role and never
  another vertical's database.** Each service has its own DCR-registered M2M
  client whose OAuth scopes map to a per-service PostgreSQL role in **that
  vertical's database only** (database-per-vertical, schema-per-service -
 ). The `sentin8` superuser is for DDL/migrations
  only. **No role on the cluster carries BYPASSRLS** - the former
  `sentin8_bus_relay` / `sentin8_post_relay` exceptions are retired (§6.7):
  producers no longer write shared inbox tables, so relays read their own
  service's tables under their own service role. Cross-schema reads inside a
  vertical database are explicitly declared (`cross_schema_grants` in the
  service registration) - never blanket schema grants.
- **Cross-env access must be validated at the authorization layer.** User tokens
  carry their env's `env_id`. When an endpoint accepts a target `env_id`,
  validate the caller has a role/group in `target_env_id` via RBAC -
  no blanket org-wide bypass.
- **Sentin8:Auth must not create business-domain records.** It is a pure identity
  provider. Customer provisioning is the app's job (e.g. eBank calls
  `POST /proxy/ledger/v1/customers` after sign-in).
- **Visibility-scoped RLS** (`usr`/`env`/`public` tiers) and **holder-scoped
  RLS** (customer-held records via `customer_id`) are distinct patterns - see
  `sentin8/DESIGN.md` §5 (tenant isolation). The `org` visibility tier is dropped -
  org-wide visibility is achieved via `public` or per-env replication. Admin flags
  (`is_env_admin`, `is_platform_admin`) are resolved at
  context-set time, not per-row joins.

### Persistence & storage

- **Sentin8:DB and Sentin8:Storage by default.** All structured persistence goes
  through Sentin8:DB; all object/file storage through Sentin8:Storage. Direct
  PostgreSQL or object-storage access from domain services is **prohibited**.
  All access requires an Sentin8:Auth-issued token.
- **Secret references only.** Never store provider tokens, OAuth client secrets,
  webhook signing secrets, private keys, PAN, PIN, CVV, or clear payment
  credentials as plaintext in application tables. Store by reference.
- **Connection pool capping.** Use `sentin8_config::pg_pool::connect(url)` (caps
  `max_connections` at 3, overridable via `SENTIN8_PG_POOL_MAX`) - never
  `sqlx::PgPool::connect` directly. Prevents pool exhaustion across ~20 services.
- **Database and table creation are separate stages from service startup.** Services
  do NOT create their own database, tables, or roles. Use `sentin8-cli db bootstrap`
  (platform database) → `vertical init` (per-vertical database + SQL) →
  `vertical enroll` (registers services/apps) → `start`.
 

### Service communication & architecture

- **Service access decision order: membus → bus → owner API.** When service
  A needs something from service B, the order of decisions is: (1) can B
  publish it as a MemBus state refresh (`sentin8-membus`, newest-wins)?
  (2) as a Sentin8:Bus domain event (durable, audited, triggers work)?
  (3) otherwise call B's HTTP API. **NEVER access B's tables directly** - no
  GRANT on B's schema, no SQL join, no matter how convenient; a cross-service
  table grant is a defect, not an access path . If a genuine
  need has no owner endpoint, B gains one.
- **DCR is dynamic - no static service entries.** Sentin8:Auth's SQL seeds
  NOTHING about other services (no `certless:*` scope-grant rows, no
  per-service table grants). Every service self-describes its M2M workloads
  via `--print-registration --section=m2m_grants` (self-registration §3.11);
  `vertical enroll` provisions platform and vertical rows alike.
- **Direct service access, no unnecessary intermediaries.** Services call each
  other directly for simple data reads. Sentin8:Sys is used only for cross-service
  orchestration workflows (provisioning).
- **BFF pattern - tokens never reach the client.** All client-to-backend traffic
  (web SPA, mobile, IoT) goes through Sentin8:BFF, which holds OAuth tokens
  server-side. The CLI and native SDKs call services directly via the shared
  Sentin8:Auth SDK. Business logic (delegation, tenant resolution, scope
  downscoping) lives in shared SDKs/backend services - **not** in Sentin8:BFF.
- **Three transport tiers**: Queries &
  Mutations over HTTP/2 (`/proxy/*`), Subscriptions over SSE (`/subscribe`,
  one-way server→client), Chat over WebSocket (`/ws`, the only bidirectional tier).
  Do not use WebSocket for metrics/event push - that's SSE.
- **Zero compile-time vertical knowledge.** The platform group (`sentin8/`) never
  depends on a domain-unit group. Groups depend on the platform through the
  `sentin8` facade SDK pinned by git tag, and register at runtime via
  `sentin8-cli vertical enroll` (populates
  `sentin8_vertical_services`, `sentin8_consent_providers`, `sentin8_service_actions`,
  `sentin8_vertical_error_codes`, `sentin8_vertical_audit_findings`,
  `sentin8_app_store_listings`, Valkey `captain:*` keys). No hardcoded group
  URLs, error codes, or scopes in sentin8 services.
- **Sentin8:App is a platform, not an app registry with backend knowledge.** Never
  hardcode app-slug→backend-URL mappings. Backend URL is metadata from the app
  developer, stored in `sentin8_app_store_listings.backend_url`. BFF hostname is
  always `bff.{app_domain}`.
- **Proxy-back pattern** (Sentin8:Func, Sentin8:Cron, Sentin8:Flow): these
  standalone services never directly access other services' databases. They
  proxy-call back to the registering service's internal API (`/v1/internal/...`)
  for domain operations. Sentin8:Stat is the exception - it's a unidirectional
  event consumer, no proxy-back.
- **Inbox-first pattern (Sentin8:Bus, Sentin8:Post) - local outbox + produce API
  (DBX).** Producers write a `{service}.outbox` (or `{service}.post_outbox`)
  row in the same DB transaction as the domain change - **in the service's own
  database/schema**, not a shared table; a post-commit relay pushes it to
  Bus `POST /v1/produce` (or Post's send API) with the service's M2M token.
  No producer holds grants on `bus.inbox`/`post.inbox` - those are Bus's/Post's
  own internal durability. No FDW/dblink cross-database access. Reference: the inbox-first pattern in `sentin8/sentin8-bus/DESIGN.md`.
- **Audit events go through Sys's ingest API - no direct `audit_events` INSERTs.**
  Each service writes a local `{service}.audit_journal` row (same transaction
  as the domain change where possible) and pushes to Sys `POST /v1/audit`
  (`sentin8:sys:audit:write`, M2M). Sys stamps `service` from the verified
  `client_id`; a Sys outage never drops audit (the journal retries). The shared
  `sentin8.audit_events` table is retired. Reference: `sentin8/sentin8-sys/DESIGN.md` (audit ingest).
- **Sentin8:Sys org/env lifecycle is synchronous in-process - no Flow.**
  Org and env creation are fundamental platform operations: the sys create
  handler writes the record, provisions the access model through auth's
  membership API (idempotent upserts), seeds the env's platform policy
  template, and returns 200 ONLY when fully provisioned - a provisioning
  failure compensates by deleting the record (500). No workflow engine on
  the fundamental path, no background steps, no caller-side settle windows:
  a 200 must mean read-your-writes on the very next request. Sentin8:Flow
  remains the engine for long-running multi-step business workflows; sys
  never delegates a lifecycle to it. No embedded saga engine in
  Sentin8:Sys either - the two-idempotent-calls span needs none.
- **Server-Driven UI (SDUI).** Sentin8:Dash is a pure rendering host with zero
  compile-time knowledge of vertical admin pages. Every service exposes its admin
  UI as SDUI definitions at `GET /v1/admin/ui/{page}` + data endpoints
  `POST/PUT/DELETE /v1/admin/{resource}`. SDUI renderer only supports POST, so
  services expose POST alias routes for update/delete. Icons use Material Icons
  code points (hex strings), not names.

### Domain naming & TLS

- **All domains derive from `SENTIN8_DOMAIN` at runtime - nothing hardcoded.**
  Uniform hierarchy `{service}.{env}.{org}.{tld}`. System org slug `sys`, system
  env slug `ops`. Platform services are the `ops` env of the `sys` org - no
  special-casing. `sentin8-config` is the single source of truth for derivation.
- **Sentin8:Proxy is the single ingress (L4 SNI router / L7 bridge).** Services
  terminate TLS in-process via the `sentin8-tls` library, which injects
  `X-Sentin8-*` context headers and strips client-supplied copies. Services read
  these headers - never do their own hostname-based tenant resolution.
- **Post-quantum TLS is exclusive.** X25519MLKEM768 key exchange, ML-DSA-65
  signatures, SLH-DSA-SHA2-128s root CA - no classical fallback. Use the
  `sentin8-tls` library; never `danger_accept_invalid_certs` or hand-rolled CA
  loading (Sentin8:Acme's Root CA is in the OS trust store).

### Group conventions (verticals and extensions)

- **A domain-unit group is a family of sibling git repos, not a Cargo
  workspace.** The group root (`{group}/`) holds the orchestrating
  `Makefile`, the captain `catalog.json`, the group-level docs (`README.md`,
  `DESIGN.md`, `BUSINESS.md`, `VERSION`, `CHANGELOG.md` where carried), and
  the child repos as siblings: one repo per service (`{group}-{service}`),
  one per app (`{group}-{app}`), the facade SDK repo (`{group}-sdk`), the
  site repo (`{group}-site`), and the e2e repo (`{group}-e2e` where a suite
  exists). Dependency direction is strictly one-way: sentin8 ← groups.
- **Crate namespace (`{group}::{leaf}`)** - every crate in a group carries
  the group's namespace and is imported through the facade crate of the
  `{group}-sdk` repo (e.g. `use {group}::ledger::contracts::…`). Consumers
  never import a leaf crate directly (`{workspace}_{leaf}::…` is banned).
  A service imports platform code through the `sentin8` facade and group
  code through its own facade, both as git-tag-pinned dependencies - never
  path deps, never `[patch]` overrides. A crate never depends on its own
  group's facade (dependency cycle). See each `{group}-sdk` `DESIGN.md`.
- **Admin scopes and triggers are runtime-registered.** No platform SQL
  seeds group scopes; every service emits its own registration sections
  (`--print-registration`) and `sentin8-cli vertical enroll` provisions
  them. A group's `vertical-registry.json` (where present) declares the
  unit's `kind` (`vertical` default, `extension` opts in) and declarative
  bindings like `event_triggers`.
- **Captain catalog entries are runtime-registered** via the group root
  `catalog.json` + `SENTIN8_CAPTAIN_CATALOG_PATHS` - never by modifying the
  captain binary.
- **A group's ledger service delegates scheduling to Sentin8:Cron and contract
  hooks to Sentin8:Func.** It does NOT run its own scheduler or compile/run WASM
  directly.
- **A group's payments service delegates step execution to Sentin8:Flow** and
  calls its ledger service for financial movement - never shadow-writes ledger
  balances.
- **A consent-enforcing service checks consent on every provider request and
  applies data minimization.** Never store raw access tokens/private keys in DB
  rows.
- **A group's hospitality services** follow the same platform patterns
  platform-wide and delegate payments to their group's payments and ledger
  services. A composition of platform services (BFF/Dash/App/Auth/Bus) is not a
  standalone service.

### Flutter / SDK conventions

- **One shared Flutter package: `sentin8/sentin8-flutter`** (package name
  `sentin8`). All platform Flutter infrastructure (native + web) lives
  there; apps import what they need and resolve it as an intra-tree
  relative dependency (`path: ../../sentin8/sentin8-flutter`) or by git
  reference in CI contexts. Native-only features are guarded by conditional
  imports. Do not copy-paste theme/bootstrap/BFF-client/shell across apps.
  (`sentin8/sentin8-flutter/DESIGN.md`)
- **No Flutter app calls backend services directly.** All calls route through
  `Bff8ApiClient → Sentin8:BFF /proxy/{service}/...`. The standalone `stat-sdk`
  direct-HTTP pattern is deprecated.
- **Group Dart/Flutter SDKs follow the same one-package rule** where a group
  ships one (e.g. `{group}/{group}-flutter`): shared group Flutter
  infrastructure in that package, apps importing it - never vendored copies.
- **Design system** (`sentin8/sentin8-flutter/DESIGN.md`): 4px grid, glass
  panels, Royal Gold `#D4AF37` accent, Inter font, WCAG AA minimum. Tenant branding
  overrides via `sentin8_sys_branding` (org base → env override, non-empty wins).

### Source documentation standard

- File-level purpose note near the top; function/type docs for public APIs; intent
  comments on non-trivial security/tenant/protocol logic; generated files identify
  their source of truth and regeneration process.

### Event-driven execution (serverless-style) - MANDATORY

**Core rule - "event first, API second".** When one service needs another service
to do work, ask: *can this be expressed as a domain event?* If yes, emit the event
to Sentin8:Bus (local outbox + produce API, §6.7) and let a **trigger** invoke the
target function - do **not** add a new `/v1/internal/...` endpoint. Internal HTTP
APIs remain only
for synchronous request/response that *must* return a value to the caller
(read-your-writes, validation, immediate confirmation). Everything else is a
fire-and-forget event. **There should be no internal API if an event can trigger
the work.**

**The trigger chain** (reuses existing platform services - no new service):

```
Producer service
  → INSERT {service}.outbox row (own schema, own DB - same tx as the domain change)  [outbox-first]
  → post-commit relay pushes to Bus POST /v1/produce (M2M, idempotency_key = row id)
  → Bus persists bus.inbox (bus-internal durability) → XADD bus:{env}:{family}     [Valkey Stream]
  → Trigger subscription (consumer group) matches event_type
      ├─ direct consumer → the owning service consumes the stream itself
      │                    (bus-client SSE/HTTP consume + ACK)          [no Func needed]
      ├─ WASM function  → Sentin8:Func  POST /v1/modules/{id}/execute  [serverless fn]
      ├─ workflow       → Sentin8:Flow  POST /v1/workflows             [step engine]
      └─ scheduled work → Sentin8:Cron  (deferred / recurring)         [scheduler]
  → Function/workflow proxy-calls back ONLY for domain data it cannot
    derive from the event payload (see "payload completeness" below)
```

**Direct consumers - no Sentin8:Func required.** A service that owns the
reaction to an event can subscribe to the stream itself via `bus-client`
(`sse_consume()` / `consume()` + `POST /v1/ack`) and handle it in-process. This
is the *preferred* path when the reaction is a first-class concern of an
existing service (e.g. a ledger service consuming
`{group}:payments:instruction:completed` to regenerate a statement). Sentin8:Func is only for *user-defined* logic that no
service owns - custom hooks, compliance rules, tenant-authored functions. Do not
route an event through Sentin8:Func when a service can just consume it directly.

**Event payload completeness (the key to eliminating internal APIs).** A trigger
should be able to run from the event payload alone. Emit a **self-contained
envelope** - `event_type`, `env_id`, `subject_id`, `correlation_id`,
`idempotency_key`, and the full domain snapshot the consumer needs (e.g. the
account id + amount + posting id, not just "something changed"). The less the
consumer must call back to fetch, the fewer internal APIs exist. If a consumer
still needs a read, it uses the *public* query API (RLS-scoped), never a bespoke
`/v1/internal/...` endpoint.

**Trigger registration is declarative, not code.** A service declares its
event→function bindings in its `vertical-registry.json`
under a new `event_triggers` section, registered at runtime via
`sentin8-cli vertical enroll` - mirroring how `admin_scopes` and `admin_ui` are
already runtime-registered. The platform never hardcodes a vertical's triggers.

```json
{
  "event_triggers": [
    {
      "event_type": "{group}:ledger:posting:committed",
      "target": { "kind": "func", "module_id": "fraud-scan", "hook": "on_posting" },
      "consumer_group": "{group}-fraud",
      "retry": { "max_retries": 3, "backoff": "exponential" }
    },
    {
      "event_type": "{group}:payments:instruction:completed",
      "target": { "kind": "flow", "logic_id": "statement-regen" }
    }
  ]
}
```

**Idempotency & exactly-once semantics.** Every trigger is idempotent: the event
carries an `idempotency_key`, and the function/workflow dedupes on it (Sentin8:Func
and Sentin8:Flow already support idempotency keys). At-least-once delivery from
Valkey Streams + idempotent consumers = effectively-once. Failed triggers retry
with backoff, then land in the DLQ (`GET /v1/dlq`) for manual replay - never
silently dropped.

**When an internal API is still justified** (narrow exceptions only):
- Synchronous read-your-writes (caller needs the result in the same request).
- Validation/authorization that must block the caller before committing.
- The proxy-back contract for Sentin8:Func/Sentin8:Cron/Sentin8:Flow host
  functions and domain steps (these are *already* event-triggered; the
  proxy-back is the function's data access, not a new trigger surface).

**Migration guidance.** For each existing `/v1/internal/...` endpoint, classify it:
(1) *trigger* → replace with an event + declarative trigger; (2) *data access for
a function* → keep as proxy-back, but prefer the public query API; (3) *sync
request/response* → keep. Do not add new internal endpoints without first
checking whether an event can carry the work.

Reference: `sentin8-sentin8-bus-technical-design.md` §4.3 (local outbox +
produce API, consumer groups, DLQ), `sentin8-sentin8-func-technical-design.md`
(WASM execution, idempotency), `sentin8-sentin8-flow-technical-design.md`
(workflow triggers)), §6.6/§6.7/§6.8 (database-per-vertical, producer path, audit API).

---

## Documentation Specification - `documents.md`

`documents.md` is the **authority** for how documentation is written and
maintained in this workspace. Its content is mirrored below; if the two files
diverge, `documents.md` wins and this section must be refreshed. Every AI agent
applies it to every proposed change (see the "Service documentation" step in
"Design-first" above).

### Objective

Clean up system documentation and source code for the new platform by removing
all legacy context (migrations, past decisions, timestamps, and deprecation
notices). Code comments must remain high-level, shifting historical or
structural context entirely to the design documentation.

### 1. Execution Steps

**Step 1: Audit and Analyze Sources**
* Review Inputs: Read the existing design documents, project backlog, and all
  codebase source files for the service to understand the current
  implementation.

**Step 2: Generate Clean Design Documentation**
* File Location & Naming: Create a comprehensive, highly detailed design
  document under the service or crate folder as `README.md` (overview) and
  `DESIGN.md` (Detailed Design Document, §4 of `documents.md`), plus the
  business requirements document `BUSINESS.md` (§5 of `documents.md`).
* Source of Truth: Base the document strictly on the reality of what is
  currently implemented, rather than outdated plans.
* Exclusions: Do not include migration paths, historical decisions, specific
  dates/times, or deprecation notices. This is a greenfield platform.
* Format: Follow the Rust Design Documentation Standards outlined below.

**Step 3: Refactor Code Comments**
* The Purge: Strip out all old comments, historical references, dates,
  migration notes, and backlog ticket numbers.
* The Reference Rule: Code comments must only reference the relevant design
  document (`DESIGN.md`) rather than internal backlog tickets.
* Coverage Rules:
  * Crate Root (`lib.rs` / `main.rs`): Provide "big picture" documentation
    explaining the crate's main purpose, high-level architecture, and a
    quick-start guide.
  * Public API Items: Enforce strict documentation for every public module,
    trait, struct, enum, function, and macro (equivalent to
    `#![deny(missing_docs)]`).
  * Private Items: Internal implementation details do not require `///` doc
    comments; standard `//` comments suffice.

### 2. Document Structures & Standards

**Rustdoc Structure for Public Items (`///`)** - for every public item, in this
standardized order:
1. Short Summary: A single-line sentence on the very first line explaining what
   the item does.
2. Detailed Explanation: Additional paragraphs describing behavior, edge cases,
   or architecture.
3. Examples: A dedicated `# Examples` section featuring working,
   copy-pasteable, runnable code blocks that pass `cargo test`.
4. Panics / Errors / Safety: Dedicated `# Panics`, `# Errors`, or `# Safety`
   sections outlining when a function returns a `Result`, panics, or uses
   `unsafe` blocks.

**Core Documentation Differences**

| Feature | Source Code Docs (rustdoc) | Design Docs (mdBook / RFC) |
|---|---|---|
| Focus | How to use the types/functions. | How the system works and why. |
| Audience | Consumers of the API/Library. | Maintainers, contributors, and architects. |
| Code Content | Contains copy-pasteable compilation examples. | High-level pseudo-code or struct relationships. |
| Format | `///` and `//!` inside `.rs` files. | Standalone `.md` files. |

### 3. Template for the Service (or Crate) Design Document

When creating the standalone design doc under the service or crate folder, use
this standardized layout:

**`README.md`: [Service or Crate Name]**
1. **Summary** - A brief, 2-3 sentence overview of what this
   subsystem/architecture achieves and its primary goals.
2. **Motivation** - What specific problem does this architecture solve? What
   are the primary pain points addressed?
3. **Architecture & High-Level Design** - Very detailed breakdown of how the
   components fit together. Include abstract, structural representations:

```mermaid
graph TD
    A[API Layer] --> B[Domain Logic]
    B --> C[Storage Engine]
```

4. **Key Traits and Data Structures** - Explain the core abstractions and the
   relationships between them. Do not copy-paste code signatures.
   * `Trait DataProcessor`: The unified boundary allowing pluggable engines.
   * `struct StateMachine`: Driven by a strict type-state pattern to prevent
     invalid configurations.
5. **Rationale, Trade-offs, and Alternatives** - Concrete technical reasoning
   behind architecture choices:
   * **Pattern Choices:** Why a specific trait pattern was chosen over generic
     parameters (or vice versa).
   * **Dispatching:** Why a type uses dynamic dispatch (`Box<dyn Trait>`)
     instead of static dispatch (`impl Trait`), noting object-safety or
     compile-time trade-offs.
   * **Concurrency:** The chosen concurrency models (e.g., using `tokio`
     channels vs. `std::sync::Mutex`).
   * **Rejected Alternatives:** What alternative approaches were considered and
     why they were rejected (e.g., memory overhead, thread-safety `Send`/`Sync`
     boundaries).
6. **Internal Implementation & Invariants (Private Design)** - Very granular
   logic and edge cases meant strictly for maintainers:
   * **Invariants:** State conditions that must always remain true.
   * **Unsafe Rationales:** If the design features unsafe code, document the
     design invariants that keep it memory-safe.
7. **Unresolved Questions / Future Designs** - What edge cases or future scale
   requirements are omitted from this current design phase?

### 4. DESIGN.md - Detailed Design Document (DDD)

Every service (and every non-trivial crate) ships a `DESIGN.md` alongside its
`README.md`. The two documents have strictly separated responsibilities:

| Document | Role | Depth | Audience |
|---|---|---|---|
| `README.md` | Overview: what the service is, why it exists, how it fits the platform | Sections 1-7 of the template in §3 | Anyone evaluating or onboarding to the service |
| `DESIGN.md` | Detailed Design Document (DDD): how the service is built, wire-level and table-level | Deep, implementation-complete | Maintainers, reviewers, and architects modifying the service |

Rules for both documents:
* **Greenfield only** - no migration paths, historical decisions, dates/times,
  deprecation notices, or backlog ticket numbers.
* **Design-first** - `DESIGN.md` is updated in the same change as the
  design/backlog update; code follows, never leads.
* **Comments reference `DESIGN.md`**, not internal tickets (the Reference Rule
  from Step 3).
* **Reality over plans** - describe only what is implemented at its final
  target state (no phases, waves, or staged rollouts).

#### 4.1 Mandatory Structure of DESIGN.md

`DESIGN.md: [Service or Crate Name] - Detailed Design Document`

1. **Scope & Context** - What the service owns (resources, tables, event
   families) and what it explicitly does NOT own (delegate to other services).
   Include the **System Context diagram** and the **Container diagram**
   (C4 level 1-2) showing every dependency direction.
2. **Runtime Architecture** - The full component breakdown inside the service:
   routers, handlers, domain services, workers/relays, caches, background
   tasks. Include the **Component diagram** (C4 level 3) and one **Request
   lifecycle sequence diagram** per major request family (e.g. user token
   issuance, M2M issuance, admin mutation).
3. **Data Model** - Every table the service owns, in an **Entity-Relationship
   diagram** (`erDiagram`) plus per-table ownership/visibility notes (RLS tier,
   env-scoped vs platform-scoped, secret-reference-only columns). State
   machine tables get their own **State diagram** (`stateDiagram-v2`).
4. **API Surface** - Endpoints grouped by audience (public, internal,
   admin/RFU), each with its authorization gate and emitted domain events.
   Include one **Sequence diagram** per multi-party interaction (e.g. BFF →
   service → downstream service) and the **event flow diagram** (`flowchart`
   or `sequenceDiagram`) for the outbox → Bus → trigger chain the service
   participates in.
5. **Cross-Cutting Concerns** - How the service satisfies the platform-wide
   requirements, each with a small diagram where flow matters:
   authentication/token verification, tenant resolution + RLS context setting,
   idempotency & exactly-once semantics, rate limiting / bot protection, audit
   journaling, graceful drain on upgrade-instance, TLS posture.
6. **Failure Modes & Recovery** - Every durable failure path: process crash
   mid-transaction, relay retry after downstream outage, DLQ landing + manual
   replay, JWKS/credential rotation, pool saturation. Include a **flowchart**
   for each retry/DLQ loop and a **sequence diagram** for the recovery path.
7. **Concurrency & Performance Model** - Task layout (tokio tasks, channels),
   locking strategy, pool sizing/capping, hot paths and their caches,
   backpressure behavior. Include a **component diagram** of the task/channel
   topology.
8. **Invariants, Insecure-Defaults Rejected, Unsafe Rationale** - The list of
   always-true conditions (state, ordering, uniqueness), and for any `unsafe`
   block, the invariants that keep it sound. No diagrams required.
9. **Testing Strategy** - Unit / integration / E2E layers for this service,
   what each layer owns, and what is deliberately NOT tested (covered by the
   platform's testing strategy doc). Include a **diagram of the test pyramid**
   for the service.
10. **Open Questions** - Genuine gaps or scale limits deferred out of the
    current design. No diagrams required; must not describe phased rollouts.

#### 4.2 Mermaid Diagram Requirements

`DESIGN.md` must be diagram-first: every non-trivial mechanism is explained
with a diagram **before** (or instead of) prose. Minimum required diagram set:

| # | Diagram | Mermaid type | Covers |
|---|---|---|---|
| 1 | System context | `graph TD` | The service inside the platform: neighbors and trust boundaries |
| 2 | Container/component view | `graph TD` with `subgraph` | Internal modules grouped by layer (API / domain / storage / relay) |
| 3 | Request lifecycle (per request family) | `sequenceDiagram` | The 8-step authorization pipeline per major endpoint family |
| 4 | Data model | `erDiagram` | All owned tables + key relationships |
| 5 | Domain state machines | `stateDiagram-v2` | Every table/flow with a lifecycle (grants, sessions, workflows, postings) |
| 6 | Event flow (outbox → Bus → trigger) | `sequenceDiagram` | Local outbox write, relay, consume/ACK, DLQ |
| 7 | Failure & recovery paths | `flowchart` | Retry loops, DLQ replay, drain/upgrade |
| 8 | Task/channel topology | `graph LR` | Spawned tasks, channels, mutexes, pool caps |
| 9 | Test pyramid | `graph TD` | Layer responsibilities for this service |

Diagram authoring rules:
* **One mechanism, one diagram.** Do not overload a single graph with unrelated
  flows; split by request family or lifecycle.
* **Label edges with the contract** - protocol + auth + data (e.g.
  `M2M token / POST /v1/produce`), not bare arrows.
* **Name real identifiers** - table names, endpoint paths, event types
  (`vertical:service:resource:operation`), header names as implemented.
* **Show failure branches** - every happy-path sequence diagram includes its
  error/retry branch; a diagram with only success paths is incomplete.
* **Subgraphs for trust boundaries** - group processes that share a security
  context; draw cross-boundary edges explicitly.
* **Keep diagrams renderable** - mermaid v10+ syntax, quoted labels containing
  special characters, no HTML in labels, no comments inside blocks that break
  GitHub/mdBook rendering.
* **Style discipline** - consistent node naming with the README's diagrams
  (same component names, same colors/prefix conventions where used), so the
  README overview and DESIGN.md deep-dive can be read together without
  translation.

### 5. BUSINESS.md - Business Requirements Document (BRD)

Every service ships a `BUSINESS.md` alongside its `README.md` and `DESIGN.md`.
Where `README.md` explains the architecture and `DESIGN.md` explains the
wire-level construction, `BUSINESS.md` details **all the functionality the
service provides** in business terms - what the service does, for whom, under
which guarantees, and what "done" looks like for the business.

| Document | Role | Depth | Audience |
|---|---|---|---|
| `README.md` | Overview: what the service is, why it exists, how it fits the platform | Sections 1-7 of the template in §3 | Anyone evaluating or onboarding to the service |
| `DESIGN.md` | Detailed Design Document (DDD): how the service is built, wire-level and table-level | Deep, implementation-complete | Maintainers, reviewers, and architects modifying the service |
| `BUSINESS.md` | Business Requirements Document (BRD): all functionality the service provides - capabilities, business rules, events, use cases, KPIs, acceptance criteria | Functional, business-language | Product owners, business analysts, and anyone evaluating what the service does for the business |

Rules for `BUSINESS.md`:
* **Always kept up to date** - like `README.md` and `DESIGN.md`, `BUSINESS.md`
  is refreshed in the same change as the design/backlog update and the code;
  it never trails the code. Every capability the code ships appears in
  `BUSINESS.md` in the same change.
* **Greenfield only / reality over plans** - no migration paths, historical
  decisions, dates/times, deprecation notices, or backlog ticket numbers;
  describe only what is implemented at its final target state.
* **Business language** - capabilities, rules, and outcomes written for a
  non-architect audience; real identifiers (event names, endpoint paths,
  table names) appear only where they are the business contract.
* **Cross-reference, never duplicate** - architecture points to `README.md`,
  wire-level detail to `DESIGN.md`; `BUSINESS.md` states the functionality,
  not the mechanism.

Standard header:

```markdown
# [Service Name] - Business Requirements & Functionality

> Audience: product owners, business analysts, and anyone evaluating what
> [Service] **does for the business**. For architecture read `README.md`;
> for wire-level detail read `DESIGN.md`.
```

#### 5.1 Mandatory Structure of BUSINESS.md

`BUSINESS.md: [Service or Crate Name] - Business Requirements & Functionality`

1. **Business Purpose** - the business value the service delivers and the
   problems it solves, as bullets.
2. **Business Scope (What the Service Provides)** - a capability table
   covering ALL provided functionality (intake, delivery, admin surfaces,
   scheduled work, events), followed by **What the service does NOT own
   (business boundary)** - an out-of-scope table naming the owning service
   for each delegated concern.
3. **Business Capabilities** - per-area tables stating the business rule
   behind each capability.
4. **Business Events (Outbound)** - every event the service emits and when it
   fires, plus the inbound (consumed) events.
5. **Business Rules & Invariants** - the "always true" guarantees, numbered.
6. **Target-User Roles & Use Cases** - a persona table: who uses the service
   and what they do with it.
7. **KPIs / Success Criteria** - how the business measures the service
   (reliability, latency, security, UX quality).
8. **Dependencies & Reliance on Other Services** - what the service's
   business relies on other services for.
9. **Acceptance Criteria** - what "done" looks like for the business,
   numbered.
10. **Open Business Questions** - genuine functional gaps deferred out of
    the current design; no phased rollouts.
