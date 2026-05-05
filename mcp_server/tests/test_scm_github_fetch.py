"""REST-level tests for GitHubAdapter using pytest-httpx."""

import base64

from pytest_httpx import HTTPXMock

from ai_architect_mcp.scm.github import GitHubAdapter

BASE = "https://api.github.com"


def test_latest_commit(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json=[{"sha": "feedface" * 5}])
    a = GitHubAdapter(base_url=BASE, token="t")
    assert a.latest_commit("corp-arch/nfr-catalog") == "feedface" * 5


def test_list_changed_paths_compare(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        json={
            "files": [
                {"filename": "x.md", "status": "added"},
                {"filename": "y.md", "status": "modified"},
                {"filename": "z.bin", "status": "removed"},
            ]
        }
    )
    a = GitHubAdapter(base_url=BASE, token="t")
    out = a.list_changed_paths("corp-arch/nfr-catalog", "a", "b")
    assert [c.path for c in out] == ["x.md", "y.md", "z.bin"]
    assert [c.change_type for c in out] == ["added", "modified", "removed"]


def test_fetch_paths_returns_decoded_content(httpx_mock: HTTPXMock):
    payload = {
        "content": base64.b64encode(b"# hi").decode("ascii"),
        "encoding": "base64",
    }
    httpx_mock.add_response(
        url=f"{BASE}/repos/corp-arch/nfr-catalog/contents/hld.md?ref=main",
        json=payload,
    )
    httpx_mock.add_response(
        url=f"{BASE}/repos/corp-arch/nfr-catalog/contents/missing.md?ref=main",
        status_code=404,
    )
    a = GitHubAdapter(base_url=BASE, token="t")
    out = a.fetch_paths("corp-arch/nfr-catalog", "main", ["hld.md", "missing.md"])
    assert out == {"hld.md": b"# hi"}
