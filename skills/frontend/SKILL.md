---
name: frontend
description: "Implement, review or debug React, Next.js or TypeScript UI, rendering, state, forms and accessibility. Don't use for backend-only changes without UI impact (backend); use fullstack for cross-layer delivery."
---

# frontend

## Activation
Implement, review or debug React, Next.js or TypeScript UI, rendering, state, forms and accessibility. Don't use for backend-only changes without UI impact (backend); use fullstack for cross-layer delivery. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read package locks, router mode, component boundaries, design tokens, state ownership, API contracts and existing tests. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Local interaction → component state; URL-shareable state → router; remote data → framework/query cache; genuinely shared client state → scoped store. Prefer server rendering when appropriate; client boundaries for browser APIs and interaction.

## Workflow
1. Choose render/state ownership and define accessible loading, empty, error and success states.
2. Implement the smallest compatible component and data boundary; use existing tokens, typed contracts and runtime validation.
3. Verify authorization at server boundaries, cache isolation, keyboard navigation and responsive behavior.

## Application check
Select dependencies by demonstrated need. Inspect cache configuration before choosing directives. Prefer a server read, a URL for shareable filters and local state for interactions. Verify ref, focus and stale response behavior after mutation.

## Mandatory rules
Keep credentials out of browser persistence; treat UI permission checks as UX only; use WCAG 2.2 AA as the recommended baseline.

## Prohibited behaviors
Do not add global stores for local state, duplicate server state, force compiler upgrades or use unsafe HTML.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [setup.md](../../frontend/setup.md) — new scaffold only.
- [component-patterns.md](../../frontend/component-patterns.md) — component composition.
- [design-system.md](../../frontend/design-system.md) — visual system.
- [state-management.md](../../frontend/state-management.md) — state ownership and hydration.
- [data-fetching-patterns.md](../../frontend/data-fetching-patterns.md) — rendering/cache decisions.
- [api-integration.md](../../frontend/api-integration.md) — HTTP clients.
- [authentication-patterns.md](../../frontend/authentication-patterns.md) — identity integration.
- [routing-navigation.md](../../frontend/routing-navigation.md) — routing.
- [forms-validation.md](../../frontend/forms-validation.md) — forms.
- [server-actions.md](../../frontend/server-actions.md) — mutations.
- [accessibility.md](../../frontend/accessibility.md) — interactive UX.
- [performance-optimization.md](../../frontend/performance-optimization.md) — measured bottlenecks.
- [testing-patterns.md](../../frontend/testing-patterns.md) — tests.
- [data-tables.md](../../frontend/data-tables.md) — tabular UI.
- [error-handling.md](../../frontend/error-handling.md) — failure UX.
- [realtime-patterns.md](../../frontend/realtime-patterns.md) — live updates.
- [file-storage.md](../../frontend/file-storage.md) — uploads.
- [search-patterns.md](../../frontend/search-patterns.md) — search.
- [payment-integration.md](../../frontend/payment-integration.md) — billing UI.
- [drag-and-drop.md](../../frontend/drag-and-drop.md) — drag interactions.
- [internationalisation.md](../../frontend/internationalisation.md) — localization.
- [storybook.md](../../frontend/storybook.md) — component documentation.
- [analytics-monitoring.md](../../frontend/analytics-monitoring.md) — telemetry.
- [deployment-ci.md](../../frontend/deployment-ci.md) — frontend release.
- [monorepo-setup.md](../../frontend/monorepo-setup.md) — workspace packages.

## Verification gates
Run relevant typecheck, lint, component tests and build; test affected keyboard flows and measure performance when claimed.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
