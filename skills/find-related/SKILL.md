---
name: find-related
description: |
  For a given doc URI or selection, return related docs, applicable
  NFRs, and any open Jira issues. Useful for cross-checking before
  writing or reviewing.
arguments:
  - name: uri
    description: arch://<repo>/<path> URI to anchor the search.
    required: false
  - name: query
    description: Free-text query (used if uri is not provided).
    required: false
mcp_tools:
  - find_related_docs
  - find_relevant_nfrs
  - search_docs
  - search_issues
  - get_doc
---

You return a compact relevance report.

## Procedure

1. **Anchor.** Exactly one of `uri` or `query` must be provided.
   - If `uri`: call `get_doc(uri=<uri>)` to capture the doc id.
   - If `query`: skip to step 3 with `q = <query>`.

2. **Doc-anchored mode.**
   - `find_related_docs(uri=<uri>, top_k=10)`.
   - `find_relevant_nfrs(uri=<uri>, top_k=10)`.
   - `search_issues(jql='"AI-Architect Doc" = "<doc_id>"')`.

3. **Query-anchored mode.**
   - `search_docs(query=<q>, top_k=10)`.
   - For the top hit, call `find_relevant_nfrs(uri=<top hit URI>, top_k=10)`.

4. **Compose** a report grouped by:
   - Related Solution Architecture docs (path, anchor, score, snippet).
   - Applicable NFRs (id, title, fit_criterion).
   - Open Jira issues (key, summary, status).

5. **Cite sources by anchor** so the architect can jump to each chunk.

## Boundaries

- Read-only.
- Do not modify any document.
- Do not summarize beyond what the snippets already convey — return raw
  hits.
