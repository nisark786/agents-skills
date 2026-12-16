# Analytics & Monitoring

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

## Stack
- Sentry — error tracking + performance monitoring + session replay
- PostHog — product analytics + feature flags
- `useReportWebVitals` — Core Web Vitals reporting
- `/api/health` — health check endpoint for uptime monitoring

---

## Part 1 — Sentry setup

```bash
pnpm add @sentry/nextjs
pnpm dlx @sentry/wizard@latest -i nextjs
```

```ts
// sentry.client.config.ts
import * as Sentry from '@sentry/nextjs'

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,
  environment: process.env.NEXT_PUBLIC_ENV,
  tracesSampleRate: process.env.NEXT_PUBLIC_ENV === 'production' ? 0.1 : 1.0,
  replaysSessionSampleRate: 0.1,
  replaysOnErrorSampleRate: 1.0,
  integrations: [Sentry.replayIntegration()],
  beforeSend(event) {
    if (event.user) {
      delete event.user.email
      delete event.user.ip_address
    }
    return event
  },
})
```

```ts
// sentry.server.config.ts
import * as Sentry from '@sentry/nextjs'

Sentry.init({
  dsn: process.env.SENTRY_DSN,
  environment: process.env.NODE_ENV,
  tracesSampleRate: process.env.NODE_ENV === 'production' ? 0.1 : 1.0,
})
```

```ts
// next.config.ts
import { withSentryConfig } from '@sentry/nextjs'

const nextConfig = { ... }

export default withSentryConfig(nextConfig, {
  org: process.env.SENTRY_ORG,
  project: process.env.SENTRY_PROJECT,
  silent: true,
  hideSourceMaps: true,       // source maps uploaded to Sentry, never served publicly
  tunnelRoute: '/monitoring', // proxy through your domain — avoids ad blockers
  disableLogger: true,
})
```

---

## Part 2 — Error capturing

```ts
// src/lib/error-tracking.ts
import * as Sentry from '@sentry/nextjs'

type ErrorContext = {
  userId?: string
  action?: string
  extra?: Record<string, unknown>
}

export function captureError(error: unknown, context?: ErrorContext) {
  if (process.env.NODE_ENV === 'development') {
    console.error('[Error]', error, context)
    return
  }
  Sentry.withScope(scope => {
    if (context?.userId) scope.setUser({ id: context.userId })
    if (context?.action) scope.setTag('action', context.action)
    if (context?.extra) scope.setExtras(context.extra)
    Sentry.captureException(error)
  })
}
```

Usage in Server Actions:
```ts
export async function createProduct(_prev: ActionResult, formData: FormData): Promise<ActionResult> {
  try {
    // ...
  } catch (error) {
    captureError(error, { action: 'createProduct' })
    return fail('Failed to create product. Please try again.')
  }
}
```

Rule: Never pass raw error messages or stack traces to `fail()` — only generic user-safe strings.

---

## Part 3 — PostHog analytics

```bash
pnpm add posthog-js posthog-node
```

```ts
// src/lib/posthog.ts
import PostHog from 'posthog-js'

export function initPostHog() {
  if (typeof window === 'undefined') return
  PostHog.init(process.env.NEXT_PUBLIC_POSTHOG_KEY!, {
    api_host: '/ingest',         // proxy through your domain
    ui_host: 'https://us.posthog.com',
    capture_pageview: false,     // manual — Next.js router handles navigation
    capture_pageleave: true,
    autocapture: false,          // explicit tracking only
    persistence: 'memory',       // Reduces persistence; does not establish consent or legal compliance
  })
}
```

```tsx
// src/providers/PostHogProvider.tsx
'use client'
import { useEffect } from 'react'
import { usePathname, useSearchParams } from 'next/navigation'
import posthog from 'posthog-js'
import { initPostHog } from '@/lib/posthog'

export function PostHogProvider({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const searchParams = useSearchParams()

  useEffect(() => { initPostHog() }, [])

  useEffect(() => {
    posthog.capture('$pageview', { $current_url: window.location.origin + window.location.pathname })
  }, [pathname, searchParams])

  return <>{children}</>
}
```

**Tracking events:**
```ts
import posthog from 'posthog-js'

posthog.capture('product_added_to_cart', {
  product_id: product.id,
  price: product.price,
  source: 'product_card',
})

// After login
posthog.identify(user.id, {
  plan: user.plan,
  created_at: user.createdAt,
})

// After logout — always reset to prevent identity bleed
posthog.reset()
```

Event naming convention: `noun_verb` (snake_case) — `product_added_to_cart`, `checkout_completed`, `plan_upgraded`.

---

## Part 4 — Feature flags

```ts
// src/lib/feature-flags.ts — server-side checks only for sensitive gates
import { PostHog } from 'posthog-node'

// Module-level singleton — do NOT create a new client per request (shutdown destroys it)
const serverPostHog = new PostHog(process.env.POSTHOG_KEY!, {
  host: 'https://us.posthog.com',
  flushAt: 20,
  flushInterval: 10000,
})

export async function isFeatureEnabled(flag: string, userId: string): Promise<boolean> {
  const enabled = await serverPostHog.isFeatureEnabled(flag, userId)
  return enabled ?? false
}
// serverPostHog.shutdown() is only called at process exit, not per-request
```

```tsx
// Usage in Server Component
const showNewCheckout = await isFeatureEnabled('new-checkout', session.user.id)
return showNewCheckout ? <NewCheckout /> : <LegacyCheckout />
```

Rule: Always check feature flags server-side for gates that affect security or pricing. Client-side flags are for UI-only variations.

---

## Part 5 — Web Vitals reporting

```tsx
// src/components/WebVitalsReporter.tsx
'use client'
import { useReportWebVitals } from 'next/web-vitals'
import posthog from 'posthog-js'
import { captureError } from '@/lib/error-tracking'

export function WebVitalsReporter() {
  useReportWebVitals(metric => {
    posthog.capture('web_vital', {
      name: metric.name,
      value: metric.value,
      rating: metric.rating,
      navigationType: metric.navigationType,
    })

    if (metric.rating === 'poor') {
      captureError(new Error(`Poor ${metric.name}: ${metric.value}`), {
        action: 'web-vitals',
        extra: { metric },
      })
    }
  })
  return null
}
```

```tsx
// src/app/layout.tsx
import { WebVitalsReporter } from '@/components/WebVitalsReporter'

export default function RootLayout({ children }) {
  return (
    <html>
      <body>
        <WebVitalsReporter />
        {children}
      </body>
    </html>
  )
}
```

**Targets — must pass in Lighthouse CI:**

| Metric | Good | Poor |
|--------|------|------|
| LCP | ≤ 2500ms | > 4000ms |
| CLS | ≤ 0.1 | > 0.25 |
| INP | ≤ 200ms | > 500ms |
| FCP | ≤ 1800ms | > 3000ms |
| TTFB | ≤ 800ms | > 1800ms |

---

## Part 6 — Health check endpoint

```ts
// src/app/api/health/route.ts
import { db } from '@/lib/db'

export const dynamic = 'force-dynamic'

export async function GET() {
  const checks = await Promise.allSettled([
    db.$queryRaw`SELECT 1`,
    fetch(process.env.UPSTREAM_API_URL + '/health', {
      signal: AbortSignal.timeout(2000),
    }),
  ])

  const [dbCheck, apiCheck] = checks
  const healthy = checks.every(c => c.status === 'fulfilled')

  return Response.json(
    {
      status: healthy ? 'ok' : 'degraded',
      checks: {
        database: dbCheck.status === 'fulfilled' ? 'ok' : 'error',
        upstream: apiCheck.status === 'fulfilled' ? 'ok' : 'error',
      },
      timestamp: new Date().toISOString(),
    },
    { status: healthy ? 200 : 503 }
  )
}
```

Rule: Return 503 (not 500) when degraded — uptime monitors treat 5xx as down, and 503 is the correct "service unavailable" signal.

---

## Part 7 — First-party telemetry proxy (respect consent and opt-outs)

```ts
// next.config.ts
async rewrites() {
  return [
    {
      source: '/ingest/static/:path*',
      destination: 'https://us-assets.i.posthog.com/static/:path*',
    },
    {
      source: '/ingest/:path*',
      destination: 'https://us.i.posthog.com/:path*',
    },
    {
      source: '/monitoring/:path*',
      // Replace <id> with your Sentry org numeric ID from the DSN
      destination: 'https://o<id>.ingest.sentry.io/api/:path*',
    },
  ]
},
```

Both PostHog and Sentry requests route through your domain. Ad blockers cannot distinguish them from your own API calls.

---

## Anti-patterns
- Logging PII to Sentry or PostHog — strip in `beforeSend`, never send emails or passwords
- `autocapture: true` — explicit event tracking only; autocapture captures passwords and PII
- Not proxying analytics — ad blockers block `posthog.com` and `sentry.io` directly
- Passing raw error messages to users — only generic `fail()` messages
- Tracking every click — only business-significant events
- Not calling `posthog.reset()` on logout — previous user's identity persists in next session
- Checking feature flags client-side for security or billing gates

---

## Checklist
- [ ] `NEXT_PUBLIC_SENTRY_DSN` and `SENTRY_DSN` in environment variables, not committed
- [ ] `hideSourceMaps: true` in Sentry `withSentryConfig`
- [ ] `beforeSend` removes `email` and `ip_address` from Sentry user context
- [ ] `tunnelRoute: '/monitoring'` and PostHog `api_host: '/ingest'` both proxied in `next.config.ts`
- [ ] `posthog.reset()` called on logout
- [ ] `WebVitalsReporter` added to root layout
- [ ] `/api/health` returns 503 when any dependency check fails
- [ ] Feature flags for security/billing gates checked server-side
- [ ] `captureError` used in all Server Action catch blocks

## Privacy and observability gate

Do not initialize or send optional analytics before the applicable consent/legal-basis decision; storage choice alone does not establish compliance. Respect opt-outs, browser privacy choices and retention/deletion obligations. A first-party proxy must not circumvent consent or deliberate user blocking. Redact tokens, emails, personal data, query strings and request bodies before export; verify Sentry replay masking and scrub URL path parameters as well. Use sampled telemetry, bounded attribute cardinality and SLOs; correlate frontend and backend traces with OpenTelemetry where suitable. Validate consent transitions and that sensitive events are not transmitted.
