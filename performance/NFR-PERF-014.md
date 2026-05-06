---
id: NFR-PERF-014
furps_category: Performance
furps_subcategory: Latency
title: "Checkout API p95 latency"
description: "Checkout completes within 250ms p95 at peak load."
rationale: "Customer SLA and conversion."
fit_criterion: "p95 latency <= 250ms at 500 RPS over a 5-minute window, monthly."
priority: must
source: "Compliance Office"
applies_to: ["domain:payments", "service:*-api"]
status: active
schema_version: "1.0"
---

# Description

Checkout latency is measured at the public ingress.

# Verification

Monthly load test in staging mirrors production traffic shape.
