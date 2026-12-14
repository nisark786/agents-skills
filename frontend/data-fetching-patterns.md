# Data Fetching Patterns

Next.js 16 App Router · React 19.3 · TanStack Query v5 · TypeScript strict

---

## Pre-fetch checklist

Answer these 4 questions before writing any fetch:

1. Does this data change per-user? → **no**: cache it · **yes**: dynamic (no `'use cache'`)
2. Does this data change per-request? → **no**: use `'use cache'` · **yes**: skip cache
3. Is this fetched in multiple places? → **yes**: lift to a shared async function
4. Is this blocking render? → **yes**: stream it with `<Suspense>`

---

## Part 1 — The `'use cache'` directive (Next.js 16)

The primary caching primitive. Add `'use cache'` at the top of any async Server Component or async function that fetches stable data. Pair with `cacheTag()` for targeted invalidation and `cacheLife()` for expiry.

```ts
// features/products/api/getProducts.ts
'use cache'
import { cacheTag, cacheLife } from 'next/cache'

export async function getProducts(): Promise<Product[]> {
  cacheTag('products')
  cacheLife('hours') // built-in profiles: seconds, minutes, hours, days, weeks
  const res = await fetch('https://api.example.com/products')
  return res.json()
}
```

Invalidate from a Server Action:

```ts
'use server'
import { revalidateTag } from 'next/cache'

export async function createProduct(data: FormData) {
  await db.product.create(...)
  revalidateTag('products', 'max') // second arg required in Next.js 16
}
```

`cacheLife` built-in profiles:

| Profile | Duration |
|---------|----------|
| `'seconds'` | 1 second |
| `'minutes'` | 1 minute |
| `'hours'` | 1 hour |
| `'days'` | 1 day |
| `'weeks'` | 1 week |
| `'max'` | 1 year |

---

## Part 2 — Server Component data fetching patterns

### Pattern 1: Direct async component

```tsx
// app/products/page.tsx
export default async function ProductsPage() {
  const products = await getProducts() // cached function from Part 1
  return <ProductList products={products} />
}
```

### Pattern 2: Parallel fetches with Promise.all

Never `await` independent fetches sequentially. Always `Promise.all`.

```tsx
// app/dashboard/page.tsx
export default async function DashboardPage() {
  const [user, stats, notifications] = await Promise.all([
    getUser(),
    getStats(),
    getNotifications(),
  ])
  return <Dashboard user={user} stats={stats} notifications={notifications} />
}
```

**Wrong:**
```tsx
const user = await getUser()         // waits 100ms
const stats = await getStats()       // waits another 200ms — total: 300ms
const notifications = await getNotifications() // waits another 150ms — total: 450ms
```

**Right:**
```tsx
const [user, stats, notifications] = await Promise.all([...]) // total: 200ms (slowest)
```

### Pattern 3: Streaming with Suspense

Wrap each independently streamable section in its own `<Suspense>`. Never one wrapper around everything.

```tsx
// app/dashboard/page.tsx
import { Suspense } from 'react'

export default async function DashboardPage() {
  const user = await getUser() // fast — render immediately

  return (
    <div>
      <UserHeader user={user} />
      <Suspense fallback={<StatsSkeleton />}>
        <StatsSection />
      </Suspense>
      <Suspense fallback={<ActivitySkeleton />}>
        <ActivityFeed />
      </Suspense>
    </div>
  )
}

// Each Suspense child is its own async Server Component
async function StatsSection() {
  const stats = await getStats() // slow — does not block UserHeader
  return <StatsGrid stats={stats} />
}

async function ActivityFeed() {
  const activity = await getActivity() // slow — streams in independently
  return <ActivityList activity={activity} />
}
```

### Pattern 4: Dynamic (per-request) data

No `'use cache'` — this must be fresh per request.

```ts
// lib/session.ts
import { cookies } from 'next/headers'

export async function getCurrentUser() {
  const cookieStore = await cookies()
  const token = cookieStore.get('session')?.value
  if (!token) return null
  return verifySession(token)
}
```

Rule: Never put `cookies()`, `headers()`, or any per-request read inside a `'use cache'` function. It makes the cache ineffective and throws a runtime error.

---

## Part 3 — Client-side fetching with TanStack Query

Rule: Use TanStack Query for all client-side data fetching. Never `useEffect` + `fetch`.

### Standard query

```ts
// features/products/hooks/useProducts.ts
import { useQuery } from '@tanstack/react-query'
import { productKeys } from '../api/productKeys'
import { getProducts } from '../api/products.api'

export function useProducts(filters: ProductFilters) {
  return useQuery({
    queryKey: productKeys.list(filters),
    queryFn: () => getProducts(filters),
    staleTime: 1000 * 60 * 5, // 5 minutes
  })
}
```

### Prefetch on server, hydrate on client

Use this pattern when a page needs both server-rendered HTML and instant client-side interactivity.

```tsx
// app/products/page.tsx
import { dehydrate, HydrationBoundary, QueryClient } from '@tanstack/react-query'

export default async function ProductsPage() {
  const queryClient = new QueryClient()
  await queryClient.prefetchQuery({
    queryKey: productKeys.list({}),
    queryFn: getProducts,
  })
  return (
    <HydrationBoundary state={dehydrate(queryClient)}>
      <ProductsClient />
    </HydrationBoundary>
  )
}

// ProductsClient uses useProducts() — data is already in cache, no loading state shown
```

### Polling

```ts
export function useOrderStatus(orderId: string) {
  return useQuery({
    queryKey: orderKeys.detail(orderId),
    queryFn: () => getOrder(orderId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      // Stop polling once terminal state reached
      if (status === 'delivered' || status === 'cancelled') return false
      return 5000 // poll every 5 seconds
    },
  })
}
```

---

## Part 4 — Revalidation strategies

| Data type | Strategy | Implementation |
|-----------|----------|----------------|
| Static reference data (countries, categories) | Cache indefinitely | `cacheLife('weeks')` |
| Product catalog | Cache with tag | `cacheTag('products')` + `revalidateTag('products', 'max')` on mutation |
| Private user profile | Request-local by default | Authenticate and authorize before fetching; no shared cache of private data unless isolation is proven |
| User-specific data | Per-request dynamic | No `'use cache'`, read from session |
| Real-time data | Client polling | `refetchInterval` in TanStack Query |
| After mutation (server) | Read-your-writes if required | `updateTag` in Server Actions; `revalidateTag(tag, 'max')` for stale-while-revalidate |
| After mutation (client) | Immediate invalidation | `queryClient.invalidateQueries` |

---

## Part 5 — Error handling in Server Components

Use `catchError()` from `next/error`. Do not `try/catch` around `notFound()` or `redirect()`.

```tsx
// app/products/[id]/page.tsx
import { catchError } from 'next/error'
import { notFound } from 'next/navigation'

export default catchError(
  async function ProductPage({ params }: { params: Promise<{ id: string }> }) {
    const { id } = await params
    const product = await getProduct(id)
    if (!product) notFound()
    return <ProductDetail product={product} />
  },
  ({ error }) => (
    <div role="alert">Failed to load product. Please try again.</div>
  )
)
```

---

## Part 6 — Root params (Next.js 16)

Access top-level dynamic segments from any Server Component — no prop drilling.

```ts
// Works in any Server Component, even deeply nested
import { lang } from 'next/root-params'

export async function getLocalizedProducts() {
  const { lang: locale } = await lang()
  return db.product.findMany({ where: { locale } })
}
```

---

## Anti-patterns

| Wrong | Right |
|-------|-------|
| `useEffect` + `fetch` for data | `useQuery` from TanStack Query |
| `await fetchA(); await fetchB()` sequentially | `Promise.all([fetchA(), fetchB()])` |
| Fetching same data in multiple components | Lift to shared `'use cache'` function |
| `fetch` with no caching decision | Always choose: `'use cache'` or dynamic |
| `cookies()` inside a `'use cache'` function | Move to a separate dynamic function |
| One `<Suspense>` around the whole page | Separate `<Suspense>` per streamable section |

---

## Checklist

- [ ] Independent fetches use `Promise.all`
- [ ] Slow data wrapped in `<Suspense>` with skeleton fallback
- [ ] Stable data has `'use cache'` + `cacheTag` + `cacheLife`
- [ ] User-specific data has no `'use cache'`
- [ ] No `cookies()` / `headers()` inside `'use cache'` functions
- [ ] Client fetches use TanStack Query, not `useEffect`
- [ ] Mutations call `revalidateTag('tag', 'max')` or `invalidateQueries` after success
- [ ] Error handling uses `catchError()` from `next/error`

## Cache isolation and consistency gate

Enable Cache Components only on a compatible Next.js version. A tag is an invalidation label, not an access-control boundary. Do not put cookies, tokens or private responses in shared caches; authenticate and authorize before any cached read, and key by all security-relevant dimensions if a private cache is intentionally designed. Test two distinct users/tenants, permission revocation, replica lag and post-mutation visibility. Use updateTag for immediate read-your-writes in Server Actions and revalidateTag(tag, 'max') when stale data is acceptable, including Route Handlers. Never claim that stale-while-revalidate is immediate. [Next.js revalidation](https://nextjs.org/docs/app/getting-started/revalidating).
