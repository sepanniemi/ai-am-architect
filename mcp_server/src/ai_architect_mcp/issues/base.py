"""IssueTracker Protocol + shared types."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


class IssueTrackerError(Exception):
    """Base error for issue tracker adapters."""


class MissingPATError(IssueTrackerError):
    """Raised when a tool that needs a user PAT is called without one."""


@dataclass(frozen=True)
class Issue:
    id: str  # Jira key, e.g. "PAY-42"
    summary: str
    status: str
    issue_type: str
    project: str
    url: str
    fields: Mapping[str, object]


@dataclass(frozen=True)
class JiraIdentity:
    account_id: str
    display_name: str


class IssueTracker(Protocol):
    name: str  # "jira"

    def whoami(self, *, user_pat: str) -> JiraIdentity: ...

    def get_issue(self, issue_id: str, *, user_pat: str) -> Issue: ...

    def search(self, jql: str, *, user_pat: str, top_k: int = 25) -> list[Issue]: ...

    def list_review_tickets(self, doc_id: str, *, user_pat: str) -> list[Issue]: ...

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
    ) -> Issue: ...

    def transition(self, issue_id: str, transition_name: str, *, user_pat: str) -> None: ...

    def link(self, issue_id: str, target_doc_id: str, link_type: str, *, user_pat: str) -> None: ...

    def comment(self, issue_id: str, body: str, *, user_pat: str) -> None: ...
