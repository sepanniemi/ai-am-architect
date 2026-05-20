# mcp_server/tests/test_webhook.py
"""End-to-end webhook reindex against a fake SCM adapter."""

import hashlib
import hmac
import json

from ai_architect_mcp.config import (
    Config,
    ContentRepo,
    MCPConfig,
    SCMCredentials,
    SCMHostCreds,
)
from ai_architect_mcp.webhook import build_webhook_app
from starlette.testclient import TestClient

SECRET = "wh-secret"


def _sig(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_webhook_dispatches_to_bitbucket_adapter(monkeypatch):
    body = json.dumps(
        {
            "eventKey": "repo:refs_changed",
            "repository": {"project": {"key": "ARCH"}, "slug": "p"},
            "changes": [{"ref": {"id": "refs/heads/main"}, "fromHash": "0", "toHash": "deadbeef"}],
        }
    ).encode("utf-8")

    monkeypatch.setenv("AIA_SAMPLE_BB_TOKEN", "ignored")
    monkeypatch.setenv("AIA_BB_WEBHOOK_SECRET", SECRET)

    cfg = Config(mcp=MCPConfig(bind="127.0.0.1:8765", auth="disabled"))
    bb_creds = SCMHostCreds(base_url="https://bb.example", token_env="AIA_SAMPLE_BB_TOKEN")
    cfg.scm_credentials = SCMCredentials(**{"bitbucket-dc": bb_creds})
    cfg.content_repos = [
        ContentRepo(
            id="x",
            scm="bitbucket-dc",
            repo="ARCH/p",
            kind="solution",
            webhook_secret_ref="env:AIA_BB_WEBHOOK_SECRET",
        )
    ]

    refreshed: list[str] = []

    def fake_refresh(*, repo_id, scm_repo, adapter, store, embedder):
        refreshed.append(repo_id)
        from ai_architect_mcp.index.refresh import RefreshStats

        return RefreshStats(docs_seen=0, docs_indexed=0, chunks_indexed=0)

    import ai_architect_mcp.tools as tools_mod
    import ai_architect_mcp.webhook as wh

    monkeypatch.setattr(wh, "refresh_repo_via_scm", fake_refresh)
    monkeypatch.setattr(tools_mod, "_server_store", lambda: None)
    monkeypatch.setattr(tools_mod, "_server_embedder", lambda: None)

    app = build_webhook_app(cfg)
    client = TestClient(app)
    r = client.post(
        "/webhook/bitbucket-dc",
        content=body,
        headers={"X-Event-Key": "repo:refs_changed", "X-Hub-Signature": _sig(body)},
    )
    assert r.status_code == 202
    assert refreshed == ["x"]


def test_webhook_rejects_bad_signature():
    cfg = Config(mcp=MCPConfig(bind="127.0.0.1:8765", auth="disabled"))
    cfg.content_repos = []
    app = build_webhook_app(cfg)
    client = TestClient(app)
    r = client.post(
        "/webhook/bitbucket-dc",
        content=b"{}",
        headers={"X-Event-Key": "repo:refs_changed", "X-Hub-Signature": "sha256=ff"},
    )
    assert r.status_code in (401, 404)
