"""SCMAdapter Protocol + shared dataclasses + error types.

Adapters are read-only for repo content. The only optional outbound
write is `post_pr_comment` (Phase 1.5). Webhook handling stays the same
shape across hosts: the adapter parses the host-specific payload and
returns a normalized WebhookEvent.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


class SCMError(Exception):
    """Base error for SCM adapters."""


class WebhookError(SCMError):
    """Raised on signature failure or malformed payload."""


@dataclass(frozen=True)
class ChangedPath:
    path: str
    change_type: str  # "added" | "modified" | "removed"


@dataclass(frozen=True)
class WebhookEvent:
    repo: str  # adapter-native repo identifier (e.g. "ARCH/payments")
    before: str  # commit sha before
    after: str  # commit sha after
    branch: str  # e.g. "refs/heads/main"


class SCMAdapter(Protocol):
    name: str  # "bitbucket-dc" | "github"

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        """Verify HMAC signature, parse payload, return normalized event."""

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        """Return changed paths between two commits on a repo."""

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        """Return {path -> raw bytes} for the given paths at the given ref."""

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        """Return the latest commit sha on a branch — used for polling refresh."""

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        """Phase 1.5 only — implementations may raise NotImplementedError."""
