---
id: NFR-PERF-022
furps_category: Performance
furps_subcategory: Throughput
title: "Order ingestion sustained 1000 orders/min"
description: "The order ingestion path sustains 1000 orders/min for 60 minutes without backlog growth."
rationale: "Holiday peak."
fit_criterion: "Queue depth at the end of the test is <= depth at the start +/- 5%."
priority: should
status: active
schema_version: "1.0"
---

# Description

Ingestion is autoscaled; consumer lag is the SLI.

# Verification

Annual peak-test in staging.
