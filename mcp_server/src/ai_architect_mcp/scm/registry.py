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
        raise RuntimeError(
            "vault token_ref is not supported in laptop mode (Plan I adds it)"
        )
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
            raise RuntimeError(
                "scm_credentials.bitbucket-dc is required for repo " + repo.id
            )
        return BitbucketDCAdapter(
            base_url=creds.base_url,
            token=_resolve_token(creds),
            webhook_secret=_resolve_webhook_secret(repo),
        )
    if repo.scm == "github":
        creds = cfg.scm_credentials.github
        if not creds:
            raise RuntimeError(
                "scm_credentials.github is required for repo " + repo.id
            )
        return GitHubAdapter(
            base_url=creds.base_url,
            token=_resolve_token(creds),
            webhook_secret=_resolve_webhook_secret(repo),
        )
    raise RuntimeError(f"unknown scm: {repo.scm}")
