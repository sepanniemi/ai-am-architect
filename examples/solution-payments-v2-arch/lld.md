---
id: SOL-payments-v2-LLD
title: "Payments v2 — Low-Level Design (C4 Container)"
status: draft
owner: "Esa Sepänniemi"
solution_slug: payments-v2
parent_hld: SOL-payments-v2-HLD
nfrs:
  - NFR-PERF-014
  - NFR-FUNC-001
  - NFR-REL-001
  - NFR-REL-002
issues:
  epic: ""
  reviews: []
  requirements: []
schema_version: "1.0"
---

# Containers (C4 L2)

```plantuml
@startuml
!include <C4/C4_Container>
title Payments v2 — Containers
System_Boundary(b, "Payments v2") {
  Container(api, "payments-api", "Java 21, Spring Boot", "Public REST")
  Container(worker, "payments-worker", "Java 21", "Async settlement, retries")
  ContainerDb(store, "payments-db", "PostgreSQL 16", "Transactions, idempotency keys")
  ContainerQueue(events, "events", "Kafka", "Ordered domain events")
}
System_Ext(psp, "PSP")
System_Ext(ledger, "Ledger")

Rel(api, store, "reads/writes")
Rel(api, events, "produces")
Rel(worker, psp, "calls")
Rel(worker, store, "reads/updates")
Rel(events, ledger, "consumed by")
@enduml
```

# Data Model

- `transactions(id, idempotency_key, status, amount, currency, …)`.
- `idempotency_keys(key, hash, response, expires_at)`.
- Eventual consistency between `payments-db` and the events topic.

# Interfaces and Contracts

- REST: `/v2/checkout`, `/v2/refund`. All POST endpoints require
  `Idempotency-Key` per `NFR-FUNC-001`.
- Events: `payments.authorized`, `payments.captured`, `payments.refunded`.

# Cross-Cutting Concerns

- AuthN: corporate OIDC, audience `payments-v2`.
- Observability: structured JSON logs with `correlation_id`
  (`NFR-SUPP-001`).

# Failure Modes

- PSP timeout → exponential backoff; surface 503 with retry-after.
- DB partition unavailable → degraded mode, queue captures.

# Operational Concerns

- Deploy: blue/green via Argo Rollouts.
- DR: cross-zone replication, RTO 30m / RPO 5m (`NFR-REL-002`).
