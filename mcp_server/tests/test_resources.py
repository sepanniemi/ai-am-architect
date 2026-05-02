"""Tests for ai_architect_mcp.resources."""

from pathlib import Path

import pytest

from ai_architect_mcp.resources import (
    ResourceNotFound,
    list_resources,
    parse_uri,
    read_resource,
)


@pytest.fixture()
def fake_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    repo = tmp_path / "checkout"
    (repo / "docs").mkdir(parents=True)
    (repo / "docs" / "hld.md").write_text("# HLD\nbody\n", encoding="utf-8")
    monkeypatch.setenv("AIA_LOCAL_REPOS", f"sample={repo}")
    return repo


def test_parse_uri_splits_repo_and_path():
    assert parse_uri("arch://sample/docs/hld.md") == ("sample", "docs/hld.md")


def test_parse_uri_rejects_bad_scheme():
    with pytest.raises(ValueError):
        parse_uri("file://x/y")


def test_list_resources_returns_markdown_only(fake_repo: Path):
    (fake_repo / "docs" / "binary.bin").write_bytes(b"\x00")
    items = list_resources(repo_id="sample")
    paths = {i.path for i in items}
    assert "docs/hld.md" in paths
    assert "docs/binary.bin" not in paths


def test_read_resource_returns_markdown(fake_repo: Path):
    res = read_resource("arch://sample/docs/hld.md")
    assert res.markdown.startswith("# HLD")


def test_read_unknown_resource_raises(fake_repo: Path):
    with pytest.raises(ResourceNotFound):
        read_resource("arch://sample/missing.md")
