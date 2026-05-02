"""Register the Phase 1 v0 tools on a mcp.server.lowlevel.Server.

Phase 1 v0 tools:
  - list_templates(level)
  - get_template(level, artifact)
  - validate_doc(uri)

Resources surface (arch://):
  - list_resources
  - read_resource

Plans C/D/E add search, refresh_index, and Jira tools.
"""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from typing import Any

from mcp.server.lowlevel import Server
from mcp.types import Resource as MCPResource
from mcp.types import TextContent, Tool

from ai_architect_mcp import audit
from ai_architect_mcp.docs.validator import validate
from ai_architect_mcp.resources import _local_repos, list_resources, read_resource
from ai_architect_mcp.templates import get_template, list_templates


def _audit_call(
    tool: str, args: dict[str, Any], started: float, summary: str, user: str = "local"
) -> None:
    audit.emit(
        user=user,
        jira_account_id=None,
        tool_or_resource=tool,
        args=args,
        result_summary=summary,
        latency_ms=(time.perf_counter() - started) * 1000,
    )


def _json(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True)


def _materialize_for_validation(res: Any) -> Path:
    fd, name = tempfile.mkstemp(prefix="aia_validate_", suffix=".md")
    import os
    os.close(fd)
    p = Path(name)
    p.write_text(res.markdown, encoding="utf-8")
    return p


def register_tools(server: Server) -> None:
    @server.list_tools()
    async def _list_tools() -> list[Tool]:
        return [
            Tool(
                name="list_templates",
                description="List Solution Architecture templates (HLD/LLD/Impl/ADR).",
                inputSchema={
                    "type": "object",
                    "properties": {"level": {"type": "string", "default": "solution"}},
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="get_template",
                description="Fetch a template body, JSON Schema, and outline.",
                inputSchema={
                    "type": "object",
                    "required": ["artifact"],
                    "properties": {
                        "level": {"type": "string", "default": "solution"},
                        "artifact": {
                            "type": "string",
                            "enum": ["hld", "lld", "impl", "adr"],
                        },
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="validate_doc",
                description=(
                    "Validate a markdown architecture document against its"
                    " schema and outline."
                ),
                inputSchema={
                    "type": "object",
                    "required": ["uri"],
                    "properties": {"uri": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
        ]

    @server.call_tool()
    async def _call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        started = time.perf_counter()

        if name == "list_templates":
            level = arguments.get("level", "solution")
            items = [
                {"level": t.level, "artifact": t.artifact}
                for t in list_templates(level=level)
            ]
            _audit_call(name, arguments, started, f"{len(items)} templates")
            return [TextContent(type="text", text=_json({"templates": items}))]

        if name == "get_template":
            level = arguments.get("level", "solution")
            t = get_template(level=level, artifact=arguments["artifact"])
            payload = {
                "level": t.level,
                "artifact": t.artifact,
                "body": t.body,
                "schema": t.schema,
                "outline": t.outline,
            }
            _audit_call(name, arguments, started, f"template {t.artifact}")
            return [TextContent(type="text", text=_json(payload))]

        if name == "validate_doc":
            uri = arguments["uri"]
            res = read_resource(uri)
            local = _materialize_for_validation(res)
            result = validate(local)
            local.unlink(missing_ok=True)
            payload = {"ok": result.ok, "errors": result.errors}
            _audit_call(
                name,
                {"uri": uri},
                started,
                f"ok={result.ok} errors={len(result.errors)}",
            )
            return [TextContent(type="text", text=_json(payload))]

        raise ValueError(f"unknown tool: {name!r}")

    @server.list_resources()
    async def _list_resources() -> list[MCPResource]:
        out: list[MCPResource] = []
        for repo_id in _local_repos():
            for it in list_resources(repo_id=repo_id):
                out.append(
                    MCPResource(
                        uri=f"arch://{it.repo_id}/{it.path}",
                        name=it.path,
                        mimeType="text/markdown",
                    )
                )
        return out

    @server.read_resource()
    async def _read_resource(uri: str) -> str:
        started = time.perf_counter()
        res = read_resource(uri)
        _audit_call("read_resource", {"uri": uri}, started, f"{len(res.markdown)} bytes")
        return res.markdown
