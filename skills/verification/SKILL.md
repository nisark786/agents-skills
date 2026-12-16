---
name: verification
description: "Plan or execute tests, compatibility checks and evidence-based completion for implementation changes. Don't use to replace feature implementation; use code-review for independent diff review."
---

# verification

## Activation
Plan or execute tests, compatibility checks and evidence-based completion for implementation changes. Don't use to replace feature implementation; use code-review for independent diff review. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Identify changed behavior, project test commands, risk, acceptance criteria and available environments. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Unit tests for local invariants; real integration for boundaries; E2E for critical journeys; load/security tests for material risks.

## Workflow
1. Map acceptance criteria to positive and negative tests.
2. Execute relevant existing and new checks; inspect failures, fix root causes and rerun.
3. Report exact commands, results, coverage limitations and residual risk.

## Application check
For every changed invariant record acceptance case, independent oracle, command, observed result and limitation. Include one failure path per consequential boundary. Keep static, integration, browser and live agent evidence separate.

## Mandatory rules
Never fabricate results; tests must exercise intended behavior, not merely implementation details.

## Prohibited behaviors
Do not delete failing tests to hide regressions or treat lint as integration evidence.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [testing-patterns.md](../../frontend/testing-patterns.md) — UI tests.
- [testing-patterns.md](../../backend/testing-patterns.md) — API and database tests.
- [compatibility-policy.md](../../docs/compatibility-policy.md) — version evidence.
- [scenarios.md](../../evaluations/scenarios.md) — agent evaluation only.

## Verification gates
Completion requires observed passing relevant checks or explicit unverified status with reason.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
