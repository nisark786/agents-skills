# Error Handling Skill

## Purpose
This skill defines how every error in the application is caught, classified, logged, and surfaced to the user. The goal is two things simultaneously: fail loudly enough for developers to diagnose problems, and fail gracefully enough that users can recover. Every layer of the stack has a specific error handling responsibility.

---

## Error Handling Layers

```
Unexpected JS error (render crash)
  └── React Error Boundary → shows fallback UI, logs to Sentry

API error (network, 4xx, 5xx)
  └── ApiError class → parsed in API functions → TanStack Query error state
        └── Component reads error → shows ErrorDisplay or toast

Form validation error
  └── Zod schema → React Hook Form → inline field messages

Server Action error
  └── try/catch in action → returns { error } object → component shows message

Unhandled promise rejection / global error
  └── window.onerror / unhandledrejection → Sentry

404 / 403 / 500 route errors
  └── Next.js not-found.tsx / error.tsx / global-error.tsx
```

**Rule:** No error is swallowed silently. Every error either surfaces to the user or is logged. Never `catch {}` with an empty body.

---

## Error Classification

| Class | Cause | User message | Recovery |
|-------|-------|-------------|---------|
| **Network error** | No connection, timeout | "Check your connection and try again" | Retry button |
| **400 Bad Request** | Invalid payload | Show field errors from server | Fix and resubmit |
| **401 Unauthorized** | Token expired | Redirect to login | Re-authenticate |
| **403 Forbidden** | Insufficient permission | "You don't have permission" | No recovery |
| **404 Not Found** | Resource missing | "This page doesn't exist" | Link back |
| **409 Conflict** | Duplicate resource | Specific message (e.g. "Email already in use") | Fix and resubmit |
| **422 Unprocessable** | Validation failed | Show field errors | Fix and resubmit |
| **429 Rate Limited** | Too many requests | "Too many attempts, try again in X minutes" | Wait and retry |
| **5xx Server Error** | Backend crash | "Something went wrong on our end" | Retry later |
| **Render crash** | Bug in component | "Something went wrong" | Refresh or navigate |

---

## Part 1 — The ApiError Class

The single error type for all API failures. Defined in `src/lib/api-error.ts` (see `api-integration.md`). Reference here for use across all error handling patterns.

```ts
// src/lib/api-error.ts
import axios from "axios"

interface ApiErrorResponse {
  error: { code: string; message: string; field: string | null }
  request_id: string
}
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly fieldErrors: Record<string, string[]> = {},
    public readonly requestId?: string,
    public readonly retryAfter?: string,
    public readonly authenticate?: string,
  ) { super(message); this.name = "ApiError" }
  get isNetworkError() { return this.status === 0 }
  get isNotFound() { return this.status === 404 }
  get isUnauthorized() { return this.status === 401 }
  get isForbidden() { return this.status === 403 }
  get isConflict() { return this.status === 409 }
  get isValidationError() { return this.status === 422 }
  get isRateLimited() { return this.status === 429 }
  get isServerError() { return this.status >= 500 }
  get userMessage() {
    if (this.isNetworkError) return "Check your connection and try again."
    if (this.isServerError) return "Something went wrong on our end."
    return this.message
  }
}
export function parseApiError(error: unknown): ApiError {
  if (axios.isCancel(error) || (error instanceof Error && error.name === "AbortError")) throw error
  if (error instanceof ApiError) return error
  if (!axios.isAxiosError<ApiErrorResponse>(error)) return new ApiError("Request failed", 0)
  if (!error.response) return new ApiError("No response from server.", 0)
  const { status, data, headers } = error.response
  const fields: Record<string, string[]> = Object.create(null)
  if (status === 422 && typeof data?.error?.field === "string" && typeof data.error.message === "string") {
    fields[data.error.field] = [data.error.message]
  }
  return new ApiError(
    typeof data?.error?.message === "string" && status < 500 ? data.error.message : "An unexpected error occurred",
    status,
    typeof data?.error?.code === "string" ? data.error.code : undefined,
    fields,
    typeof data?.request_id === "string" ? data.request_id : undefined,
    typeof headers["retry-after"] === "string" ? headers["retry-after"] : undefined,
    typeof headers["www-authenticate"] === "string" ? headers["www-authenticate"] : undefined,
  )
}
```

---

## Part 2 — React Error Boundaries

Catch render errors — JavaScript exceptions that happen during component rendering.

### Next.js 16: `catchError()` for Server Components (preferred)

In Next.js 16, use `catchError()` from `next/error` to wrap Server Component subtrees. It respects `notFound()` and `redirect()` without interference — a class-component boundary does not.

```tsx
import { catchError } from "next/error"

import { getUser } from "@/features/users/api/users.api"
import { ProfileCard } from "@/features/users/components/ProfileCard"

// Wraps a Server Component — errors render the fallback instead of crashing the route
export default catchError(
  async function UserProfile({ userId }: { userId: string }) {
    const user = await getUser(userId)
    return <ProfileCard user={user} />
  },
  function ErrorFallback({ error }: { error: Error }) {
    return (
      <div className="rounded-md border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
        Failed to load profile: {error.message}
      </div>
    )
  },
)
```

**When to use each:**
- `catchError()` from `next/error` → Server Component subtrees (Next.js 16+)
- Class-component `ErrorBoundary` → Client Component subtrees (still required by React for client errors)

### Base error boundary (class component — for Client Component subtrees)

```tsx
// src/components/shared/error-boundary.tsx
"use client"

import { Component, type ErrorInfo, type ReactNode } from "react"

import { Button } from "@/components/ui/button"
import { captureError } from "@/lib/error-tracking"

interface ErrorBoundaryProps {
  children: ReactNode
  fallback?: ReactNode | ((error: Error, reset: () => void) => ReactNode)
  onError?: (error: Error, info: ErrorInfo) => void
  level?: "page" | "section" | "component"
}

interface ErrorBoundaryState {
  error: Error | null
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    captureError(error, { componentStack: info.componentStack })
    this.props.onError?.(error, info)
  }

  handleReset = () => {
    this.setState({ error: null })
  }

  render() {
    const { error } = this.state
    const { children, fallback, level = "section" } = this.props

    if (!error) return children

    if (typeof fallback === "function") {
      return fallback(error, this.handleReset)
    }

    if (fallback) return fallback

    // Default fallback by level
    if (level === "component") {
      return (
        <div className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
          Failed to load this component.{" "}
          <button className="underline" onClick={this.handleReset}>
            Try again
          </button>
        </div>
      )
    }

    if (level === "section") {
      return (
        <div className="flex flex-col items-center gap-3 py-10 text-center">
          <p className="font-medium text-destructive">Something went wrong</p>
          <p className="text-sm text-muted-foreground">{error.message}</p>
          <Button size="sm" variant="outline" onClick={this.handleReset}>
            Try again
          </Button>
        </div>
      )
    }

    // level === "page"
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
        <h2 className="text-xl font-semibold">Something went wrong</h2>
        <p className="max-w-md text-muted-foreground">
          An unexpected error occurred. The team has been notified.
        </p>
        <div className="flex gap-2">
          <Button variant="outline" onClick={this.handleReset}>
            Try again
          </Button>
          <Button asChild>
            <a href="/dashboard">Go to dashboard</a>
          </Button>
        </div>
      </div>
    )
  }
}
```

### Where to place error boundaries

```tsx
// 1. Route level — catches render errors for the entire route
// src/app/(app)/users/error.tsx
"use client"
import { useEffect } from "react"
import { Button } from "@/components/ui/button"
import { captureError } from "@/lib/error-tracking"

export default function UsersError({
  error,
  reset,
}: {
  error: Error & { digest?: string }
  reset: () => void
}) {
  useEffect(() => {
    captureError(error)
  }, [error])

  return (
    <div className="flex flex-col items-center gap-4 py-16 text-center">
      <h2 className="text-lg font-semibold">Failed to load users</h2>
      <p className="text-sm text-muted-foreground">{error.message}</p>
      <Button variant="outline" onClick={reset}>Try again</Button>
    </div>
  )
}

// 2. Feature level — wraps an independent feature section
<ErrorBoundary level="section">
  <Suspense fallback={<ActivitySkeleton />}>
    <RecentActivity />
  </Suspense>
</ErrorBoundary>

// 3. Component level — wraps non-critical widgets
<ErrorBoundary level="component">
  <WeatherWidget />
</ErrorBoundary>

// 4. Global — catches errors that escape everything else
// src/app/global-error.tsx
"use client"
export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string }
  reset: () => void
}) {
  return (
    <html>
      <body>
        <div className="flex min-h-screen flex-col items-center justify-center gap-4">
          <h1 className="text-2xl font-bold">Application error</h1>
          <p className="text-muted-foreground">A critical error occurred.</p>
          <button onClick={reset}>Try again</button>
        </div>
      </body>
    </html>
  )
}
```

---

## Part 3 — Error Tracking (Sentry)

```bash
pnpm add @sentry/nextjs
pnpm exec @sentry/wizard@latest -i nextjs
```

```ts
// src/lib/error-tracking.ts
import * as Sentry from "@sentry/nextjs"

interface ErrorContext {
  componentStack?: string | null
  userId?: string
  action?: string
  [key: string]: unknown
}

export function captureError(error: Error, context?: ErrorContext): void {
  if (process.env.NODE_ENV === "development") {
    console.error("[Error]", error.message, context)
    return
  }

  Sentry.withScope((scope) => {
    if (context?.userId) {
      scope.setUser({ id: context.userId })
    }
    if (context) {
      Object.entries(context).forEach(([key, value]) => {
        scope.setExtra(key, value)
      })
    }
    Sentry.captureException(error)
  })
}

export function captureMessage(
  message: string,
  level: "info" | "warning" | "error" = "info",
): void {
  if (process.env.NODE_ENV === "development") {
    console.log(`[${level.toUpperCase()}]`, message)
    return
  }
  Sentry.captureMessage(message, level)
}

export function setErrorUser(user: { id: string; email?: string } | null): void {
  Sentry.setUser(user)
}
```

---

## Part 4 — TanStack Query Error Handling

```tsx
// Global error handler in QueryClient (src/components/shared/query-provider.tsx)
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => {
        const apiError = error as ApiError
        // Never retry client errors
        if (apiError.status >= 400 && apiError.status < 500) return false
        return failureCount < 2
      },
      retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 30_000),
    },
    mutations: {
      retry: false,
      onError: (error) => {
        // Global mutation error handler — catches errors not handled locally
        const apiError = error as ApiError
        // Only handle server errors globally — specific errors handled per mutation
        if (apiError.isServerError) {
          toast.error("Something went wrong. Please try again.")
          captureError(error as Error)
        }
      },
    },
  },
  queryCache: new QueryCache({
    onError: (error, query) => {
      // Log query errors to Sentry
      captureError(error as Error, { queryKey: JSON.stringify(query.queryKey) })
    },
  }),
})

// Per-component error handling
function UserProfile({ userId }: { userId: string }) {
  const { data, error, isError, refetch } = useUser(userId)

  if (isError) {
    const apiError = error as ApiError

    // 404 — resource gone, no retry
    if (apiError.isNotFound) {
      return (
        <div className="py-12 text-center">
          <p className="font-medium">User not found</p>
          <p className="text-sm text-muted-foreground">
            This user may have been deleted.
          </p>
        </div>
      )
    }

    // Network error — retry makes sense
    if (apiError.isNetworkError) {
      return (
        <ErrorDisplay
          error={apiError}
          message="Check your connection"
          onRetry={refetch}
        />
      )
    }

    // Everything else — generic with retry
    return <ErrorDisplay error={apiError} onRetry={refetch} />
  }

  if (!data) return null
  return <ProfileCard user={data} />
}
```

---

## Part 5 — Error Display Components

```tsx
// src/components/shared/error-display.tsx
import { AlertCircle, RefreshCw, WifiOff } from "lucide-react"

import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api-error"

interface ErrorDisplayProps {
  error?: Error | ApiError | null
  message?: string
  onRetry?: () => void
  compact?: boolean
}

export function ErrorDisplay({
  error,
  message,
  onRetry,
  compact = false,
}: ErrorDisplayProps) {
  if (!error && !message) return null

  const apiError = error instanceof ApiError ? error : null
  const isOffline = apiError?.isNetworkError
  const displayMessage = message ?? apiError?.userMessage ?? error?.message ?? "An error occurred"

  if (compact) {
    return (
      <div className="flex items-center gap-2 text-sm text-destructive" role="alert">
        <AlertCircle aria-hidden="true" className="h-4 w-4 shrink-0" />
        <span>{displayMessage}</span>
        {onRetry && (
          <button className="ml-auto underline" onClick={onRetry}>
            Retry
          </button>
        )}
      </div>
    )
  }

  return (
    <div
      className="flex flex-col items-center gap-3 py-12 text-center"
      role="alert"
    >
      {isOffline ? (
        <WifiOff className="h-10 w-10 text-muted-foreground" />
      ) : (
        <AlertCircle className="h-10 w-10 text-destructive" />
      )}
      <p className="font-medium">{isOffline ? "No connection" : "Something went wrong"}</p>
      <p className="max-w-sm text-sm text-muted-foreground">{displayMessage}</p>
      {onRetry && (
        <Button size="sm" variant="outline" onClick={onRetry}>
          <RefreshCw aria-hidden="true" className="mr-2 h-4 w-4" />
          Try again
        </Button>
      )}
    </div>
  )
}

// Inline field-level error — for non-form contexts
export function FieldError({ message }: { message?: string }) {
  if (!message) return null
  return (
    <p className="mt-1 text-xs text-destructive" role="alert">
      {message}
    </p>
  )
}
```

---

## Part 6 — Toast Notifications for Errors

Use toasts for mutation errors — operations the user triggered that failed.

```tsx
// src/lib/toast.ts — single import point for all toast calls
import { toast as sonnerToast } from "sonner"

export const toast = {
  success: (message: string, description?: string) =>
    sonnerToast.success(message, { description }),

  error: (message: string, description?: string) =>
    sonnerToast.error(message, {
      description,
      duration: 6000,  // errors stay longer
    }),

  warning: (message: string, description?: string) =>
    sonnerToast.warning(message, { description }),

  info: (message: string, description?: string) =>
    sonnerToast.info(message, { description }),

  promise: <T>(
    promise: Promise<T>,
    messages: { loading: string; success: string; error: string },
  ) =>
    sonnerToast.promise(promise, messages),

  // Maps ApiError to a user-friendly toast
  apiError: (error: unknown) => {
    const apiError = error instanceof ApiError ? error : parseApiError(error)
    // Don't toast auth errors — middleware handles redirects
    if (apiError.isUnauthorized) return
    sonnerToast.error(apiError.userMessage, { duration: 6000 })
  },
}

// Usage in mutations
const { mutate: deleteUser } = useDeleteUser()

const handleDelete = (id: string) => {
  toast.promise(
    new Promise((resolve, reject) =>
      deleteUser(id, { onSuccess: resolve, onError: reject })
    ),
    {
      loading: "Deleting user...",
      success: "User deleted",
      error: "Failed to delete user",
    },
  )
}
```

---

## Part 7 — Server Action Error Handling

Server Actions cannot throw to the client — always return a typed result.

```ts
// src/lib/action-result.ts
export type ActionResult<T = void> =
  | { success: true; data: T }
  | { success: false; error: string; fieldErrors?: Record<string, string[]> }

export function ok<T>(data: T): ActionResult<T> {
  return { success: true, data }
}

export function fail(
  error: string,
  fieldErrors?: Record<string, string[]>,
): ActionResult<never> {
  return { success: false, error, fieldErrors }
}
```

```ts
// src/features/users/actions/create-user.action.ts
"use server"

import { z } from "zod"
import { revalidatePath } from "next/cache"

import { createUser } from "@/features/users/api/users.api"
import { createUserSchema } from "@/features/users/validators"
import { ActionResult, ok, fail } from "@/lib/action-result"
import { captureError } from "@/lib/error-tracking"
import { requireServerSession } from "@/features/auth/server/get-server-session"
import type { User } from "@/features/users/types"

export async function createUserAction(
  formData: FormData,
): Promise<ActionResult<User>> {
  // 1. Auth check first
  await requireServerSession()

  // 2. Validate input
  const result = createUserSchema.safeParse({
    name: formData.get("name"),
    email: formData.get("email"),
    role: formData.get("role"),
  })

  if (!result.success) {
    return fail("Validation failed", z.flattenError(result.error).fieldErrors)
  }

  // 3. Execute
  try {
    const user = await createUser(result.data)
    revalidatePath("/users")
    return ok(user)
  } catch (error) {
    const apiError = parseApiError(error)

    // Map known API errors to user messages
    if (apiError.isConflict) {
      return fail("A user with this email already exists.", {
        email: ["This email is already in use"],
      })
    }

    // Log unexpected errors
    captureError(apiError, { action: "createUserAction" })
    return fail("Failed to create user. Please try again.")
  }
}
```

```tsx
// In the component that calls the action
async function handleSubmit(formData: FormData) {
  const result = await createUserAction(formData)

  if (!result.success) {
    // Map field errors back to the form
    if (result.fieldErrors) {
      Object.entries(result.fieldErrors).forEach(([field, messages]) => {
        form.setError(field as keyof FormValues, { message: messages[0] })
      })
    } else {
      toast.error(result.error)
    }
    return
  }

  toast.success("User created")
  router.push(`/users/${result.data.id}`)
}
```

---

## Part 8 — Error Pages

### GoBackButton (client component)

```tsx
// src/components/shared/go-back-button.tsx
'use client'
import { useRouter } from 'next/navigation'
import { Button } from '@/components/ui/button'

export function GoBackButton() {
  const router = useRouter()
  return (
    <Button type="button" variant="outline" onClick={() => router.back()}>
      Go back
    </Button>
  )
}
```

### 404 Not Found

```tsx
// src/app/not-found.tsx
import Link from "next/link"
import { FileQuestion } from "lucide-react"

import { Button } from "@/components/ui/button"
import { GoBackButton } from "@/components/shared/go-back-button"

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-4 text-center">
      <FileQuestion className="h-16 w-16 text-muted-foreground" />
      <div className="space-y-2">
        <h1 className="text-4xl font-bold">404</h1>
        <h2 className="text-xl font-semibold">Page not found</h2>
        <p className="text-muted-foreground">
          The page you're looking for doesn't exist or has been moved.
        </p>
      </div>
      <div className="flex gap-2">
        <GoBackButton />
        <Button asChild>
          <Link href="/dashboard">Dashboard</Link>
        </Button>
      </div>
    </div>
  )
}
```

### 500 Server Error (global)

```tsx
// src/app/global-error.tsx — catches errors in the root layout
"use client"

import { useEffect } from "react"
import { captureError } from "@/lib/error-tracking"

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string }
  reset: () => void
}) {
  useEffect(() => {
    captureError(error)
  }, [error])

  return (
    <html lang="en">
      <body>
        <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-4 text-center">
          <h1 className="text-4xl font-bold">500</h1>
          <h2 className="text-xl font-semibold">Server error</h2>
          <p className="text-muted-foreground">
            Something went wrong. The team has been notified.
          </p>
          {error.digest && (
            <p className="font-mono text-xs text-muted-foreground">
              Error ID: {error.digest}
            </p>
          )}
          <button
            className="rounded-md border px-4 py-2 text-sm hover:bg-muted"
            onClick={reset}
          >
            Try again
          </button>
        </div>
      </body>
    </html>
  )
}
```

---

## Part 9 — Network Status Detection

Next.js 16 ships `useOffline()` from `next/offline` — SSR-safe, returns `false` on the server. No custom hook needed.

```tsx
// src/components/shared/offline-banner.tsx
"use client"

import { WifiOff } from "lucide-react"
import { useOffline } from "next/offline"

export function OfflineBanner() {
  const isOffline = useOffline()

  if (!isOffline) return null

  return (
    <div
      aria-live="assertive"
      className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full bg-foreground px-4 py-2 text-sm text-background shadow-lg"
      role="alert"
    >
      <WifiOff aria-hidden="true" className="h-4 w-4" />
      You are offline. Some features may be unavailable.
    </div>
  )
}
```

> **`useOffline()` from `next/offline` replaces any custom `useOnlineStatus` hook.** It returns `false` on the server (SSR-safe) and `true` on the client when offline. No `window` check needed.

---

## Part 10 — Error Recovery Patterns

### Retry with exponential backoff

```tsx
// src/lib/retry.ts
interface RetryOptions {
  maxAttempts?: number
  baseDelay?: number
  shouldRetry?: (error: unknown, attempt: number) => boolean
}

export async function withRetry<T>(
  fn: () => Promise<T>,
  options: RetryOptions = {},
): Promise<T> {
  const { maxAttempts = 3, baseDelay = 1000, shouldRetry } = options

  let lastError: unknown

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await fn()
    } catch (error) {
      lastError = error
      const apiError = error instanceof ApiError ? error : null

      // Never retry client errors
      if (apiError && apiError.status >= 400 && apiError.status < 500) {
        throw error
      }

      if (shouldRetry && !shouldRetry(error, attempt)) {
        throw error
      }

      if (attempt < maxAttempts) {
        await sleep(baseDelay * 2 ** (attempt - 1))
      }
    }
  }

  throw lastError
}
```

### Partial failure — show what loaded, not a full error

```tsx
function Dashboard() {
  const stats = useStats()
  const activity = useRecentActivity()
  const team = useTeamMembers()

  // Don't fail the whole dashboard if one section fails
  return (
    <div className="space-y-6">
      {stats.isError ? (
        <ErrorDisplay compact error={stats.error as Error} onRetry={stats.refetch} />
      ) : (
        <StatsSection data={stats.data} isLoading={stats.isLoading} />
      )}

      {activity.isError ? (
        <ErrorDisplay compact error={activity.error as Error} onRetry={activity.refetch} />
      ) : (
        <ActivitySection data={activity.data} isLoading={activity.isLoading} />
      )}

      {team.isError ? (
        <ErrorDisplay compact error={team.error as Error} onRetry={team.refetch} />
      ) : (
        <TeamSection data={team.data} isLoading={team.isLoading} />
      )}
    </div>
  )
}
```

### Stale data on error — show last known good state

```tsx
function UserList() {
  const { data, error, isError, isFetching } = useUsers({
    // Keep previous data visible while refetching
    placeholderData: (previousData) => previousData,
  })

  return (
    <div>
      {/* Subtle banner — doesn't wipe the list */}
      {isError && !isFetching && (
        <div className="mb-3 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          Failed to refresh. Showing last known data.
        </div>
      )}
      {/* List still shows — data is stale but visible */}
      <ul className={cn(isError && "opacity-75")}>
        {data?.data.map((user) => (
          <UserCard key={user.id} user={user} />
        ))}
      </ul>
    </div>
  )
}
```

---

## Part 11 — Error Testing Patterns

```tsx
// Testing error boundary
it("renders error boundary fallback on render error", () => {
  const ThrowingComponent = () => {
    throw new Error("Test render error")
  }

  // Suppress React's console.error for this test
  const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {})

  render(
    <ErrorBoundary level="section">
      <ThrowingComponent />
    </ErrorBoundary>,
  )

  expect(screen.getByText(/something went wrong/i)).toBeInTheDocument()
  consoleSpy.mockRestore()
})

// Testing API error state
it("shows error display when API fails", async () => {
  server.use(
    http.get("*/users", () =>
      HttpResponse.json({ error: { code: "service_error", message: "Service unavailable", field: null }, request_id: "test-request" }, { status: 503 }),
    ),
  )

  render(<UserList />, { wrapper: createTestWrapper() })

  await waitFor(() => {
    expect(screen.getByRole("alert")).toBeInTheDocument()
    expect(screen.getByText(/something went wrong/i)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument()
  })
})

// Testing retry behaviour
it("refetches when retry button is clicked", async () => {
  const user = userEvent.setup()

  server.use(
    http.get("*/users", () =>
      HttpResponse.json({ error: { code: "service_error", message: "Error", field: null }, request_id: "test-request" }, { status: 500 }),
    ),
  )

  render(<UserList />, { wrapper: createTestWrapper() })

  await waitFor(() =>
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument(),
  )

  // Fix the API
  server.use(
    http.get("*/users", () => HttpResponse.json(mockPaginatedUsers)),
  )

  await user.click(screen.getByRole("button", { name: /try again/i }))

  await waitFor(() => {
    expect(screen.getByText(mockUser.name)).toBeInTheDocument()
  })
})

// Testing Server Action error
it("shows error message when server action fails", async () => {
  const mockAction = vi.fn().mockResolvedValue({
    success: false,
    error: "Failed to create user. Please try again.",
  })

  const user = userEvent.setup()
  render(<CreateUserForm action={mockAction} />, { wrapper: createTestWrapper() })

  await user.type(screen.getByLabelText(/name/i), "Jane Smith")
  await user.type(screen.getByLabelText(/email/i), "jane@example.com")
  await user.click(screen.getByRole("button", { name: /create/i }))

  await waitFor(() => {
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Failed to create user. Please try again.",
    )
  })
})
```

---

## Anti-Patterns

### Never swallow errors silently
```tsx
// WRONG — error disappears, user and developer both confused
try {
  await deleteUser(id)
} catch {}

// RIGHT — always handle or propagate
try {
  await deleteUser(id)
} catch (error) {
  toast.apiError(error)
  captureError(error as Error)
}
```

### Never show raw error messages from the server to users
```tsx
// WRONG — exposes internal details, stack traces, DB errors
toast.error(error.message)  // "PG::UniqueViolation: duplicate key value..."

// RIGHT — user-safe message
toast.apiError(error)        // calls apiError.userMessage — "Something went wrong on our end."
```

### Never let mutations fail silently
```tsx
// WRONG — no feedback if mutation fails
const { mutate } = useDeleteUser()
<Button onClick={() => mutate(id)}>Delete</Button>

// RIGHT — always handle the error case in useMutation
const { mutate } = useDeleteUser({
  onError: (error) => toast.apiError(error),
})
```

### Never use the same error UI for all error types
```tsx
// WRONG — 404 looks the same as a network error
if (isError) return <ErrorDisplay error={error} onRetry={refetch} />

// RIGHT — tailor the message and recovery to the error type
if (isError) {
  const apiError = error as ApiError
  if (apiError.isNotFound) return <NotFoundState />
  if (apiError.isNetworkError) return <OfflineState onRetry={refetch} />
  return <ErrorDisplay error={apiError} onRetry={refetch} />
}
```

### Never throw from Server Actions
```tsx
// WRONG — unhandled throws in Server Actions surface as opaque errors
export async function createUserAction(data: FormData) {
  const user = await createUser(data)  // throws — client gets a generic error
  revalidatePath("/users")
}

// RIGHT — always return a typed result
export async function createUserAction(data: FormData): Promise<ActionResult<User>> {
  try {
    const user = await createUser(parseData(data))
    revalidatePath("/users")
    return ok(user)
  } catch (error) {
    return fail("Failed to create user.")
  }
}
```

### Never render error boundaries around entire layouts
```tsx
// WRONG — one error crashes and hides the whole app including navigation
<ErrorBoundary>
  <RootLayout>{children}</RootLayout>
</ErrorBoundary>

// RIGHT — Next.js global-error.tsx handles root errors
// Wrap individual sections, not the layout shell
<main>
  <ErrorBoundary level="section">
    <Suspense fallback={<ActivitySkeleton />}>
      <RecentActivity />
    </Suspense>
  </ErrorBoundary>
</main>
```

---

## Error Handling Checklist

Before marking any feature complete:

**Classification:**
- [ ] All API errors go through `parseApiError` — no raw `catch (error)` passed to UI
- [ ] 404 errors handled separately from server errors — different UI and no retry
- [ ] Network errors show connection message with retry

**Boundaries:**
- [ ] Every route segment has an `error.tsx` sibling
- [ ] `global-error.tsx` exists at `src/app/`
- [ ] Server Component subtrees use `catchError()` from `next/error` (Next.js 16+)
- [ ] Client Component subtrees that can fail independently are wrapped in `<ErrorBoundary>`
- [ ] `captureError` called in every `componentDidCatch` and `error.tsx`

**User feedback:**
- [ ] Mutations show toast on error — never fail silently
- [ ] Error messages are user-friendly — no stack traces, DB errors, or codes exposed
- [ ] Error displays include a retry action where retrying makes sense
- [ ] Stale data shown with a subtle banner instead of wiping the UI

**Server Actions:**
- [ ] Every action returns `ActionResult<T>` — never throws to client
- [ ] `fieldErrors` mapped back to form fields when validation fails
- [ ] Auth checked first in every action — before any business logic

**Recovery:**
- [ ] `placeholderData` on queries that benefit from showing stale data
- [ ] Partial failure pattern used on dashboards — one section failing doesn't block others
- [ ] `OfflineBanner` mounted in root layout

**Testing:**
- [ ] Error boundary tested — render crash shows fallback
- [ ] MSW handler overrides used to test 500 and 404 states per component
- [ ] Retry button tested — MSW handler replaced, re-fetch resolves correctly


## Shared contract

Use the canonical [full-stack API contract](../docs/api-contract.md). Reuse one parser in both skills; do not generate competing error classes. Runtime-check untrusted payloads, preserve cancellation and status/headers, and treat unknown gateway responses as generic failures. Generate client types from the actual backend OpenAPI artifact, not handwritten lookalikes.

Cancellation is control flow: callers must not toast, retry or translate cancelled requests into network failures. Use Retry-After only with bounded retry policy; never log authentication challenge or arbitrary headers.
