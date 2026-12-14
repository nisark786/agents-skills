# Performance Optimization Skill

## Purpose
This skill defines how to measure, diagnose, and fix performance problems in a Next.js React application. The rule is: **measure first, optimize second**. Never guess at performance problems — profile, find the bottleneck, fix the specific thing. Premature optimization wastes time and adds complexity for no gain.

---

## The Performance Decision Tree

Before writing any optimization code:

```
1. Do you have a measured performance problem?
   NO  → do not optimize. Ship the simple version.
   YES → continue

2. What is the bottleneck?
   Bundle too large    → code splitting, dynamic imports, tree shaking
   Renders too slow    → React profiler, memoization, virtualization
   Images too slow     → next/image, sizing, formats
   Network too slow    → caching, prefetch, server components
   Layout shift (CLS)  → reserve space, stable dimensions
   LCP too slow        → critical path, server components, fonts

3. Apply the specific fix. Measure again.
```

---

## Core Web Vitals Targets

| Metric | What it measures | Target | Poor |
|--------|-----------------|--------|------|
| **LCP** (Largest Contentful Paint) | When main content is visible | < 2.5s | > 4s |
| **INP** (Interaction to Next Paint) | Responsiveness to clicks/keys | < 200ms | > 500ms |
| **CLS** (Cumulative Layout Shift) | Visual stability | < 0.1 | > 0.25 |
| **FCP** (First Contentful Paint) | First pixel on screen | < 1.8s | > 3s |
| **TTFB** (Time to First Byte) | Server response speed | < 800ms | > 1.8s |

---

## Part 1 — Measuring Performance

### Web Vitals in the app

```tsx
// src/components/shared/web-vitals.tsx
"use client"

import { useReportWebVitals } from "next/web-vitals"

export function WebVitals() {
  useReportWebVitals((metric) => {
    // Send to analytics in production
    if (process.env.NODE_ENV === "production") {
      // Replace with your analytics provider
      console.log(metric.name, metric.value, metric.rating)
    }
  })

  return null
}
```

```tsx
// src/app/layout.tsx — add to root layout
import { WebVitals } from "@/components/shared/web-vitals"

export default function RootLayout({ children }) {
  return (
    <html>
      <body>
        <WebVitals />
        {children}
      </body>
    </html>
  )
}
```

### Bundle analysis

```bash
# Install bundle analyzer
pnpm add -D @next/bundle-analyzer

# Add to next.config.ts
# Run with ANALYZE=true pnpm build to open the bundle visualizer
```

```ts
// next.config.ts
import bundleAnalyzer from "@next/bundle-analyzer"

const withBundleAnalyzer = bundleAnalyzer({
  enabled: process.env["ANALYZE"] === "true",
})

export default withBundleAnalyzer({
  // your existing next config
})
```

```powershell
ANALYZE=true pnpm build
```

### React DevTools Profiler

Steps to profile a slow render:
1. Open React DevTools → Profiler tab
2. Click Record
3. Perform the slow interaction (click, type, navigate)
4. Stop recording
5. Identify components with long render times (orange/red bars)
6. Click the component — see why it rendered (props changed, hook changed, parent re-rendered)

What to look for:
- Same component rendering many times from a single interaction
- Components rendering when their props did not change
- Render times above 16ms (one frame at 60fps)

---

## Part 2 — Server Components vs Client Components

The single highest-impact optimization in Next.js App Router. Server Components render on the server — zero JS sent to the browser.

### Decision rule

```
Does this component need any of:
  - useState, useReducer, useContext
  - useEffect, useCallback, useMemo
  - Browser APIs (window, document, localStorage)
  - Event listeners (onClick, onChange, onSubmit)
  - Third-party libraries that use the above
→ YES: Client Component ("use client")
→ NO:  Server Component (default — no directive needed)
```

### Pushing "use client" to the leaves

```tsx
// WRONG — entire tree is client-side because one leaf needs interactivity
"use client"

export default async function ProductPage({ params }) {
  const product = await getProduct(params.id)  // blocked — can't await in client component

  return (
    <div>
      <h1>{product.name}</h1>
      <p>{product.description}</p>
      <AddToCartButton productId={product.id} />  // only this needs client
    </div>
  )
}

// RIGHT — only the interactive leaf is a client component
// ProductPage (Server Component) — no "use client"
export default async function ProductPage({ params }) {
  const { id } = await params
  const product = await getProduct(id)  // runs on server, zero client JS

  return (
    <div>
      <h1>{product.name}</h1>
      <p>{product.description}</p>
      <AddToCartButton productId={product.id} />  {/* client component */}
    </div>
  )
}

// AddToCartButton.tsx
"use client"
export function AddToCartButton({ productId }: { productId: string }) {
  const { mutate: addToCart } = useAddToCart()
  return <Button onClick={() => addToCart(productId)}>Add to cart</Button>
}
```

### Passing Server Component children into Client Components

```tsx
// WRONG — wrapping server data in a client provider loses server rendering
"use client"
export function Layout({ children }) {
  return <SidebarProvider>{children}</SidebarProvider>  // SidebarProvider is client
}

// RIGHT — pass server children as a prop into client wrapper
// Layout.tsx (Server Component)
import { SidebarProvider } from "./sidebar-provider"

export default async function Layout({ children }) {
  const user = await getServerSession()

  return (
    <SidebarProvider>
      <Sidebar user={user} />    {/* server data passed as props */}
      <main>{children}</main>   {/* children render on server */}
    </SidebarProvider>
  )
}
```

---

## Part 3 — Code Splitting & Dynamic Imports

Split large components and libraries so they only load when needed.

### Dynamic import with loading state

```tsx
import dynamic from "next/dynamic"

// Heavy chart library — only loads when component mounts
const RevenueChart = dynamic(
  () => import("@/features/analytics/components/RevenueChart"),
  {
    loading: () => <Skeleton className="h-64 w-full" />,
    ssr: false,  // charts often use window — disable SSR
  },
)

// Rich text editor — large dependency
const RichTextEditor = dynamic(
  () => import("@/components/shared/rich-text-editor").then((mod) => mod.RichTextEditor),
  {
    loading: () => <Skeleton className="h-48 w-full" />,
    ssr: false,
  },
)
```

### Lazy load below-the-fold sections

```tsx
// src/app/(app)/dashboard/page.tsx
import dynamic from "next/dynamic"
import { Suspense } from "react"

import { StatsCards } from "@/features/dashboard/components/StatsCards"

// Above the fold — load normally
// Below the fold — lazy load, only fetched when scrolled to
const RecentActivity = dynamic(
  () => import("@/features/dashboard/components/RecentActivity"),
  { loading: () => <ActivitySkeleton /> },
)

const TeamLeaderboard = dynamic(
  () => import("@/features/dashboard/components/TeamLeaderboard"),
  { loading: () => <LeaderboardSkeleton /> },
)

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      {/* Critical above-the-fold — static import */}
      <Suspense fallback={<StatsSkeleton />}>
        <StatsCards />
      </Suspense>

      {/* Below-the-fold — dynamic import */}
      <RecentActivity />
      <TeamLeaderboard />
    </div>
  )
}
```

### Route-based code splitting (automatic in App Router)

Each route segment is automatically code-split. No action needed — just ensure heavy libraries are only imported in the components that need them, not in root files.

---

## Part 4 — Image Optimization

Always use `next/image`. Never use `<img>` for content images.

```tsx
import Image from "next/image"

// Hero image — above the fold, load eagerly, sized explicitly
<Image
  alt="Product hero"
  className="rounded-lg object-cover"
  height={400}
  priority          // LCP image — preload it
  src={product.imageUrl}
  width={800}
/>

// Avatar — small, many on page, lazy load
<Image
  alt={`${user.name} avatar`}
  className="rounded-full"
  height={40}
  sizes="40px"      // tells browser the rendered size
  src={user.avatarUrl}
  width={40}
/>

// Responsive image with srcset
<Image
  alt="Team photo"
  className="w-full rounded-lg"
  height={600}
  sizes="(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 800px"
  src="/team.jpg"
  width={1200}
/>

// Fill mode — image fills its container
<div className="relative h-48 w-full">
  <Image
    alt="Cover"
    className="object-cover"
    fill
    sizes="(max-width: 768px) 100vw, 50vw"
    src={coverUrl}
  />
</div>
```

### Image configuration

```ts
// next.config.ts
export default {
  images: {
    formats: ["image/avif", "image/webp"],  // modern formats, smaller files
    deviceSizes: [640, 750, 828, 1080, 1200, 1920],
    imageSizes: [16, 32, 48, 64, 96, 128, 256, 384],
    remotePatterns: [
      {
        protocol: "https",
        hostname: "your-cdn.com",
        pathname: "/images/**",
      },
    ],
  },
}
```

**Image rules:**
1. `priority` on the LCP image (hero, above-fold banner) — it preloads
2. `sizes` prop on every responsive image — without it, browser downloads full size
3. `fill` + `sizes` for images in unknown containers — always wrap in a `relative` positioned div
4. Never use `<img>` for content images — use it only for data URIs or SVGs
5. Always provide meaningful `alt` text — empty string only for decorative images

---

## Part 5 — Font Optimization

```tsx
// src/app/layout.tsx
import { Inter, JetBrains_Mono } from "next/font/google"
import localFont from "next/font/local"

// Google fonts — zero layout shift, self-hosted automatically
const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",    // text visible immediately in fallback font
})

// Monospace for code blocks
const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
})

// Local font
const brandFont = localFont({
  src: [
    { path: "../public/fonts/brand-regular.woff2", weight: "400" },
    { path: "../public/fonts/brand-bold.woff2", weight: "700" },
  ],
  variable: "--font-brand",
  display: "swap",
})

export default function RootLayout({ children }) {
  return (
    <html className={`${inter.variable} ${jetbrainsMono.variable} ${brandFont.variable}`}>
      <body className="font-sans">{children}</body>
    </html>
  )
}
```

**Font rules:**
1. Only load font weights you actually use — each weight is a separate file download
2. `display: "swap"` on all fonts — text visible immediately, no invisible text during load
3. Never use `@import url(https://fonts.googleapis.com)` in CSS — use `next/font` instead
4. Subset to `["latin"]` unless the app supports other scripts

---

## Part 6 — React Rendering Optimization

### React Compiler (Next.js 16+)

React Compiler is stable in Next.js 16. Enable it in `next.config.ts`:

```ts
// next.config.ts — React Compiler is stable in Next.js 16
const nextConfig: NextConfig = {
  reactCompiler: true,  // was: experimental: { reactCompiler: true }
}
```

When `reactCompiler: true` is set, the compiler handles memoization automatically.
**You no longer need `React.memo`, `useMemo`, or `useCallback` for performance.**

Only add manual memoization when:
- Referential identity is required by a third-party library (e.g., a dependency on the same callback reference across renders)
- The compiler emits an eslint warning that it cannot optimize the component

Profile first with React DevTools Profiler to verify the compiler is not already handling the bottleneck before adding manual memoization.

---

### When memoization is actually needed (without React Compiler)

**Profile first.** Only memoize after the profiler shows a component re-rendering unnecessarily.

```tsx
// React.memo — only when:
// 1. Component is expensive to render (complex DOM, heavy computation)
// 2. Its props genuinely don't change often
// 3. Its parent re-renders frequently from unrelated state

const UserRow = React.memo(function UserRow({ user, onSelect }: UserRowProps) {
  return (
    <tr>
      <td>{user.name}</td>
      <td>{user.email}</td>
      <td>
        <Button onClick={() => onSelect(user.id)}>Select</Button>
      </td>
    </tr>
  )
})

// When memoizing, callbacks passed as props must also be stable
function UserTable({ users }: { users: User[] }) {
  const [selectedId, setSelectedId] = useState<string | null>(null)

  // useCallback so UserRow's memo is not broken by a new function reference
  const handleSelect = useCallback((id: string) => {
    setSelectedId(id)
  }, [])  // empty deps — setSelectedId is stable

  return (
    <table>
      {users.map((user) => (
        <UserRow key={user.id} user={user} onSelect={handleSelect} />
      ))}
    </table>
  )
}
```

### useMemo — only for expensive computations

```tsx
// WRONG — useMemo on cheap operations adds overhead, not benefit
const fullName = useMemo(() => `${first} ${last}`, [first, last])
const isAdmin = useMemo(() => user.role === "admin", [user.role])

// RIGHT — useMemo only when computation is measurably expensive
const sortedAndFilteredUsers = useMemo(() => {
  // Filtering + sorting 10,000+ records — worth memoizing
  return users
    .filter((u) => u.name.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => a.name.localeCompare(b.name))
}, [users, search])
```

### Avoiding unnecessary re-renders with state structure

```tsx
// WRONG — single state object causes full re-render on any field change
const [form, setForm] = useState({ name: "", email: "", role: "viewer" })

// A change to `name` re-renders everything that reads `form`
setForm((f) => ({ ...f, name: "Jane" }))

// RIGHT — split state by update frequency
const [name, setName] = useState("")
const [email, setEmail] = useState("")
const [role, setRole] = useState<Role>("viewer")
// Or better — use React Hook Form, which handles this internally
```

### Avoid context re-render storms

```tsx
// WRONG — one context with everything causes all consumers to re-render on any change
const AppContext = createContext({ user, theme, sidebar, notifications })

// RIGHT — split by update frequency
const UserContext = createContext(user)        // changes rarely
const ThemeContext = createContext(theme)       // changes rarely
const SidebarContext = createContext(sidebar)   // changes on toggle
const NotificationsContext = createContext(...)  // changes often
```

---

## Part 7 — List Virtualization

For lists of 100+ items that render complex rows. Never render all items into the DOM.

```bash
pnpm add @tanstack/react-virtual
```

```tsx
// src/features/users/components/VirtualizedUserList.tsx
"use client"

import { useVirtualizer } from "@tanstack/react-virtual"
import { useRef } from "react"

import { UserRow } from "./UserRow"
import type { User } from "@/features/users/types"

interface VirtualizedUserListProps {
  users: User[]
}

export function VirtualizedUserList({ users }: VirtualizedUserListProps) {
  const parentRef = useRef<HTMLDivElement>(null)

  const virtualizer = useVirtualizer({
    count: users.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 64,          // estimated row height in px
    overscan: 5,                     // render 5 extra rows outside viewport
  })

  return (
    <div
      ref={parentRef}
      className="overflow-auto"
      style={{ height: "600px" }}
    >
      <div style={{ height: `${virtualizer.getTotalSize()}px`, position: "relative" }}>
        {virtualizer.getVirtualItems().map((virtualItem) => {
          const user = users[virtualItem.index]
          if (!user) return null

          return (
            <div
              key={virtualItem.key}
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                width: "100%",
                height: `${virtualItem.size}px`,
                transform: `translateY(${virtualItem.start}px)`,
              }}
            >
              <UserRow user={user} />
            </div>
          )
        })}
      </div>
    </div>
  )
}
```

**When to virtualize:**
- Simple rows (text only): 500+ items
- Complex rows (images, nested components): 100+ items
- Infinite scroll feeds: always

---

## Part 8 — Caching Strategy

### Next.js caching layers

```tsx
// Server Component data fetch — dynamic by default in Next.js 15+
const user = await getUser(id)

// Revalidate on a schedule (ISR) — use 'use cache' + cacheLife on the function
// 'use cache' applies to the enclosing function scope
'use cache'
import { cacheLife, cacheTag } from 'next/cache'

async function getProductsSection() {
  cacheLife({ stale: 60, revalidate: 300, expire: 3600 })  // stale 60s, revalidate up to 5min
  cacheTag('products')
  const { data } = await apiClient.get("/products")
  return data
}

// Never cache (dynamic data) — default behavior; no directive needed
async function getNotifications() {
  const { data } = await apiClient.get("/notifications")
  return data
}
```

> **Note:** `next: { revalidate }` and `cache: "no-store"` are native `fetch()` options — axios ignores them. Use `'use cache'` + `cacheLife()` for server-side caching with axios.

### Cache invalidation with Server Actions

```tsx
// src/features/users/actions/create-user.action.ts
"use server"

import { revalidatePath, revalidateTag } from "next/cache"

export async function createUserAction(formData: FormData) {
  await createUser(data)

  // Invalidate cached pages that show users
  revalidatePath("/users")           // specific path
  revalidateTag("users", "max")     // all fetches tagged with "users" (second arg required in Next.js 16)
}
```

### TanStack Query staleTime strategy

```tsx
// Data that changes rarely — long staleTime
export function useAppConfig() {
  return useQuery({
    queryKey: ["config"],
    queryFn: getConfig,
    staleTime: 60 * 60 * 1000,     // 1 hour — config changes rarely
    gcTime: 24 * 60 * 60 * 1000,   // keep in memory 24 hours
  })
}

// Data that changes on user action — medium staleTime
export function useUsers() {
  return useQuery({
    queryKey: userKeys.lists(),
    queryFn: getUsers,
    staleTime: 5 * 60 * 1000,      // 5 minutes
  })
}

// Real-time data — short staleTime with polling
export function useActiveUsers() {
  return useQuery({
    queryKey: ["users", "active"],
    queryFn: getActiveUsers,
    staleTime: 0,                   // always refetch
    refetchInterval: 30_000,        // poll every 30 seconds
    refetchIntervalInBackground: false,
  })
}
```

---

## Part 9 — Network Optimization

### Prefetching

```tsx
// Prefetch on hover — load data before the user clicks
import { useQueryClient } from "@tanstack/react-query"

function UserTableRow({ user }: { user: User }) {
  const queryClient = useQueryClient()

  const prefetchUser = () => {
    queryClient.prefetchQuery({
      queryKey: userKeys.detail(user.id),
      queryFn: () => getUser(user.id),
      staleTime: 10 * 60 * 1000,
    })
  }

  return (
    <tr onFocus={prefetchUser} onMouseEnter={prefetchUser}>
      <td>
        <Link href={`/users/${user.id}`}>{user.name}</Link>
      </td>
    </tr>
  )
}
```

### Parallel data fetching in Server Components

```tsx
// WRONG — sequential, each awaits the previous (waterfall)
export default async function DashboardPage() {
  const stats = await getStats()         // waits
  const activity = await getActivity()  // waits for stats
  const team = await getTeam()          // waits for activity
  // Total time = stats + activity + team
}

// RIGHT — parallel fetching with Promise.all
export default async function DashboardPage() {
  const [stats, activity, team] = await Promise.all([
    getStats(),
    getActivity(),
    getTeam(),
  ])
  // Total time = max(stats, activity, team)
}

// EVEN BETTER — parallel + streaming (data shown as each resolves)
export default function DashboardPage() {
  return (
    <>
      <Suspense fallback={<StatsSkeleton />}>
        <StatsSection />     {/* fetches internally, streams when ready */}
      </Suspense>
      <Suspense fallback={<ActivitySkeleton />}>
        <ActivitySection />  {/* fetches independently, streams when ready */}
      </Suspense>
    </>
  )
}
```

### Request deduplication

TanStack Query deduplicates parallel calls with the same key automatically. Next.js deduplicates `fetch()` calls within a single render pass. Use these instead of manual caching.

---

## Part 10 — CLS (Layout Shift) Prevention

```tsx
// WRONG — no dimensions, image causes layout shift when it loads
<img src={product.imageUrl} alt="Product" />

// RIGHT — explicit dimensions prevent layout shift
<Image alt="Product" height={400} src={product.imageUrl} width={600} />

// WRONG — dynamic content pushes other elements down
function NotificationBanner() {
  const { data } = useNotifications()
  if (!data) return null  // appears and shifts content down
  return <div className="bg-yellow-100">{data.message}</div>
}

// RIGHT — reserve space with consistent height
function NotificationBanner() {
  const { data } = useNotifications()
  return (
    <div className="h-10">   {/* always occupies space */}
      {data && <div className="bg-yellow-100">{data.message}</div>}
    </div>
  )
}

// WRONG — font swap causes text to reflow
// @import url(https://fonts.googleapis.com/...)

// RIGHT — next/font prevents CLS from font swap
const inter = Inter({ subsets: ["latin"], display: "swap" })
```

---

## Part 11 — INP (Interaction Responsiveness)

Keep the main thread free during user interactions.

```tsx
// WRONG — synchronous expensive work blocks the interaction response
function handleSearch(query: string) {
  const results = heavySearch(allItems, query)  // blocks main thread
  setResults(results)
}

// RIGHT — defer expensive work with useTransition
import { useTransition } from "react"

function SearchInput({ items }: { items: Item[] }) {
  const [query, setQuery] = useState("")
  const [results, setResults] = useState(items)
  const [isPending, startTransition] = useTransition()

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const value = e.target.value
    setQuery(value)  // immediate — input stays responsive

    startTransition(() => {
      setResults(heavySearch(items, value))  // deferred — won't block input
    })
  }

  return (
    <>
      <Input value={query} onChange={handleChange} />
      {isPending && <Spinner />}
      <ResultsList results={results} />
    </>
  )
}

// For truly CPU-heavy work — offload to a Web Worker
// src/workers/search.worker.ts
self.onmessage = ({ data: { items, query } }) => {
  const results = items.filter((item) =>
    item.name.toLowerCase().includes(query.toLowerCase()),
  )
  self.postMessage(results)
}
```

---

## Part 12 — View Transitions

React 19.3 ships a stable `<ViewTransition>` component for animated navigations. Pairs with Next.js 16 Instant Navigations.

```tsx
import { ViewTransition } from 'react'

// Wrap content that should animate during route transitions
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <ViewTransition>
      <main>{children}</main>
    </ViewTransition>
  )
}
```

Add CSS for the transition:

```css
::view-transition-old(root) {
  animation: slide-out 200ms ease;
}
::view-transition-new(root) {
  animation: slide-in 200ms ease;
}
/* Always guard with prefers-reduced-motion */
@media (prefers-reduced-motion: reduce) {
  ::view-transition-old(root),
  ::view-transition-new(root) {
    animation: none;
  }
}
```

**Rules:**
- Always add `prefers-reduced-motion` guard — View Transitions can trigger vestibular issues
- Keep transitions under 200ms for navigations
- Use `motion-safe:` Tailwind prefix for JS-triggered animations

---

## Part 13 — Bundle Size Optimization

### Tree-shakeable imports

```tsx
// WRONG — imports the entire library
import _ from "lodash"
const result = _.groupBy(items, "category")

// RIGHT — import only what you need
import groupBy from "lodash/groupBy"
const result = groupBy(items, "category")

// EVEN BETTER — replace lodash with native JS where possible
const result = Object.groupBy(items, (item) => item.category)

// WRONG — date-fns barrel import
import { format, parseISO, addDays } from "date-fns"  // OK if tree-shaken
// but verify in bundle analyzer that only used functions are included

// WRONG — importing icons as a barrel
import { Home, User, Settings } from "lucide-react"  // fine — lucide is tree-shakeable

// WRONG — re-exporting everything in barrel files breaks tree-shaking
// src/components/index.ts
export * from "./Button"
export * from "./Input"
export * from "./Card"
// Every page now bundles every component even if only Button is used

// RIGHT — import directly from the file
import { Button } from "@/components/ui/button"
```

### Analyzing and reducing bundle size

```tsx
// next.config.ts — log bundle sizes per package
export default {
  experimental: {
    optimizePackageImports: ["lucide-react", "@radix-ui/react-icons", "date-fns"],
  },
}
```

Run bundle analysis and look for:
- Duplicate packages (two versions of the same library)
- Large packages that could be replaced (`moment` → `date-fns`, `lodash` → native)
- Server-only code included in client bundles (DB clients, file system modules)

---

## Part 14 — Script Loading

```tsx
import Script from "next/script"

// Third-party scripts that must load before the page — use sparingly
<Script src="https://cdn.example.com/essential.js" strategy="beforeInteractive" />

// Analytics, chat widgets — load after page is interactive
<Script src="https://analytics.example.com/script.js" strategy="afterInteractive" />

// Scripts that can wait for idle time (low priority)
<Script src="https://cdn.example.com/non-critical.js" strategy="lazyOnload" />

// Inline scripts — use id to deduplicate across renders
<Script id="json-ld" type="application/ld+json">
  {JSON.stringify(structuredData)}
</Script>
```

---

## Anti-Patterns

### Never block the entire page on slow data
```tsx
// WRONG — one slow query blocks all content
export default async function Page() {
  const slowData = await verySlowQuery()  // 3 seconds
  const fastData = await fastQuery()      // 100ms
  // Everything waits 3 seconds
}

// RIGHT — stream independently
export default function Page() {
  return (
    <>
      <Suspense fallback={<FastSkeleton />}><FastSection /></Suspense>
      <Suspense fallback={<SlowSkeleton />}><SlowSection /></Suspense>
    </>
  )
}
```

### Never put everything in Client Components
```tsx
// WRONG — "use client" at the top of a data-heavy component tree
// sends all data fetching logic to the browser
"use client"
export default function ProductList() {
  const [products, setProducts] = useState([])
  useEffect(() => {
    fetch("/api/products").then(r => r.json()).then(setProducts)
  }, [])
}

// RIGHT — Server Component fetches, Client Component interacts
export default async function ProductList() {
  const products = await getProducts()           // server, zero JS
  return <ProductGrid products={products} />     // server, zero JS
}

// Only the interactive part is client
"use client"
function AddToCartButton({ id }: { id: string }) {
  const { mutate } = useAddToCart()
  return <Button onClick={() => mutate(id)}>Add to cart</Button>
}
```

### Never use layout effect for data fetching
```tsx
// WRONG — useLayoutEffect blocks painting
useLayoutEffect(() => {
  fetch("/api/data").then(...)
}, [])

// RIGHT — useEffect for async operations
useEffect(() => {
  fetch("/api/data").then(...)
}, [])
// EVEN BETTER — TanStack Query
const { data } = useQuery(...)
```

### Never import heavy libraries in layout files
```tsx
// WRONG — layout loads on every route, heavy library bundled everywhere
// src/app/layout.tsx
import { Chart } from "chart.js"           // 200kb — loaded on every page

// RIGHT — import heavy libraries only in the specific component that uses them
// src/features/analytics/components/RevenueChart.tsx
import { Chart } from "chart.js"           // only loaded on analytics pages
```

### Never ignore the sizes prop on responsive images
```tsx
// WRONG — browser downloads 1920px image even on mobile
<Image alt="Hero" height={400} src={heroUrl} width={1920} />

// RIGHT — browser picks the right size for the viewport
<Image
  alt="Hero"
  height={400}
  sizes="(max-width: 768px) 100vw, (max-width: 1200px) 75vw, 1200px"
  src={heroUrl}
  width={1920}
/>
```

---

## Performance Optimization Checklist

Before shipping any feature, verify these baseline items. Run the profiler only if a problem is found.

**Bundle:**
- [ ] Bundle analyzer run — no duplicate packages, no server-only modules in client bundle
- [ ] Heavy third-party libraries imported as dynamic imports with loading fallback
- [ ] No barrel `export *` files in `src/components/`
- [ ] If needed and supported, `experimental.optimizePackageImports` is verified against installed Next.js version and measured

**Server / Client split:**
- [ ] All data-fetching components are Server Components — no `useEffect` data fetching
- [ ] `"use client"` pushed to leaf components that need interactivity
- [ ] No heavy client-side libraries in Server Components

**Images:**
- [ ] All content images use `next/image`, never `<img>`
- [ ] LCP image has `priority` prop
- [ ] All responsive images have `sizes` prop
- [ ] Remote image domains declared in `next.config.ts`

**Fonts:**
- [ ] All fonts loaded with `next/font` — no `@import` in CSS
- [ ] Only used font weights loaded
- [ ] `display: "swap"` on all font declarations

**Rendering:**
- [ ] `reactCompiler: true` in `next.config.ts` — if enabled, manual `React.memo`/`useMemo`/`useCallback` for performance is not needed
- [ ] No `Promise.all` waterfall in page-level Server Components — parallel fetches or streaming
- [ ] Long lists (100+ complex rows) use `@tanstack/react-virtual`
- [ ] Interactions above 200ms use `useTransition` to keep input responsive
- [ ] View Transitions use `<ViewTransition>` from React 19.3 with `prefers-reduced-motion` guard

**Caching:**
- [ ] TanStack Query `staleTime` set explicitly on every query — not relying on global default
- [ ] Server Component fetches use appropriate `revalidate` value — not all dynamic
- [ ] Server Actions call `revalidatePath` or `revalidateTag` after mutations

**CLS:**
- [ ] All images have explicit `width` and `height` or use `fill` with sized container
- [ ] Dynamic content areas (banners, notifications) have fixed height reserved
- [ ] No `@import url(fonts.googleapis.com)` — only `next/font`

**Web Vitals:**
- [ ] `useReportWebVitals` configured and reporting to analytics
- [ ] Lighthouse score above 90 on a production build (not dev mode)

## Performance acceptance gate

Record baseline and candidate results on representative devices and traffic. Use p75 field LCP ≤2.5s, INP ≤200ms and CLS ≤0.1; lab measurements diagnose rather than replace field data. Define route-specific JS, image and API budgets. React Compiler, ViewTransition, Turbopack, worker offload and cache changes require installed-version checks, measured benefits and a fallback. No arbitrary bundle or throughput claims. [Core Web Vitals](https://web.dev/articles/vitals), [optimizePackageImports](https://nextjs.org/docs/app/api-reference/config/next-config-js/optimizePackageImports).
