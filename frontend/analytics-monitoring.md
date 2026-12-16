# Analytics & Monitoring

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

## Stack
- Sentry — approved error and performance telemetry
- PostHog — product analytics + feature flags
- `useReportWebVitals` — Core Web Vitals reporting
- `/api/ready` — readiness for required dependencies

---

## Part 1 — Error telemetry

Use the project's approved observability SDK. For Sentry verify the installed Next.js integration and source map controls. Keep replay, automatic collection, network payload capture and optional tracking disabled until reviewed. Redact before transport. Removing email alone leaves URLs, breadcrumbs, console arguments, stack context, headers and attachments that can identify people. Scrub those fields and test actual outbound events with synthetic private values.

## Part 2 — Allowlisted events

Use a purpose-specific adapter. The application supplies the policy and transport. The policy must reflect current consent and opt-out decisions on every call. Keep internal health monitoring distinct from optional product analytics. Restrict runtime fields even if a caller bypasses TypeScript.

```ts
type Screen = 'catalog' | 'checkout'
type Outcome = 'success' | 'rejected' | 'unknown'

export function trackResult(screen: Screen, outcome: Outcome) {
  if (!analyticsAllowed()) return
  if (!['catalog', 'checkout'].includes(screen)) return
  if (!['success', 'rejected', 'unknown'].includes(outcome)) return
  emitApprovedEvent('operation_result', { screen, outcome })
}
```

A telemetry failure must never turn a successful business write into an error. Use bounded delivery with a safe drop policy for optional events. Capture only an approved error category and opaque correlation ID for unexpected failures. Never include raw exceptions in analytics.

## Part 3 — Product analytics lifecycle

For PostHog or equivalent, initialize only after the applicable permission check. Disable automatic pageviews and autocapture where they could include sensitive content. Send route templates instead of actual URLs. Verify SDK-added properties at the transport, including referrers, page titles and persistent identifiers. On opt-out stop capture, discard unsent optional events and remove identifiers. Reset identity on logout and account changes. Test anonymous, accepted, refused, withdrawn and logout states.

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
const showNewCheckout = await isFeatureEnabled('new-checkout', approvedPseudonymousId)
return showNewCheckout ? <NewCheckout /> : <LegacyCheckout />
```

Feature flags control rollout. Server policy independently enforces authorization, billing and entitlement. Use a safe default on provider failure. Do not send a raw identity to an external flag provider.

---

## Part 5 — Web Vitals

Use a stable callback with useReportWebVitals. Send only approved metric names, rounded values, normalized route and coarse device class when policy permits. Do not serialize the raw metric with DOM attribution. Compare field percentiles and lab measurements separately. Alert on sustained regressions and route each alert to an owner.

## Part 6 — Readiness

For a Next.js gateway that requires FastAPI, probe the configured trusted readiness URL. Fetch resolves even for HTTP 503, so check response.ok. The API checks its own dependencies. Keep liveness independent of upstream readiness.

```ts
// app/api/ready/route.ts
export async function GET() {
  try {
    const url = new URL('/ready', process.env.INTERNAL_API_ORIGIN)
    const response = await fetch(url, {
      cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(2000),
    })
    if (response.ok) return Response.json({ status: 'ok' })
  } catch {
    // Timeout, configuration or network failure. Do not reveal internal URLs.
  }
  return Response.json({ status: 'unavailable' }, { status: 503 })
}
```

## Part 7 — First-party telemetry proxy

Use a proxy only with explicit purpose and reviewed routing. Restrict destinations and paths, drop incoming credentials, cap payloads and respect deliberate user blocking. Verify optional tracking stays off before consent, after withdrawal and on sensitive pages. Check secret and identifier redaction, source map exposure, exporter outage and dependency recovery.

## Privacy and observability gate

Do not initialize or send optional analytics before the applicable consent/legal-basis decision; storage choice alone does not establish compliance. Respect opt-outs, browser privacy choices and retention/deletion obligations. A first-party proxy must not circumvent consent or deliberate user blocking. Redact tokens, emails, personal data, query strings and request bodies before export; verify Sentry replay masking and scrub URL path parameters as well. Use sampled telemetry, bounded attribute cardinality and SLOs; correlate frontend and backend traces with OpenTelemetry where suitable. Validate consent transitions and that sensitive events are not transmitted.
