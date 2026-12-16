---
name: debugging
description: "Investigate defects, performance regressions, failing tests and incidents using reproducible evidence. Don't use for greenfield design (architecture) or routine implementation without a defect."
---

# debugging

## Activation
Investigate defects, performance regressions, failing tests and incidents using reproducible evidence. Don't use for greenfield design (architecture) or routine implementation without a defect. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Record expected/actual behavior, environment, reproduction, recent changes and available logs. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Reproducible → isolate minimal failing case; intermittent → instrument bounded evidence; urgent incident → mitigate safely before root cause.

## Workflow
1. Rank falsifiable hypotheses and test one variable at a time.
2. Identify root cause and implement minimal compatible fix.
3. Add regression test and verify affected boundaries; document incident timeline if relevant.

## Application check
Record expected versus actual, smallest reproduction, environment, first failing boundary, hypothesis, disconfirming test, result and regression. Preserve a failing case before patching when feasible.

## Mandatory rules
Protect sensitive data and preserve evidence; distinguish mitigation from root-cause fix.

## Prohibited behaviors
Do not guess, make broad speculative rewrites or silence symptoms without explanation.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [performance.md](../../backend/performance.md) — API bottlenecks.
- [performance-optimization.md](../../frontend/performance-optimization.md) — UI bottlenecks.
- [error-handling.md](../../backend/error-handling.md) — server errors.
- [error-handling.md](../../frontend/error-handling.md) — client errors.

## Verification gates
Demonstrate reproduction before and successful regression after, or explicitly state missing evidence.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
