"""Build an SCMAdapter from config for a given content repo entry."""

from __future__ import annotations

from ai_architect_mcp._secrets import resolve as _resolve_ref
from ai_architect_mcp.config import Config, ContentRepo
from ai_architect_mcp.scm.base import SCMAdapter
from ai_architect_mcp.scm.bitbucket_dc import BitbucketDCAdapter
from ai_architect_mcp.scm.github import GitHubAdapter


def _resolve_token(creds) -> str:
    # Try token_env first (legacy laptop mode), then token_ref (Plan I env:/vault://)
    val = None
    if getattr(creds, "token_env", None):
        val = _resolve_ref(f"env:{creds.token_env}")
    if not val and getattr(creds, "token_ref", None):
        val = _resolve_ref(creds.token_ref)
    if not val:
        raise RuntimeError("no SCM token resolved (env/vault)")
    return val


def _resolve_webhook_secret(repo: ContentRepo) -> str | None:
    if not repo.webhook_secret_ref:
        return None
    return _resolve_ref(repo.webhook_secret_ref)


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
