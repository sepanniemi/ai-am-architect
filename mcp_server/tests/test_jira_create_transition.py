"""Tests for JiraTracker write operations."""

from pytest_httpx import HTTPXMock

from ai_architect_mcp.issues.jira import JiraTracker

BASE = "https://jira.example.com"


def test_create_review_ticket_posts_then_gets(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        method="POST",
        url=f"{BASE}/rest/api/3/issue",
        json={"key": "PAY-99"},
        match_headers={"Authorization": "Bearer pat-x"},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE}/rest/api/3/issue/PAY-99",
        match_headers={"Authorization": "Bearer pat-x"},
        json={
            "key": "PAY-99",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Architecture Review"},
                "project": {"key": "PAY"},
            },
        },
    )
    t = JiraTracker(base_url=BASE)
    issue = t.create_review_ticket(
        repo_id="solution-payments-v2",
        doc_id="SOL-payments-v2-HLD",
        summary="S",
        reviewers=None,
        user_pat="pat-x",
        project_key="PAY",
        issue_type="Architecture Review",
    )
    assert issue.id == "PAY-99"


def test_transition_resolves_id_then_posts(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=f"{BASE}/rest/api/3/issue/PAY-1/transitions",
        json={
            "transitions": [
                {"id": "21", "name": "In Review"},
                {"id": "31", "name": "Approve"},
            ]
        },
    )
    httpx_mock.add_response(
        method="POST",
        url=f"{BASE}/rest/api/3/issue/PAY-1/transitions",
        match_json={"transition": {"id": "31"}},
        json={},
    )
    t = JiraTracker(base_url=BASE)
    t.transition("PAY-1", "Approve", user_pat="p")
