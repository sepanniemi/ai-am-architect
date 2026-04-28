# ai-architect-mcp

MCP server for **A(I) am Architect**. See the project root for the
overall design (`docs/superpowers/specs/`).

## Quickstart

```bash
pipx install ai-architect-mcp
ai-architect init
ai-architect serve   # binds 127.0.0.1:8765
```

Then point Claude Code (`~/.config/claude-code/mcp.json`) at
`http://127.0.0.1:8765`.
