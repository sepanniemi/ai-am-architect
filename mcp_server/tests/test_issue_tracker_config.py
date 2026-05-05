"""Tests for issue_tracker config + resolve_repo_config."""

from pathlib import Path

import pytest

from ai_architect_mcp.config import ConfigError, load_config
from ai_architect_mcp.issues.registry import resolve_repo_config


def _write(p: Path, body: str) -> None:
    p.write_text(body, encoding="utf-8")


def test_load_default_only(tmp_config_dir: Path):
    _write(
        tmp_config_dir / "config.yaml",
        """\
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
""",
    )
    cfg = load_config()
    profile = resolve_repo_config(repo_id=None, cfg=cfg)
    assert profile.project_key == "ARCH"
    assert profile.transitions.to_approved == "Approve"


def test_override_takes_precedence(tmp_config_dir: Path):
    _write(
        tmp_config_dir / "config.yaml",
        """\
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
""",
    )
    cfg = load_config()
    profile = resolve_repo_config(repo_id="solution-payments-v2", cfg=cfg)
    assert profile.project_key == "PAY"
    assert profile.issue_type == "Bug"


def test_missing_issue_tracker_raises(tmp_config_dir: Path):
    _write(
        tmp_config_dir / "config.yaml",
        """\
mcp: { bind: 127.0.0.1:8765, auth: disabled }
content_repos: []
""",
    )
    cfg = load_config()
    with pytest.raises(ConfigError):
        resolve_repo_config(repo_id=None, cfg=cfg)
