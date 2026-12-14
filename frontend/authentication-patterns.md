# Authentication Patterns Skill

## Purpose
This skill defines how authentication is built, enforced, and managed across the entire application. Auth touches every layer — middleware, layouts, server components, client components, API calls, and form flows. Getting any layer wrong creates security vulnerabilities or broken user experiences. These patterns are non-negotiable.

---

## Auth Architecture Overview

```
Request
  │
  ├── Middleware (edge)           ← First gate: redirect unauth users before anything renders
  │     └── reads access_token cookie
  │
  ├── App Layout (server)         ← Second gate: validate session, redirect if invalid
  │     └── requireServerSession()
  │
  ├── Server Components           ← Read session for data, never re-validate
  │     └── pass user to client as props
  │
  ├── API Client (client)         ← Attach token to every request, refresh on 401
  │     └── axios interceptors
  │
  └── Permission Guards (client)  ← UI-level role checks, never security boundaries
        └── usePermissions()
```

**Security rule:** Only the server enforces authorization. Client-side permission checks are UX only — they hide buttons, not protect data. The API must enforce every permission server-side.

---

## Token Storage Strategy

| Storage | XSS risk | CSRF risk | Use for |
|---------|----------|-----------|---------|
| `HttpOnly` cookie | None — JS cannot read it | Yes — mitigate with SameSite | Access token (preferred) |
| `SameSite=Strict` cookie | None | None | Access token on same-origin apps |
| Memory (React state) | None | None | Access token (lost on refresh) |
| `localStorage` | High — readable by any JS | None | Never for access tokens |
| `sessionStorage` | High | None | Never for access tokens |

**Decision:** Store access tokens in `HttpOnly`, `SameSite=Lax`, `Secure` cookies. This is the only approach that is both XSS-safe and survives page refresh.

If the backend issues JWT tokens in the response body (not cookies), store in memory only — never `localStorage`.

---

## Auth Library Decision (2026)

| Option | Status | Recommendation |
|--------|--------|----------------|
| Better Auth | Active, Vercel-endorsed | ✅ **Recommended for new projects** |
| Custom JWT | Full control, more code | ✅ For specific requirements |

For new projects in 2026, use **Better Auth**.

---

## Option A: Better Auth

### Install

```bash
pnpm add better-auth
pnpm add -D @better-auth/cli
```

### Configure

```ts
// src/lib/auth.ts
import { betterAuth } from 'better-auth'
import { nextCookies } from 'better-auth/next-js'
import { db } from '@/lib/db'

export const auth = betterAuth({
  database: db,  // Prisma, Drizzle, or any adapter
  emailAndPassword: { enabled: true },
  plugins: [nextCookies()],  // HttpOnly cookie handling for Next.js
  session: {
    expiresIn: 60 * 60 * 24 * 7,     // 7 days
    updateAge: 60 * 60 * 24,          // refresh if older than 1 day
  },
})

export type Session = typeof auth.$Infer.Session
export type User = typeof auth.$Infer.Session.user
```

### Route Handler

```ts
// src/app/api/auth/[...all]/route.ts
import { auth } from '@/lib/auth'
import { toNextJsHandler } from 'better-auth/next-js'

export const { GET, POST } = toNextJsHandler(auth)
```

### Client

```ts
// src/lib/auth-client.ts
import { createAuthClient } from 'better-auth/react'

export const authClient = createAuthClient({
  baseURL: process.env.NEXT_PUBLIC_APP_URL,
})

export const { signIn, signOut, useSession } = authClient
```

### Sign In (Client Component)

```tsx
'use client'
import { authClient } from '@/lib/auth-client'
import { useRouter } from 'next/navigation'

export function LoginForm() {
  const router = useRouter()

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const formData = new FormData(e.currentTarget)
    const { error } = await authClient.signIn.email({
      email: formData.get('email') as string,
      password: formData.get('password') as string,
    })
    if (error) { /* show error */ return }
    router.push('/dashboard')
    router.refresh()
  }
  // ...form JSX
}
```

### Session in Server Components

```ts
import { auth } from '@/lib/auth'
import { headers } from 'next/headers'
import { redirect } from 'next/navigation'

export async function requireServerSession() {
  const session = await auth.api.getSession({ headers: await headers() })
  if (!session) redirect('/login')
  return session
}
```

### Middleware (proxy.ts)

```ts
// proxy.ts
import { auth } from '@/lib/auth'
import { NextResponse } from 'next/server'
import type { NextRequest } from 'next/server'

// List every public route — anything not here requires auth
const PUBLIC_ROUTES = ['/login', '/register', '/forgot-password', '/reset-password']

function isPublicRoute(pathname: string) {
  return PUBLIC_ROUTES.some(route => pathname === route || pathname.startsWith(route + '/'))
}

export async function proxy(request: NextRequest) {
  const session = await auth.api.getSession({ headers: request.headers })
  const { pathname } = request.nextUrl

  if (!session && !isPublicRoute(pathname)) {
    // Only pass a same-origin relative path as callbackUrl — prevents open redirect
    const callbackUrl = pathname.startsWith('/') ? pathname : '/'
    return NextResponse.redirect(
      new URL(`/login?callbackUrl=${encodeURIComponent(callbackUrl)}`, request.url)
    )
  }
  return NextResponse.next()
}

export const config = {
  matcher: ['/((?!api/auth|_next/static|_next/image|favicon.ico).*)'],
}
```

---

## Option B: Custom JWT Auth

Use when the backend owns auth and issues JWTs directly.

### Token management

```ts
// src/features/auth/lib/token-storage.ts
// HttpOnly cookies set by the backend are preferred.
// For bearer tokens set by the frontend, use this module.

const ACCESS_TOKEN_KEY = "access_token"
const REFRESH_TOKEN_KEY = "refresh_token"

export const tokenStorage = {
  getAccess: () => (typeof window !== "undefined" ? sessionStorage.getItem(ACCESS_TOKEN_KEY) : null),
  setAccess: (token: string) => sessionStorage.setItem(ACCESS_TOKEN_KEY, token),
  clearAccess: () => sessionStorage.removeItem(ACCESS_TOKEN_KEY),

  // WARNING: localStorage is XSS-readable. Only use this if the backend cannot issue
  // HttpOnly cookies. Prefer backend-set HttpOnly cookies for refresh tokens.
  getRefresh: () => (typeof window !== "undefined" ? localStorage.getItem(REFRESH_TOKEN_KEY) : null),
  setRefresh: (token: string) => localStorage.setItem(REFRESH_TOKEN_KEY, token),
  clearRefresh: () => localStorage.removeItem(REFRESH_TOKEN_KEY),

  clearAll: () => {
    tokenStorage.clearAccess()
    tokenStorage.clearRefresh()
  },
}

// Note: access token in sessionStorage (cleared on tab close — reduced exposure window)
// refresh token in localStorage (survives page refresh)
// If backend sets HttpOnly cookies, delete this module entirely — cookies handle storage
```

### Auth store (custom JWT)

```ts
// src/store/auth-store.ts
import { create } from "zustand"
import { devtools } from "zustand/middleware"

import { apiClient } from "@/lib/api-client"
import { tokenStorage } from "@/features/auth/lib/token-storage"
import type { User } from "@/features/auth/types"

interface LoginPayload {
  email: string
  password: string
}

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  isLoading: boolean

  initialize: () => Promise<void>
  login: (payload: LoginPayload) => Promise<void>
  logout: () => Promise<void>
}

export const useAuthStore = create<AuthState>()(
  devtools(
    (set) => ({
      user: null,
      isAuthenticated: false,
      isLoading: true,

      // Call once on app mount — verify existing token with the server
      initialize: async () => {
        const token = tokenStorage.getAccess()
        if (!token) {
          set({ isLoading: false }, false, "initialize/no-token")
          return
        }
        try {
          const { data: user } = await apiClient.get<User>("/auth/me")
          set({ user, isAuthenticated: true, isLoading: false }, false, "initialize/success")
        } catch {
          tokenStorage.clearAll()
          set({ isLoading: false }, false, "initialize/invalid-token")
        }
      },

      login: async (payload) => {
        const { data } = await apiClient.post<{
          user: User
          access_token: string
          refresh_token: string
        }>("/auth/login", payload)

        tokenStorage.setAccess(data.access_token)
        tokenStorage.setRefresh(data.refresh_token)
        set({ user: data.user, isAuthenticated: true }, false, "login")
      },

      logout: async () => {
        try {
          await apiClient.post("/auth/logout")
        } finally {
          tokenStorage.clearAll()
          set({ user: null, isAuthenticated: false }, false, "logout")
        }
      },
    }),
    { name: "auth-store" },
  ),
)
```

```tsx
// src/components/shared/auth-initializer.tsx — call initialize() on mount
"use client"

import { useEffect } from "react"

import { useAuthStore } from "@/store/auth-store"

export function AuthInitializer({ children }: { children: React.ReactNode }) {
  const initialize = useAuthStore((state) => state.initialize)

  useEffect(() => {
    initialize()
  }, [initialize])

  return <>{children}</>
}
```

---

## Part 1 — Role-Based Access Control (RBAC)

### Role definition

```ts
// src/features/auth/types.ts
export type Role = "admin" | "editor" | "viewer"

export const ROLE_HIERARCHY: Record<Role, number> = {
  admin: 3,
  editor: 2,
  viewer: 1,
}

// Permissions map — what each role can do
export const PERMISSIONS = {
  "users:create": ["admin"] as Role[],
  "users:edit": ["admin", "editor"] as Role[],
  "users:delete": ["admin"] as Role[],
  "users:view": ["admin", "editor", "viewer"] as Role[],
  "settings:edit": ["admin"] as Role[],
  "billing:view": ["admin"] as Role[],
  "billing:edit": ["admin"] as Role[],
} satisfies Record<string, Role[]>

export type Permission = keyof typeof PERMISSIONS
```

### Permission hook

```ts
// src/features/auth/hooks/use-permissions.ts
"use client"

import { authClient } from '@/lib/auth-client'
import { PERMISSIONS, ROLE_HIERARCHY, type Permission, type Role } from "@/features/auth/types"

export function usePermissions() {
  const { data: session } = authClient.useSession()
  const userRole = (session?.user?.role as Role) ?? 'guest'

  function can(permission: Permission): boolean {
    const allowedRoles = PERMISSIONS[permission]
    return allowedRoles.includes(userRole)
  }

  function hasRole(role: Role): boolean {
    return ROLE_HIERARCHY[userRole] >= ROLE_HIERARCHY[role]
  }

  function isRole(role: Role): boolean {
    return userRole === role
  }

  return { can, hasRole, isRole, role: userRole }
}
```

### Permission-based rendering

```tsx
// src/features/auth/components/can.tsx
"use client"

import { usePermissions } from "@/features/auth/hooks/use-permissions"
import type { Permission } from "@/features/auth/types"

interface CanProps {
  permission: Permission
  fallback?: React.ReactNode
  children: React.ReactNode
}

export function Can({ permission, fallback = null, children }: CanProps) {
  const { can } = usePermissions()
  return can(permission) ? <>{children}</> : <>{fallback}</>
}

// Usage
<Can permission="users:create">
  <Button onClick={handleCreate}>New User</Button>
</Can>

<Can fallback={<p>You don't have permission to edit users.</p>} permission="users:edit">
  <EditUserForm userId={id} />
</Can>
```

### Server-side permission check

```ts
// src/features/auth/server/check-permission.ts
import { redirect } from "next/navigation"

import { PERMISSIONS, type Permission, type Role } from "@/features/auth/types"
import { requireServerSession } from "@/features/auth/server/get-server-session"

export async function checkPermission(permission: Permission): Promise<void> {
  const session = await requireServerSession()
  const userRole = session.user.role as Role
  const allowedRoles = PERMISSIONS[permission]

  if (!allowedRoles.includes(userRole)) {
    redirect("/403")
  }
}

// Usage in Server Components or Server Actions
export default async function AdminSettingsPage() {
  await checkPermission("settings:edit")  // redirects to /403 if not admin
  return <AdminSettings />
}
```

---

## Part 2 — Protected Route Patterns

### App layout server guard (double-check after middleware)

```tsx
// src/app/(app)/layout.tsx
import { requireServerSession } from "@/features/auth/server/get-server-session"
import { AppShell } from "@/components/shared/app-shell"

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const session = await requireServerSession()

  return (
    <AppShell user={session.user}>
      {children}
    </AppShell>
  )
}
```

### Role-specific layout

```tsx
// src/app/(app)/admin/layout.tsx
import { checkPermission } from "@/features/auth/server/check-permission"

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  await checkPermission("settings:edit")
  return <>{children}</>
}
```

### Client-side protected component

```tsx
// src/features/auth/components/require-auth.tsx
"use client"

import { useRouter } from "next/navigation"
import { useEffect } from "react"
import { authClient } from "@/lib/auth-client"

interface RequireAuthProps {
  children: React.ReactNode
  fallback?: React.ReactNode
}

export function RequireAuth({ children, fallback }: RequireAuthProps) {
  const { data: session, isPending } = authClient.useSession()
  const router = useRouter()

  useEffect(() => {
    if (!isPending && !session) {
      router.push("/login")
    }
  }, [session, isPending, router])

  if (isPending) return <>{fallback ?? <PageSkeleton />}</>
  if (!session) return null

  return <>{children}</>
}
```

---

## Part 3 — Logout

```tsx
// src/features/auth/components/logout-button.tsx — Better Auth
"use client"

import { authClient } from "@/lib/auth-client"
import { useRouter } from "next/navigation"
import { LogOut } from "lucide-react"
import { Button } from "@/components/ui/button"

export function LogoutButton() {
  const router = useRouter()

  async function handleLogout() {
    await authClient.signOut()
    router.push("/login")
    router.refresh()
  }

  return (
    <Button variant="ghost" onClick={handleLogout}>
      <LogOut aria-hidden="true" className="mr-2 h-4 w-4" />
      Sign out
    </Button>
  )
}
```

```ts
// Server Action logout (custom JWT)
// src/features/auth/actions/logout.action.ts
"use server"

import { cookies } from "next/headers"
import { redirect } from "next/navigation"

export async function logoutAction() {
  const cookieStore = await cookies()

  // Clear all auth cookies
  cookieStore.delete("access_token")
  cookieStore.delete("refresh_token")

  redirect("/login")
}
```

---

## Part 4 — Auth Error Pages

```tsx
// src/app/(auth)/login/page.tsx
import { LoginForm } from "@/features/auth/components/LoginForm"

interface LoginPageProps {
  searchParams: Promise<{ error?: string; callbackUrl?: string }>
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const params = await searchParams
  const errorMessage = params.error === "unauthorized"
    ? "Sign in to access this page."
    : params.error
      ? "An error occurred. Please try again."
      : null

  return (
    <div className="w-full max-w-md space-y-6">
      {errorMessage && (
        <p
          aria-live="assertive"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
          role="alert"
        >
          {errorMessage}
        </p>
      )}
      <LoginForm />
    </div>
  )
}
```

```tsx
// src/app/403/page.tsx — permission denied page
import Link from "next/link"
import { ShieldAlert } from "lucide-react"

import { Button } from "@/components/ui/button"

export default function ForbiddenPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 text-center">
      <ShieldAlert className="h-12 w-12 text-muted-foreground" />
      <h1 className="text-2xl font-bold">Access denied</h1>
      <p className="max-w-sm text-muted-foreground">
        You don't have permission to view this page.
      </p>
      <Button asChild variant="outline">
        <Link href="/dashboard">Back to dashboard</Link>
      </Button>
    </div>
  )
}
```

---

## Part 5 — Auth in API Client

For custom JWT auth — attach the token and handle refresh:

```ts
// src/lib/api-client.ts (key interceptor sections)

// Request: attach token from storage
apiClient.interceptors.request.use((config) => {
  const token = tokenStorage.getAccess()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response: handle 401 with refresh
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as AxiosRequestConfig & { _retry?: boolean }

    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      const refreshToken = tokenStorage.getRefresh()

      if (!refreshToken) {
        useAuthStore.getState().logout()
        return Promise.reject(error)
      }

      try {
        const { data } = await axios.post<{ access_token: string }>(
          `${env.NEXT_PUBLIC_API_URL}/auth/refresh`,
          { refresh_token: refreshToken },
        )
        tokenStorage.setAccess(data.access_token)
        original.headers = {
          ...original.headers,
          Authorization: `Bearer ${data.access_token}`,
        }
        return apiClient(original)
      } catch {
        useAuthStore.getState().logout()
        return Promise.reject(error)
      }
    }
    return Promise.reject(error)
  },
)
```

---

## Part 6 — Security Checklist

Before shipping any auth implementation, verify every item:

**Tokens:**
- [ ] Access tokens stored in `HttpOnly` cookies or memory — never `localStorage`
- [ ] Refresh tokens stored in `HttpOnly` cookies — never exposed to JavaScript
- [ ] Tokens have expiry: access token 15 minutes, refresh token 7–30 days
- [ ] Auth secret is a random 32+ byte string, never committed
- [ ] All auth cookies set with `Secure`, `HttpOnly`, `SameSite=Lax`

**Transport:**
- [ ] All auth endpoints on HTTPS only — never HTTP in production
- [ ] CSRF protection on cookie-based auth (SameSite cookie attribute)
- [ ] Rate limiting on login endpoint (backend responsibility — confirm it exists)

**Session:**
- [ ] Token refresh on 401 — with queue to prevent concurrent refresh storms
- [ ] All auth state cleared on logout — cookies, storage, in-memory state
- [ ] `router.refresh()` called after login — forces server components to re-read session
- [ ] Session invalidated server-side on logout (backend responsibility)

**Authorization:**
- [ ] Middleware (`proxy.ts`) redirects unauthenticated users before any page renders
- [ ] Server-side `requireServerSession()` in every protected layout
- [ ] Server-side `checkPermission()` in every permission-sensitive page/action
- [ ] Client-side `<Can>` and `usePermissions()` are UX only — never relied on for security
- [ ] Error page at `/403` exists for forbidden access

**Forms:**
- [ ] Login errors are generic — never reveal whether email exists
- [ ] Password never logged or included in error messages
- [ ] `autoComplete="current-password"` on login password field
- [ ] `autoComplete="new-password"` on registration/change password fields

---

## Anti-Patterns

### Never store tokens in localStorage
```tsx
// WRONG — readable by any JS on the page (XSS risk)
localStorage.setItem("token", accessToken)

// RIGHT — HttpOnly cookie (set by server) or sessionStorage (tab-scoped)
// Prefer HttpOnly cookie — JavaScript cannot read it at all
```

### Never trust client-side permission checks for security
```tsx
// WRONG — hiding a UI element is not access control
function AdminPage() {
  const { data: session } = authClient.useSession()
  if (session?.user?.role !== "admin") return null  // attacker removes this in devtools

  return <DangerousAdminPanel />  // still loads, still callable
}

// RIGHT — enforce on the server, reflect on the client
// Server Action / API route checks permission before executing
// Client component hides the UI with <Can> as a UX improvement only
```

### Never call redirect() inside try/catch
```tsx
// WRONG — redirect throws internally, catch swallows it
try {
  await requireServerSession()
} catch {
  redirect("/login")  // never reached
}

// RIGHT — let redirect throw through, or call outside try/catch
const session = await requireServerSession()  // redirect() called inside this
```

### Never expose session on unauthenticated API routes
```tsx
// WRONG — returns session data to any caller
export async function GET() {
  const session = await auth.api.getSession({ headers: await headers() })
  return Response.json(session)  // exposes data to unauthenticated requests
}

// RIGHT — always check auth before returning sensitive data
export async function GET() {
  const session = await auth.api.getSession({ headers: await headers() })
  if (!session) return new Response("Unauthorized", { status: 401 })
  return Response.json({ user: session.user })
}
```
