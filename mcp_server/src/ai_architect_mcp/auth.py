"""Auth-mode dispatch for the MCP server.

Phase 1 v0 implements `disabled` and `local-bearer`. `oidc` is wired
later in Plan I (shared-hosted hardening). Returns an AuthUser carrying
identity used by audit and Jira-PAT pass-through.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from ipaddress import ip_address

from ai_architect_mcp.config import MCPConfig


class AuthError(Exception):
    """Raised when a request fails authentication."""


@dataclass(frozen=True)
class AuthUser:
    subject: str  # "local" in laptop modes; OIDC "sub" in shared mode
    mode: str  # "disabled" | "local-bearer" | "oidc"


def _is_loopback(addr: str) -> bool:
    try:
        return ip_address(addr).is_loopback
    except ValueError:
        return False


def _bearer_token(headers: Mapping[str, str]) -> str | None:
    auth = headers.get("authorization") or headers.get("Authorization")
    if not auth:
        return None
    parts = auth.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip()


def authenticate(
    cfg: MCPConfig, *, headers: Mapping[str, str], client_addr: str
) -> AuthUser:
    if cfg.auth == "disabled":
        if not _is_loopback(client_addr):
            raise AuthError("auth: disabled allows only loopback connections")
        return AuthUser(subject="local", mode="disabled")

    if cfg.auth == "local-bearer":
        assert cfg.token_file is not None  # validated in MCPConfig
        expected = cfg.token_file.read_text(encoding="utf-8").strip()
        provided = _bearer_token(headers)
        if not provided or provided != expected:
            raise AuthError("local-bearer: invalid token")
        return AuthUser(subject="local", mode="local-bearer")

    if cfg.auth == "oidc":
        raise NotImplementedError("oidc auth ships in Plan I")

    raise AuthError(f"unknown auth mode: {cfg.auth!r}")
