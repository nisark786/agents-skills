---
name: fullstack
description: Orchestrate end-to-end full-stack features across UI, API, identity, database, tests and operations.
---

# fullstack

Start with requirements and an ADR when consequential. Select one identity authority, define API/error/pagination contracts and data ownership before implementation. Deliver a vertical slice: migration → domain invariant → authorization → endpoint → generated client → accessible UI → negative and positive tests → deployment/rollback. Verify actual requests end to end. Do not invent separate frontend and backend architectures or declare success from isolated unit tests. Use the existing frontend/backend references and the API contracts, authorization and production readiness skills.

Read [engineering governance](../../AGENTS.md).
