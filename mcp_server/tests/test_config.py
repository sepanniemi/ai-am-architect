"""Tests for ai_architect_mcp.config.load_config."""

from pathlib import Path

import pytest

from ai_architect_mcp.config import Config, ConfigError, load_config


def _write(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")


def test_loads_minimal_laptop_config(tmp_config_dir: Path):
    _write(
        tmp_config_dir / "config.yaml",
        """\
mcp:
  bind: 127.0.0.1:8765
  auth: disabled

content_repos: []
""",
    )
    cfg = load_config()
    assert isinstance(cfg, Config)
    assert cfg.mcp.bind == "127.0.0.1:8765"
    assert cfg.mcp.auth == "disabled"
    assert cfg.content_repos == []


def test_rejects_oidc_without_issuer(tmp_config_dir: Path):
    _write(
        tmp_config_dir / "config.yaml",
        """\
mcp:
  bind: 0.0.0.0:8080
  auth: oidc

content_repos: []
""",
    )
    with pytest.raises(ConfigError) as ei:
        load_config()
    assert "oidc.issuer" in str(ei.value)


def test_default_index_db_path_in_laptop_mode(tmp_config_dir: Path):
    _write(
        tmp_config_dir / "config.yaml",
        """\
mcp:
  bind: 127.0.0.1:8765
  auth: disabled

content_repos: []
""",
    )
    cfg = load_config()
    assert str(cfg.index.db_path).endswith("ai-architect/index.sqlite")


def test_missing_file_raises(tmp_config_dir: Path):
    with pytest.raises(ConfigError) as ei:
        load_config()
    assert "config.yaml" in str(ei.value)
