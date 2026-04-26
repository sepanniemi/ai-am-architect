# Plan D — SCM adapters (Bitbucket DC + GitHub) + polling refresh

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Plan C's filesystem-only refresh with an SCM-driven path. Ship two peer adapters — `BitbucketDCAdapter` and `GitHubAdapter` — behind a single `SCMAdapter` Protocol. In laptop mode the refresher polls each configured repo on an interval, asking the adapter for changed paths since the last-indexed commit. Add a `refresh_index` MCP tool so harnesses can trigger an on-demand refresh. End state: `ai-architect serve` against a real Bitbucket DC or GitHub repo successfully indexes the markdown content via authenticated REST calls.

**Architecture:** New `scm/` package with `base.py` (Protocol + dataclasses), `bitbucket_dc.py`, and `github.py`. Both adapters use `httpx` for transport and read their bearer token from config-resolved secrets (env var or laptop secrets file). The refresher (modified `index/refresh.py`) gains a `refresh_repo_via_scm(...)` entrypoint that uses adapter calls instead of `Path.rglob`. A small `cursor` table records the last-indexed commit per repo so polling is incremental.

**Tech Stack:** Python 3.11+, `httpx>=0.27` (already a dep), `hmac` and `hashlib` from stdlib for webhook signatures. No new third-party deps.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §3 (decision #11 — peer adapters), §9.3 (SCMAdapter contract + adapter table), §9.5 (indexing pipeline, polling vs webhook), §9.6 (config: `scm_credentials`, `content_repos.scm`).

## Dependencies

- **Plan B** (config loader, audit emitter, MCP tool registration).
- **Plan C** (refresh + store + chunker + embedder).

## File structure

| Path | Responsibility |
|---|---|
| `mcp_server/src/ai_architect_mcp/scm/__init__.py` | Empty |
| `mcp_server/src/ai_architect_mcp/scm/base.py` | `SCMAdapter` Protocol + `WebhookEvent`, `ChangedPath` dataclasses + `WebhookError` |
| `mcp_server/src/ai_architect_mcp/scm/bitbucket_dc.py` | `BitbucketDCAdapter` |
| `mcp_server/src/ai_architect_mcp/scm/github.py` | `GitHubAdapter` |
| `mcp_server/src/ai_architect_mcp/scm/registry.py` | `build_adapter(scm: str, cfg: Config) -> SCMAdapter` |
| `mcp_server/src/ai_architect_mcp/index/refresh.py` | (modify) add `refresh_repo_via_scm` |
| `mcp_server/src/ai_architect_mcp/tools.py` | (modify) register `refresh_index` |
| `mcp_server/tests/fixtures/scm/bitbucket_webhook_valid.json` | Webhook fixture with valid HMAC |
| `mcp_server/tests/fixtures/scm/bitbucket_webhook_replay.json` | Same payload, wrong signature |
| `mcp_server/tests/fixtures/scm/github_webhook_valid.json` | GitHub `push` fixture |
| `mcp_server/tests/test_scm_base.py` | Protocol shape + dataclass tests |
| `mcp_server/tests/test_scm_bitbucket_webhook.py` | BB DC webhook signature tests |
| `mcp_server/tests/test_scm_bitbucket_fetch.py` | BB DC list/fetch tests with httpx mock |
| `mcp_server/tests/test_scm_github_webhook.py` | GitHub webhook signature tests |
| `mcp_server/tests/test_scm_github_fetch.py` | GitHub list/fetch tests with httpx mock |
| `mcp_server/tests/test_scm_refresh.py` | SCM-backed refresh integration |

---

## Task 1: SCMAdapter Protocol + dataclasses

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/scm/__init__.py` (empty), `mcp_server/src/ai_architect_mcp/scm/base.py`, `mcp_server/tests/test_scm_base.py`

- [ ] **Step 1: Empty `__init__.py`**

```python
```

- [ ] **Step 2: Write `scm/base.py`**

```python
# mcp_server/src/ai_architect_mcp/scm/base.py
"""SCMAdapter Protocol + shared dataclasses + error types.

Adapters are read-only for repo content. The only optional outbound
write is `post_pr_comment` (Phase 1.5). Webhook handling stays the same
shape across hosts: the adapter parses the host-specific payload and
returns a normalized WebhookEvent.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Protocol


class SCMError(Exception):
    """Base error for SCM adapters."""


class WebhookError(SCMError):
    """Raised on signature failure or malformed payload."""


@dataclass(frozen=True)
class ChangedPath:
    path: str
    change_type: str   # "added" | "modified" | "removed"


@dataclass(frozen=True)
class WebhookEvent:
    repo: str          # adapter-native repo identifier (e.g. "ARCH/payments")
    before: str        # commit sha before
    after: str         # commit sha after
    branch: str        # e.g. "refs/heads/main"


class SCMAdapter(Protocol):
    name: str          # "bitbucket-dc" | "github"

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        """Verify HMAC signature, parse payload, return normalized event."""

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        """Return changed paths between two commits on a repo."""

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        """Return {path -> raw bytes} for the given paths at the given ref."""

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        """Return the latest commit sha on a branch — used for polling refresh."""

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        """Phase 1.5 only — implementations may raise NotImplementedError."""
```

- [ ] **Step 3: Write protocol shape tests**

```python
# mcp_server/tests/test_scm_base.py
"""Sanity check the Protocol surface compiles and dataclasses are immutable."""

import pytest

from ai_architect_mcp.scm.base import ChangedPath, WebhookEvent


def test_changed_path_is_frozen():
    cp = ChangedPath(path="x.md", change_type="modified")
    with pytest.raises(Exception):
        cp.path = "y.md"  # type: ignore[misc]


def test_webhook_event_carries_required_fields():
    e = WebhookEvent(repo="A/r", before="a"*40, after="b"*40, branch="refs/heads/main")
    assert e.repo == "A/r"
    assert e.before != e.after
```

- [ ] **Step 4: Run + commit**

Run: `pytest mcp_server/tests/test_scm_base.py -v`
Expected: 2 passed.

```bash
git add mcp_server/src/ai_architect_mcp/scm/ mcp_server/tests/test_scm_base.py
git commit -m "feat(scm): add SCMAdapter Protocol + ChangedPath/WebhookEvent dataclasses"
```

---

## Task 2: Bitbucket DC webhook verification — failing tests

**Files:**
- Create: `mcp_server/tests/fixtures/scm/bitbucket_webhook_valid.json`, `mcp_server/tests/test_scm_bitbucket_webhook.py`

- [ ] **Step 1: Write the BB DC webhook payload fixture**

```json
{
  "eventKey": "repo:refs_changed",
  "repository": { "project": { "key": "ARCH" }, "slug": "payments" },
  "changes": [
    {
      "ref": { "id": "refs/heads/main" },
      "fromHash": "0000000000000000000000000000000000000000",
      "toHash": "abcdef0123456789abcdef0123456789abcdef01"
    }
  ]
}
```

- [ ] **Step 2: Write failing tests**

```python
# mcp_server/tests/test_scm_bitbucket_webhook.py
"""Tests for BitbucketDCAdapter.verify_webhook."""

import hmac
import hashlib
import json
from pathlib import Path

import pytest

from ai_architect_mcp.scm.base import WebhookError
from ai_architect_mcp.scm.bitbucket_dc import BitbucketDCAdapter

FIX = Path(__file__).resolve().parent / "fixtures" / "scm"
SECRET = "wh-secret-test"


def _sign(body: bytes) -> str:
    digest = hmac.new(SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_valid_signature_returns_event():
    body = (FIX / "bitbucket_webhook_valid.json").read_bytes()
    headers = {
        "X-Event-Key": "repo:refs_changed",
        "X-Hub-Signature": _sign(body),
    }
    adapter = BitbucketDCAdapter(base_url="https://bb.example", token="t", webhook_secret=SECRET)
    event = adapter.verify_webhook(headers=headers, body=body)
    assert event.repo == "ARCH/payments"
    assert event.after.startswith("abcdef")
    assert event.branch == "refs/heads/main"


def test_invalid_signature_rejected():
    body = (FIX / "bitbucket_webhook_valid.json").read_bytes()
    headers = {"X-Event-Key": "repo:refs_changed", "X-Hub-Signature": "sha256=00"}
    adapter = BitbucketDCAdapter(base_url="https://bb.example", token="t", webhook_secret=SECRET)
    with pytest.raises(WebhookError):
        adapter.verify_webhook(headers=headers, body=body)


def test_replay_with_tampered_payload_rejected():
    body = b'{"eventKey":"repo:refs_changed","tampered":true}'
    headers = {"X-Event-Key": "repo:refs_changed", "X-Hub-Signature": _sign(body)}
    adapter = BitbucketDCAdapter(base_url="https://bb.example", token="t", webhook_secret=SECRET)
    # Even with a valid signature, the payload is malformed → must reject.
    with pytest.raises(WebhookError):
        adapter.verify_webhook(headers=headers, body=body)


def test_wrong_event_key_rejected():
    body = (FIX / "bitbucket_webhook_valid.json").read_bytes()
    headers = {"X-Event-Key": "diagnostics:ping", "X-Hub-Signature": _sign(body)}
    adapter = BitbucketDCAdapter(base_url="https://bb.example", token="t", webhook_secret=SECRET)
    with pytest.raises(WebhookError):
        adapter.verify_webhook(headers=headers, body=body)
```

- [ ] **Step 3: Run (red) + commit**

Run: `pytest mcp_server/tests/test_scm_bitbucket_webhook.py -v`
Expected: import error.

```bash
git add mcp_server/tests/fixtures/scm/bitbucket_webhook_valid.json mcp_server/tests/test_scm_bitbucket_webhook.py
git commit -m "test(scm): add failing Bitbucket DC webhook tests + fixture"
```

---

## Task 3: BitbucketDCAdapter — implementation (signature + parse)

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/scm/bitbucket_dc.py`

- [ ] **Step 1: Implement the adapter (signature + parse first; fetch/list in Task 5)**

```python
# mcp_server/src/ai_architect_mcp/scm/bitbucket_dc.py
"""BitbucketDCAdapter — Bitbucket Data Center / Server REST API."""

from __future__ import annotations

import hmac
import hashlib
import json
from typing import Mapping

import httpx

from ai_architect_mcp.scm.base import (
    ChangedPath,
    SCMAdapter,
    WebhookError,
    WebhookEvent,
)


class BitbucketDCAdapter(SCMAdapter):
    name = "bitbucket-dc"

    def __init__(self, *, base_url: str, token: str, webhook_secret: str | None = None, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
        self._wh_secret = webhook_secret or ""

    # ------------------------- webhook ----------------------------------- #

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        event_key = headers.get("X-Event-Key") or headers.get("x-event-key")
        if event_key != "repo:refs_changed":
            raise WebhookError(f"unexpected event key: {event_key!r}")

        sig = headers.get("X-Hub-Signature") or headers.get("x-hub-signature")
        if not sig or not sig.startswith("sha256="):
            raise WebhookError("missing X-Hub-Signature")
        expected = "sha256=" + hmac.new(self._wh_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise WebhookError("invalid signature")

        try:
            payload = json.loads(body)
            project = payload["repository"]["project"]["key"]
            slug = payload["repository"]["slug"]
            change = payload["changes"][0]
            return WebhookEvent(
                repo=f"{project}/{slug}",
                before=change["fromHash"],
                after=change["toHash"],
                branch=change["ref"]["id"],
            )
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise WebhookError(f"malformed payload: {exc}") from exc

    # ------------------------- read APIs --------------------------------- #

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        project, slug = repo.split("/", 1)
        r = self._client.get(
            f"/rest/api/1.0/projects/{project}/repos/{slug}/commits",
            params={"until": branch, "limit": 1},
        )
        r.raise_for_status()
        values = r.json().get("values") or []
        if not values:
            raise RuntimeError(f"no commits on {repo}@{branch}")
        return values[0]["id"]

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        project, slug = repo.split("/", 1)
        out: list[ChangedPath] = []
        start = 0
        while True:
            r = self._client.get(
                f"/rest/api/1.0/projects/{project}/repos/{slug}/compare/changes",
                params={"from": before, "to": after, "start": start, "limit": 200},
            )
            r.raise_for_status()
            data = r.json()
            for v in data.get("values", []):
                t = v.get("type", "MODIFY").lower()
                kind = {"add": "added", "modify": "modified", "delete": "removed"}.get(t, "modified")
                out.append(ChangedPath(path=v["path"]["toString"], change_type=kind))
            if data.get("isLastPage", True):
                break
            start = data.get("nextPageStart", start + 200)
        return out

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        project, slug = repo.split("/", 1)
        out: dict[str, bytes] = {}
        for p in paths:
            r = self._client.get(
                f"/rest/api/1.0/projects/{project}/repos/{slug}/raw/{p}",
                params={"at": ref},
            )
            if r.status_code == 404:
                continue
            r.raise_for_status()
            out[p] = r.content
        return out

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        raise NotImplementedError("PR comment is Phase 1.5")
```

- [ ] **Step 2: Run (green for the webhook tests)**

Run: `pytest mcp_server/tests/test_scm_bitbucket_webhook.py -v`
Expected: 4 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/scm/bitbucket_dc.py
git commit -m "feat(scm): implement BitbucketDCAdapter (webhook verify, list, fetch, latest)"
```

---

## Task 4: BitbucketDCAdapter — REST tests with httpx mock

**Files:**
- Create: `mcp_server/tests/test_scm_bitbucket_fetch.py`

- [ ] **Step 1: Add httpx-mock dev dep**

Modify `mcp_server/pyproject.toml` `[project.optional-dependencies] dev`:

```toml
"pytest-httpx>=0.30",
```

Run: `pip install -e mcp_server[dev]`

- [ ] **Step 2: Write tests**

```python
# mcp_server/tests/test_scm_bitbucket_fetch.py
"""REST-level tests for BitbucketDCAdapter using pytest-httpx."""

from pytest_httpx import HTTPXMock

from ai_architect_mcp.scm.bitbucket_dc import BitbucketDCAdapter


BASE = "https://bb.example"


def test_latest_commit_returns_first_value(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/1.0/projects/ARCH/repos/payments/commits?until=main&limit=1",
        json={"values": [{"id": "deadbeef" * 5}]},
    )
    a = BitbucketDCAdapter(base_url=BASE, token="t")
    assert a.latest_commit("ARCH/payments") == "deadbeef" * 5


def test_list_changed_paths_paginates(httpx_mock: HTTPXMock):
    page1 = {"values": [{"path": {"toString": "a.md"}, "type": "ADD"}], "isLastPage": False, "nextPageStart": 200}
    page2 = {"values": [{"path": {"toString": "b.md"}, "type": "MODIFY"}], "isLastPage": True}
    httpx_mock.add_response(json=page1)
    httpx_mock.add_response(json=page2)
    a = BitbucketDCAdapter(base_url=BASE, token="t")
    out = a.list_changed_paths("ARCH/payments", "x", "y")
    assert [c.path for c in out] == ["a.md", "b.md"]
    assert [c.change_type for c in out] == ["added", "modified"]


def test_fetch_paths_returns_raw_bytes(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=f"{BASE}/rest/api/1.0/projects/ARCH/repos/payments/raw/hld.md?at=main", content=b"# hi")
    httpx_mock.add_response(url=f"{BASE}/rest/api/1.0/projects/ARCH/repos/payments/raw/missing.md?at=main", status_code=404)
    a = BitbucketDCAdapter(base_url=BASE, token="t")
    out = a.fetch_paths("ARCH/payments", "main", ["hld.md", "missing.md"])
    assert out == {"hld.md": b"# hi"}
```

- [ ] **Step 3: Run + commit**

Run: `pytest mcp_server/tests/test_scm_bitbucket_fetch.py -v`
Expected: 3 passed.

```bash
git add mcp_server/pyproject.toml mcp_server/tests/test_scm_bitbucket_fetch.py
git commit -m "test(scm): add Bitbucket DC REST tests with pytest-httpx"
```

---

## Task 5: GitHub adapter — failing tests

**Files:**
- Create: `mcp_server/tests/fixtures/scm/github_webhook_valid.json`, `mcp_server/tests/test_scm_github_webhook.py`, `mcp_server/tests/test_scm_github_fetch.py`

- [ ] **Step 1: Write GitHub webhook fixture**

```json
{
  "ref": "refs/heads/main",
  "before": "0000000000000000000000000000000000000000",
  "after": "abcdef0123456789abcdef0123456789abcdef01",
  "repository": { "full_name": "corp-arch/nfr-catalog" }
}
```

- [ ] **Step 2: Write failing webhook tests**

```python
# mcp_server/tests/test_scm_github_webhook.py
"""Tests for GitHubAdapter.verify_webhook."""

import hmac
import hashlib
from pathlib import Path

import pytest

from ai_architect_mcp.scm.base import WebhookError
from ai_architect_mcp.scm.github import GitHubAdapter

FIX = Path(__file__).resolve().parent / "fixtures" / "scm"
SECRET = "wh-secret-gh"


def _sig(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_valid_signature_returns_event():
    body = (FIX / "github_webhook_valid.json").read_bytes()
    headers = {
        "X-GitHub-Event": "push",
        "X-Hub-Signature-256": _sig(body),
    }
    a = GitHubAdapter(base_url="https://api.github.com", token="t", webhook_secret=SECRET)
    event = a.verify_webhook(headers=headers, body=body)
    assert event.repo == "corp-arch/nfr-catalog"
    assert event.branch == "refs/heads/main"


def test_invalid_signature_rejected():
    body = (FIX / "github_webhook_valid.json").read_bytes()
    headers = {"X-GitHub-Event": "push", "X-Hub-Signature-256": "sha256=00"}
    a = GitHubAdapter(base_url="https://api.github.com", token="t", webhook_secret=SECRET)
    with pytest.raises(WebhookError):
        a.verify_webhook(headers=headers, body=body)


def test_non_push_event_rejected():
    body = (FIX / "github_webhook_valid.json").read_bytes()
    headers = {"X-GitHub-Event": "ping", "X-Hub-Signature-256": _sig(body)}
    a = GitHubAdapter(base_url="https://api.github.com", token="t", webhook_secret=SECRET)
    with pytest.raises(WebhookError):
        a.verify_webhook(headers=headers, body=body)
```

- [ ] **Step 3: Write failing fetch tests**

```python
# mcp_server/tests/test_scm_github_fetch.py
"""REST-level tests for GitHubAdapter using pytest-httpx."""

import base64

from pytest_httpx import HTTPXMock

from ai_architect_mcp.scm.github import GitHubAdapter

BASE = "https://api.github.com"


def test_latest_commit(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json=[{"sha": "feedface" * 5}])
    a = GitHubAdapter(base_url=BASE, token="t")
    assert a.latest_commit("corp-arch/nfr-catalog") == "feedface" * 5


def test_list_changed_paths_compare(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json={
        "files": [
            {"filename": "x.md", "status": "added"},
            {"filename": "y.md", "status": "modified"},
            {"filename": "z.bin", "status": "removed"},
        ]
    })
    a = GitHubAdapter(base_url=BASE, token="t")
    out = a.list_changed_paths("corp-arch/nfr-catalog", "a", "b")
    assert [c.path for c in out] == ["x.md", "y.md", "z.bin"]
    assert [c.change_type for c in out] == ["added", "modified", "removed"]


def test_fetch_paths_returns_decoded_content(httpx_mock: HTTPXMock):
    payload = {"content": base64.b64encode(b"# hi").decode("ascii"), "encoding": "base64"}
    httpx_mock.add_response(url=f"{BASE}/repos/corp-arch/nfr-catalog/contents/hld.md?ref=main", json=payload)
    httpx_mock.add_response(url=f"{BASE}/repos/corp-arch/nfr-catalog/contents/missing.md?ref=main", status_code=404)
    a = GitHubAdapter(base_url=BASE, token="t")
    out = a.fetch_paths("corp-arch/nfr-catalog", "main", ["hld.md", "missing.md"])
    assert out == {"hld.md": b"# hi"}
```

- [ ] **Step 4: Run (red) + commit**

Run: `pytest mcp_server/tests/test_scm_github_webhook.py mcp_server/tests/test_scm_github_fetch.py -v`
Expected: import error.

```bash
git add mcp_server/tests/fixtures/scm/github_webhook_valid.json mcp_server/tests/test_scm_github_webhook.py mcp_server/tests/test_scm_github_fetch.py
git commit -m "test(scm): add failing GitHub adapter tests + fixture"
```

---

## Task 6: GitHubAdapter — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/scm/github.py`

- [ ] **Step 1: Implement adapter**

```python
# mcp_server/src/ai_architect_mcp/scm/github.py
"""GitHubAdapter — works against api.github.com or a GitHub Enterprise URL."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Mapping

import httpx

from ai_architect_mcp.scm.base import (
    ChangedPath,
    SCMAdapter,
    WebhookError,
    WebhookEvent,
)


class GitHubAdapter(SCMAdapter):
    name = "github"

    def __init__(self, *, base_url: str, token: str, webhook_secret: str | None = None, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        self._wh_secret = webhook_secret or ""

    # ------------------------- webhook ----------------------------------- #

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        event = headers.get("X-GitHub-Event") or headers.get("x-github-event")
        if event != "push":
            raise WebhookError(f"unexpected event: {event!r}")

        sig = headers.get("X-Hub-Signature-256") or headers.get("x-hub-signature-256")
        if not sig or not sig.startswith("sha256="):
            raise WebhookError("missing X-Hub-Signature-256")
        expected = "sha256=" + hmac.new(self._wh_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise WebhookError("invalid signature")

        try:
            payload = json.loads(body)
            return WebhookEvent(
                repo=payload["repository"]["full_name"],
                before=payload["before"],
                after=payload["after"],
                branch=payload["ref"],
            )
        except (KeyError, json.JSONDecodeError) as exc:
            raise WebhookError(f"malformed payload: {exc}") from exc

    # ------------------------- read APIs --------------------------------- #

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        r = self._client.get(f"/repos/{repo}/commits", params={"sha": branch, "per_page": 1})
        r.raise_for_status()
        items = r.json()
        if not items:
            raise RuntimeError(f"no commits on {repo}@{branch}")
        return items[0]["sha"]

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        r = self._client.get(f"/repos/{repo}/compare/{before}...{after}")
        r.raise_for_status()
        data = r.json()
        out: list[ChangedPath] = []
        for f in data.get("files", []):
            kind = f.get("status", "modified")
            kind_norm = {"renamed": "modified"}.get(kind, kind)
            out.append(ChangedPath(path=f["filename"], change_type=kind_norm))
        return out

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for p in paths:
            r = self._client.get(f"/repos/{repo}/contents/{p}", params={"ref": ref})
            if r.status_code == 404:
                continue
            r.raise_for_status()
            data = r.json()
            if data.get("encoding") == "base64":
                out[p] = base64.b64decode(data["content"])
            else:
                out[p] = data.get("content", "").encode("utf-8")
        return out

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        raise NotImplementedError("PR comment is Phase 1.5")
```

- [ ] **Step 2: Run + commit**

Run: `pytest mcp_server/tests/test_scm_github_webhook.py mcp_server/tests/test_scm_github_fetch.py -v`
Expected: 6 passed.

```bash
git add mcp_server/src/ai_architect_mcp/scm/github.py
git commit -m "feat(scm): implement GitHubAdapter (webhook verify, list, fetch, latest)"
```

---

## Task 7: Adapter registry + config wiring

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/scm/registry.py`
- Modify: `mcp_server/src/ai_architect_mcp/config.py` (add `scm_credentials` model)

- [ ] **Step 1: Extend config**

Add to `mcp_server/src/ai_architect_mcp/config.py`:

```python
class SCMHostCreds(BaseModel):
    base_url: str
    token_env: str | None = None       # laptop mode
    token_ref: str | None = None       # shared mode (vault://...)


class SCMCredentials(BaseModel):
    bitbucket_dc: SCMHostCreds | None = Field(default=None, alias="bitbucket-dc")
    github: SCMHostCreds | None = None

    class Config:
        populate_by_name = True


# In the Config class, add:
#   scm_credentials: SCMCredentials = SCMCredentials()
```

Update the `Config` model to include `scm_credentials: SCMCredentials = SCMCredentials()`.

- [ ] **Step 2: Write the registry**

```python
# mcp_server/src/ai_architect_mcp/scm/registry.py
"""Build an SCMAdapter from config for a given content repo entry."""

from __future__ import annotations

import os

from ai_architect_mcp.config import Config, ContentRepo
from ai_architect_mcp.scm.base import SCMAdapter
from ai_architect_mcp.scm.bitbucket_dc import BitbucketDCAdapter
from ai_architect_mcp.scm.github import GitHubAdapter


def _resolve_token(creds) -> str:
    if creds.token_env:
        val = os.environ.get(creds.token_env)
        if not val:
            raise RuntimeError(f"env var {creds.token_env} not set")
        return val
    if creds.token_ref:
        # Phase 1 v0 supports laptop env-var mode only. Vault wiring is Plan I.
        raise RuntimeError("vault token_ref is not supported in laptop mode (Plan I adds it)")
    raise RuntimeError("no token configured")


def _resolve_webhook_secret(repo: ContentRepo) -> str | None:
    if not repo.webhook_secret_ref:
        return None
    if repo.webhook_secret_ref.startswith("env:"):
        return os.environ.get(repo.webhook_secret_ref.removeprefix("env:"))
    return None  # vault is Plan I


def build_adapter(repo: ContentRepo, cfg: Config) -> SCMAdapter:
    if repo.scm == "bitbucket-dc":
        creds = cfg.scm_credentials.bitbucket_dc
        if not creds:
            raise RuntimeError("scm_credentials.bitbucket-dc is required for repo " + repo.id)
        return BitbucketDCAdapter(
            base_url=creds.base_url,
            token=_resolve_token(creds),
            webhook_secret=_resolve_webhook_secret(repo),
        )
    if repo.scm == "github":
        creds = cfg.scm_credentials.github
        if not creds:
            raise RuntimeError("scm_credentials.github is required for repo " + repo.id)
        return GitHubAdapter(
            base_url=creds.base_url,
            token=_resolve_token(creds),
            webhook_secret=_resolve_webhook_secret(repo),
        )
    raise RuntimeError(f"unknown scm: {repo.scm}")
```

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/scm/registry.py mcp_server/src/ai_architect_mcp/config.py
git commit -m "feat(scm): add registry.build_adapter + scm_credentials config"
```

---

## Task 8: SCM-backed refresh — failing tests

**Files:**
- Create: `mcp_server/tests/test_scm_refresh.py`

- [ ] **Step 1: Write tests**

```python
# mcp_server/tests/test_scm_refresh.py
"""Tests for refresh_repo_via_scm — uses an in-memory fake adapter."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ai_architect_mcp.index.refresh import RefreshStats, refresh_repo_via_scm
from ai_architect_mcp.index.store import Store
from ai_architect_mcp.scm.base import ChangedPath, SCMAdapter


@dataclass
class FakeAdapter(SCMAdapter):
    name: str = "fake"
    files: dict[str, bytes] = None
    head: str = "sha-1"

    def verify_webhook(self, headers, body): raise NotImplementedError
    def post_pr_comment(self, repo, pr_id, body): raise NotImplementedError
    def latest_commit(self, repo, branch="main") -> str: return self.head
    def list_changed_paths(self, repo, before, after) -> list[ChangedPath]:
        if before == "":
            return [ChangedPath(path=p, change_type="added") for p in (self.files or {})]
        return []
    def fetch_paths(self, repo, ref, paths) -> dict[str, bytes]:
        return {p: self.files[p] for p in paths if p in (self.files or {})}


class _StubEmbedder:
    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i, hash(t) % 384] = 1.0
        return out


def test_initial_refresh_indexes_all_markdown(tmp_path: Path):
    store = Store(db_path=tmp_path / "i.sqlite"); store.init_schema()
    files = {
        "hld.md": b"---\nid: SOL-x-HLD\n---\n# Context (C4 L1)\nhello\n",
        "skip.bin": b"\x00\x01",
    }
    adapter = FakeAdapter(files=files)
    stats = refresh_repo_via_scm(
        repo_id="solution-x", scm_repo="A/x",
        adapter=adapter, store=store, embedder=_StubEmbedder(),
    )
    assert isinstance(stats, RefreshStats)
    assert stats.docs_indexed == 1
    assert stats.chunks_indexed >= 1


def test_subsequent_refresh_with_no_changes_is_noop(tmp_path: Path):
    store = Store(db_path=tmp_path / "i.sqlite"); store.init_schema()
    files = {"hld.md": b"---\nid: SOL-x-HLD\n---\n# C\nbody\n"}
    adapter = FakeAdapter(files=files)
    refresh_repo_via_scm(repo_id="x", scm_repo="A/x", adapter=adapter, store=store, embedder=_StubEmbedder())
    again = refresh_repo_via_scm(repo_id="x", scm_repo="A/x", adapter=adapter, store=store, embedder=_StubEmbedder())
    assert again.docs_indexed == 0
```

- [ ] **Step 2: Run (red) + commit**

Run: `pytest mcp_server/tests/test_scm_refresh.py -v`
Expected: import error.

```bash
git add mcp_server/tests/test_scm_refresh.py
git commit -m "test(scm): add failing SCM-backed refresh tests"
```

---

## Task 9: SCM-backed refresh — implementation

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/index/refresh.py`

- [ ] **Step 1: Add `refresh_repo_via_scm` and a small cursor table**

Append to `refresh.py`:

```python
from ai_architect_mcp.scm.base import SCMAdapter


def _ensure_cursor_table(store: Store) -> None:
    store._con.execute(
        "CREATE TABLE IF NOT EXISTS scm_cursor ("
        "  repo TEXT PRIMARY KEY,"
        "  last_commit TEXT NOT NULL"
        ")"
    )
    store._con.commit()


def _cursor(store: Store, repo_id: str) -> str:
    _ensure_cursor_table(store)
    row = store._con.execute(
        "SELECT last_commit FROM scm_cursor WHERE repo=?", (repo_id,)
    ).fetchone()
    return row["last_commit"] if row else ""


def _set_cursor(store: Store, repo_id: str, sha: str) -> None:
    _ensure_cursor_table(store)
    store._con.execute(
        "INSERT INTO scm_cursor(repo, last_commit) VALUES (?,?) "
        "ON CONFLICT(repo) DO UPDATE SET last_commit=excluded.last_commit",
        (repo_id, sha),
    )
    store._con.commit()


def refresh_repo_via_scm(
    *,
    repo_id: str,
    scm_repo: str,
    adapter: SCMAdapter,
    store: Store,
    embedder: _Embedder,
    branch: str = "main",
) -> RefreshStats:
    """Pull markdown changes since the last refresh and index them."""
    head = adapter.latest_commit(scm_repo, branch=branch)
    last = _cursor(store, repo_id)
    if last == head:
        return RefreshStats(docs_seen=0, docs_indexed=0, chunks_indexed=0)

    if last == "":
        # First-time index: list everything by walking the diff against the
        # empty tree. Adapters return all paths in this case.
        changed = adapter.list_changed_paths(scm_repo, before="", after=head)
    else:
        changed = adapter.list_changed_paths(scm_repo, before=last, after=head)

    md_paths = [c.path for c in changed if c.path.endswith(".md") and c.change_type != "removed"]
    files = adapter.fetch_paths(scm_repo, ref=head, paths=md_paths) if md_paths else {}

    docs_indexed = 0
    chunks_indexed = 0
    for path, blob in files.items():
        chunks = chunk_markdown(repo=repo_id, path=path, text=blob.decode("utf-8", errors="replace"))
        if not chunks:
            continue
        embs = embedder.encode([c.text for c in chunks])
        store.upsert_chunks(chunks, embs)
        docs_indexed += 1
        chunks_indexed += len(chunks)

    _set_cursor(store, repo_id, head)
    return RefreshStats(docs_seen=len(md_paths), docs_indexed=docs_indexed, chunks_indexed=chunks_indexed)
```

- [ ] **Step 2: Run + commit**

Run: `pytest mcp_server/tests/test_scm_refresh.py -v`
Expected: 2 passed.

```bash
git add mcp_server/src/ai_architect_mcp/index/refresh.py
git commit -m "feat(index): add refresh_repo_via_scm with cursor tracking"
```

---

## Task 10: `refresh_index` MCP tool

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/tools.py`

- [ ] **Step 1: Add tool definition + handler**

Inside `_list_tools`, append:

```python
Tool(
    name="refresh_index",
    description="Trigger an SCM-backed refresh for one repo (or all). Returns stats per repo.",
    inputSchema={
        "type": "object",
        "properties": {"repo_id": {"type": "string"}},
        "additionalProperties": False,
    },
),
```

Inside `_call_tool`, before `raise ValueError(...)`:

```python
if name == "refresh_index":
    from ai_architect_mcp.config import load_config
    from ai_architect_mcp.index.refresh import refresh_repo_via_scm
    from ai_architect_mcp.scm.registry import build_adapter

    cfg = load_config()
    targets = [r for r in cfg.content_repos if not arguments.get("repo_id") or r.id == arguments["repo_id"]]
    out: list[dict] = []
    for r in targets:
        adapter = build_adapter(r, cfg)
        stats = refresh_repo_via_scm(
            repo_id=r.id, scm_repo=r.repo,
            adapter=adapter, store=_server_store(), embedder=_server_embedder(),
        )
        out.append({"repo_id": r.id, "docs_indexed": stats.docs_indexed, "chunks_indexed": stats.chunks_indexed})
    _audit_call(name, arguments, started, f"{len(out)} repos refreshed")
    return [TextContent(type="text", text=_json({"results": out}))]
```

- [ ] **Step 2: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/tools.py
git commit -m "feat(mcp): register refresh_index tool"
```

---

## Task 11: Polling loop wired into the server

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/server.py`

- [ ] **Step 1: Add a refresh loop alongside the server**

Update `_run` in `server.py`:

```python
async def _run(cfg: Config) -> None:
    server = build_server(cfg)
    host, port = cfg.mcp.bind.split(":")

    refresh_task = asyncio.create_task(_refresh_loop(cfg))

    try:
        from mcp.server.streamable_http import StreamableHTTPServerTransport
        transport = StreamableHTTPServerTransport(
            app_name="ai-architect-mcp",
            host=host,
            port=int(port),
        )
        log.info("ai-architect-mcp listening on http://%s:%s (auth=%s)", host, port, cfg.mcp.auth)
        await server.run_streamable_http(transport)
    finally:
        refresh_task.cancel()


async def _refresh_loop(cfg: Config) -> None:
    """Periodically refresh every configured content repo (laptop mode default)."""
    interval = float(cfg.raw.get("refresh", {}).get("interval_seconds", 300))
    if cfg.raw.get("refresh", {}).get("mode") == "webhook":
        return  # shared mode handles refresh via /webhook
    if interval <= 0:
        return

    from ai_architect_mcp.index.refresh import refresh_repo_via_scm
    from ai_architect_mcp.scm.registry import build_adapter
    from ai_architect_mcp.tools import _server_embedder, _server_store

    while True:
        for r in cfg.content_repos:
            try:
                adapter = build_adapter(r, cfg)
                refresh_repo_via_scm(
                    repo_id=r.id, scm_repo=r.repo,
                    adapter=adapter, store=_server_store(), embedder=_server_embedder(),
                )
            except Exception as exc:  # do not crash the loop
                log.warning("refresh of %s failed: %s", r.id, exc)
        await asyncio.sleep(interval)
```

- [ ] **Step 2: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/server.py
git commit -m "feat(mcp): add background polling refresh loop in laptop mode"
```

---

## Task 12: Final verify + tag

- [ ] **Step 1: Run the full test suite**

Run: `pytest mcp_server/ -v`
Expected: ~46 passed (~14 added).

- [ ] **Step 2: Lint**

Run: `ruff check mcp_server/ && ruff format --check mcp_server/`

- [ ] **Step 3: Manual smoke against a real Bitbucket DC repo**

Set:
```bash
export AIA_BB_TOKEN="<a real read-only PAT>"
```

Edit `~/.config/ai-architect/config.yaml`:

```yaml
scm_credentials:
  bitbucket-dc:
    base_url: https://bitbucket.example.com
    token_env: AIA_BB_TOKEN

content_repos:
  - id: solution-payments
    scm: bitbucket-dc
    repo: ARCH/solution-payments-arch
    kind: solution
```

Run: `ai-architect serve`. Within 5 minutes the audit log should show
`refresh_index` calls and `~/.local/share/ai-architect/index.sqlite`
should grow.

Then in Claude Code: `search_docs("idempotency")` — verify hits land.

- [ ] **Step 4: Tag**

```bash
git tag plan-d-complete
```

---

## Verification

- `pytest mcp_server/` → all green.
- BB DC and GitHub adapters both round-trip webhook + list + fetch.
- `refresh_index` MCP tool refreshes every configured repo on demand.
- Background polling refresh ticks every `refresh.interval_seconds`.
- A real BB DC repo's markdown is searchable from any MCP-aware harness.

This unblocks Plan E (Jira adapter), which is independent of the index path.
