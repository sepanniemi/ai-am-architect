---
id: SOL-payments-v2-HLD
title: "Payments v2 — High-Level Design (C4 Context)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments-v2
ea_links: []
nfrs:
  - NFR-PERF-014
  - NFR-FUNC-001
  - NFR-REL-001
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Context (C4 L1)

Payments v2 replaces the legacy storefront checkout. It accepts card
and SEPA transactions, settles via the corporate PSP, and emits
events for downstream order, ledger, and analytics consumers.

# Actors and External Systems

```plantuml
@startuml
!include <C4/C4_Context>
title Payments v2 — Context
Person(buyer, "Buyer", "Storefront customer")
System(payments, "Payments v2", "Authorize, capture, settle")
System_Ext(psp, "PSP", "Card processor")
System_Ext(ledger, "Ledger", "Double-entry accounting")
Rel(buyer, payments, "pays at checkout")
Rel(payments, psp, "authorize / capture")
Rel(payments, ledger, "post journal entries")
@enduml
```

# Quality Attributes (FURPS+)

- `NFR-PERF-014` — checkout p95 latency 250ms.
- `NFR-FUNC-001` — idempotent write APIs.
- `NFR-REL-001` — Tier-1 99.9% availability.

# Constraints

- PCI-DSS scope; cardholder data must not leave the PCI segment.

# Assumptions

- PSP latency stable < 150 ms p99.
- Existing IAM and audit pipelines are reusable.

# Open Questions

- Multi-region active-active vs active-passive (DR window).
