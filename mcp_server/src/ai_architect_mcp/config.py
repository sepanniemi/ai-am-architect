"""Config loader for ai-architect-mcp.

Reads $AIA_CONFIG_DIR/config.yaml (default: ~/.config/ai-architect).
Validates with Pydantic; surfaces a single ConfigError type to callers.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator


class ConfigError(Exception):
    """Raised when config is missing or invalid."""


class OIDCConfig(BaseModel):
    issuer: str
    audience: str


class MCPConfig(BaseModel):
    bind: str = "127.0.0.1:8765"
    auth: Literal["disabled", "local-bearer", "oidc"] = "disabled"
    token_file: Path | None = None
    oidc: OIDCConfig | None = None

    @model_validator(mode="after")
    def _check_auth(self) -> MCPConfig:
        if self.auth == "oidc" and self.oidc is None:
            raise ValueError("auth: oidc requires mcp.oidc.issuer")
        if self.auth == "local-bearer" and self.token_file is None:
            raise ValueError("auth: local-bearer requires mcp.token_file")
        return self


class IndexConfig(BaseModel):
    embedder: str = "sentence-transformers/all-MiniLM-L6-v2"
    fusion_method: str = Field(default="rrf", alias="method")
    fusion_k: int = Field(default=60, alias="k")
    db_path: Path = Path.home() / ".local" / "share" / "ai-architect" / "index.sqlite"

    model_config = {"populate_by_name": True}


class SCMHostCreds(BaseModel):
    base_url: str
    token_env: str | None = None
    token_ref: str | None = None


class SCMCredentials(BaseModel):
    bitbucket_dc: SCMHostCreds | None = Field(default=None, alias="bitbucket-dc")
    github: SCMHostCreds | None = None

    model_config = {"populate_by_name": True}


class ContentRepo(BaseModel):
    id: str
    scm: Literal["bitbucket-dc", "github"]
    repo: str
    kind: Literal["solution", "nfr"]
    webhook_secret_ref: str | None = None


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


class Config(BaseModel):
    mcp: MCPConfig = MCPConfig()
    index: IndexConfig = IndexConfig()
    content_repos: list[ContentRepo] = []
    scm_credentials: SCMCredentials = SCMCredentials()
    issue_tracker: IssueTrackerConfig | None = None
    raw: dict = Field(default_factory=dict)


def _config_dir() -> Path:
    env = os.environ.get("AIA_CONFIG_DIR")
    if env:
        return Path(env)
    return Path.home() / ".config" / "ai-architect"


def load_config() -> Config:
    cfg_dir = _config_dir()
    cfg_path = cfg_dir / "config.yaml"
    if not cfg_path.exists():
        raise ConfigError(f"missing config.yaml at {cfg_path}")
    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        cfg = Config(**raw, raw=raw)
    except ValidationError as exc:
        raise ConfigError(str(exc)) from exc
    return cfg
