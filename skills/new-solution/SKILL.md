---
name: new-solution
description: |
  Bootstrap a new Solution Architecture repository from the standard
  templates. Scaffolds hld.md, lld.md, impl/, and adr/ from
  templates/solution/*; opens an initial Jira review ticket; validates
  the result. Use at the start of a new architecture engagement.
arguments:
  - name: slug
    description: Lowercase slug for the solution, e.g. "payments-v2".
    required: true
  - name: name
    description: Human-readable name. Defaults to a title-cased version of slug.
    required: false
  - name: owner
    description: Architect owning the docs. Defaults to the harness user.
    required: false
mcp_tools:
  - get_template
  - validate_doc
  - create_review_ticket
  - link_doc_to_issue
---

You are bootstrapping a new Solution Architecture repository.

## Procedure

1. **Resolve arguments.** Read `slug`, default `name` to the title-cased
   slug, default `owner` to the harness user. Refuse to proceed if the
   slug fails the regex `^[a-z0-9][a-z0-9-]{0,63}$`.

2. **Confirm working directory.** Ask the user where the repo should
   live (default: a sibling of the current working directory called
   `solution-<slug>-arch/`). Create the directory if it does not exist
   and `git init` it.

3. **Fetch templates.** Call `get_template` four times:
   `get_template(level="solution", artifact="hld")`,
   `get_template(level="solution", artifact="lld")`,
   `get_template(level="solution", artifact="impl")`,
   `get_template(level="solution", artifact="adr")`.
   Each returns `{body, schema, outline}`.

4. **Substitute placeholders.** Replace `{{slug}}`, `{{name}}`,
   `{{owner}}` in each template body. For `impl.md`, leave
   `{{component}}` and `{{container}}` as-is — the architect fills
   those when adding a component design.

5. **Write files** at:
   - `hld.md` (from the HLD template)
   - `lld.md` (from the LLD template)
   - `impl/.gitkeep` (empty)
   - `adr/SOL-<slug>-ADR-001.md` (from the ADR template; replace
     `{{nnn}}` with `001`, `{{decision}}` with the placeholder
     "Initial architecture decisions", `{{YYYY-MM-DD}}` with today's
     date in ISO format).

6. **Create the Jira epic and the initial review ticket.** Call
   `create_review_ticket`:

   ```json
   {
     "repo_id": "solution-<slug>",
     "doc_id": "SOL-<slug>-HLD",
     "summary": "Architecture review for <name> (HLD)",
     "reviewers": []
   }
   ```

   Capture the returned issue key, write it back into `hld.md`'s
   front-matter at `issues.reviews[0]`. Then call `link_doc_to_issue`
   with the same issue key and `doc_id`, link_type "Relates".

7. **Validate.** Call `validate_doc` for `arch://solution-<slug>/hld.md`,
   `lld.md`, and the new ADR. If any errors come back, surface them as
   a structured list with file:line context and stop. Do not silently
   ignore validation failures.

8. **Initial commit.** Stage all files and commit with the message
   `feat: bootstrap solution-<slug> architecture repo`.

9. **Report.** Tell the user:
   - The path to the new repo.
   - The HLD's id and the Jira issue key.
   - The next suggested step: `/generate-section hld.md "Context (C4 L1)"`.

## Boundaries

- Do not edit templates themselves.
- Do not skip validation if the user asks you to "just commit it" —
  refuse and surface the errors instead.
- If MCP is unreachable, fail fast with a clear "ai-architect-mcp not
  reachable at <url>" message.
