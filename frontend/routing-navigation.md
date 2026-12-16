# Routing & Navigation Skill

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

## Purpose
This skill defines how routes are structured, how navigation works, how auth is enforced, and how loading/error states are handled per route in a Next.js 16 App Router application. These patterns are non-negotiable — deviating from them creates inconsistent behavior and security gaps.

---

## App Router Mental Model

The App Router uses the filesystem as the router. Every folder is a route segment. Special files control what renders at each segment.

```
src/app/
├── layout.tsx          ← root layout (always rendered, persists across navigations)
├── page.tsx            ← / (home)
├── loading.tsx         ← loading UI for / and all children
├── error.tsx           ← error boundary for / and all children
├── not-found.tsx       ← 404 for / and all children
├── proxy.ts             ← runs before every request (auth, redirects) [Next.js 16]
│
├── (auth)/             ← route group — no URL segment, shared layout
│   ├── layout.tsx      ← layout for auth pages only (centered card)
│   ├── login/
│   │   └── page.tsx    ← /login
│   └── register/
│       └── page.tsx    ← /register
│
├── (app)/              ← route group — authenticated area
│   ├── layout.tsx      ← layout for app pages (sidebar + header)
│   ├── dashboard/
│   │   ├── page.tsx    ← /dashboard
│   │   ├── loading.tsx ← skeleton specific to dashboard
│   │   └── error.tsx   ← error UI specific to dashboard
│   ├── users/
│   │   ├── page.tsx    ← /users
│   │   ├── [id]/
│   │   │   ├── page.tsx      ← /users/[id]
│   │   │   └── edit/
│   │   │       └── page.tsx  ← /users/[id]/edit
│   │   └── new/
│   │       └── page.tsx      ← /users/new
│   └── settings/
│       └── page.tsx    ← /settings
```

**Key rules:**
- Route groups `(name)` organize routes without affecting the URL
- Every authenticated route lives inside `(app)/`
- Every public/auth route lives inside `(auth)/`
- Layouts persist — their state is NOT reset on navigation between routes in the same layout

---

## Route File Reference

| File | Purpose | Notes |
|------|---------|-------|
| `page.tsx` | The UI for this route segment | Required for a route to be accessible |
| `layout.tsx` | Wraps the page and all nested pages | Persists on navigation — does not re-render |
| `template.tsx` | Like layout but re-renders on navigation | Use for animations, per-page effects |
| `loading.tsx` | Suspense fallback shown while page data loads | Wraps page in `<Suspense>` automatically |
| `error.tsx` | Error boundary for this segment and children | Must be a Client Component |
| `not-found.tsx` | Rendered when `notFound()` is called | Customise per segment |
| `route.ts` | API route handler (no UI) | For backend API endpoints |
| `proxy.ts` | Runs before every matching request | Lives at `src/` root, not inside `app/` |

---

## Layer 1 — Layouts

### Root Layout

```tsx
// src/app/layout.tsx
import type { Metadata } from "next"
import { Geist } from "next/font/google"

import { QueryProvider } from "@/components/shared/query-provider"
import { Toaster } from "@/components/ui/sonner"

import "./globals.css"

const geist = Geist({ subsets: ["latin"], variable: "--font-geist" })

export const metadata: Metadata = {
  title: { template: "%s | AppName", default: "AppName" },
  description: "Your app description",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${geist.variable} font-sans antialiased`}>
        <QueryProvider>
          {children}
          <Toaster />
        </QueryProvider>
      </body>
    </html>
  )
}
```

### Auth Layout (unauthenticated pages)

```tsx
// src/app/(auth)/layout.tsx
export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/40">
      <div className="w-full max-w-md px-4">
        {children}
      </div>
    </div>
  )
}
```

### App Layout (authenticated pages)

```tsx
// src/app/(app)/layout.tsx
import { redirect } from "next/navigation"

import { AppSidebar } from "@/components/shared/app-sidebar"
import { AppHeader } from "@/components/shared/app-header"
import { getServerSession } from "@/features/auth/server/get-server-session"

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const session = await getServerSession()

  if (!session) {
    redirect("/login")
  }

  return (
    <div className="flex h-screen overflow-hidden">
      <AppSidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <AppHeader user={session.user} />
        <main className="flex-1 overflow-y-auto p-6">
          {children}
        </main>
      </div>
    </div>
  )
}
```

**Layout rules:**
1. Never fetch data in the root layout — it runs on every route
2. Auth check in the app layout — single enforcement point for all authenticated routes
3. Providers (QueryProvider, ThemeProvider) in the root layout only
4. Layout state persists on navigation — do not rely on layouts re-running

---

## Layer 2 — Proxy (Optimistic Redirect)

Proxy is an optimistic UX redirect, not a security boundary. Enforce authentication and authorization at each sensitive data access, route handler and Server Action. Next.js 16 Proxy uses the Node.js runtime; verify your deployed version.

```ts
// src/proxy.ts
import { type NextRequest, NextResponse } from "next/server"

// Routes that require authentication
const protectedRoutes = ["/dashboard", "/users", "/settings"]

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl
  const token = request.cookies.get("access_token")?.value

  const isProtectedRoute = protectedRoutes.some((route) => (pathname === route || pathname.startsWith(route + "/")))

  // No token + protected route → redirect to login with return URL
  if (!token && isProtectedRoute) {
    const loginUrl = new URL("/login", request.url)
    loginUrl.searchParams.set("callbackUrl", pathname)
    return NextResponse.redirect(loginUrl)
  }

  // A present cookie may be invalid; do not redirect away from login on that basis.
  return NextResponse.next()
}

export const config = {
  // Run middleware on all routes except static files and API routes
  matcher: ["/((?!_next/static|_next/image|favicon.ico|api/).*)"],
}
```

**Proxy rules:**
1. Proxy should use cheap optimistic checks; a cookie's presence is not valid authentication
2. Keep proxy fast — no DB calls, no external fetches
3. Always set a `callbackUrl` on login redirect so users return after auth
4. `config.matcher` must exclude static assets — proxy on images causes 404s

---

## Layer 3 — Loading States

### Route-level loading (automatic Suspense)

```tsx
// src/app/(app)/users/loading.tsx
import { Skeleton } from "@/components/ui/skeleton"

export default function UsersLoading() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-9 w-24" />
      </div>
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton className="h-16 w-full rounded-lg" key={i} />
        ))}
      </div>
    </div>
  )
}
```

### Nested Suspense for granular loading

Do not wait for all data before rendering any UI. Stream parts of the page independently.

```tsx
// src/app/(app)/dashboard/page.tsx
import { Suspense } from "react"

import { StatsCardsSkeleton } from "@/features/dashboard/components/StatsCardsSkeleton"
import { RecentActivitySkeleton } from "@/features/dashboard/components/RecentActivitySkeleton"
import { StatsCards } from "@/features/dashboard/components/StatsCards"
import { RecentActivity } from "@/features/dashboard/components/RecentActivity"

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Dashboard</h1>

      {/* Stats load independently of activity */}
      <Suspense fallback={<StatsCardsSkeleton />}>
        <StatsCards />
      </Suspense>

      <Suspense fallback={<RecentActivitySkeleton />}>
        <RecentActivity />
      </Suspense>
    </div>
  )
}
```

---

## Layer 4 — Error States

```tsx
// src/app/(app)/users/error.tsx
"use client"  // error.tsx must be a Client Component

import { useEffect } from "react"
import { AlertCircle } from "lucide-react"

import { Button } from "@/components/ui/button"

interface ErrorPageProps {
  error: Error & { digest?: string }
  reset: () => void
}

export default function UsersError({ error, reset }: ErrorPageProps) {
  useEffect(() => {
    // Log to error tracking service (Sentry, etc.)
    console.error(error)
  }, [error])

  return (
    <div className="flex flex-col items-center gap-4 py-16 text-center">
      <AlertCircle className="h-12 w-12 text-destructive" />
      <h2 className="text-lg font-semibold">Something went wrong</h2>
      <p className="max-w-md text-sm text-muted-foreground">
        {error.message || "An unexpected error occurred loading this page."}
      </p>
      <Button variant="outline" onClick={reset}>
        Try again
      </Button>
    </div>
  )
}
```

> **Next.js 16:** `catchError()` from `next/error` is a function-based alternative to a class-component `ErrorBoundary` that correctly handles `notFound()` and `redirect()` without interference. Use it instead of a manual class ErrorBoundary in Next.js 16+.
>
> ```ts
> import { catchError } from 'next/error'
> ```

### Built-in offline detection

```tsx
// Next.js 16 built-in — no custom hook needed
import { useOffline } from 'next/offline'

export function OfflineBanner() {
  const isOffline = useOffline()
  if (!isOffline) return null
  return (
    <div role="alert" aria-live="assertive" className="bg-destructive text-destructive-foreground px-4 py-2 text-center text-sm">
      You are offline — changes will not be saved
    </div>
  )
}
```

---

```tsx
// src/app/not-found.tsx — global 404
import Link from "next/link"

import { Button } from "@/components/ui/button"

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 text-center">
      <p className="text-6xl font-bold text-muted-foreground">404</p>
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="text-muted-foreground">The page you are looking for does not exist.</p>
      <Button asChild>
        <Link href="/dashboard">Go to dashboard</Link>
      </Button>
    </div>
  )
}
```

---

## Layer 5 — Navigation Patterns

### Link — always prefer over useRouter for navigation

```tsx
import Link from "next/link"

// Basic link
<Link href="/users">Users</Link>

// Dynamic link
<Link href={`/users/${user.id}`}>View profile</Link>

// Link with prefetch disabled (for rarely visited pages)
<Link href="/admin/settings" prefetch={false}>Admin settings</Link>

// Link that opens in new tab
<Link href="https://docs.example.com" rel="noopener noreferrer" target="_blank">
  Documentation
</Link>

// Button that navigates — use asChild pattern from shadcn
<Button asChild>
  <Link href="/users/new">New User</Link>
</Button>
```

### Active link — NavLink pattern

```tsx
// src/components/shared/nav-link.tsx
"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import { cn } from "@/lib/utils"

interface NavLinkProps {
  href: string
  children: React.ReactNode
  exact?: boolean
  className?: string
  activeClassName?: string
}

export function NavLink({
  href,
  children,
  exact = false,
  className,
  activeClassName = "bg-accent text-accent-foreground font-medium",
}: NavLinkProps) {
  const pathname = usePathname()
  const isActive = exact ? pathname === href : pathname.startsWith(href)

  return (
    <Link
      aria-current={isActive ? "page" : undefined}
      className={cn(
        "flex items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors hover:bg-accent",
        isActive ? activeClassName : "text-muted-foreground",
        className,
      )}
      href={href}
    >
      {children}
    </Link>
  )
}
```

### Programmatic navigation

```tsx
"use client"

import { useRouter } from "next/navigation"

function CreateUserButton() {
  const router = useRouter()

  async function handleCreate() {
    const user = await createUser(payload)
    // Navigate after async action
    router.push(`/users/${user.id}`)
    // Or replace (no back button)
    router.replace("/users")
    // Or refresh server components without full navigation
    router.refresh()
  }

  return <Button onClick={handleCreate}>Create</Button>
}
```

### Server-side redirects

```tsx
// In Server Components and Server Actions
import { redirect, notFound, permanentRedirect } from "next/navigation"

// Temporary redirect (307)
redirect("/login")

// Permanent redirect (308) — for moved pages
permanentRedirect("/users/new-path")

// Trigger the nearest not-found.tsx
notFound()
```

**Navigation rules:**
1. Use `<Link>` for navigation — `useRouter.push` only after async operations
2. Never call `redirect()` inside a try/catch — it throws internally and catch will swallow it
3. `router.refresh()` re-fetches server components without losing client state (scroll, form values)
4. Use `prefetch={false}` on links in long lists to avoid prefetching dozens of pages

---

## Layer 6 — Dynamic Routes

```tsx
// src/app/(app)/users/[id]/page.tsx
import { notFound } from "next/navigation"

import { getUser } from "@/features/users/api/users.api"
import { UserProfile } from "@/features/users/components/UserProfile"

interface UserPageProps {
  params: Promise<{ id: string }>
}

export default async function UserPage({ params }: UserPageProps) {
  const { id } = await params

  // Validate the id format before fetching
  if (!id.match(/^[a-zA-Z0-9_-]+$/)) {
    notFound()
  }

  try {
    const user = await getUser(id)
    return <UserProfile user={user} />
  } catch (error) {
    const apiError = error as { isNotFound?: boolean }
    if (apiError.isNotFound) notFound()
    throw error
  }
}

export async function generateMetadata({ params }: UserPageProps) {
  const { id } = await params
  try {
    const user = await getUser(id)
    return { title: user.name }
  } catch {
    return { title: "User" }
  }
}

// Optional: pre-generate known pages at build time
export async function generateStaticParams() {
  const { data: users } = await getUsers({ pageSize: 100 })
  return users.map((user) => ({ id: user.id }))
}
```

### Catch-all routes

```tsx
// src/app/(app)/docs/[...slug]/page.tsx
interface DocsPageProps {
  params: Promise<{ slug: string[] }>
}

export default async function DocsPage({ params }: DocsPageProps) {
  const { slug } = await params
  // slug = ["getting-started", "installation"] for /docs/getting-started/installation
  const path = slug.join("/")
  // ...
}
```

### Root params (Next.js 16)

Access top-level dynamic segments from any Server Component — no prop drilling through layout chains.

```ts
// src/app/[lang]/(app)/users/page.tsx — accessing [lang] from a deeply nested component
import { lang } from 'next/root-params'

export default async function DeepComponent() {
  const { lang: locale } = await lang()
  // locale = "en" | "fr" etc. — available anywhere in the tree
}
```

---

## Layer 7 — Parallel Routes

Use for dashboard panels, split views, or modals that show alongside the current page without full navigation.

```
src/app/(app)/
├── layout.tsx
├── page.tsx
├── @sidebar/              ← named slot
│   ├── default.tsx        ← shown when no specific slot content matches
│   └── users/
│       └── page.tsx       ← shown at /users, renders in @sidebar slot
└── @main/
    ├── default.tsx
    └── users/
        └── page.tsx
```

```tsx
// src/app/(app)/layout.tsx
export default function Layout({
  children,
  sidebar,
  main,
}: {
  children: React.ReactNode
  sidebar: React.ReactNode
  main: React.ReactNode
}) {
  return (
    <div className="flex h-screen">
      <aside className="w-64 border-r">{sidebar}</aside>
      <main className="flex-1">{main ?? children}</main>
    </div>
  )
}
```

---

## Layer 8 — Intercepting Routes (Modal Routes)

Show a route as a modal when navigated to from within the app, but show the full page when accessed directly (e.g. shared link, page refresh).

```
src/app/(app)/users/
├── page.tsx                    ← /users — full list
├── [id]/
│   └── page.tsx                ← /users/[id] — full profile page
└── (.)[id]/                    ← intercept /users/[id] when navigated from /users
    └── page.tsx                ← renders as modal overlay on the list
```

```tsx
// src/app/(app)/users/(.)[ id]/page.tsx
import { UserProfileModal } from "@/features/users/components/UserProfileModal"

interface InterceptedUserPageProps {
  params: Promise<{ id: string }>
}

export default async function InterceptedUserPage({ params }: InterceptedUserPageProps) {
  const { id } = await params
  const user = await getUser(id)

  return <UserProfileModal user={user} />
}
```

```tsx
// src/features/users/components/UserProfileModal.tsx
"use client"

import { useRouter } from "next/navigation"

import { Dialog, DialogContent } from "@/components/ui/dialog"
import type { User } from "@/features/users/types"

export function UserProfileModal({ user }: { user: User }) {
  const router = useRouter()

  return (
    <Dialog defaultOpen onOpenChange={(open) => !open && router.back()}>
      <DialogContent className="max-w-2xl">
        <UserProfile user={user} />
      </DialogContent>
    </Dialog>
  )
}
```

---

## Layer 9 — Search Params (URL State)

```tsx
// src/app/(app)/users/page.tsx
interface UsersPageProps {
  searchParams: Promise<{
    search?: string
    role?: string
    page?: string
  }>
}

export default async function UsersPage({ searchParams }: UsersPageProps) {
  const params = await searchParams

  const filters = {
    search: params.search ?? "",
    role: params.role ?? "all",
    page: Number(params.page ?? "1"),
  }

  return (
    <div>
      <UsersFilters initialFilters={filters} />
      <Suspense fallback={<UserListSkeleton />} key={JSON.stringify(filters)}>
        <UserListServer filters={filters} />
      </Suspense>
    </div>
  )
}
```

```tsx
// src/features/users/components/UsersFilters.tsx — client-side filter updates
"use client"

import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { useCallback } from "react"
import { useDebouncedCallback } from "use-debounce"

interface UsersFiltersProps {
  initialFilters: { search: string; role: string; page: number }
}

export function UsersFilters({ initialFilters }: UsersFiltersProps) {
  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()

  const updateFilter = useCallback(
    (key: string, value: string) => {
      const params = new URLSearchParams(searchParams.toString())
      if (value) {
        params.set(key, value)
      } else {
        params.delete(key)
      }
      params.set("page", "1")  // reset page on filter change
      router.push(`${pathname}?${params.toString()}`, { scroll: false })
    },
    [router, pathname, searchParams],
  )

  // Debounce search to avoid a request on every keystroke
  const handleSearch = useDebouncedCallback(
    (value: string) => updateFilter("search", value),
    300,
  )

  return (
    <div className="flex gap-3">
      <Input
        defaultValue={initialFilters.search}
        placeholder="Search users..."
        onChange={(e) => handleSearch(e.target.value)}
      />
      <RoleFilter
        value={initialFilters.role}
        onChange={(value) => updateFilter("role", value)}
      />
    </div>
  )
}
```

**Search param rules:**
1. `key={JSON.stringify(filters)}` on `<Suspense>` forces a new loading state when filters change
2. Always reset `page` to `1` when other filters change
3. Debounce text search — 300ms default
4. `scroll: false` on `router.push` for filter updates — prevents scrolling to top

---

## Layer 10 — Breadcrumbs

```tsx
// src/components/shared/breadcrumbs.tsx
"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { ChevronRight, Home } from "lucide-react"
import { Fragment } from "react"

// Map path segments to human-readable labels
const SEGMENT_LABELS: Record<string, string> = {
  users: "Users",
  settings: "Settings",
  dashboard: "Dashboard",
  edit: "Edit",
  new: "New",
}

export function Breadcrumbs() {
  const pathname = usePathname()
  const segments = pathname.split("/").filter(Boolean)

  const crumbs = segments.map((segment, index) => {
    const href = `/${segments.slice(0, index + 1).join("/")}`
    // Dynamic segments (IDs) shown as truncated value, not label
    const label = SEGMENT_LABELS[segment] ?? segment
    const isLast = index === segments.length - 1

    return { href, label, isLast }
  })

  if (crumbs.length === 0) return null

  return (
    <nav aria-label="Breadcrumb">
      <ol className="flex items-center gap-1 text-sm text-muted-foreground">
        <li>
          <Link aria-label="Home" className="hover:text-foreground" href="/dashboard">
            <Home className="h-4 w-4" />
          </Link>
        </li>
        {crumbs.map(({ href, label, isLast }) => (
          <Fragment key={href}>
            <li aria-hidden>
              <ChevronRight className="h-3 w-3" />
            </li>
            <li>
              {isLast ? (
                <span aria-current="page" className="font-medium text-foreground">
                  {label}
                </span>
              ) : (
                <Link className="hover:text-foreground" href={href}>
                  {label}
                </Link>
              )}
            </li>
          </Fragment>
        ))}
      </ol>
    </nav>
  )
}
```

---

## Layer 11 — Route Metadata

```tsx
// Static metadata
export const metadata: Metadata = {
  title: "Users",
  description: "Manage your team members",
  openGraph: {
    title: "Users",
    description: "Manage your team members",
  },
}

// Dynamic metadata (from fetched data)
export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params
  const user = await getUser(id).catch(() => null)

  if (!user) return { title: "User not found" }

  return {
    title: user.name,
    description: `Profile for ${user.name}`,
    openGraph: {
      title: user.name,
      images: user.avatarUrl ? [{ url: user.avatarUrl }] : [],
    },
  }
}
```

---

## Layer 12 — Server Actions (Form Navigation)

For forms that navigate after submission — use Server Actions instead of API calls.

```tsx
// src/features/users/actions/create-user.action.ts
"use server"

import { redirect } from "next/navigation"
import { z } from "zod"

import { fail } from "@/lib/action-result"
import { getServerSession } from "@/features/auth/server/get-server-session"
import { createUser } from "@/features/users/api/users.api"

const schema = z.object({
  name: z.string().min(2),
  email: z.email(),
  role: z.enum(["admin", "editor", "viewer"]),
})

export async function createUserAction(formData: FormData) {
  // Auth check FIRST — before any validation or processing
  const session = await getServerSession()
  if (!session) redirect("/login")

  const result = schema.safeParse({
    name: formData.get("name"),
    email: formData.get("email"),
    role: formData.get("role"),
  })

  if (!result.success) {
    return fail("Validation failed", z.flattenError(result.error).fieldErrors)
  }

  let userId: string
  try {
    const user = await createUser(result.data)
    userId = user.id
  } catch {
    return fail("Failed to create user. Please try again.")
  }

  redirect(`/users/${userId}`)  // outside try/catch — redirect throws internally
}
```

### Cache invalidation in Server Actions (Next.js 16)

Use `updateTag()` inside Server Actions for read-your-writes cache invalidation. Use `revalidateTag(tag, 'max')` wherever stale-while-revalidate is desired; it also works in Server Actions.

```ts
'use server'
import { updateTag } from 'next/cache'

export async function saveUserAction(data: FormData) {
  await apiFor(await requireServerSession()).updateSelf(parseProfile(data))
  updateTag('users')  // invalidates 'user' cache tag, triggers re-fetch without page reload delay
}
```

> `revalidateTag('tag', 'max')` — when using `revalidateTag` outside actions (e.g. in route handlers), pass `'max'` as the second argument. The single-arg form is deprecated in Next.js 16.

### Explicit caching with `'use cache'` directive (Next.js 16)

Enable `cacheComponents: true` before using this model on public data. Pair with `cacheTag()` and `revalidateTag()` for granular invalidation.

```ts
// app/users/page.tsx
'use cache'
import { cacheTag } from 'next/cache'

export default async function UsersPage() {
  cacheTag('users')  // associate this cache entry with the 'users' tag
  const users = await publicApi.listPublishedProfiles()
  return <UserList users={users} />
}
```

To invalidate from a Server Action:
```ts
'use server'
import { revalidateTag } from 'next/cache'

export async function deleteUserAction(id: string) {
  await apiFor(await requireServerSession()).deleteUser(parseUserId(id))
  revalidateTag('users', 'max')  // busts all cache entries tagged 'users'
}
```

**Server Action rules:**
1. Always check auth first — before validation, before any processing
2. Always validate with Zod after auth — never trust `formData` directly
3. `redirect()` must be called outside try/catch — it throws internally
4. Return errors using `fail()` from `@/lib/action-result` — never bespoke `{ error: ... }` shapes, never throw to client
5. Use `updateTag()` for cache invalidation inside actions; `revalidateTag('tag', 'max')` in route handlers
6. Use Server Actions only for navigation-after-submit flows — API mutations use TanStack Query

---

## Anti-Patterns

### Never use `<a>` for internal navigation
```tsx
// WRONG — full page reload, loses React state
<a href="/users">Users</a>

// RIGHT — client-side navigation
<Link href="/users">Users</Link>
```

### Never call redirect() inside try/catch
```tsx
// WRONG — catch swallows the redirect
try {
  await createUser(data)
  redirect("/users")
} catch (error) {
  console.error(error)  // redirect error caught here, navigation never happens
}

// RIGHT — redirect outside try/catch
await createUser(data)
redirect("/users")
```

### Never read searchParams in a layout
```tsx
// WRONG — layouts do not receive searchParams, this silently returns undefined
export default function Layout({ searchParams }: { searchParams: { page: string } }) {
  // searchParams is always undefined in layouts
}

// RIGHT — only pages receive searchParams
export default function Page({ searchParams }: { searchParams: Promise<{ page: string }> }) {}
```

### Never navigate inside a Server Component with useRouter
```tsx
// WRONG — useRouter is a client hook
export default async function ServerPage() {
  const router = useRouter()  // throws — hooks not allowed in Server Components
}

// RIGHT — use redirect() in Server Components
export default async function ServerPage() {
  if (!condition) redirect("/login")
}
```

### Never put every route in one flat directory
```tsx
// WRONG — no grouping, layouts cannot be shared
src/app/
├── dashboard/
├── login/
├── register/
├── users/
└── settings/

// RIGHT — route groups enable shared layouts and clear intent
src/app/
├── (auth)/    ← public pages with centered layout
│   ├── login/
│   └── register/
└── (app)/     ← authenticated pages with app shell
    ├── dashboard/
    ├── users/
    └── settings/
```

### Never block the entire page on slow data
```tsx
// WRONG — entire page shows loading.tsx until ALL data is ready
export default async function DashboardPage() {
  const [stats, activity, notifications] = await Promise.all([
    getStats(), getActivity(), getNotifications(),
  ])
  return <Dashboard activity={activity} notifications={notifications} stats={stats} />
}

// RIGHT — stream each section independently
export default function DashboardPage() {
  return (
    <>
      <Suspense fallback={<StatsSkeleton />}><Stats /></Suspense>
      <Suspense fallback={<ActivitySkeleton />}><Activity /></Suspense>
      <Suspense fallback={<NotificationsSkeleton />}><Notifications /></Suspense>
    </>
  )
}
```

---

## Routing Checklist

Before marking any routing work complete, verify:

- [ ] Auth gateway lives in `src/proxy.ts` (not `middleware.ts`) — exports `proxy` function
- [ ] Protected routes live inside `(app)/` route group
- [ ] Public/auth routes live inside `(auth)/` route group
- [ ] Proxy `config.matcher` excludes `_next/static`, `_next/image`, and `api/`
- [ ] Proxy redirects set `callbackUrl` search param for post-login return
- [ ] Every route segment that fetches data has a `loading.tsx` sibling
- [ ] Every route segment has an `error.tsx` sibling (must be `"use client"`)
- [ ] Dynamic route params are `await`-ed — they are `Promise<{...}>` in Next.js 16
- [ ] `notFound()` called for 404 API responses in page components
- [ ] `generateMetadata` exists for all public-facing pages
- [ ] `<Link>` used for all internal navigation — no `<a>` tags
- [ ] `redirect()` never called inside `try/catch`
- [ ] `updateTag()` used for cache invalidation inside Server Actions; `revalidateTag('tag', 'max')` used in route handlers
- [ ] `'use cache'` pages pair with `cacheTag()` for granular invalidation
- [ ] Search param changes include `page` reset and use `scroll: false`
- [ ] Long lists of links use `prefetch={false}`
- [ ] Slow data sources are wrapped in nested `<Suspense>` — not awaited in parallel at the top
