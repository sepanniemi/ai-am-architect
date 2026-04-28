---
id: SOL-{{slug}}-LLD
title: "{{name}} — Low-Level Design (C4 Container)"
status: draft
owner: "{{owner}}"
solution_slug: "{{slug}}"
parent_hld: SOL-{{slug}}-HLD
ea_links: []
nfrs: []
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Containers (C4 L2)

Describe each runtime container (service, database, cache, etc.).

```plantuml
@startuml
!include <C4/C4_Container>
title {{name}} — Containers
@enduml
```

# Data Model

# Interfaces and Contracts

# Cross-Cutting Concerns

Auth, observability, rate limiting, retries, idempotency.

# Failure Modes

# Operational Concerns
