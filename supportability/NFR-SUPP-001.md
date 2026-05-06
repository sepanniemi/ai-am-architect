---
id: NFR-SUPP-001
furps_category: Supportability
title: "Structured logging with correlation ids"
description: "All services emit structured JSON logs carrying a correlation id propagated end-to-end."
rationale: "Cross-service debugging and trace-log correlation."
fit_criterion: "100% of error-level logs in production include a correlation_id field."
priority: must
status: active
schema_version: "1.0"
---

# Description

Logs use the corporate JSON schema; correlation propagated via W3C Trace Context.

# Verification

CI lint over recent log samples; grep ratio of correlation_id presence.
