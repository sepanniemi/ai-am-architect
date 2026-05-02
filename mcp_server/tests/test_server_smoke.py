"""End-to-end: spin up the server in-process, connect via the MCP client.

Validates that list_templates, get_template, and the tools surface
all round-trip through the real MCP machinery.
"""

from __future__ import annotations

import socket
import threading
from pathlib import Path
from time import sleep

import pytest
import uvicorn
from ai_architect_mcp.config import Config, MCPConfig
from ai_architect_mcp.server import create_app


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def running_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    repo = tmp_path / "sample"
    repo.mkdir()
    (repo / "hld.md").write_text("# HLD\nbody\n", encoding="utf-8")
    monkeypatch.setenv("AIA_LOCAL_REPOS", f"sample={repo}")

    port = _free_port()
    cfg = Config(mcp=MCPConfig(bind=f"127.0.0.1:{port}", auth="disabled"))
    app = create_app(cfg)

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = 5.0
    step = 0.05
    elapsed = 0.0
    while elapsed < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                break
        except OSError:
            sleep(step)
            elapsed += step
    else:
        pytest.fail("server did not start in time")

    yield port

    server.should_exit = True
    thread.join(timeout=3)


@pytest.mark.asyncio
async def test_list_tools_includes_template_tools(running_server: int):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async with streamablehttp_client(f"http://127.0.0.1:{running_server}/") as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.list_tools()
            names = {t.name for t in res.tools}
            assert {"list_templates", "get_template", "validate_doc"}.issubset(names)


@pytest.mark.asyncio
async def test_get_template_round_trip(running_server: int):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async with streamablehttp_client(f"http://127.0.0.1:{running_server}/") as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_template", {"artifact": "hld"})
            payload = res.content[0].text
            assert "Context (C4 L1)" in payload
            assert "Solution HLD front-matter" in payload
