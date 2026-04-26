# Plan H — Packaging, CLI polish, and OSS release engineering

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the working laptop stack into something a third party can install in under 60 seconds: `pipx install ai-architect-mcp`, `ai-architect init`, `ai-architect serve`. Bundle templates and schemas as package data so the install is self-contained. Add `ai-architect status` and `ai-architect doctor` for diagnostics. Publish a TestPyPI build on every release tag and a container image to the GitHub Container Registry. Polish the repo-root README and contributor metadata for OSS launch.

**Architecture:** No new server features in this plan — only packaging, distribution, and developer-experience polish. The `ai-architect` Click CLI gains two new subcommands (`status`, `doctor`) backed by lightweight checks (config + connectivity + tool listing). Setuptools picks up `templates/` and `schemas/` via `package-data`; a small `tools/sync_package_data.py` script copies them into `mcp_server/src/ai_architect_mcp/` at build time so installed users get the same templates contributors edit. CI gains two release jobs (PyPI test/prod via OIDC trusted publishing, GHCR image) gated on `v*` tags.

**Tech Stack:** Python 3.11+, `setuptools` with `setuptools_scm` for VCS-based versioning, `build`, `twine`, GitHub Actions `pypa/gh-action-pypi-publish`, `docker/build-push-action`. No new runtime deps.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §13.1 (laptop mode), §18 (project metadata: license, repo files, examples, release engineering — PyPI + GHCR).

## Dependencies

- **Plans A–G** all complete. Packaging is the last v0 step.

## File structure

| Path | Responsibility |
|---|---|
| `tools/sync_package_data.py` | Copies `templates/` + `schemas/` into the package source tree |
| `mcp_server/pyproject.toml` | (modify) setuptools-scm versioning, classifiers, package-data |
| `mcp_server/src/ai_architect_mcp/cli.py` | (modify) add `status` + `doctor` subcommands |
| `mcp_server/src/ai_architect_mcp/_doctor.py` | Diagnostic checks |
| `mcp_server/tests/test_cli_doctor.py` | Tests for `doctor` |
| `Dockerfile` | Slim Python image for the MCP server |
| `.github/workflows/release.yml` | Tag-driven PyPI + GHCR publish |
| `.github/workflows/ci.yml` | (modify) add `python -m build --wheel` smoke |
| `README.md` | (modify) repo-root README expanded for OSS launch |
| `RELEASING.md` | Maintainer guide: how to cut a release |

---

## Task 1: Setuptools-scm + classifiers

**Files:**
- Modify: `mcp_server/pyproject.toml`

- [ ] **Step 1: Replace the static `version` with VCS-derived version**

Replace `version = "0.1.0"` with `dynamic = ["version"]` and add at the bottom:

```toml
[tool.setuptools_scm]
root = ".."
version_scheme = "guess-next-dev"
local_scheme = "no-local-version"
fallback_version = "0.0.0+unknown"
```

Add to `[build-system].requires`:

```toml
"setuptools-scm>=8",
```

- [ ] **Step 2: Add PyPI classifiers + project URLs**

```toml
[project]
# (existing fields above)
classifiers = [
  "Development Status :: 4 - Beta",
  "Intended Audience :: Developers",
  "Intended Audience :: Information Technology",
  "License :: OSI Approved :: Apache Software License",
  "Operating System :: OS Independent",
  "Programming Language :: Python :: 3",
  "Programming Language :: Python :: 3.11",
  "Programming Language :: Python :: 3.12",
  "Topic :: Software Development :: Documentation",
  "Topic :: Office/Business",
  "Typing :: Typed",
]
keywords = ["mcp", "architecture", "c4", "nfr", "claude-code", "copilot"]

[project.urls]
Homepage = "https://github.com/sepanniemi/ai-am-architect"
Repository = "https://github.com/sepanniemi/ai-am-architect"
Issues = "https://github.com/sepanniemi/ai-am-architect/issues"
Documentation = "https://github.com/sepanniemi/ai-am-architect/tree/main/docs"
```

- [ ] **Step 3: Verify VCS version flows through**

```bash
cd mcp_server
python -c "from importlib.metadata import version; import ai_architect_mcp"  # noqa
python -m build --wheel
ls dist/   # expect ai_architect_mcp-<auto-version>-py3-none-any.whl
```

- [ ] **Step 4: Commit**

```bash
git add mcp_server/pyproject.toml
git commit -m "chore(mcp): adopt setuptools-scm versioning + PyPI metadata"
```

---

## Task 2: Sync templates + schemas as package data

**Files:**
- Create: `tools/sync_package_data.py`
- Modify: `mcp_server/pyproject.toml`, `Makefile`

- [ ] **Step 1: Write the sync script**

```python
# tools/sync_package_data.py
"""Copy templates/ and schemas/ from repo root into the mcp_server package.

The MCP server resolves templates from $AIA_TOOLS_REPO at dev time and
from package-data when installed. This script keeps the in-package
copy in sync so `pipx install ai-architect-mcp` works out of the box
without requiring the user to clone the tools repo.
"""

from __future__ import annotations

import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC_TPL = REPO / "templates"
SRC_SCH = REPO / "schemas"
DST = REPO / "mcp_server" / "src" / "ai_architect_mcp"


def sync(tag: str, src: Path) -> None:
    dst = DST / tag
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    print(f"copied {src} -> {dst}")


def main() -> None:
    if not SRC_TPL.exists() or not SRC_SCH.exists():
        raise SystemExit("missing templates/ or schemas/ at repo root")
    sync("templates", SRC_TPL)
    sync("schemas", SRC_SCH)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Hook into `Makefile`**

Add target:

```makefile
sync-package-data:
	python tools/sync_package_data.py
```

And update `wheel`:

```makefile
wheel: sync-package-data
	cd mcp_server && python -m build --wheel
```

- [ ] **Step 3: Confirm package-data globs in `pyproject.toml`**

(already in Plan B):

```toml
[tool.setuptools.package-data]
ai_architect_mcp = ["templates/**/*", "schemas/**/*"]
```

- [ ] **Step 4: Run + smoke**

Run:
```bash
make wheel
pipx install --force mcp_server/dist/ai_architect_mcp-*.whl
ai-architect --help
```

Expected: install succeeds; `--help` lists `init`, `serve`, `status`, `doctor` (status/doctor land in Tasks 3–4).

- [ ] **Step 5: Commit**

```bash
git add tools/sync_package_data.py Makefile
git commit -m "build: sync templates+schemas into package data for pipx installs"
```

---

## Task 3: `ai-architect status` subcommand

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/cli.py`

- [ ] **Step 1: Add the command**

Append in `cli.py`:

```python
@main.command()
def status() -> None:
    """Print configuration summary, index size, audit log path."""
    from ai_architect_mcp.config import load_config
    cfg = load_config()
    click.echo(f"bind:        {cfg.mcp.bind}")
    click.echo(f"auth:        {cfg.mcp.auth}")
    click.echo(f"db_path:     {cfg.index.db_path}")
    if cfg.index.db_path.exists():
        click.echo(f"db size:     {cfg.index.db_path.stat().st_size} bytes")
    click.echo(f"content_repos: {len(cfg.content_repos)}")
    for r in cfg.content_repos:
        click.echo(f"  - {r.id} ({r.scm} -> {r.repo})")
```

- [ ] **Step 2: Manual smoke**

Run: `ai-architect status`
Expected: prints config summary without errors.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/cli.py
git commit -m "feat(cli): add ai-architect status (config + db summary)"
```

---

## Task 4: `ai-architect doctor` — failing tests + implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/_doctor.py`, `mcp_server/tests/test_cli_doctor.py`
- Modify: `mcp_server/src/ai_architect_mcp/cli.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_cli_doctor.py
"""Tests for ai_architect_mcp._doctor.run_checks."""

from pathlib import Path

import pytest

from ai_architect_mcp._doctor import CheckResult, run_checks


def test_passes_with_minimum_valid_config(tmp_config_dir: Path):
    (tmp_config_dir / "config.yaml").write_text(
        "mcp:\n  bind: 127.0.0.1:8765\n  auth: disabled\ncontent_repos: []\n",
        encoding="utf-8",
    )
    results = run_checks()
    assert all(isinstance(r, CheckResult) for r in results)
    assert all(r.ok for r in results if r.name in {"config", "templates_resolvable"})


def test_reports_missing_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AIA_CONFIG_DIR", str(tmp_path))
    results = run_checks()
    fail = next(r for r in results if r.name == "config")
    assert not fail.ok
    assert "config.yaml" in fail.message
```

- [ ] **Step 2: Implement `_doctor.py`**

```python
# mcp_server/src/ai_architect_mcp/_doctor.py
"""Self-diagnostic checks for ai-architect."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    message: str


def run_checks() -> list[CheckResult]:
    out: list[CheckResult] = []

    try:
        from ai_architect_mcp.config import load_config
        cfg = load_config()
        out.append(CheckResult("config", True, f"loaded; auth={cfg.mcp.auth}"))
    except Exception as exc:
        out.append(CheckResult("config", False, str(exc)))
        return out

    try:
        from ai_architect_mcp.templates import list_templates
        items = list_templates(level="solution")
        ok = len(items) >= 4
        out.append(CheckResult("templates_resolvable", ok, f"{len(items)} templates resolved"))
    except Exception as exc:
        out.append(CheckResult("templates_resolvable", False, str(exc)))

    try:
        from ai_architect_mcp.index.store import Store
        store = Store(db_path=cfg.index.db_path)
        store.init_schema()
        store.close()
        out.append(CheckResult("index_writable", True, str(cfg.index.db_path)))
    except Exception as exc:
        out.append(CheckResult("index_writable", False, str(exc)))

    return out
```

- [ ] **Step 3: Wire into CLI**

In `cli.py`:

```python
@main.command()
def doctor() -> None:
    """Run diagnostic checks. Exits non-zero on failure."""
    from ai_architect_mcp._doctor import run_checks
    results = run_checks()
    rc = 0
    for r in results:
        glyph = "OK" if r.ok else "FAIL"
        click.echo(f"[{glyph}] {r.name}: {r.message}")
        if not r.ok:
            rc = 1
    raise SystemExit(rc)
```

- [ ] **Step 4: Run + commit**

Run: `pytest mcp_server/tests/test_cli_doctor.py -v`
Expected: 2 passed.

```bash
git add mcp_server/src/ai_architect_mcp/_doctor.py mcp_server/tests/test_cli_doctor.py mcp_server/src/ai_architect_mcp/cli.py
git commit -m "feat(cli): add ai-architect doctor (config + templates + index checks)"
```

---

## Task 5: Dockerfile (GHCR image)

**Files:**
- Create: `Dockerfile`, `.dockerignore`

- [ ] **Step 1: Write the Dockerfile**

```dockerfile
# syntax=docker/dockerfile:1.7
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Pre-warm sentence-transformers model so containers start fast.
ARG MODEL=sentence-transformers/all-MiniLM-L6-v2

WORKDIR /app

# System deps for sqlite-vec build (none needed at runtime; both Python
# wheels are manylinux). Add curl+ca-certs for healthcheck convenience.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Install in two layers — deps then code — for cache friendliness.
COPY mcp_server/pyproject.toml mcp_server/README.md /app/mcp_server/
RUN pip install --upgrade pip build && \
    pip install ./mcp_server --no-deps && \
    pip install $(python -c "import tomllib,sys; d=tomllib.load(open('/app/mcp_server/pyproject.toml','rb'))['project']['dependencies']; print(' '.join(d))")

COPY templates/ /app/templates/
COPY schemas/  /app/schemas/
COPY mcp_server/ /app/mcp_server/

RUN python tools/sync_package_data.py || true && \
    pip install ./mcp_server --no-deps --force-reinstall

# Pre-warm the embedder (one-time download into the image).
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${MODEL}')"

EXPOSE 8765
USER 65532:65532
ENTRYPOINT ["ai-architect", "serve"]
```

- [ ] **Step 2: Write `.dockerignore`**

```
.git
.github
__pycache__
*.pyc
.venv
.pytest_cache
.ruff_cache
docs/superpowers/
nfr-catalog/
```

- [ ] **Step 3: Local build smoke**

```bash
docker build -t ai-architect-mcp:dev .
docker run --rm -p 8765:8765 ai-architect-mcp:dev --help || true
```

Expected: image builds; entrypoint listed.

- [ ] **Step 4: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "build: add Dockerfile (Python 3.12 slim, prewarmed embedder)"
```

---

## Task 6: Release workflow (PyPI trusted publishing + GHCR)

**Files:**
- Create: `.github/workflows/release.yml`, `RELEASING.md`

- [ ] **Step 1: Configure trusted publishing on PyPI**

(One-time, manual.) On <https://pypi.org/manage/account/publishing/> add
a pending publisher for project name `ai-architect-mcp`, repo
`sepanniemi/ai-am-architect`, workflow `release.yml`, env `pypi`.

Repeat for TestPyPI under env `testpypi` if you want a staging path.

- [ ] **Step 2: Write release workflow**

```yaml
name: release
on:
  push:
    tags: ["v*"]

permissions:
  contents: read
  id-token: write   # PyPI trusted publishing
  packages: write   # GHCR

jobs:
  pypi:
    runs-on: ubuntu-latest
    environment: pypi
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install build
      - run: python tools/sync_package_data.py
      - run: cd mcp_server && python -m build
      - uses: pypa/gh-action-pypi-publish@release/v1
        with:
          packages-dir: mcp_server/dist
          # OIDC trusted publishing — no API token needed.

  ghcr:
    runs-on: ubuntu-latest
    needs: pypi
    steps:
      - uses: actions/checkout@v4
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: |
            ghcr.io/sepanniemi/ai-architect-mcp:${{ github.ref_name }}
            ghcr.io/sepanniemi/ai-architect-mcp:latest
```

- [ ] **Step 3: Write `RELEASING.md`**

```markdown
# Releasing

The project follows semantic versioning. Tags drive releases.

## Cut a release

1. Make sure `main` is green.
2. Decide the version, e.g. `v0.2.0`.
3. Tag the commit:

   ```bash
   git tag -s v0.2.0 -m "v0.2.0"
   git push origin v0.2.0
   ```

4. CI runs `release.yml` and publishes:
   - `ai-architect-mcp` to PyPI (trusted publishing).
   - `ghcr.io/sepanniemi/ai-architect-mcp:<tag>` and `:latest` to GHCR.

## Pre-releases

Use a tag like `v0.2.0rc1`. Trusted publishing flag treats these as
pre-releases on PyPI.

## Hotfix branches

Maintain a hotfix branch off the relevant tag. Tag from there.
```

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/release.yml RELEASING.md
git commit -m "build: tag-driven PyPI + GHCR release pipeline"
```

---

## Task 7: Repo-root README sweep

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Replace the README with the OSS launch version**

```markdown
# A(I) am Architect

> Open-source toolkit for the **architect role**. Skills, agents, and
> an MCP server for producing and governing Solution Architecture
> documents — at the right C4 level, against strict templates and a
> curated NFR catalog.

[![ci](https://github.com/sepanniemi/ai-am-architect/actions/workflows/ci.yml/badge.svg)](https://github.com/sepanniemi/ai-am-architect/actions)
[![PyPI](https://img.shields.io/pypi/v/ai-architect-mcp.svg)](https://pypi.org/project/ai-architect-mcp/)
[![License](https://img.shields.io/github/license/sepanniemi/ai-am-architect.svg)](LICENSE)

## Why

Most AI dev tooling — Cursor, Copilot, Devin, Aider, Claude Code as a
pair-programmer — targets the full software lifecycle and writes code.
There is no equivalent toolkit dedicated to the architect role, where
the artifacts are HLDs, LLDs, component designs, ADRs, and NFRs.

A(I) am Architect fills that gap. It coexists with full-SDLC AI
assistants — architects use it to produce the artifacts that govern
the development those tools then carry out.

## Install (laptop mode)

```bash
pipx install ai-architect-mcp
ai-architect init
ai-architect doctor
ai-architect serve   # binds 127.0.0.1:8765
```

Then point your harness (Claude Code, GitHub Copilot CLI, Gemini Code
Assist) at `http://127.0.0.1:8765`. See `mcp_server/README.md` for
harness-specific config.

## What's in the box

- **Skills** in `skills/` — `/new-solution`, `/review-doc`,
  `/generate-section`, `/find-related`, `/update-status`,
  `/align-with-ea`.
- **Templates + JSON Schemas** in `templates/` and `schemas/` —
  HLD, LLD, Component Design, ADR.
- **NFR catalog** at <https://github.com/sepanniemi/nfr-catalog>.
- **MCP server** in `mcp_server/`.
- **Example corpus** in `examples/solution-payments-v2-arch/`.

## Documentation

- System design: `docs/superpowers/specs/`.
- Implementation plans: `docs/superpowers/plans/`.
- Releasing: `RELEASING.md`.

## Contributing

PRs welcome. See `CONTRIBUTING.md`. Security issues: `SECURITY.md`.

## License

Apache-2.0.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: rewrite root README for OSS launch"
```

---

## Task 8: CI smoke for wheel build

**Files:**
- Modify: `.github/workflows/ci.yml`

- [ ] **Step 1: Add a wheel-build job**

Append:

```yaml
  wheel:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install build
      - run: python tools/sync_package_data.py
      - run: cd mcp_server && python -m build --wheel
      - uses: actions/upload-artifact@v4
        with:
          name: dist
          path: mcp_server/dist/*.whl
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: build wheel on every PR"
```

---

## Task 9: Final verify + tag

- [ ] **Step 1: Run full test suite**

Run: `pytest mcp_server/ -v`
Expected: all green.

- [ ] **Step 2: Build the wheel locally**

```bash
make wheel
pipx install --force mcp_server/dist/ai_architect_mcp-*.whl
ai-architect doctor
```

Expected: every check `OK`.

- [ ] **Step 3: Tag**

```bash
git tag plan-h-complete
```

---

## Verification

- `pipx install ai-architect-mcp` (from a fresh shell) installs cleanly
  and `ai-architect serve` starts the server.
- `ai-architect doctor` reports OK for config, templates, and index.
- A `v*` tag pushed to GitHub publishes to PyPI and GHCR.
- The README renders cleanly on PyPI and GitHub.

This unblocks **Phase 1 v0 release**. Plan I (next) graduates the
deployment to shared hosted mode for multi-architect teams.
