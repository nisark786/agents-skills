# State Management Skill

## Purpose
This skill defines exactly where state lives, how it is structured, and how it flows through the application. The wrong state tool causes bugs, re-renders, and architectural drift. Every decision in this skill exists to prevent that.

---

## The State Decision Tree

Choose an owner before choosing a library. Preserve existing contracts.

| Need | Starting point | Escalate when |
|---|---|---|
| Derived value | Compute from existing state | Memoize measured expensive work |
| Shareable filters, sort, pagination | Route or URL parameters | Parse and bound query values on the server |
| Server-owned data | Existing framework loader or Server Component | Client polling, deduplication or optimistic updates justify a query library |
| Form input | Native form, Actions or local state | Dynamic fields and cross-field validation may justify React Hook Form and Zod |
| Local interaction | useState or useReducer | Lift to a common owner if siblings need it |
| Shared client state | Props or a scoped provider | Consider Zustand for independent consumers needing selective subscriptions |

Never install a store solely because a value has multiple readers. Keep an explicit lifecycle for drafts copied from server data. Do not mirror the same authoritative response in multiple stores.

## Layer 1 — Local State (useState / useReducer)

### useState

Use for single, independent values with no complex transitions.

```tsx
// Simple toggle
const [isOpen, setIsOpen] = useState(false)

// Functional update when new state depends on old state — always use this form
const [count, setCount] = useState(0)
setCount((prev) => prev + 1)  // RIGHT
setCount(count + 1)            // WRONG — stale closure risk
```

### useReducer

Use when:
- State has 3+ related values that change together
- Next state depends on which action triggered the change
- State transitions are complex enough to test in isolation

```tsx
// src/features/checkout/hooks/useCheckoutState.ts
import { useReducer } from "react"

type CheckoutStep = "cart" | "shipping" | "payment" | "confirm"

interface CheckoutState {
  step: CheckoutStep
  isSubmitting: boolean
  error: string | null
}

type CheckoutAction =
  | { type: "NEXT_STEP" }
  | { type: "PREV_STEP" }
  | { type: "SUBMIT_START" }
  | { type: "SUBMIT_SUCCESS" }
  | { type: "SUBMIT_ERROR"; payload: string }
  | { type: "RESET" }

const STEPS: CheckoutStep[] = ["cart", "shipping", "payment", "confirm"]

const initialState: CheckoutState = {
  step: "cart",
  isSubmitting: false,
  error: null,
}

function checkoutReducer(state: CheckoutState, action: CheckoutAction): CheckoutState {
  switch (action.type) {
    case "NEXT_STEP": {
      const currentIndex = STEPS.indexOf(state.step)
      const nextStep = STEPS[currentIndex + 1] ?? state.step
      return { ...state, step: nextStep, error: null }
    }
    case "PREV_STEP": {
      const currentIndex = STEPS.indexOf(state.step)
      const prevStep = STEPS[currentIndex - 1] ?? state.step
      return { ...state, step: prevStep, error: null }
    }
    case "SUBMIT_START":
      return { ...state, isSubmitting: true, error: null }
    case "SUBMIT_SUCCESS":
      return { ...state, isSubmitting: false }
    case "SUBMIT_ERROR":
      return { ...state, isSubmitting: false, error: action.payload }
    case "RESET":
      return initialState
    default:
      return state
  }
}

export function useCheckoutState() {
  const [state, dispatch] = useReducer(checkoutReducer, initialState)

  return {
    state,
    nextStep: () => dispatch({ type: "NEXT_STEP" }),
    prevStep: () => dispatch({ type: "PREV_STEP" }),
    submitStart: () => dispatch({ type: "SUBMIT_START" }),
    submitSuccess: () => dispatch({ type: "SUBMIT_SUCCESS" }),
    submitError: (error: string) => dispatch({ type: "SUBMIT_ERROR", payload: error }),
    reset: () => dispatch({ type: "RESET" }),
  }
}
```

**Rule:** Always wrap dispatch calls in named functions before returning from the hook. Never expose `dispatch` directly — it leaks implementation details to consumers.

---

## Layer 2 — React Context

Use for state that multiple components in the same subtree need, without crossing feature boundaries.

**Rule:** Context is NOT a replacement for Zustand. If the state is needed in two different features, use Zustand. Context is for a single feature's internal tree, or app-wide UI state like theme.

```tsx
// src/features/auth/context/auth-context.tsx
"use client"

import { createContext, useContext, useReducer, type ReactNode } from "react"

import type { User } from "@/features/auth/types"

interface AuthState {
  user: User | null
  isLoading: boolean
}

type AuthAction =
  | { type: "SET_USER"; payload: User }
  | { type: "CLEAR_USER" }
  | { type: "SET_LOADING"; payload: boolean }

function authReducer(state: AuthState, action: AuthAction): AuthState {
  switch (action.type) {
    case "SET_USER":
      return { ...state, user: action.payload, isLoading: false }
    case "CLEAR_USER":
      return { ...state, user: null, isLoading: false }
    case "SET_LOADING":
      return { ...state, isLoading: action.payload }
    default:
      return state
  }
}

interface AuthContextValue extends AuthState {
  setUser: (user: User) => void
  clearUser: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(authReducer, {
    user: null,
    isLoading: true,
  })

  const value: AuthContextValue = {
    ...state,
    setUser: (user) => dispatch({ type: "SET_USER", payload: user }),
    clearUser: () => dispatch({ type: "CLEAR_USER" }),
  }

  return <AuthContext value={value}>{children}</AuthContext>
}

// Always export a typed hook — never export the context directly
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error("useAuth must be used within <AuthProvider>")
  return context
}
```

**Context rules:**
1. Always create a typed consuming hook (`useAuth`) — never export the context raw
2. The hook must throw if used outside the provider — catches missing wrappers early
3. Split contexts by concern — never one giant `AppContext`
4. Put heavy computations in `useMemo` inside the provider, not in every consumer

---

## Layer 3 — Zustand (Global Client State)

Use for client-side state that multiple features share: UI preferences, notifications, sidebar state, selected items across pages.

> **Zustand v5**: The default export was removed. Always use named imports:
> `import { create } from 'zustand'`
> `import { devtools, persist } from 'zustand/middleware'`

### Store File Structure

```
src/store/
├── ui-store.ts         ← sidebar, modals, toasts
├── user-store.ts       ← current user preferences
└── selection-store.ts  ← cross-feature selection state
```

One file per concern. Never one giant store.

### Store Template

```tsx
// src/store/ui-store.ts
import { create } from "zustand"
import { devtools, persist } from "zustand/middleware"

interface Toast {
  id: string
  message: string
  type: "success" | "error" | "info" | "warning"
}

interface UIState {
  // State
  isSidebarOpen: boolean
  toasts: Toast[]
  activeModal: string | null

  // Actions — co-located with state, not in a separate slice
  toggleSidebar: () => void
  setSidebarOpen: (open: boolean) => void
  addToast: (toast: Omit<Toast, "id">) => void
  removeToast: (id: string) => void
  openModal: (name: string) => void
  closeModal: () => void
}

export const useUIStore = create<UIState>()(
  devtools(
    (set) => ({
      // Initial state
      isSidebarOpen: true,
      toasts: [],
      activeModal: null,

      // Actions
      toggleSidebar: () =>
        set((state) => ({ isSidebarOpen: !state.isSidebarOpen }), false, "toggleSidebar"),

      setSidebarOpen: (open) =>
        set({ isSidebarOpen: open }, false, "setSidebarOpen"),

      addToast: (toast) =>
        set(
          (state) => ({
            toasts: [...state.toasts, { ...toast, id: crypto.randomUUID() }],
          }),
          false,
          "addToast",
        ),

      removeToast: (id) =>
        set(
          (state) => ({ toasts: state.toasts.filter((t) => t.id !== id) }),
          false,
          "removeToast",
        ),

      openModal: (name) =>
        set({ activeModal: name }, false, "openModal"),

      closeModal: () =>
        set({ activeModal: null }, false, "closeModal"),
    }),
    { name: "ui-store" },
  ),
)
```

### Selectors — Always Use Them

Never subscribe to the entire store. Always select only the slice you need. This prevents unnecessary re-renders.

```tsx
// WRONG — subscribes to entire store, re-renders on any change
const store = useUIStore()

// RIGHT — subscribes only to isSidebarOpen
const isSidebarOpen = useUIStore((state) => state.isSidebarOpen)
const toggleSidebar = useUIStore((state) => state.toggleSidebar)

// RIGHT — selecting multiple values with shallow comparison
import { useShallow } from "zustand/react/shallow"

const { toasts, removeToast } = useUIStore(
  useShallow((state) => ({
    toasts: state.toasts,
    removeToast: state.removeToast,
  })),
)
```

### Persisted Store

Use `persist` middleware for state that should survive page refreshes.

```tsx
// src/store/user-store.ts
import { create } from "zustand"
import { devtools, persist } from "zustand/middleware"

interface UserPreferences {
  theme: "light" | "dark" | "system"
  language: string
  compactMode: boolean
}

interface UserStore {
  preferences: UserPreferences
  setTheme: (theme: UserPreferences["theme"]) => void
  setLanguage: (language: string) => void
  toggleCompactMode: () => void
}

export const useUserStore = create<UserStore>()(
  devtools(
    persist(
      (set) => ({
        preferences: {
          theme: "system",
          language: "en",
          compactMode: false,
        },
        setTheme: (theme) =>
          set((state) => ({ preferences: { ...state.preferences, theme } }), false, "setTheme"),
        setLanguage: (language) =>
          set(
            (state) => ({ preferences: { ...state.preferences, language } }),
            false,
            "setLanguage",
          ),
        toggleCompactMode: () =>
          set(
            (state) => ({
              preferences: { ...state.preferences, compactMode: !state.preferences.compactMode },
            }),
            false,
            "toggleCompactMode",
          ),
      }),
      { name: "user-preferences" }, // localStorage key
    ),
    { name: "user-store" },
  ),
)
```

---

## Layer 4 — TanStack Query (Server State)

The following patterns assume an application that already uses TanStack Query for interactive remote state. Do not add a client query layer to static or server-rendered data by default.

### Query File Structure

Each feature owns its queries:

```
src/features/users/api/
├── queries.ts     ← useQuery hooks
└── mutations.ts   ← useMutation hooks
```

### Query Pattern

```tsx
// src/features/users/api/queries.ts
import { useQuery, useQueryClient } from "@tanstack/react-query"

import { apiClient } from "@/lib/api-client"
import type { User } from "@/features/users/types"

// Query key factory — single source of truth for all query keys in this feature
export const userKeys = {
  all: ["users"] as const,
  lists: () => [...userKeys.all, "list"] as const,
  list: (filters: UserFilters) => [...userKeys.lists(), filters] as const,
  details: () => [...userKeys.all, "detail"] as const,
  detail: (id: string) => [...userKeys.details(), id] as const,
}

async function fetchUsers(filters: UserFilters): Promise<User[]> {
  const { data } = await apiClient.get<User[]>("/users", { params: filters })
  return data
}

async function fetchUser(id: string): Promise<User> {
  const { data } = await apiClient.get<User>(`/users/${id}`)
  return data
}

export function useUsers(filters: UserFilters = {}) {
  return useQuery({
    queryKey: userKeys.list(filters),
    queryFn: () => fetchUsers(filters),
    staleTime: 5 * 60 * 1000, // 5 minutes
  })
}

export function useUser(id: string) {
  return useQuery({
    queryKey: userKeys.detail(id),
    queryFn: () => fetchUser(id),
    enabled: !!id, // never fetch with empty id
  })
}
```

### Mutation Pattern with Optimistic Updates

```tsx
// src/features/users/api/mutations.ts
import { useMutation, useQueryClient } from "@tanstack/react-query"

import { apiClient } from "@/lib/api-client"
import type { User, UpdateUserPayload } from "@/features/users/types"

import { userKeys } from "./queries"

async function updateUser(id: string, payload: UpdateUserPayload): Promise<User> {
  const { data } = await apiClient.patch<User>(`/users/${id}`, payload)
  return data
}

async function deleteUser(id: string): Promise<void> {
  await apiClient.delete(`/users/${id}`)
}

export function useUpdateUser() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: UpdateUserPayload }) =>
      updateUser(id, payload),

    // Optimistic update
    onMutate: async ({ id, payload }) => {
      // Cancel outgoing refetches for this user
      await queryClient.cancelQueries({ queryKey: userKeys.detail(id) })

      // Snapshot previous value
      const previousUser = queryClient.getQueryData<User>(userKeys.detail(id))

      // Optimistically update
      queryClient.setQueryData<User>(userKeys.detail(id), (old) =>
        old ? { ...old, ...payload } : old,
      )

      // Return context for rollback
      return { previousUser }
    },

    // Rollback on error
    onError: (_error, { id }, context) => {
      if (context?.previousUser) {
        queryClient.setQueryData(userKeys.detail(id), context.previousUser)
      }
    },

    // Always refetch after mutation settles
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
      // Remove from cache immediately
      queryClient.removeQueries({ queryKey: userKeys.detail(id) })
      // Refetch list
      queryClient.invalidateQueries({ queryKey: userKeys.lists() })
    },
  })
}
```

### Using Queries in Components

```tsx
// src/features/users/components/UserList.tsx
import { useUsers } from "@/features/users/api/queries"
import { useDeleteUser } from "@/features/users/api/mutations"

export function UserList() {
  const { data: users, isLoading, error } = useUsers()
  const { mutate: deleteUser, isPending: isDeleting } = useDeleteUser()

  if (isLoading) return <UserListSkeleton />
  if (error) return <ErrorState error={error} />
  if (!users?.length) return <EmptyState />

  return (
    <ul>
      {users.map((user) => (
        <UserCard
          key={user.id}
          isDeleting={isDeleting}
          user={user}
          onDelete={() => deleteUser(user.id)}
        />
      ))}
    </ul>
  )
}
```

**TanStack Query rules:**
1. Query key factories are mandatory — never inline string arrays
2. `enabled` guard on every query that depends on a param that might be empty
3. `staleTime` set explicitly on every query — never rely on global default alone
4. Invalidate on success for confirmed changes. Reconcile on settlement after optimistic writes or ambiguous failures.
5. Optimistic updates must include a rollback in `onError`
6. Never store query results in local state (`const [users, setUsers] = useState(queryData)`)

---

## Layer 5 — URL State

Use when state should be shareable, bookmarkable, or preserved on browser back.

```tsx
// src/features/users/hooks/useUserFilters.ts
"use client"

import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { useCallback } from "react"

interface UserFilters {
  search: string
  role: string
  page: number
}

export function useUserFilters(): [UserFilters, (filters: Partial<UserFilters>) => void] {
  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()

  const filters: UserFilters = {
    search: searchParams.get("search") ?? "",
    role: searchParams.get("role") ?? "all",
    page: Number(searchParams.get("page") ?? "1"),
  }

  const setFilters = useCallback(
    (updates: Partial<UserFilters>) => {
      const params = new URLSearchParams(searchParams.toString())

      Object.entries(updates).forEach(([key, value]) => {
        if (value === "" || value === null || value === undefined) {
          params.delete(key)
        } else {
          params.set(key, String(value))
        }
      })

      // Reset to page 1 when filters change
      if (!("page" in updates)) {
        params.set("page", "1")
      }

      router.push(`${pathname}?${params.toString()}`, { scroll: false })
    },
    [router, pathname, searchParams],
  )

  return [filters, setFilters]
}
```

---

## Layer 6 — Form State (React Hook Form + Zod)

For the complex form example below use React Hook Form with Zod. Keep simple forms native when possible.

```tsx
// src/features/users/components/CreateUserForm.tsx
"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { useCreateUser } from "@/features/users/api/mutations"

// Schema defined outside the component — reusable and testable
const createUserSchema = z.object({
  name: z.string().min(2, "Name must be at least 2 characters").max(50),
  email: z.email("Invalid email address"),
  role: z.enum(["admin", "editor", "viewer"], {
    error: "Role is required",
  }),
})

type CreateUserFormValues = z.infer<typeof createUserSchema>

interface CreateUserFormProps {
  onSuccess?: () => void
}

export function CreateUserForm({ onSuccess }: CreateUserFormProps) {
  const { mutate: createUser, isPending } = useCreateUser()

  const form = useForm<CreateUserFormValues>({
    resolver: zodResolver(createUserSchema),
    defaultValues: {
      name: "",
      email: "",
      role: "viewer",
    },
  })

  function handleSubmit(values: CreateUserFormValues) {
    createUser(values, {
      onSuccess: () => {
        form.reset()
        onSuccess?.()
      },
      onError: (error) => {
        // Map server errors to form fields
        form.setError("email", { message: "This email is already in use" })
      },
    })
  }

  return (
    <Form {...form}>
      <form className="space-y-4" onSubmit={form.handleSubmit(handleSubmit)}>
        <FormField
          control={form.control}
          name="name"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Name</FormLabel>
              <FormControl>
                <Input placeholder="Jane Smith" {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="email"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Email</FormLabel>
              <FormControl>
                <Input placeholder="jane@example.com" type="email" {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <Button disabled={isPending} type="submit">
          {isPending ? "Creating..." : "Create User"}
        </Button>
      </form>
    </Form>
  )
}
```

**Form rules:**
1. Schema always defined outside the component — never inline in `useForm`
2. Type is always `z.infer<typeof schema>` — never duplicated manually
3. Server errors mapped to specific form fields in `onError` using `form.setError`
4. Submit button disabled while `isPending` — prevents double-submit
5. Form reset on success — controlled by `onSuccess` callback

---

## useEffectEvent (React 19.3)

Use when an effect needs to read a value at call time but NOT re-run when that value changes.

```ts
import { useEffectEvent } from 'react'

// Use when: an effect needs to read a value but not re-run when it changes.
// Do NOT use as a general useCallback replacement.
function useSync(filters: Filters) {
  const getAuth = useEffectEvent(() => authStore.getState().token)

  useEffect(() => {
    const token = getAuth() // reads latest token without token being a dependency
    sync(filters, token)
  }, [filters]) // only re-runs when filters change
}
```

---

## Derived State Rules

If a value can be computed from existing state, never store it separately.

```tsx
// WRONG — totalPrice is derived from items, should not be state
const [items, setItems] = useState<CartItem[]>([])
const [totalPrice, setTotalPrice] = useState(0)

// RIGHT — derive it
const [items, setItems] = useState<CartItem[]>([])
const totalPrice = items.reduce((sum, item) => sum + item.price * item.quantity, 0)

// WRONG — user is derived from query data
const { data: userData } = useUser(id)
const [user, setUser] = useState(userData)

// RIGHT — use query data directly
const { data: user, isLoading } = useUser(id)
```

---

## State Colocation Rule

State lives as close to where it is used as possible. Only lift it when two or more components need it.

```
Single component → useState inside that component
Sibling components → lift to nearest common parent
Multiple components across a feature → Context or feature-level store
Multiple features → Zustand global store
Needs to persist on refresh → Zustand with persist middleware
Comes from API → TanStack Query
Lives in URL → useSearchParams
```

---

## Anti-Patterns

### Never mirror server state into local state
```tsx
// WRONG — creates two sources of truth that drift
const { data: users } = useUsers()
const [localUsers, setLocalUsers] = useState(users)

// RIGHT — use query data directly, mutations update the cache
const { data: users } = useUsers()
```

### Never use useEffect to sync state
```tsx
// WRONG — syncing state with useEffect
const [fullName, setFullName] = useState("")
useEffect(() => {
  setFullName(`${firstName} ${lastName}`)
}, [firstName, lastName])

// RIGHT — derive it
const fullName = `${firstName} ${lastName}`
```

### Never put server state in Zustand
```tsx
// WRONG — Zustand for API data
const useUserStore = create((set) => ({
  users: [],
  fetchUsers: async () => {
    const data = await apiClient.get("/users")
    set({ users: data })
  },
}))

// One option for an interactive client query
const { data: users } = useUsers()
```

### Subscribe to changes when rendering
```tsx
// WRONG — accessing store outside a component (loses reactivity)
const state = useUIStore.getState()
if (state.isSidebarOpen) showPanel()

// RIGHT — use getState only for one-off imperative actions (e.g. in event handlers)
// For rendering, always use the hook
```

### Never put everything in one Zustand store
```tsx
// WRONG — one god store
const useStore = create(() => ({
  user: null,
  sidebar: false,
  toasts: [],
  products: [],
  cart: [],
  filters: {},
}))

// RIGHT — one store per concern
const useUIStore = create(() => ({ sidebar: false }))
const useCartStore = create(() => ({ items: [] as string[] }))
```

---

## State Architecture Checklist

Before shipping any state logic, verify:

- [ ] State decision tree was followed — right tool chosen for the type of state
- [ ] No server state stored in `useState` or Zustand
- [ ] No derived state stored — computed inline instead
- [ ] No `useEffect` used to sync one state from another
- [ ] TanStack Query keys use the factory pattern
- [ ] Mutations reconcile only affected keys after a confirmed or uncertain write
- [ ] If using devtools, redact state and restrict instrumentation to development
- [ ] Zustand consumers use selectors, not full store subscription
- [ ] Each form has one state owner and server validation
- [ ] URL state used for any filter/sort/page that should be shareable
- [ ] Context throws if consumed outside its provider

## SSR and identity isolation gate

Never write request-specific data to a module-global store on the server. For server-seeded or route-scoped Zustand state, instantiate a vanilla store per request/provider, seed client and server consistently, and reset on intended route/user change. RSCs must not read or mutate client stores. A module-level browser store is acceptable only for non-request-specific client state. Persist allowlisted non-sensitive preferences, version persisted schemas and handle hydration. Do not store tokens in Zustand or devtools. TanStack Query or framework loaders own server state; clear user-scoped caches at logout and account switch. [Zustand Next.js guide](https://zustand.docs.pmnd.rs/learn/guides/nextjs).
