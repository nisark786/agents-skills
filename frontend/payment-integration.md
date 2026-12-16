# Payment Integration (Stripe)

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

## Stack
- **Stripe** — always. No alternatives.
- `stripe` — server SDK (never import in Client Components)
- `@stripe/stripe-js` + `@stripe/react-stripe-js` — browser SDK
- Stripe Elements for all card UI — never build custom card inputs
- Webhooks for all payment state changes — never trust client-reported status

```bash
pnpm add stripe @stripe/stripe-js @stripe/react-stripe-js
```

---

## Part 1 — Stripe SDK setup

```ts
// src/lib/stripe.ts — SERVER ONLY, never import in Client Components
import Stripe from 'stripe'

export const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!, {
  apiVersion: '2024-06-20',
  typescript: true,
})
```

```ts
// src/lib/stripe-client.ts — browser singleton
import { loadStripe } from '@stripe/stripe-js'

// One instance for the entire app — loadStripe is safe to call at module level
export const stripePromise = loadStripe(process.env.NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY!)
```

---

## Part 2 — Hosted Checkout

Prefer hosted checkout when suitable; it reduces payment-data exposure but does not eliminate PCI obligations. Accept a business product/plan identifier, never an unrestricted provider price ID. Authenticate, authorize billing operations for the tenant, validate the request and look up an active server-owned catalog entry (provider account, price, currency, mode, quantity and eligibility). Create a durable pending order and stable operation ID; use a provider idempotency key for checkout creation. Bind provider metadata to that order. Use configured allowlisted success/cancel URLs. Redirect only to the verified provider URL. Grant no entitlement until verified provider state and reconciliation confirm it.

## Part 3 — Embedded Stripe Elements

Apply the same authorization and catalog policy for PaymentIntent creation; calculate amount and currency on the server from the order. Use the installed SDK's documented client-secret flow; never log secrets, collect raw card data yourself or accept a client-reported payment result. Use idempotent order creation, bounded input and generic failure responses. Test invalid plan, wrong tenant, inactive price, duplicate request and payment failure. Hosted and embedded flows share one billing authority.

---

## Part 4 — Webhooks and payment reconciliation

Stripe is the authoritative payment provider; webhook delivery is at-least-once and not ordered. Never grant entitlements from a redirect or solely from a checkout completion event. Use a pinned SDK/API version and check event payload shapes against its changelog (subscription periods and invoice relationships changed in Basil).

```ts
// app/api/webhooks/stripe/route.ts — boundary only
import { stripe } from '@/lib/stripe'
import { persistVerifiedEvent } from '@/features/billing/server/inbox'
// persistVerifiedEvent is an application contract to implement as specified below.

export async function POST(request: Request) {
  const signature = request.headers.get('stripe-signature')
  if (!signature) return new Response('Invalid signature', { status: 400 })
  let event
  try {
    event = stripe.webhooks.constructEvent(
      await request.text(), signature, process.env.STRIPE_WEBHOOK_SECRET!,
    )
  } catch {
    return new Response('Invalid signature', { status: 400 })
  }
  try {
    await persistVerifiedEvent(event)
  } catch {
    return new Response('Retry later', { status: 503 })
  }
  return new Response(null, { status: 204 })
}
```

Implement persistVerifiedEvent before shipping:
- Verify environment/account and bound request size. Insert event ID with a unique constraint into a durable inbox, plus an outbox job in the same transaction. Duplicate ID is a successful no-op; acknowledge only after durable commit.
- Worker fetches current provider object state as appropriate; serialize transitions per billing aggregate, reject stale updates and make fulfillment idempotent by business object as well as event ID.
- Handle checkout.session.completed and checkout.session.async_payment_succeeded; check payment_status (paid or valid no_payment_required) and the server-created checkout/order relationship. Support delayed failures. Verify customer, product/price, currency and account before granting entitlement.
- For subscriptions use actual current subscription status and business policy; handle trials, cancellation, past due, refunds and disputes as applicable. Reconcile periodically and alert on backlog or irreconcilable discrepancies.
- Do not use event timestamps alone as a total ordering guarantee. Keep secrets and payment payloads out of logs.

Test duplicate deliveries, out-of-order events, unpaid checkout, delayed success, worker crash, provider downtime, incorrect account, invalid signatures and API version fixtures.

References: [Stripe webhooks](https://docs.stripe.com/webhooks), [Checkout fulfillment](https://docs.stripe.com/checkout/fulfillment), [Basil subscription periods](https://docs.stripe.com/changelog/basil/2025-03-31/deprecate-subscription-current-period-start-and-end).

---

## Part 5 — Subscription status check

Always read from DB — never call Stripe API on each request.

```ts
// src/lib/subscription.ts
export type Plan = 'free' | 'pro'

export async function getUserPlan(userId: string): Promise<Plan> {
  const user = await db.user.findUnique({
    where: { id: userId },
    select: { plan: true, planStatus: true },
  })
  if (!user || user.plan !== 'pro') return 'free'
  if (user.planStatus !== 'active' && user.planStatus !== 'trialing') return 'free'
  return 'pro'
}
```

**Gate features in Server Components:**

```tsx
// app/(app)/dashboard/pro-feature/page.tsx
import { getUserPlan } from '@/lib/subscription'
import { requireServerSession } from '@/lib/auth'
import { redirect } from 'next/navigation'

export default async function ProFeaturePage() {
  const session = await requireServerSession()
  const plan = await getUserPlan(session.user.id)
  if (plan !== 'pro') redirect('/pricing?upgrade=true')
  return <ProContent />
}
```

**Gate in middleware for entire route groups:**

```ts
// proxy.ts — block /app/pro/* for free users
const plan = await getUserPlanFromSession(request) // read from session cookie
if (plan !== 'pro' && request.nextUrl.pathname.startsWith('/app/pro')) {
  return NextResponse.redirect(new URL('/pricing', request.url))
}
```

---

## Part 6 — Customer portal (self-service billing)

```ts
// features/billing/actions/createPortalSession.ts
'use server'
import { stripe } from '@/lib/stripe'
import { requireServerSession } from '@/lib/auth'
import { redirect } from 'next/navigation'

export async function createPortalSession() {
  const session = await requireServerSession()
  const user = await db.user.findUnique({
    where: { id: session.user.id },
    select: { stripeCustomerId: true },
  })

  if (!user?.stripeCustomerId) redirect('/pricing')

  const portalSession = await stripe.billingPortal.sessions.create({
    customer: user.stripeCustomerId,
    return_url: `${process.env.NEXT_PUBLIC_APP_URL}/settings/billing`,
  })

  redirect(portalSession.url) // MUST be outside try/catch
}
```

```tsx
// Settings billing page
<form action={createPortalSession}>
  <button type="submit">Manage subscription</button>
</form>
```

---

## Part 7 — Success page

Verify the checkout session server-side — never trust the query param alone.

```tsx
// app/checkout/success/page.tsx
import { stripe } from '@/lib/stripe'
import { redirect } from 'next/navigation'

export default async function SuccessPage({
  searchParams,
}: {
  searchParams: Promise<{ session_id?: string }>
}) {
  const { session_id } = await searchParams
  if (!session_id) redirect('/dashboard')

  const session = await stripe.checkout.sessions.retrieve(session_id)
  // 'no_payment_required' covers trials and free subscriptions — both are valid
  if (!['paid', 'no_payment_required'].includes(session.payment_status)) {
    redirect('/pricing?error=payment_failed')
  }

  return (
    <div>
      <h1>Payment successful!</h1>
      <p>Your subscription is now active.</p>
    </div>
  )
}
```

---

## Part 8 — Local development with Stripe CLI

```bash
# Install Stripe CLI, then:
pnpm dlx stripe login
pnpm dlx stripe listen --forward-to localhost:3000/api/webhooks/stripe
# CLI prints: "Your webhook signing secret is whsec_..."
# Add to .env.local: STRIPE_WEBHOOK_SECRET=whsec_...
```

**Always test these webhook events before shipping:**

```bash
pnpm dlx stripe trigger checkout.session.completed
pnpm dlx stripe trigger customer.subscription.deleted
pnpm dlx stripe trigger invoice.payment_failed
```

---

## Anti-patterns

- **Trusting client-reported payment success** — always use webhooks, never `if (success_url was hit)`
- **Custom card input fields** — Stripe Elements only, card data must never touch your server
- **`STRIPE_SECRET_KEY` with `NEXT_PUBLIC_` prefix** — secret key is server-only, always
- **Parsing webhook body as JSON** — `constructEvent()` requires raw text (`request.text()`)
- **Not verifying webhook signature** — anyone can POST to your webhook endpoint
- **Reading subscription status from Stripe API per-request** — read from DB (synced by webhooks)
- **`redirect()` inside `try/catch`** — redirect throws internally and would be caught; always outside
- **Trusting client-sent `amount`** — look up price server-side from your DB or Stripe

---

## Checklist

- [ ] `STRIPE_SECRET_KEY` is server-only (no `NEXT_PUBLIC_` prefix)
- [ ] `STRIPE_WEBHOOK_SECRET` set in all environments
- [ ] Webhook handler reads body with `request.text()` (not `.json()`)
- [ ] `constructEvent()` verifies signature before processing
- [ ] Required payment events handled, including delayed success; durable inbox, deduplication and reconciliation tested
- [ ] Webhook handler returns 500 on processing error (triggers Stripe retry)
- [ ] Subscription status read from DB, not Stripe API
- [ ] `redirect()` outside `try/catch` in all Server Actions
- [ ] Success page verifies `session.payment_status === 'paid'` server-side
- [ ] Stripe CLI webhook events tested locally before shipping
