# Example: solution-payments-v2-arch

A reference Solution Architecture corpus to exercise the A(I) am
Architect skills end-to-end. References real ids from the
[nfr-catalog](../nfr-catalog) (when checked out alongside).

## Try it

```bash
# point the local MCP at this folder
export AIA_LOCAL_REPOS="solution-payments-v2=$(pwd)/examples/solution-payments-v2-arch"

# run the MCP
ai-architect serve

# in Claude Code, with this server registered
/review-doc arch://solution-payments-v2/hld.md
/find-related arch://solution-payments-v2/hld.md
/generate-section arch://solution-payments-v2/lld.md "Cross-Cutting Concerns" "Add idempotency policy"
```
