---
id: SOL-payments-v2-ADR-001
title: "Use PostgreSQL for payments-db"
status: accepted
date: "2026-04-25"
deciders:
  - "Esa Sepänniemi"
supersedes: ""
superseded_by: ""
schema_version: "1.0"
---

# Context

Payments v2 needs strong consistency for transaction state and
idempotency keys; queries are mostly OLTP.

# Decision

Use PostgreSQL 16 as the system of record for `payments-db`.

# Consequences

- Easier ACID guarantees for idempotency.
- Operationally familiar for the platform team.
- Sharding is non-trivial — capacity headroom must be reviewed before
  Black Friday.

# Alternatives Considered

- DynamoDB: rejected — global secondary indexes complicate idempotency
  semantics for our access pattern.
- CockroachDB: rejected — operational immaturity in our stack.
