---
id: SOL-{{slug}}-HLD
title: "{{name}} — High-Level Design (C4 Context)"
status: draft
owner: "{{owner}}"
solution_slug: "{{slug}}"
ea_links: []
nfrs: []
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Context (C4 L1)

Describe the solution at C4 Context level. State the business problem,
the users, and the position of this solution in the broader landscape.

# Actors and External Systems

List human actors and external systems. Use a PlantUML C4 Context
diagram. Replace the placeholder block below.

```plantuml
@startuml
!include <C4/C4_Context>
title {{name}} — Context
Person(user, "User", "")
System(sys, "{{name}}", "")
Rel(user, sys, "uses")
@enduml
```

# Quality Attributes (FURPS+)

Reference the NFR catalog by id (e.g. `NFR-PERF-014`). Add one row per
applicable NFR.

# Constraints

# Assumptions

# Open Questions
