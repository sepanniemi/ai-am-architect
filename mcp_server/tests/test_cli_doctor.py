"""Tests for ai_architect_mcp._doctor.run_checks."""

from pathlib import Path

import pytest

from ai_architect_mcp._doctor import CheckResult, run_checks


def test_passes_with_minimum_valid_config(tmp_config_dir: Path):
    (tmp_config_dir / "config.yaml").write_text(
        "mcp:\n  bind: 127.0.0.1:8765\n  auth: disabled\ncontent_repos: []\n",
        encoding="utf-8",
    )
    results = run_checks()
    assert all(isinstance(r, CheckResult) for r in results)
    assert all(r.ok for r in results if r.name in {"config", "templates_resolvable"})


def test_reports_missing_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AIA_CONFIG_DIR", str(tmp_path))
    results = run_checks()
    fail = next(r for r in results if r.name == "config")
    assert not fail.ok
    assert "config.yaml" in fail.message
