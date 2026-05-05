"""Tests for JiraTracker read methods."""

import json
from pathlib import Path

import pytest
from pytest_httpx import HTTPXMock

from ai_architect_mcp.issues.base import MissingPATError
from ai_architect_mcp.issues.jira import JiraTracker

FIX = Path(__file__).resolve().parent / "fixtures" / "jira"
BASE = "https://jira.example.com"


def test_get_issue_returns_normalized_record(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/3/issue/PAY-42",
        match_headers={"Authorization": "Bearer pat-1234"},
        json=json.loads((FIX / "issue_PAY_42.json").read_text()),
    )
    t = JiraTracker(base_url=BASE)
    issue = t.get_issue("PAY-42", user_pat="pat-1234")
    assert issue.id == "PAY-42"
    assert issue.summary == "Review HLD for payments-v2"
    assert issue.status == "In Review"
    assert issue.project == "PAY"


def test_search_jql(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        json={
            "issues": [
                {
                    "key": "PAY-1",
                    "fields": {
                        "summary": "A",
                        "status": {"name": "Open"},
                        "issuetype": {"name": "Task"},
                        "project": {"key": "PAY"},
                    },
                },
                {
                    "key": "PAY-2",
                    "fields": {
                        "summary": "B",
                        "status": {"name": "Done"},
                        "issuetype": {"name": "Task"},
                        "project": {"key": "PAY"},
                    },
                },
            ]
        }
    )
    t = JiraTracker(base_url=BASE)
    out = t.search("project = PAY", user_pat="p", top_k=25)
    assert [i.id for i in out] == ["PAY-1", "PAY-2"]


def test_whoami_returns_account_id(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json={"accountId": "abc-123", "displayName": "Esa S."})
    t = JiraTracker(base_url=BASE)
    me = t.whoami(user_pat="p")
    assert me.account_id == "abc-123"
    assert me.display_name == "Esa S."


def test_missing_pat_raises():
    t = JiraTracker(base_url=BASE)
    with pytest.raises(MissingPATError):
        t.get_issue("PAY-42", user_pat="")
