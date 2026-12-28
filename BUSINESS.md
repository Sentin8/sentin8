# sentin8/ Platform Group - Business Requirements & Functionality

> Autonomous, Quantum-Safe, Ultra-Low-Latency Enterprise Core

> Audience: product owners, business analysts, and anyone evaluating what
> the platform group **does for the business**. For architecture read
> `README.md`/`DESIGN.md`; for the split's design of record read
> `../design/sentin8-repository-split-design.md`.

## 1. Business Purpose

- Single identity, authorization, and audit plane for every vertical
  product the company ships.
- One-time platform investment (TLS, eventing, storage, scheduling,
  observability) reused by all verticals - vertical teams ship product,
  not infrastructure.
- A fleet a single operator can run: one supervisor (captain), one CLI,
  one data plane.

## 2. Business Scope (What the Group Provides)

| Capability | Provided by | Business meaning |
|---|---|---|
| Identity: sign-in, OAuth/OIDC/FAPI, sessions, JWKS | `sentin8-auth` | Users sign in once; every app trusts it |
| Certificates: internal CA, automatic TLS | `sentin8-acme` | Every service is TLS-encrypted by default |
| Routing: single public ingress | `sentin8-proxy` | One front door for the whole platform |
| Eventing: durable streams, triggers, DLQ | `sentin8-bus` | Services integrate without point-to-point APIs |
| Data + objects | `sentin8-db`, `sentin8-storage` | Tenant-isolated persistence and files |
| Notifications | `sentin8-post` | Email/SMS/push delivery for all services |
| Self-hosted SMS | `sentin8-sms` | SMS delivery over the operator's own GSM modems (USB serial or TCP AT bridge) with durable queue, retries, delivery reports, and inbound receipt |
| Analytics/telemetry | `sentin8-stat` | Product and ops metrics |
| Secrets | `sentin8-secrets` | Credential storage by reference |
| Signing keys | `sentin8-keys` | Protocol signing-key boundary: ML-DSA-65 signatures over exact canonical bytes, sealed key custody, immediate revocation |
| E-signature | `sentin8-sign` | Signature ceremonies (AdES/QES) for every product |
| Scheduling, workflows, functions | `sentin8-cron`, `sentin8-flow`, `sentin8-func` | Automation without bespoke infra |
| Orchestration | `sentin8-sys`, `sentin8-app` | Orgs, environments, app store |
| Client access | `sentin8-bff`, `sentin8-web` | Tokens never reach browsers; app hosting |
| AI | `sentin8-ai` | Embeddings/completions as a shared capability |
| In-fleet model runtime | `sentin8-infer` | Chat and embeddings served inside the deployment, so an AI feature neither depends on an outside provider nor sends its data out |
| Tenant environment command center | `sentin8-command` | Operators build, review, and change tenant environments through the same client-independent chat, planning, approval, and recovery state |
| Self-healing boot | `make start` (provision-on-boot) | A reset never leaves the platform half-provisioned: the boot the operator already runs converges every service's identity rows automatically |
| Stable UI delivery | `make build` + served Flutter bundles | The sign-in/admin UI never silently disappears between resets - missing bundles are rebuilt or named loudly at boot |
| One instance per service | captain duplicate-instance sweep | The ingress can never round-robin a healthy and a broken copy of the same service - the fleet self-converges |
| Operator database console | pgAdmin 4 (`make infra-pgadmin`) | Developers inspect the platform database through a browser console, signed in with the same platform account they use everywhere else - no second password to manage |

## 3. What the Group Does NOT Own

| Concern | Owner |
|---|---|
| Vertical business logic (banking, hotels, …) | the `{vertical}/` groups |
| Vertical data | per-vertical databases (enroll-created, on the shared PG instance) |
| Dev infrastructure for vertical groups | provided by THIS group (`docker-compose.yml`, §2.2.1) |

## 3.1 How the business packages its domains - Verticals and Extensions

The company ships two kinds of domain on top of one platform. The technical
definition is `DESIGN.md` §1.1; this is the business view.

| Concept | Business meaning | Who buys or uses it |
|---|---|---|
| **Sentin8** | The platform the company sells access to: identity, certificates, eventing, storage, audit, AI | Everyone - it is the product's foundation |
| **Vertical** | A product line for a market outside the company, with its own brand, customers and regulator | External customers |
| **Extension** | A domain the company uses to run its own operation - it is not sold into a market | The company itself, as operator |

**The business rule behind the split.** An Extension is not a smaller Vertical
and not a prototype: it is a domain whose value is realised internally. A
service-management unit is the reference Extension - the operator runs its
delivered services through it. A banking unit is the reference Vertical - the
company sells it to a bank.

**What this changes in practice:**

- Both kinds get the same platform guarantees (identity, RLS, audit, one
  operator surface). A customer-facing Vertical is never "more privileged" than
  an Extension.
- A Vertical's roadmap is driven by its market and regulator. An Extension's
  roadmap is driven by the company's own operating cost, so its success metric
  is internal efficiency, not revenue.
- Adding an Extension does not widen the platform's market footprint, so it
  never triggers the compliance work a new Vertical does.

The three naming rules that keep this unambiguous in prose (umbrella term,
the mechanism keeps the word "vertical", tenant code is an "edge function") are
stated once in `DESIGN.md` §1.1 and are not repeated per repository.

## 4. Business Rules & Invariants

1. A vertical cannot exist without the platform: every vertical repo pins
   `sentin8-sdk` (its identity, TLS, and eventing come from here).
2. Platform services never depend on a vertical (one-way DAG).
3. Every tenant action is authorized by Shield and audited.
4. The platform is the single operator surface: start, stop, upgrade,
   enroll - via `sentin8-cli` + `sentin8-captain`.
5. One active operating profile at a time (local, OIDF staging, OIDF
   production): switching is a deliberate operator action, refused while a
   fleet is running, and never changes a running fleet's configuration.

## 5. Roles & Use Cases

| Role | Uses |
|---|---|
| Platform operator | `sentin8-cli`, `sentin8-captain` - fleet lifecycle |
| Vertical dev team | clones ONE repo; the SDK pin carries the platform |
| Release engineer | `sentin8-packaging` - deb packages + vendored registry |
| QA | `sentin8-e2e` - browser-level cross-service suites |

## 6. KPIs / Success Criteria

- Single-repo onboarding: clone → build → run with zero sibling checkouts.
- Fleet boot: captain reaches all-Active with health-gated tiers.
- Split hygiene: 90 repos, zero path deps, zero stale pins.

## 7. Acceptance Criteria

1. All 25 platform-group repos build independently from their git pins.
2. `make infra-up && make build && make start` in this folder is a working
   day-1 loop - and repeating it after a total data wipe (`dev-destroy`)
   converges back to a fully-provisioned platform with no manual enroll
   step (provision-on-boot).
3. Vertical groups consume this group via `sentin8-sdk` git tag only.

## 8. Open Business Questions

- Remote hosting (GitHub org + tag renaming) when repos are pushed.
- owner-API conversions (cross-schema grant retirement).

---

**Architecture & Design:** sentin8 and its underlying concepts were designed by [Hamid Jahanzad](https://www.linkedin.com/in/hamidjahanzad/).
