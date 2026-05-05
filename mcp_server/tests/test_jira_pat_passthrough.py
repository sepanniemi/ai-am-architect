"""End-to-end: ensure X-Jira-Token is forwarded to Jira and never written to the audit log.

Uses a stub IssueTracker instead of real httpx calls — pytest-httpx intercepts all httpx
traffic including the MCP client<->server channel, which would break the test.
"""

from __future__ import annotations

import json
import socket
import threading
from pathlib import Path
from time import sleep
from typing import Any

import ai_architect_mcp.tools as _tools_mod
import pytest
import uvicorn
from ai_architect_mcp.config import Config, MCPConfig
from ai_architect_mcp.issues.base import Issue, JiraIdentity, MissingPATError
from ai_architect_mcp.server import create_app


class _RecordingTracker:
    """Stub tracker that records which PAT was passed and returns canned responses."""

    name = "jira"

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def _record(self, method: str, pat: str, **kwargs: Any) -> None:
        if not pat or not pat.strip():
            raise MissingPATError("missing PAT")
        self.calls.append({"method": method, "pat": pat, **kwargs})

    def whoami(self, *, user_pat: str) -> JiraIdentity:
        self._record("whoami", user_pat)
        return JiraIdentity(account_id="abc-123", display_name="Esa S.")

    def get_issue(self, issue_id: str, *, user_pat: str) -> Issue:
        self._record("get_issue", user_pat, issue_id=issue_id)
        return Issue(
            id=issue_id,
            summary="Review HLD",
            status="Open",
            issue_type="Architecture Review",
            project="PAY",
            url=f"https://jira.example.com/browse/{issue_id}",
            fields={},
        )

    def search(self, jql: str, *, user_pat: str, top_k: int = 25) -> list[Issue]:
        self._record("search", user_pat, jql=jql)
        return []

    def list_review_tickets(self, doc_id: str, *, user_pat: str) -> list[Issue]:
        return self.search(f'"AI-Architect Doc" = "{doc_id}"', user_pat=user_pat)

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
        self._record("create_review_ticket", user_pat)
        return Issue(
            id="PAY-99",
            summary=summary,
            status="Open",
            issue_type=issue_type,
            project=project_key,
            url="https://jira.example.com/browse/PAY-99",
            fields={},
        )

    def transition(self, issue_id: str, transition_name: str, *, user_pat: str) -> None:
        self._record("transition", user_pat, issue_id=issue_id, to=transition_name)

    def link(self, issue_id: str, target_doc_id: str, link_type: str, *, user_pat: str) -> None:
        self._record("link", user_pat, issue_id=issue_id)

    def comment(self, issue_id: str, body: str, *, user_pat: str) -> None:
        self._record("comment", user_pat, issue_id=issue_id)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def running_jira_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Provide a minimal config so load_config() succeeds inside the Jira handler.
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / "config.yaml").write_text(
        "mcp: {bind: '127.0.0.1:8765', auth: disabled}\n"
        "issue_tracker:\n"
        "  base_url: https://jira.example.com\n"
        "  default:\n"
        "    project_key: ARCH\n"
        "    issue_type: 'Architecture Review'\n"
        "    transitions: {to_review: Submit, to_approved: Approve, to_rejected: Reject}\n"
        "content_repos: []\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AIA_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("AIA_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("AIA_LOCAL_REPOS", "")

    port = _free_port()
    cfg = Config(mcp=MCPConfig(bind=f"127.0.0.1:{port}", auth="disabled"))
    app = create_app(cfg)

    tracker = _RecordingTracker()
    _tools_mod._TRACKER = tracker

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    uvicorn_server = uvicorn.Server(config)
    thread = threading.Thread(target=uvicorn_server.run, daemon=True)
    thread.start()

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
        pytest.fail("jira server did not start in time")

    yield port, tmp_path, tracker

    _tools_mod._TRACKER = None
    uvicorn_server.should_exit = True
    thread.join(timeout=3)


@pytest.mark.asyncio
async def test_pat_is_forwarded_and_not_logged(
    running_jira_server: tuple[int, Path, _RecordingTracker],
):
    port, tmp_path, tracker = running_jira_server

    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async with streamablehttp_client(
        f"http://127.0.0.1:{port}/",
        headers={"X-Jira-Token": "s3cret-pat"},
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_issue", {"issue_id": "PAY-1"})
            assert "PAY-1" in res.content[0].text

    # The PAT must have reached the tracker.
    assert any(c["pat"] == "s3cret-pat" for c in tracker.calls), (
        "PAT was not forwarded to the tracker"
    )

    # Verify audit log: PAT must never appear, jira_account_id must appear.
    audit_path = tmp_path / "audit.jsonl"
    assert audit_path.exists(), "audit log was not written"
    lines = audit_path.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(ln) for ln in lines if ln.strip()]
    blob = json.dumps(rows)
    assert "s3cret-pat" not in blob, "PAT leaked into audit log"
    assert any(r.get("jira_account_id") == "abc-123" for r in rows), (
        "jira_account_id not found in audit"
    )
