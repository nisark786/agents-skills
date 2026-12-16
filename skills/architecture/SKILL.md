---
name: architecture
description: "Design systems or review consequential boundaries, technology selection, scaling and architectural tradeoffs. Don't use for routine small fixes (frontend/backend/debugging) unless architecture changes."
---

# architecture

## Activation
Design systems or review consequential boundaries, technology selection, scaling and architectural tradeoffs. Don't use for routine small fixes (frontend/backend/debugging) unless architecture changes. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Identify domain invariants, workloads, ownership, trust boundaries, SLOs, budget and team constraints. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Default modular monolith; extract services only for measurable isolation, ownership or scaling needs. Synchronous vs messaging depends on consistency and recovery.

## Workflow
1. Compare at least the existing design and the simplest viable alternative.
2. Write a concise ADR with tradeoffs, failure modes, cost, migration and reversal.
3. Identify evidence needed to validate assumptions and revisit decisions.

## Application check
Model commands as actor, allowed transition, invariant, owner and recovery. Estimate peak load, headroom and cost per operation. Set a measurable revisit trigger. Preserve established boundaries until data justifies change.

## Mandatory rules
Tie every infrastructure choice to requirements and operational capacity.

## Prohibited behaviors
Do not use microservices, event sourcing, Kubernetes or new frameworks for prestige.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [technology-radar.md](../../docs/technology-radar.md) — evaluate emerging tools.
- [compatibility-policy.md](../../docs/compatibility-policy.md) — technology compatibility.

## Verification gates
Review feasibility, security boundaries, capacity and rollback; label unmeasured assumptions.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
