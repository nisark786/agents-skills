---
name: production-readiness
description: "Review release readiness, deployment safety, rollback, observability and operational evidence. Don't use for routine local edits without release intent (verification); do not deploy just because this skill activates."
---

# production-readiness

## Activation
Review release readiness, deployment safety, rollback, observability and operational evidence. Don't use for routine local edits without release intent (verification); do not deploy just because this skill activates. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read release scope, environments, CI results, migrations, dependencies, SLOs and approval policy. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Critical gate fails → block release; noncritical risk → document owner/acceptance; deploy only with authorization.

## Workflow
1. Review security, locked builds, migration compatibility, integration tests and artifact provenance.
2. Verify readiness, graceful drain, observability, capacity and recovery/rollback plan.
3. Report release decision and evidence; request explicit authorization for deployment.

## Application check
Record immutable artifact, infrastructure/config diff, migration order, alert owner, rollout cohorts and abort thresholds. Verify rollback compatibility before traffic. Stop release on missing critical evidence. Distinguish a recommendation from permission to deploy.

## Mandatory rules
Never certify production readiness solely from structural CI.

## Prohibited behaviors
Do not deploy, merge or perform irreversible changes without appropriate authorization.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [deployment.md](../../backend/deployment.md) — backend release.
- [deployment-ci.md](../../frontend/deployment-ci.md) — frontend release.
- [compatibility-policy.md](../../docs/compatibility-policy.md) — dependency evidence.

## Verification gates
Record gates passed, failed or unverified; distinguish release recommendation from execution.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
