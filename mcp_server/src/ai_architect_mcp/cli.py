"""ai-architect command-line entrypoints."""

from __future__ import annotations

import os
import textwrap
from pathlib import Path

import click


@click.group()
def main() -> None:
    """A(I) am Architect — MCP server."""


@main.command()
def init() -> None:
    """Scaffold ~/.config/ai-architect/{config,secrets}.yaml in laptop mode."""
    cfg_dir = Path(os.environ.get("AIA_CONFIG_DIR") or (Path.home() / ".config" / "ai-architect"))
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg = cfg_dir / "config.yaml"
    sec = cfg_dir / "secrets.yaml"

    if not cfg.exists():
        cfg.write_text(
            textwrap.dedent("""\
                mcp:
                  bind: 127.0.0.1:8765
                  auth: disabled

                content_repos: []

                index:
                  embedder: sentence-transformers/all-MiniLM-L6-v2
                  method: rrf
                  k: 60
                  db_path: ~/.local/share/ai-architect/index.sqlite

                refresh:
                  mode: poll
                  interval_seconds: 300
            """),
            encoding="utf-8",
        )
        click.echo(f"wrote {cfg}")

    if not sec.exists():
        sec.touch(mode=0o600)
        sec.write_text(
            "# Secrets — file-mode 600. Add SCM tokens and Jira PATs here when ready.\n",
            encoding="utf-8",
        )
        click.echo(f"wrote {sec}")


@main.command()
def status() -> None:
    """Print configuration summary, index size, audit log path."""
    from ai_architect_mcp.config import load_config

    cfg = load_config()
    click.echo(f"bind:        {cfg.mcp.bind}")
    click.echo(f"auth:        {cfg.mcp.auth}")
    click.echo(f"db_path:     {cfg.index.db_path}")
    if cfg.index.db_path.exists():
        click.echo(f"db size:     {cfg.index.db_path.stat().st_size} bytes")
    click.echo(f"content_repos: {len(cfg.content_repos)}")
    for r in cfg.content_repos:
        click.echo(f"  - {r.id} ({r.scm} -> {r.repo})")


@main.command()
def doctor() -> None:
    """Run diagnostic checks. Exits non-zero on failure."""
    from ai_architect_mcp._doctor import run_checks

    results = run_checks()
    rc = 0
    for r in results:
        glyph = "OK" if r.ok else "FAIL"
        click.echo(f"[{glyph}] {r.name}: {r.message}")
        if not r.ok:
            rc = 1
    raise SystemExit(rc)


@main.command()
def serve() -> None:
    """Start the MCP server using the loaded config."""
    from ai_architect_mcp.server import main as server_main

    server_main()
