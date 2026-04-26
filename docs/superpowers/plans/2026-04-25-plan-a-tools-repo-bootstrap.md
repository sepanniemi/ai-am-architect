# Plan A — Tools repo bootstrap + templates + schemas

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the `ai-architect-tools` repository skeleton (Apache-2.0, OSS metadata, Python tooling root, CI scaffolding) and author the four Phase 1 Solution Architecture templates (HLD, LLD, Impl, ADR) with matching JSON Schemas and required-heading outline files. End state: `make lint` validates every fixture template, `ci/schema-lint.py` is reusable from later plans, and PlantUML rendering works on a sample diagram.

**Architecture:** Single git repo (`ai-architect-tools`) with a small Python validation utility at `ci/schema-lint.py` used both locally and in GitHub Actions. Templates are markdown files with YAML front-matter validated by JSON Schema (draft 2020-12); ordered required H1/H2 headings are declared in sidecar `*.outline.yaml` files and verified by an outline parser built on `markdown-it-py`. CI runs lint + PlantUML render on every PR.

**Tech Stack:** Python 3.11+, `jsonschema>=4.21`, `pyyaml`, `markdown-it-py`, `pytest`, `ruff`. PlantUML rendered via the official `plantuml/plantuml` Docker image. GitHub Actions for CI. `make` as the task entrypoint.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §6.1 (`ai-architect-tools/` layout), §7 (template + schema system), §15 (critical files), §18 (project metadata).

## File structure

Files this plan creates (all paths relative to the repo root):

| Path | Responsibility |
|---|---|
| `LICENSE` | Apache-2.0 license text |
| `README.md` | Project overview, install, quickstart |
| `CONTRIBUTING.md` | How to contribute, dev setup |
| `CODE_OF_CONDUCT.md` | Contributor Covenant 2.1 |
| `SECURITY.md` | How to report vulnerabilities |
| `Makefile` | `make lint`, `make test`, `make plantuml` targets |
| `pyproject.toml` | Python tooling root (ruff, pytest config) |
| `requirements-dev.txt` | Pinned dev dependencies |
| `.gitignore` | Python + macOS + JetBrains noise |
| `.github/workflows/ci.yml` | Lint + test + plantuml-render on PR |
| `ci/schema-lint.py` | Validates a markdown doc against its JSON Schema + outline |
| `ci/plantuml-render.sh` | Wraps the PlantUML Docker image |
| `ci/outline_parser.py` | Markdown → ordered heading list |
| `templates/solution/hld.md` | HLD template body (C4 Context level) |
| `templates/solution/hld.outline.yaml` | Required headings for HLD |
| `templates/solution/lld.md` | LLD template body (C4 Container level) |
| `templates/solution/lld.outline.yaml` | Required headings for LLD |
| `templates/solution/impl.md` | Implementation design template (C4 Component level) |
| `templates/solution/impl.outline.yaml` | Required headings for Impl |
| `templates/solution/adr.md` | ADR template (Michael Nygard format) |
| `templates/solution/adr.outline.yaml` | Required headings for ADR |
| `schemas/solution/hld.json` | JSON Schema for HLD front-matter |
| `schemas/solution/lld.json` | JSON Schema for LLD front-matter |
| `schemas/solution/impl.json` | JSON Schema for Impl front-matter |
| `schemas/solution/adr.json` | JSON Schema for ADR front-matter |
| `schemas/_common/types.json` | Shared subschemas (status enum, NFR id pattern, etc.) |
| `tests/fixtures/valid_hld.md` | Passes schema + outline |
| `tests/fixtures/invalid_hld_missing_owner.md` | Fails schema |
| `tests/fixtures/invalid_hld_missing_heading.md` | Fails outline |
| `tests/fixtures/diagram.puml` | Sample PlantUML for render check |
| `tests/test_outline_parser.py` | Outline parser tests |
| `tests/test_schema_lint.py` | End-to-end schema-lint tests |

---

## Task 1: Create repo skeleton (LICENSE, README, metadata, .gitignore)

**Files:**
- Create: `LICENSE`, `README.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.gitignore`

- [ ] **Step 1: Drop in Apache-2.0 LICENSE**

The full Apache-2.0 text from <https://www.apache.org/licenses/LICENSE-2.0.txt> verbatim. The copyright line at the bottom of the boilerplate becomes:

```
Copyright 2026 Esa Sepänniemi and contributors

Licensed under the Apache License, Version 2.0 (the "License");
...
```

- [ ] **Step 2: Write README.md**

```markdown
# A(I) am Architect — Tools

Open-source toolkit for the architect role. Skills, agents, and an MCP
server for producing and governing Solution Architecture documents
against strict templates and a curated NFR catalog.

This repository (`ai-architect-tools`) holds:

- **Templates + JSON Schemas** for HLD, LLD, Implementation Design, and ADR
- **Skills** for Claude Code, GitHub Copilot CLI, and Gemini Code Assist
- **MCP server** (`ai-architect-mcp`) — Python, FastMCP-based
- **CI scripts** for schema-lint and PlantUML render

See `docs/superpowers/specs/` for the system design and
`docs/superpowers/plans/` for the implementation plan.

## Quickstart (laptop mode)

```bash
pipx install ai-architect-mcp
ai-architect init
# edit ~/.config/ai-architect/config.yaml
ai-architect serve
```

Then point Claude Code (or your MCP-aware harness) at
`http://127.0.0.1:8765`.

## License

Apache-2.0. See `LICENSE`.
```

- [ ] **Step 3: Write CONTRIBUTING.md**

```markdown
# Contributing to A(I) am Architect

Thanks for your interest! This project is open-source under Apache-2.0.

## Dev setup

```bash
git clone https://github.com/sepanniemi/ai-am-architect-tools
cd ai-am-architect-tools
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
make test
```

## Pull requests

- Open an issue first for non-trivial changes.
- All PRs run `ruff`, `pytest`, schema-lint, and PlantUML render in CI.
- Add tests for behavior changes.
- Sign your commits (`git commit -s`) — Developer Certificate of Origin applies.

## Reporting issues

Use GitHub Issues. For security vulnerabilities, see `SECURITY.md`.
```

- [ ] **Step 4: Write CODE_OF_CONDUCT.md**

Drop in the Contributor Covenant 2.1 text verbatim from
<https://www.contributor-covenant.org/version/2/1/code_of_conduct/code_of_conduct.md>,
substituting the contact line:

```
Reports can be sent to esa.sepanniemi@gmail.com.
```

- [ ] **Step 5: Write SECURITY.md**

```markdown
# Security Policy

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security
vulnerabilities. Instead, email esa.sepanniemi@gmail.com with details.

You should receive a response within 5 business days.
```

- [ ] **Step 6: Write .gitignore**

```gitignore
__pycache__/
*.py[cod]
*$py.class
*.egg-info/
.venv/
.pytest_cache/
.ruff_cache/
.mypy_cache/
.DS_Store
.idea/
.vscode/
dist/
build/
*.sqlite
```

- [ ] **Step 7: Commit**

```bash
git add LICENSE README.md CONTRIBUTING.md CODE_OF_CONDUCT.md SECURITY.md .gitignore
git commit -m "chore: add OSS repo metadata (Apache-2.0, README, conduct)"
```

---

## Task 2: Python tooling root (pyproject, dev deps, Makefile)

**Files:**
- Create: `pyproject.toml`, `requirements-dev.txt`, `Makefile`

- [ ] **Step 1: Write pyproject.toml**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "ai-architect-tools"
version = "0.0.0-dev"
description = "Schema lint + outline parser for ai-architect-tools"
requires-python = ">=3.11"
license = { text = "Apache-2.0" }
authors = [{ name = "Esa Sepänniemi" }]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "N", "RUF"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra -q"
```

- [ ] **Step 2: Write requirements-dev.txt**

```text
jsonschema==4.21.1
pyyaml==6.0.1
markdown-it-py==3.0.0
pytest==8.0.2
ruff==0.3.4
```

- [ ] **Step 3: Write Makefile**

```makefile
.PHONY: lint test plantuml schema-lint clean

lint:
	ruff check .
	ruff format --check .

test:
	pytest

schema-lint:
	@for f in tests/fixtures/valid_*.md; do \
	  python ci/schema-lint.py "$$f" || exit 1; \
	done

plantuml:
	bash ci/plantuml-render.sh tests/fixtures/diagram.puml /tmp/diagram.png

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ */__pycache__ */*/__pycache__
```

- [ ] **Step 4: Verify Makefile parses**

Run: `make -n lint`
Expected: prints `ruff check .` and `ruff format --check .` without errors.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml requirements-dev.txt Makefile
git commit -m "chore: add Python tooling root (pyproject, ruff, pytest, Makefile)"
```

---

## Task 3: Outline parser — failing test first

**Files:**
- Create: `ci/__init__.py`, `tests/__init__.py`, `tests/test_outline_parser.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_outline_parser.py
"""Tests for ci.outline_parser."""

from ci.outline_parser import parse_headings


def test_extracts_h1_and_h2_in_order():
    md = """\
# Context

Intro paragraph.

# Actors

## External

Some text.

## Internal
"""
    assert parse_headings(md) == [
        ("h1", "Context"),
        ("h1", "Actors"),
        ("h2", "External"),
        ("h2", "Internal"),
    ]


def test_ignores_h3_and_below():
    md = "# A\n\n## B\n\n### C\n\n#### D\n"
    assert parse_headings(md) == [("h1", "A"), ("h2", "B")]


def test_strips_yaml_front_matter():
    md = "---\nid: SOL-X\n---\n\n# Heading\n"
    assert parse_headings(md) == [("h1", "Heading")]


def test_empty_doc_returns_empty_list():
    assert parse_headings("") == []
```

- [ ] **Step 2: Create empty package init files so pytest can resolve imports**

`ci/__init__.py` and `tests/__init__.py` — both empty.

- [ ] **Step 3: Run the test to verify it fails**

Run: `pytest tests/test_outline_parser.py -v`
Expected: `ImportError: cannot import name 'parse_headings' from 'ci.outline_parser'` or
similar `ModuleNotFoundError` — test cannot even import.

- [ ] **Step 4: Commit (red phase)**

```bash
git add ci/__init__.py tests/__init__.py tests/test_outline_parser.py
git commit -m "test(outline): add failing tests for parse_headings"
```

---

## Task 4: Outline parser — implementation

**Files:**
- Create: `ci/outline_parser.py`

- [ ] **Step 1: Implement parse_headings**

```python
# ci/outline_parser.py
"""Parse ordered H1/H2 headings out of a markdown document.

YAML front-matter (--- ... ---) is skipped. Headings deeper than H2 are
ignored — only the structural outline matters for template enforcement.
"""

from __future__ import annotations

import re

from markdown_it import MarkdownIt

_FRONT_MATTER = re.compile(r"\A---\s*\n.*?\n---\s*\n", re.DOTALL)


def _strip_front_matter(md: str) -> str:
    return _FRONT_MATTER.sub("", md, count=1)


def parse_headings(md: str) -> list[tuple[str, str]]:
    """Return [(level, text), ...] for H1 and H2 only, document order."""
    if not md.strip():
        return []
    body = _strip_front_matter(md)
    parser = MarkdownIt()
    tokens = parser.parse(body)
    out: list[tuple[str, str]] = []
    pending_level: str | None = None
    for tok in tokens:
        if tok.type == "heading_open" and tok.tag in ("h1", "h2"):
            pending_level = tok.tag
        elif tok.type == "inline" and pending_level:
            out.append((pending_level, tok.content.strip()))
            pending_level = None
        elif tok.type == "heading_close":
            pending_level = None
    return out
```

- [ ] **Step 2: Run the test to verify it passes**

Run: `pytest tests/test_outline_parser.py -v`
Expected: 4 passed.

- [ ] **Step 3: Commit (green phase)**

```bash
git add ci/outline_parser.py
git commit -m "feat(outline): implement parse_headings (H1/H2 only, skips front-matter)"
```

---

## Task 5: Common subschemas (`schemas/_common/types.json`)

**Files:**
- Create: `schemas/_common/types.json`

- [ ] **Step 1: Write the shared types schema**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sepanniemi/ai-am-architect/schemas/_common/types.json",
  "title": "Common subschemas",
  "$defs": {
    "Status": { "type": "string", "enum": ["draft", "review", "approved", "superseded"] },
    "Priority": { "type": "string", "enum": ["must", "should", "could", "wont"] },
    "NfrId": { "type": "string", "pattern": "^NFR-[A-Z]{3,6}-[0-9]{3}$" },
    "DocId": { "type": "string", "pattern": "^[A-Z]+-[A-Za-z0-9_-]+-(HLD|LLD|IMPL|ADR)(-[0-9]+)?$" },
    "IssueRef": { "type": "string", "pattern": "^[A-Z][A-Z0-9]+-[0-9]+$" },
    "SchemaVersion": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+$" },
    "Slug": { "type": "string", "pattern": "^[a-z0-9][a-z0-9-]{0,63}$" }
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add schemas/_common/types.json
git commit -m "feat(schemas): add shared subschemas (Status, NfrId, DocId, etc.)"
```

---

## Task 6: HLD JSON Schema

**Files:**
- Create: `schemas/solution/hld.json`

- [ ] **Step 1: Write the HLD schema**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sepanniemi/ai-am-architect/schemas/solution/hld.json",
  "title": "Solution HLD front-matter",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "id", "title", "status", "owner", "solution_slug", "schema_version"
  ],
  "properties": {
    "id":             { "$ref": "../_common/types.json#/$defs/DocId" },
    "title":          { "type": "string", "minLength": 3, "maxLength": 200 },
    "status":         { "$ref": "../_common/types.json#/$defs/Status" },
    "owner":          { "type": "string", "minLength": 1 },
    "solution_slug":  { "$ref": "../_common/types.json#/$defs/Slug" },
    "ea_links":       { "type": "array", "items": { "type": "string" }, "default": [] },
    "nfrs":           { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/NfrId" }, "default": [] },
    "issues": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "epic":         { "anyOf": [{ "$ref": "../_common/types.json#/$defs/IssueRef" }, { "type": "string", "maxLength": 0 }] },
        "reviews":      { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/IssueRef" }, "default": [] },
        "requirements": { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/IssueRef" }, "default": [] }
      }
    },
    "schema_version": { "$ref": "../_common/types.json#/$defs/SchemaVersion" }
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add schemas/solution/hld.json
git commit -m "feat(schemas): add HLD front-matter JSON Schema"
```

---

## Task 7: HLD template + outline

**Files:**
- Create: `templates/solution/hld.md`, `templates/solution/hld.outline.yaml`

- [ ] **Step 1: Write HLD template**

```markdown
---
id: SOL-{{slug}}-HLD
title: "{{name}} — High-Level Design (C4 Context)"
status: draft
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

Describe the solution at C4 Context level. State the business problem,
the users, and the position of this solution in the broader landscape.

# Actors and External Systems

List human actors and external systems. Use a PlantUML C4 Context
diagram. Replace the placeholder block below.

```plantuml
@startuml
!include <C4/C4_Context>
title {{name}} — Context
Person(user, "User", "")
System(sys, "{{name}}", "")
Rel(user, sys, "uses")
@enduml
```

# Quality Attributes (FURPS+)

Reference the NFR catalog by id (e.g. `NFR-PERF-014`). Add one row per
applicable NFR.

# Constraints

# Assumptions

# Open Questions
```

- [ ] **Step 2: Write hld.outline.yaml**

```yaml
# Required H1 headings (in order). Order is checked.
required_h1:
  - "Context (C4 L1)"
  - "Actors and External Systems"
  - "Quality Attributes (FURPS+)"
  - "Constraints"
  - "Assumptions"
  - "Open Questions"

# Section content rules. Each rule references an H1 by exact text.
content_rules:
  - section: "Actors and External Systems"
    require_plantuml_include: "<C4/C4_Context>"
```

- [ ] **Step 3: Commit**

```bash
git add templates/solution/hld.md templates/solution/hld.outline.yaml
git commit -m "feat(templates): add HLD template + outline (C4 Context)"
```

---

## Task 8: LLD template + schema + outline

**Files:**
- Create: `schemas/solution/lld.json`, `templates/solution/lld.md`, `templates/solution/lld.outline.yaml`

- [ ] **Step 1: Write LLD JSON Schema**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sepanniemi/ai-am-architect/schemas/solution/lld.json",
  "title": "Solution LLD front-matter",
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "title", "status", "owner", "solution_slug", "parent_hld", "schema_version"],
  "properties": {
    "id":            { "$ref": "../_common/types.json#/$defs/DocId" },
    "title":         { "type": "string", "minLength": 3, "maxLength": 200 },
    "status":        { "$ref": "../_common/types.json#/$defs/Status" },
    "owner":         { "type": "string", "minLength": 1 },
    "solution_slug": { "$ref": "../_common/types.json#/$defs/Slug" },
    "parent_hld":    { "$ref": "../_common/types.json#/$defs/DocId" },
    "ea_links":      { "type": "array", "items": { "type": "string" }, "default": [] },
    "nfrs":          { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/NfrId" }, "default": [] },
    "issues": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "epic":         { "anyOf": [{ "$ref": "../_common/types.json#/$defs/IssueRef" }, { "type": "string", "maxLength": 0 }] },
        "reviews":      { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/IssueRef" }, "default": [] },
        "requirements": { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/IssueRef" }, "default": [] }
      }
    },
    "schema_version": { "$ref": "../_common/types.json#/$defs/SchemaVersion" }
  }
}
```

- [ ] **Step 2: Write LLD template**

```markdown
---
id: SOL-{{slug}}-LLD
title: "{{name}} — Low-Level Design (C4 Container)"
status: draft
owner: "{{owner}}"
solution_slug: "{{slug}}"
parent_hld: SOL-{{slug}}-HLD
ea_links: []
nfrs: []
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Containers (C4 L2)

Describe each runtime container (service, database, cache, etc.).

```plantuml
@startuml
!include <C4/C4_Container>
title {{name}} — Containers
@enduml
```

# Data Model

# Interfaces and Contracts

# Cross-Cutting Concerns

Auth, observability, rate limiting, retries, idempotency.

# Failure Modes

# Operational Concerns
```

- [ ] **Step 3: Write lld.outline.yaml**

```yaml
required_h1:
  - "Containers (C4 L2)"
  - "Data Model"
  - "Interfaces and Contracts"
  - "Cross-Cutting Concerns"
  - "Failure Modes"
  - "Operational Concerns"

content_rules:
  - section: "Containers (C4 L2)"
    require_plantuml_include: "<C4/C4_Container>"
```

- [ ] **Step 4: Commit**

```bash
git add schemas/solution/lld.json templates/solution/lld.md templates/solution/lld.outline.yaml
git commit -m "feat(templates): add LLD template + schema + outline (C4 Container)"
```

---

## Task 9: Implementation design template + schema + outline

**Files:**
- Create: `schemas/solution/impl.json`, `templates/solution/impl.md`, `templates/solution/impl.outline.yaml`

- [ ] **Step 1: Write Impl JSON Schema**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sepanniemi/ai-am-architect/schemas/solution/impl.json",
  "title": "Solution Component Design front-matter",
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "title", "status", "owner", "solution_slug", "container", "schema_version"],
  "properties": {
    "id":            { "$ref": "../_common/types.json#/$defs/DocId" },
    "title":         { "type": "string", "minLength": 3, "maxLength": 200 },
    "status":        { "$ref": "../_common/types.json#/$defs/Status" },
    "owner":         { "type": "string", "minLength": 1 },
    "solution_slug": { "$ref": "../_common/types.json#/$defs/Slug" },
    "container":     { "type": "string", "minLength": 1 },
    "ea_links":      { "type": "array", "items": { "type": "string" }, "default": [] },
    "nfrs":          { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/NfrId" }, "default": [] },
    "issues": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "epic":         { "anyOf": [{ "$ref": "../_common/types.json#/$defs/IssueRef" }, { "type": "string", "maxLength": 0 }] },
        "reviews":      { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/IssueRef" }, "default": [] },
        "requirements": { "type": "array", "items": { "$ref": "../_common/types.json#/$defs/IssueRef" }, "default": [] }
      }
    },
    "schema_version": { "$ref": "../_common/types.json#/$defs/SchemaVersion" }
  }
}
```

- [ ] **Step 2: Write impl template**

```markdown
---
id: SOL-{{slug}}-IMPL-{{component}}
title: "{{component}} — Component Design (C4 Component)"
status: draft
owner: "{{owner}}"
solution_slug: "{{slug}}"
container: "{{container}}"
ea_links: []
nfrs: []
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
title {{component}} — Components
@enduml
```

# Sequence Diagrams

# Data Structures

# Algorithms and Logic

# Test Strategy

# Dependencies
```

- [ ] **Step 3: Write impl.outline.yaml**

```yaml
required_h1:
  - "Components (C4 L3)"
  - "Sequence Diagrams"
  - "Data Structures"
  - "Algorithms and Logic"
  - "Test Strategy"
  - "Dependencies"

content_rules:
  - section: "Components (C4 L3)"
    require_plantuml_include: "<C4/C4_Component>"
```

- [ ] **Step 4: Commit**

```bash
git add schemas/solution/impl.json templates/solution/impl.md templates/solution/impl.outline.yaml
git commit -m "feat(templates): add Impl template + schema + outline (C4 Component)"
```

---

## Task 10: ADR template + schema + outline

**Files:**
- Create: `schemas/solution/adr.json`, `templates/solution/adr.md`, `templates/solution/adr.outline.yaml`

- [ ] **Step 1: Write ADR JSON Schema**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sepanniemi/ai-am-architect/schemas/solution/adr.json",
  "title": "Architecture Decision Record front-matter",
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "title", "status", "date", "deciders", "schema_version"],
  "properties": {
    "id":             { "$ref": "../_common/types.json#/$defs/DocId" },
    "title":          { "type": "string", "minLength": 3, "maxLength": 200 },
    "status":         { "type": "string", "enum": ["proposed", "accepted", "rejected", "deprecated", "superseded"] },
    "date":           { "type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$" },
    "deciders":       { "type": "array", "minItems": 1, "items": { "type": "string", "minLength": 1 } },
    "supersedes":     { "anyOf": [{ "$ref": "../_common/types.json#/$defs/DocId" }, { "type": "string", "maxLength": 0 }] },
    "superseded_by":  { "anyOf": [{ "$ref": "../_common/types.json#/$defs/DocId" }, { "type": "string", "maxLength": 0 }] },
    "schema_version": { "$ref": "../_common/types.json#/$defs/SchemaVersion" }
  }
}
```

- [ ] **Step 2: Write ADR template**

```markdown
---
id: SOL-{{slug}}-ADR-{{nnn}}
title: "{{decision}}"
status: proposed
date: "{{YYYY-MM-DD}}"
deciders:
  - "{{owner}}"
supersedes: ""
superseded_by: ""
schema_version: "1.0"
---

# Context

What is the problem? What forces are at play (constraints, NFRs, EA
direction)?

# Decision

The decision, stated as a present-tense imperative.

# Consequences

What becomes easier? What becomes harder? Which NFRs are reinforced or
strained?

# Alternatives Considered
```

- [ ] **Step 3: Write adr.outline.yaml**

```yaml
required_h1:
  - "Context"
  - "Decision"
  - "Consequences"
  - "Alternatives Considered"

content_rules: []
```

- [ ] **Step 4: Commit**

```bash
git add schemas/solution/adr.json templates/solution/adr.md templates/solution/adr.outline.yaml
git commit -m "feat(templates): add ADR template + schema + outline"
```

---

## Task 11: Test fixtures (valid + invalid)

**Files:**
- Create: `tests/fixtures/valid_hld.md`, `tests/fixtures/invalid_hld_missing_owner.md`, `tests/fixtures/invalid_hld_missing_heading.md`, `tests/fixtures/invalid_hld_bad_nfr_id.md`, `tests/fixtures/diagram.puml`

- [ ] **Step 1: Write valid_hld.md**

```markdown
---
id: SOL-payments-HLD
title: "Payments — High-Level Design (C4 Context)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments
ea_links: []
nfrs:
  - NFR-PERF-014
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Context (C4 L1)

Payments accepts card and SEPA transactions for the storefront.

# Actors and External Systems

```plantuml
@startuml
!include <C4/C4_Context>
title Payments — Context
Person(buyer, "Buyer", "Storefront customer")
System(payments, "Payments", "Accepts and settles transactions")
System_Ext(psp, "PSP", "Card processor")
Rel(buyer, payments, "pays")
Rel(payments, psp, "authorizes via")
@enduml
```

# Quality Attributes (FURPS+)

NFR-PERF-014 applies — checkout p95 latency.

# Constraints

PCI-DSS scope.

# Assumptions

PSP latency stable < 150 ms p99.

# Open Questions

None at this stage.
```

- [ ] **Step 2: Write invalid_hld_missing_owner.md**

Same as `valid_hld.md` but with the `owner` line removed from front-matter.

- [ ] **Step 3: Write invalid_hld_missing_heading.md**

Same as `valid_hld.md` but delete the `# Constraints` heading and its body.

- [ ] **Step 4: Write invalid_hld_bad_nfr_id.md**

Same as `valid_hld.md` but with `nfrs: ["nfr-perf-014"]` (lowercase, fails the `NfrId` pattern).

- [ ] **Step 5: Write tests/fixtures/diagram.puml**

```plantuml
@startuml
!include <C4/C4_Context>
title Smoke
Person(p, "P", "")
System(s, "S", "")
Rel(p, s, "uses")
@enduml
```

- [ ] **Step 6: Commit**

```bash
git add tests/fixtures/
git commit -m "test(fixtures): add valid + invalid HLD fixtures and PlantUML smoke"
```

---

## Task 12: schema-lint utility — failing tests

**Files:**
- Create: `tests/test_schema_lint.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_schema_lint.py
"""End-to-end tests for ci.schema_lint.lint_doc."""

from pathlib import Path

import pytest

from ci.schema_lint import LintError, lint_doc

FIX = Path(__file__).parent / "fixtures"


def test_valid_hld_returns_no_errors():
    errors = lint_doc(FIX / "valid_hld.md")
    assert errors == []


def test_missing_owner_yields_schema_error():
    errors = lint_doc(FIX / "invalid_hld_missing_owner.md")
    kinds = {e.kind for e in errors}
    assert "schema" in kinds
    assert any("owner" in e.message for e in errors)


def test_missing_required_heading_yields_outline_error():
    errors = lint_doc(FIX / "invalid_hld_missing_heading.md")
    assert any(e.kind == "outline" and "Constraints" in e.message for e in errors)


def test_bad_nfr_id_yields_schema_error():
    errors = lint_doc(FIX / "invalid_hld_bad_nfr_id.md")
    assert any(e.kind == "schema" and "nfrs" in e.location for e in errors)


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        lint_doc(FIX / "does_not_exist.md")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pytest tests/test_schema_lint.py -v`
Expected: import error — `ci.schema_lint` does not yet exist.

- [ ] **Step 3: Commit (red phase)**

```bash
git add tests/test_schema_lint.py
git commit -m "test(schema-lint): add failing end-to-end tests"
```

---

## Task 13: schema-lint utility — implementation

**Files:**
- Create: `ci/schema_lint.py`, `ci/schema-lint.py` (CLI shim — see step 5)

- [ ] **Step 1: Implement schema_lint module**

```python
# ci/schema_lint.py
"""Validate a markdown doc against its JSON Schema and outline.

Resolves the schema + outline by template family from a path convention:
    templates/solution/<artifact>.md
    schemas/solution/<artifact>.json
    templates/solution/<artifact>.outline.yaml

The function infers the artifact from the doc's front-matter `id` field,
which encodes the artifact (HLD | LLD | IMPL | ADR).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from jsonschema.validators import RefResolver

from ci.outline_parser import parse_headings

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = REPO_ROOT / "schemas"
TEMPLATES_DIR = REPO_ROOT / "templates"

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)
_ARTIFACT_FROM_ID = re.compile(r"-(HLD|LLD|IMPL|ADR)(?:-[0-9]+)?$")


@dataclass(frozen=True)
class LintError:
    kind: str          # "schema" | "outline" | "structure"
    location: str      # JSON pointer or heading name
    message: str


def _read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(path)
    return path.read_text(encoding="utf-8")


def _split_front_matter(md: str) -> tuple[dict, str]:
    m = _FRONT_MATTER.match(md)
    if not m:
        raise ValueError("missing YAML front-matter")
    fm = yaml.safe_load(m.group("fm")) or {}
    body = md[m.end():]
    return fm, body


def _artifact_for_id(doc_id: str) -> str:
    m = _ARTIFACT_FROM_ID.search(doc_id or "")
    if not m:
        raise ValueError(f"cannot infer artifact from id={doc_id!r}")
    return m.group(1).lower()


def _load_schema(artifact: str) -> tuple[dict, RefResolver]:
    schema_path = SCHEMAS_DIR / "solution" / f"{artifact}.json"
    schema = json.loads(_read_text(schema_path))
    resolver = RefResolver(
        base_uri=schema_path.as_uri(),
        referrer=schema,
    )
    return schema, resolver


def _load_outline(artifact: str) -> dict:
    outline_path = TEMPLATES_DIR / "solution" / f"{artifact}.outline.yaml"
    return yaml.safe_load(_read_text(outline_path)) or {}


def _validate_schema(fm: dict, schema: dict, resolver: RefResolver) -> list[LintError]:
    validator = Draft202012Validator(schema, resolver=resolver)
    errors: list[LintError] = []
    for err in validator.iter_errors(fm):
        loc = "/" + "/".join(str(p) for p in err.absolute_path) if err.absolute_path else "/"
        errors.append(LintError(kind="schema", location=loc, message=err.message))
    return errors


def _validate_outline(body: str, outline: dict) -> list[LintError]:
    required = list(outline.get("required_h1") or [])
    headings = [h for level, h in parse_headings(body) if level == "h1"]
    errors: list[LintError] = []

    # Check presence and order.
    idx = 0
    for req in required:
        try:
            found = headings.index(req, idx)
            idx = found + 1
        except ValueError:
            errors.append(LintError(
                kind="outline",
                location=req,
                message=f"missing required H1 heading: {req!r}",
            ))

    # Content rules.
    for rule in outline.get("content_rules") or []:
        section = rule.get("section")
        include = rule.get("require_plantuml_include")
        if include and section in headings:
            section_text = _section_body(body, section)
            if include not in section_text:
                errors.append(LintError(
                    kind="outline",
                    location=section,
                    message=f"section {section!r} must contain a PlantUML block with !include {include}",
                ))
    return errors


def _section_body(md: str, h1: str) -> str:
    """Return the text under a given H1 up to the next H1."""
    pattern = re.compile(rf"(?ms)^# {re.escape(h1)}\s*$(.*?)(?=^# |\Z)")
    m = pattern.search(md)
    return m.group(1) if m else ""


def lint_doc(path: Path) -> list[LintError]:
    md = _read_text(Path(path))
    fm, body = _split_front_matter(md)
    artifact = _artifact_for_id(fm.get("id", ""))
    schema, resolver = _load_schema(artifact)
    outline = _load_outline(artifact)

    errors = _validate_schema(fm, schema, resolver)
    errors += _validate_outline(body, outline)
    return errors
```

- [ ] **Step 2: Run the tests to verify they pass**

Run: `pytest tests/test_schema_lint.py -v`
Expected: 5 passed.

- [ ] **Step 3: Run all tests**

Run: `pytest -v`
Expected: 9 passed (4 outline + 5 schema-lint).

- [ ] **Step 4: Run ruff**

Run: `ruff check . && ruff format --check .`
Expected: no errors. Fix any with `ruff format .` then re-run.

- [ ] **Step 5: Add CLI shim `ci/schema-lint.py`**

```python
#!/usr/bin/env python3
# ci/schema-lint.py
"""CLI: schema-lint.py <path-to-md> [<path-to-md> ...]"""

from __future__ import annotations

import sys
from pathlib import Path

from ci.schema_lint import lint_doc


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: schema-lint.py <doc.md> [...]", file=sys.stderr)
        return 2
    rc = 0
    for arg in argv:
        path = Path(arg)
        try:
            errors = lint_doc(path)
        except Exception as exc:
            print(f"{path}: ERROR: {exc}", file=sys.stderr)
            rc = 1
            continue
        if errors:
            rc = 1
            for e in errors:
                print(f"{path}: {e.kind}: {e.location}: {e.message}", file=sys.stderr)
        else:
            print(f"{path}: OK")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
```

Make it executable:
```bash
chmod +x ci/schema-lint.py
```

- [ ] **Step 6: Verify CLI works on fixtures**

Run:
```bash
python ci/schema-lint.py tests/fixtures/valid_hld.md
```
Expected output: `tests/fixtures/valid_hld.md: OK`

Run:
```bash
python ci/schema-lint.py tests/fixtures/invalid_hld_missing_owner.md ; echo "rc=$?"
```
Expected: an error line mentioning `owner` and `rc=1`.

- [ ] **Step 7: Commit (green phase)**

```bash
git add ci/schema_lint.py ci/schema-lint.py
git commit -m "feat(schema-lint): implement validator + CLI shim"
```

---

## Task 14: PlantUML render script

**Files:**
- Create: `ci/plantuml-render.sh`

- [ ] **Step 1: Write the script**

```bash
#!/usr/bin/env bash
# ci/plantuml-render.sh — render a PlantUML file to PNG using the official Docker image.
# Usage: ci/plantuml-render.sh <input.puml> <output.png>

set -euo pipefail

input="${1:?usage: plantuml-render.sh <input.puml> <output.png>}"
output="${2:?usage: plantuml-render.sh <input.puml> <output.png>}"

if [[ ! -f "$input" ]]; then
  echo "input not found: $input" >&2
  exit 1
fi

abs_in=$(cd "$(dirname "$input")" && pwd)/$(basename "$input")
abs_out_dir=$(cd "$(dirname "$output")" && pwd)
abs_out="${abs_out_dir}/$(basename "$output")"

docker run --rm \
  -v "${abs_in}:/work/in.puml:ro" \
  -v "${abs_out_dir}:/work/out" \
  plantuml/plantuml:1.2024.3 \
  -tpng -o /work/out /work/in.puml

# PlantUML preserves the input basename; rename if needed.
generated="${abs_out_dir}/$(basename "${input%.*}").png"
if [[ "$generated" != "$abs_out" ]]; then
  mv "$generated" "$abs_out"
fi
echo "wrote $abs_out"
```

Make executable:
```bash
chmod +x ci/plantuml-render.sh
```

- [ ] **Step 2: Run on the fixture (smoke test)**

Run: `bash ci/plantuml-render.sh tests/fixtures/diagram.puml /tmp/diagram.png`
Expected: `wrote /tmp/diagram.png` and the file exists.

(If Docker is not available locally, verify the script syntax with `bash -n ci/plantuml-render.sh` and rely on CI to run it.)

- [ ] **Step 3: Commit**

```bash
git add ci/plantuml-render.sh
git commit -m "feat(ci): add PlantUML render script (Docker-based)"
```

---

## Task 15: GitHub Actions CI

**Files:**
- Create: `.github/workflows/ci.yml`

- [ ] **Step 1: Write CI workflow**

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements-dev.txt
      - run: ruff check .
      - run: ruff format --check .
      - run: pytest -v
      - name: schema-lint fixtures
        run: |
          python ci/schema-lint.py tests/fixtures/valid_hld.md

  plantuml-render:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Render fixture diagram
        run: bash ci/plantuml-render.sh tests/fixtures/diagram.puml /tmp/diagram.png
      - name: Upload diagram
        uses: actions/upload-artifact@v4
        with:
          name: smoke-diagram
          path: /tmp/diagram.png
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: add lint+test+plantuml workflow"
```

---

## Task 16: End-to-end smoke and final commit

- [ ] **Step 1: Run full test suite**

Run: `make test`
Expected: 9 passed (4 outline + 5 schema-lint).

- [ ] **Step 2: Run schema-lint over all valid fixtures**

Run: `make schema-lint`
Expected: each `tests/fixtures/valid_*.md` prints `OK`.

- [ ] **Step 3: Run lint**

Run: `make lint`
Expected: no errors.

- [ ] **Step 4: Verify directory tree**

Run: `find . -type f -not -path './.git/*' -not -path './.pytest_cache/*' -not -path './.ruff_cache/*' | sort`
Expected: matches the file structure table at the top of this plan.

- [ ] **Step 5: Tag completion and update plan checkbox**

```bash
git tag plan-a-complete
```

Mark this plan's section complete in any tracking spreadsheet.

---

## Verification

After all tasks complete:

- `make test` → 9 passed
- `make lint` → clean
- `make schema-lint` → all valid fixtures pass
- `make plantuml` → PNG written to `/tmp/diagram.png`
- CI on a fresh PR → green
- All four solution templates exist with matching schema + outline files

This unblocks Plan B (MCP server core) — the templates and `ci/schema_lint.py` are imported there as `validate_doc`'s backbone.
