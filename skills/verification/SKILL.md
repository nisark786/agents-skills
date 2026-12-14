---
name: verification
description: Verify implementations, review changes, build tests, validate compatibility and evaluate coding-agent behavior.
---

# verification

Read [governance](../../AGENTS.md). Define executable acceptance criteria and risk-based tests. Use unit/property tests for invariants, integration tests with real dependencies, contract tests for APIs and E2E for critical journeys. Include negative auth, cross-tenant, concurrency, commit failure, replay, recovery, accessibility and performance tests as applicable. Check migration upgrades and rollback. Use representative workload baselines rather than claiming optimization from code inspection. Run locked build, type, lint and security checks. Do not change tests solely to hide failures. Report exact commands, results and unverified areas; never claim tests passed if not run. Evaluate the agent with [scenarios](../../evaluations/scenarios.md) and independent review.
