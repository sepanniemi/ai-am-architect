"""Tests for GitHubAdapter.verify_webhook."""

import hashlib
import hmac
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
