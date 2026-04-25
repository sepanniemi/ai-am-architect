# A(I) am Architect — System Design (Phase 1, Definite)

**Status:** approved 2026-04-25
**Project:** A(I) am Architect — open-source toolkit at <https://github.com/sepanniemi/ai-am-architect>
**License:** Apache-2.0
**Supersedes:** the "Open / Deferred for Phase 1 Kickoff" section of `docs/plan.md` and refines `docs/plan.md` decision #8.
**Source brainstorm:** `docs/plan.md` plus the 2026-04-25 refinement dialog.

## 0. Why this exists

Most AI dev tooling — Cursor, Copilot, Devin, Aider, Claude Code-as-pair-programmer — targets the full software lifecycle and writes code. There is no equivalent toolkit dedicated to the **architect role**: producing and governing architecture documentation at the right C4 level, against strict templates and a curated NFR catalog.

In larger organizations, architects are a dedicated role with dedicated artifacts (HLD, LLD, component design, ADRs, NFRs). They need tools that operate at that level of abstraction, not tools that try to skip from requirements straight to code. A(I) am Architect fills that gap.

The project ships three things, all open source under Apache-2.0:

- **Skills** — Claude Code / Copilot CLI / Gemini Code Assist commands tailored to architectural workflows (`new-solution`, `review-doc`, `generate-section`, `find-related`, `update-status`, `align-with-ea`).
- **Agents** — orchestrated runs of those skills against a structured architecture corpus.
- **MCP server** — the deterministic data plane that exposes architecture documents, templates, and the NFR catalog to whichever harness the architect prefers, plus bidirectional Jira integration for review workflows.

The toolkit coexists with full-SDLC AI dev assistants rather than replacing them — architects use this to produce the artifacts that govern the development those tools then carry out.

## 1. Context

Enterprise needs an architecture documentation system that:

- Follows agile modeling principles and the C4 model.
- Separates Solution Architecture (HLD/LLD/Impl — markdown-native, git-stored) from Enterprise Architecture (vision/strategy/target arch — Word/PPT, kept outside git, supplied as ad-hoc context by the architect's harness when needed).
- Stores Solution Architecture and the NFR catalog in git, with templates whose schemas agents must obey.
- Is operated by AI agents and skills running in the architect's harness (Claude Code, GitHub Copilot CLI, Gemini Code Assist), backed by an MCP server that indexes Solution Architecture and NFR content and exposes templates and Jira workflows.
- Ships in two deployment modes: **laptop-first** (single-user, local, no OIDC/vault) for the v0 architect experience, and **shared hosted** (Helm + OIDC + vault) once the workflow is proven.
- Meets strict enterprise compliance (auditability, no doc/embedding egress, scoped credentials; SSO when in shared mode).

Phase 1 ships a working architect workflow on Claude Code with parity for any MCP-capable harness. Phase 2 wraps it in a hosted product for non-CLI users. The MCP boundary, storage layout, and schemas are designed to be reusable in both phases.

## 2. Goals and non-goals

**Goals:**

- Markdown-native Solution Architecture authored against strict templates with JSON-Schema-validated front-matter and required-heading outlines.
- A Python MCP server that exposes Solution Architecture docs, templates, NFRs, and Jira tools to any harness — deterministic, auditable, no LLM calls inside MCP.
- Hybrid keyword + semantic search across content repos, fully local.
- Bidirectional Jira integration for review tickets, gated by per-user PATs.
- Bitbucket Data Center as primary SCM with GitHub coexistence via a clean adapter.
- Laptop-first deployment so a single architect can run the full stack locally before shared hosting exists.

**Non-goals (Phase 1):**

- Full-SDLC coverage. Code generation, IDE assistance, requirements management, backlog grooming, and runtime dev help are out of scope **by design**. A(I) am Architect coexists with full-lifecycle AI dev assistants rather than competing with them.
- Hosted UI for non-CLI users (Phase 2).
- Issue trackers other than Jira (Azure DevOps and Linear are interface-ready).
- Server-side LLM features (summarization, classification, generation) — those belong in the harness.
- Confluence, ADO, Linear ingest.
- Indexing of Enterprise Architecture documents inside MCP. EA materials are supplied ad-hoc to the harness by the architect; MCP does not store or convert them.
- Fine-grained per-repo RBAC beyond OIDC-authenticated read.

## 3. Confirmed decisions

| # | Decision | Choice |
|---|---|---|
| 1 | Agent runtime | Claude Code primary; GitHub Copilot CLI and Gemini Code Assist supported via MCP |
| 2 | MCP server language | Python (FastMCP / `mcp` SDK) |
| 3 | Repo topology | Tools repo + 1..N configurable content repos |
| 4 | Indexing | SQLite FTS5 (BM25) + `sqlite-vec` (vector), reciprocal-rank fusion |
| 5 | NFR framework | FURPS+ |
| 6 | Template schema | YAML front-matter validated by JSON Schema + ordered required Markdown headings (`*.outline.yaml`) |
| 7 | Diagrams | PlantUML with C4-PlantUML stdlib |
| 8 | EA Word/PPT handling | **Not indexed by MCP.** Architect attaches EA documents to the harness ad-hoc when EA context is needed. No `enterprise-arch/` git repo, no markitdown integration. |
| 9 | Issue tracker | Jira full bidirectional via `IssueTracker` adapter |
| 10 | MCP deployment | Shared hosted (HTTP/SSE) with OIDC, central audit, webhook reindex |
| 11 | Git host | **Ships with peer adapters for Bitbucket Data Center and GitHub.** Maintainer's reference deployment uses Bitbucket DC; OSS users on GitHub or GitHub Enterprise get the same surface. The `SCMAdapter` contract is documented so the community can add GitLab, Gitea, etc. One read-only technical-account HTTP token per host. |
| 12 | Hosting target | **Internal Kubernetes via Helm chart (`deploy/helm/`)**, first version can be hosted locally in developer / architect machine (MacBook) |
| 13 | Embedding model | **`sentence-transformers/all-MiniLM-L6-v2`, local CPU only** |
| 14 | Jira config | **Per-content-repo override of `{project_key, issue_type, transitions, link_type}` with a global default. User-PAT pass-through (no Jira service account).** |

## 4. Hard constraint — MCP performs no LLM calls

The MCP server is a deterministic data plane. It indexes, retrieves, and validates. All LLM reasoning happens in the architect's harness.

- Local sentence-transformers encoders are allowed — they are not LLMs (no text generation, no external calls, CPU-only).
- Search responses are raw markdown chunks with metadata, never server-summarized.
- If a future feature implies "MCP generates text," it goes into a skill instead.

## 5. High-level architecture (C4 Context)

```plantuml
@startuml
!include <C4/C4_Context>
title AI-Architect — System Context

Person(architect, "Architect", "Enterprise / Solution architect")
Person(reviewer, "Reviewer", "Approves docs via Jira tickets")

System_Boundary(aim, "AI-Architect") {
  System(mcp, "MCP Server", "Python; indexes Solution Arch + NFR; SCM + Jira adapters")
  System(skills, "Harness Skills + Agents", "Distributed via tools repo / plugin")
  SystemDb(toolrepo, "Tools repo", "Templates, JSON schemas, skills, MCP server")
  SystemDb(contentrepos, "Content repos", "Solution arch (1..N), NFR catalog")
}

System_Ext(jira, "Jira (Cloud or DC)", "Reviews, work items")
System_Ext(scm_bb, "Bitbucket Data Center", "Primary git host")
System_Ext(scm_gh, "GitHub", "Secondary git host")
System_Ext(idp, "Corporate IdP", "OIDC (shared mode only)")
System_Ext(eafiles, "EA documents", "Word / PPT attached to harness ad-hoc; not indexed")

Rel(architect, skills, "invokes via Claude Code / Copilot CLI / Gemini Code Assist")
Rel(architect, eafiles, "attaches when EA context is needed")
Rel(skills, mcp, "MCP over HTTP(S); user-PAT in X-Jira-Token")
Rel(mcp, contentrepos, "read via technical-account token")
Rel(mcp, toolrepo, "load templates + schemas")
Rel(mcp, jira, "read + write on user's behalf using forwarded PAT")
Rel(scm_bb, mcp, "webhook: refs_changed -> reindex (shared mode)")
Rel(scm_gh, mcp, "webhook: push -> reindex (shared mode)")
Rel(reviewer, jira, "approves review ticket")
Rel(architect, idp, "SSO (shared mode only)")
@enduml
```

## 6. Repository layout

### 6.1 `ai-architect-tools/` (the "tools repo")

```
ai-architect-tools/
├── mcp_server/
│   ├── pyproject.toml
│   ├── src/ai_architect_mcp/
│   │   ├── server.py              # tool + resource registration, transport
│   │   ├── auth.py                # OIDC verification
│   │   ├── audit.py               # structured audit log -> SIEM
│   │   ├── config.py              # config.yaml loader + schema
│   │   ├── index/                 # hybrid index (FTS5 + sqlite-vec)
│   │   │   ├── embedder.py        # local sentence-transformers
│   │   │   ├── chunker.py         # heading-aware markdown chunker
│   │   │   ├── store.py           # SQLite store
│   │   │   └── refresh.py         # webhook-driven incremental reindex
│   │   ├── scm/
│   │   │   ├── base.py            # SCMAdapter Protocol
│   │   │   ├── bitbucket_dc.py    # primary
│   │   │   └── github.py          # secondary
│   │   ├── issues/
│   │   │   ├── base.py            # IssueTracker Protocol
│   │   │   └── jira.py            # user-PAT pass-through
│   │   ├── docs/
│   │   │   ├── parser.py
│   │   │   └── validator.py       # schema + outline validation
│   │   ├── templates/             # template loader + renderer
│   │   ├── nfr/                   # NFR catalog loader
│   │   ├── resources.py           # arch:// URI resolver
│   │   └── tools.py               # MCP tool definitions
│   └── tests/
├── templates/
│   └── solution/
│       ├── hld.md                 # C4 Context level
│       ├── lld.md                 # C4 Container level
│       ├── impl.md                # C4 Component level
│       └── adr.md                 # architecture decision record
├── schemas/
│   └── solution/...json
├── skills/
│   ├── new-solution/
│   ├── review-doc/
│   ├── generate-section/
│   ├── find-related/
│   ├── update-status/
│   └── align-with-ea/
├── plugin.json                    # Claude Code plugin manifest (Phase 1.5)
├── deploy/helm/ai-architect-mcp/  # chart for hosted MCP
└── ci/                            # PlantUML render, schema lint, test
```

### 6.2 Content repos (configurable list)

```
solution-<slug>-arch/              # one per solution
├── hld.md                         # required: C4 context
├── lld.md                         # required: C4 container
├── impl/                          # 1..N component-level docs
│   └── <component>.md
├── adr/                           # ADRs accumulate here
└── diagrams/                      # *.puml sources

nfr-catalog/                       # FURPS+ structured
├── functionality/
├── usability/
├── reliability/
├── performance/
├── supportability/
└── constraints/
    └── NFR-CONSTR-DESIGN-001.md
```

The MCP server takes `config.yaml` listing content repos, SCM type, technical-account token reference, and (in shared mode) webhook secret reference per repo. EA documents are **not** content repos — they live wherever the architect keeps them and are passed into the harness as needed.

## 7. Template + schema system

Each template is a markdown file with two enforced surfaces:

1. **YAML front-matter** validated by JSON Schema (`schemas/<level>/<artifact>.json`).
2. **Ordered required headings** declared in `<template>.outline.yaml` (required H1/H2 sections, optional sections, per-section content rules — e.g. "must contain ≥ 1 PlantUML block with `!include <C4/C4_Container>`").

**Example: `templates/solution/hld.md`** (excerpt)

```markdown
---
id: SOL-{{slug}}-HLD
title: "{{name}} — High-Level Design (C4 Context)"
status: draft        # enum: draft | review | approved | superseded
owner: "{{owner}}"
solution_slug: "{{slug}}"
ea_links: []
nfrs: []
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Context (C4 L1)

# Actors and External Systems

# Quality Attributes (FURPS+)

# Constraints

# Assumptions

# Open Questions
```

`validate_doc(uri)` returns structured errors (missing front-matter field, missing required heading, unknown id format, etc.). Skills call this before commit; agents get actionable feedback.

## 8. NFR catalog (FURPS+)

NFR file format (one file per NFR, `NFR-<CAT>-<NNN>.md`):

```markdown
---
id: NFR-PERF-014
furps_category: Performance
furps_subcategory: Throughput
title: "Checkout API p95 latency"
description: "..."
rationale: "Customer SLA"
fit_criterion: "p95 latency <= 250ms at 500 RPS over a 5-minute window"
priority: must                    # must | should | could | wont
source: "Compliance Office"
applies_to: ["domain:payments", "service:*-api"]
status: active                    # active | retired | proposed
schema_version: "1.0"
---

# Description

# Verification
```

MCP tools: `list_nfrs(filter)`, `get_nfr(id)`, `find_relevant_nfrs(uri)`. Solution architecture documents reference NFRs by id in their front-matter (`nfrs: [NFR-PERF-014, ...]`); a CI check in the tools repo verifies every referenced id exists across the catalog.

## 9. MCP server design

### 9.1 Transport and auth

- **Transport:** HTTP + Server-Sent Events (MCP "Streamable HTTP" / SSE). In shared mode, TLS is terminated at ingress; in laptop mode the server binds to `127.0.0.1` and TLS is unnecessary.
- **MCP auth modes** (selectable in config):
  - `disabled` — laptop mode default. No bearer required; only loopback connections accepted.
  - `local-bearer` — laptop mode, multi-process safe. A static token in `~/.config/ai-architect/token`.
  - `oidc` — shared mode. `auth.py` verifies issuer, audience, and signature against the corporate IdP, extracts the OIDC user identity used for audit and authorization.
- **Jira auth:** user-PAT pass-through in all modes. Harness sends `X-Jira-Token: <user-pat>`. MCP forwards the PAT to Jira on the user's behalf, never logs it, never stores it. Jira-side attribution is resolved from the PAT via Jira's `myself` endpoint. The audit row records `oidc_user` (or `local_user` in laptop mode) and the `jira_account_id`, never the PAT.
- **SCM auth:** one HTTP token per SCM host, bound to a read-only technical account. In shared mode fetched from vault via External Secrets Operator at pod start; in laptop mode read from `~/.config/ai-architect/secrets.yaml` (file-mode 600) or environment variables.
- **Audit:** every tool/resource invocation emits one JSON line — `{ts, user, jira_account_id, tool_or_resource, args_hash, repo_id, result_summary, latency_ms, correlation_id}`. In shared mode shipped to SIEM; in laptop mode written to `~/.local/state/ai-architect/audit.jsonl`.

### 9.2 Tools and resources surface

**Resources** (`resources/list`, `resources/read`):

- URI scheme: `arch://<repo_id>/<path>` for any tracked markdown file.
- Returns markdown verbatim with front-matter preserved.
- Binary file types are not served — MCP indexes only markdown sources (Solution Arch + NFR catalog). EA Word/PPT are out of scope (architect attaches them to the harness directly).
- Listing is per-repo and filterable by glob.

**Tools:**

| Tool | Returns |
|---|---|
| `search_docs(query, repos?, doc_type?, level?, top_k?)` | List of `{id, repo, path, anchor, score, snippet}` |
| `get_doc(uri)` | `{front_matter, body_markdown, anchors}` |
| `list_templates(level?)` / `get_template(level, artifact)` | Template body + JSON Schema + outline |
| `validate_doc(uri)` | `{ok, errors: [{kind, location, message}]}` |
| `list_nfrs(filter)` / `get_nfr(id)` | NFR records as parsed front-matter + body |
| `find_relevant_nfrs(uri)` | Top-k NFRs by hybrid match against the doc |
| `find_related_docs(uri_or_text, top_k?)` | Same shape as `search_docs` |
| `get_issue(id)` / `search_issues(jql)` / `list_review_tickets(doc_uri)` | Jira read |
| `create_review_ticket / transition_review_ticket / link_doc_to_issue / comment_on_issue` | Jira write (audited, user-PAT) |

**Content-shaping rules** (codify the no-LLM-in-MCP constraint):

1. **Heading-aware chunks with stable anchors** — every chunk has an anchor `path#heading-slug`.
2. **Front-matter intact** — never stripped.
3. **No server-side summarization** — raw markdown only.
4. **Citation-ready hits** — `{id, repo, path, anchor, score, snippet}` on every search result.

### 9.3 SCM adapter

Interface (`scm/base.py`):

```python
class SCMAdapter(Protocol):
    name: str  # "bitbucket-dc" | "github"

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent
    def list_changed_paths(self, repo_id: str, before: str, after: str) -> list[ChangedPath]
    def fetch_paths(self, repo_id: str, ref: str, paths: list[str]) -> dict[str, bytes]
    def post_pr_comment(self, repo_id: str, pr_id: str, body: str) -> None  # Phase 1.5
```

| Concern | `BitbucketDCAdapter` | `GitHubAdapter` |
|---|---|---|
| Webhook signature header | `X-Hub-Signature` (HMAC-SHA256, BB Server ≥ 7.0) | `X-Hub-Signature-256` (HMAC-SHA256) |
| Webhook event | `repo:refs_changed` | `push` |
| Repo identifier | `<project>/<repo>` | `<owner>/<repo>` |
| Read auth | HTTP token, read-only technical account | HTTP token, read-only technical account (or GitHub App installation token) |
| Content fetch | `/rest/api/1.0/projects/.../raw/...` | `/repos/{owner}/{repo}/contents/...` |

**No write to repo content.** Architects mutate content via their normal git client. PR-comment writes are the only optional outbound op (Phase 1.5).

### 9.4 Jira adapter

```python
class IssueTracker(Protocol):
    def get_issue(self, id: str, *, user_pat: str) -> Issue
    def search(self, query: str, *, user_pat: str) -> list[Issue]
    def create(self, ..., *, user_pat: str) -> Issue
    def transition(self, ..., *, user_pat: str) -> None
    def link(self, ..., *, user_pat: str) -> None
    def comment(self, ..., *, user_pat: str) -> None
```

`JiraTracker` reads `X-Jira-Token` from the request, calls Jira REST with that PAT, never persists it. Works identically against Atlassian Cloud and Jira Data Center because both accept PAT bearer auth on the v2 / v3 REST API.

**Future-swap option:** the official Atlassian Remote MCP server can replace `JiraTracker` for Cloud-only deployments. Phase 1 keeps our adapter for unified audit and DC compatibility.

### 9.5 Indexing pipeline

Two trigger modes:

- **Shared mode:** SCM webhook hits `POST /webhook/<scm_host>`. Adapter verifies signature, then `refresh.py` runs.
- **Laptop mode:** no public webhook. `refresh.py` runs on a configurable interval (default 5 minutes) and on demand via the `refresh_index` MCP tool. Architects can also trigger it from their harness as part of a skill run.

Pipeline (after the trigger):

1. `refresh.py` resolves changed paths via the SCM adapter's `list_changed_paths` (shared) or by polling the latest commit per repo (laptop). Fetches new content via `fetch_paths`.
2. `chunker.py` splits markdown by heading hierarchy with overlap; preserves front-matter as metadata. Only markdown files are indexed; other file types are skipped.
3. `embedder.py` (`all-MiniLM-L6-v2`) embeds chunks **locally** — no chunk leaves the network.
4. `store.py` upserts into SQLite: `chunks` (FTS5) + `chunks_vec` (`sqlite-vec` virtual table). One DB file per environment, backed up to corporate object store in shared mode; backed up by the architect in laptop mode.
5. Search combines BM25 + vector cosine via reciprocal rank fusion (k = 60).

### 9.6 Configuration

**Shared mode** (Helm-deployed, OIDC, vault):

```yaml
mcp:
  bind: 0.0.0.0:8080
  auth: oidc
  oidc:
    issuer: https://idp.corp.example.com
    audience: ai-architect-mcp

scm_credentials:
  bitbucket-dc:
    base_url: https://bitbucket.corp.example.com
    token_ref: vault://kv/ai-architect/bb-dc/svc-token
  github:
    base_url: https://github.corp.example.com
    token_ref: vault://kv/ai-architect/github/svc-token

issue_tracker:
  type: jira
  base_url: https://jira.corp.example.com
  default:
    project_key: ARCH
    issue_type: "Architecture Review"
    transitions: { to_review: "Submit for Review", to_approved: "Approve", to_rejected: "Reject" }
    link_type: "Relates"
  overrides:
    solution-payments-v2:
      project_key: PAY
      issue_type: Task
      transitions: { to_review: "In Review", to_approved: "Done", to_rejected: "Won't Do" }

content_repos:
  - id: solution-payments-v2
    scm: bitbucket-dc
    repo: ARCH/solution-payments-v2-arch
    webhook_secret_ref: vault://kv/ai-architect/bb-dc/webhook-payments
    kind: solution
  - id: nfr-catalog
    scm: bitbucket-dc
    repo: ARCH/nfr-catalog
    webhook_secret_ref: vault://kv/ai-architect/bb-dc/webhook-nfr
    kind: nfr

index:
  embedder: sentence-transformers/all-MiniLM-L6-v2
  fusion: { method: rrf, k: 60 }
  db_path: /var/lib/ai-architect/index.sqlite
```

**Laptop mode** (single-architect, local files, no vault, no OIDC):

```yaml
mcp:
  bind: 127.0.0.1:8765
  auth: disabled                   # or local-bearer + token_file

scm_credentials:
  bitbucket-dc:
    base_url: https://bitbucket.corp.example.com
    token_env: AIA_BB_TOKEN
  github:
    base_url: https://api.github.com
    token_env: AIA_GH_TOKEN

issue_tracker:
  type: jira
  base_url: https://jira.corp.example.com   # or your-tenant.atlassian.net
  default:
    project_key: ARCH
    issue_type: "Architecture Review"
    transitions: { to_review: "Submit for Review", to_approved: "Approve", to_rejected: "Reject" }
    link_type: "Relates"

content_repos:
  - id: solution-payments-v2
    scm: bitbucket-dc
    repo: ARCH/solution-payments-v2-arch
    kind: solution
  - id: nfr-catalog
    scm: bitbucket-dc
    repo: ARCH/nfr-catalog
    kind: nfr

index:
  embedder: sentence-transformers/all-MiniLM-L6-v2
  fusion: { method: rrf, k: 60 }
  db_path: ~/.local/share/ai-architect/index.sqlite

refresh:
  mode: poll                       # poll | webhook
  interval_seconds: 300
```

## 10. Enterprise Architecture handling (harness-side)

EA materials (vision decks, target-architecture Word docs, strategy slides) live wherever the EA team already keeps them — typically corporate fileshares, SharePoint, or local drives. They are **not** committed to git, **not** indexed by MCP, and **not** served via `arch://` resources.

When an architect needs EA context for a task, they attach the relevant `.docx` / `.pptx` / `.pdf` directly into their harness — Claude Code, Copilot CLI, and Gemini Code Assist all support local file attachment as part of the prompt context. The harness then has the EA content available for the duration of that conversation; the LLM (in the harness) reads it and reasons about alignment.

The `align-with-ea` skill therefore works like this:

1. The architect invokes the skill against an HLD/LLD with the relevant EA document(s) attached to the harness.
2. The skill calls MCP tools (`get_doc`, `find_relevant_nfrs`) to gather the solution-side context.
3. The skill instructs the harness to compare the attached EA content against the solution doc and emit a deviation report.
4. Optionally, the skill calls `link_doc_to_issue` to record the alignment review in Jira.

This keeps the no-LLM-in-MCP rule clean (all reasoning is harness-side), avoids replicating the EA team's source of truth, and removes an entire ingest subsystem from Phase 1.

## 11. Skills (Phase 1 set)

Each skill is markdown with front-matter; all skills call the MCP server via the configured remote MCP connection. Skills work identically in Claude Code, GitHub Copilot CLI, and Gemini Code Assist.

- **`new-solution`** — Bootstraps a new solution-arch repo: clones a content-repo template, scaffolds `hld.md`/`lld.md`/`impl/` from templates with placeholder substitution, writes initial PlantUML stubs, creates the first Jira epic via `create_review_ticket`. Validates at the end with `validate_doc`.
- **`review-doc`** — Runs `validate_doc`, fetches related docs/NFRs, summarizes gaps and inconsistencies, optionally creates a review ticket.
- **`generate-section`** — Fills a single template section. Pulls relevant context via `search_docs` + `find_relevant_nfrs`. Refuses to alter outline/front-matter.
- **`find-related`** — Surfaces related docs, NFRs, and issues for a given file or selection.
- **`update-status`** — Drives the draft → review → approved transition. Creates the Jira review ticket if missing, updates front-matter `status`, links commit hashes to the Jira ticket.
- **`align-with-ea`** — Architect attaches EA target-architecture docs to the harness; the skill pulls the solution doc via MCP and asks the harness to compare them, producing a deviation and missing-alignment report. Optionally records the review in Jira via `link_doc_to_issue`.

Skills are distributed by adding the tools repo as a Claude Code plugin source initially. Phase 1.5 packages them as a `plugin.json` for marketplace distribution.

## 12. Sane defaults plus optional enterprise hardening

A(I) am Architect is an OSS project with no built-in corporate dependencies. Laptop mode runs out of the box; enterprise teams opt into hardening as needed.

**OSS / laptop defaults:**

- Loopback bind, `auth: disabled` or `local-bearer`, file-based audit log at `~/.local/state/ai-architect/audit.jsonl`, env-var or `~/.config/ai-architect/secrets.yaml` (file-mode 600) for credentials. No vault, no SIEM, no IdP required.

**Enterprise hardening (opt-in, shared mode):**

- OIDC end-to-end via the corporate IdP. SCM technical-account tokens, webhook secrets, OIDC client secrets in vault via External Secrets Operator. Audit log shipped to SIEM. No secrets in the tools repo in either mode.

**Constants across modes:**

- **No content egress:** embeddings generated locally; LLM calls happen only in the architect's harness.
- **Jira PATs** are never persisted on MCP. Forwarded per-call, dropped at end of request. Logging filters strip `X-Jira-Token` from any incidental capture.
- **Repo access:** read-only technical account at the SCM; MCP never writes content.
- **Immutable history:** all docs are git-versioned; status transitions are commits, reviews are Jira tickets.
- **PII:** templates and schemas forbid free-form PII fields; `validate_doc` flags suspicious patterns (emails, national IDs) in front-matter.
- **EA content boundary:** EA documents never enter MCP. The architect chooses what to attach to the harness, so EA confidentiality stays under existing fileshare/DLP controls.

## 13. Deployment modes

### 13.1 Laptop mode (Phase 1 v0)

The first deployable target. Lets a single architect run the full stack on macOS/Linux without infrastructure dependencies.

- Distribution: `pipx install ai-architect-mcp` or `uvx ai-architect-mcp` plus a one-line config-init command that scaffolds `~/.config/ai-architect/config.yaml` and `~/.config/ai-architect/secrets.yaml` (mode 600).
- Server: bound to `127.0.0.1:8765`, `auth: disabled` (loopback-only) or `auth: local-bearer` for paranoid setups.
- Storage: SQLite index at `~/.local/share/ai-architect/index.sqlite`. Architect is responsible for backup (e.g. corporate Time Machine).
- Reindex: polling (`refresh.mode: poll`, default 5 min) or on-demand via the `refresh_index` MCP tool. No webhooks.
- Audit: file-based `~/.local/state/ai-architect/audit.jsonl`.
- Harness wiring: the architect adds the local MCP endpoint to Claude Code (`~/.config/claude-code/mcp.json`), Copilot CLI, or Gemini Code Assist — same MCP surface, one config line.
- No vault, no OIDC, no Helm chart, no Kubernetes.

### 13.2 Shared hosted mode (`deploy/helm/ai-architect-mcp/`, Phase 1 v1)

Once the laptop workflow is validated, the same MCP server is deployed to internal Kubernetes for multi-architect use.

- One Deployment, one replica (single SQLite writer); ingress with TLS terminated upstream.
- ConfigMap holds `config.yaml` (content repos, SCM hosts, Jira defaults).
- Secrets sourced via External Secrets Operator from corporate vault — no secret literals in the chart.
- PersistentVolumeClaim (RWO) for the SQLite index DB; nightly backup `Job` to corporate object store.
- One-shot full reindex `Job` as a `helm post-install` / `post-upgrade` hook.
- SCM webhooks become viable (public ingress) — `refresh.mode: webhook`.
- Liveness `/healthz`; readiness `/readyz` checks index DB readability and outbound Jira reachability with a benign `myself` ping using the running pod's identity.
- Optional `ServiceMonitor` for Prometheus operator: `mcp_tool_invocations_total`, `mcp_index_age_seconds`, `mcp_search_latency_seconds`.
- HPA off in Phase 1.

The Python codebase is identical between modes — the only differences are config (`auth`, `bind`, `db_path`, `refresh.mode`) and what's around it (Helm vs pipx, vault vs file). No mode-specific branches in core logic.

## 14. Phasing

**Phase 1 v0 — Laptop MVP (target: ~3–4 weeks):**

1. Bootstrap `ai-architect-tools` repo (skeleton, CI, PlantUML render, schema lint).
2. Author solution templates (HLD/LLD/Impl/ADR) + JSON schemas + outline files.
3. Python MCP server core: read tools (`search_docs`, `get_doc`, `list_templates`, `get_template`, `validate_doc`, `list_nfrs`, `get_nfr`, `find_related_docs`, `find_relevant_nfrs`), hybrid index, file-based audit log. `auth: disabled` mode only.
4. Implement `SCMAdapter` for Bitbucket DC + GitHub with polling-based refresh.
5. Bootstrap `nfr-catalog` repo with FURPS+ structure and 10 starter NFRs.
6. Phase 1 skills (`new-solution`, `review-doc`, `generate-section`, `find-related`, `update-status`, `align-with-ea`) wired against the local MCP.
7. Jira read + write tools (`get_issue`, `search_issues`, `create_review_ticket`, `transition_review_ticket`, `link_doc_to_issue`, `comment_on_issue`) with user-PAT pass-through.
8. `pipx`/`uvx` packaging + `ai-architect init` config-scaffold command.
9. Self-pilot: one architect runs the full flow locally end-to-end against a real solution-arch repo.

**Phase 1 v1 — Shared hosted (target: ~3–6 weeks after v0):**

10. `auth: oidc` mode + JWKS verification; SIEM-shipping audit log.
11. `refresh.mode: webhook` path, signature verification, replay rejection.
12. `deploy/helm/ai-architect-mcp/` chart, External Secrets Operator integration, PVC + nightly backup `Job`.
13. Pilot with one solution architecture team end-to-end (multiple architects).

**Phase 1.5:** package skills as a Claude Code plugin (`plugin.json`), add ADR template, polish, PR-comment write path.

**Phase 2 (deferred):** hosted UI for non-CLI users, additional issue trackers (ADO, Linear), architecture review board workflow, SAML, fine-grained RBAC per-repo, on-prem index replication, optional swap to Atlassian Remote MCP for Cloud-only deployments.

## 15. Critical files (Phase 1)

- `mcp_server/src/ai_architect_mcp/server.py` — MCP entrypoint, tool + resource registration, transport.
- `mcp_server/src/ai_architect_mcp/auth.py` — `disabled` / `local-bearer` / `oidc` mode dispatch.
- `mcp_server/src/ai_architect_mcp/config.py` — config loader + schema (laptop and shared variants).
- `mcp_server/src/ai_architect_mcp/index/{embedder,chunker,store,refresh}.py` — hybrid index, polling + webhook refresh.
- `mcp_server/src/ai_architect_mcp/scm/{base,bitbucket_dc,github}.py` — SCM adapter.
- `mcp_server/src/ai_architect_mcp/issues/jira.py` — Jira adapter with user-PAT pass-through.
- `mcp_server/src/ai_architect_mcp/docs/validator.py` — schema + outline validation.
- `mcp_server/src/ai_architect_mcp/resources.py` — `arch://` URI resolver.
- `templates/solution/{hld,lld,impl,adr}.md` + matching `schemas/solution/*.json` + `*.outline.yaml`.
- `skills/{new-solution,review-doc,generate-section,find-related,update-status,align-with-ea}/SKILL.md`.
- `deploy/helm/ai-architect-mcp/` — Helm chart (Phase 1 v1).
- `ci/{plantuml-render.sh,schema-lint.sh}`.
- `nfr-catalog/<furps-categories>/...` + `nfr-catalog/schemas/nfr.json`.

## 16. Verification

### 16.1 Component tests

- **Schemas:** `mcp_server/tests/test_validator.py` — valid + invalid front-matter and outline cases for every template.
- **Index:** integration test seeds a fixture content repo, indexes it, asserts `search_docs("payments retry policy")` retrieves the correct fixture chunk above noise; both BM25-only and vector-only fallback modes asserted.
- **SCM polling refresh:** `tests/test_scm_poll_refresh.py` — recorded fixtures advance through commits; only changed paths reindex; markdown-only filter holds.
- **SCM webhooks (v1):** `tests/test_scm_bitbucket_webhook.py` and `tests/test_scm_github_webhook.py` — known signature fixtures, replay rejection, malformed payload rejection.
- **SCM fetch:** `tests/test_scm_fetch_roundtrip.py` — recorded-fixture content fetches for both adapters.
- **Jira PAT pass-through:** `tests/test_jira_pat_passthrough.py` — MCP forwards `X-Jira-Token`, never logs it, drops it after the call. Audit row contains the user and `jira_account_id`, never the PAT.
- **Auth modes:** `tests/test_auth_modes.py` — `disabled` accepts only loopback; `local-bearer` accepts the configured token; `oidc` verifies against mocked JWKS.

### 16.2 End-to-end pilot acceptance

**v0 (laptop):**

1. Architect installs the MCP via `pipx install ai-architect-mcp`, runs `ai-architect init`, edits the generated config, and points Claude Code at `http://127.0.0.1:8765`.
2. Architect runs `claude /new-solution payments-v2`. Skill scaffolds the `solution-payments-v2-arch` content repo from templates, creates a Jira epic and initial review ticket via the architect's PAT.
3. `claude /generate-section hld.md "Quality Attributes"` — generated content references real NFR ids fetched from MCP.
4. Architect attaches the EA target-architecture `.pptx` to the Claude Code session. `claude /align-with-ea hld.md` produces a deviation report comparing the attached EA content against the solution HLD.
5. `claude /review-doc hld.md` returns zero validation errors and surfaces 3 relevant solution-arch docs and NFRs.
6. `claude /update-status hld.md review` transitions the Jira review ticket via the user's PAT; reviewer approves in Jira; `claude /update-status hld.md approved` flips front-matter and commits.
7. PlantUML diagrams render correctly in the Bitbucket DC pull-request preview.
8. `~/.local/state/ai-architect/audit.jsonl` contains rows for every MCP tool call and Jira write, each tied to the architect's local user and Jira account id; no row contains a PAT.

**v1 (shared hosted):** same flow, but MCP is the Helm-deployed instance, auth is OIDC, audit lands in SIEM, and reindex is webhook-driven.

## 17. Out of scope / explicitly deferred

The following are *not* part of Phase 1 and are tracked for future refinement:

- EA documents are out of MCP scope entirely. EA materials are attached to the harness ad-hoc by the architect; MCP does not store, convert, or index them.
- Authorization model beyond "loopback (laptop) or OIDC-authenticated read all repos (shared)" (per-repo / per-team RBAC is Phase 2).
- Choice of pilot solution (to be picked at kickoff).
- Solution-repo provisioning automation via SCM API (Phase 1 assumes the architect creates the repo manually first; `new-solution` clones the skeleton).
- Schema versioning / migration tooling when a template's JSON Schema changes (Phase 1 ships v1.0; later migration handled with a `schema_version` bump and a one-time migration skill).
- PlantUML render mechanism in CI (default: official PlantUML JAR in a Docker image; pinned in `ci/plantuml-render.sh`).
- Concurrent-edit advisory locking — Phase 1 relies on git merge.
- Phase 1 skill distribution as a Claude Code plugin (`plugin.json`) — deferred to Phase 1.5.

## 18. Project metadata

- **Repository:** <https://github.com/sepanniemi/ai-am-architect>
- **License:** Apache-2.0 (`LICENSE` at repo root)
- **Required repo files at v0:** `README.md`, `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`.
- **Documentation:** this design lives at `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md`; the original brainstorm at `docs/plan.md`. The implementation plan (next step) will live alongside in `docs/superpowers/plans/`.
- **Examples:** `examples/` will hold a sample solution-arch repo (`examples/solution-payments-v2-arch/`) so contributors can run the skills against a known-good corpus.
- **Release engineering:** GitHub Actions for CI (lint, test, schema validation, PlantUML render). Container image published to GitHub Container Registry. Python package published to PyPI as `ai-architect-mcp`.
