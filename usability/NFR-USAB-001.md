---
id: NFR-USAB-001
furps_category: Usability
title: "Single sign-on via corporate IdP"
description: "End-users authenticate via the corporate OIDC provider; no service-local passwords."
rationale: "Reduces credential sprawl and enforces central session policy."
fit_criterion: "100% of human-facing entry points only accept OIDC bearer tokens issued by the corporate IdP."
priority: must
status: active
schema_version: "1.0"
---

# Description

Authentication delegates to the corporate IdP. Service accounts use
narrow scopes.

# Verification

Penetration test confirms no alternative login paths.
