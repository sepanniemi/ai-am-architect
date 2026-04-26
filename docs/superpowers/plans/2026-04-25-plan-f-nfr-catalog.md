# Plan F — NFR catalog bootstrap + lint

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the `nfr-catalog` repository — a freestanding git repo organized by FURPS+ — with a JSON Schema for NFR front-matter, ten starter NFRs, and CI that lints every NFR against the schema and verifies that NFR ids referenced from solution-arch docs resolve to a catalog entry. End state: the MCP server can index this repo (Plan D's SCM polling); `find_relevant_nfrs(uri)` returns matching NFRs against fixture HLDs.

**Architecture:** New repository (sibling of `ai-architect-tools`). Single Apache-2.0 codebase. The repo is data-first — most files are markdown — but ships two small Python utilities: `ci/nfr-lint.py` (validates a single NFR file against `schemas/nfr.json`) and `ci/nfr-id-check.py` (scans a target directory of solution-arch markdown for `nfrs:` references and asserts each id exists in this catalog). FURPS+ structure mirrors the spec: five top-level categories plus a `constraints/` subdir with four buckets.

**Tech Stack:** Python 3.11+ (`jsonschema`, `pyyaml`), GitHub Actions for CI. No runtime dependency on `ai-architect-tools` — the lint utilities are stand-alone so the catalog is independently usable.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §3 (decision #5: FURPS+), §6.2 (`nfr-catalog/` layout), §8 (NFR file format), §15 (`nfr-catalog/<furps-categories>/...` + `nfr-catalog/schemas/nfr.json`).

## Dependencies

- **Plan A** for the `_common/types.json` `NfrId` pattern (copied here so the catalog repo is stand-alone).
- **Plan D** for the SCM polling that indexes the catalog as a `kind: nfr` content repo.

## File structure

The catalog lives in its own git repository. Create it as a sibling of `ai-architect-tools`:

```
nfr-catalog/                          # NEW REPO (git init at this path)
├── LICENSE                           # Apache-2.0
├── README.md
├── CONTRIBUTING.md
├── Makefile                          # `make lint`, `make id-check`
├── pyproject.toml                    # tooling root
├── requirements-dev.txt
├── .gitignore
├── .github/workflows/ci.yml
├── ci/
│   ├── __init__.py
│   ├── nfr-lint.py                   # CLI wrapper
│   ├── nfr_lint.py                   # impl
│   └── nfr_id_check.py               # impl + CLI
├── schemas/
│   └── nfr.json                      # NFR front-matter schema
├── functionality/
│   ├── NFR-FUNC-001.md
│   └── NFR-FUNC-002.md
├── usability/
│   └── NFR-USAB-001.md
├── reliability/
│   ├── NFR-REL-001.md
│   └── NFR-REL-002.md
├── performance/
│   ├── NFR-PERF-014.md               # the canonical fixture used in Plans A/C
│   └── NFR-PERF-022.md
├── supportability/
│   └── NFR-SUPP-001.md
└── constraints/
    ├── design/
    │   └── NFR-CONSTR-DESIGN-001.md
    └── implementation/
        └── NFR-CONSTR-IMPL-001.md
```

Ten starter NFRs span all FURPS+ categories so downstream skills have realistic search targets.

---

## Task 1: Initialize the repo

**Files:** all listed above except the NFRs and CI scripts.

- [ ] **Step 1: Create and init the repo**

```bash
cd ..   # parent of ai-architect-tools
mkdir nfr-catalog
cd nfr-catalog
git init
```

- [ ] **Step 2: Drop in LICENSE, README, CONTRIBUTING**

`LICENSE`: full Apache-2.0 verbatim from <https://www.apache.org/licenses/LICENSE-2.0.txt>, with copyright line `Copyright 2026 Esa Sepänniemi and contributors`.

`README.md`:

```markdown
# A(I) am Architect — NFR Catalog

Curated FURPS+ Non-Functional Requirements for use with the
[A(I) am Architect](https://github.com/sepanniemi/ai-am-architect)
toolkit.

Each NFR is a markdown file with YAML front-matter validated by
`schemas/nfr.json`. Solution-architecture documents reference NFRs by
id (e.g. `NFR-PERF-014`); the MCP server indexes this catalog and
`find_relevant_nfrs(uri)` returns matching entries.

## Layout

FURPS+ categories at the top level:

- `functionality/` — required behaviour beyond happy-path
- `usability/`     — UX guarantees
- `reliability/`   — availability, MTBF, recovery
- `performance/`   — latency, throughput, capacity
- `supportability/`— maintainability, observability, deployability
- `constraints/`   — design / implementation / interface / physical (FURPS "+")

## Running checks locally

```bash
pip install -r requirements-dev.txt
make lint            # validate every NFR against schemas/nfr.json
make id-check DIR=../my-solution-arch   # verify referenced ids resolve
```

## License

Apache-2.0.
```

`CONTRIBUTING.md`:

```markdown
# Contributing

Pull requests welcome. Each PR should:

- Add or modify an NFR file in the appropriate FURPS+ category.
- Use a unique id of the form `NFR-<CAT>-<NNN>`.
- Include `description`, `rationale`, and a quantitative `fit_criterion`.
- Set `status: active` for production NFRs; `proposed` while under review.

CI runs `make lint` on every PR.
```

- [ ] **Step 3: `.gitignore`, `pyproject.toml`, `requirements-dev.txt`, `Makefile`**

`.gitignore`:

```gitignore
__pycache__/
*.pyc
.venv/
.pytest_cache/
.ruff_cache/
.DS_Store
```

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "nfr-catalog-tools"
version = "0.0.0-dev"
description = "Lint utilities for the A(I) am Architect NFR Catalog"
requires-python = ">=3.11"
license = { text = "Apache-2.0" }

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "N", "RUF"]
```

`requirements-dev.txt`:

```text
jsonschema==4.21.1
pyyaml==6.0.1
ruff==0.3.4
pytest==8.0.2
```

`Makefile`:

```makefile
.PHONY: lint id-check test

lint:
	@find . -path ./constraints -prune -o -name 'NFR-*.md' -print -o -path './constraints' -prune | true
	@python ci/nfr-lint.py $$(find . -name 'NFR-*.md')

id-check:
	@if [ -z "$(DIR)" ]; then echo "usage: make id-check DIR=<solution-arch-path>"; exit 2; fi
	python -m ci.nfr_id_check --catalog . --solutions "$(DIR)"

test:
	pytest -q
```

- [ ] **Step 4: Initial commit**

```bash
git add LICENSE README.md CONTRIBUTING.md .gitignore pyproject.toml requirements-dev.txt Makefile
git commit -m "chore: bootstrap nfr-catalog repo (Apache-2.0, README, tooling root)"
```

---

## Task 2: NFR JSON Schema

**Files:**
- Create: `schemas/nfr.json`

- [ ] **Step 1: Write schema**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sepanniemi/nfr-catalog/schemas/nfr.json",
  "title": "FURPS+ NFR front-matter",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "id", "furps_category", "title", "description",
    "rationale", "fit_criterion", "priority", "status", "schema_version"
  ],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^NFR-[A-Z]{3,8}-[0-9]{3}$"
    },
    "furps_category": {
      "type": "string",
      "enum": [
        "Functionality", "Usability", "Reliability",
        "Performance", "Supportability", "Constraints"
      ]
    },
    "furps_subcategory": { "type": "string" },
    "title": { "type": "string", "minLength": 5, "maxLength": 200 },
    "description": { "type": "string", "minLength": 10 },
    "rationale": { "type": "string", "minLength": 5 },
    "fit_criterion": { "type": "string", "minLength": 5 },
    "priority": { "type": "string", "enum": ["must", "should", "could", "wont"] },
    "source": { "type": "string" },
    "applies_to": {
      "type": "array",
      "items": { "type": "string", "pattern": "^[a-z]+:[A-Za-z0-9*_-]+$" },
      "default": []
    },
    "status": { "type": "string", "enum": ["active", "retired", "proposed"] },
    "schema_version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+$" }
  },
  "allOf": [
    {
      "if":   { "properties": { "furps_category": { "const": "Constraints" } } },
      "then": { "required": ["furps_subcategory"],
                "properties": { "furps_subcategory": { "enum": ["Design", "Implementation", "Interface", "Physical"] } } }
    }
  ]
}
```

- [ ] **Step 2: Commit**

```bash
git add schemas/nfr.json
git commit -m "feat(schema): add FURPS+ NFR front-matter JSON Schema"
```

---

## Task 3: nfr-lint utility — failing tests

**Files:**
- Create: `ci/__init__.py` (empty), `ci/nfr_lint.py` skeleton, `tests/test_nfr_lint.py`, `tests/fixtures/valid_perf.md`, `tests/fixtures/invalid_missing_fit.md`, `tests/fixtures/invalid_constraint_no_subcat.md`

- [ ] **Step 1: Write fixtures**

`tests/fixtures/valid_perf.md`:

```markdown
---
id: NFR-PERF-999
furps_category: Performance
furps_subcategory: Latency
title: "Sample latency NFR"
description: "A test NFR for the lint suite."
rationale: "Used by CI."
fit_criterion: "p95 latency <= 250ms at 500 RPS for 5 minutes."
priority: must
status: active
schema_version: "1.0"
---

# Description

# Verification
```

`tests/fixtures/invalid_missing_fit.md`: same as above with `fit_criterion` removed.

`tests/fixtures/invalid_constraint_no_subcat.md`:

```markdown
---
id: NFR-CONSTR-001
furps_category: Constraints
title: "Constraint without subcategory"
description: "Should fail conditional schema."
rationale: "Test."
fit_criterion: "n/a"
priority: must
status: active
schema_version: "1.0"
---

# Description
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_nfr_lint.py
"""Tests for ci.nfr_lint.lint_nfr."""

from pathlib import Path

import pytest

from ci.nfr_lint import LintError, lint_nfr

FIX = Path(__file__).parent / "fixtures"


def test_valid_returns_no_errors():
    assert lint_nfr(FIX / "valid_perf.md") == []


def test_missing_fit_criterion_yields_schema_error():
    errs = lint_nfr(FIX / "invalid_missing_fit.md")
    assert any("fit_criterion" in e.message for e in errs)


def test_constraints_without_subcategory_fails():
    errs = lint_nfr(FIX / "invalid_constraint_no_subcat.md")
    assert any("furps_subcategory" in e.message for e in errs)


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        lint_nfr(FIX / "nope.md")
```

- [ ] **Step 3: Empty `ci/__init__.py`**

```python
```

- [ ] **Step 4: Run (red) + commit**

Run: `pytest tests/test_nfr_lint.py -v`
Expected: import error.

```bash
git add ci/__init__.py tests/ schemas/
git commit -m "test(nfr-lint): add fixtures + failing schema tests"
```

---

## Task 4: nfr-lint utility — implementation

**Files:**
- Create: `ci/nfr_lint.py`, `ci/nfr-lint.py` (CLI shim)

- [ ] **Step 1: Implement `ci/nfr_lint.py`**

```python
# ci/nfr_lint.py
"""Validate a single NFR markdown file against schemas/nfr.json."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = REPO_ROOT / "schemas" / "nfr.json"

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class LintError:
    location: str
    message: str


def _load_front_matter(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(path)
    text = path.read_text(encoding="utf-8")
    m = _FRONT_MATTER.match(text)
    if not m:
        raise ValueError(f"{path}: missing YAML front-matter")
    return yaml.safe_load(m.group("fm")) or {}


def lint_nfr(path: Path) -> list[LintError]:
    fm = _load_front_matter(Path(path))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errs: list[LintError] = []
    for err in validator.iter_errors(fm):
        loc = "/" + "/".join(str(p) for p in err.absolute_path) if err.absolute_path else "/"
        errs.append(LintError(location=loc, message=err.message))
    return errs
```

- [ ] **Step 2: Implement `ci/nfr-lint.py` (CLI)**

```python
#!/usr/bin/env python3
"""ci/nfr-lint.py — usage: nfr-lint.py <NFR-*.md> [...]"""

from __future__ import annotations

import sys
from pathlib import Path

from ci.nfr_lint import lint_nfr


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: nfr-lint.py <NFR-*.md> [...]", file=sys.stderr)
        return 2
    rc = 0
    for arg in argv:
        path = Path(arg)
        try:
            errs = lint_nfr(path)
        except Exception as exc:
            print(f"{path}: ERROR: {exc}", file=sys.stderr); rc = 1; continue
        if errs:
            rc = 1
            for e in errs:
                print(f"{path}: {e.location}: {e.message}", file=sys.stderr)
        else:
            print(f"{path}: OK")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
```

Make executable: `chmod +x ci/nfr-lint.py`.

- [ ] **Step 3: Run (green) + commit**

Run: `pytest tests/test_nfr_lint.py -v`
Expected: 4 passed.

```bash
git add ci/nfr_lint.py ci/nfr-lint.py
git commit -m "feat(nfr-lint): implement single-file lint + CLI shim"
```

---

## Task 5: Authoring the 10 starter NFRs

**Files:** ten NFR markdown files across the FURPS+ tree.

- [ ] **Step 1: `functionality/NFR-FUNC-001.md`**

```markdown
---
id: NFR-FUNC-001
furps_category: Functionality
title: "Idempotent write APIs"
description: "All public mutation endpoints accept and honour an Idempotency-Key header."
rationale: "Clients must safely retry on transient failures without producing duplicate effects."
fit_criterion: "Two writes within 24 hours sharing the same Idempotency-Key produce one logical change."
priority: must
status: active
applies_to: ["service:*-api"]
schema_version: "1.0"
---

# Description

Public POST/PUT/PATCH endpoints accept `Idempotency-Key`. Replays return
the same outcome without re-invoking side effects.

# Verification

Integration tests submit identical key/payload pairs and assert a single
state change.
```

- [ ] **Step 2: `functionality/NFR-FUNC-002.md`**

```markdown
---
id: NFR-FUNC-002
furps_category: Functionality
title: "Audit log for all state changes"
description: "Every mutation produces a structured audit row capturing actor, target, action, and correlation id."
rationale: "Required for forensic review and compliance."
fit_criterion: "100% of write operations measured over a 24h window emit an audit row."
priority: must
status: active
schema_version: "1.0"
---

# Description

Mutations are paired with audit rows pushed to the corporate SIEM.

# Verification

Daily reconciliation job compares mutation counts vs audit-row counts;
deviation > 0.1% pages on-call.
```

- [ ] **Step 3: `usability/NFR-USAB-001.md`**

```markdown
---
id: NFR-USAB-001
furps_category: Usability
title: "Single sign-on via corporate IdP"
description: "End-users authenticate via the corporate OIDC provider; no service-local passwords."
rationale: "Reduces credential sprawl and enforces central session policy."
fit_criterion: "100% of human-facing entry points only accept OIDC bearer tokens issued by the corporate IdP."
priority: must
status: active
schema_version: "1.0"
---

# Description

Authentication delegates to the corporate IdP. Service accounts use
narrow scopes.

# Verification

Penetration test confirms no alternative login paths.
```

- [ ] **Step 4: `reliability/NFR-REL-001.md`**

```markdown
---
id: NFR-REL-001
furps_category: Reliability
furps_subcategory: Availability
title: "Tier-1 availability 99.9%"
description: "Tier-1 services maintain 99.9% rolling 30-day availability."
rationale: "SLA commitment to enterprise customers."
fit_criterion: "Synthetic probes hit each Tier-1 endpoint every 60s; <= 43m downtime per 30 days."
priority: must
status: active
applies_to: ["tier:1"]
schema_version: "1.0"
---

# Description

Tier-1 SLO. Error budget is 0.1% per 30-day window.

# Verification

Probes report SLO burn to the SRE dashboard. Burn-rate alerts on 1h and 6h windows.
```

- [ ] **Step 5: `reliability/NFR-REL-002.md`**

```markdown
---
id: NFR-REL-002
furps_category: Reliability
furps_subcategory: Recovery
title: "RTO 30 min, RPO 5 min"
description: "Recoveries complete within 30 min of declared incident; data loss capped at 5 min."
rationale: "Customer-facing data must survive zonal failure."
fit_criterion: "Quarterly DR drill recovers Tier-1 services within 30m, replays within 5m of last commit."
priority: must
status: active
schema_version: "1.0"
---

# Description

Cross-zone replication and tested runbooks.

# Verification

Quarterly DR exercise; report with timing breakdown.
```

- [ ] **Step 6: `performance/NFR-PERF-014.md`** (canonical fixture)

```markdown
---
id: NFR-PERF-014
furps_category: Performance
furps_subcategory: Latency
title: "Checkout API p95 latency"
description: "Checkout completes within 250ms p95 at peak load."
rationale: "Customer SLA and conversion."
fit_criterion: "p95 latency <= 250ms at 500 RPS over a 5-minute window, monthly."
priority: must
source: "Compliance Office"
applies_to: ["domain:payments", "service:*-api"]
status: active
schema_version: "1.0"
---

# Description

Checkout latency is measured at the public ingress.

# Verification

Monthly load test in staging mirrors production traffic shape.
```

- [ ] **Step 7: `performance/NFR-PERF-022.md`**

```markdown
---
id: NFR-PERF-022
furps_category: Performance
furps_subcategory: Throughput
title: "Order ingestion sustained 1000 orders/min"
description: "The order ingestion path sustains 1000 orders/min for 60 minutes without backlog growth."
rationale: "Holiday peak."
fit_criterion: "Queue depth at the end of the test is <= depth at the start ± 5%."
priority: should
status: active
schema_version: "1.0"
---

# Description

Ingestion is autoscaled; consumer lag is the SLI.

# Verification

Annual peak-test in staging.
```

- [ ] **Step 8: `supportability/NFR-SUPP-001.md`**

```markdown
---
id: NFR-SUPP-001
furps_category: Supportability
title: "Structured logging with correlation ids"
description: "All services emit structured JSON logs carrying a correlation id propagated end-to-end."
rationale: "Cross-service debugging and trace-log correlation."
fit_criterion: "100% of error-level logs in production include a correlation_id field."
priority: must
status: active
schema_version: "1.0"
---

# Description

Logs use the corporate JSON schema; correlation propagated via W3C Trace Context.

# Verification

CI lint over recent log samples; grep ratio of correlation_id presence.
```

- [ ] **Step 9: `constraints/design/NFR-CONSTR-DESIGN-001.md`**

```markdown
---
id: NFR-CONSTR-DESIGN-001
furps_category: Constraints
furps_subcategory: Design
title: "Stateless services where feasible"
description: "Default to stateless container services; document any state ownership in LLD."
rationale: "Reduces blast radius and simplifies horizontal scaling."
fit_criterion: "Every container labelled stateful in LLD includes an explicit replication / DR strategy."
priority: must
status: active
schema_version: "1.0"
---

# Description

State is the exception, not the default.

# Verification

LLD review confirms each stateful container declares strategy.
```

- [ ] **Step 10: `constraints/implementation/NFR-CONSTR-IMPL-001.md`**

```markdown
---
id: NFR-CONSTR-IMPL-001
furps_category: Constraints
furps_subcategory: Implementation
title: "Approved language list"
description: "New services are written in Java, Kotlin, Python, or Go."
rationale: "Operational tooling and skill availability."
fit_criterion: "Architecture review board approval required for any deviation."
priority: must
status: active
schema_version: "1.0"
---

# Description

Approved-language constraint applies to net-new services.

# Verification

Architecture review board sign-off ledger.
```

- [ ] **Step 11: Run lint over all NFRs**

Run: `make lint`
Expected: every `NFR-*.md` prints `OK`.

- [ ] **Step 12: Commit**

```bash
git add functionality/ usability/ reliability/ performance/ supportability/ constraints/
git commit -m "feat(nfr): add 10 starter NFRs across FURPS+ categories"
```

---

## Task 6: nfr-id-check utility — failing tests

**Files:**
- Create: `tests/test_nfr_id_check.py`, `tests/fixtures/solutions/`

- [ ] **Step 1: Add a sample solution-arch fixture**

`tests/fixtures/solutions/sample-hld.md`:

```markdown
---
id: SOL-sample-HLD
title: "Sample HLD"
status: draft
owner: tester
solution_slug: sample
nfrs:
  - NFR-PERF-014
  - NFR-DOES-NOT-EXIST-001
schema_version: "1.0"
---

# Context (C4 L1)
```

- [ ] **Step 2: Write failing tests**

```python
# tests/test_nfr_id_check.py
"""Tests for ci.nfr_id_check.scan."""

from pathlib import Path

from ci.nfr_id_check import IdCheckReport, scan

FIX = Path(__file__).parent / "fixtures"
CATALOG_ROOT = Path(__file__).resolve().parent.parent


def test_scan_reports_unknown_ids():
    report: IdCheckReport = scan(catalog_root=CATALOG_ROOT, solutions_root=FIX / "solutions")
    assert "NFR-PERF-014" in report.found
    assert "NFR-DOES-NOT-EXIST-001" in report.unresolved


def test_scan_returns_zero_when_all_ids_resolve(tmp_path: Path):
    s = tmp_path / "ok.md"
    s.write_text("---\nnfrs: [NFR-PERF-014]\n---\n# x\n", encoding="utf-8")
    report = scan(catalog_root=CATALOG_ROOT, solutions_root=tmp_path)
    assert report.unresolved == set()
```

- [ ] **Step 3: Run (red) + commit**

Run: `pytest tests/test_nfr_id_check.py -v`
Expected: import error.

```bash
git add tests/test_nfr_id_check.py tests/fixtures/solutions/
git commit -m "test(nfr-id-check): add failing scan tests"
```

---

## Task 7: nfr-id-check utility — implementation

**Files:**
- Create: `ci/nfr_id_check.py`

- [ ] **Step 1: Implement**

```python
# ci/nfr_id_check.py
"""Verify that NFR ids referenced from solution-arch markdown exist in the catalog."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)
_NFR_ID = re.compile(r"^NFR-[A-Z]{3,8}-[0-9]{3}$")


@dataclass
class IdCheckReport:
    found: set[str] = field(default_factory=set)
    unresolved: set[str] = field(default_factory=set)


def _catalog_ids(catalog_root: Path) -> set[str]:
    out: set[str] = set()
    for path in catalog_root.rglob("NFR-*.md"):
        text = path.read_text(encoding="utf-8")
        m = _FRONT_MATTER.match(text)
        if not m:
            continue
        fm = yaml.safe_load(m.group("fm")) or {}
        rid = fm.get("id")
        if isinstance(rid, str) and _NFR_ID.match(rid):
            out.add(rid)
    return out


def _referenced_ids(solutions_root: Path) -> set[str]:
    out: set[str] = set()
    for path in solutions_root.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        m = _FRONT_MATTER.match(text)
        if not m:
            continue
        fm = yaml.safe_load(m.group("fm")) or {}
        for rid in fm.get("nfrs", []) or []:
            if isinstance(rid, str):
                out.add(rid)
    return out


def scan(*, catalog_root: Path, solutions_root: Path) -> IdCheckReport:
    catalog = _catalog_ids(catalog_root)
    refs = _referenced_ids(solutions_root)
    return IdCheckReport(
        found=refs & catalog,
        unresolved=refs - catalog,
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="nfr-id-check")
    parser.add_argument("--catalog", type=Path, default=Path.cwd())
    parser.add_argument("--solutions", type=Path, required=True)
    args = parser.parse_args(argv)
    report = scan(catalog_root=args.catalog, solutions_root=args.solutions)
    if report.unresolved:
        for rid in sorted(report.unresolved):
            print(f"unresolved: {rid}", file=sys.stderr)
        return 1
    print(f"ok: {len(report.found)} ids resolved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
```

- [ ] **Step 2: Run + commit**

Run: `pytest tests/test_nfr_id_check.py -v`
Expected: 2 passed.

```bash
git add ci/nfr_id_check.py
git commit -m "feat(nfr-id-check): implement scan + CLI"
```

---

## Task 8: GitHub Actions CI

**Files:**
- Create: `.github/workflows/ci.yml`

- [ ] **Step 1: Write workflow**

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
        with: { python-version: "3.11" }
      - run: pip install -r requirements-dev.txt
      - run: ruff check .
      - run: pytest -v
      - name: lint every NFR
        run: |
          set -e
          for f in $(find . -name 'NFR-*.md'); do
            python ci/nfr-lint.py "$f"
          done
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: add lint + test workflow for nfr-catalog"
```

---

## Task 9: Final verify + tag

- [ ] **Step 1: Full local check**

Run: `make lint && make test`
Expected: every NFR validates; pytest passes (~6 tests).

- [ ] **Step 2: Verify the catalog is indexable by the MCP**

In the `ai-architect-tools` checkout, point a content_repo at the local
`nfr-catalog` checkout (pre-Plan-D shortcut: just symlink it under
`AIA_LOCAL_REPOS`):

```bash
export AIA_LOCAL_REPOS="nfr-catalog=$(realpath ../nfr-catalog)"
```

Then run the MCP server and call:

```python
# in a Python REPL or skill
search_docs("checkout latency")
```

Expected: a hit on `arch://nfr-catalog/performance/NFR-PERF-014.md`.

- [ ] **Step 3: Tag**

```bash
git tag plan-f-complete
```

- [ ] **Step 4: Push + create the GitHub repo**

```bash
gh repo create sepanniemi/nfr-catalog --public --source=. --remote=origin --push
```

(If `gh` is not installed, create the repo via the web UI and `git remote add origin ...; git push -u origin main`.)

---

## Verification

- `make lint` → all 10 NFRs OK.
- `make test` → all green.
- `make id-check DIR=tests/fixtures/solutions` exits non-zero with a clear `unresolved: NFR-DOES-NOT-EXIST-001` message.
- The MCP indexes the repo (after Plan D wires SCM polling against this repo's URL).
- `find_relevant_nfrs(arch://sample/payments-hld.md)` returns `NFR-PERF-014` from this catalog.

This unblocks Plan G (skills), specifically `generate-section` and `review-doc`, which surface relevant NFRs from this catalog.
