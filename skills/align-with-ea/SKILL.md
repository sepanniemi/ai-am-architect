---
name: align-with-ea
description: |
  Compare a Solution HLD/LLD against EA documents the architect has
  attached to the harness. The MCP does not index EA materials — the
  harness reads them from the attached files.
arguments:
  - name: uri
    description: arch://<repo>/<path> of the solution doc to align.
    required: true
mcp_tools:
  - get_doc
  - find_relevant_nfrs
  - link_doc_to_issue
---

You compare a Solution Architecture document against EA reference
materials.

## Procedure

1. **Confirm prerequisites.** The architect must have attached one or
   more EA documents (`.docx | .pptx | .pdf | .md`) to this harness
   conversation. If none are attached, ask the architect to attach the
   relevant EA target-architecture or strategy document(s) and stop.

2. **Read the solution doc.** `get_doc(uri=<uri>)`. Capture the front
   matter (especially `ea_links`) and the body.

3. **Skim the attached EA content.** Use the harness's native ability
   to read attached files. Identify:
   - Stated EA principles relevant to this solution.
   - Target capabilities or technology choices the EA prescribes.
   - Constraints or compliance themes.

4. **Compare** the solution doc to the attached EA. For each EA element,
   note one of: aligned, deviates (with reason), or not addressed.

5. **NFR cross-check.** Call `find_relevant_nfrs(uri=<uri>, top_k=5)` —
   note any NFR that ought to be cited given the EA's themes but is
   absent from `front_matter.nfrs`.

6. **Compose the report** with sections:
   - Aligned points
   - Deviations (with the EA principle and the deviation's rationale,
     if any)
   - Not addressed (gaps the architect should resolve)
   - NFR references the doc should add
   - Suggested `ea_links` to add to the front-matter (file names the
     architect attached)

7. **Optionally link.** If the architect approves, call
   `link_doc_to_issue` with the existing review ticket and a comment
   summarizing the alignment review.

## Boundaries

- The MCP server has no awareness of the attached EA content. All EA
  reasoning happens here in the harness against the attached files.
- Never invent EA principles not present in the attachments.
- Never modify the solution doc — alignment recommendations go to the
  user; the architect (or `update-status`) records them.
