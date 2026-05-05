"""Sanity check the Protocol surface compiles and dataclasses are immutable."""

import dataclasses

import pytest
from ai_architect_mcp.scm.base import ChangedPath, WebhookEvent


def test_changed_path_is_frozen():
    cp = ChangedPath(path="x.md", change_type="modified")
    with pytest.raises(dataclasses.FrozenInstanceError):
        cp.path = "y.md"  # type: ignore[misc]


def test_webhook_event_carries_required_fields():
    e = WebhookEvent(repo="A/r", before="a" * 40, after="b" * 40, branch="refs/heads/main")
    assert e.repo == "A/r"
    assert e.before != e.after
