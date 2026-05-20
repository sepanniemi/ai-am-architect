# mcp_server/tests/test_audit_sinks.py
"""Tests for ai_architect_mcp._audit_sinks."""

from pathlib import Path

import pytest
from pytest_httpx import HTTPXMock

from ai_architect_mcp._audit_sinks import FileSink, HTTPBatchSink


def test_file_sink_appends(tmp_path: Path):
    sink = FileSink(path=tmp_path / "audit.jsonl")
    sink.emit({"a": 1})
    sink.emit({"a": 2})
    sink.flush()
    lines = (tmp_path / "audit.jsonl").read_text().splitlines()
    assert len(lines) == 2


def test_http_batch_sink_posts_when_threshold_hit(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://siem.example/ingest", method="POST")
    sink = HTTPBatchSink(url="https://siem.example/ingest", batch_size=2, token="t")
    sink.emit({"a": 1})
    sink.emit({"a": 2})  # triggers POST
    requests = httpx_mock.get_requests()
    assert len(requests) == 1
    assert requests[0].headers["Authorization"] == "Bearer t"


def test_http_batch_sink_drops_pat_field_if_present(httpx_mock: HTTPXMock):
    """Defense in depth: even if a PAT slips into a row, the sink redacts it."""
    httpx_mock.add_response(url="https://siem.example/ingest", method="POST")
    sink = HTTPBatchSink(url="https://siem.example/ingest", batch_size=1, token="t")
    sink.emit({"jira_pat": "leaked-pat", "tool": "x"})
    body = httpx_mock.get_requests()[0].read()
    assert b"leaked-pat" not in body
