"""ai-architect-mcp HTTP server entrypoint.

Wires config, tools, and the Streamable HTTP transport. Runs via uvicorn.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

import uvicorn
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.routing import Mount

from ai_architect_mcp.config import Config, load_config
from ai_architect_mcp.tools import register_tools

log = logging.getLogger("ai_architect_mcp")


def build_server(cfg: Config) -> Server:
    server = Server(name="ai-architect-mcp", version="0.1.0")
    register_tools(server)
    return server


def create_app(cfg: Config) -> Starlette:
    mcp_server = build_server(cfg)
    session_manager = StreamableHTTPSessionManager(
        app=mcp_server,
        json_response=False,
        stateless=False,
    )

    @contextlib.asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        refresh_task = asyncio.create_task(_refresh_loop(cfg))
        try:
            async with session_manager.run():
                log.info(
                    "ai-architect-mcp ready (auth=%s bind=%s)",
                    cfg.mcp.auth,
                    cfg.mcp.bind,
                )
                yield
        finally:
            refresh_task.cancel()
            try:
                await refresh_task
            except asyncio.CancelledError:
                pass

    async def handle_mcp(scope, receive, send) -> None:
        await session_manager.handle_request(scope, receive, send)

    # TODO(Plan I Task 5): mount build_webhook_app(cfg) when refresh.mode == "webhook".
    # Options: (a) run a second uvicorn instance on a dedicated port, or
    # (b) add Starlette Route("/webhook/{scm}", ...) wrapping the FastAPI sub-app.
    # The webhook FastAPI app is tested standalone via build_webhook_app(); the mount
    # point is an integration detail left for the deployment/Helm chart phase.
    return Starlette(
        lifespan=lifespan,
        routes=[Mount("/", app=handle_mcp)],
    )


async def _refresh_loop(cfg: Config) -> None:
    """Periodically refresh every configured content repo (laptop mode)."""
    interval = float(cfg.raw.get("refresh", {}).get("interval_seconds", 300))
    if cfg.raw.get("refresh", {}).get("mode") == "webhook":
        return
    if interval <= 0 or not cfg.content_repos:
        return

    from ai_architect_mcp.index.refresh import refresh_repo_via_scm
    from ai_architect_mcp.scm.registry import build_adapter
    from ai_architect_mcp.tools import _server_embedder, _server_store

    while True:
        await asyncio.sleep(interval)
        for r in cfg.content_repos:
            try:
                adapter = build_adapter(r, cfg)
                refresh_repo_via_scm(
                    repo_id=r.id,
                    scm_repo=r.repo,
                    adapter=adapter,
                    store=_server_store(),
                    embedder=_server_embedder(),
                )
            except Exception as exc:
                log.warning("refresh of %s failed: %s", r.id, exc)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = load_config()
    app = create_app(cfg)
    host, port = cfg.mcp.bind.split(":")
    uvicorn.run(app, host=host, port=int(port), log_level="info")


if __name__ == "__main__":
    main()
