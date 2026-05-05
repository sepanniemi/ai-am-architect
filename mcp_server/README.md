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

## Configure Jira

Each architect uses their own Jira PAT — the MCP forwards it on every
call and never stores it.

1. Create a personal access token in Jira (Settings → Security →
   Personal Access Tokens for DC, or your Atlassian account profile for
   Cloud).
2. Tell your harness to send it as a header on every MCP call:

```jsonc
// ~/.config/claude-code/mcp.json
{
  "mcpServers": {
    "ai-architect": {
      "url": "http://127.0.0.1:8765",
      "headers": { "X-Jira-Token": "<your-pat>" }
    }
  }
}
```

3. Configure the project key, issue type, and transitions in
   `~/.config/ai-architect/config.yaml` under `issue_tracker.default`
   (and per-repo `overrides`):

```yaml
issue_tracker:
  type: jira
  base_url: https://jira.example.com
  default:
    project_key: ARCH
    issue_type: "Architecture Review"
    transitions:
      to_review: "Submit for Review"
      to_approved: "Approve"
      to_rejected: "Reject"
  overrides:
    solution-payments-v2:
      project_key: PAY
      issue_type: Bug
      transitions: { to_review: x, to_approved: y, to_rejected: z }
```
