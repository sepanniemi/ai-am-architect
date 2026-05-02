"""ai-architect-mcp HTTP server entrypoint.

Wires config, tools, and the Streamable HTTP transport. Runs via uvicorn.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator

import anyio
import uvicorn
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Mount, Route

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
        async with session_manager.run():
            log.info(
                "ai-architect-mcp ready (auth=%s bind=%s)",
                cfg.mcp.auth,
                cfg.mcp.bind,
            )
            yield

    async def handle_mcp(scope, receive, send) -> None:
        await session_manager.handle_request(scope, receive, send)

    return Starlette(
        lifespan=lifespan,
        routes=[Mount("/", app=handle_mcp)],
    )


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
