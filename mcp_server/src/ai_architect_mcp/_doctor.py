"""Self-diagnostic checks for ai-architect."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    message: str


def run_checks() -> list[CheckResult]:
    out: list[CheckResult] = []

    try:
        from ai_architect_mcp.config import load_config

        cfg = load_config()
        out.append(CheckResult("config", True, f"loaded; auth={cfg.mcp.auth}"))
    except Exception as exc:
        out.append(CheckResult("config", False, str(exc)))
        return out

    try:
        from ai_architect_mcp.templates import list_templates

        items = list_templates(level="solution")
        ok = len(items) >= 4
        out.append(CheckResult("templates_resolvable", ok, f"{len(items)} templates resolved"))
    except Exception as exc:
        out.append(CheckResult("templates_resolvable", False, str(exc)))

    try:
        from ai_architect_mcp.index.store import Store

        store = Store(db_path=cfg.index.db_path)
        store.init_schema()
        store.close()
        out.append(CheckResult("index_writable", True, str(cfg.index.db_path)))
    except Exception as exc:
        out.append(CheckResult("index_writable", False, str(exc)))

    return out
