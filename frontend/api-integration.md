# API Integration Skill

## Purpose
This skill defines how the frontend communicates with any backend API — how requests are built, how errors are handled, how auth tokens flow, how pagination works, and how the API layer is tested and mocked. Every pattern here exists to make API code predictable, type-safe, and resilient.

---

## Architecture Overview

```
Component
  └── useQuery / useMutation (TanStack Query)
        └── feature API function (src/features/<name>/api/)
              └── apiClient (src/lib/api-client.ts)
                    └── axios instance (baseURL, headers, interceptors)
                          └── Backend API
```

Use a typed service boundary. Server Components can use native fetch. Choose the following Axios and TanStack Query patterns only when their transport or interactive caching features are needed.

---

## Layer 1 — The API Client

Prefer a same-origin BFF or same-origin API. A browser-scoped client can send HttpOnly session cookies; it cannot read them. The server must enforce authentication, authorization, CSRF checks and an explicit origin policy. If the API is cross-origin, configure both the exact permitted origin and credentials, and verify cookie policies. Do not forward browser cookies to arbitrary URLs.

```ts
// src/lib/api-client.ts — browser client only
import axios from "axios"

export const apiClient = axios.create({
  baseURL: "/api",
  timeout: 15_000,
  withCredentials: true,
})
```

No automatic generic refresh for Better Auth. Its SDK manages its own session. For a custom API, implement refresh only against the documented contract in [authentication-patterns.md](authentication-patterns.md). Use one in-flight refresh per browser context, reject all waiting requests on failure, mark each original request before waiting, exclude authentication endpoints and honor cancellation. Coordinate refresh across tabs on the server. A 401 is not permission to replay a non-idempotent mutation. Preserve genuine network errors and avoid unbounded retry loops.

Use request-scoped server clients and allowlisted destinations for SSR; never mutate global headers with a user's credential. Use AbortSignal and request deadlines. Let the browser set multipart Content-Type boundaries. Preserve existing application-specific response/error handling.

---

## Layer 2 — API Error Handling

Define a typed error class used throughout the entire app.

```tsx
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

Use `parseApiError` at the boundary — in feature API functions:

```tsx
// In every API function:
export async function fetchUser(id: string): Promise<User> {
  try {
    const { data } = await apiClient.get<User>(`/users/${id}`)
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}
```

---

## Layer 3 — Request/Response Typing

Every API function has explicit input and output types. Never use `any` or rely on inference from axios generics alone.

```tsx
// src/features/users/types.ts
export interface User {
  id: string
  name: string
  email: string
  role: "admin" | "editor" | "viewer"
  avatarUrl: string | null
  createdAt: string
  updatedAt: string
}

export interface CreateUserPayload {
  name: string
  email: string
  role: User["role"]
}

export interface UpdateUserPayload {
  name?: string
  email?: string
  role?: User["role"]
}

// Pagination wrapper — reuse across all paginated endpoints
export interface PaginatedResponse<T> {
  data: T[]
  pagination: {
    page: number
    pageSize: number
    total: number
    totalPages: number
  }
}

// API filter params — always typed, never raw strings
export interface UserFilters {
  search?: string
  role?: User["role"] | "all"
  page?: number
  pageSize?: number
  sortBy?: "name" | "email" | "createdAt"
  sortOrder?: "asc" | "desc"
}
```

---

## Layer 4 — Feature API Functions

Each feature owns its API functions. They are pure async functions — no hooks, no React, no side effects other than the HTTP call.

```tsx
// src/features/users/api/users.api.ts
import { apiClient } from "@/lib/api-client"
import { parseApiError } from "@/lib/api-error"
import type {
  CreateUserPayload,
  PaginatedResponse,
  UpdateUserPayload,
  User,
  UserFilters,
} from "@/features/users/types"

export async function getUsers(filters: UserFilters = {}): Promise<PaginatedResponse<User>> {
  try {
    const { data } = await apiClient.get<PaginatedResponse<User>>("/users", { params: filters })
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}

export async function getUser(id: string): Promise<User> {
  try {
    const { data } = await apiClient.get<User>(`/users/${id}`)
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}

export async function createUser(payload: CreateUserPayload): Promise<User> {
  try {
    const { data } = await apiClient.post<User>("/users", payload)
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}

export async function updateUser(id: string, payload: UpdateUserPayload): Promise<User> {
  try {
    const { data } = await apiClient.patch<User>(`/users/${id}`, payload)
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}

export async function deleteUser(id: string): Promise<void> {
  try {
    await apiClient.delete(`/users/${id}`)
  } catch (error) {
    throw parseApiError(error)
  }
}
```

---

## Layer 5 — TanStack Query Hooks

Thin wrappers around API functions. No business logic — only query configuration.

```tsx
// src/features/users/api/users.queries.ts
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"

import type {
  CreateUserPayload,
  UpdateUserPayload,
  UserFilters,
} from "@/features/users/types"

import {
  createUser,
  deleteUser,
  getUser,
  getUsers,
  updateUser,
} from "./users.api"

// ── Query Keys ────────────────────────────────────────────────────────────────

export const userKeys = {
  all: ["users"] as const,
  lists: () => [...userKeys.all, "list"] as const,
  list: (filters: UserFilters) => [...userKeys.lists(), filters] as const,
  details: () => [...userKeys.all, "detail"] as const,
  detail: (id: string) => [...userKeys.details(), id] as const,
  infinite: (filters: Omit<UserFilters, "page">) =>
    [...userKeys.all, "infinite", filters] as const,
}

// ── Queries ───────────────────────────────────────────────────────────────────

export function useUsers(filters: UserFilters = {}) {
  return useQuery({
    queryKey: userKeys.list(filters),
    queryFn: () => getUsers(filters),
    staleTime: 5 * 60 * 1000,
    placeholderData: (prev) => prev,  // keep previous data while new page loads
  })
}

export function useUser(id: string) {
  const queryClient = useQueryClient()

  return useQuery({
    queryKey: userKeys.detail(id),
    queryFn: () => getUser(id),
    enabled: !!id,
    staleTime: 10 * 60 * 1000,
    // Pre-populate from list cache if available
    initialData: () => {
      const listCache = queryClient
        .getQueriesData<{ data: { id: string }[] }>({ queryKey: userKeys.lists() })
        .flatMap(([, data]) => data?.data ?? [])
        .find((u) => u.id === id) as User | undefined

      return listCache
    },
    initialDataUpdatedAt: () =>
      queryClient.getQueryState(userKeys.lists())?.dataUpdatedAt,
  })
}

// ── Mutations ─────────────────────────────────────────────────────────────────

export function useCreateUser() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: CreateUserPayload) => createUser(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: userKeys.lists() })
    },
  })
}

export function useUpdateUser() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: UpdateUserPayload }) =>
      updateUser(id, payload),
    onMutate: async ({ id, payload }) => {
      await queryClient.cancelQueries({ queryKey: userKeys.detail(id) })
      const previous = queryClient.getQueryData<User>(userKeys.detail(id))
      queryClient.setQueryData<User>(userKeys.detail(id), (old) =>
        old ? { ...old, ...payload } : old,
      )
      return { previous }
    },
    onError: (_error, { id }, context) => {
      if (context?.previous) {
        queryClient.setQueryData(userKeys.detail(id), context.previous)
      }
    },
    onSettled: (_data, _error, { id }) => {
      queryClient.invalidateQueries({ queryKey: userKeys.detail(id) })
      queryClient.invalidateQueries({ queryKey: userKeys.lists() })
    },
  })
}

export function useDeleteUser() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => deleteUser(id),
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: userKeys.detail(id) })
      queryClient.invalidateQueries({ queryKey: userKeys.lists() })
    },
  })
}
```

---

## Layer 6 — Pagination

### Offset-based Pagination

```tsx
// src/features/users/components/UserListPaginated.tsx
import { useUsers } from "@/features/users/api/users.queries"
import { useUserFilters } from "@/features/users/hooks/useUserFilters"

export function UserListPaginated() {
  const [filters, setFilters] = useUserFilters()
  const { data, isLoading, isPlaceholderData } = useUsers(filters)

  return (
    <div>
      <UserList
        isLoading={isLoading}
        users={data?.data ?? []}
      />
      <Pagination
        isLoading={isPlaceholderData}      // faded state while next page loads
        page={filters.page ?? 1}
        total={data?.pagination.total ?? 0}
        totalPages={data?.pagination.totalPages ?? 1}
        onPageChange={(page) => setFilters({ page })}
      />
    </div>
  )
}
```

### Infinite Scroll / Load More

```tsx
// src/features/users/api/users.queries.ts — add to existing file
export function useInfiniteUsers(filters: Omit<UserFilters, "page"> = {}) {
  return useInfiniteQuery({
    queryKey: userKeys.infinite(filters),
    queryFn: ({ pageParam }) => getUsers({ ...filters, page: pageParam as number, pageSize: 20 }),
    initialPageParam: 1,
    getNextPageParam: (lastPage) => {
      const { page, totalPages } = lastPage.pagination
      return page < totalPages ? page + 1 : undefined
    },
    staleTime: 5 * 60 * 1000,
  })
}

// src/features/users/components/UserListInfinite.tsx
import { useEffect, useRef } from "react"

import { useInfiniteUsers } from "@/features/users/api/users.queries"

export function UserListInfinite() {
  const { data, fetchNextPage, hasNextPage, isFetchingNextPage } = useInfiniteUsers()
  const sentinelRef = useRef<HTMLDivElement>(null)

  // IntersectionObserver triggers load more
  useEffect(() => {
    const sentinel = sentinelRef.current
    if (!sentinel) return

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting && hasNextPage && !isFetchingNextPage) {
          fetchNextPage()
        }
      },
      { rootMargin: "200px" },
    )

    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [fetchNextPage, hasNextPage, isFetchingNextPage])

  const users = data?.pages.flatMap((page) => page.data) ?? []

  return (
    <div>
      <ul className="space-y-3">
        {users.map((user) => (
          <UserCard key={user.id} user={user} />
        ))}
      </ul>
      <div ref={sentinelRef} className="h-4" />
      {isFetchingNextPage && <Spinner />}
    </div>
  )
}
```

---

## Layer 7 — File Uploads

```tsx
// src/features/users/api/users.api.ts — add to existing file
export async function uploadAvatar(userId: string, file: File): Promise<{ url: string }> {
  const formData = new FormData()
  formData.append("avatar", file)

  try {
    const { data } = await apiClient.post<{ url: string }>(
      `/users/${userId}/avatar`,
      formData,
      {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 60_000,  // longer timeout for file uploads
      },
    )
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}

// Upload with progress tracking
export async function uploadAvatarWithProgress(
  userId: string,
  file: File,
  onProgress: (percent: number) => void,
): Promise<{ url: string }> {
  const formData = new FormData()
  formData.append("avatar", file)

  try {
    const { data } = await apiClient.post<{ url: string }>(
      `/users/${userId}/avatar`,
      formData,
      {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 60_000,
        onUploadProgress: (event) => {
          if (event.total) {
            onProgress(Math.round((event.loaded * 100) / event.total))
          }
        },
      },
    )
    return data
  } catch (error) {
    throw parseApiError(error)
  }
}
```

---

## Layer 8 — Request Cancellation

Cancel in-flight requests when a component unmounts or a search term changes.

```tsx
// src/features/search/api/search.api.ts
export async function searchUsers(
  query: string,
  signal?: AbortSignal,
): Promise<User[]> {
  try {
    const { data } = await apiClient.get<User[]>("/users/search", {
      params: { q: query },
      signal,  // axios passes this to the underlying fetch/XMLHttpRequest
    })
    return data
  } catch (error) {
    if (axios.isCancel(error)) {
      throw error  // re-throw so TanStack Query handles it correctly
    }
    throw parseApiError(error)
  }
}

// TanStack Query handles AbortSignal automatically — pass it through:
export function useSearchUsers(query: string) {
  return useQuery({
    queryKey: ["search", "users", query],
    queryFn: ({ signal }) => searchUsers(query, signal),
    enabled: query.length >= 2,
    staleTime: 30 * 1000,
  })
}
```

---

## Layer 9 — Polling

For data that updates on the server without user action (dashboards, job status, notifications).

```tsx
// Poll every 10 seconds while the tab is active
export function useJobStatus(jobId: string) {
  return useQuery({
    queryKey: ["jobs", jobId],
    queryFn: () => getJobStatus(jobId),
    refetchInterval: (query) => {
      // Stop polling once complete
      const status = query.state.data?.status
      if (status === "completed" || status === "failed") return false
      return 10_000
    },
    refetchIntervalInBackground: false,  // pause polling when tab is hidden
  })
}
```

---

## Layer 10 — API Mocking (Development + Tests)

Use MSW (Mock Service Worker) to mock API responses in development and tests without changing any production code.

### Setup

```bash
# MSW v3 requires Node.js 22+. If your CI/test environment runs Node 18 or 20, stay on MSW v2.
pnpm add -D msw@^3.0.0
pnpm exec msw init public/ --save
```

Create handler files per feature:

```tsx
// src/mocks/handlers/users.handlers.ts
import { http, HttpResponse } from "msw"

import { mockUser, mockUserList } from "@/test/fixtures/user"

export const userHandlers = [
  http.get("*/users", () => {
    return HttpResponse.json({
      data: mockUserList,
      pagination: { page: 1, pageSize: 20, total: 50, totalPages: 3 },
    })
  }),

  http.get("*/users/:id", ({ params }) => {
    return HttpResponse.json({ ...mockUser, id: params["id"] as string })
  }),

  http.post("*/users", async ({ request }) => {
    const body = await request.json() as Record<string, unknown>
    return HttpResponse.json({ ...mockUser, ...body, id: crypto.randomUUID() }, { status: 201 })
  }),

  http.patch("*/users/:id", async ({ params, request }) => {
    const body = await request.json() as Record<string, unknown>
    return HttpResponse.json({ ...mockUser, ...body, id: params["id"] as string })
  }),

  http.delete("*/users/:id", () => {
    return new HttpResponse(null, { status: 204 })
  }),
]
```

```tsx
// src/mocks/handlers/index.ts
import { userHandlers } from "./users.handlers"

export const handlers = [...userHandlers]
```

```tsx
// src/mocks/browser.ts — for development
// MSW v3 is ESM-only — no CommonJS require() imports
import { setupWorker } from "msw/browser"
import { handlers } from "./handlers"

export const worker = setupWorker(...handlers)
```

```tsx
// src/mocks/server.ts — for tests
import { setupServer } from "msw/node"
import { handlers } from "./handlers"

export const server = setupServer(...handlers)
```

```tsx
// GraphQL handlers in MSW v3 — moved to dedicated entrypoint
// v2: import { graphql } from 'msw'
// v3:
import { graphql } from "msw/graphql"
```

Start MSW in development (add to `src/app/layout.tsx` or a client component):

```tsx
// src/components/shared/msw-provider.tsx
"use client"

import { useEffect } from "react"

export function MSWProvider({ children }: { children: React.ReactNode }) {
  useEffect(() => {
    if (process.env.NODE_ENV === "development" && process.env.NEXT_PUBLIC_USE_MOCK === "true") {
      import("@/mocks/browser").then(({ worker }) => {
        worker.start({ onUnhandledFrame: "bypass" })
      })
    }
  }, [])

  return <>{children}</>
}
```

```tsx
// src/test/setup.ts — add to existing file
import { afterAll, afterEach, beforeAll } from "vitest"
import { server } from "@/mocks/server"

beforeAll(() => server.listen({ onUnhandledFrame: "error" }))
afterEach(() => server.resetHandlers())
afterAll(async () => { await server.close() })  // server.close() returns a Promise in MSW v3
```

### Overriding handlers in tests

```tsx
// src/features/users/components/UserList.test.tsx
import { server } from "@/mocks/server"
import { http, HttpResponse } from "msw"

it("shows error state when API fails", async () => {
  server.use(
    http.get("*/users", () => {
      return HttpResponse.json({ error: { code: "service_error", message: "Internal server error", field: null }, request_id: "test-request" }, { status: 500 })
    }),
  )

  render(<UserList />)
  expect(await screen.findByText(/failed to load/i)).toBeInTheDocument()
})
```

---

## Layer 11 — Retry Logic

```tsx
// src/lib/api-client.ts — add retry adapter or configure in TanStack Query
// For TanStack Query global retry config (already set in QueryProvider):
new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => {
        const apiError = error as ApiError
        // Never retry client errors — they won't fix themselves
        if (apiError.status >= 400 && apiError.status < 500) return false
        // Retry server errors up to 2 times
        return failureCount < 2
      },
      retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 30_000),  // exponential backoff
    },
    mutations: {
      retry: false,  // never retry mutations — could cause duplicate writes
    },
  },
})
```

---

## Layer 12 — Server-Side Fetching (Next.js App Router)

For pages that need data at render time — no TanStack Query, no hooks.

```tsx
// src/app/users/[id]/page.tsx
import { notFound } from "next/navigation"

import { getUser } from "@/features/users/api/users.api"
import { UserProfile } from "@/features/users/components/UserProfile"

interface UserPageProps {
  params: Promise<{ id: string }>
}

export default async function UserPage({ params }: UserPageProps) {
  const { id } = await params

  try {
    const user = await getUser(id)
    return <UserProfile user={user} />
  } catch (error) {
    const apiError = error as { isNotFound?: boolean }
    if (apiError.isNotFound) notFound()
    throw error  // re-throw non-404 errors — Next.js error boundary catches them
  }
}

// Generate metadata from fetched data
export async function generateMetadata({ params }: UserPageProps) {
  const { id } = await params
  try {
    const user = await getUser(id)
    return { title: `${user.name} — Users` }
  } catch {
    return { title: "User Not Found" }
  }
}
```

**Server fetching rules:**
1. Use the same feature API functions as client-side — no duplicated fetch logic
2. Use `notFound()` for 404s — renders the nearest `not-found.tsx`
3. Re-throw non-404 errors — Next.js `error.tsx` catches them
4. Prefer a typed feature adapter when requests are shared or require credential handling
5. Revalidation strategy goes in the API function, not the page

---

## Error Display Patterns

Standardize how errors are shown to the user:

```tsx
// src/components/shared/error-display.tsx
import { AlertCircle } from "lucide-react"

import { Button } from "@/components/ui/button"
import type { ApiError } from "@/lib/api-error"

interface ErrorDisplayProps {
  error: Error | ApiError | null
  onRetry?: () => void
  compact?: boolean
}

export function ErrorDisplay({ error, onRetry, compact = false }: ErrorDisplayProps) {
  if (!error) return null

  const isApiError = error instanceof ApiError
  const message = isApiError && error.isServerError
    ? "Something went wrong on our end. Try again in a moment."
    : error.message

  if (compact) {
    return <p className="text-sm text-destructive">{message}</p>
  }

  return (
    <div className="flex flex-col items-center gap-3 py-12 text-center">
      <AlertCircle className="h-10 w-10 text-destructive" />
      <p className="font-medium">Something went wrong</p>
      <p className="max-w-sm text-sm text-muted-foreground">{message}</p>
      {onRetry && (
        <Button size="sm" variant="outline" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}
```

---

## Test Fixtures

Every feature must have a fixtures file. Never repeat mock data inline across tests.

```tsx
// src/test/fixtures/user.ts
import type { User, PaginatedResponse } from "@/features/users/types"

export const mockUser: User = {
  id: "user_01",
  name: "Jane Smith",
  email: "jane@example.com",
  role: "editor",
  avatarUrl: null,
  createdAt: "2024-01-15T10:00:00Z",
  updatedAt: "2024-06-01T08:30:00Z",
}

export const mockUserList: User[] = [
  mockUser,
  { ...mockUser, id: "user_02", name: "Bob Jones", email: "bob@example.com", role: "viewer" },
  { ...mockUser, id: "user_03", name: "Alice Chen", email: "alice@example.com", role: "admin" },
]

export const mockPaginatedUsers: PaginatedResponse<User> = {
  data: mockUserList,
  pagination: { page: 1, pageSize: 20, total: 3, totalPages: 1 },
}

// Builder for custom overrides in tests
export function buildUser(overrides: Partial<User> = {}): User {
  return { ...mockUser, id: crypto.randomUUID(), ...overrides }
}
```

---

## Anti-Patterns

### Never fetch inside useEffect
```tsx
// WRONG — no caching, no deduplication, no loading/error states
useEffect(() => {
  fetch("/api/users")
    .then((r) => r.json())
    .then(setUsers)
}, [])

// RIGHT — TanStack Query handles all of this
const { data: users } = useUsers()
```

### Never put the base URL in every API function
```tsx
// WRONG — duplicated, hard to change
const { data } = await axios.get("https://api.example.com/users")

// RIGHT — always use apiClient
const { data } = await apiClient.get("/users")
```

### Never swallow errors silently
```tsx
// WRONG
try {
  await deleteUser(id)
} catch {}

// RIGHT — show feedback or re-throw
try {
  await deleteUser(id)
} catch (error) {
  const parsed = parseApiError(error)
  toast.error(parsed.message)
}
```

### Choose invalidation by consistency needs

Use `onSuccess` for a confirmed server change. Use `onSettled` after optimistic updates or an ambiguous network outcome that requires reconciliation. Return or await the invalidation promise if dependent UI must stay pending. A failed refresh is distinct from a failed write. Never replay a non-idempotent mutation just to refresh a view.

### Never bypass the API layer from a page component
```tsx
// WRONG — HTTP logic in a page
export default async function UsersPage() {
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/users`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const users = await res.json()
}

// RIGHT — always through the API layer
export default async function UsersPage() {
  const { data: users } = await getUsers()
}
```

---

## API Integration Checklist

Before marking any API integration complete, verify:

- [ ] Feature API functions live in `src/features/<name>/api/<name>.api.ts`
- [ ] Every API function wraps errors with `parseApiError`
- [ ] Every API function and its return type is explicitly typed — no `any`
- [ ] Query keys use the factory pattern from `<name>.queries.ts`
- [ ] `enabled` guard on queries that depend on a param that could be empty
- [ ] `staleTime` explicitly set on every query
- [ ] Mutations reconcile affected entries according to their outcome
- [ ] Optimistic updates include rollback in `onError`
- [ ] Mutations never retried (global config)
- [ ] MSW handlers exist for every new endpoint
- [ ] Test fixtures file exists or is updated for new types
- [ ] File uploads use `multipart/form-data` and a longer timeout
- [ ] Server-side fetches use the same API functions — no duplicate fetch logic
- [ ] Errors surfaced to users via `ErrorDisplay` or toast — never swallowed


## Shared contract

Use the canonical [full-stack API contract](../docs/api-contract.md). Reuse one parser in both skills; do not generate competing error classes. Runtime-check untrusted payloads, preserve cancellation and status/headers, and treat unknown gateway responses as generic failures. Generate client types from the actual backend OpenAPI artifact, not handwritten lookalikes.

Cancellation is control flow: callers must not toast, retry or translate cancelled requests into network failures. Use Retry-After only with bounded retry policy; never log authentication challenge or arbitrary headers.
