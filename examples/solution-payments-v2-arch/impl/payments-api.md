---
id: SOL-payments-v2-IMPL-payments-api
title: "payments-api — Component Design (C4 Component)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments-v2
container: payments-api
nfrs:
  - NFR-PERF-014
  - NFR-FUNC-001
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Components (C4 L3)

```plantuml
@startuml
!include <C4/C4_Component>
title payments-api — Components
Container(api, "payments-api"){
  Component(http, "HTTP layer", "Spring WebFlux", "Routing, validation")
  Component(idem, "Idempotency", "Spring + JDBC", "Dedup writes")
  Component(domain, "Domain", "Java", "Charge, refund, void")
  Component(repo, "Repository", "Hibernate", "DB access")
}
Rel(http, idem, "")
Rel(idem, domain, "")
Rel(domain, repo, "")
@enduml
```

# Sequence Diagrams

`POST /v2/checkout`: HTTP → Idempotency check → Domain.charge → Repo.persist
→ Event publish → 201 with PSP redirect.

# Data Structures

- `ChargeRequest { amount, currency, customer_id, instrument, idempotency_key }`
- `ChargeResult { transaction_id, status, redirect_url }`

# Algorithms and Logic

- Idempotency: lookup by hash; if same hash → return prior response;
  if different hash same key → 409.

# Test Strategy

- Contract tests against `/v2/checkout`.
- Idempotency tests assert single state change for repeated keys
  (`NFR-FUNC-001`).
- p95 budget enforced in load test (`NFR-PERF-014`).

# Dependencies

- payments-db, events topic, PSP REST client.
