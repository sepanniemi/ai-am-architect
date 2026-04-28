"""Shared pytest fixtures."""

from pathlib import Path

import pytest


@pytest.fixture()
def tmp_config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate ~/.config/ai-architect/ for the duration of a test."""
    cfg = tmp_path / "config" / "ai-architect"
    cfg.mkdir(parents=True)
    monkeypatch.setenv("AIA_CONFIG_DIR", str(cfg))
    return cfg


@pytest.fixture(autouse=True)
def _tools_repo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the templates loader at the in-repo tools directory."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.setenv("AIA_TOOLS_REPO", str(repo_root))
