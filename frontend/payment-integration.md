# Payment Integration (Stripe)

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

## Part 2 — Hosted Checkout (simplest path)

Redirect to Stripe's hosted checkout page. Use for most cases — avoids PCI scope.

```ts
// features/checkout/actions/createCheckoutSession.ts
'use server'
import { stripe } from '@/lib/stripe'
import { requireServerSession } from '@/lib/auth'
import { redirect } from 'next/navigation'

export async function createCheckoutSession(priceId: string) {
  const session = await requireServerSession()

  const checkoutSession = await stripe.checkout.sessions.create({
    customer_email: session.user.email,
    mode: 'subscription', // 'payment' for one-time purchases
    line_items: [{ price: priceId, quantity: 1 }],
    success_url: `${process.env.NEXT_PUBLIC_APP_URL}/checkout/success?session_id={CHECKOUT_SESSION_ID}`,
    cancel_url: `${process.env.NEXT_PUBLIC_APP_URL}/pricing`,
    metadata: { userId: session.user.id },
    allow_promotion_codes: true,
  })

  redirect(checkoutSession.url!) // MUST be outside try/catch — redirect() throws internally
}
```

```tsx
// Pricing page — trigger checkout
<form action={createCheckoutSession.bind(null, 'price_xxx')}>
  <button type="submit">Upgrade to Pro</button>
</form>
```

---

## Part 3 — Embedded Stripe Elements

Use when you need the payment form inside your own page (not a Stripe redirect).

**Step 1 — Create Payment Intent on the server:**

```ts
// app/api/checkout/intent/route.ts
import { stripe } from '@/lib/stripe'
import { requireServerSession } from '@/lib/auth'

export async function POST(request: Request) {
  const session = await requireServerSession()
  const { priceId } = await request.json()

  // Look up price from your DB or Stripe — never trust client-sent amount
  const price = await stripe.prices.retrieve(priceId)
  const amount = price.unit_amount!

  const paymentIntent = await stripe.paymentIntents.create({
    amount,
    currency: price.currency,
    metadata: { userId: session.user.id, priceId },
    automatic_payment_methods: { enabled: true },
  })

  return Response.json({ clientSecret: paymentIntent.client_secret })
}
```

**Step 2 — Render Elements in a Client Component:**

```tsx
// features/checkout/components/CheckoutPage.tsx
'use client'
import { Elements } from '@stripe/react-stripe-js'
import { stripePromise } from '@/lib/stripe-client'
import { PaymentForm } from './PaymentForm'
import { useEffect, useState } from 'react'

export function CheckoutPage({ priceId }: { priceId: string }) {
  const [clientSecret, setClientSecret] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/checkout/intent', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ priceId }),
    })
      .then(r => r.json())
      .then(d => setClientSecret(d.clientSecret))
  }, [priceId])

  if (!clientSecret) return <div>Loading...</div>

  return (
    <Elements
      stripe={stripePromise}
      options={{
        clientSecret,
        appearance: { theme: 'stripe' }, // or 'night' for dark mode
      }}
    >
      <PaymentForm />
    </Elements>
  )
}
```

**Step 3 — Payment form:**

```tsx
// features/checkout/components/PaymentForm.tsx
'use client'
import { PaymentElement, useStripe, useElements } from '@stripe/react-stripe-js'
import { useState } from 'react'

export function PaymentForm() {
  const stripe = useStripe()
  const elements = useElements()
  const [error, setError] = useState<string | null>(null)
  const [processing, setProcessing] = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!stripe || !elements) return

    setProcessing(true)
    setError(null)

    const { error } = await stripe.confirmPayment({
      elements,
      confirmParams: {
        return_url: `${window.location.origin}/checkout/success`,
      },
    })

    if (error) {
      // error.message is safe to show — Stripe sanitises it
      setError(error.message ?? 'Payment failed. Please try again.')
      setProcessing(false)
    }
    // On success, Stripe redirects to return_url automatically
  }

  return (
    <form onSubmit={handleSubmit} aria-label="Payment form">
      <PaymentElement />
      {error && (
        <p role="alert" className="mt-2 text-sm text-destructive">{error}</p>
      )}
      <button
        type="submit"
        disabled={!stripe || processing}
        aria-disabled={!stripe || processing}
        className="mt-4 w-full"
      >
        {processing ? 'Processing...' : 'Pay now'}
      </button>
    </form>
  )
}
```

---

## Part 4 — Webhooks (the source of truth)

**All payment state changes must come through webhooks.** Never trust client-reported success.

```ts
// app/api/webhooks/stripe/route.ts
import Stripe from 'stripe'
import { stripe } from '@/lib/stripe'
import { headers } from 'next/headers'

// Must be raw text — JSON.parse breaks the signature
export async function POST(request: Request) {
  const body = await request.text()
  const headersList = await headers()
  const sig = headersList.get('stripe-signature')

  if (!sig) return Response.json({ error: 'No signature' }, { status: 400 })

  let event: Stripe.Event
  try {
    event = stripe.webhooks.constructEvent(body, sig, process.env.STRIPE_WEBHOOK_SECRET!)
  } catch {
    return Response.json({ error: 'Invalid signature' }, { status: 400 })
  }

  try {
    switch (event.type) {
      case 'checkout.session.completed':
        await handleCheckoutComplete(event.data.object as Stripe.Checkout.Session)
        break
      case 'customer.subscription.updated':
        await handleSubscriptionUpdate(event.data.object as Stripe.Subscription)
        break
      case 'customer.subscription.deleted':
        await handleSubscriptionCancelled(event.data.object as Stripe.Subscription)
        break
      case 'invoice.paid':
        await handleInvoicePaid(event.data.object as Stripe.Invoice)
        break
      case 'invoice.payment_failed':
        await handlePaymentFailed(event.data.object as Stripe.Invoice)
        break
    }
  } catch (error) {
    // Return 500 so Stripe retries the webhook
    console.error('Webhook handler error:', error)
    return Response.json({ error: 'Handler failed' }, { status: 500 })
  }

  return Response.json({ received: true })
}

async function handleCheckoutComplete(session: Stripe.Checkout.Session) {
  const userId = session.metadata?.userId
  if (!userId) return

  await db.user.update({
    where: { id: userId },
    data: {
      stripeCustomerId: session.customer as string,
      subscriptionId: session.subscription as string,
      plan: 'pro',
      planStatus: 'active',
    },
  })
}

async function handleSubscriptionUpdate(subscription: Stripe.Subscription) {
  await db.user.updateMany({
    where: { subscriptionId: subscription.id },
    data: {
      planStatus: subscription.status,
      planPeriodEnd: new Date(subscription.current_period_end * 1000),
    },
  })
}

async function handleSubscriptionCancelled(subscription: Stripe.Subscription) {
  await db.user.updateMany({
    where: { subscriptionId: subscription.id },
    data: { plan: 'free', planStatus: 'canceled', subscriptionId: null },
  })
}

async function handleInvoicePaid(invoice: Stripe.Invoice) {
  // Fires when a past-due invoice is recovered — restore active status
  const subscriptionId = typeof invoice.subscription === 'string'
    ? invoice.subscription
    : invoice.subscription?.id
  if (!subscriptionId) return
  await db.user.updateMany({
    where: { subscriptionId },
    data: { planStatus: 'active' },
  })
}

async function handlePaymentFailed(invoice: Stripe.Invoice) {
  const subscriptionId = typeof invoice.subscription === 'string'
    ? invoice.subscription
    : invoice.subscription?.id
  if (!subscriptionId) return
  await db.user.updateMany({
    where: { subscriptionId },
    data: { planStatus: 'past_due' },
  })
  // TODO: send payment-failed email
}
```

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
- [ ] All 5 key webhook events handled: `checkout.session.completed`, `subscription.updated`, `subscription.deleted`, `invoice.paid`, `invoice.payment_failed`
- [ ] Webhook handler returns 500 on processing error (triggers Stripe retry)
- [ ] Subscription status read from DB, not Stripe API
- [ ] `redirect()` outside `try/catch` in all Server Actions
- [ ] Success page verifies `session.payment_status === 'paid'` server-side
- [ ] Stripe CLI webhook events tested locally before shipping
