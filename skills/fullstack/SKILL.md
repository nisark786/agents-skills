---
name: fullstack
description: "Deliver features crossing UI, API, identity, persistence or deployment boundaries; create integrated applications. Don't use for isolated UI (frontend) or isolated backend work (backend) unless contracts change."
---

# fullstack

## Activation
Deliver features crossing UI, API, identity, persistence or deployment boundaries; create integrated applications. Don't use for isolated UI (frontend) or isolated backend work (backend) unless contracts change. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Inspect both stacks, deployment topology, existing API schema, identity authority and acceptance criteria. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Existing contract → preserve or version it; new contract → define backend schema and generated client first. Choose smallest vertical slice, not disconnected horizontal layers.

## Workflow
1. Activate requirements-engineering and architecture only when scope warrants; choose one identity authority.
2. Specify contract, migration and permission invariants before coding.
3. Implement a vertical slice from persistence through service/API to typed UI; verify real requests.
4. Review deployment compatibility and rollback using production-readiness for release work.

## Application check
When FastAPI owns a domain, Next.js uses the typed service contract. Never bypass it with a second database writer. Map each changed boundary to the relevant specialist and prove an authorized write, denial, failed commit and fresh read when applicable.

## Mandatory rules
Maintain one contract and authorization model; verify both sides together.

## Prohibited behaviors
Do not generate independent incompatible stacks, duplicate identity systems or declare success from isolated tests.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [api-contract.md](../../docs/api-contract.md) — shared API and error conventions.
- [Vertical slice](../../docs/vertical-slice.md) — ownership, dispatch and acceptance paths. Load frontend or backend separately only for affected code.
- [compatibility-policy.md](../../docs/compatibility-policy.md) — version changes.

## Verification gates
Run relevant backend and frontend checks, contract tests and end-to-end feature verification.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
