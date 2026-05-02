"""Tests for ai_architect_mcp.docs.validator.validate."""

from pathlib import Path

import pytest

from ai_architect_mcp.docs.validator import ValidationResult, validate

FIX = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures"


def test_valid_doc_returns_ok():
    res = validate(FIX / "valid_hld.md")
    assert isinstance(res, ValidationResult)
    assert res.ok is True
    assert res.errors == []


def test_invalid_owner_reports_schema_error():
    res = validate(FIX / "invalid_hld_missing_owner.md")
    assert res.ok is False
    kinds = {e["kind"] for e in res.errors}
    assert "schema" in kinds


def test_invalid_outline_reports_outline_error():
    res = validate(FIX / "invalid_hld_missing_heading.md")
    assert res.ok is False
    kinds = {e["kind"] for e in res.errors}
    assert "outline" in kinds


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        validate(FIX / "nope.md")
