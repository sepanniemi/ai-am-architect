---
id: SOL-payments-LLD
title: Payments LLD
status: draft
parent_hld: SOL-payments-HLD
---

# Containers (C4 L2)

Payments-api and payments-worker run on Kubernetes with retry policy.

# Failure Modes

PSP timeout: retry with exponential backoff.
