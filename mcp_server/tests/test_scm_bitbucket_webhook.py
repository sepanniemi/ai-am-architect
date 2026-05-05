"""Tests for BitbucketDCAdapter.verify_webhook."""

import hashlib
import hmac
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
