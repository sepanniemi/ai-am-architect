# mcp_server/src/ai_architect_mcp/webhook.py
"""POST /webhook/<scm> handler for shared mode."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request

from ai_architect_mcp.config import Config
from ai_architect_mcp.index.refresh import refresh_repo_via_scm
from ai_architect_mcp.scm.base import WebhookError
from ai_architect_mcp.scm.registry import build_adapter

log = logging.getLogger(__name__)


def _do_refresh(*, repo_id: str, scm_repo: str, adapter):
    """Resolve singletons lazily, then delegate to module-level refresh_repo_via_scm.

    Keeping resolution inside a helper means tests can monkeypatch
    ``refresh_repo_via_scm`` at module scope without triggering a
    ``load_config()`` call before the monkeypatch is active.
    """
    from ai_architect_mcp.tools import _server_embedder, _server_store

    return refresh_repo_via_scm(
        repo_id=repo_id,
        scm_repo=scm_repo,
        adapter=adapter,
        store=_server_store(),
        embedder=_server_embedder(),
    )


def build_webhook_app(cfg: Config) -> FastAPI:
    app = FastAPI()

    @app.post("/webhook/{scm}", status_code=202)
    async def receive(scm: str, request: Request):
        body = await request.body()
        candidates = [r for r in cfg.content_repos if r.scm == scm]
        if not candidates:
            raise HTTPException(status_code=404, detail=f"no repos configured for scm={scm}")

        last_error: str | None = None
        for repo in candidates:
            adapter = build_adapter(repo, cfg)
            try:
                event = adapter.verify_webhook(headers=dict(request.headers), body=body)
            except WebhookError as exc:
                last_error = str(exc)
                continue
            if event.repo != repo.repo:
                last_error = f"event repo {event.repo!r} does not match config {repo.repo!r}"
                continue
            stats = _do_refresh(
                repo_id=repo.id,
                scm_repo=repo.repo,
                adapter=adapter,
            )
            log.info(
                "webhook refresh repo=%s docs=%d chunks=%d",
                repo.id,
                stats.docs_indexed,
                stats.chunks_indexed,
            )
            return {"ok": True, "stats": stats.__dict__, "repo_id": repo.id}

        raise HTTPException(status_code=401, detail=last_error or "no adapter accepted webhook")

    return app
