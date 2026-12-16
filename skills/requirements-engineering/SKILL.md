---
name: requirements-engineering
description: "Clarify product requirements, acceptance criteria, domain rules and non-functional constraints before consequential work. Don't use for trivial unambiguous fixes (appropriate implementation skill)."
---

# requirements-engineering

## Activation
Clarify product requirements, acceptance criteria, domain rules and non-functional constraints before consequential work. Don't use for trivial unambiguous fixes (appropriate implementation skill). If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read user request, existing behavior, stakeholders, constraints and current acceptance tests. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Known requirements → proceed; material unresolved risk → ask targeted question; reversible minor assumption → document and proceed.

## Workflow
1. Define actors, journeys, scope/non-scope, invariants, failure states and permission matrix.
2. Translate quality requirements to measurable targets and concrete acceptance examples.
3. Trace criteria to tests and agree unresolved tradeoffs where necessary.

## Application check
Translate each ambiguous term into one concrete example, one counterexample and an observable acceptance criterion. Separate reversible implementation defaults from stakeholder decisions. Avoid asking for information already present in code or contracts.

## Mandatory rules
Preserve user constraints and distinguish facts from assumptions.

## Prohibited behaviors
Do not invent requirements, ask redundant questions or gold-plate.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [api-contract.md](../../docs/api-contract.md) — if interface requirements are involved.

## Verification gates
Check each acceptance criterion is testable and scope is explicit.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
