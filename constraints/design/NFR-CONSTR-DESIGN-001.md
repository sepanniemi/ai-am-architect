---
id: NFR-CDES-001
furps_category: Constraints
furps_subcategory: Design
title: "Stateless services where feasible"
description: "Default to stateless container services; document any state ownership in LLD."
rationale: "Reduces blast radius and simplifies horizontal scaling."
fit_criterion: "Every container labelled stateful in LLD includes an explicit replication / DR strategy."
priority: must
status: active
schema_version: "1.0"
---

# Description

State is the exception, not the default.

# Verification

LLD review confirms each stateful container declares strategy.
