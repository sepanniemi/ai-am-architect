"""Tests for ci.outline_parser."""

from ci.outline_parser import parse_headings


def test_extracts_h1_and_h2_in_order():
    md = """\
# Context

Intro paragraph.

# Actors

## External

Some text.

## Internal
"""
    assert parse_headings(md) == [
        ("h1", "Context"),
        ("h1", "Actors"),
        ("h2", "External"),
        ("h2", "Internal"),
    ]


def test_ignores_h3_and_below():
    md = "# A\n\n## B\n\n### C\n\n#### D\n"
    assert parse_headings(md) == [("h1", "A"), ("h2", "B")]


def test_strips_yaml_front_matter():
    md = "---\nid: SOL-X\n---\n\n# Heading\n"
    assert parse_headings(md) == [("h1", "Heading")]


def test_empty_doc_returns_empty_list():
    assert parse_headings("") == []
