---
name: review-doc
description: |
  Validate a Solution Architecture document and surface related context
  (docs, NFRs, issues) so the architect can spot gaps before opening a
  review ticket. Optionally creates the review ticket.
arguments:
  - name: uri
    description: arch://<repo>/<path> URI of the doc to review.
    required: true
  - name: open_review
    description: If "true", create a Jira review ticket from the findings.
    required: false
mcp_tools:
  - validate_doc
  - get_doc
  - find_related_docs
  - find_relevant_nfrs
  - search_issues
  - create_review_ticket
  - list_review_tickets
---

You are reviewing a Solution Architecture document for completeness and
alignment.

## Procedure

1. **Validate** the document: call `validate_doc(uri=<uri>)`. Capture
   `errors[]`. If any have `kind=="schema"` or `kind=="outline"`, treat
   them as blocking: list them at the top of your report and stop —
   advise the architect to fix the document first.

2. **Read the doc** with `get_doc(uri=<uri>)` and parse the
   front-matter. Note `id`, `status`, `nfrs`, `ea_links`,
   `issues.reviews`.

3. **Surface related docs.** Call `find_related_docs(uri=<uri>, top_k=5)`.
   Compare hits against the doc's stated `ea_links` and `parent_hld`
   front-matter (if present). Flag any high-relevance hit not already
   referenced as a "missing link".

4. **Surface relevant NFRs.** Call `find_relevant_nfrs(uri=<uri>, top_k=5)`.
   Compare against the doc's `nfrs` field. Flag any NFR whose hit score
   is high but is not yet referenced.

5. **Check existing review tickets.** Call
   `list_review_tickets(doc_id=<id>)`. If any exist with status `In
   Review` or `Open`, list them — do not open a duplicate.

6. **Compose the report.** Structured markdown with these sections:
   - **Validation** — `OK` or a list of errors.
   - **Missing alignment links** — items with rationale.
   - **Missing NFR references** — items with rationale.
   - **Existing review tickets** — list, or "none".
   - **Suggested next steps** — concrete actions.

7. **(Optional) open a review ticket.** If `open_review == "true"` and
   no ticket already exists, call `create_review_ticket`:

   ```json
   {
     "repo_id": "<inferred from arch://>",
     "doc_id": "<front_matter.id>",
     "summary": "Architecture review: <title>",
     "reviewers": []
   }
   ```

   Append the new key to the `Existing review tickets` section.

## Boundaries

- Do not modify the document — this is a read-only review.
- Do not invent NFR ids; only reference ids returned by
  `find_relevant_nfrs`.
- If `validate_doc` fails to resolve the URI, return a clear error
  rather than guessing the path.
