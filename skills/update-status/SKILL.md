---
name: update-status
description: |
  Drive the doc lifecycle: draft → review → approved (or rejected).
  Creates the Jira review ticket if missing, transitions the existing
  ticket if present, and flips the doc's front-matter status field.
arguments:
  - name: uri
    description: arch://<repo>/<path> of the doc to advance.
    required: true
  - name: to
    description: Target status — one of "review", "approved", "rejected".
    required: true
mcp_tools:
  - get_doc
  - validate_doc
  - list_review_tickets
  - create_review_ticket
  - transition_review_ticket
  - link_doc_to_issue
---

You drive a Solution Architecture document through its review workflow.

## Procedure

1. **Read the doc.** `get_doc(uri=<uri>)`. Capture `id`, current `status`, and `issues.reviews`.

2. **Refuse invalid transitions.** Allowed paths:
   - `draft` → `review`
   - `review` → `approved`
   - `review` → `rejected`
   - `approved` → `superseded` is *not* handled by this skill.

   Any other request: fail with a clear message.

3. **Validate first.** Call `validate_doc(uri=<uri>)`. If errors come
   back, refuse and surface them.

4. **Locate or create the review ticket.**
   - Call `list_review_tickets(doc_id=<id>)`. Pick the most recent
     `In Review` or `Open` ticket if any.
   - If `to == "review"` and none exists: `create_review_ticket(repo_id=<inferred>, doc_id=<id>, summary="Architecture review: <title>")`.

5. **Transition the ticket.**
   - `to == "review"`:    `transition_review_ticket(issue_id=<key>, to="review", repo_id=<inferred>)`
   - `to == "approved"`:  `transition_review_ticket(issue_id=<key>, to="approved", repo_id=<inferred>)`
   - `to == "rejected"`:  `transition_review_ticket(issue_id=<key>, to="rejected", repo_id=<inferred>)`

6. **Edit the doc front-matter.** Change `status:` to the target value.
   Append the issue key to `issues.reviews` if not already present.

7. **Re-validate** — call `validate_doc` again to confirm the edit kept
   the document well-formed.

8. **Commit** the change with message `chore: status <doc_id> -> <to>
   (<issue_key>)`.

9. **Report** the new status, the Jira issue key, and the commit sha.

## Boundaries

- Never edit anything other than the `status` field and `issues.reviews`.
- Never invent transitions that the Jira project does not support — the
  MCP returns a clear error if the transition name is wrong; surface it.
- Never advance to `approved` if `validate_doc` is not clean.
