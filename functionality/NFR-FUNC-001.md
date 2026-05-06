---
id: NFR-FUNC-001
furps_category: Functionality
title: "Idempotent write APIs"
description: "All public mutation endpoints accept and honour an Idempotency-Key header."
rationale: "Clients must safely retry on transient failures without producing duplicate effects."
fit_criterion: "Two writes within 24 hours sharing the same Idempotency-Key produce one logical change."
priority: must
status: active
applies_to: ["service:*-api"]
schema_version: "1.0"
---

# Description

Public POST/PUT/PATCH endpoints accept `Idempotency-Key`. Replays return
the same outcome without re-invoking side effects.

# Verification

Integration tests submit identical key/payload pairs and assert a single
state change.
