# Authentication Patterns Skill

## Purpose
This skill defines how authentication is built, enforced, and managed across the entire application. Auth touches every layer — middleware, layouts, server components, client components, API calls, and form flows. Getting any layer wrong creates security vulnerabilities or broken user experiences. These patterns are non-negotiable.

---

## Auth Architecture Overview

Choose exactly one authority for identity and session lifecycle. For an existing FastAPI identity service, use its contract through a same-origin backend-for-frontend (BFF) or explicitly secured direct API; do not create a competing Better Auth identity database. Better Auth is an option for applications owning identity in Next.js, not a universal default.

- Proxy: optimistic redirect only; a cookie's presence proves nothing.
- Data access layer: verify session, tenant and resource authorization close to every sensitive read or mutation; layouts and client guards are UX, not security boundaries.
- Server Components, Route Handlers and Server Actions: authorize every operation; return minimal DTOs, not session objects.
- Client: session status and non-sensitive UI state only. Clear per-user query caches and stores on session changes.

## Token Storage Strategy

| Storage | Credential exposure | Recommendation |
|---|---|---|
| Secure HttpOnly host-only cookie | JS cannot read cookie, but XSS can issue authenticated requests; CSRF still possible | Preferred for first-party session |
| Browser memory | XSS can read or misuse credentials while page is active | Short-lived bearer only when unavoidable |
| localStorage/sessionStorage/IndexedDB | JS-readable and persistent or tab-scoped | MUST NOT store credentials, refresh tokens or session identifiers |

Use Secure, HttpOnly, an appropriate SameSite policy, narrow scope and explicit expiry. Prefer a host-only cookie with a __Host- prefix when compatible. Validate Origin and/or a CSRF token for cookie-authenticated mutations; CORS is not authorization. Use HTTPS and prevent token exposure in URLs, logs, analytics, devtools and client DTOs. SameSite reduces but does not eliminate CSRF. CSP and output encoding remain essential.

References: [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Next.js authentication](https://nextjs.org/docs/app/guides/authentication).

---

## Auth Library Decision (2026)

| Option | Status | Recommendation |
|--------|--------|----------------|
| Better Auth | Active, Vercel-endorsed | ✅ **Recommended for new projects** |
| Custom JWT | Full control, more code | ✅ For specific requirements |

For new Next.js-owned identity projects, evaluate Better Auth against OIDC/managed identity and existing backend requirements. Never add a second identity authority by default.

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

### Proxy (optimistic redirect only)

```ts
// proxy.ts — Better Auth example; use the configured cookie prefix if customized
import { getSessionCookie } from "better-auth/cookies"
import { NextResponse, type NextRequest } from "next/server"

export function proxy(request: NextRequest) {
  if (!getSessionCookie(request)) {
    const login = new URL("/login", request.url)
    login.searchParams.set("callbackUrl", request.nextUrl.pathname)
    return NextResponse.redirect(login)
  }
  return NextResponse.next()
}

export const config = { matcher: ["/dashboard/:path*", "/settings/:path*"] }
```

Expand the matcher for UX, not authorization. Validate callback destinations against a strict same-origin relative-path policy (reject protocol-relative paths, backslashes and encoded bypasses). Verify sessions in the data-access layer even if Proxy has run. Never redirect away from login solely because a stale cookie exists.

Reference: [Better Auth Next.js integration](https://better-auth.com/docs/integrations/next).

---

## Option B: Backend-owned sessions or JWT

For FastAPI or an external identity authority, agree on a versioned HTTP contract before implementation. Prefer a same-origin BFF that retains upstream credentials on the server and exposes an opaque HttpOnly session cookie. A direct cookie API must explicitly configure allowed origins, credentialed requests, CSRF protection and cookie scope.

- Login: server validates credentials, rotates session, sets cookies, returns minimal user DTO (never refresh token in browser JSON).
- Session: fetch an authorized /me endpoint; distinguish unauthenticated from network/service failure. Do not infer identity from cookie presence.
- Refresh: server atomically rotates one-time credentials and detects replay at the token-family level. If a browser refresh endpoint is necessary, serialize requests and coordinate across tabs or use a BFF; never expose the refresh credential to JS.
- Logout: revoke the server-side session/token family first, then clear cookies; report failure instead of claiming server logout succeeded. Define access-token revocation latency.
- Client state: TanStack Query or the identity SDK owns session data. Zustand may hold non-sensitive UI preferences, not credentials or a second authoritative session.
- A first-party JSON login endpoint is not the OAuth resource-owner password grant. For delegated identity use OIDC Authorization Code + PKCE and a maintained library.

Test simultaneous refresh, replay, multi-tab logout, CSRF, stale cookies, cross-tenant access, expired sessions, cache isolation and unavailable identity service. Read [backend authentication](../backend/authentication.md) for the server contract.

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
  const rawRole: unknown = session?.user?.role
  const userRole: Role | null = typeof rawRole === 'string' && Object.hasOwn(ROLE_HIERARCHY, rawRole) ? rawRole as Role : null

  function can(permission: Permission): boolean {
    const allowedRoles = PERMISSIONS[permission]
    return userRole !== null && allowedRoles.includes(userRole)
  }

  function hasRole(role: Role): boolean {
    return userRole !== null && ROLE_HIERARCHY[userRole] >= ROLE_HIERARCHY[role]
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
// Backend-owned logout is a contract, not a cookie deletion recipe.
// A server-side handler must revoke the current session with the identity service,
// clear its cookies on success, and then redirect. Report revocation failures.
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

Use the same-origin session client in [API integration](api-integration.md). Better Auth owns its session lifecycle; never assume a generic /auth/refresh route exists. If a custom backend explicitly provides a refresh endpoint, use the documented cookie-only contract, a browser-scoped single-flight request, cancellation-aware waiters and one retry at most. Reject all waiters on failure; never retry login, refresh or logout recursively. Retry a write only when the server guarantees no side effect occurred or the operation has an idempotency key. Never share request-specific interceptors or tokens between SSR requests.

---

## Part 6 — Security Checklist

Before shipping any auth implementation, verify every item:

**Tokens:**
- [ ] No credentials in localStorage, sessionStorage or IndexedDB; prefer server-side session
- [ ] Refresh tokens stored in `HttpOnly` cookies — never exposed to JavaScript
- [ ] Tokens have expiry: access token 15 minutes, refresh token 7–30 days
- [ ] Auth secret is a random 32+ byte string, never committed
- [ ] All auth cookies set with `Secure`, `HttpOnly`, `SameSite=Lax`

**Transport:**
- [ ] All auth endpoints on HTTPS only — never HTTP in production
- [ ] CSRF protection on cookie-based mutations (Origin validation and/or CSRF token plus SameSite)
- [ ] Rate limiting on login endpoint (backend responsibility — confirm it exists)

**Session:**
- [ ] If custom refresh exists: one bounded single-flight operation, replay tests and failed-waiter rejection
- [ ] All auth state cleared on logout — cookies, storage, in-memory state
- [ ] `router.refresh()` called after login — forces server components to re-read session
- [ ] Session invalidated server-side on logout (backend responsibility)

**Authorization:**
- [ ] Middleware (`proxy.ts`) redirects unauthenticated users before any page renders
- [ ] Every sensitive DAL read, route handler and server action authenticates and authorizes; layout checks are only UX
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

### Never persist credentials in browser storage
```tsx
// WRONG — readable by any JS on the page (XSS risk)
localStorage.setItem("token", accessToken)

// RIGHT — server-managed HttpOnly session cookie; memory-only short-lived bearer if unavoidable
// HttpOnly prevents JS reading the cookie, not XSS-driven authenticated requests.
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
  return Response.json({ user: { id: session.user.id, name: session.user.name } })
}
```
