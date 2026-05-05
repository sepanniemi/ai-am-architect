"""JiraTracker — works against Atlassian Cloud (v3) and Jira DC (v2 or v3).

The user PAT is *never* persisted on this object. It is required on
every call and used to construct a one-shot httpx request. PATs are not
logged anywhere — see ai_architect_mcp.audit, which only stores
oidc_user, jira_account_id, and an args_hash.
"""

from __future__ import annotations

import httpx

from ai_architect_mcp.issues.base import (
    Issue,
    IssueTrackerError,
    JiraIdentity,
    MissingPATError,
)


def _ensure_pat(pat: str) -> None:
    if not pat or not pat.strip():
        raise MissingPATError(
            "Jira tool requires X-Jira-Token; ask the user to configure their PAT"
        )


def _to_issue(payload: dict) -> Issue:
    fields = payload.get("fields") or {}
    return Issue(
        id=payload.get("key", ""),
        summary=fields.get("summary", ""),
        status=(fields.get("status") or {}).get("name", ""),
        issue_type=(fields.get("issuetype") or {}).get("name", ""),
        project=(fields.get("project") or {}).get("key", ""),
        url=payload.get("self", ""),
        fields=fields,
    )


class JiraTracker:
    name = "jira"

    def __init__(self, *, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _client(self, pat: str) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=self._timeout,
            headers={
                "Authorization": f"Bearer {pat}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )

    def whoami(self, *, user_pat: str) -> JiraIdentity:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.get("/rest/api/3/myself")
            r.raise_for_status()
            data = r.json()
            return JiraIdentity(
                account_id=data.get("accountId", ""),
                display_name=data.get("displayName", ""),
            )

    def get_issue(self, issue_id: str, *, user_pat: str) -> Issue:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.get(f"/rest/api/3/issue/{issue_id}")
            if r.status_code == 404:
                raise IssueTrackerError(f"issue not found: {issue_id}")
            r.raise_for_status()
            return _to_issue(r.json())

    def search(self, jql: str, *, user_pat: str, top_k: int = 25) -> list[Issue]:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.post("/rest/api/3/search", json={"jql": jql, "maxResults": top_k})
            r.raise_for_status()
            return [_to_issue(item) for item in r.json().get("issues", [])]

    def list_review_tickets(self, doc_id: str, *, user_pat: str) -> list[Issue]:
        return self.search(f'"AI-Architect Doc" = "{doc_id}"', user_pat=user_pat, top_k=50)

    def create_review_ticket(
        self,
        *,
        repo_id: str,
        doc_id: str,
        summary: str,
        reviewers: list[str] | None,
        user_pat: str,
        project_key: str,
        issue_type: str,
    ) -> Issue:
        _ensure_pat(user_pat)
        body: dict = {
            "fields": {
                "project": {"key": project_key},
                "issuetype": {"name": issue_type},
                "summary": summary,
                "labels": ["ai-architect", f"doc:{doc_id}"],
            }
        }
        if reviewers:
            body["fields"]["customfield_reviewers"] = [{"name": r} for r in reviewers]
        with self._client(user_pat) as c:
            r = c.post("/rest/api/3/issue", json=body)
            r.raise_for_status()
            created = r.json()
            return self.get_issue(created["key"], user_pat=user_pat)

    def transition(self, issue_id: str, transition_name: str, *, user_pat: str) -> None:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.get(f"/rest/api/3/issue/{issue_id}/transitions")
            r.raise_for_status()
            transitions = r.json().get("transitions", [])
            tid = next(
                (t["id"] for t in transitions if t.get("name") == transition_name), None
            )
            if not tid:
                raise IssueTrackerError(
                    f"no transition named {transition_name!r} for {issue_id}"
                )
            r = c.post(
                f"/rest/api/3/issue/{issue_id}/transitions",
                json={"transition": {"id": tid}},
            )
            r.raise_for_status()

    def link(self, issue_id: str, target_doc_id: str, link_type: str, *, user_pat: str) -> None:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.post(
                f"/rest/api/3/issue/{issue_id}/comment",
                json={"body": f"Linked to architecture doc {target_doc_id} ({link_type})"},
            )
            r.raise_for_status()

    def comment(self, issue_id: str, body: str, *, user_pat: str) -> None:
        _ensure_pat(user_pat)
        with self._client(user_pat) as c:
            r = c.post(f"/rest/api/3/issue/{issue_id}/comment", json={"body": body})
            r.raise_for_status()
