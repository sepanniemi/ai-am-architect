"""GitHubAdapter — works against api.github.com or a GitHub Enterprise URL."""

from __future__ import annotations

import base64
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


class GitHubAdapter(SCMAdapter):
    name = "github"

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
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        self._wh_secret = webhook_secret or ""

    # ------------------------- webhook ----------------------------------- #

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        event = headers.get("X-GitHub-Event") or headers.get("x-github-event")
        if event != "push":
            raise WebhookError(f"unexpected event: {event!r}")

        sig = headers.get("X-Hub-Signature-256") or headers.get("x-hub-signature-256")
        if not sig or not sig.startswith("sha256="):
            raise WebhookError("missing X-Hub-Signature-256")
        expected = (
            "sha256="
            + hmac.new(self._wh_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        )
        if not hmac.compare_digest(sig, expected):
            raise WebhookError("invalid signature")

        try:
            payload = json.loads(body)
            return WebhookEvent(
                repo=payload["repository"]["full_name"],
                before=payload["before"],
                after=payload["after"],
                branch=payload["ref"],
            )
        except (KeyError, json.JSONDecodeError) as exc:
            raise WebhookError(f"malformed payload: {exc}") from exc

    # ------------------------- read APIs --------------------------------- #

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        r = self._client.get(f"/repos/{repo}/commits", params={"sha": branch, "per_page": 1})
        r.raise_for_status()
        items = r.json()
        if not items:
            raise RuntimeError(f"no commits on {repo}@{branch}")
        return items[0]["sha"]

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        r = self._client.get(f"/repos/{repo}/compare/{before}...{after}")
        r.raise_for_status()
        data = r.json()
        out: list[ChangedPath] = []
        for f in data.get("files", []):
            kind = f.get("status", "modified")
            kind_norm = {"renamed": "modified"}.get(kind, kind)
            out.append(ChangedPath(path=f["filename"], change_type=kind_norm))
        return out

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for p in paths:
            r = self._client.get(f"/repos/{repo}/contents/{p}", params={"ref": ref})
            if r.status_code == 404:
                continue
            r.raise_for_status()
            data = r.json()
            if data.get("encoding") == "base64":
                out[p] = base64.b64decode(data["content"])
            else:
                out[p] = data.get("content", "").encode("utf-8")
        return out

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        raise NotImplementedError("PR comment is Phase 1.5")
