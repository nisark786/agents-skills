---
name: code-review
description: "Review diffs or architecture for correctness, security, maintainability, performance and verification evidence. Don't use as a substitute for implementation; use debugging to investigate a specific failure."
---

# code-review

## Activation
Review diffs or architecture for correctness, security, maintainability, performance and verification evidence. Don't use as a substitute for implementation; use debugging to investigate a specific failure. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read requirements, diff, surrounding callers, contracts, tests and project instructions. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Confirmed defect → severity and location; hypothesis → label uncertainty and request evidence; style preference → omit unless consequential.

## Workflow
1. Check invariants, authorization, validation, concurrency, transactions, cancellation, migration and error handling.
2. Check maintainability, accessibility, operational visibility and test adequacy proportional to risk.
3. Return prioritized findings with file/line, impact, reproduction and actionable correction.

## Application check
Prioritize by demonstrated impact and likelihood. Block demonstrated data loss, isolation failures and incompatible critical paths. Separate unverified risks from defects. Compare the base behavior and identify the missing regression check.

## Mandatory rules
Distinguish verified findings from hypotheses; report critical blockers explicitly.

## Prohibited behaviors
Do not approve unverified critical paths, fabricate tests or create style-only churn.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [api-contract.md](../../docs/api-contract.md) — cross-layer contract changes.
- [compatibility-policy.md](../../docs/compatibility-policy.md) — dependency changes.

## Verification gates
Review related call sites and tests; summarize residual risk and whether review was read-only.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
