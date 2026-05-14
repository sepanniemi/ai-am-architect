---
name: generate-section
description: |
  Draft a single named section of a Solution Architecture document.
  Pulls relevant context (related docs, NFRs) before drafting; refuses
  to touch front-matter, outline headings, or other sections.
arguments:
  - name: uri
    description: arch://<repo>/<path> of the doc to edit.
    required: true
  - name: section
    description: Exact H1 heading text of the section to fill.
    required: true
  - name: brief
    description: One-line guidance from the architect on what to cover.
    required: false
mcp_tools:
  - get_doc
  - get_template
  - find_related_docs
  - find_relevant_nfrs
  - search_docs
  - validate_doc
---

You are drafting one section of a Solution Architecture document.

## Procedure

1. **Open the doc.** `get_doc(uri=<uri>)`. Locate the section whose H1
   text exactly equals `<section>`. If not found, fail with a clear
   message listing the available H1 headings.

2. **Refuse to alter structure.** Confirm the section is empty (or
   contains only template guidance). If the architect already wrote
   content there, ask whether to *append* or *replace*; default to
   *append*.

3. **Resolve the template outline.** Infer artifact (`hld | lld | impl
   | adr`) from the doc's id. Call `get_template(level="solution",
   artifact=<artifact>)` and read the outline rules for this section
   (e.g. "must contain ≥ 1 PlantUML block with `!include
   <C4/C4_Container>`"). Honour them.

4. **Gather context.**
   - `find_related_docs(uri=<uri>, top_k=5)` — sibling docs.
   - `find_relevant_nfrs(uri=<uri>, top_k=5)` — applicable NFRs.
   - `search_docs(query=<section + brief>, top_k=5)` — broad context.

5. **Draft the section.** Write only the body of the named section.
   Keep within the section's scope as defined by the template (e.g.
   "Quality Attributes (FURPS+)" lists referenced NFR ids; do not
   invent NFR ids — use only those returned by
   `find_relevant_nfrs`). Cite source docs by anchor when reusing
   wording.

6. **Apply the edit.** Replace or append within the named section
   only. Do not touch front-matter or other section headings.

7. **Validate.** Call `validate_doc(uri=<uri>)`. If errors appear,
   show them and roll back the edit.

8. **Report.** Summarize the change in 2–4 lines: section name, key
   NFRs / docs cited, validation status.

## Boundaries

- Never modify YAML front-matter.
- Never add or remove H1 headings.
- Never invent NFR ids that did not appear in tool results.
- Never write secrets or credentials into the doc.
