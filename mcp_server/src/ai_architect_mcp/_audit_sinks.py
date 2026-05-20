# mcp_server/src/ai_architect_mcp/_audit_sinks.py
"""Pluggable audit sinks: FileSink and HTTPBatchSink."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import httpx


class FileSink:
    def __init__(self, *, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def emit(self, row: dict) -> None:
        line = json.dumps(_redact(row), separators=(",", ":")) + "\n"
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line)

    def flush(self) -> None:
        return None


_REDACT_KEYS = {"jira_pat", "x_jira_token", "X-Jira-Token", "Authorization", "authorization"}


def _redact(row: dict) -> dict:
    return {k: ("***REDACTED***" if k in _REDACT_KEYS else v) for k, v in row.items()}


class HTTPBatchSink:
    def __init__(self, *, url: str, token: str, batch_size: int = 50, timeout: float = 5.0) -> None:
        self.url = url
        self.token = token
        self.batch_size = batch_size
        self._timeout = timeout
        self._buf: list[dict] = []
        self._lock = threading.Lock()

    def emit(self, row: dict) -> None:
        with self._lock:
            self._buf.append(_redact(row))
            if len(self._buf) >= self.batch_size:
                self._flush_locked()

    def flush(self) -> None:
        with self._lock:
            self._flush_locked()

    def _flush_locked(self) -> None:
        if not self._buf:
            return
        payload = self._buf
        self._buf = []
        httpx.post(
            self.url,
            json={"events": payload},
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self._timeout,
        )
