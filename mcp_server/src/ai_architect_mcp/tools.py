"""Register all MCP tools on a mcp.server.lowlevel.Server.

Phase 1 v0 tools (Plan B):
  - list_templates, get_template, validate_doc

Plan C tools:
  - search_docs, get_doc, find_related_docs, find_relevant_nfrs

Plan E tools (Jira):
  - get_issue, search_issues, list_review_tickets, create_review_ticket,
    transition_review_ticket, link_doc_to_issue, comment_on_issue, jira_whoami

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
from ai_architect_mcp.issues.base import IssueTracker, IssueTrackerError, MissingPATError
from ai_architect_mcp.issues.registry import build_issue_tracker, resolve_repo_config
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


def _user_pat_from_request(server: Server) -> str:
    try:
        ctx = server.request_context
        req = ctx.request
        if req is None:
            return ""
        return req.headers.get("x-jira-token", "")
    except LookupError:
        return ""


_JIRA_TOOL_NAMES = frozenset(
    {
        "get_issue",
        "search_issues",
        "list_review_tickets",
        "create_review_ticket",
        "transition_review_ticket",
        "link_doc_to_issue",
        "comment_on_issue",
        "jira_whoami",
    }
)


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
                    "Trigger an SCM-backed refresh for one repo (or all). Returns stats per repo."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {"repo_id": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
            # Jira tools
            Tool(
                name="get_issue",
                description="Fetch a Jira issue by key.",
                inputSchema={
                    "type": "object",
                    "required": ["issue_id"],
                    "properties": {"issue_id": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="search_issues",
                description="Search Jira issues by JQL.",
                inputSchema={
                    "type": "object",
                    "required": ["jql"],
                    "properties": {
                        "jql": {"type": "string"},
                        "top_k": {"type": "integer", "default": 25},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="list_review_tickets",
                description="List review tickets linked to a doc id.",
                inputSchema={
                    "type": "object",
                    "required": ["doc_id"],
                    "properties": {"doc_id": {"type": "string"}},
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="create_review_ticket",
                description="Create a review ticket using the configured project + issue type.",
                inputSchema={
                    "type": "object",
                    "required": ["repo_id", "doc_id", "summary"],
                    "properties": {
                        "repo_id": {"type": "string"},
                        "doc_id": {"type": "string"},
                        "summary": {"type": "string"},
                        "reviewers": {"type": "array", "items": {"type": "string"}},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="transition_review_ticket",
                description="Move a review ticket through its workflow.",
                inputSchema={
                    "type": "object",
                    "required": ["issue_id", "to"],
                    "properties": {
                        "issue_id": {"type": "string"},
                        "to": {"type": "string", "enum": ["review", "approved", "rejected"]},
                        "repo_id": {"type": "string"},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="link_doc_to_issue",
                description="Add a link from a doc id to an issue.",
                inputSchema={
                    "type": "object",
                    "required": ["issue_id", "doc_id"],
                    "properties": {
                        "issue_id": {"type": "string"},
                        "doc_id": {"type": "string"},
                        "link_type": {"type": "string", "default": "Relates"},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="comment_on_issue",
                description="Post a comment on a Jira issue.",
                inputSchema={
                    "type": "object",
                    "required": ["issue_id", "body"],
                    "properties": {
                        "issue_id": {"type": "string"},
                        "body": {"type": "string"},
                    },
                    "additionalProperties": False,
                },
            ),
            Tool(
                name="jira_whoami",
                description="Resolve the current Jira user from the supplied PAT.",
                inputSchema={
                    "type": "object",
                    "properties": {},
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
                r
                for r in cfg.content_repos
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

        if name in _JIRA_TOOL_NAMES:
            from ai_architect_mcp.config import load_config

            cfg = load_config()
            tracker = _server_tracker(cfg)
            pat = _user_pat_from_request(server)
            try:
                identity = tracker.whoami(user_pat=pat)
            except MissingPATError as exc:
                _audit_call(name, arguments, started, "missing-pat")
                return [TextContent(type="text", text=_json({"error": str(exc)}))]

            try:
                if name == "jira_whoami":
                    payload: dict[str, Any] = {
                        "account_id": identity.account_id,
                        "display_name": identity.display_name,
                    }

                elif name == "get_issue":
                    i = tracker.get_issue(arguments["issue_id"], user_pat=pat)
                    payload = {
                        "id": i.id,
                        "summary": i.summary,
                        "status": i.status,
                        "issue_type": i.issue_type,
                        "project": i.project,
                        "url": i.url,
                    }

                elif name == "search_issues":
                    issues = tracker.search(
                        arguments["jql"], user_pat=pat, top_k=int(arguments.get("top_k") or 25)
                    )
                    payload = {
                        "issues": [
                            {"id": i.id, "summary": i.summary, "status": i.status} for i in issues
                        ]
                    }

                elif name == "list_review_tickets":
                    issues = tracker.list_review_tickets(arguments["doc_id"], user_pat=pat)
                    payload = {
                        "issues": [
                            {"id": i.id, "summary": i.summary, "status": i.status} for i in issues
                        ]
                    }

                elif name == "create_review_ticket":
                    profile = resolve_repo_config(repo_id=arguments.get("repo_id"), cfg=cfg)
                    i = tracker.create_review_ticket(
                        repo_id=arguments["repo_id"],
                        doc_id=arguments["doc_id"],
                        summary=arguments["summary"],
                        reviewers=arguments.get("reviewers"),
                        user_pat=pat,
                        project_key=profile.project_key,
                        issue_type=profile.issue_type,
                    )
                    payload = {"id": i.id, "summary": i.summary, "status": i.status}

                elif name == "transition_review_ticket":
                    profile = resolve_repo_config(repo_id=arguments.get("repo_id"), cfg=cfg)
                    mapping = {
                        "review": profile.transitions.to_review,
                        "approved": profile.transitions.to_approved,
                        "rejected": profile.transitions.to_rejected,
                    }
                    tracker.transition(
                        arguments["issue_id"], mapping[arguments["to"]], user_pat=pat
                    )
                    payload = {"ok": True}

                elif name == "link_doc_to_issue":
                    tracker.link(
                        arguments["issue_id"],
                        arguments["doc_id"],
                        arguments.get("link_type", "Relates"),
                        user_pat=pat,
                    )
                    payload = {"ok": True}

                elif name == "comment_on_issue":
                    tracker.comment(arguments["issue_id"], arguments["body"], user_pat=pat)
                    payload = {"ok": True}

                else:
                    raise AssertionError(f"unhandled jira tool: {name}")

                # Audit carries identity, never the PAT.
                audit.emit(
                    user="local",
                    jira_account_id=identity.account_id,
                    tool_or_resource=name,
                    args=arguments,
                    result_summary="ok",
                    latency_ms=(time.perf_counter() - started) * 1000,
                )
                return [TextContent(type="text", text=_json(payload))]

            except IssueTrackerError as exc:
                _audit_call(name, arguments, started, f"error: {exc}")
                return [TextContent(type="text", text=_json({"error": str(exc)}))]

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


# ---- module-level singletons for Store / Embedder / IssueTracker -----------

_STORE: Store | None = None
_EMBEDDER: Embedder | None = None
_TRACKER: IssueTracker | None = None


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


def _server_tracker(cfg: Any) -> IssueTracker:
    global _TRACKER
    if _TRACKER is None:
        _TRACKER = build_issue_tracker(cfg)
    return _TRACKER
