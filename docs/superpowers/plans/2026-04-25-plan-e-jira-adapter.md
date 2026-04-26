# Plan E — Jira adapter (user-PAT pass-through) + 8 Jira tools

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the `IssueTracker` Protocol, ship `JiraTracker` (Atlassian Cloud + Jira Data Center via the same v2/v3 REST surface), wire the user-PAT pass-through (`X-Jira-Token` header), and register all 8 Jira MCP tools (4 reads, 4 writes). PAT must never be persisted, logged, or written to the audit row. End state: an architect supplies their own Jira PAT once via config, and `claude /update-status review` transitions the corresponding review ticket on the architect's behalf.

**Architecture:** New `issues/` package with `base.py` (Protocol + dataclasses) and `jira.py`. Per-call `user_pat` argument keeps the credential out of any state held on MCP. `JiraTracker` resolves project/issue-type/transition/link from `Config.issue_tracker` (default + per-content-repo overrides) and uses Jira's `myself` endpoint to record `jira_account_id` in the audit row. The MCP tool layer extracts the PAT from the request's `X-Jira-Token` header and passes it through; if the header is missing on a Jira tool, the call fails with a clear error before reaching Jira.

**Tech Stack:** Python 3.11+, `httpx>=0.27` (already a dep), `pytest-httpx` (added in Plan D). No new third-party deps.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §3 (decision #14 — per-repo Jira config + user-PAT pass-through), §9.1 (Jira auth), §9.4 (IssueTracker Protocol with `user_pat`), §16.1 (PAT pass-through test).

## Dependencies

- **Plan B** (config loader, audit emitter, MCP tool registration).
- **Plan D** (`pytest-httpx` is already in dev deps).

## File structure

| Path | Responsibility |
|---|---|
| `mcp_server/src/ai_architect_mcp/issues/__init__.py` | Empty |
| `mcp_server/src/ai_architect_mcp/issues/base.py` | `IssueTracker` Protocol + `Issue` dataclass + `IssueTrackerError` |
| `mcp_server/src/ai_architect_mcp/issues/jira.py` | `JiraTracker` |
| `mcp_server/src/ai_architect_mcp/issues/registry.py` | `build_issue_tracker(cfg) -> IssueTracker` + `resolve_repo_config(repo_id, cfg)` |
| `mcp_server/src/ai_architect_mcp/config.py` | (modify) add `issue_tracker` model |
| `mcp_server/src/ai_architect_mcp/tools.py` | (modify) register 8 Jira tools, extract `X-Jira-Token` |
| `mcp_server/tests/fixtures/jira/issue_PAY_42.json` | Recorded `GET /issue/PAY-42` response |
| `mcp_server/tests/test_jira_get.py` | Read-tool tests against pytest-httpx |
| `mcp_server/tests/test_jira_create_transition.py` | Write-tool tests |
| `mcp_server/tests/test_jira_pat_passthrough.py` | PAT must travel + never be logged |
| `mcp_server/tests/test_issue_tracker_config.py` | Config + `resolve_repo_config` precedence |

---

## Task 1: Issues package skeleton + Protocol

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/issues/__init__.py` (empty), `mcp_server/src/ai_architect_mcp/issues/base.py`

- [ ] **Step 1: Empty `__init__.py`**

```python
```

- [ ] **Step 2: Write `issues/base.py`**

```python
# mcp_server/src/ai_architect_mcp/issues/base.py
"""IssueTracker Protocol + shared types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Protocol


class IssueTrackerError(Exception):
    """Base error for issue tracker adapters."""


class MissingPATError(IssueTrackerError):
    """Raised when a tool that needs a user PAT is called without one."""


@dataclass(frozen=True)
class Issue:
    id: str               # Jira key, e.g. "PAY-42"
    summary: str
    status: str
    issue_type: str
    project: str
    url: str
    fields: Mapping[str, object]


@dataclass(frozen=True)
class JiraIdentity:
    account_id: str
    display_name: str


class IssueTracker(Protocol):
    name: str            # "jira"

    def whoami(self, *, user_pat: str) -> JiraIdentity: ...
    def get_issue(self, issue_id: str, *, user_pat: str) -> Issue: ...
    def search(self, jql: str, *, user_pat: str, top_k: int = 25) -> list[Issue]: ...
    def list_review_tickets(self, doc_id: str, *, user_pat: str) -> list[Issue]: ...

    def create_review_ticket(
        self, *, repo_id: str, doc_id: str, summary: str, reviewers: list[str] | None, user_pat: str
    ) -> Issue: ...
    def transition(self, issue_id: str, transition_name: str, *, user_pat: str) -> None: ...
    def link(self, issue_id: str, target_doc_id: str, link_type: str, *, user_pat: str) -> None: ...
    def comment(self, issue_id: str, body: str, *, user_pat: str) -> None: ...
```

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/issues/
git commit -m "feat(issues): add IssueTracker Protocol + Issue/JiraIdentity types"
```

---

## Task 2: Config models for issue_tracker

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/config.py`
- Create: `mcp_server/tests/test_issue_tracker_config.py`

- [ ] **Step 1: Extend `Config`**

Add to `config.py`:

```python
class JiraTransitions(BaseModel):
    to_review: str
    to_approved: str
    to_rejected: str


class IssueTrackerProfile(BaseModel):
    project_key: str
    issue_type: str
    transitions: JiraTransitions
    link_type: str = "Relates"


class IssueTrackerConfig(BaseModel):
    type: Literal["jira"] = "jira"
    base_url: str
    default: IssueTrackerProfile
    overrides: dict[str, IssueTrackerProfile] = Field(default_factory=dict)


# Add to Config:
#   issue_tracker: IssueTrackerConfig | None = None
```

- [ ] **Step 2: Write tests**

```python
# mcp_server/tests/test_issue_tracker_config.py
"""Tests for issue_tracker config + resolve_repo_config."""

from pathlib import Path

import pytest

from ai_architect_mcp.config import ConfigError, load_config
from ai_architect_mcp.issues.registry import resolve_repo_config


def _write(p: Path, body: str) -> None:
    p.write_text(body, encoding="utf-8")


def test_load_default_only(tmp_config_dir: Path):
    _write(tmp_config_dir / "config.yaml", """\
mcp:
  bind: 127.0.0.1:8765
  auth: disabled
issue_tracker:
  type: jira
  base_url: https://jira.example.com
  default:
    project_key: ARCH
    issue_type: "Architecture Review"
    transitions:
      to_review: "Submit for Review"
      to_approved: "Approve"
      to_rejected: "Reject"
    link_type: "Relates"
content_repos: []
""")
    cfg = load_config()
    profile = resolve_repo_config(repo_id=None, cfg=cfg)
    assert profile.project_key == "ARCH"
    assert profile.transitions.to_approved == "Approve"


def test_override_takes_precedence(tmp_config_dir: Path):
    _write(tmp_config_dir / "config.yaml", """\
mcp: { bind: 127.0.0.1:8765, auth: disabled }
issue_tracker:
  type: jira
  base_url: https://jira.example.com
  default:
    project_key: ARCH
    issue_type: Task
    transitions: { to_review: a, to_approved: b, to_rejected: c }
  overrides:
    solution-payments-v2:
      project_key: PAY
      issue_type: Bug
      transitions: { to_review: x, to_approved: y, to_rejected: z }
content_repos: []
""")
    cfg = load_config()
    profile = resolve_repo_config(repo_id="solution-payments-v2", cfg=cfg)
    assert profile.project_key == "PAY"
    assert profile.issue_type == "Bug"


def test_missing_issue_tracker_raises(tmp_config_dir: Path):
    _write(tmp_config_dir / "config.yaml", """\
mcp: { bind: 127.0.0.1:8765, auth: disabled }
content_repos: []
""")
    cfg = load_config()
    with pytest.raises(ConfigError):
        resolve_repo_config(repo_id=None, cfg=cfg)
```

- [ ] **Step 3: Run (red) + commit**

Run: `pytest mcp_server/tests/test_issue_tracker_config.py -v`
Expected: import error (registry doesn't exist yet).

```bash
git add mcp_server/src/ai_architect_mcp/config.py mcp_server/tests/test_issue_tracker_config.py
git commit -m "feat+test(config): add issue_tracker config model and tests"
```

---

## Task 3: Issue tracker registry

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/issues/registry.py`

- [ ] **Step 1: Write registry**

```python
# mcp_server/src/ai_architect_mcp/issues/registry.py
"""Build the active IssueTracker + resolve per-repo config."""

from __future__ import annotations

from ai_architect_mcp.config import (
    Config,
    ConfigError,
    IssueTrackerConfig,
    IssueTrackerProfile,
)
from ai_architect_mcp.issues.base import IssueTracker
from ai_architect_mcp.issues.jira import JiraTracker


def build_issue_tracker(cfg: Config) -> IssueTracker:
    if cfg.issue_tracker is None:
        raise ConfigError("issue_tracker config is required for any Jira tool")
    it = cfg.issue_tracker
    if it.type == "jira":
        return JiraTracker(base_url=it.base_url)
    raise ConfigError(f"unsupported issue tracker type: {it.type}")


def resolve_repo_config(*, repo_id: str | None, cfg: Config) -> IssueTrackerProfile:
    if cfg.issue_tracker is None:
        raise ConfigError("issue_tracker config is required for any Jira tool")
    if repo_id and repo_id in cfg.issue_tracker.overrides:
        return cfg.issue_tracker.overrides[repo_id]
    return cfg.issue_tracker.default
```

- [ ] **Step 2: Run config tests (green)**

Run: `pytest mcp_server/tests/test_issue_tracker_config.py -v`
Expected: 3 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/issues/registry.py
git commit -m "feat(issues): add registry.build_issue_tracker + resolve_repo_config"
```

---

## Task 4: JiraTracker — failing tests for reads

**Files:**
- Create: `mcp_server/tests/fixtures/jira/issue_PAY_42.json`, `mcp_server/tests/test_jira_get.py`

- [ ] **Step 1: Write Jira issue fixture**

```json
{
  "id": "10042",
  "key": "PAY-42",
  "self": "https://jira.example.com/rest/api/3/issue/10042",
  "fields": {
    "summary": "Review HLD for payments-v2",
    "status": { "name": "In Review" },
    "issuetype": { "name": "Architecture Review" },
    "project": { "key": "PAY" }
  }
}
```

- [ ] **Step 2: Write failing tests**

```python
# mcp_server/tests/test_jira_get.py
"""Tests for JiraTracker read methods."""

from pathlib import Path

import pytest
from pytest_httpx import HTTPXMock

from ai_architect_mcp.issues.base import MissingPATError
from ai_architect_mcp.issues.jira import JiraTracker

FIX = Path(__file__).resolve().parent / "fixtures" / "jira"
BASE = "https://jira.example.com"


def test_get_issue_returns_normalized_record(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/3/issue/PAY-42",
        match_headers={"Authorization": "Bearer pat-1234"},
        json=__import__("json").loads((FIX / "issue_PAY_42.json").read_text()),
    )
    t = JiraTracker(base_url=BASE)
    issue = t.get_issue("PAY-42", user_pat="pat-1234")
    assert issue.id == "PAY-42"
    assert issue.summary == "Review HLD for payments-v2"
    assert issue.status == "In Review"
    assert issue.project == "PAY"


def test_search_jql(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json={"issues": [
        {"key": "PAY-1", "fields": {"summary": "A", "status": {"name": "Open"}, "issuetype": {"name": "Task"}, "project": {"key": "PAY"}}},
        {"key": "PAY-2", "fields": {"summary": "B", "status": {"name": "Done"}, "issuetype": {"name": "Task"}, "project": {"key": "PAY"}}},
    ]})
    t = JiraTracker(base_url=BASE)
    out = t.search("project = PAY", user_pat="p", top_k=25)
    assert [i.id for i in out] == ["PAY-1", "PAY-2"]


def test_whoami_returns_account_id(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json={"accountId": "abc-123", "displayName": "Esa S."})
    t = JiraTracker(base_url=BASE)
    me = t.whoami(user_pat="p")
    assert me.account_id == "abc-123"
    assert me.display_name == "Esa S."


def test_missing_pat_raises():
    t = JiraTracker(base_url=BASE)
    with pytest.raises(MissingPATError):
        t.get_issue("PAY-42", user_pat="")
```

- [ ] **Step 3: Run (red) + commit**

Run: `pytest mcp_server/tests/test_jira_get.py -v`
Expected: import error.

```bash
git add mcp_server/tests/fixtures/jira/ mcp_server/tests/test_jira_get.py
git commit -m "test(jira): add failing read-tool tests + issue fixture"
```

---

## Task 5: JiraTracker — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/issues/jira.py`

- [ ] **Step 1: Implement JiraTracker**

```python
# mcp_server/src/ai_architect_mcp/issues/jira.py
"""JiraTracker — works against Atlassian Cloud (v3) and Jira DC (v2 or v3).

The user PAT is *never* persisted on this object. It is required on
every call and used to construct a one-shot httpx request. PATs are not
logged anywhere — see ai_architect_mcp.audit, which only stores
oidc_user, jira_account_id, and an args_hash.
"""

from __future__ import annotations

import httpx

from ai_architect_mcp.issues.base import (
    Issue,
    IssueTracker,
    IssueTrackerError,
    JiraIdentity,
    MissingPATError,
)


def _ensure_pat(pat: str) -> None:
    if not pat or not pat.strip():
        raise MissingPATError("Jira tool requires X-Jira-Token; ask the user to configure their PAT")


def _to_issue(payload: dict) -> Issue:
    fields = payload.get("fields") or {}
    return Issue(
        id=payload.get("key", ""),
        summary=fields.get("summary", ""),
        status=(fields.get("status") or {}).get("name", ""),
        issue_type=(fields.get("issuetype") or {}).get("name", ""),
        project=(fields.get("project") or {}).get("key", ""),
        url=payload.get("self", ""),
        fields=fields,
    )


class JiraTracker(IssueTracker):
    name = "jira"

    def __init__(self, *, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _client(self, pat: str) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=self._timeout,
            headers={
                "Authorization": f"Bearer {pat}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )

    def whoami(self, *, user_pat: str) -> JiraIdentity:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.get("/rest/api/3/myself")
            r.raise_for_status()
            data = r.json()
            return JiraIdentity(account_id=data.get("accountId", ""), display_name=data.get("displayName", ""))

    def get_issue(self, issue_id: str, *, user_pat: str) -> Issue:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.get(f"/rest/api/3/issue/{issue_id}")
            if r.status_code == 404:
                raise IssueTrackerError(f"issue not found: {issue_id}")
            r.raise_for_status()
            return _to_issue(r.json())

    def search(self, jql: str, *, user_pat: str, top_k: int = 25) -> list[Issue]:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.post("/rest/api/3/search", json={"jql": jql, "maxResults": top_k})
            r.raise_for_status()
            return [_to_issue(item) for item in r.json().get("issues", [])]

    def list_review_tickets(self, doc_id: str, *, user_pat: str) -> list[Issue]:
        return self.search(f'"AI-Architect Doc" = "{doc_id}"', user_pat=user_pat, top_k=50)

    def create_review_ticket(
        self,
        *,
        repo_id: str,
        doc_id: str,
        summary: str,
        reviewers: list[str] | None,
        user_pat: str,
        project_key: str,
        issue_type: str,
    ) -> Issue:
        _ensure_pat(user_pat)
        body: dict = {
            "fields": {
                "project": {"key": project_key},
                "issuetype": {"name": issue_type},
                "summary": summary,
                "labels": ["ai-architect", f"doc:{doc_id}"],
            }
        }
        if reviewers:
            body["fields"]["customfield_reviewers"] = [{"name": r} for r in reviewers]
        with self._client(user_pat) as c:
            r = c.post("/rest/api/3/issue", json=body)
            r.raise_for_status()
            created = r.json()
            return self.get_issue(created["key"], user_pat=user_pat)

    def transition(self, issue_id: str, transition_name: str, *, user_pat: str) -> None:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.get(f"/rest/api/3/issue/{issue_id}/transitions")
            r.raise_for_status()
            transitions = r.json().get("transitions", [])
            tid = next((t["id"] for t in transitions if t.get("name") == transition_name), None)
            if not tid:
                raise IssueTrackerError(f"no transition named {transition_name!r} for {issue_id}")
            r = c.post(
                f"/rest/api/3/issue/{issue_id}/transitions",
                json={"transition": {"id": tid}},
            )
            r.raise_for_status()

    def link(self, issue_id: str, target_doc_id: str, link_type: str, *, user_pat: str) -> None:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.post(
                f"/rest/api/3/issue/{issue_id}/comment",
                json={"body": f"Linked to architecture doc {target_doc_id} ({link_type})"},
            )
            r.raise_for_status()

    def comment(self, issue_id: str, body: str, *, user_pat: str) -> None:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.post(f"/rest/api/3/issue/{issue_id}/comment", json={"body": body})
            r.raise_for_status()
```

- [ ] **Step 2: Run + commit**

Run: `pytest mcp_server/tests/test_jira_get.py -v`
Expected: 4 passed.

```bash
git add mcp_server/src/ai_architect_mcp/issues/jira.py
git commit -m "feat(jira): implement JiraTracker (whoami/get/search/create/transition/link/comment)"
```

---

## Task 6: Write tools — failing tests

**Files:**
- Create: `mcp_server/tests/test_jira_create_transition.py`

- [ ] **Step 1: Write tests**

```python
# mcp_server/tests/test_jira_create_transition.py
"""Tests for JiraTracker write operations."""

from pytest_httpx import HTTPXMock

from ai_architect_mcp.issues.jira import JiraTracker

BASE = "https://jira.example.com"


def test_create_review_ticket_posts_then_gets(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        method="POST", url=f"{BASE}/rest/api/3/issue", json={"key": "PAY-99"},
        match_headers={"Authorization": "Bearer pat-x"},
    )
    httpx_mock.add_response(
        method="GET", url=f"{BASE}/rest/api/3/issue/PAY-99",
        match_headers={"Authorization": "Bearer pat-x"},
        json={"key": "PAY-99", "fields": {"summary": "S", "status": {"name": "Open"}, "issuetype": {"name": "Architecture Review"}, "project": {"key": "PAY"}}},
    )
    t = JiraTracker(base_url=BASE)
    issue = t.create_review_ticket(
        repo_id="solution-payments-v2",
        doc_id="SOL-payments-v2-HLD",
        summary="S",
        reviewers=None,
        user_pat="pat-x",
        project_key="PAY",
        issue_type="Architecture Review",
    )
    assert issue.id == "PAY-99"


def test_transition_resolves_id_then_posts(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/3/issue/PAY-1/transitions",
        json={"transitions": [{"id": "21", "name": "In Review"}, {"id": "31", "name": "Approve"}]},
    )
    httpx_mock.add_response(
        method="POST",
        url=f"{BASE}/rest/api/3/issue/PAY-1/transitions",
        match_json={"transition": {"id": "31"}},
        json={},
    )
    t = JiraTracker(base_url=BASE)
    t.transition("PAY-1", "Approve", user_pat="p")
```

- [ ] **Step 2: Run + commit**

Run: `pytest mcp_server/tests/test_jira_create_transition.py -v`
Expected: 2 passed.

```bash
git add mcp_server/tests/test_jira_create_transition.py
git commit -m "test(jira): cover create_review_ticket + transition"
```

---

## Task 7: Wire 8 Jira tools into MCP

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/tools.py`

- [ ] **Step 1: Top of file — extend imports + helpers**

Add imports:

```python
from ai_architect_mcp.issues.base import IssueTrackerError, MissingPATError
from ai_architect_mcp.issues.registry import build_issue_tracker, resolve_repo_config
```

Add a helper to extract the PAT from request headers. The MCP SDK exposes
`mcp.server.lowlevel.helper_types.RequestContext` carrying transport
metadata; in Streamable HTTP, the original HTTP headers are accessible
via `server.request_context().request.headers` (read the SDK's
streamable_http example to confirm the exact attribute name in the
pinned version):

```python
def _user_pat_from_request(server) -> str:
    try:
        ctx = server.request_context()
        headers = getattr(ctx.request, "headers", {})
        return headers.get("X-Jira-Token") or headers.get("x-jira-token") or ""
    except Exception:
        return ""
```

- [ ] **Step 2: Inside `_list_tools`, append eight Jira tools**

```python
Tool(name="get_issue",          description="Fetch a Jira issue by key.",
     inputSchema={"type":"object","required":["issue_id"],"properties":{"issue_id":{"type":"string"}},"additionalProperties":False}),
Tool(name="search_issues",      description="Search Jira issues by JQL.",
     inputSchema={"type":"object","required":["jql"],"properties":{"jql":{"type":"string"},"top_k":{"type":"integer","default":25}},"additionalProperties":False}),
Tool(name="list_review_tickets",description="List review tickets linked to a doc id.",
     inputSchema={"type":"object","required":["doc_id"],"properties":{"doc_id":{"type":"string"}},"additionalProperties":False}),
Tool(name="create_review_ticket",description="Create a review ticket using the configured project + issue type.",
     inputSchema={"type":"object","required":["repo_id","doc_id","summary"],
                   "properties":{"repo_id":{"type":"string"},"doc_id":{"type":"string"},"summary":{"type":"string"},"reviewers":{"type":"array","items":{"type":"string"}}},
                   "additionalProperties":False}),
Tool(name="transition_review_ticket",description="Move a review ticket through its workflow.",
     inputSchema={"type":"object","required":["issue_id","to"],
                   "properties":{"issue_id":{"type":"string"},"to":{"type":"string","enum":["review","approved","rejected"]},"repo_id":{"type":"string"}},
                   "additionalProperties":False}),
Tool(name="link_doc_to_issue", description="Add a link from a doc id to an issue.",
     inputSchema={"type":"object","required":["issue_id","doc_id"],
                   "properties":{"issue_id":{"type":"string"},"doc_id":{"type":"string"},"link_type":{"type":"string","default":"Relates"}},
                   "additionalProperties":False}),
Tool(name="comment_on_issue",  description="Post a comment on a Jira issue.",
     inputSchema={"type":"object","required":["issue_id","body"],
                   "properties":{"issue_id":{"type":"string"},"body":{"type":"string"}},
                   "additionalProperties":False}),
Tool(name="jira_whoami",       description="Resolve the current Jira user from the supplied PAT.",
     inputSchema={"type":"object","properties":{},"additionalProperties":False}),
```

- [ ] **Step 3: Inside `_call_tool`, add handlers**

```python
JIRA_TOOL_NAMES = {
    "get_issue", "search_issues", "list_review_tickets",
    "create_review_ticket", "transition_review_ticket", "link_doc_to_issue",
    "comment_on_issue", "jira_whoami",
}

if name in JIRA_TOOL_NAMES:
    from ai_architect_mcp.config import load_config
    cfg = load_config()
    tracker = build_issue_tracker(cfg)
    pat = _user_pat_from_request(server)
    try:
        identity = tracker.whoami(user_pat=pat)
    except MissingPATError as exc:
        _audit_call(name, arguments, started, "missing-pat")
        return [TextContent(type="text", text=_json({"error": str(exc)}))]

    try:
        if name == "jira_whoami":
            payload = {"account_id": identity.account_id, "display_name": identity.display_name}

        elif name == "get_issue":
            i = tracker.get_issue(arguments["issue_id"], user_pat=pat)
            payload = i.__dict__

        elif name == "search_issues":
            issues = tracker.search(arguments["jql"], user_pat=pat, top_k=int(arguments.get("top_k") or 25))
            payload = {"issues": [i.__dict__ for i in issues]}

        elif name == "list_review_tickets":
            issues = tracker.list_review_tickets(arguments["doc_id"], user_pat=pat)
            payload = {"issues": [i.__dict__ for i in issues]}

        elif name == "create_review_ticket":
            profile = resolve_repo_config(repo_id=arguments["repo_id"], cfg=cfg)
            i = tracker.create_review_ticket(
                repo_id=arguments["repo_id"],
                doc_id=arguments["doc_id"],
                summary=arguments["summary"],
                reviewers=arguments.get("reviewers"),
                user_pat=pat,
                project_key=profile.project_key,
                issue_type=profile.issue_type,
            )
            payload = i.__dict__

        elif name == "transition_review_ticket":
            profile = resolve_repo_config(repo_id=arguments.get("repo_id"), cfg=cfg)
            mapping = {"review": profile.transitions.to_review, "approved": profile.transitions.to_approved, "rejected": profile.transitions.to_rejected}
            tracker.transition(arguments["issue_id"], mapping[arguments["to"]], user_pat=pat)
            payload = {"ok": True}

        elif name == "link_doc_to_issue":
            tracker.link(arguments["issue_id"], arguments["doc_id"], arguments.get("link_type", "Relates"), user_pat=pat)
            payload = {"ok": True}

        elif name == "comment_on_issue":
            tracker.comment(arguments["issue_id"], arguments["body"], user_pat=pat)
            payload = {"ok": True}
        else:
            raise AssertionError(f"unhandled jira tool: {name}")

        # Audit row carries the user identity but never the PAT.
        audit.emit(
            user="local",
            jira_account_id=identity.account_id,
            tool_or_resource=name,
            args=arguments,            # PAT is never in arguments
            result_summary="ok",
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        return [TextContent(type="text", text=_json(payload))]

    except IssueTrackerError as exc:
        _audit_call(name, arguments, started, f"error: {exc}")
        return [TextContent(type="text", text=_json({"error": str(exc)}))]
```

- [ ] **Step 4: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/tools.py
git commit -m "feat(mcp): register 8 Jira tools with X-Jira-Token pass-through and identity-keyed audit"
```

---

## Task 8: PAT pass-through tests

**Files:**
- Create: `mcp_server/tests/test_jira_pat_passthrough.py`

- [ ] **Step 1: Write tests**

```python
# mcp_server/tests/test_jira_pat_passthrough.py
"""End-to-end: ensure the X-Jira-Token header is forwarded and never logged."""

import asyncio
import json
import socket
import threading
from pathlib import Path
from time import sleep

import pytest
from pytest_httpx import HTTPXMock

from ai_architect_mcp.config import (
    Config, IssueTrackerConfig, IssueTrackerProfile, JiraTransitions, MCPConfig,
)
from ai_architect_mcp.server import build_server


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def running_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AIA_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("AIA_LOCAL_REPOS", "")
    cfg = Config(
        mcp=MCPConfig(bind="127.0.0.1:0", auth="disabled"),
        issue_tracker=IssueTrackerConfig(
            base_url="https://jira.example.com",
            default=IssueTrackerProfile(
                project_key="ARCH", issue_type="Architecture Review",
                transitions=JiraTransitions(to_review="Submit", to_approved="Approve", to_rejected="Reject"),
            ),
        ),
    )
    port = _free_port()
    cfg.mcp.bind = f"127.0.0.1:{port}"
    server = build_server(cfg)

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()

    from mcp.server.streamable_http import StreamableHTTPServerTransport

    async def _serve():
        await server.run_streamable_http(StreamableHTTPServerTransport(
            app_name="ai-architect-mcp", host="127.0.0.1", port=port,
        ))

    fut = asyncio.run_coroutine_threadsafe(_serve(), loop)

    deadline = 5.0; step = 0.05; elapsed = 0.0
    while elapsed < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                break
        except OSError:
            sleep(step); elapsed += step
    else:
        pytest.fail("server did not start in time")

    yield port, tmp_path

    fut.cancel()
    loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=2)


@pytest.mark.asyncio
async def test_pat_is_forwarded_and_not_logged(running_server, httpx_mock: HTTPXMock, monkeypatch):
    port, tmp_path = running_server
    httpx_mock.add_response(
        url="https://jira.example.com/rest/api/3/myself",
        match_headers={"Authorization": "Bearer s3cret-pat"},
        json={"accountId": "abc", "displayName": "Esa S."},
    )
    httpx_mock.add_response(
        url="https://jira.example.com/rest/api/3/issue/PAY-1",
        match_headers={"Authorization": "Bearer s3cret-pat"},
        json={"key": "PAY-1", "fields": {"summary": "x", "status": {"name": "Open"}, "issuetype": {"name": "Task"}, "project": {"key": "PAY"}}},
    )

    from mcp.client.streamable_http import streamablehttp_client
    from mcp import ClientSession

    headers = {"X-Jira-Token": "s3cret-pat"}
    async with streamablehttp_client(f"http://127.0.0.1:{port}", headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_issue", {"issue_id": "PAY-1"})
            assert "PAY-1" in res.content[0].text

    audit_lines = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    parsed = [json.loads(line) for line in audit_lines]
    # The PAT must not appear anywhere in the audit log.
    blob = json.dumps(parsed)
    assert "s3cret-pat" not in blob
    # The Jira account id must appear on at least one audit row.
    assert any(r.get("jira_account_id") == "abc" for r in parsed)
```

- [ ] **Step 2: Run + commit**

Run: `pytest mcp_server/tests/test_jira_pat_passthrough.py -v`
Expected: 1 passed.

> If the SDK's `streamablehttp_client` does not accept `headers=...`,
> consult the SDK's example for the correct keyword (some versions
> use a `transport` factory). The test logic stays identical.

```bash
git add mcp_server/tests/test_jira_pat_passthrough.py
git commit -m "test(jira): assert X-Jira-Token round-trip and PAT-not-logged invariant"
```

---

## Task 9: Documentation snippet for users

**Files:**
- Modify: `mcp_server/README.md`

- [ ] **Step 1: Add a "Configure Jira" section**

Append:

```markdown
## Configure Jira

Each architect uses their own Jira PAT — the MCP forwards it on every
call and never stores it.

1. Create a personal access token in Jira (Settings → Security →
   Personal Access Tokens for DC, or your Atlassian account profile for
   Cloud).
2. Tell your harness to send it as a header on every MCP call:

```jsonc
// ~/.config/claude-code/mcp.json
{
  "mcpServers": {
    "ai-architect": {
      "url": "http://127.0.0.1:8765",
      "headers": { "X-Jira-Token": "<your-pat>" }
    }
  }
}
```

3. Configure the project key, issue type, and transitions in
   `~/.config/ai-architect/config.yaml` under `issue_tracker.default`
   (and per-repo `overrides`).
```

- [ ] **Step 2: Commit**

```bash
git add mcp_server/README.md
git commit -m "docs(mcp): describe Jira PAT pass-through and config layout"
```

---

## Task 10: Final verify + tag

- [ ] **Step 1: Run the full test suite**

Run: `pytest mcp_server/ -v`
Expected: ~58 passed (~12 added).

- [ ] **Step 2: Lint**

Run: `ruff check mcp_server/ && ruff format --check mcp_server/`

- [ ] **Step 3: Tag**

```bash
git tag plan-e-complete
```

---

## Verification

- `pytest mcp_server/` → all green.
- `claude /update-status hld.md review` (Plan G consumer) calls
  `transition_review_ticket` with the user's PAT; the audit log carries
  the architect's `jira_account_id` and zero PAT material.
- `MissingPATError` is returned cleanly when a harness forgets the
  header instead of leaking a stack trace.
- BB DC + GitHub repos still index after this plan (no regressions).

This unblocks Plan F (NFR catalog) and Plan G (skills), both of which
rely on `create_review_ticket` and `transition_review_ticket`.
