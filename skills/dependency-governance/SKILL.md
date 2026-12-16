---
name: dependency-governance
description: "Select, upgrade, replace or audit dependencies, runtimes and lockfiles. Don't use for routine edits with no package or runtime changes."
---

# dependency-governance

## Activation
Select, upgrade, replace or audit dependencies, runtimes and lockfiles. Don't use for routine edits with no package or runtime changes.

## Inspect first
Follow the [persistent rules](../../AGENTS.md). Inventory manifests, resolved versions, peer constraints, package managers, platform targets, install scripts, licenses and support windows.

## Decision tree
Existing package meets the need → reuse. New dependency → compare built-in option and maintenance cost. Advisory → establish affected range, reachability and patched channel.

## Workflow
1. Verify publisher, changelog, license policy and transitive impact. Prefer a supported stable release compatible with the host.
2. Change the smallest coherent set. Generate locks with the real package manager, review integrity and unexpected registry or script changes.
3. Reinstall from locks in a clean environment. Run advisory checks, types, tests, build and migration smoke checks. Record rollback pair of manifest and lock.

## Mandatory rules
Use authoritative version evidence and review security findings separately from test results.

## Prohibited behaviors
Do not handcraft hashes, force incompatible peers, suppress advisories silently or apply a blanket major upgrade.

## Conditional references
- [Compatibility matrix](../../docs/compatibility-policy.md) for runtime evidence.
- [Technology radar](../../docs/technology-radar.md) for adoption decisions.

## Verification gates
Verify clean install, unchanged regeneration and supported target runtime. Report advisory scan date, unresolved risks, license review and rollback.

## Completion criteria
Give the decision, affected paths, observed evidence, unexecuted checks and residual risk. Respect read-only scope.
