"""BitbucketDCAdapter — Bitbucket Data Center / Server REST API."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Mapping

import httpx

from ai_architect_mcp.scm.base import (
    ChangedPath,
    SCMAdapter,
    WebhookError,
    WebhookEvent,
)


class BitbucketDCAdapter(SCMAdapter):
    name = "bitbucket-dc"

    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        webhook_secret: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
        self._wh_secret = webhook_secret or ""

    # ------------------------- webhook ----------------------------------- #

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        event_key = headers.get("X-Event-Key") or headers.get("x-event-key")
        if event_key != "repo:refs_changed":
            raise WebhookError(f"unexpected event key: {event_key!r}")

        sig = headers.get("X-Hub-Signature") or headers.get("x-hub-signature")
        if not sig or not sig.startswith("sha256="):
            raise WebhookError("missing X-Hub-Signature")
        expected = (
            "sha256="
            + hmac.new(self._wh_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        )
        if not hmac.compare_digest(sig, expected):
            raise WebhookError("invalid signature")

        try:
            payload = json.loads(body)
            project = payload["repository"]["project"]["key"]
            slug = payload["repository"]["slug"]
            change = payload["changes"][0]
            return WebhookEvent(
                repo=f"{project}/{slug}",
                before=change["fromHash"],
                after=change["toHash"],
                branch=change["ref"]["id"],
            )
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise WebhookError(f"malformed payload: {exc}") from exc

    # ------------------------- read APIs --------------------------------- #

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        project, slug = repo.split("/", 1)
        r = self._client.get(
            f"/rest/api/1.0/projects/{project}/repos/{slug}/commits",
            params={"until": branch, "limit": 1},
        )
        r.raise_for_status()
        values = r.json().get("values") or []
        if not values:
            raise RuntimeError(f"no commits on {repo}@{branch}")
        return values[0]["id"]

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        project, slug = repo.split("/", 1)
        out: list[ChangedPath] = []
        start = 0
        while True:
            r = self._client.get(
                f"/rest/api/1.0/projects/{project}/repos/{slug}/compare/changes",
                params={"from": before, "to": after, "start": start, "limit": 200},
            )
            r.raise_for_status()
            data = r.json()
            for v in data.get("values", []):
                t = v.get("type", "MODIFY").lower()
                kind = {"add": "added", "modify": "modified", "delete": "removed"}.get(
                    t, "modified"
                )
                out.append(ChangedPath(path=v["path"]["toString"], change_type=kind))
            if data.get("isLastPage", True):
                break
            start = data.get("nextPageStart", start + 200)
        return out

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        project, slug = repo.split("/", 1)
        out: dict[str, bytes] = {}
        for p in paths:
            r = self._client.get(
                f"/rest/api/1.0/projects/{project}/repos/{slug}/raw/{p}",
                params={"at": ref},
            )
            if r.status_code == 404:
                continue
            r.raise_for_status()
            out[p] = r.content
        return out

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        raise NotImplementedError("PR comment is Phase 1.5")
