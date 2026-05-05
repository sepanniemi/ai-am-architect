"""REST-level tests for BitbucketDCAdapter using pytest-httpx."""

from pytest_httpx import HTTPXMock

from ai_architect_mcp.scm.bitbucket_dc import BitbucketDCAdapter

BASE = "https://bb.example"


def test_latest_commit_returns_first_value(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/1.0/projects/ARCH/repos/payments/commits?until=main&limit=1",
        json={"values": [{"id": "deadbeef" * 5}]},
    )
    a = BitbucketDCAdapter(base_url=BASE, token="t")
    assert a.latest_commit("ARCH/payments") == "deadbeef" * 5


def test_list_changed_paths_paginates(httpx_mock: HTTPXMock):
    page1 = {
        "values": [{"path": {"toString": "a.md"}, "type": "ADD"}],
        "isLastPage": False,
        "nextPageStart": 200,
    }
    page2 = {
        "values": [{"path": {"toString": "b.md"}, "type": "MODIFY"}],
        "isLastPage": True,
    }
    httpx_mock.add_response(json=page1)
    httpx_mock.add_response(json=page2)
    a = BitbucketDCAdapter(base_url=BASE, token="t")
    out = a.list_changed_paths("ARCH/payments", "x", "y")
    assert [c.path for c in out] == ["a.md", "b.md"]
    assert [c.change_type for c in out] == ["added", "modified"]


def test_fetch_paths_returns_raw_bytes(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/1.0/projects/ARCH/repos/payments/raw/hld.md?at=main",
        content=b"# hi",
    )
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/1.0/projects/ARCH/repos/payments/raw/missing.md?at=main",
        status_code=404,
    )
    a = BitbucketDCAdapter(base_url=BASE, token="t")
    out = a.fetch_paths("ARCH/payments", "main", ["hld.md", "missing.md"])
    assert out == {"hld.md": b"# hi"}
