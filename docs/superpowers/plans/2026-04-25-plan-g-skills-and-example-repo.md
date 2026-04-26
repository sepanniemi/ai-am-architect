# Plan G — Six skills + example solution-arch repo

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Author the six Phase 1 skills — `new-solution`, `review-doc`, `generate-section`, `find-related`, `update-status`, `align-with-ea` — as Claude Code-compatible skills under `skills/<name>/SKILL.md`, and ship an `examples/solution-payments-v2-arch/` reference repo so contributors and pilot architects can run the full flow against a known-good corpus. End state: `claude /new-solution payments-v2 → … → claude /update-status hld.md approved` works end-to-end against a local MCP server with the example repo and the NFR catalog from Plan F.

**Architecture:** Each skill is a single markdown file with a YAML front-matter (`name`, `description`, `arguments`, `mcp_tools`). The skill body is a numbered procedure the harness's LLM follows: each step is either an MCP tool call, a file edit, or a check. Skills consume MCP tools from Plans B, C, D, and E; they do not hold state of their own. The example repo is a fully populated solution-arch corpus the e2e tests can search against.

**Tech Stack:** Markdown only for the skills themselves. The example repo is markdown + PlantUML. No new Python code.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §3 (decision #1: harness-agnostic), §10 (EA handling: `align-with-ea` is harness-side), §11 (skill descriptions), §16.2 (e2e acceptance), §0 (positioning — skills are the architect-facing surface).

## Dependencies

- **Plans B, C, D** for MCP tools the skills call.
- **Plan E** for Jira tools (`create_review_ticket`, `transition_review_ticket`, `link_doc_to_issue`).
- **Plan F** for the NFR catalog the skills surface.

## File structure

| Path | Responsibility |
|---|---|
| `skills/new-solution/SKILL.md` | Bootstraps a new solution-arch repo from templates |
| `skills/review-doc/SKILL.md` | Validates + finds related context + reports gaps |
| `skills/generate-section/SKILL.md` | Drafts one named section of an HLD/LLD/Impl |
| `skills/find-related/SKILL.md` | Surfaces related docs / NFRs / issues |
| `skills/update-status/SKILL.md` | Drives the draft → review → approved Jira-backed workflow |
| `skills/align-with-ea/SKILL.md` | Compares HLD/LLD against EA docs the architect attaches |
| `skills/README.md` | Quickstart + how to register skills with Claude Code |
| `examples/solution-payments-v2-arch/hld.md` | Example HLD using the canonical fixtures |
| `examples/solution-payments-v2-arch/lld.md` | Example LLD |
| `examples/solution-payments-v2-arch/impl/payments-api.md` | Component design |
| `examples/solution-payments-v2-arch/adr/SOL-payments-v2-ADR-001.md` | One ADR |
| `examples/solution-payments-v2-arch/diagrams/context.puml` | Sample C4 Context |
| `examples/README.md` | How to use the example repo |

---

## Task 1: Skills directory + README

**Files:**
- Create: `skills/README.md`

- [ ] **Step 1: Write the skills README**

```markdown
# A(I) am Architect — Skills

Six harness skills that drive architecture-document workflows against a
running ai-architect-mcp server.

## Skill list

| Skill | What it does |
|---|---|
| `new-solution` | Bootstraps a new solution-arch repo from templates and opens the first review ticket. |
| `review-doc` | Validates a document and surfaces related docs / NFRs to flag gaps. |
| `generate-section` | Drafts one named section of an HLD/LLD/Impl, refusing to alter front-matter or outline. |
| `find-related` | Returns related docs, NFRs, and issues for a given URI or selection. |
| `update-status` | Moves a document through draft → review → approved with a Jira-backed transition. |
| `align-with-ea` | Compares an HLD/LLD against EA documents the architect attaches to the harness. |

## Registering skills with Claude Code

Add the tools repo as a plugin source in `~/.config/claude-code/plugins.json`:

```json
{ "plugins": ["~/path/to/ai-architect-tools"] }
```

Restart Claude Code; the slash commands `/new-solution`, `/review-doc`,
`/generate-section`, `/find-related`, `/update-status`, and
`/align-with-ea` become available.

## Configuring the MCP

See `mcp_server/README.md` for installing `ai-architect-mcp` and
configuring `~/.config/ai-architect/config.yaml`. Skills require an
MCP endpoint and an `X-Jira-Token` header (set per-user in your
harness's MCP config).
```

- [ ] **Step 2: Commit**

```bash
mkdir -p skills
git add skills/README.md
git commit -m "docs(skills): describe the six Phase 1 skills and how to register them"
```

---

## Task 2: `new-solution` skill

**Files:**
- Create: `skills/new-solution/SKILL.md`

- [ ] **Step 1: Author the skill**

```markdown
---
name: new-solution
description: |
  Bootstrap a new Solution Architecture repository from the standard
  templates. Scaffolds hld.md, lld.md, impl/, and adr/ from
  templates/solution/*; opens an initial Jira review ticket; validates
  the result. Use at the start of a new architecture engagement.
arguments:
  - name: slug
    description: Lowercase slug for the solution, e.g. "payments-v2".
    required: true
  - name: name
    description: Human-readable name. Defaults to a title-cased version of slug.
    required: false
  - name: owner
    description: Architect owning the docs. Defaults to the harness user.
    required: false
mcp_tools:
  - get_template
  - validate_doc
  - create_review_ticket
  - link_doc_to_issue
---

You are bootstrapping a new Solution Architecture repository.

## Procedure

1. **Resolve arguments.** Read `slug`, default `name` to the title-cased
   slug, default `owner` to the harness user. Refuse to proceed if the
   slug fails the regex `^[a-z0-9][a-z0-9-]{0,63}$`.

2. **Confirm working directory.** Ask the user where the repo should
   live (default: a sibling of the current working directory called
   `solution-<slug>-arch/`). Create the directory if it does not exist
   and `git init` it.

3. **Fetch templates.** Call `get_template` four times:
   `get_template(level="solution", artifact="hld")`,
   `get_template(level="solution", artifact="lld")`,
   `get_template(level="solution", artifact="impl")`,
   `get_template(level="solution", artifact="adr")`.
   Each returns `{body, schema, outline}`.

4. **Substitute placeholders.** Replace `{{slug}}`, `{{name}}`,
   `{{owner}}` in each template body. For `impl.md`, leave
   `{{component}}` and `{{container}}` as-is — the architect fills
   those when adding a component design.

5. **Write files** at:
   - `hld.md` (from the HLD template)
   - `lld.md` (from the LLD template)
   - `impl/.gitkeep` (empty)
   - `adr/SOL-<slug>-ADR-001.md` (from the ADR template; replace
     `{{nnn}}` with `001`, `{{decision}}` with the placeholder
     "Initial architecture decisions", `{{YYYY-MM-DD}}` with today's
     date in ISO format).

6. **Create the Jira epic and the initial review ticket.** Call
   `create_review_ticket`:

   ```json
   {
     "repo_id": "solution-<slug>",
     "doc_id": "SOL-<slug>-HLD",
     "summary": "Architecture review for <name> (HLD)",
     "reviewers": []
   }
   ```

   Capture the returned issue key, write it back into `hld.md`'s
   front-matter at `issues.reviews[0]`. Then call `link_doc_to_issue`
   with the same issue key and `doc_id`, link_type "Relates".

7. **Validate.** Call `validate_doc` for `arch://solution-<slug>/hld.md`,
   `lld.md`, and the new ADR. If any errors come back, surface them as
   a structured list with file:line context and stop. Do not silently
   ignore validation failures.

8. **Initial commit.** Stage all files and commit with the message
   `feat: bootstrap solution-<slug> architecture repo`.

9. **Report.** Tell the user:
   - The path to the new repo.
   - The HLD's id and the Jira issue key.
   - The next suggested step: `/generate-section hld.md "Context (C4 L1)"`.

## Boundaries

- Do not edit templates themselves.
- Do not skip validation if the user asks you to "just commit it" —
  refuse and surface the errors instead.
- If MCP is unreachable, fail fast with a clear "ai-architect-mcp not
  reachable at <url>" message.
```

- [ ] **Step 2: Commit**

```bash
git add skills/new-solution/SKILL.md
git commit -m "feat(skill): add new-solution (bootstrap a solution-arch repo)"
```

---

## Task 3: `review-doc` skill

**Files:**
- Create: `skills/review-doc/SKILL.md`

- [ ] **Step 1: Author**

```markdown
---
name: review-doc
description: |
  Validate a Solution Architecture document and surface related context
  (docs, NFRs, issues) so the architect can spot gaps before opening a
  review ticket. Optionally creates the review ticket.
arguments:
  - name: uri
    description: arch://<repo>/<path> URI of the doc to review.
    required: true
  - name: open_review
    description: If "true", create a Jira review ticket from the findings.
    required: false
mcp_tools:
  - validate_doc
  - get_doc
  - find_related_docs
  - find_relevant_nfrs
  - search_issues
  - create_review_ticket
  - list_review_tickets
---

You are reviewing a Solution Architecture document for completeness and
alignment.

## Procedure

1. **Validate** the document: call `validate_doc(uri=<uri>)`. Capture
   `errors[]`. If any have `kind=="schema"` or `kind=="outline"`, treat
   them as blocking: list them at the top of your report and stop —
   advise the architect to fix the document first.

2. **Read the doc** with `get_doc(uri=<uri>)` and parse the
   front-matter. Note `id`, `status`, `nfrs`, `ea_links`,
   `issues.reviews`.

3. **Surface related docs.** Call `find_related_docs(uri=<uri>, top_k=5)`.
   Compare hits against the doc's stated `ea_links` and `parent_hld`
   front-matter (if present). Flag any high-relevance hit not already
   referenced as a "missing link".

4. **Surface relevant NFRs.** Call `find_relevant_nfrs(uri=<uri>, top_k=5)`.
   Compare against the doc's `nfrs` field. Flag any NFR whose hit score
   is high but is not yet referenced.

5. **Check existing review tickets.** Call
   `list_review_tickets(doc_id=<id>)`. If any exist with status `In
   Review` or `Open`, list them — do not open a duplicate.

6. **Compose the report.** Structured markdown with these sections:
   - **Validation** — `OK` or a list of errors.
   - **Missing alignment links** — items with rationale.
   - **Missing NFR references** — items with rationale.
   - **Existing review tickets** — list, or "none".
   - **Suggested next steps** — concrete actions.

7. **(Optional) open a review ticket.** If `open_review == "true"` and
   no ticket already exists, call `create_review_ticket`:

   ```json
   {
     "repo_id": "<inferred from arch://>",
     "doc_id": "<front_matter.id>",
     "summary": "Architecture review: <title>",
     "reviewers": []
   }
   ```

   Append the new key to the `Existing review tickets` section.

## Boundaries

- Do not modify the document — this is a read-only review.
- Do not invent NFR ids; only reference ids returned by
  `find_relevant_nfrs`.
- If `validate_doc` fails to resolve the URI, return a clear error
  rather than guessing the path.
```

- [ ] **Step 2: Commit**

```bash
git add skills/review-doc/SKILL.md
git commit -m "feat(skill): add review-doc (validate + surface gaps)"
```

---

## Task 4: `generate-section` skill

**Files:**
- Create: `skills/generate-section/SKILL.md`

- [ ] **Step 1: Author**

```markdown
---
name: generate-section
description: |
  Draft a single named section of a Solution Architecture document.
  Pulls relevant context (related docs, NFRs) before drafting; refuses
  to touch front-matter, outline headings, or other sections.
arguments:
  - name: uri
    description: arch://<repo>/<path> of the doc to edit.
    required: true
  - name: section
    description: Exact H1 heading text of the section to fill.
    required: true
  - name: brief
    description: One-line guidance from the architect on what to cover.
    required: false
mcp_tools:
  - get_doc
  - get_template
  - find_related_docs
  - find_relevant_nfrs
  - search_docs
  - validate_doc
---

You are drafting one section of a Solution Architecture document.

## Procedure

1. **Open the doc.** `get_doc(uri=<uri>)`. Locate the section whose H1
   text exactly equals `<section>`. If not found, fail with a clear
   message listing the available H1 headings.

2. **Refuse to alter structure.** Confirm the section is empty (or
   contains only template guidance). If the architect already wrote
   content there, ask whether to *append* or *replace*; default to
   *append*.

3. **Resolve the template outline.** Infer artifact (`hld | lld | impl
   | adr`) from the doc's id. Call `get_template(level="solution",
   artifact=<artifact>)` and read the outline rules for this section
   (e.g. "must contain ≥ 1 PlantUML block with `!include
   <C4/C4_Container>`"). Honour them.

4. **Gather context.**
   - `find_related_docs(uri=<uri>, top_k=5)` — sibling docs.
   - `find_relevant_nfrs(uri=<uri>, top_k=5)` — applicable NFRs.
   - `search_docs(query=<section + brief>, top_k=5)` — broad context.

5. **Draft the section.** Write only the body of the named section.
   Keep within the section's scope as defined by the template (e.g.
   "Quality Attributes (FURPS+)" lists referenced NFR ids; do not
   invent NFR ids — use only those returned by
   `find_relevant_nfrs`). Cite source docs by anchor when reusing
   wording.

6. **Apply the edit.** Replace or append within the named section
   only. Do not touch front-matter or other section headings.

7. **Validate.** Call `validate_doc(uri=<uri>)`. If errors appear,
   show them and roll back the edit.

8. **Report.** Summarize the change in 2–4 lines: section name, key
   NFRs / docs cited, validation status.

## Boundaries

- Never modify YAML front-matter.
- Never add or remove H1 headings.
- Never invent NFR ids that did not appear in tool results.
- Never write secrets or credentials into the doc.
```

- [ ] **Step 2: Commit**

```bash
git add skills/generate-section/SKILL.md
git commit -m "feat(skill): add generate-section (draft one section, structure-preserving)"
```

---

## Task 5: `find-related` skill

**Files:**
- Create: `skills/find-related/SKILL.md`

- [ ] **Step 1: Author**

```markdown
---
name: find-related
description: |
  For a given doc URI or selection, return related docs, applicable
  NFRs, and any open Jira issues. Useful for cross-checking before
  writing or reviewing.
arguments:
  - name: uri
    description: arch://<repo>/<path> URI to anchor the search.
    required: false
  - name: query
    description: Free-text query (used if uri is not provided).
    required: false
mcp_tools:
  - find_related_docs
  - find_relevant_nfrs
  - search_docs
  - search_issues
  - get_doc
---

You return a compact relevance report.

## Procedure

1. **Anchor.** Exactly one of `uri` or `query` must be provided.
   - If `uri`: call `get_doc(uri=<uri>)` to capture the doc id.
   - If `query`: skip to step 3 with `q = <query>`.

2. **Doc-anchored mode.**
   - `find_related_docs(uri=<uri>, top_k=10)`.
   - `find_relevant_nfrs(uri=<uri>, top_k=10)`.
   - `search_issues(jql='"AI-Architect Doc" = "<doc_id>"')`.

3. **Query-anchored mode.**
   - `search_docs(query=<q>, top_k=10)`.
   - For the top hit, call `find_relevant_nfrs(uri=<top hit URI>, top_k=10)`.

4. **Compose** a report grouped by:
   - Related Solution Architecture docs (path, anchor, score, snippet).
   - Applicable NFRs (id, title, fit_criterion).
   - Open Jira issues (key, summary, status).

5. **Cite sources by anchor** so the architect can jump to each chunk.

## Boundaries

- Read-only.
- Do not modify any document.
- Do not summarize beyond what the snippets already convey — return raw
  hits.
```

- [ ] **Step 2: Commit**

```bash
git add skills/find-related/SKILL.md
git commit -m "feat(skill): add find-related (related docs/NFRs/issues report)"
```

---

## Task 6: `update-status` skill

**Files:**
- Create: `skills/update-status/SKILL.md`

- [ ] **Step 1: Author**

```markdown
---
name: update-status
description: |
  Drive the doc lifecycle: draft → review → approved (or rejected).
  Creates the Jira review ticket if missing, transitions the existing
  ticket if present, and flips the doc's front-matter status field.
arguments:
  - name: uri
    description: arch://<repo>/<path> of the doc to advance.
    required: true
  - name: to
    description: Target status — one of "review", "approved", "rejected".
    required: true
mcp_tools:
  - get_doc
  - validate_doc
  - list_review_tickets
  - create_review_ticket
  - transition_review_ticket
  - link_doc_to_issue
---

You drive a Solution Architecture document through its review workflow.

## Procedure

1. **Read the doc.** `get_doc(uri=<uri>)`. Capture `id`, current `status`, and `issues.reviews`.

2. **Refuse invalid transitions.** Allowed paths:
   - `draft` → `review`
   - `review` → `approved`
   - `review` → `rejected`
   - `approved` → `superseded` is *not* handled by this skill.

   Any other request: fail with a clear message.

3. **Validate first.** Call `validate_doc(uri=<uri>)`. If errors come
   back, refuse and surface them.

4. **Locate or create the review ticket.**
   - Call `list_review_tickets(doc_id=<id>)`. Pick the most recent
     `In Review` or `Open` ticket if any.
   - If `to == "review"` and none exists: `create_review_ticket(repo_id=<inferred>, doc_id=<id>, summary="Architecture review: <title>")`.

5. **Transition the ticket.**
   - `to == "review"`:    `transition_review_ticket(issue_id=<key>, to="review", repo_id=<inferred>)`
   - `to == "approved"`:  `transition_review_ticket(issue_id=<key>, to="approved", repo_id=<inferred>)`
   - `to == "rejected"`:  `transition_review_ticket(issue_id=<key>, to="rejected", repo_id=<inferred>)`

6. **Edit the doc front-matter.** Change `status:` to the target value.
   Append the issue key to `issues.reviews` if not already present.

7. **Re-validate** — call `validate_doc` again to confirm the edit kept
   the document well-formed.

8. **Commit** the change with message `chore: status <doc_id> -> <to>
   (<issue_key>)`.

9. **Report** the new status, the Jira issue key, and the commit sha.

## Boundaries

- Never edit anything other than the `status` field and `issues.reviews`.
- Never invent transitions that the Jira project does not support — the
  MCP returns a clear error if the transition name is wrong; surface it.
- Never advance to `approved` if `validate_doc` is not clean.
```

- [ ] **Step 2: Commit**

```bash
git add skills/update-status/SKILL.md
git commit -m "feat(skill): add update-status (draft → review → approved with Jira)"
```

---

## Task 7: `align-with-ea` skill

**Files:**
- Create: `skills/align-with-ea/SKILL.md`

- [ ] **Step 1: Author**

```markdown
---
name: align-with-ea
description: |
  Compare a Solution HLD/LLD against EA documents the architect has
  attached to the harness. The MCP does not index EA materials — the
  harness reads them from the attached files.
arguments:
  - name: uri
    description: arch://<repo>/<path> of the solution doc to align.
    required: true
mcp_tools:
  - get_doc
  - find_relevant_nfrs
  - link_doc_to_issue
---

You compare a Solution Architecture document against EA reference
materials.

## Procedure

1. **Confirm prerequisites.** The architect must have attached one or
   more EA documents (`.docx | .pptx | .pdf | .md`) to this harness
   conversation. If none are attached, ask the architect to attach the
   relevant EA target-architecture or strategy document(s) and stop.

2. **Read the solution doc.** `get_doc(uri=<uri>)`. Capture the front
   matter (especially `ea_links`) and the body.

3. **Skim the attached EA content.** Use the harness's native ability
   to read attached files. Identify:
   - Stated EA principles relevant to this solution.
   - Target capabilities or technology choices the EA prescribes.
   - Constraints or compliance themes.

4. **Compare** the solution doc to the attached EA. For each EA element,
   note one of: aligned, deviates (with reason), or not addressed.

5. **NFR cross-check.** Call `find_relevant_nfrs(uri=<uri>, top_k=5)` —
   note any NFR that ought to be cited given the EA's themes but is
   absent from `front_matter.nfrs`.

6. **Compose the report** with sections:
   - Aligned points
   - Deviations (with the EA principle and the deviation's rationale,
     if any)
   - Not addressed (gaps the architect should resolve)
   - NFR references the doc should add
   - Suggested `ea_links` to add to the front-matter (file names the
     architect attached)

7. **Optionally link.** If the architect approves, call
   `link_doc_to_issue` with the existing review ticket and a comment
   summarizing the alignment review.

## Boundaries

- The MCP server has no awareness of the attached EA content. All EA
  reasoning happens here in the harness against the attached files.
- Never invent EA principles not present in the attachments.
- Never modify the solution doc — alignment recommendations go to the
  user; the architect (or `update-status`) records them.
```

- [ ] **Step 2: Commit**

```bash
git add skills/align-with-ea/SKILL.md
git commit -m "feat(skill): add align-with-ea (harness-side EA comparison)"
```

---

## Task 8: Example solution-arch repo

**Files:**
- Create: `examples/solution-payments-v2-arch/{hld.md,lld.md,impl/payments-api.md,adr/SOL-payments-v2-ADR-001.md,diagrams/context.puml}`, `examples/README.md`

- [ ] **Step 1: Write the example HLD**

`examples/solution-payments-v2-arch/hld.md`:

```markdown
---
id: SOL-payments-v2-HLD
title: "Payments v2 — High-Level Design (C4 Context)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments-v2
ea_links: []
nfrs:
  - NFR-PERF-014
  - NFR-FUNC-001
  - NFR-REL-001
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Context (C4 L1)

Payments v2 replaces the legacy storefront checkout. It accepts card
and SEPA transactions, settles via the corporate PSP, and emits
events for downstream order, ledger, and analytics consumers.

# Actors and External Systems

```plantuml
@startuml
!include <C4/C4_Context>
title Payments v2 — Context
Person(buyer, "Buyer", "Storefront customer")
System(payments, "Payments v2", "Authorize, capture, settle")
System_Ext(psp, "PSP", "Card processor")
System_Ext(ledger, "Ledger", "Double-entry accounting")
Rel(buyer, payments, "pays at checkout")
Rel(payments, psp, "authorize / capture")
Rel(payments, ledger, "post journal entries")
@enduml
```

# Quality Attributes (FURPS+)

- `NFR-PERF-014` — checkout p95 latency 250ms.
- `NFR-FUNC-001` — idempotent write APIs.
- `NFR-REL-001` — Tier-1 99.9% availability.

# Constraints

- PCI-DSS scope; cardholder data must not leave the PCI segment.

# Assumptions

- PSP latency stable < 150 ms p99.
- Existing IAM and audit pipelines are reusable.

# Open Questions

- Multi-region active-active vs active-passive (DR window).
```

- [ ] **Step 2: Write the example LLD**

`examples/solution-payments-v2-arch/lld.md`:

```markdown
---
id: SOL-payments-v2-LLD
title: "Payments v2 — Low-Level Design (C4 Container)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments-v2
parent_hld: SOL-payments-v2-HLD
nfrs:
  - NFR-PERF-014
  - NFR-FUNC-001
  - NFR-REL-001
  - NFR-REL-002
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Containers (C4 L2)

```plantuml
@startuml
!include <C4/C4_Container>
title Payments v2 — Containers
System_Boundary(b, "Payments v2") {
  Container(api, "payments-api", "Java 21, Spring Boot", "Public REST")
  Container(worker, "payments-worker", "Java 21", "Async settlement, retries")
  ContainerDb(store, "payments-db", "PostgreSQL 16", "Transactions, idempotency keys")
  ContainerQueue(events, "events", "Kafka", "Ordered domain events")
}
System_Ext(psp, "PSP")
System_Ext(ledger, "Ledger")

Rel(api, store, "reads/writes")
Rel(api, events, "produces")
Rel(worker, psp, "calls")
Rel(worker, store, "reads/updates")
Rel(events, ledger, "consumed by")
@enduml
```

# Data Model

- `transactions(id, idempotency_key, status, amount, currency, …)`.
- `idempotency_keys(key, hash, response, expires_at)`.
- Eventual consistency between `payments-db` and the events topic.

# Interfaces and Contracts

- REST: `/v2/checkout`, `/v2/refund`. All POST endpoints require
  `Idempotency-Key` per `NFR-FUNC-001`.
- Events: `payments.authorized`, `payments.captured`, `payments.refunded`.

# Cross-Cutting Concerns

- AuthN: corporate OIDC, audience `payments-v2`.
- Observability: structured JSON logs with `correlation_id`
  (`NFR-SUPP-001`).

# Failure Modes

- PSP timeout → exponential backoff; surface 503 with retry-after.
- DB partition unavailable → degraded mode, queue captures.

# Operational Concerns

- Deploy: blue/green via Argo Rollouts.
- DR: cross-zone replication, RTO 30m / RPO 5m (`NFR-REL-002`).
```

- [ ] **Step 3: Write the example component design**

`examples/solution-payments-v2-arch/impl/payments-api.md`:

```markdown
---
id: SOL-payments-v2-IMPL-payments-api
title: "payments-api — Component Design (C4 Component)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments-v2
container: payments-api
nfrs:
  - NFR-PERF-014
  - NFR-FUNC-001
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Components (C4 L3)

```plantuml
@startuml
!include <C4/C4_Component>
title payments-api — Components
Container(api, "payments-api"){
  Component(http, "HTTP layer", "Spring WebFlux", "Routing, validation")
  Component(idem, "Idempotency", "Spring + JDBC", "Dedup writes")
  Component(domain, "Domain", "Java", "Charge, refund, void")
  Component(repo, "Repository", "Hibernate", "DB access")
}
Rel(http, idem, "")
Rel(idem, domain, "")
Rel(domain, repo, "")
@enduml
```

# Sequence Diagrams

`POST /v2/checkout`: HTTP → Idempotency check → Domain.charge → Repo.persist
→ Event publish → 201 with PSP redirect.

# Data Structures

- `ChargeRequest { amount, currency, customer_id, instrument, idempotency_key }`
- `ChargeResult { transaction_id, status, redirect_url }`

# Algorithms and Logic

- Idempotency: lookup by hash; if same hash → return prior response;
  if different hash same key → 409.

# Test Strategy

- Contract tests against `/v2/checkout`.
- Idempotency tests assert single state change for repeated keys
  (`NFR-FUNC-001`).
- p95 budget enforced in load test (`NFR-PERF-014`).

# Dependencies

- payments-db, events topic, PSP REST client.
```

- [ ] **Step 4: Write the example ADR**

`examples/solution-payments-v2-arch/adr/SOL-payments-v2-ADR-001.md`:

```markdown
---
id: SOL-payments-v2-ADR-001
title: "Use PostgreSQL for payments-db"
status: accepted
date: "2026-04-25"
deciders:
  - "Esa Sepänniemi"
supersedes: ""
superseded_by: ""
schema_version: "1.0"
---

# Context

Payments v2 needs strong consistency for transaction state and
idempotency keys; queries are mostly OLTP.

# Decision

Use PostgreSQL 16 as the system of record for `payments-db`.

# Consequences

- Easier ACID guarantees for idempotency.
- Operationally familiar for the platform team.
- Sharding is non-trivial — capacity headroom must be reviewed before
  Black Friday.

# Alternatives Considered

- DynamoDB: rejected — global secondary indexes complicate idempotency
  semantics for our access pattern.
- CockroachDB: rejected — operational immaturity in our stack.
```

- [ ] **Step 5: Write the example diagram source**

`examples/solution-payments-v2-arch/diagrams/context.puml`:

```plantuml
@startuml
!include <C4/C4_Context>
title Payments v2 — Context
Person(buyer, "Buyer")
System(payments, "Payments v2", "Authorize, capture, settle")
System_Ext(psp, "PSP")
Rel(buyer, payments, "pays")
Rel(payments, psp, "authorizes via")
@enduml
```

- [ ] **Step 6: Write `examples/README.md`**

```markdown
# Example: solution-payments-v2-arch

A reference Solution Architecture corpus to exercise the A(I) am
Architect skills end-to-end. References real ids from the
[nfr-catalog](../../../nfr-catalog) (when checked out alongside).

## Try it

```bash
# point the local MCP at this folder
export AIA_LOCAL_REPOS="solution-payments-v2=$(pwd)/examples/solution-payments-v2-arch"

# run the MCP
ai-architect serve

# in Claude Code, with this server registered
/review-doc arch://solution-payments-v2/hld.md
/find-related arch://solution-payments-v2/hld.md
/generate-section arch://solution-payments-v2/lld.md "Cross-Cutting Concerns" "Add idempotency policy"
```
```

- [ ] **Step 7: Smoke run schema-lint over the example**

Run:
```bash
python ci/schema-lint.py examples/solution-payments-v2-arch/hld.md \
                        examples/solution-payments-v2-arch/lld.md \
                        examples/solution-payments-v2-arch/impl/payments-api.md \
                        examples/solution-payments-v2-arch/adr/SOL-payments-v2-ADR-001.md
```
Expected: each prints `OK`.

- [ ] **Step 8: Commit**

```bash
git add examples/
git commit -m "feat(examples): add solution-payments-v2-arch reference repo"
```

---

## Task 9: End-to-end manual smoke

(No file changes — exercises the full v0 stack.)

- [ ] **Step 1: Configure**

```bash
export AIA_TOOLS_REPO=$(pwd)
export AIA_LOCAL_REPOS="solution-payments-v2=$(pwd)/examples/solution-payments-v2-arch;nfr-catalog=$(realpath ../nfr-catalog)"
export AIA_BB_TOKEN="<read-only PAT>"   # optional if any content_repo entry uses BB
```

- [ ] **Step 2: Start the server**

`ai-architect serve`

- [ ] **Step 3: Run each skill in Claude Code**

In a Claude Code session with the MCP registered:

1. `/find-related arch://solution-payments-v2/hld.md` — expect related
   docs + NFRs + (no) issues.
2. `/review-doc arch://solution-payments-v2/lld.md` — expect zero
   validation errors and a missing-NFR or missing-link suggestion.
3. `/generate-section arch://solution-payments-v2/lld.md "Failure
   Modes" "Add PSP timeout retry policy"` — expect one new paragraph
   referencing real NFRs only.
4. `/update-status arch://solution-payments-v2/hld.md review` — expect
   a Jira ticket created or transitioned and a commit with the new
   status.
5. `/align-with-ea arch://solution-payments-v2/hld.md` — attach a
   sample EA `.pptx` and expect a written deviation report.
6. `/new-solution checkout-v2` (in a scratch directory) — expect a new
   repo bootstrapped with all four artifact types and a Jira ticket.

Each invocation should appear in `~/.local/state/ai-architect/audit.jsonl`.

- [ ] **Step 4: Tag**

```bash
git tag plan-g-complete
```

---

## Verification

- All six skills exist with valid front-matter.
- Example repo passes schema-lint.
- A live Claude Code session can run the full e2e flow against local
  MCP + nfr-catalog + this example repo.
- `audit.jsonl` carries one row per skill-driven tool call.

This unblocks Plan H (packaging + CLI polish), which makes the laptop
install a single `pipx install ai-architect-mcp` command and adds the
release engineering hooks for OSS distribution.
