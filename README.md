# A(I) am Architect

> Open-source toolkit for the **architect role**. Skills, agents, and
> an MCP server for producing and governing Solution Architecture
> documents — at the right C4 level, against strict templates and a
> curated NFR catalog.

[![ci](https://github.com/sepanniemi/ai-am-architect/actions/workflows/ci.yml/badge.svg)](https://github.com/sepanniemi/ai-am-architect/actions)
[![PyPI](https://img.shields.io/pypi/v/ai-architect-mcp.svg)](https://pypi.org/project/ai-architect-mcp/)
[![License](https://img.shields.io/github/license/sepanniemi/ai-am-architect.svg)](LICENSE)

## Why

Most AI dev tooling — Cursor, Copilot, Devin, Aider, Claude Code as a
pair-programmer — targets the full software lifecycle and writes code.
There is no equivalent toolkit dedicated to the architect role, where
the artifacts are HLDs, LLDs, component designs, ADRs, and NFRs.

A(I) am Architect fills that gap. It coexists with full-SDLC AI
assistants — architects use it to produce the artifacts that govern
the development those tools then carry out.

## Install (laptop mode)

```bash
pipx install ai-architect-mcp
ai-architect init
ai-architect doctor
ai-architect serve   # binds 127.0.0.1:8765
```

Then point your harness (Claude Code, GitHub Copilot CLI, Gemini Code
Assist) at `http://127.0.0.1:8765`. See `mcp_server/README.md` for
harness-specific config.

## What's in the box

- **Skills** in `skills/` — `/new-solution`, `/review-doc`,
  `/generate-section`, `/find-related`, `/update-status`,
  `/align-with-ea`.
- **Templates + JSON Schemas** in `templates/` and `schemas/` —
  HLD, LLD, Component Design, ADR.
- **NFR catalog** — 10 starter NFRs across FURPS+ categories in
  `functionality/`, `performance/`, `reliability/`, etc.
- **MCP server** in `mcp_server/`.
- **Example corpus** in `examples/solution-payments-v2-arch/`.

## Documentation

- System design: `docs/superpowers/specs/`.
- Implementation plans: `docs/superpowers/plans/`.
- Releasing: `RELEASING.md`.

## Contributing

PRs welcome. See `CONTRIBUTING.md`. Security issues: `SECURITY.md`.

## License

Apache-2.0.
