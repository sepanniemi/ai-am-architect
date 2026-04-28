# A(I) am Architect — Tools

Open-source toolkit for the architect role. Skills, agents, and an MCP
server for producing and governing Solution Architecture documents
against strict templates and a curated NFR catalog.

This repository (`ai-am-architect`) holds:

- **Templates + JSON Schemas** for HLD, LLD, Implementation Design, and ADR
- **Skills** for Claude Code, GitHub Copilot CLI, and Gemini Code Assist
- **MCP server** (`ai-architect-mcp`) — Python, FastMCP-based
- **CI scripts** for schema-lint and PlantUML render

See `docs/superpowers/specs/` for the system design and
`docs/superpowers/plans/` for the implementation plan.

## Quickstart (laptop mode)

```bash
pipx install ai-architect-mcp
ai-architect init
# edit ~/.config/ai-architect/config.yaml
ai-architect serve
```

Then point Claude Code (or your MCP-aware harness) at
`http://127.0.0.1:8765`.

## License

Apache-2.0. See `LICENSE`.
