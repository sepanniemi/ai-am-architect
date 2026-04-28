---
id: SOL-payments-HLD
title: "Payments — High-Level Design (C4 Context)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments
ea_links: []
nfrs:
  - NFR-PERF-014
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Context (C4 L1)

Payments accepts card and SEPA transactions for the storefront.

# Actors and External Systems

```plantuml
@startuml
!include <C4/C4_Context>
title Payments — Context
Person(buyer, "Buyer", "Storefront customer")
System(payments, "Payments", "Accepts and settles transactions")
System_Ext(psp, "PSP", "Card processor")
Rel(buyer, payments, "pays")
Rel(payments, psp, "authorizes via")
@enduml
```

# Quality Attributes (FURPS+)

NFR-PERF-014 applies — checkout p95 latency.

# Constraints

PCI-DSS scope.

# Assumptions

PSP latency stable < 150 ms p99.

# Open Questions

None at this stage.
