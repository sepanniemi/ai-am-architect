---
id: NFR-REL-001
furps_category: Reliability
furps_subcategory: Availability
title: "Tier-1 availability 99.9%"
description: "Tier-1 services maintain 99.9% rolling 30-day availability."
rationale: "SLA commitment to enterprise customers."
fit_criterion: "Synthetic probes hit each Tier-1 endpoint every 60s; <= 43m downtime per 30 days."
priority: must
status: active
applies_to: ["tier:1"]
schema_version: "1.0"
---

# Description

Tier-1 SLO. Error budget is 0.1% per 30-day window.

# Verification

Probes report SLO burn to the SRE dashboard. Burn-rate alerts on 1h and 6h windows.
