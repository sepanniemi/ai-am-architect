# AI-Architect: AI Agents-Based Architecture Documents Management System

## Context

Enterprise needs an architecture documentation system that:

- Follows agile modeling principles and the C4 model.
- Separates Enterprise Architecture (vision/strategy/target arch — Word/PPT permitted)
  from Solution Architecture (HLD/LLD/Impl — markdown-native).
- Stores everything in git, with templates whose schemas agents must obey.
- Is operated by AI agents and skills running in Claude Code, backed by a central MCP
  server that indexes the content and exposes templates, NFRs, and Jira workflows.
- Meets strict enterprise compliance (auditability, no doc/embedding egress,
  SSO, scoped Jira credentials).

Phase 1 ships a working architect workflow on Claude Code. Phase 2 wraps it in a
hosted product for non-Claude-Code users. The MCP boundary, storage layout, and
schemas are designed to be reusable in both phases.

## Decisions (from brainstorming dialog)

| # | Decision | Choice |
|---|---|---|
| 1 | Agent runtime | Claude Code now, hosted later |
| 2 | MCP server language | Python (FastMCP / mcp SDK) |
| 3 | Repo topology | Tools repo + 1+ configurable content repos |
| 4 | Indexing | Local sentence-transformers embeddings + SQLite FTS5 hybrid |
| 5 | NFR framework | FURPS+ |
| 6 | Template schema | YAML front-matter (JSON Schema) + ordered required Markdown headings |
| 7 | Diagrams | PlantUML with C4-PlantUML stdlib |
| 8 | EA Word/PPT ingest | Auto-convert on commit to markdown sidecar; keep original |
| 9 | Jira | Full bidirectional from day one via adapter interface |
| 10 | MCP deployment | Shared hosted (HTTP/SSE) with OIDC, central audit, webhook reindex |

## High-Level Architecture (C4 Context)

```plantuml
@startuml
!include <C4/C4_Context>
title AI-Architect — System Context

Person(architect, "Architect", "Enterprise / Solution architect")
Person(reviewer, "Reviewer", "Approves docs via Jira tickets")
Person(ea, "EA author", "Authors EA in Word / PPT")

System_Boundary(aim, "AI-Architect") {
  System(mcp, "MCP Server", "Python; indexes docs, templates, NFRs; Jira adapter")
  System(skills, "Claude Code Skills + Agents", "Distributed via tools repo / plugin")
  SystemDb(toolrepo, "Tools repo", "Templates, JSON schemas, skills, MCP server")
  SystemDb(contentrepos, "Content repos", "Enterprise arch, Solution arch (1..N), NFR catalog")
}

System_Ext(jira, "Jira", "Reviews, work items")
System_Ext(scm, "GitLab / GitHub", "Git hosting + webhooks")
System_Ext(idp, "Corporate IdP", "OIDC")

Rel(architect, skills, "invokes via Claude Code")
Rel(skills, mcp, "MCP over HTTPS + OIDC")
Rel(mcp, contentrepos, "read via deploy key")
Rel(mcp, toolrepo, "load templates + schemas")
Rel(mcp, jira, "read + write (scoped svc account)")
Rel(scm, mcp, "webhook: push -> reindex")
Rel(ea, contentrepos, "commits .docx/.pptx; CI auto-converts")
Rel(reviewer, jira, "approves review ticket")
Rel(architect, idp, "SSO")
@enduml
```

## Repository Layout

### `ai-architect-tools/` (the "tools repo")

```
ai-architect-tools/
├── mcp_server/              # Python MCP server (FastMCP)
│   ├── pyproject.toml
│   ├── src/ai_architect_mcp/
│   │   ├── server.py        # tool registration, transport
│   │   ├── auth.py          # OIDC verification
│   │   ├── audit.py         # structured audit log -> SIEM
│   │   ├── index/           # hybrid index (FTS5 + sqlite-vec)
│   │   │   ├── __init__.py
│   │   │   ├── embedder.py  # local sentence-transformers
│   │   │   ├── chunker.py   # heading-aware markdown chunker
│   │   │   ├── store.py     # SQLite store
│   │   │   └── refresh.py   # webhook-driven incremental reindex
│   │   ├── repos/           # git read adapters (deploy keys)
│   │   ├── docs/            # parse+validate markdown docs
│   │   ├── templates/       # template loader + renderer
│   │   ├── nfr/             # NFR catalog loader
│   │   ├── issues/          # IssueTracker interface + Jira impl
│   │   ├── ingest/          # docx/pptx -> markdown converters (CI helper)
│   │   └── tools.py         # MCP tool definitions
│   └── tests/
├── templates/
│   ├── enterprise/          # vision.md, strategy.md, target-arch.md
│   └── solution/
│       ├── hld.md           # C4 Context level
│       ├── lld.md           # C4 Container level
│       ├── impl.md          # C4 Component level
│       └── adr.md           # architecture decision record
├── schemas/                 # JSON Schemas, one per template
│   ├── enterprise/...json
│   └── solution/...json
├── skills/                  # Claude Code skills (markdown w/ frontmatter)
│   ├── new-solution/
│   ├── review-doc/
│   ├── generate-section/
│   ├── find-related/
│   ├── update-status/       # creates / transitions Jira review ticket
│   └── align-with-ea/
├── plugin.json              # Claude Code plugin manifest (Phase 1.5)
├── deploy/                  # Helm chart / Terraform for hosted MCP
│   ├── helm/
│   └── terraform/
└── ci/                      # PlantUML render, schema lint, test
```

### Content repos (configurable list, MCP server reads them)

```
enterprise-arch/                   # 1 repo, EA-team owned
├── vision-2027/
│   ├── original.docx              # source of truth
│   ├── converted.md               # generated by CI (pandoc)
│   └── assets/
├── strategy-cloud-2026/
│   └── original.pptx
│       converted.md
│       slides/
└── target-architectures/
    └── payments-target/...

solution-<name>-arch/              # one per solution (or per-team)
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
└── constraints/                   # design / implementation / interface / physical
    └── NFR-CONSTR-DESIGN-001.md
```

The MCP server takes a config file listing content repos, deploy keys, and refresh
mode (webhook vs poll).

## Template + Schema System

Each template is a markdown file with two enforced surfaces:

1. **YAML front-matter** validated by a JSON Schema (`schemas/<level>/<artifact>.json`).
2. **Ordered required headings** declared in a sidecar file `<template>.outline.yaml`,
   listing required H1/H2 sections, optional sections, and per-section content rules
   (e.g. "must contain at least one PlantUML block with `!include <C4/C4_Container>`").

**Example: `templates/solution/hld.md`** (excerpt)

```markdown
---
id: SOL-{{slug}}-HLD
title: "{{name}} — High-Level Design (C4 Context)"
status: draft        # enum: draft | review | approved | superseded
owner: "{{owner}}"
solution_slug: "{{slug}}"
ea_links: []         # ids of EA docs this aligns to
nfrs: []             # NFR ids referenced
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

**Sidecar `hld.outline.yaml`** declares required headings and section rules.

**Validation** is exposed via MCP tool `validate_doc(path)`, returning structured
errors (missing front-matter field, missing required heading, unknown ID format,
etc.). Skills call this before committing changes — agents get actionable feedback,
not free-form prose.

## NFR Catalog (FURPS+)

NFR file format (one file per NFR, named `NFR-<CAT>-<NNN>.md`):

```markdown
---
id: NFR-PERF-014
furps_category: Performance
furps_subcategory: Throughput     # optional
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

MCP tools: `list_nfrs(filter)`, `get_nfr(id)`, `find_relevant_nfrs(doc_id)`.
Solution architecture documents reference NFRs by id in their front-matter
(`nfrs: [NFR-PERF-014, ...]`); a CI check verifies every referenced id exists.

## MCP Server Design

### Transport & Auth

- **Transport:** HTTP + Server-Sent Events (MCP "Streamable HTTP" / SSE), TLS via
  ingress.
- **Auth:** OIDC bearer tokens issued by the corporate IdP. `auth.py` verifies
  issuer, audience, signature; extracts the user identity used for audit and Jira
  attribution (Jira ops use a service account, but the audit row records both the
  end-user and the service account).
- **Audit:** every tool invocation logged as JSON line (`tool`, `user`, `args_hash`,
  `result_summary`, `latency_ms`, `correlation_id`) and shipped to SIEM.

### Tools exposed by the MCP server

Resource-style read tools:

- `search_docs(query, repos?, doc_type?, level?, top_k?)` — hybrid search.
- `get_doc(id_or_path)` — fetch full doc (markdown).
- `list_templates(level?)` / `get_template(level, artifact)` — fetch a template + schema.
- `validate_doc(path)` — schema + outline validation.
- `list_nfrs(category?, status?, applies_to?)` / `get_nfr(id)`.
- `find_relevant_nfrs(doc_id)` — semantic match.
- `find_related_docs(doc_id_or_text, top_k?)` — semantic match across content repos.
- `get_issue(id)` / `search_issues(jql)`.
- `list_review_tickets(doc_id)`.

Bidirectional Jira write tools (Phase 1, scoped svc account, all audited):

- `create_review_ticket(doc_id, reviewers, summary?)`.
- `transition_review_ticket(issue_id, transition)`.
- `link_doc_to_issue(doc_id, issue_id, link_type)`.
- `comment_on_issue(issue_id, body)`.

### Indexing pipeline

1. Webhook from GitLab/GitHub on push hits `POST /webhook`. HMAC-verified.
2. `refresh.py` pulls the changed paths in the affected repo (sparse fetch).
3. `ingest/` converts any `.docx`/`.pptx` to `converted.md` if the EA repo CI did
   not already (idempotent fallback), extracting images to `assets/`.
4. `chunker.py` splits markdown by heading hierarchy with overlap, preserves
   front-matter as metadata.
5. `embedder.py` (sentence-transformers, e.g. `all-MiniLM-L6-v2` or a corporate-approved
   model) embeds chunks **locally** — no chunk leaves the network.
6. `store.py` upserts into SQLite: chunks table (FTS5 for keyword) + sqlite-vec virtual
   table for vector cosine similarity. One DB file per environment, backed up to
   the corporate object store.
7. Search combines BM25 (FTS5) + vector similarity with reciprocal rank fusion.

### IssueTracker adapter

```python
class IssueTracker(Protocol):
    def get_issue(self, id: str) -> Issue: ...
    def search(self, query: str) -> list[Issue]: ...
    def create(self, ...): ...
    def transition(self, ...): ...
    def link(self, ...): ...
    def comment(self, ...): ...
```

Phase 1 ships `JiraTracker`. Adapter location ready for Azure DevOps and Linear in
Phase 2. Configuration selects the active adapter per-deployment.

## EA Word/PPT Ingest Pipeline

In `enterprise-arch/`, a CI job runs on every PR/push:

- `*.docx` → `pandoc -f docx -t gfm -o converted.md --extract-media=assets/`.
- `*.pptx` → custom script (`ingest/pptx_to_md.py` using `python-pptx`) that emits
  `converted.md` with one section per slide and dumps slide images to `slides/`.
- The job commits the generated artifacts back to the PR branch (or fails if they
  drift on push to main).

The MCP server only indexes `converted.md` and front-matter, never the binary
originals. Originals stay in git for fidelity and provenance.

A small front-matter shim is generated on top of converted EA docs to give them a
stable id, owner, and `schema_version`.

## Skills (Claude Code) — Phase 1 Set

Each skill is a markdown file with frontmatter; all skills call the MCP server via
the configured remote MCP connection. Examples:

- **`new-solution`** — Bootstraps a new solution-arch repo: clones a content-repo
  template, scaffolds `hld.md`/`lld.md`/`impl/` from templates with placeholder
  substitution, writes initial PlantUML stubs, opens the first Jira epic via
  `create_review_ticket`. Validates at the end with `validate_doc`.
- **`review-doc`** — Runs `validate_doc`, fetches related docs/NFRs, summarizes
  gaps and inconsistencies, optionally creates a review ticket.
- **`generate-section`** — Fills a single template section. Pulls relevant context
  via `search_docs` + `find_relevant_nfrs`. Refuses to alter outline/front-matter.
- **`find-related`** — Surfaces related docs, NFRs, and issues for a given file or
  selection.
- **`update-status`** — Drives the draft → review → approved transition. Creates
  the Jira review ticket if missing, updates front-matter `status`, links commit
  hashes to the Jira ticket.
- **`align-with-ea`** — Diffs the solution arch against EA target-architecture
  docs; reports deviations and missing alignment links.

Skills are distributed by adding the tools repo as a Claude Code plugin source
(or by a marketplace entry once Phase 1.5 packaging lands).

## Compliance & Audit Posture

- **No content egress:** embeddings generated locally; LLM calls are made by the
  architect's own Claude Code (which is the org-approved AI usage path).
- **Identity:** OIDC end-to-end. Audit log links every MCP tool call and Jira write
  to a real user.
- **Secrets:** Jira service-account token in a vault (Hashi/AWS SM); OIDC client
  secrets likewise. No secrets in the tools repo.
- **Repo access:** MCP server uses per-repo read-only deploy keys; never write.
- **Immutable history:** all docs are git-versioned; status transitions are commits,
  reviews are Jira tickets — both auditable.
- **PII:** templates and schemas forbid free-form PII fields; `validate_doc`
  flags suspicious patterns (emails / national IDs) in front-matter.

## Phasing

Because this is multi-subsystem, Phase 1 is a vertical slice that proves the
end-to-end flow with one pilot solution, then expands.

**Phase 1 (this plan, ~6–10 weeks of focused work):**

1. Bootstrap `ai-architect-tools` repo (skeleton, CI, plantuml render, schema lint).
2. Author solution templates (HLD/LLD/Impl/ADR) + JSON schemas + outline files.
3. Stand up Python MCP server with read tools (search/get/list/validate) + Jira
   read tools, hybrid index, OIDC, audit log. Deploy to internal k8s/ECS.
4. Bootstrap `nfr-catalog` repo with FURPS+ structure and 10 starter NFRs.
5. Add EA ingest CI to a pilot `enterprise-arch` repo (one .docx + one .pptx).
6. Implement Phase 1 skills (`new-solution`, `review-doc`, `generate-section`,
   `find-related`, `update-status`, `align-with-ea`).
7. Layer in Jira write tools (`create_review_ticket`, `transition`, `link`,
   `comment`) once read path + audit are stable.
8. Pilot with one solution architecture team end-to-end.

**Phase 1.5:** package skills as a Claude Code plugin (`plugin.json`), add ADR
template, polish.

**Phase 2 (deferred):** hosted UI for non-Claude-Code users, additional issue
trackers (ADO, Linear), more EA templates with strict schemas, architecture review
board workflow, SAML, fine-grained RBAC per-repo, on-prem index replication.

## Critical Files (Phase 1)

- `ai-architect-tools/mcp_server/src/ai_architect_mcp/server.py` — MCP entrypoint,
  tool registration, transport.
- `ai-architect-tools/mcp_server/src/ai_architect_mcp/index/{embedder,chunker,store,refresh}.py`
  — hybrid index.
- `ai-architect-tools/mcp_server/src/ai_architect_mcp/issues/jira.py` — Jira adapter.
- `ai-architect-tools/mcp_server/src/ai_architect_mcp/docs/validator.py` — schema +
  outline validation.
- `ai-architect-tools/templates/solution/{hld,lld,impl,adr}.md` + matching
  `schemas/solution/*.json` + `*.outline.yaml`.
- `ai-architect-tools/skills/{new-solution,review-doc,generate-section,find-related,update-status,align-with-ea}/SKILL.md`.
- `ai-architect-tools/deploy/helm/` — hosted MCP deployment.
- `ai-architect-tools/ci/{plantuml-render.sh,schema-lint.sh}`.
- `enterprise-arch/.github/workflows/ingest.yml` (or `.gitlab-ci.yml`) — Word/PPT
  conversion.
- `nfr-catalog/<furps-categories>/...` + `nfr-catalog/schemas/nfr.json`.

## Verification

Component-level tests:

- **Schemas:** unit tests in `mcp_server/tests/test_validator.py` covering valid +
  invalid front-matter and outline cases for every template.
- **Index:** integration test seeds a fixture content repo, indexes it, and asserts
  `search_docs("payments retry policy")` retrieves the correct fixture chunk above
  noise; both BM25-only and vector-only fallback modes asserted.
- **Jira adapter:** tests against a recorded Jira API (vcr.py) and a live
  staging Jira project gated by env var.
- **Ingest:** `.docx` + `.pptx` fixtures in CI; assert `converted.md` shape and
  asset extraction.
- **Auth:** OIDC token verification unit tests with a mocked JWKS.

End-to-end pilot acceptance (the real verification):

1. New architect runs `claude /new-solution payments-v2`.
2. Skill scaffolds the `solution-payments-v2-arch` content repo from templates,
   creates Jira epic, opens initial review ticket.
3. Architect runs `claude /generate-section hld.md "Quality Attributes"` —
   generated content references real NFR ids fetched from MCP.
4. `claude /review-doc hld.md` returns zero validation errors and surfaces 3
   relevant EA target-arch docs.
5. `claude /update-status hld.md review` transitions the Jira review ticket;
   reviewer approves in Jira; `claude /update-status hld.md approved` flips
   front-matter and commits.
6. PlantUML diagrams render correctly in GitLab/GitHub PR view.
7. SIEM contains audit rows for every MCP tool call + Jira write.

## Open / Deferred for Phase 1 Kickoff

- Choice of corporate-approved embedding model (default `all-MiniLM-L6-v2` — confirm
  before pilot).
- Exact internal hosting target (k8s vs ECS vs internal PaaS) — affects `deploy/`.
- Git host (GitLab vs GitHub Enterprise) — affects webhook + auth specifics.
- Whether Jira `create_review_ticket` must use a configurable issue type / project
  template (likely yes; will be a per-deployment config value).
