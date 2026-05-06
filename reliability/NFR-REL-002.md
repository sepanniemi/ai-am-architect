---
id: NFR-REL-002
furps_category: Reliability
furps_subcategory: Recovery
title: "RTO 30 min, RPO 5 min"
description: "Recoveries complete within 30 min of declared incident; data loss capped at 5 min."
rationale: "Customer-facing data must survive zonal failure."
fit_criterion: "Quarterly DR drill recovers Tier-1 services within 30m, replays within 5m of last commit."
priority: must
status: active
schema_version: "1.0"
---

# Description

Cross-zone replication and tested runbooks.

# Verification

Quarterly DR exercise; report with timing breakdown.
