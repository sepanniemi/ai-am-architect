# AI-Architect — System Design (Phase 1, Definite)

**Status:** approved 2026-04-25
**Supersedes:** the "Open / Deferred for Phase 1 Kickoff" section of `docs/plan.md` and refines `docs/plan.md` decision #8.
**Source brainstorm:** `docs/plan.md` plus the 2026-04-25 refinement dialog.

## 1. Context

Enterprise needs an architecture documentation system that:

- Follows agile modeling principles and the C4 model.
- Separates Enterprise Architecture (vision/strategy/target arch — Word/PPT permitted) from Solution Architecture (HLD/LLD/Impl — markdown-native).
- Stores everything in git, with templates whose schemas agents must obey.
- Is operated by AI agents and skills running in the architect's harness (Claude Code, GitHub Copilot CLI, Gemini Code Assist), backed by a central MCP server that indexes the content and exposes templates, NFRs, and Jira workflows.
- Meets strict enterprise compliance (auditability, no doc/embedding egress, SSO, scoped credentials).

Phase 1 ships a working architect workflow on Claude Code with parity for any MCP-capable harness. Phase 2 wraps it in a hosted product for non-CLI users. The MCP boundary, storage layout, and schemas are designed to be reusable in both phases.

## 2. Goals and non-goals

**Goals:**

- Markdown-native Solution Architecture authored against strict templates with JSON-Schema-validated front-matter and required-heading outlines.
- A Python MCP server that exposes docs, templates, NFRs, and Jira tools to any harness — deterministic, auditable, no LLM calls inside MCP.
- Hybrid keyword + semantic search across content repos, fully local.
- Bidirectional Jira integration for review tickets, gated by per-user PATs.
- Bitbucket Data Center as primary SCM with GitHub coexistence via a clean adapter.

**Non-goals (Phase 1):**

- Hosted UI for non-CLI users (Phase 2).
- Issue trackers other than Jira (Azure DevOps and Linear are interface-ready).
- Server-side LLM features (summarization, classification, generation) — those belong in the harness.
- Confluence, ADO, Linear ingest. Multi-language EA OCR.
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
| 8 | EA Word/PPT ingest | **On-the-fly via Microsoft `markitdown` inside the MCP indexer; cached by `(repo, path, sha256)`. No CI in EA repos.** |
| 9 | Issue tracker | Jira full bidirectional via `IssueTracker` adapter |
| 10 | MCP deployment | Shared hosted (HTTP/SSE) with OIDC, central audit, webhook reindex |
| 11 | Git host | **Bitbucket Data Center primary; GitHub also supported via `SCMAdapter`. One read-only technical-account HTTP token per host.** |
| 12 | Hosting target | **Internal Kubernetes via Helm chart (`deploy/helm/`)** |
| 13 | Embedding model | **`sentence-transformers/all-MiniLM-L6-v2`, local CPU only** |
| 14 | Jira config | **Per-content-repo override of `{project_key, issue_type, transitions, link_type}` with a global default. User-PAT pass-through (no Jira service account).** |

## 4. Hard constraint — MCP performs no LLM calls

The MCP server is a deterministic data plane. It indexes, retrieves, and validates. All LLM reasoning happens in the architect's harness.

- Local sentence-transformers encoders are allowed — they are not LLMs (no text generation, no external calls, CPU-only).
- `markitdown` runs in default local mode with no LLM client configured — no captioning, no OCR.
- Search responses are raw markdown chunks with metadata, never server-summarized.
- If a future feature implies "MCP generates text," it goes into a skill instead.

## 5. High-level architecture (C4 Context)

```plantuml
@startuml
!include <C4/C4_Context>
title AI-Architect — System Context

Person(architect, "Architect", "Enterprise / Solution architect")
Person(reviewer, "Reviewer", "Approves docs via Jira tickets")
Person(ea, "EA author", "Authors EA in Word / PPT")

System_Boundary(aim, "AI-Architect") {
  System(mcp, "MCP Server", "Python; indexes docs, templates, NFRs; SCM + Jira adapters")
  System(skills, "Harness Skills + Agents", "Distributed via tools repo / plugin")
  SystemDb(toolrepo, "Tools repo", "Templates, JSON schemas, skills, MCP server")
  SystemDb(contentrepos, "Content repos", "Enterprise arch, Solution arch (1..N), NFR catalog")
}

System_Ext(jira, "Jira (Cloud or DC)", "Reviews, work items")
System_Ext(scm_bb, "Bitbucket Data Center", "Primary git host")
System_Ext(scm_gh, "GitHub", "Secondary git host")
System_Ext(idp, "Corporate IdP", "OIDC")

Rel(architect, skills, "invokes via Claude Code / Copilot CLI / Gemini Code Assist")
Rel(skills, mcp, "MCP over HTTPS + OIDC; user-PAT in X-Jira-Token")
Rel(mcp, contentrepos, "read via technical-account token")
Rel(mcp, toolrepo, "load templates + schemas")
Rel(mcp, jira, "read + write on user's behalf using forwarded PAT")
Rel(scm_bb, mcp, "webhook: refs_changed -> reindex")
Rel(scm_gh, mcp, "webhook: push -> reindex")
Rel(ea, contentrepos, "commits .docx/.pptx unchanged")
Rel(reviewer, jira, "approves review ticket")
Rel(architect, idp, "SSO")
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
│   │   ├── ingest/
│   │   │   └── markitdown_converter.py
│   │   ├── resources.py           # arch:// URI resolver
│   │   └── tools.py               # MCP tool definitions
│   └── tests/
├── templates/
│   ├── enterprise/                # vision.md, strategy.md, target-arch.md
│   └── solution/
│       ├── hld.md                 # C4 Context level
│       ├── lld.md                 # C4 Container level
│       ├── impl.md                # C4 Component level
│       └── adr.md                 # architecture decision record
├── schemas/
│   ├── enterprise/...json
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
enterprise-arch/                   # 1 repo, EA-team owned, NO CI for ingest
├── vision-2027/
│   ├── vision.docx                # source of truth, untouched in git
│   └── assets/                    # any embedded images
├── strategy-cloud-2026/
│   └── strategy.pptx
└── target-architectures/
    └── payments-target/...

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

The MCP server takes `config.yaml` listing content repos, SCM type, technical-account token reference, and webhook secret reference per repo.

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

- **Transport:** HTTP + Server-Sent Events (MCP "Streamable HTTP" / SSE), TLS terminated at ingress.
- **MCP auth:** OIDC bearer tokens issued by the corporate IdP. `auth.py` verifies issuer, audience, signature; extracts the OIDC user identity used for audit and authorization. (Jira-side attribution is resolved separately from the user PAT via Jira's `myself` endpoint — see below.)
- **Jira auth:** user-PAT pass-through. Harness sends `X-Jira-Token: <user-pat>` alongside the OIDC bearer. MCP forwards the PAT to Jira on the user's behalf, never logs it, never stores it. The audit row records `oidc_user` and the `jira_account_id` resolved via `myself`, never the PAT.
- **SCM auth:** one HTTP token per SCM host, bound to a read-only technical account, fetched from vault via External Secrets Operator at pod start.
- **Audit:** every tool/resource invocation emits one JSON line — `{ts, user, jira_account_id, tool_or_resource, args_hash, repo_id, result_summary, latency_ms, correlation_id}` — shipped to SIEM.

### 9.2 Tools and resources surface

**Resources** (`resources/list`, `resources/read`):

- URI scheme: `arch://<repo_id>/<path>` for any tracked file.
- Returns markdown — for `.docx | .pptx | .pdf | .xlsx` paths, MCP transparently returns the markitdown-converted markdown from cache.
- Front-matter is preserved verbatim.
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

1. SCM webhook hits `POST /webhook/<scm_host>`. Adapter verifies signature.
2. `refresh.py` resolves changed paths via `list_changed_paths`, fetches new content via `fetch_paths`.
3. For `.docx | .pptx | .pdf | .xlsx`, `markitdown_converter` produces markdown. Cache key `(repo_id, path, sha256(content))` short-circuits re-conversion when the binary is unchanged.
4. `chunker.py` splits markdown by heading hierarchy with overlap; preserves front-matter as metadata.
5. `embedder.py` (`all-MiniLM-L6-v2`) embeds chunks **locally** — no chunk leaves the network.
6. `store.py` upserts into SQLite: `chunks` (FTS5) + `chunks_vec` (`sqlite-vec` virtual table). One DB file per environment, backed up to corporate object store.
7. Search combines BM25 + vector cosine via reciprocal rank fusion (k = 60).

### 9.6 Configuration

```yaml
mcp:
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
  - id: enterprise-arch
    scm: github
    repo: corp-arch/enterprise-arch
    webhook_secret_ref: vault://kv/ai-architect/github/webhook-ea
    kind: ea

index:
  embedder: sentence-transformers/all-MiniLM-L6-v2
  fusion: { method: rrf, k: 60 }
  db_path: /var/lib/ai-architect/index.sqlite
```

## 10. EA Word/PPT ingest (markitdown on-the-fly)

- `mcp_server/src/ai_architect_mcp/ingest/markitdown_converter.py` wraps `markitdown.MarkItDown()` with **no LLM client** — default local-only mode.
- Triggered by `refresh.py` for `.docx | .pptx | .pdf | .xlsx` paths.
- Cached in the index DB, key = `(repo_id, path, sha256(content))`. Updating the binary invalidates the cache automatically.
- `resources/read arch://<repo>/<binary_path>` returns the cached markdown — harnesses don't need to know the source was a Word doc.
- A small front-matter shim is generated on top of converted EA docs to give them a stable `id`, `owner`, `schema_version` (extracted from a sidecar `.meta.yaml` if present, otherwise minimum defaults).
- Image OCR is **off** in Phase 1; can be added later behind a config flag.

EA repos require **zero CI changes**. The previously-planned `enterprise-arch/.github/workflows/ingest.yml` is removed.

## 11. Skills (Phase 1 set)

Each skill is markdown with front-matter; all skills call the MCP server via the configured remote MCP connection. Skills work identically in Claude Code, GitHub Copilot CLI, and Gemini Code Assist.

- **`new-solution`** — Bootstraps a new solution-arch repo: clones a content-repo template, scaffolds `hld.md`/`lld.md`/`impl/` from templates with placeholder substitution, writes initial PlantUML stubs, creates the first Jira epic via `create_review_ticket`. Validates at the end with `validate_doc`.
- **`review-doc`** — Runs `validate_doc`, fetches related docs/NFRs, summarizes gaps and inconsistencies, optionally creates a review ticket.
- **`generate-section`** — Fills a single template section. Pulls relevant context via `search_docs` + `find_relevant_nfrs`. Refuses to alter outline/front-matter.
- **`find-related`** — Surfaces related docs, NFRs, and issues for a given file or selection.
- **`update-status`** — Drives the draft → review → approved transition. Creates the Jira review ticket if missing, updates front-matter `status`, links commit hashes to the Jira ticket.
- **`align-with-ea`** — Diffs the solution arch against EA target-architecture docs; reports deviations and missing alignment links.

Skills are distributed by adding the tools repo as a Claude Code plugin source initially. Phase 1.5 packages them as a `plugin.json` for marketplace distribution.

## 12. Compliance and audit posture

- **No content egress:** embeddings generated locally; markitdown runs locally with no LLM client; LLM calls are made by the architect's harness (the org-approved AI usage path).
- **Identity:** OIDC end-to-end. Audit log links every MCP tool call and Jira write to a real user.
- **Secrets:** SCM technical-account tokens, webhook secrets, OIDC client secrets in vault, sourced via External Secrets Operator. No secrets in the tools repo.
- **Jira PATs:** never persisted on MCP. Forwarded per-call, dropped at end of request. Logging filters strip `X-Jira-Token` from any incidental capture.
- **Repo access:** read-only technical account at the SCM; MCP never writes content.
- **Immutable history:** all docs are git-versioned; status transitions are commits, reviews are Jira tickets.
- **PII:** templates and schemas forbid free-form PII fields; `validate_doc` flags suspicious patterns (emails, national IDs) in front-matter.

## 13. Helm deployment (`deploy/helm/ai-architect-mcp/`)

- One Deployment, one replica in Phase 1 (single SQLite writer); ingress with TLS terminated upstream.
- ConfigMap holds `config.yaml` (content repos, SCM hosts, Jira defaults).
- Secrets sourced via External Secrets Operator from corporate vault — no secret literals in the chart.
- PersistentVolumeClaim (RWO) for the SQLite index DB; nightly backup `Job` to corporate object store.
- One-shot full reindex `Job` as a `helm post-install` / `post-upgrade` hook.
- Liveness `/healthz`; readiness `/readyz` checks index DB readability and outbound Jira reachability with a benign `myself` ping using the running pod's identity.
- Optional `ServiceMonitor` for Prometheus operator: `mcp_tool_invocations_total`, `mcp_index_age_seconds`, `mcp_search_latency_seconds`.
- HPA off in Phase 1.

## 14. Phasing

**Phase 1 (~6–10 weeks of focused work):**

1. Bootstrap `ai-architect-tools` repo (skeleton, CI, PlantUML render, schema lint).
2. Author solution templates (HLD/LLD/Impl/ADR) + JSON schemas + outline files.
3. Stand up Python MCP server with read tools (search/get/list/validate) + Jira read tools (user-PAT pass-through from day one — applies to both reads and writes), hybrid index, OIDC, audit log. Deploy to internal Kubernetes via Helm.
4. Implement `SCMAdapter` for Bitbucket DC + GitHub; wire webhook reindex.
5. Implement markitdown ingest path; verify on `.docx` + `.pptx` fixtures.
6. Bootstrap `nfr-catalog` repo with FURPS+ structure and 10 starter NFRs.
7. Add Phase 1 skills (`new-solution`, `review-doc`, `generate-section`, `find-related`, `update-status`, `align-with-ea`).
8. Layer in Jira write tools (`create_review_ticket`, `transition`, `link`, `comment`) once read path + audit are stable.
9. Pilot with one solution architecture team end-to-end.

**Phase 1.5:** package skills as a Claude Code plugin (`plugin.json`), add ADR template, polish, PR-comment write path.

**Phase 2 (deferred):** hosted UI for non-CLI users, additional issue trackers (ADO, Linear), more EA templates with strict schemas, architecture review board workflow, SAML, fine-grained RBAC per-repo, on-prem index replication, optional swap to Atlassian Remote MCP for Cloud-only deployments.

## 15. Critical files (Phase 1)

- `mcp_server/src/ai_architect_mcp/server.py` — MCP entrypoint, tool + resource registration, transport.
- `mcp_server/src/ai_architect_mcp/index/{embedder,chunker,store,refresh}.py` — hybrid index.
- `mcp_server/src/ai_architect_mcp/scm/{base,bitbucket_dc,github}.py` — SCM adapter.
- `mcp_server/src/ai_architect_mcp/issues/jira.py` — Jira adapter with user-PAT pass-through.
- `mcp_server/src/ai_architect_mcp/ingest/markitdown_converter.py` — on-the-fly EA binary conversion.
- `mcp_server/src/ai_architect_mcp/docs/validator.py` — schema + outline validation.
- `mcp_server/src/ai_architect_mcp/resources.py` — `arch://` URI resolver.
- `templates/solution/{hld,lld,impl,adr}.md` + matching `schemas/solution/*.json` + `*.outline.yaml`.
- `skills/{new-solution,review-doc,generate-section,find-related,update-status,align-with-ea}/SKILL.md`.
- `deploy/helm/ai-architect-mcp/` — Helm chart.
- `ci/{plantuml-render.sh,schema-lint.sh}`.
- `nfr-catalog/<furps-categories>/...` + `nfr-catalog/schemas/nfr.json`.

## 16. Verification

### 16.1 Component tests

- **Schemas:** `mcp_server/tests/test_validator.py` — valid + invalid front-matter and outline cases for every template.
- **Index:** integration test seeds a fixture content repo, indexes it, asserts `search_docs("payments retry policy")` retrieves the correct fixture chunk above noise; both BM25-only and vector-only fallback modes asserted.
- **SCM webhooks:** `tests/test_scm_bitbucket_webhook.py` and `tests/test_scm_github_webhook.py` — known signature fixtures, replay rejection, malformed payload rejection.
- **SCM fetch:** `tests/test_scm_fetch_roundtrip.py` — recorded-fixture content fetches for both adapters.
- **Markitdown:** `tests/test_markitdown_cache.py` — `.docx` and `.pptx` fixtures convert to expected markdown; cache key is `(repo, path, sha256)`; updating the binary invalidates the cache.
- **Resources binary→md:** `tests/test_resources_binary_to_md.py` — `resources/read arch://repo/foo.docx` returns the converted markdown.
- **Jira PAT pass-through:** `tests/test_jira_pat_passthrough.py` — MCP forwards `X-Jira-Token`, never logs it, drops it after the call. Audit row contains `oidc_user` and `jira_account_id`, never the PAT.
- **Auth:** OIDC token verification unit tests with a mocked JWKS.

### 16.2 End-to-end pilot acceptance

1. New architect runs `claude /new-solution payments-v2`.
2. Skill scaffolds the `solution-payments-v2-arch` content repo from templates, creates Jira epic, opens initial review ticket.
3. Architect runs `claude /generate-section hld.md "Quality Attributes"` — generated content references real NFR ids fetched from MCP.
4. `claude /review-doc hld.md` returns zero validation errors and surfaces 3 relevant EA target-arch docs (where source was a `.docx` converted on-the-fly).
5. `claude /update-status hld.md review` transitions the Jira review ticket via the user's PAT; reviewer approves in Jira; `claude /update-status hld.md approved` flips front-matter and commits.
6. PlantUML diagrams render correctly in Bitbucket DC pull-request preview.
7. SIEM contains audit rows for every MCP tool call and Jira write, each tied to the architect's OIDC user and Jira account id; no row contains a PAT.

## 17. Out of scope / explicitly deferred

The following are *not* part of Phase 1 and are tracked for future refinement:

- Authorization model beyond "OIDC-authenticated read all repos" (per-repo / per-team RBAC is Phase 2).
- Choice of pilot solution (to be picked at kickoff).
- Solution-repo provisioning automation via SCM API (Phase 1 assumes the architect creates the repo manually first; `new-solution` clones the skeleton).
- Schema versioning / migration tooling when a template's JSON Schema changes (Phase 1 ships v1.0; later migration handled with a `schema_version` bump and a one-time migration skill).
- PlantUML render mechanism in CI (default: official PlantUML JAR in a Docker image; pinned in `ci/plantuml-render.sh`).
- Concurrent-edit advisory locking — Phase 1 relies on git merge.
- Phase 1 skill distribution as a Claude Code plugin (`plugin.json`) — deferred to Phase 1.5.
