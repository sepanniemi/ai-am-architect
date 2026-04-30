"""Tests for ai_architect_mcp.templates."""

import pytest

from ai_architect_mcp.templates import (
    TemplateNotFound,
    get_template,
    list_templates,
)


def test_list_templates_solution_returns_four_artifacts():
    items = list_templates(level="solution")
    artifacts = {t.artifact for t in items}
    assert artifacts == {"hld", "lld", "impl", "adr"}


def test_get_template_returns_body_schema_and_outline():
    t = get_template(level="solution", artifact="hld")
    assert "# Context (C4 L1)" in t.body
    assert t.schema["title"] == "Solution HLD front-matter"
    assert "Context (C4 L1)" in t.outline["required_h1"]


def test_get_template_unknown_artifact_raises():
    with pytest.raises(TemplateNotFound):
        get_template(level="solution", artifact="bogus")
