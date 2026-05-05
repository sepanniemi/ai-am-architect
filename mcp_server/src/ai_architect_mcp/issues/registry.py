"""Build the active IssueTracker + resolve per-repo config."""

from __future__ import annotations

from ai_architect_mcp.config import Config, ConfigError, IssueTrackerProfile
from ai_architect_mcp.issues.base import IssueTracker


def build_issue_tracker(cfg: Config) -> IssueTracker:
    if cfg.issue_tracker is None:
        raise ConfigError("issue_tracker config is required for any Jira tool")
    it = cfg.issue_tracker
    if it.type == "jira":
        from ai_architect_mcp.issues.jira import JiraTracker

        return JiraTracker(base_url=it.base_url)
    raise ConfigError(f"unsupported issue tracker type: {it.type}")


def resolve_repo_config(*, repo_id: str | None, cfg: Config) -> IssueTrackerProfile:
    if cfg.issue_tracker is None:
        raise ConfigError("issue_tracker config is required for any Jira tool")
    if repo_id and repo_id in cfg.issue_tracker.overrides:
        return cfg.issue_tracker.overrides[repo_id]
    return cfg.issue_tracker.default
