# A(I) am Architect — Skills

Six harness skills that drive architecture-document workflows against a
running ai-architect-mcp server.

## Skill list

| Skill | What it does |
|---|---|
| `new-solution` | Bootstraps a new solution-arch repo from templates and opens the first review ticket. |
| `review-doc` | Validates a document and surfaces related docs / NFRs to flag gaps. |
| `generate-section` | Drafts one named section of an HLD/LLD/Impl, refusing to alter front-matter or outline. |
| `find-related` | Returns related docs, NFRs, and issues for a given URI or selection. |
| `update-status` | Moves a document through draft → review → approved with a Jira-backed transition. |
| `align-with-ea` | Compares an HLD/LLD against EA documents the architect attaches to the harness. |

## Registering skills with Claude Code

Add the tools repo as a plugin source in `~/.config/claude-code/plugins.json`:

```json
{ "plugins": ["~/path/to/ai-architect-tools"] }
```

Restart Claude Code; the slash commands `/new-solution`, `/review-doc`,
`/generate-section`, `/find-related`, `/update-status`, and
`/align-with-ea` become available.

## Configuring the MCP

See `mcp_server/README.md` for installing `ai-architect-mcp` and
configuring `~/.config/ai-architect/config.yaml`. Skills require an
MCP endpoint and an `X-Jira-Token` header (set per-user in your
harness's MCP config).
