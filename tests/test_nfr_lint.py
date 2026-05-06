"""Tests for ci.nfr_lint.lint_nfr."""

from pathlib import Path

import pytest

from ci.nfr_lint import LintError, lint_nfr

FIX = Path(__file__).parent / "fixtures" / "nfr-lint"


def test_valid_returns_no_errors():
    assert lint_nfr(FIX / "valid_perf.md") == []


def test_missing_fit_criterion_yields_schema_error():
    errs = lint_nfr(FIX / "invalid_missing_fit.md")
    assert any("fit_criterion" in e.message for e in errs)


def test_constraints_without_subcategory_fails():
    errs = lint_nfr(FIX / "invalid_constraint_no_subcat.md")
    assert any("furps_subcategory" in e.message for e in errs)


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        lint_nfr(FIX / "nope.md")
