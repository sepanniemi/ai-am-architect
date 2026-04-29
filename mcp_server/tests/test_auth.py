"""Tests for ai_architect_mcp.auth.authenticate."""

from pathlib import Path

import pytest

from ai_architect_mcp.auth import AuthError, authenticate
from ai_architect_mcp.config import MCPConfig


def test_disabled_accepts_loopback():
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="disabled")
    user = authenticate(cfg, headers={}, client_addr="127.0.0.1")
    assert user.subject == "local"
    assert user.mode == "disabled"


def test_disabled_rejects_non_loopback():
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="disabled")
    with pytest.raises(AuthError) as ei:
        authenticate(cfg, headers={}, client_addr="10.0.0.5")
    assert "loopback" in str(ei.value).lower()


def test_local_bearer_accepts_correct_token(tmp_path: Path):
    tok = tmp_path / "tok"
    tok.write_text("s3cret\n")
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="local-bearer", token_file=tok)
    user = authenticate(
        cfg, headers={"authorization": "Bearer s3cret"}, client_addr="127.0.0.1"
    )
    assert user.subject == "local"
    assert user.mode == "local-bearer"


def test_local_bearer_rejects_wrong_token(tmp_path: Path):
    tok = tmp_path / "tok"
    tok.write_text("s3cret")
    cfg = MCPConfig(bind="127.0.0.1:8765", auth="local-bearer", token_file=tok)
    with pytest.raises(AuthError):
        authenticate(
            cfg, headers={"authorization": "Bearer wrong"}, client_addr="127.0.0.1"
        )


def test_oidc_mode_not_implemented_in_v0():
    from ai_architect_mcp.config import OIDCConfig

    cfg = MCPConfig(
        bind="0.0.0.0:8080",
        auth="oidc",
        oidc=OIDCConfig(issuer="https://idp.example", audience="x"),
    )
    with pytest.raises(NotImplementedError):
        authenticate(cfg, headers={"authorization": "Bearer x"}, client_addr="10.0.0.1")
