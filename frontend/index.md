# Frontend Skill Set — Index

React + Next.js 16 App Router production skill set. Skills provide defaults and examples, subordinate to security invariants, project requirements and version-verified documentation.

## Stack
Next.js 16 · Supported TypeScript (strict) · Tailwind CSS v4 · shadcn/ui · Zustand v5 · TanStack Query v5 · React Hook Form + Zod v4 · compatible Vitest + Playwright · project-selected identity authority · pnpm

---

## Skills

### Foundation
| File | What it covers |
|------|---------------|
| [setup.md](./setup.md) | Project scaffold from zero — 12 ordered steps with checkpoints, TypeScript config, ESLint, Prettier, Husky, shadcn, folder structure, API client, Vitest |
| [component-patterns.md](./component-patterns.md) | 4-tier component architecture, CVA variants, compound components, React 19 patterns (useEffectEvent, Activity, ViewTransition), React Compiler, accessibility, performance |
| [state-management.md](./state-management.md) | State decision tree, useState/useReducer, React Context, Zustand v5 (selectors, persist, devtools), TanStack Query, URL state, React Hook Form |
| [design-system.md](./design-system.md) | Tailwind v4 CSS-first @theme config, typography, semantic colour tokens, spacing/layout, dark mode, CVA variants, icons, animation |

### Data & API
| File | What it covers |
|------|---------------|
| [api-integration.md](./api-integration.md) | Axios client, explicit session contract, ApiError class, query key factories, pagination, file uploads, MSW v3 mocking, retry logic |
| [data-fetching-patterns.md](./data-fetching-patterns.md) | 'use cache' directive, cacheTag/revalidateTag, parallel fetches, Suspense streaming, TanStack Query prefetch/hydrate, revalidation strategies |
| [server-actions.md](./server-actions.md) | ActionResult pattern, useActionState, useFormStatus, useOptimistic, file uploads, progressive enhancement, security rules, redirect() placement |
| [forms-validation.md](./forms-validation.md) | Zod v4 schema design, React Hook Form, every field type, field arrays, multi-step forms, async validation, server error mapping |
| [data-tables.md](./data-tables.md) | TanStack Table v8, server-side sort/filter/pagination, skeleton loading, row selection, CSV export, aria-sort accessibility |
| [realtime-patterns.md](./realtime-patterns.md) | Decision tree (polling → SSE → WebSocket), TanStack Query polling, SSE route handler, subscription-scoped socket lifecycle, optimistic updates |

### UI & Experience
| File | What it covers |
|------|---------------|
| [routing-navigation.md](./routing-navigation.md) | App Router, Proxy optimistic routing boundary, loading/error states, dynamic routes, parallel/intercepting routes, 'use cache', updateTag, root params |
| [performance-optimization.md](./performance-optimization.md) | Web Vitals targets, React Compiler, Turbopack, cacheComponents, View Transitions, next/image, next/font, virtualization, CLS/INP fixes |
| [accessibility.md](./accessibility.md) | WCAG 2.2 AA, semantic HTML, ARIA rules, keyboard navigation, focus management, live regions, colour/contrast, motion, axe testing |
| [error-handling.md](./error-handling.md) | Error classification, ApiError, catchError(), React error boundaries, TanStack Query errors, ActionResult, useOffline(), recovery patterns |

### Auth, Testing & Tooling
| File | What it covers |
|------|---------------|
| [authentication-patterns.md](./authentication-patterns.md) | Better Auth setup, token storage strategy, proxy.ts middleware, server session, RBAC, Can component, custom JWT option, security checklist |
| [testing-patterns.md](./testing-patterns.md) | Testing pyramid, unit/hook/component/integration tests, MSW v3, Vitest v5, Playwright E2E, version-verified navigation tests |
| [storybook.md](./storybook.md) | Storybook 8, story anatomy, interaction tests (play), MSW per-story handlers, accessibility stories, Chromatic CI |
| [analytics-monitoring.md](./analytics-monitoring.md) | Sentry controls, event allowlists, PostHog analytics + feature flags, Web Vitals reporting, /api/ready, consent-respecting telemetry proxy |

### Features & Integrations
| File | What it covers |
|------|---------------|
| [file-storage.md](./file-storage.md) | Presigned URL flow, upload progress UI, magic byte validation, image crop, Vercel Blob/S3/R2, delete pattern |
| [search-patterns.md](./search-patterns.md) | Algolia setup, indexing via Server Actions, debounced search, URL-synced facets, result highlighting, SSR first results |
| [drag-and-drop.md](./drag-and-drop.md) | dnd-kit sortable list, kanban board, DragOverlay, OS file drop zone, keyboard accessibility, Server Action persist |
| [payment-integration.md](./payment-integration.md) | Stripe hosted checkout, Elements embed, Payment Intent, webhooks (signature verification, all events), subscription status, customer portal |

### Infrastructure
| File | What it covers |
|------|---------------|
| [deployment-ci.md](./deployment-ci.md) | GitHub Actions CI, bundle size limits, Lighthouse CI, Vercel, Docker multi-stage, secrets management, semantic-release, rollback |
| [monorepo-setup.md](./monorepo-setup.md) | pnpm workspaces, Turborepo, shared @repo/ui + @repo/config + @repo/types packages, shared tsconfig/ESLint, build pipeline |
| [internationalisation.md](./internationalisation.md) | next-intl, locale routing, proxy.ts middleware, translation namespaces, ICU plurals, RTL support, type-safe t() keys |

---

## How to use these skills

Each reference is on-demand guidance subordinate to the persistent rules. When starting a task:

1. Identify which skill(s) apply
2. Load the relevant skill(s) into context
3. Apply [engineering governance](../AGENTS.md); select relevant patterns, verify versions and document justified deviations

### Skill dependencies

| Working on | Also read |
|------------|-----------|
| Any component | `component-patterns.md` + `design-system.md` |
| Server data fetching | `data-fetching-patterns.md` + `routing-navigation.md` |
| Client data fetching | `api-integration.md` + `state-management.md` |
| A form | `forms-validation.md` + `server-actions.md` + `accessibility.md` |
| A Server Action | `server-actions.md` + `error-handling.md` |
| A data table | `data-tables.md` + `api-integration.md` |
| Real-time feature | `realtime-patterns.md` + `state-management.md` |
| A new route | `routing-navigation.md` + `authentication-patterns.md` |
| Performance issue | `performance-optimization.md` + `data-fetching-patterns.md` |
| Error state | `error-handling.md` + `api-integration.md` |
| File uploads | `file-storage.md` + `server-actions.md` |
| Search | `search-patterns.md` + `api-integration.md` |
| Drag and drop | `drag-and-drop.md` + `accessibility.md` |
| Payments | `payment-integration.md` + `error-handling.md` |
| Deployment | `deployment-ci.md` + `analytics-monitoring.md` |
| Monorepo | `monorepo-setup.md` + `setup.md` |
| Multi-language | `internationalisation.md` + `routing-navigation.md` |

---

## Checklist reference

Use the relevant verification sections before marking work complete:

- `setup.md` — `pnpm validate` passes
- `component-patterns.md` — Component creation checklist
- `state-management.md` — State architecture checklist
- `api-integration.md` — API integration checklist
- `data-fetching-patterns.md` — Fetching checklist
- `server-actions.md` — Server Action checklist
- `forms-validation.md` — Forms checklist
- `data-tables.md` — Table checklist
- `realtime-patterns.md` — Real-time checklist
- `testing-patterns.md` — Testing checklist
- `routing-navigation.md` — Routing checklist
- `performance-optimization.md` — Performance checklist
- `accessibility.md` — Accessibility checklist
- `authentication-patterns.md` — Security checklist
- `error-handling.md` — Error handling checklist
- `design-system.md` — Design system checklist
- `deployment-ci.md` — Deployment checklist
- `monorepo-setup.md` — Monorepo checklist
- `internationalisation.md` — i18n checklist
- `storybook.md` — Storybook checklist
- `analytics-monitoring.md` — Observability checklist
- `file-storage.md` — File storage checklist
- `search-patterns.md` — Search checklist
- `drag-and-drop.md` — Drag and drop checklist
- `payment-integration.md` — Payment checklist
