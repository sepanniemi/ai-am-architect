"""Register all MCP tools on a mcp.server.lowlevel.Server.

Phase 1 v0 tools (Plan B):
  - list_templates, get_template, validate_doc

Plan C tools:
  - search_docs, get_doc, find_related_docs, find_relevant_nfrs

Resources surface (arch://):
  - list_resources, read_resource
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
from ai_architect_mcp.index.embedder import Embedder
from ai_architect_mcp.index.store import Store
from ai_architect_mcp.resources import _local_repos, list_resources, read_resource
from ai_architect_mcp.search import (
    find_related_docs,
    find_relevant_nfrs,
    get_doc,
    search_docs,
)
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
                    "Validate a markdown architecture document against its schema and outline."
                ),
                inputSchema={
                    "type": "object",
                    "required": ["uri"],
                    "properties": {"uri": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="search_docs",
                description=(
                    "Hybrid keyword + semantic search across indexed"
                    " Solution Architecture documents."
                ),
                inputSchema={
                    "type": "object",
                    "required": ["query"],
                    "properties": {
                        "query": {"type": "string"},
                        "repos": {"type": "array", "items": {"type": "string"}, "default": []},
                        "top_k": {"type": "integer", "default": 10, "minimum": 1, "maximum": 50},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="get_doc",
                description="Fetch a full Solution Architecture document by arch:// URI.",
                inputSchema={
                    "type": "object",
                    "required": ["uri"],
                    "properties": {"uri": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="find_related_docs",
                description="Return docs related to a given URI by hybrid similarity.",
                inputSchema={
                    "type": "object",
                    "required": ["uri"],
                    "properties": {
                        "uri": {"type": "string"},
                        "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 25},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="find_relevant_nfrs",
                description="Return NFRs relevant to a given Solution Architecture URI.",
                inputSchema={
                    "type": "object",
                    "required": ["uri"],
                    "properties": {
                        "uri": {"type": "string"},
                        "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 25},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="refresh_index",
                description=(
                    "Trigger an SCM-backed refresh for one repo (or all)."
                    " Returns stats per repo."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {"repo_id": {"type": "string"}},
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
                {"level": t.level, "artifact": t.artifact} for t in list_templates(level=level)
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

        if name == "search_docs":
            hits = search_docs(
                arguments["query"],
                store=_server_store(),
                embedder=_server_embedder(),
                repos=arguments.get("repos") or None,
                top_k=int(arguments.get("top_k") or 10),
            )
            payload = {"hits": [h.__dict__ for h in hits]}
            _audit_call(name, arguments, started, f"{len(hits)} hits")
            return [TextContent(type="text", text=_json(payload))]

        if name == "get_doc":
            from ai_architect_mcp.resources import parse_uri

            repo, path = parse_uri(arguments["uri"])
            doc = get_doc(repo=repo, path=path, store=_server_store())
            payload = doc.__dict__ if doc else {"not_found": True}
            _audit_call(name, arguments, started, "ok" if doc else "not_found")
            return [TextContent(type="text", text=_json(payload))]

        if name == "find_related_docs":
            from ai_architect_mcp.resources import parse_uri

            repo, path = parse_uri(arguments["uri"])
            hits = find_related_docs(
                anchor_path=path,
                repo=repo,
                store=_server_store(),
                embedder=_server_embedder(),
                top_k=int(arguments.get("top_k") or 5),
            )
            payload = {"hits": [h.__dict__ for h in hits]}
            _audit_call(name, arguments, started, f"{len(hits)} hits")
            return [TextContent(type="text", text=_json(payload))]

        if name == "find_relevant_nfrs":
            from ai_architect_mcp.resources import parse_uri

            repo, path = parse_uri(arguments["uri"])
            hits = find_relevant_nfrs(
                repo=repo,
                path=path,
                store=_server_store(),
                embedder=_server_embedder(),
                top_k=int(arguments.get("top_k") or 5),
            )
            payload = {"hits": [h.__dict__ for h in hits]}
            _audit_call(name, arguments, started, f"{len(hits)} hits")
            return [TextContent(type="text", text=_json(payload))]

        if name == "refresh_index":
            from ai_architect_mcp.config import load_config
            from ai_architect_mcp.index.refresh import refresh_repo_via_scm
            from ai_architect_mcp.scm.registry import build_adapter

            cfg = load_config()
            targets = [
                r for r in cfg.content_repos
                if not arguments.get("repo_id") or r.id == arguments["repo_id"]
            ]
            results: list[dict] = []
            for r in targets:
                adapter = build_adapter(r, cfg)
                stats = refresh_repo_via_scm(
                    repo_id=r.id,
                    scm_repo=r.repo,
                    adapter=adapter,
                    store=_server_store(),
                    embedder=_server_embedder(),
                )
                results.append(
                    {
                        "repo_id": r.id,
                        "docs_indexed": stats.docs_indexed,
                        "chunks_indexed": stats.chunks_indexed,
                    }
                )
            _audit_call(name, arguments, started, f"{len(results)} repos refreshed")
            return [TextContent(type="text", text=_json({"results": results}))]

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


# ---- module-level singletons for Store / Embedder --------------------------

_STORE: Store | None = None
_EMBEDDER: Embedder | None = None


def _server_store() -> Store:
    global _STORE
    if _STORE is None:
        from ai_architect_mcp.config import load_config

        cfg = load_config()
        _STORE = Store(db_path=cfg.index.db_path)
        _STORE.init_schema()
    return _STORE


def _server_embedder() -> Embedder:
    global _EMBEDDER
    if _EMBEDDER is None:
        from ai_architect_mcp.config import load_config

        cfg = load_config()
        _EMBEDDER = Embedder(cfg.index.embedder)
    return _EMBEDDER
