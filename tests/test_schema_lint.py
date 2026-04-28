"""End-to-end tests for ci.schema_lint.lint_doc."""

from pathlib import Path

import pytest

from ci.schema_lint import LintError, lint_doc

FIX = Path(__file__).parent / "fixtures"


def test_valid_hld_returns_no_errors():
    errors = lint_doc(FIX / "valid_hld.md")
    assert errors == []


def test_missing_owner_yields_schema_error():
    errors = lint_doc(FIX / "invalid_hld_missing_owner.md")
    kinds = {e.kind for e in errors}
    assert "schema" in kinds
    assert any("owner" in e.message for e in errors)


def test_missing_required_heading_yields_outline_error():
    errors = lint_doc(FIX / "invalid_hld_missing_heading.md")
    assert any(e.kind == "outline" and "Constraints" in e.message for e in errors)


def test_bad_nfr_id_yields_schema_error():
    errors = lint_doc(FIX / "invalid_hld_bad_nfr_id.md")
    assert any(e.kind == "schema" and "nfrs" in e.location for e in errors)


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        lint_doc(FIX / "does_not_exist.md")
