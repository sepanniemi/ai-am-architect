---
id: NFR-FUNC-002
furps_category: Functionality
title: "Audit log for all state changes"
description: "Every mutation produces a structured audit row capturing actor, target, action, and correlation id."
rationale: "Required for forensic review and compliance."
fit_criterion: "100% of write operations measured over a 24h window emit an audit row."
priority: must
status: active
schema_version: "1.0"
---

# Description

Mutations are paired with audit rows pushed to the corporate SIEM.

# Verification

Daily reconciliation job compares mutation counts vs audit-row counts;
deviation > 0.1% pages on-call.
