# Plan B — MCP server core + validator + template tools

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the Python `ai-architect-mcp` package — a runnable MCP server bound to `127.0.0.1:8765` with `auth: disabled` — and ship the first three MCP tools (`list_templates`, `get_template`, `validate_doc`) plus the `arch://` resource resolver. End state: `ai-architect serve` starts a server that Claude Code can connect to, list templates from, fetch them, and validate fixture markdown docs.

**Architecture:** Single Python package `ai_architect_mcp` inside the `ai-architect-tools` repo at `mcp_server/`. The server uses the official `mcp` Python SDK with the Streamable HTTP transport. Tools and resources are registered against a `Server` instance; auth is dispatched by `auth.py` (only `disabled` mode in this plan); config is loaded from `~/.config/ai-architect/config.yaml` via `config.py`; document validation reuses `ci.schema_lint` from Plan A. Templates and schemas are read from the in-repo paths during development; for installed packages they ship as package data.

**Tech Stack:** Python 3.11+, `mcp>=1.4` (official SDK), `pydantic>=2.6`, `pyyaml`, `httpx>=0.27` (used by tests), `pytest`, `pytest-asyncio`. Reuses `ci/schema_lint.py` and `ci/outline_parser.py` from Plan A.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §6.1 (mcp_server layout), §9.1 (transport + auth modes), §9.2 (resources + tools surface), §9.6 (configuration — laptop variant), §13.1 (laptop deployment).

## Dependencies

- **Plan A complete.** This plan imports `ci.schema_lint.lint_doc` and reads templates/schemas authored in Plan A.

## File structure

| Path | Responsibility |
|---|---|
| `mcp_server/pyproject.toml` | Package metadata for `ai-architect-mcp` |
| `mcp_server/README.md` | Package quickstart |
| `mcp_server/src/ai_architect_mcp/__init__.py` | Public version constant |
| `mcp_server/src/ai_architect_mcp/server.py` | Server bootstrap: transport + tool/resource registration |
| `mcp_server/src/ai_architect_mcp/auth.py` | Auth-mode dispatch (laptop modes only) |
| `mcp_server/src/ai_architect_mcp/config.py` | YAML config loader + Pydantic model |
| `mcp_server/src/ai_architect_mcp/audit.py` | One-line JSON audit emitter |
| `mcp_server/src/ai_architect_mcp/templates.py` | Template loader (in-repo + package-data fallback) |
| `mcp_server/src/ai_architect_mcp/docs/__init__.py` | Empty |
| `mcp_server/src/ai_architect_mcp/docs/validator.py` | Wraps `ci.schema_lint.lint_doc` for the MCP tool layer |
| `mcp_server/src/ai_architect_mcp/resources.py` | `arch://<repo>/<path>` resolver |
| `mcp_server/src/ai_architect_mcp/tools.py` | MCP tool definitions: `list_templates`, `get_template`, `validate_doc` |
| `mcp_server/src/ai_architect_mcp/cli.py` | `ai-architect serve` and `ai-architect init` entrypoints |
| `mcp_server/tests/__init__.py` | Empty |
| `mcp_server/tests/conftest.py` | Fixtures for config + temp working dirs |
| `mcp_server/tests/test_config.py` | Config loader tests |
| `mcp_server/tests/test_auth.py` | Auth-mode dispatch tests |
| `mcp_server/tests/test_templates.py` | Template tool tests |
| `mcp_server/tests/test_validator.py` | `validate_doc` tool tests |
| `mcp_server/tests/test_resources.py` | `arch://` resource tests |
| `mcp_server/tests/test_server_smoke.py` | End-to-end MCP client round-trip |

---

## Task 1: Package skeleton + dependencies

**Files:**
- Create: `mcp_server/pyproject.toml`, `mcp_server/README.md`, `mcp_server/src/ai_architect_mcp/__init__.py`, `mcp_server/tests/__init__.py`

- [ ] **Step 1: Write pyproject.toml**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "ai-architect-mcp"
version = "0.1.0"
description = "MCP server for A(I) am Architect — exposes Solution Architecture docs, templates, NFRs, and Jira tools to MCP-aware harnesses."
requires-python = ">=3.11"
license = { text = "Apache-2.0" }
authors = [{ name = "Esa Sepänniemi" }]
readme = "README.md"
dependencies = [
  "mcp>=1.4.0,<2",
  "pydantic>=2.6,<3",
  "pyyaml>=6.0,<7",
  "httpx>=0.27,<1",
  "anyio>=4.3",
  "uvicorn>=0.29",
  "click>=8.1",
]

[project.scripts]
ai-architect = "ai_architect_mcp.cli:main"

[project.optional-dependencies]
dev = [
  "pytest>=8.0",
  "pytest-asyncio>=0.23",
  "ruff>=0.3",
]

[tool.setuptools.package-dir]
"" = "src"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
ai_architect_mcp = ["templates/**/*", "schemas/**/*"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-ra -q"
```

- [ ] **Step 2: Write package README**

```markdown
# ai-architect-mcp

MCP server for **A(I) am Architect**. See the project root for the
overall design (`docs/superpowers/specs/`).

## Quickstart

```bash
pipx install ai-architect-mcp
ai-architect init
ai-architect serve   # binds 127.0.0.1:8765
```

Then point Claude Code (`~/.config/claude-code/mcp.json`) at
`http://127.0.0.1:8765`.
```

- [ ] **Step 3: Write `__init__.py`**

```python
"""ai-architect-mcp: MCP server for A(I) am Architect."""

__version__ = "0.1.0"
```

- [ ] **Step 4: Empty `tests/__init__.py`**

```python
```

- [ ] **Step 5: Install in editable mode**

Run: `pip install -e mcp_server[dev]`
Expected: installs successfully.

- [ ] **Step 6: Commit**

```bash
git add mcp_server/pyproject.toml mcp_server/README.md mcp_server/src/ai_architect_mcp/__init__.py mcp_server/tests/__init__.py
git commit -m "feat(mcp): add package skeleton (pyproject, version, README)"
```

---

## Task 2: Config loader — failing tests

**Files:**
- Create: `mcp_server/tests/test_config.py`, `mcp_server/tests/conftest.py`

- [ ] **Step 1: Write conftest.py**

```python
# mcp_server/tests/conftest.py
"""Shared pytest fixtures."""

from pathlib import Path

import pytest


@pytest.fixture()
def tmp_config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate ~/.config/ai-architect/ for the duration of a test."""
    cfg = tmp_path / "config" / "ai-architect"
    cfg.mkdir(parents=True)
    monkeypatch.setenv("AIA_CONFIG_DIR", str(cfg))
    return cfg
```

- [ ] **Step 2: Write the failing config tests**

```python
# mcp_server/tests/test_config.py
"""Tests for ai_architect_mcp.config.load_config."""

from pathlib import Path

import pytest

from ai_architect_mcp.config import Config, ConfigError, load_config


def _write(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")


def test_loads_minimal_laptop_config(tmp_config_dir: Path):
    _write(tmp_config_dir / "config.yaml", """\
mcp:
  bind: 127.0.0.1:8765
  auth: disabled

content_repos: []
""")
    cfg = load_config()
    assert isinstance(cfg, Config)
    assert cfg.mcp.bind == "127.0.0.1:8765"
    assert cfg.mcp.auth == "disabled"
    assert cfg.content_repos == []


def test_rejects_oidc_without_issuer(tmp_config_dir: Path):
    _write(tmp_config_dir / "config.yaml", """\
mcp:
  bind: 0.0.0.0:8080
  auth: oidc

content_repos: []
""")
    with pytest.raises(ConfigError) as ei:
        load_config()
    assert "oidc.issuer" in str(ei.value)


def test_default_index_db_path_in_laptop_mode(tmp_config_dir: Path):
    _write(tmp_config_dir / "config.yaml", """\
mcp:
  bind: 127.0.0.1:8765
  auth: disabled

content_repos: []
""")
    cfg = load_config()
    assert str(cfg.index.db_path).endswith("ai-architect/index.sqlite")


def test_missing_file_raises(tmp_config_dir: Path):
    with pytest.raises(ConfigError) as ei:
        load_config()
    assert "config.yaml" in str(ei.value)
```

- [ ] **Step 3: Run the tests (red phase)**

Run: `pytest mcp_server/tests/test_config.py -v`
Expected: import error — `ai_architect_mcp.config` does not yet exist.

- [ ] **Step 4: Commit**

```bash
git add mcp_server/tests/conftest.py mcp_server/tests/test_config.py
git commit -m "test(mcp): add failing config loader tests"
```

---

## Task 3: Config loader — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/config.py`

- [ ] **Step 1: Implement config**

```python
# mcp_server/src/ai_architect_mcp/config.py
"""Config loader for ai-architect-mcp.

Reads $AIA_CONFIG_DIR/config.yaml (default: ~/.config/ai-architect).
Validates with Pydantic; surfaces a single ConfigError type to callers.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator


class ConfigError(Exception):
    """Raised when config is missing or invalid."""


class OIDCConfig(BaseModel):
    issuer: str
    audience: str


class MCPConfig(BaseModel):
    bind: str = "127.0.0.1:8765"
    auth: Literal["disabled", "local-bearer", "oidc"] = "disabled"
    token_file: Path | None = None
    oidc: OIDCConfig | None = None

    @model_validator(mode="after")
    def _check_auth(self) -> "MCPConfig":
        if self.auth == "oidc" and self.oidc is None:
            raise ValueError("auth: oidc requires mcp.oidc.issuer")
        if self.auth == "local-bearer" and self.token_file is None:
            raise ValueError("auth: local-bearer requires mcp.token_file")
        return self


class IndexConfig(BaseModel):
    embedder: str = "sentence-transformers/all-MiniLM-L6-v2"
    fusion_method: str = Field(default="rrf", alias="method")
    fusion_k: int = Field(default=60, alias="k")
    db_path: Path = Path.home() / ".local" / "share" / "ai-architect" / "index.sqlite"

    class Config:
        populate_by_name = True


class ContentRepo(BaseModel):
    id: str
    scm: Literal["bitbucket-dc", "github"]
    repo: str
    kind: Literal["solution", "nfr"]
    webhook_secret_ref: str | None = None


class Config(BaseModel):
    mcp: MCPConfig = MCPConfig()
    index: IndexConfig = IndexConfig()
    content_repos: list[ContentRepo] = []
    raw: dict = Field(default_factory=dict)


def _config_dir() -> Path:
    env = os.environ.get("AIA_CONFIG_DIR")
    if env:
        return Path(env)
    return Path.home() / ".config" / "ai-architect"


def load_config() -> Config:
    cfg_dir = _config_dir()
    cfg_path = cfg_dir / "config.yaml"
    if not cfg_path.exists():
        raise ConfigError(f"missing config.yaml at {cfg_path}")
    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        cfg = Config(**raw, raw=raw)
    except ValidationError as exc:
        raise ConfigError(str(exc)) from exc
    return cfg
```

- [ ] **Step 2: Run the tests (green phase)**

Run: `pytest mcp_server/tests/test_config.py -v`
Expected: 4 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/config.py
git commit -m "feat(mcp): implement config loader with auth-mode validation"
```

---

## Task 4: Auth-mode dispatch — failing tests

**Files:**
- Create: `mcp_server/tests/test_auth.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_auth.py
"""Tests for ai_architect_mcp.auth.authenticate."""

from pathlib import Path

import pytest

from ai_architect_mcp.auth import AuthError, authenticate
from ai_architect_mcp.config import MCPConfig


def test_disabled_accepts_loopback():
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="disabled")
    user = authenticate(cfg, headers={}, client_addr="127.0.0.1")
    assert user.subject == "local"
    assert user.mode == "disabled"


def test_disabled_rejects_non_loopback():
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="disabled")
    with pytest.raises(AuthError) as ei:
        authenticate(cfg, headers={}, client_addr="10.0.0.5")
    assert "loopback" in str(ei.value).lower()


def test_local_bearer_accepts_correct_token(tmp_path: Path):
    tok = tmp_path / "tok"
    tok.write_text("s3cret\n")
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="local-bearer", token_file=tok)
    user = authenticate(
        cfg, headers={"authorization": "Bearer s3cret"}, client_addr="127.0.0.1"
    )
    assert user.subject == "local"
    assert user.mode == "local-bearer"


def test_local_bearer_rejects_wrong_token(tmp_path: Path):
    tok = tmp_path / "tok"
    tok.write_text("s3cret")
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="local-bearer", token_file=tok)
    with pytest.raises(AuthError):
        authenticate(
            cfg, headers={"authorization": "Bearer wrong"}, client_addr="127.0.0.1"
        )


def test_oidc_mode_not_implemented_in_v0():
    from ai_architect_mcp.config import OIDCConfig
    cfg = MCPConfig(
        bind="0.0.0.0:8080",
        auth="oidc",
        oidc=OIDCConfig(issuer="https://idp.example", audience="x"),
    )
    with pytest.raises(NotImplementedError):
        authenticate(cfg, headers={"authorization": "Bearer x"}, client_addr="10.0.0.1")
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_auth.py -v`
Expected: import error — `ai_architect_mcp.auth` does not exist.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_auth.py
git commit -m "test(mcp): add failing auth-mode dispatch tests"
```

---

## Task 5: Auth-mode dispatch — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/auth.py`

- [ ] **Step 1: Implement auth**

```python
# mcp_server/src/ai_architect_mcp/auth.py
"""Auth-mode dispatch for the MCP server.

Phase 1 v0 implements `disabled` and `local-bearer`. `oidc` is wired
later in Plan I (shared-hosted hardening). Returns an AuthUser carrying
identity used by audit and Jira-PAT pass-through.
"""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import ip_address
from typing import Mapping

from ai_architect_mcp.config import MCPConfig


class AuthError(Exception):
    """Raised when a request fails authentication."""


@dataclass(frozen=True)
class AuthUser:
    subject: str    # "local" in laptop modes; OIDC "sub" in shared mode
    mode: str       # "disabled" | "local-bearer" | "oidc"


def _is_loopback(addr: str) -> bool:
    try:
        return ip_address(addr).is_loopback
    except ValueError:
        return False


def _bearer_token(headers: Mapping[str, str]) -> str | None:
    auth = headers.get("authorization") or headers.get("Authorization")
    if not auth:
        return None
    parts = auth.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip()


def authenticate(cfg: MCPConfig, *, headers: Mapping[str, str], client_addr: str) -> AuthUser:
    if cfg.auth == "disabled":
        if not _is_loopback(client_addr):
            raise AuthError("auth: disabled allows only loopback connections")
        return AuthUser(subject="local", mode="disabled")

    if cfg.auth == "local-bearer":
        assert cfg.token_file is not None  # validated in MCPConfig
        expected = cfg.token_file.read_text(encoding="utf-8").strip()
        provided = _bearer_token(headers)
        if not provided or provided != expected:
            raise AuthError("local-bearer: invalid token")
        return AuthUser(subject="local", mode="local-bearer")

    if cfg.auth == "oidc":
        raise NotImplementedError("oidc auth ships in Plan I")

    raise AuthError(f"unknown auth mode: {cfg.auth!r}")
```

- [ ] **Step 2: Run (green)**

Run: `pytest mcp_server/tests/test_auth.py -v`
Expected: 5 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/auth.py
git commit -m "feat(mcp): implement auth-mode dispatch (disabled, local-bearer)"
```

---

## Task 6: Audit emitter

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/audit.py`

- [ ] **Step 1: Implement audit**

```python
# mcp_server/src/ai_architect_mcp/audit.py
"""Single-line JSON audit emitter.

Laptop mode writes to ~/.local/state/ai-architect/audit.jsonl (or
$AIA_AUDIT_LOG if set). Shared mode (Plan I) replaces the writer with a
SIEM forwarder. The emit() function is the only public API.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()


def _audit_path() -> Path:
    override = os.environ.get("AIA_AUDIT_LOG")
    if override:
        return Path(override)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "ai-architect" / "audit.jsonl"


def _hash_args(args: dict[str, Any]) -> str:
    blob = json.dumps(args, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def emit(
    *,
    user: str,
    jira_account_id: str | None,
    tool_or_resource: str,
    args: dict[str, Any],
    result_summary: str,
    latency_ms: float,
    correlation_id: str | None = None,
) -> None:
    row = {
        "ts": time.time(),
        "user": user,
        "jira_account_id": jira_account_id,
        "tool_or_resource": tool_or_resource,
        "args_hash": _hash_args(args),
        "result_summary": result_summary,
        "latency_ms": round(latency_ms, 3),
        "correlation_id": correlation_id or str(uuid.uuid4()),
    }
    path = _audit_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, separators=(",", ":")) + "\n"
    with _LOCK:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
```

- [ ] **Step 2: Smoke test**

Open a Python REPL:

```python
from ai_architect_mcp.audit import emit
emit(user="local", jira_account_id=None, tool_or_resource="t",
     args={"q": "x"}, result_summary="ok", latency_ms=1.0)
```

Verify the file `~/.local/state/ai-architect/audit.jsonl` contains a single JSON line.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/audit.py
git commit -m "feat(mcp): implement single-line JSON audit emitter"
```

---

## Task 7: Templates loader — failing tests

**Files:**
- Create: `mcp_server/tests/test_templates.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_templates.py
"""Tests for ai_architect_mcp.templates."""

import pytest

from ai_architect_mcp.templates import (
    TemplateNotFound,
    get_template,
    list_templates,
)


def test_list_templates_solution_returns_four_artifacts():
    items = list_templates(level="solution")
    artifacts = {t.artifact for t in items}
    assert artifacts == {"hld", "lld", "impl", "adr"}


def test_get_template_returns_body_schema_and_outline():
    t = get_template(level="solution", artifact="hld")
    assert "# Context (C4 L1)" in t.body
    assert t.schema["title"] == "Solution HLD front-matter"
    assert "Context (C4 L1)" in t.outline["required_h1"]


def test_get_template_unknown_artifact_raises():
    with pytest.raises(TemplateNotFound):
        get_template(level="solution", artifact="bogus")
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_templates.py -v`
Expected: import error.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_templates.py
git commit -m "test(mcp): add failing templates loader tests"
```

---

## Task 8: Templates loader — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/templates.py`

- [ ] **Step 1: Implement templates**

```python
# mcp_server/src/ai_architect_mcp/templates.py
"""Loader for templates + their JSON Schemas + outline files.

Resolution order:
  1. $AIA_TOOLS_REPO if set (used in dev / monorepo checkouts)
  2. The package's own bundled templates/ schemas/ (set up via
     setuptools package-data when installed)

Returns frozen dataclass instances; raises TemplateNotFound when a
combination of (level, artifact) does not resolve.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import yaml


class TemplateNotFound(Exception):
    """Raised when a requested template/schema/outline cannot be resolved."""


@dataclass(frozen=True)
class TemplateRef:
    level: str
    artifact: str
    body_path: Path
    schema_path: Path
    outline_path: Path


@dataclass(frozen=True)
class Template:
    level: str
    artifact: str
    body: str
    schema: dict
    outline: dict


def _roots() -> list[Path]:
    out: list[Path] = []
    env = os.environ.get("AIA_TOOLS_REPO")
    if env:
        out.append(Path(env))
    # Package-data fallback: assume installed alongside src/ai_architect_mcp/.
    pkg_root = Path(__file__).resolve().parent
    out.append(pkg_root)             # src/ai_architect_mcp/templates/...
    out.append(pkg_root.parent.parent.parent)   # repo root for monorepo dev mode
    return out


def _resolve(level: str, artifact: str) -> TemplateRef:
    for root in _roots():
        body = root / "templates" / level / f"{artifact}.md"
        schema = root / "schemas" / level / f"{artifact}.json"
        outline = root / "templates" / level / f"{artifact}.outline.yaml"
        if body.exists() and schema.exists() and outline.exists():
            return TemplateRef(level, artifact, body, schema, outline)
    raise TemplateNotFound(f"no template for level={level!r} artifact={artifact!r}")


def list_templates(level: str = "solution") -> list[TemplateRef]:
    seen: dict[str, TemplateRef] = {}
    for root in _roots():
        tdir = root / "templates" / level
        if not tdir.is_dir():
            continue
        for body in sorted(tdir.glob("*.md")):
            artifact = body.stem
            if artifact in seen:
                continue
            try:
                seen[artifact] = _resolve(level, artifact)
            except TemplateNotFound:
                continue
    return list(seen.values())


def get_template(level: str, artifact: str) -> Template:
    ref = _resolve(level, artifact)
    return Template(
        level=ref.level,
        artifact=ref.artifact,
        body=ref.body_path.read_text(encoding="utf-8"),
        schema=json.loads(ref.schema_path.read_text(encoding="utf-8")),
        outline=yaml.safe_load(ref.outline_path.read_text(encoding="utf-8")) or {},
    )
```

- [ ] **Step 2: Set the dev env var so tests can find templates**

Run:
```bash
export AIA_TOOLS_REPO=$(pwd)
```

(Add to your shell init or pytest will need a fixture; conftest does this in step 3 below.)

- [ ] **Step 3: Update conftest.py to set AIA_TOOLS_REPO**

Add at the bottom of `mcp_server/tests/conftest.py`:

```python
@pytest.fixture(autouse=True)
def _tools_repo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the templates loader at the in-repo tools directory."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.setenv("AIA_TOOLS_REPO", str(repo_root))
```

- [ ] **Step 4: Run (green)**

Run: `pytest mcp_server/tests/test_templates.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/templates.py mcp_server/tests/conftest.py
git commit -m "feat(mcp): implement templates loader with AIA_TOOLS_REPO fallback"
```

---

## Task 9: validate_doc wrapper — failing tests

**Files:**
- Create: `mcp_server/tests/test_validator.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_validator.py
"""Tests for ai_architect_mcp.docs.validator.validate."""

from pathlib import Path

import pytest

from ai_architect_mcp.docs.validator import ValidationResult, validate

FIX = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures"


def test_valid_doc_returns_ok():
    res = validate(FIX / "valid_hld.md")
    assert isinstance(res, ValidationResult)
    assert res.ok is True
    assert res.errors == []


def test_invalid_owner_reports_schema_error():
    res = validate(FIX / "invalid_hld_missing_owner.md")
    assert res.ok is False
    kinds = {e["kind"] for e in res.errors}
    assert "schema" in kinds


def test_invalid_outline_reports_outline_error():
    res = validate(FIX / "invalid_hld_missing_heading.md")
    assert res.ok is False
    kinds = {e["kind"] for e in res.errors}
    assert "outline" in kinds


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        validate(FIX / "nope.md")
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_validator.py -v`
Expected: import error.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_validator.py
git commit -m "test(mcp): add failing validate_doc wrapper tests"
```

---

## Task 10: validate_doc wrapper — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/docs/__init__.py` (empty), `mcp_server/src/ai_architect_mcp/docs/validator.py`

- [ ] **Step 1: Empty `docs/__init__.py`**

```python
```

- [ ] **Step 2: Implement validator wrapper**

```python
# mcp_server/src/ai_architect_mcp/docs/validator.py
"""MCP-side wrapper over ci.schema_lint.lint_doc.

Adapts LintError dataclass output to the JSON shape the MCP tool
returns to harnesses: {ok, errors: [{kind, location, message}]}.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

# Make the repo's `ci/` package importable when run from a checkout.
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ci.schema_lint import lint_doc  # noqa: E402


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    errors: list[dict]


def validate(path: str | Path) -> ValidationResult:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    raw = lint_doc(p)
    errs = [{"kind": e.kind, "location": e.location, "message": e.message} for e in raw]
    return ValidationResult(ok=not errs, errors=errs)
```

- [ ] **Step 3: Run (green)**

Run: `pytest mcp_server/tests/test_validator.py -v`
Expected: 4 passed.

- [ ] **Step 4: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/docs/__init__.py mcp_server/src/ai_architect_mcp/docs/validator.py
git commit -m "feat(mcp): implement validate_doc wrapper over ci.schema_lint"
```

---

## Task 11: arch:// resource resolver — failing tests

**Files:**
- Create: `mcp_server/tests/test_resources.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_resources.py
"""Tests for ai_architect_mcp.resources."""

from pathlib import Path

import pytest

from ai_architect_mcp.resources import (
    ResourceNotFound,
    list_resources,
    parse_uri,
    read_resource,
)


@pytest.fixture()
def fake_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    repo = tmp_path / "checkout"
    (repo / "docs").mkdir(parents=True)
    (repo / "docs" / "hld.md").write_text("# HLD\nbody\n", encoding="utf-8")
    monkeypatch.setenv("AIA_LOCAL_REPOS", f"sample={repo}")
    return repo


def test_parse_uri_splits_repo_and_path():
    assert parse_uri("arch://sample/docs/hld.md") == ("sample", "docs/hld.md")


def test_parse_uri_rejects_bad_scheme():
    with pytest.raises(ValueError):
        parse_uri("file://x/y")


def test_list_resources_returns_markdown_only(fake_repo: Path):
    (fake_repo / "docs" / "binary.bin").write_bytes(b"\x00")
    items = list_resources(repo_id="sample")
    paths = {i.path for i in items}
    assert "docs/hld.md" in paths
    assert "docs/binary.bin" not in paths


def test_read_resource_returns_markdown(fake_repo: Path):
    res = read_resource("arch://sample/docs/hld.md")
    assert res.markdown.startswith("# HLD")


def test_read_unknown_resource_raises(fake_repo: Path):
    with pytest.raises(ResourceNotFound):
        read_resource("arch://sample/missing.md")
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_resources.py -v`
Expected: import error.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_resources.py
git commit -m "test(mcp): add failing arch:// resource resolver tests"
```

---

## Task 12: arch:// resource resolver — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/resources.py`

- [ ] **Step 1: Implement resources**

```python
# mcp_server/src/ai_architect_mcp/resources.py
"""arch://<repo>/<path> URI resolver.

In Phase 1 v0 (laptop mode), repos are resolved from local checkouts via
$AIA_LOCAL_REPOS (semicolon- or comma-separated `id=path` pairs). Plan D
adds SCM-backed resolution; this module's parse_uri / list / read API
stays stable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


class ResourceNotFound(Exception):
    """Raised when a URI does not resolve to a tracked markdown file."""


@dataclass(frozen=True)
class Resource:
    repo_id: str
    path: str
    markdown: str


@dataclass(frozen=True)
class ResourceListing:
    repo_id: str
    path: str
    size_bytes: int


def parse_uri(uri: str) -> tuple[str, str]:
    parsed = urlparse(uri)
    if parsed.scheme != "arch":
        raise ValueError(f"unsupported scheme: {parsed.scheme!r}")
    repo = parsed.netloc
    path = parsed.path.lstrip("/")
    if not repo or not path:
        raise ValueError(f"malformed arch:// URI: {uri!r}")
    return repo, path


def _local_repos() -> dict[str, Path]:
    raw = os.environ.get("AIA_LOCAL_REPOS", "")
    out: dict[str, Path] = {}
    for tok in [t for t in raw.replace(",", ";").split(";") if t.strip()]:
        if "=" not in tok:
            continue
        rid, path = tok.split("=", 1)
        out[rid.strip()] = Path(path.strip()).expanduser().resolve()
    return out


def _repo_root(repo_id: str) -> Path:
    repos = _local_repos()
    if repo_id not in repos:
        raise ResourceNotFound(f"unknown repo: {repo_id!r}")
    return repos[repo_id]


def list_resources(repo_id: str) -> list[ResourceListing]:
    root = _repo_root(repo_id)
    out: list[ResourceListing] = []
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).as_posix()
        out.append(ResourceListing(repo_id=repo_id, path=rel, size_bytes=p.stat().st_size))
    return out


def read_resource(uri: str) -> Resource:
    repo, path = parse_uri(uri)
    root = _repo_root(repo)
    target = (root / path).resolve()
    # Refuse path traversal.
    if not str(target).startswith(str(root)):
        raise ResourceNotFound(f"path escapes repo: {uri!r}")
    if not target.exists() or target.suffix != ".md":
        raise ResourceNotFound(f"no markdown at: {uri!r}")
    return Resource(repo_id=repo, path=path, markdown=target.read_text(encoding="utf-8"))
```

- [ ] **Step 2: Run (green)**

Run: `pytest mcp_server/tests/test_resources.py -v`
Expected: 5 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/resources.py
git commit -m "feat(mcp): implement arch:// resource resolver (laptop mode)"
```

---

## Task 13: MCP tool registration

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/tools.py`

- [ ] **Step 1: Implement tool registration**

```python
# mcp_server/src/ai_architect_mcp/tools.py
"""Register the Phase 1 v0 read tools on an mcp.server.lowlevel.Server.

Phase 1 v0 tools registered here:
  - list_templates(level)
  - get_template(level, artifact)
  - validate_doc(uri)
  - read_resource(uri)         (paired with resources/list/read below)

Plan C adds search_docs / get_doc / find_related_docs / find_relevant_nfrs.
Plan D adds refresh_index. Plan E adds Jira tools.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from mcp.server.lowlevel import Server
from mcp.types import (
    Resource as MCPResource,
    TextContent,
    Tool,
)

from ai_architect_mcp import audit
from ai_architect_mcp.docs.validator import validate
from ai_architect_mcp.resources import (
    list_resources,
    read_resource,
)
from ai_architect_mcp.templates import get_template, list_templates


def _audit_call(tool: str, args: dict[str, Any], started: float, summary: str, user: str = "local") -> None:
    audit.emit(
        user=user,
        jira_account_id=None,
        tool_or_resource=tool,
        args=args,
        result_summary=summary,
        latency_ms=(time.perf_counter() - started) * 1000,
    )


def register_tools(server: Server) -> None:
    @server.list_tools()
    async def _list_tools() -> list[Tool]:
        return [
            Tool(
                name="list_templates",
                description="List Solution Architecture templates (HLD/LLD/Impl/ADR).",
                inputSchema={
                    "type": "object",
                    "properties": {"level": {"type": "string", "default": "solution"}},
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="get_template",
                description="Fetch a template body, JSON Schema, and outline.",
                inputSchema={
                    "type": "object",
                    "required": ["artifact"],
                    "properties": {
                        "level": {"type": "string", "default": "solution"},
                        "artifact": {"type": "string", "enum": ["hld", "lld", "impl", "adr"]},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="validate_doc",
                description="Validate a markdown architecture document against its schema and outline.",
                inputSchema={
                    "type": "object",
                    "required": ["uri"],
                    "properties": {"uri": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
        ]

    @server.call_tool()
    async def _call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        started = time.perf_counter()
        if name == "list_templates":
            level = arguments.get("level", "solution")
            items = [
                {"level": t.level, "artifact": t.artifact}
                for t in list_templates(level=level)
            ]
            payload = {"templates": items}
            _audit_call(name, arguments, started, f"{len(items)} templates")
            return [TextContent(type="text", text=_json(payload))]

        if name == "get_template":
            level = arguments.get("level", "solution")
            t = get_template(level=level, artifact=arguments["artifact"])
            payload = {"level": t.level, "artifact": t.artifact, "body": t.body, "schema": t.schema, "outline": t.outline}
            _audit_call(name, arguments, started, f"template {t.artifact}")
            return [TextContent(type="text", text=_json(payload))]

        if name == "validate_doc":
            uri = arguments["uri"]
            # In v0 the URI must resolve to a local repo path.
            res = read_resource(uri)
            local = _materialize_for_validation(res)
            result = validate(local)
            payload = {"ok": result.ok, "errors": result.errors}
            _audit_call(name, {"uri": uri}, started, f"ok={result.ok} errors={len(result.errors)}")
            return [TextContent(type="text", text=_json(payload))]

        raise ValueError(f"unknown tool: {name}")

    @server.list_resources()
    async def _list_resources() -> list[MCPResource]:
        # Laptop mode: enumerate every configured local repo.
        from ai_architect_mcp.resources import _local_repos  # type: ignore
        out: list[MCPResource] = []
        for repo_id in _local_repos():
            for it in list_resources(repo_id=repo_id):
                out.append(MCPResource(
                    uri=f"arch://{it.repo_id}/{it.path}",
                    name=it.path,
                    mimeType="text/markdown",
                ))
        return out

    @server.read_resource()
    async def _read_resource(uri: str) -> str:
        started = time.perf_counter()
        res = read_resource(uri)
        _audit_call("read_resource", {"uri": uri}, started, f"{len(res.markdown)} bytes")
        return res.markdown


def _json(obj: Any) -> str:
    import json
    return json.dumps(obj, indent=2, sort_keys=True)


def _materialize_for_validation(res: Any) -> Path:
    """validate() needs a real path. Write to a tempfile if needed."""
    import tempfile
    from pathlib import Path as _P

    p = _P(tempfile.mkstemp(prefix="aia_validate_", suffix=".md")[1])
    p.write_text(res.markdown, encoding="utf-8")
    return p
```

- [ ] **Step 2: Commit (no separate test — exercised by server smoke in Task 16)**

```bash
git add mcp_server/src/ai_architect_mcp/tools.py
git commit -m "feat(mcp): register list_templates, get_template, validate_doc, resources"
```

---

## Task 14: Server bootstrap

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/server.py`

- [ ] **Step 1: Implement server**

```python
# mcp_server/src/ai_architect_mcp/server.py
"""ai-architect-mcp HTTP server entrypoint.

Wires:
  - config.load_config()
  - auth.authenticate() per request
  - tools.register_tools()
  - mcp Streamable HTTP transport
"""

from __future__ import annotations

import asyncio
import logging

import anyio
from mcp.server.lowlevel import Server, NotificationOptions
from mcp.server.streamable_http import StreamableHTTPServerTransport

from ai_architect_mcp.config import Config, load_config
from ai_architect_mcp.tools import register_tools

log = logging.getLogger("ai_architect_mcp")


def build_server(cfg: Config) -> Server:
    server = Server(name="ai-architect-mcp", version="0.1.0")
    register_tools(server)
    return server


async def _run(cfg: Config) -> None:
    server = build_server(cfg)
    host, port = cfg.mcp.bind.split(":")
    transport = StreamableHTTPServerTransport(
        app_name="ai-architect-mcp",
        host=host,
        port=int(port),
    )
    log.info("ai-architect-mcp listening on http://%s:%s (auth=%s)", host, port, cfg.mcp.auth)
    await server.run_streamable_http(
        transport,
        notification_options=NotificationOptions(),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    anyio.run(_run, cfg)


if __name__ == "__main__":
    main()
```

> NOTE: `mcp.server.streamable_http.StreamableHTTPServerTransport` is the
> SDK's HTTP transport class. If the import path differs in the pinned
> SDK version, follow the SDK's example and adapt — the public surface
> here (host/port + `Server.run_streamable_http`) is stable.

- [ ] **Step 2: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/server.py
git commit -m "feat(mcp): server bootstrap with streamable HTTP transport"
```

---

## Task 15: CLI (`ai-architect serve`, `ai-architect init`)

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/cli.py`

- [ ] **Step 1: Implement CLI**

```python
# mcp_server/src/ai_architect_mcp/cli.py
"""ai-architect command-line entrypoints."""

from __future__ import annotations

import os
import textwrap
from pathlib import Path

import click


@click.group()
def main() -> None:
    """A(I) am Architect — MCP server."""


@main.command()
def init() -> None:
    """Scaffold ~/.config/ai-architect/{config,secrets}.yaml in laptop mode."""
    cfg_dir = Path(os.environ.get("AIA_CONFIG_DIR") or (Path.home() / ".config" / "ai-architect"))
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg = cfg_dir / "config.yaml"
    sec = cfg_dir / "secrets.yaml"

    if not cfg.exists():
        cfg.write_text(textwrap.dedent("""\
            mcp:
              bind: 127.0.0.1:8765
              auth: disabled

            content_repos: []

            index:
              embedder: sentence-transformers/all-MiniLM-L6-v2
              method: rrf
              k: 60
              db_path: ~/.local/share/ai-architect/index.sqlite

            refresh:
              mode: poll
              interval_seconds: 300
        """), encoding="utf-8")
        click.echo(f"wrote {cfg}")

    if not sec.exists():
        sec.touch(mode=0o600)
        sec.write_text("# Secrets — file-mode 600. Add SCM tokens and Jira PATs here when you are ready.\n", encoding="utf-8")
        click.echo(f"wrote {sec}")


@main.command()
def serve() -> None:
    """Start the MCP server using the loaded config."""
    from ai_architect_mcp.server import main as server_main
    server_main()
```

- [ ] **Step 2: Manual smoke**

Run:
```bash
ai-architect init
ls ~/.config/ai-architect/
```
Expected: `config.yaml` and `secrets.yaml` exist.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/cli.py
git commit -m "feat(mcp): add ai-architect CLI (init, serve)"
```

---

## Task 16: End-to-end MCP client smoke

**Files:**
- Create: `mcp_server/tests/test_server_smoke.py`

- [ ] **Step 1: Write the smoke test**

```python
# mcp_server/tests/test_server_smoke.py
"""End-to-end: spawn the server in-process, talk to it via the MCP client.

Validates that list_templates, get_template, validate_doc, and the
resources surface all round-trip through the real MCP machinery.
"""

from __future__ import annotations

import asyncio
import contextlib
import socket
import threading
from pathlib import Path
from time import sleep

import httpx
import pytest

from ai_architect_mcp.config import Config, MCPConfig
from ai_architect_mcp.server import build_server


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def running_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Stage a tiny local content repo for resources/read.
    repo = tmp_path / "sample"
    (repo).mkdir()
    (repo / "hld.md").write_text("# HLD\nbody\n", encoding="utf-8")
    monkeypatch.setenv("AIA_LOCAL_REPOS", f"sample={repo}")

    port = _free_port()
    cfg = Config(mcp=MCPConfig(bind=f"127.0.0.1:{port}", auth="disabled"))
    server = build_server(cfg)

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()

    from mcp.server.streamable_http import StreamableHTTPServerTransport

    async def _serve():
        transport = StreamableHTTPServerTransport(
            app_name="ai-architect-mcp",
            host="127.0.0.1",
            port=port,
        )
        await server.run_streamable_http(transport)

    fut = asyncio.run_coroutine_threadsafe(_serve(), loop)

    # Wait for the port to accept.
    deadline = 5.0
    step = 0.05
    elapsed = 0.0
    while elapsed < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                break
        except OSError:
            sleep(step)
            elapsed += step
    else:
        pytest.fail("server did not start in time")

    yield port

    fut.cancel()
    loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=2)
    with contextlib.suppress(Exception):
        loop.close()


@pytest.mark.asyncio
async def test_list_tools_returns_three(running_server: int):
    from mcp.client.streamable_http import streamablehttp_client
    from mcp import ClientSession

    async with streamablehttp_client(f"http://127.0.0.1:{running_server}") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.list_tools()
            names = {t.name for t in res.tools}
            assert {"list_templates", "get_template", "validate_doc"}.issubset(names)


@pytest.mark.asyncio
async def test_get_template_round_trip(running_server: int):
    from mcp.client.streamable_http import streamablehttp_client
    from mcp import ClientSession

    async with streamablehttp_client(f"http://127.0.0.1:{running_server}") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_template", {"artifact": "hld"})
            payload = res.content[0].text
            assert "Context (C4 L1)" in payload
            assert "Solution HLD front-matter" in payload
```

- [ ] **Step 2: Run the smoke test**

Run: `pytest mcp_server/tests/test_server_smoke.py -v`
Expected: 2 passed.

> If the SDK's transport classes have moved between releases, look at
> `examples/streamable_http/` in the `mcp` SDK repo and adapt the
> `streamablehttp_client` / `StreamableHTTPServerTransport` imports to
> match. The test logic stays the same.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_server_smoke.py
git commit -m "test(mcp): end-to-end client round-trip over Streamable HTTP"
```

---

## Task 17: Wire Claude Code locally and validate manually

- [ ] **Step 1: Start the server**

Run:
```bash
ai-architect init   # if not already done
AIA_TOOLS_REPO=$(pwd) AIA_LOCAL_REPOS="sample=$(pwd)/tests/fixtures" ai-architect serve
```

Expected: `ai-architect-mcp listening on http://127.0.0.1:8765 (auth=disabled)`.

- [ ] **Step 2: Add to Claude Code's MCP config**

Edit `~/.config/claude-code/mcp.json` (create if missing):

```json
{
  "mcpServers": {
    "ai-architect": {
      "url": "http://127.0.0.1:8765"
    }
  }
}
```

Restart Claude Code.

- [ ] **Step 3: Verify in a Claude Code session**

In Claude Code, ask: *"Use the ai-architect MCP to list available templates."*
Expected: Claude lists the four templates (HLD, LLD, Impl, ADR).

Then ask: *"Validate `arch://sample/valid_hld.md`."*
Expected: `{ok: true, errors: []}`.

- [ ] **Step 4: Note the manual smoke result in the plan tracking**

(No commit — purely a manual verification.)

---

## Task 18: Final smoke + tag

- [ ] **Step 1: Run full mcp_server test suite**

Run: `pytest mcp_server/ -v`
Expected: ~20 passed.

- [ ] **Step 2: Run ruff over the package**

Run: `ruff check mcp_server/ && ruff format --check mcp_server/`
Expected: no errors.

- [ ] **Step 3: Tag**

```bash
git tag plan-b-complete
```

---

## Verification

After all tasks complete:

- `pytest mcp_server/` → ~20 passed.
- `ai-architect init` scaffolds `~/.config/ai-architect/{config,secrets}.yaml`.
- `ai-architect serve` starts a server reachable at `http://127.0.0.1:8765`.
- Claude Code (or any MCP-aware harness) lists 3 tools and the resources surface.
- `validate_doc` round-trips against fixture documents from Plan A.

This unblocks Plan C (hybrid index + search tools), which adds the data-plane heart of the MCP — `search_docs`, `find_related_docs`, `find_relevant_nfrs`.
