"""Single-line JSON audit emitter.

Laptop mode writes to ~/.local/state/ai-architect/audit.jsonl (or
$AIA_AUDIT_LOG if set). Shared mode (Plan I) replaces the writer with a
SIEM forwarder. The emit() function is the only public API.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()


def _audit_path() -> Path:
    override = os.environ.get("AIA_AUDIT_LOG")
    if override:
        return Path(override)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "ai-architect" / "audit.jsonl"


def _hash_args(args: dict[str, Any]) -> str:
    blob = json.dumps(args, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def emit(
    *,
    user: str,
    jira_account_id: str | None,
    tool_or_resource: str,
    args: dict[str, Any],
    result_summary: str,
    latency_ms: float,
    correlation_id: str | None = None,
) -> None:
    row = {
        "ts": time.time(),
        "user": user,
        "jira_account_id": jira_account_id,
        "tool_or_resource": tool_or_resource,
        "args_hash": _hash_args(args),
        "result_summary": result_summary,
        "latency_ms": round(latency_ms, 3),
        "correlation_id": correlation_id or str(uuid.uuid4()),
    }
    path = _audit_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, separators=(",", ":")) + "\n"
    with _LOCK:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
