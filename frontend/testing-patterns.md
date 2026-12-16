# Testing Patterns Skill

## Purpose
This skill defines what to test, how to test it, and what never to test. Tests exist to give confidence that the application works for users — not to verify implementation details. Every pattern here follows that principle.

---

## Testing Philosophy

**Test behavior, not implementation.**
- Ask: "What does a user see or do?" — not "What does this function return internally?"
- Tests should survive a refactor. If you rename a function and 10 tests break, those tests were testing implementation.
- Tests should fail when behavior breaks. If you can delete production code and tests still pass, the tests are not testing anything.

**The testing pyramid:**
```
         /‾‾‾‾‾‾‾‾‾\
        /   E2E (10%)  \       Playwright — critical user journeys
       /‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\
      / Integration (30%) \    RTL + MSW — feature-level flows
     /‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\
    /     Unit (60%)        \  Vitest — utils, hooks, reducers
   /‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\
```

**Coverage targets:**
- `src/lib/` — 95%+ (pure functions, utils, error handling)
- `src/features/*/hooks/` — 90%+ (custom hooks with logic)
- `src/features/*/components/` — 80%+ (component behavior)
- `src/components/shared/` — 80%+ (shared UI behavior)
- `src/components/ui/` — exempt (shadcn primitives, tested upstream)
- `src/app/` — covered by E2E, not unit tests

---

## Stack

| Tool | Purpose |
|------|---------|
| **Vitest** | Test runner, assertions, mocking |
| **React Testing Library** | Component and hook testing |
| **@testing-library/user-event** | Realistic user interaction simulation |
| **@testing-library/jest-dom** | DOM assertion matchers |
| **MSW v3** | API mocking at the network layer (requires Node.js 22+; ESM-only) |
| **Playwright** | End-to-end browser tests |

---

## File Placement Rules

```
# Unit tests — co-located with the file they test
src/lib/utils.ts              → src/lib/utils.test.ts
src/features/auth/hooks/useAuth.ts  → src/features/auth/hooks/useAuth.test.ts

# Component tests — co-located with the component
src/features/users/components/UserCard.tsx  → src/features/users/components/UserCard.test.tsx

# Integration tests — co-located with the feature entry point
src/features/users/  → src/features/users/users.integration.test.tsx

# E2E tests — in a top-level e2e/ folder
e2e/
├── auth.spec.ts
├── users.spec.ts
└── fixtures/
    └── auth.fixture.ts
```

**Rule:** Never put tests in a separate `__tests__` folder. Co-location means the test is always found next to the code it covers.

---

## Part 1 — Unit Tests (Vitest)

For pure functions, reducers, validators, and utilities.

### Utility function tests

```tsx
// src/lib/utils.test.ts
import { describe, expect, it } from "vitest"

import { cn, formatDate, sleep } from "./utils"

describe("cn", () => {
  it("merges class names", () => {
    expect(cn("px-2", "py-2")).toBe("px-2 py-2")
  })

  it("resolves tailwind conflicts in favour of last class", () => {
    expect(cn("px-2", "px-4")).toBe("px-4")
  })

  it("ignores falsy values", () => {
    expect(cn("px-2", false, null, undefined, "py-2")).toBe("px-2 py-2")
  })
})

describe("formatDate", () => {
  it("formats a date string to readable format", () => {
    expect(formatDate("2024-01-15")).toBe("January 15, 2024")
  })

  it("accepts a Date object", () => {
    expect(formatDate(new Date("2024-06-01"))).toBe("June 1, 2024")
  })
})

describe("sleep", () => {
  it("resolves after the given delay", async () => {
    const start = Date.now()
    await sleep(50)
    expect(Date.now() - start).toBeGreaterThanOrEqual(45)
  })
})
```

### Reducer tests

```tsx
// src/features/checkout/hooks/useCheckoutState.test.ts
import { describe, expect, it } from "vitest"

// Test the reducer in isolation — import it directly (not through the hook)
import { checkoutReducer, initialState } from "./useCheckoutState"

describe("checkoutReducer", () => {
  it("advances to next step on NEXT_STEP", () => {
    const state = checkoutReducer(initialState, { type: "NEXT_STEP" })
    expect(state.step).toBe("shipping")
  })

  it("does not advance past the last step", () => {
    const lastStepState = { ...initialState, step: "confirm" as const }
    const state = checkoutReducer(lastStepState, { type: "NEXT_STEP" })
    expect(state.step).toBe("confirm")
  })

  it("sets error on SUBMIT_ERROR", () => {
    const state = checkoutReducer(initialState, {
      type: "SUBMIT_ERROR",
      payload: "Payment declined",
    })
    expect(state.error).toBe("Payment declined")
    expect(state.isSubmitting).toBe(false)
  })

  it("clears error on NEXT_STEP", () => {
    const errorState = { ...initialState, error: "some error" }
    const state = checkoutReducer(errorState, { type: "NEXT_STEP" })
    expect(state.error).toBeNull()
  })

  it("resets to initial state on RESET", () => {
    const dirtyState = { step: "payment" as const, isSubmitting: true, error: "oops" }
    expect(checkoutReducer(dirtyState, { type: "RESET" })).toEqual(initialState)
  })
})
```

### Zod schema tests

```tsx
// src/features/users/validators.test.ts
import { z } from "zod"
import { describe, expect, it } from "vitest"

import { createUserSchema } from "./validators"

describe("createUserSchema", () => {
  it("accepts valid input", () => {
    const result = createUserSchema.safeParse({
      name: "Jane Smith",
      email: "jane@example.com",
      role: "editor",
    })
    expect(result.success).toBe(true)
  })

  it("rejects name shorter than 2 characters", () => {
    const result = createUserSchema.safeParse({ name: "J", email: "j@example.com", role: "viewer" })
    expect(result.success).toBe(false)
    if (result.success) throw new Error("Expected schema rejection")
    expect(z.flattenError(result.error).fieldErrors.name).toContain("Name must be at least 2 characters")
  })

  it("rejects invalid email", () => {
    const result = createUserSchema.safeParse({ name: "Jane", email: "not-an-email", role: "viewer" })
    expect(result.success).toBe(false)
    if (result.success) throw new Error("Expected schema rejection")
    expect(z.flattenError(result.error).fieldErrors.email).toBeDefined()
  })

  it("rejects invalid role", () => {
    const result = createUserSchema.safeParse({ name: "Jane", email: "j@example.com", role: "superuser" })
    expect(result.success).toBe(false)
  })
})
```

---

## Part 2 — Hook Tests

Use `renderHook` from React Testing Library. Wrap with any required providers.

### Custom hook test

```tsx
// src/features/auth/hooks/useAuth.test.tsx
import { renderHook, act } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { AuthProvider } from "@/features/auth/context/auth-context"
import { mockUser } from "@/test/fixtures/user"

import { useAuth } from "./useAuth"

// Wrapper provides the required context
function wrapper({ children }: { children: React.ReactNode }) {
  return <AuthProvider>{children}</AuthProvider>
}

describe("useAuth", () => {
  it("initialises with no user", () => {
    const { result } = renderHook(() => useAuth(), { wrapper })
    expect(result.current.user).toBeNull()
  })

  it("sets user on setUser call", () => {
    const { result } = renderHook(() => useAuth(), { wrapper })

    act(() => {
      result.current.setUser(mockUser)
    })

    expect(result.current.user).toEqual(mockUser)
  })

  it("clears user on clearUser call", () => {
    const { result } = renderHook(() => useAuth(), { wrapper })

    act(() => {
      result.current.setUser(mockUser)
      result.current.clearUser()
    })

    expect(result.current.user).toBeNull()
  })

  it("throws when used outside AuthProvider", () => {
    // Suppress React's error boundary console.error for this test
    const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {})

    expect(() => renderHook(() => useAuth())).toThrow(
      "useAuth must be used within <AuthProvider>",
    )

    consoleSpy.mockRestore()
  })
})
```

### Hook with TanStack Query

```tsx
// src/features/users/api/users.queries.test.tsx
import { renderHook, waitFor } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { createTestWrapper } from "@/test/utils/create-test-wrapper"

import { useUser, useUsers } from "./users.queries"

// createTestWrapper provides QueryClientProvider with a fresh client per test
describe("useUsers", () => {
  it("returns users from API", async () => {
    const { result } = renderHook(() => useUsers(), { wrapper: createTestWrapper() })

    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    expect(result.current.data?.data).toHaveLength(3)
  })

  it("is in loading state initially", () => {
    const { result } = renderHook(() => useUsers(), { wrapper: createTestWrapper() })
    expect(result.current.isLoading).toBe(true)
  })
})

describe("useUser", () => {
  it("fetches a single user by id", async () => {
    const { result } = renderHook(() => useUser("user_01"), { wrapper: createTestWrapper() })

    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    expect(result.current.data?.id).toBe("user_01")
  })

  it("does not fetch when id is empty", () => {
    const { result } = renderHook(() => useUser(""), { wrapper: createTestWrapper() })
    expect(result.current.fetchStatus).toBe("idle")
  })
})
```

---

## Part 3 — Component Tests (React Testing Library)

### The test wrapper utility

Create once, use everywhere:

```tsx
// src/test/utils/create-test-wrapper.tsx
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import type { ReactNode } from "react"

export function createTestWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false },
    },
  })

  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  }
}

// For tests needing multiple providers
export function createFullWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false },
    },
  })

  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          {children}
        </AuthProvider>
      </QueryClientProvider>
    )
  }
}
```

### Component rendering test

```tsx
// src/features/users/components/UserCard.test.tsx
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { buildUser, mockUser } from "@/test/fixtures/user"

import { UserCard } from "./UserCard"

describe("UserCard", () => {
  it("renders user name and email", () => {
    render(<UserCard user={mockUser} />)

    expect(screen.getByText(mockUser.name)).toBeInTheDocument()
    expect(screen.getByText(mockUser.email)).toBeInTheDocument()
  })

  it("renders the correct role badge", () => {
    render(<UserCard user={mockUser} />)
    expect(screen.getByText("editor")).toBeInTheDocument()
  })

  it("renders avatar when avatarUrl is provided", () => {
    const user = buildUser({ avatarUrl: "https://example.com/avatar.jpg" })
    render(<UserCard user={user} />)

    expect(screen.getByRole("img", { name: /avatar/i })).toHaveAttribute(
      "src",
      "https://example.com/avatar.jpg",
    )
  })

  it("renders initials when avatarUrl is null", () => {
    render(<UserCard user={mockUser} />)
    // mockUser has no avatarUrl — expect initials from name
    expect(screen.getByText("JS")).toBeInTheDocument()  // Jane Smith → JS
  })
})
```

### Interaction test

```tsx
describe("UserCard interactions", () => {
  it("calls onEdit with user id when edit button is clicked", async () => {
    const onEdit = vi.fn()
    const user = userEvent.setup()

    render(<UserCard onEdit={onEdit} user={mockUser} />)
    await user.click(screen.getByRole("button", { name: /edit/i }))

    expect(onEdit).toHaveBeenCalledOnce()
    expect(onEdit).toHaveBeenCalledWith(mockUser.id)
  })

  it("calls onDelete with user id when delete is confirmed", async () => {
    const onDelete = vi.fn()
    const user = userEvent.setup()

    render(<UserCard onDelete={onDelete} user={mockUser} />)

    // Click delete → confirmation dialog appears
    await user.click(screen.getByRole("button", { name: /delete/i }))
    expect(screen.getByRole("dialog")).toBeInTheDocument()

    // Confirm
    await user.click(screen.getByRole("button", { name: /confirm/i }))

    expect(onDelete).toHaveBeenCalledOnce()
    expect(onDelete).toHaveBeenCalledWith(mockUser.id)
  })

  it("does not call onDelete when deletion is cancelled", async () => {
    const onDelete = vi.fn()
    const user = userEvent.setup()

    render(<UserCard onDelete={onDelete} user={mockUser} />)
    await user.click(screen.getByRole("button", { name: /delete/i }))
    await user.click(screen.getByRole("button", { name: /cancel/i }))

    expect(onDelete).not.toHaveBeenCalled()
  })

  it("is keyboard accessible — edit button activates on Enter", async () => {
    const onEdit = vi.fn()
    const user = userEvent.setup()

    render(<UserCard onEdit={onEdit} user={mockUser} />)
    await user.tab()  // focus the edit button
    await user.keyboard("{Enter}")

    expect(onEdit).toHaveBeenCalledOnce()
  })
})
```

### Async / loading state test

```tsx
describe("UserCard async states", () => {
  it("shows skeleton when isLoading is true", () => {
    render(<UserCard isLoading user={mockUser} />)

    expect(screen.queryByText(mockUser.name)).not.toBeInTheDocument()
    expect(screen.getByTestId("user-card-skeleton")).toBeInTheDocument()
  })

  it("shows error state when error is provided", () => {
    const error = new Error("Failed to load user")
    render(<UserCard error={error} user={mockUser} />)

    expect(screen.getByText(/failed to load/i)).toBeInTheDocument()
  })
})
```

---

## Part 4 — Form Tests

```tsx
// src/features/users/components/CreateUserForm.test.tsx
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { createTestWrapper } from "@/test/utils/create-test-wrapper"

import { CreateUserForm } from "./CreateUserForm"

describe("CreateUserForm", () => {
  it("renders all form fields", () => {
    render(<CreateUserForm />, { wrapper: createTestWrapper() })

    expect(screen.getByLabelText(/name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument()
    expect(screen.getByRole("combobox", { name: /role/i })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: /create user/i })).toBeInTheDocument()
  })

  it("shows validation errors when submitted empty", async () => {
    const user = userEvent.setup()
    render(<CreateUserForm />, { wrapper: createTestWrapper() })

    await user.click(screen.getByRole("button", { name: /create user/i }))

    expect(await screen.findByText(/name must be at least 2/i)).toBeInTheDocument()
    expect(await screen.findByText(/invalid email/i)).toBeInTheDocument()
  })

  it("shows error when name is too short", async () => {
    const user = userEvent.setup()
    render(<CreateUserForm />, { wrapper: createTestWrapper() })

    await user.type(screen.getByLabelText(/name/i), "J")
    await user.click(screen.getByRole("button", { name: /create user/i }))

    expect(await screen.findByText(/at least 2 characters/i)).toBeInTheDocument()
  })

  it("submits with valid values and calls onSuccess", async () => {
    const onSuccess = vi.fn()
    const user = userEvent.setup()

    render(<CreateUserForm onSuccess={onSuccess} />, { wrapper: createTestWrapper() })

    await user.type(screen.getByLabelText(/name/i), "Jane Smith")
    await user.type(screen.getByLabelText(/email/i), "jane@example.com")
    await user.selectOptions(screen.getByRole("combobox", { name: /role/i }), "editor")

    await user.click(screen.getByRole("button", { name: /create user/i }))

    await waitFor(() => expect(onSuccess).toHaveBeenCalledOnce())
  })

  it("disables submit button while submitting", async () => {
    const user = userEvent.setup()
    render(<CreateUserForm />, { wrapper: createTestWrapper() })

    await user.type(screen.getByLabelText(/name/i), "Jane Smith")
    await user.type(screen.getByLabelText(/email/i), "jane@example.com")

    await user.click(screen.getByRole("button", { name: /create user/i }))

    // Button should be disabled during submission
    expect(screen.getByRole("button", { name: /creating/i })).toBeDisabled()
  })

  it("resets form after successful submission", async () => {
    const user = userEvent.setup()
    render(<CreateUserForm />, { wrapper: createTestWrapper() })

    await user.type(screen.getByLabelText(/name/i), "Jane Smith")
    await user.type(screen.getByLabelText(/email/i), "jane@example.com")
    await user.click(screen.getByRole("button", { name: /create user/i }))

    await waitFor(() => {
      expect(screen.getByLabelText(/name/i)).toHaveValue("")
      expect(screen.getByLabelText(/email/i)).toHaveValue("")
    })
  })
})
```

---

## Part 5 — Integration Tests

Integration tests render a full feature with real MSW handlers, testing the entire flow from user interaction to API response.

### MSW v3 server setup

Create `src/mocks/server.ts` using the MSW v3 API:

```ts
// src/mocks/server.ts
import { setupServer } from "msw/node"

import { handlers } from "./handlers"

// MSW v3: ESM-only (no require()), Node.js 22+ required
export const server = setupServer(...handlers)
```

Wire into your Vitest setup file:

```ts
// src/test/setup.ts
import "@testing-library/jest-dom"
import { afterAll, afterEach, beforeAll } from "vitest"

import { server } from "@/mocks/server"

// MSW v3: onUnhandledFrame (was onUnhandledRequest in v2)
beforeAll(() => server.listen({ onUnhandledFrame: "error" }))
afterEach(() => server.resetHandlers())
// MSW v3: server.close() returns a Promise — must be awaited
afterAll(async () => { await server.close() })
```

For GraphQL handlers (moved to dedicated entrypoint in v3):
```ts
// src/mocks/handlers.ts
import { graphql } from "msw/graphql"  // v3: was 'msw' in v2
import { http, HttpResponse } from "msw"

export const handlers = [
  http.get("/api/users", () => HttpResponse.json({ data: [] })),
  graphql.query("GetUser", ({ variables }) =>
    HttpResponse.json({ data: { user: null } })
  ),
]
```

```tsx
// src/features/users/users.integration.test.tsx
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw"
import { describe, expect, it } from "vitest"

import { server } from "@/mocks/server"
import { buildUser, mockPaginatedUsers } from "@/test/fixtures/user"
import { createTestWrapper } from "@/test/utils/create-test-wrapper"

import { UsersFeature } from "./UsersFeature"

describe("Users feature", () => {
  it("loads and displays the user list", async () => {
    render(<UsersFeature />, { wrapper: createTestWrapper() })

    // Loading skeleton appears first
    expect(screen.getAllByTestId("user-card-skeleton")).toHaveLength(5)

    // Then users appear
    await waitFor(() => {
      expect(screen.getByText("Jane Smith")).toBeInTheDocument()
      expect(screen.getByText("Bob Jones")).toBeInTheDocument()
    })
  })

  it("filters users by search query", async () => {
    const user = userEvent.setup()
    render(<UsersFeature />, { wrapper: createTestWrapper() })

    await waitFor(() => expect(screen.getByText("Jane Smith")).toBeInTheDocument())

    await user.type(screen.getByRole("searchbox"), "jane")

    // MSW returns filtered response based on the query param
    await waitFor(() => {
      expect(screen.getByText("Jane Smith")).toBeInTheDocument()
      expect(screen.queryByText("Bob Jones")).not.toBeInTheDocument()
    })
  })

  it("creates a new user", async () => {
    const user = userEvent.setup()
    render(<UsersFeature />, { wrapper: createTestWrapper() })

    await waitFor(() => expect(screen.getByText("Jane Smith")).toBeInTheDocument())

    // Open create form
    await user.click(screen.getByRole("button", { name: /new user/i }))

    // Fill form
    await user.type(screen.getByLabelText(/name/i), "New Person")
    await user.type(screen.getByLabelText(/email/i), "new@example.com")
    await user.click(screen.getByRole("button", { name: /create/i }))

    // New user appears in list
    await waitFor(() => {
      expect(screen.getByText("New Person")).toBeInTheDocument()
    })
  })

  it("shows an error message when the API fails", async () => {
    server.use(
      http.get("*/users", () =>
        HttpResponse.json({ message: "Service unavailable" }, { status: 503 }),
      ),
    )

    render(<UsersFeature />, { wrapper: createTestWrapper() })

    await waitFor(() => {
      expect(screen.getByText(/something went wrong/i)).toBeInTheDocument()
    })
  })

  it("deletes a user and removes them from the list", async () => {
    const user = userEvent.setup()
    render(<UsersFeature />, { wrapper: createTestWrapper() })

    await waitFor(() => expect(screen.getByText("Jane Smith")).toBeInTheDocument())

    const janeCard = screen.getByTestId("user-card-user_01")
    await user.click(within(janeCard).getByRole("button", { name: /delete/i }))
    await user.click(screen.getByRole("button", { name: /confirm/i }))

    await waitFor(() => {
      expect(screen.queryByText("Jane Smith")).not.toBeInTheDocument()
    })
  })
})
```

---

## Part 6 — E2E Tests (Playwright)

E2E tests cover critical user journeys. They run against the real application (or a staging environment). Cover the golden paths only — do not duplicate integration test scenarios in E2E.

### Setup

```bash
pnpm add -D @playwright/test
pnpm exec playwright install chromium
```

Create `playwright.config.ts`:

```ts
import { defineConfig, devices } from "@playwright/test"

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env["CI"],
  retries: process.env["CI"] ? 2 : 0,
  workers: process.env["CI"] ? 1 : undefined,
  reporter: process.env["CI"] ? "github" : "html",
  use: {
    baseURL: process.env["E2E_BASE_URL"] ?? "http://localhost:3000",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  ],
  webServer: {
    command: "pnpm dev",
    url: "http://localhost:3000",
    reuseExistingServer: !process.env["CI"],
  },
})
```

### Auth fixture

```ts
// e2e/fixtures/auth.fixture.ts
import { test as base } from "@playwright/test"

interface AuthFixture {
  authenticatedPage: void
}

export const test = base.extend<AuthFixture>({
  authenticatedPage: async ({ page }, use) => {
    // Navigate to login
    await page.goto("/login")

    // Fill credentials
    await page.getByLabel("Email").fill("test@example.com")
    await page.getByLabel("Password").fill("password123")
    await page.getByRole("button", { name: /sign in/i }).click()

    // Wait for redirect to dashboard
    await page.waitForURL("/dashboard")

    await use()
  },
})

export { expect } from "@playwright/test"
```

### E2E test

```ts
// e2e/users.spec.ts
import { test, expect } from "./fixtures/auth.fixture"

test.describe("Users management", () => {
  test.beforeEach(async ({ page, authenticatedPage }) => {
    await page.goto("/users")
  })

  test("shows the user list", async ({ page }) => {
    await expect(page.getByRole("heading", { name: /users/i })).toBeVisible()
    const count = await page.getByTestId("user-card").count()
    expect(count).toBeGreaterThan(0)
  })

  test("creates a new user end-to-end", async ({ page }) => {
    await page.getByRole("button", { name: /new user/i }).click()

    await page.getByLabel("Name").fill("E2E Test User")
    await page.getByLabel("Email").fill("e2e@example.com")
    await page.getByRole("combobox", { name: /role/i }).selectOption("editor")

    await page.getByRole("button", { name: /create user/i }).click()

    // User appears in list
    await expect(page.getByText("E2E Test User")).toBeVisible()
  })

  test("shows validation errors on empty form submit", async ({ page }) => {
    await page.getByRole("button", { name: /new user/i }).click()
    await page.getByRole("button", { name: /create/i }).click()

    await expect(page.getByText(/at least 2 characters/i)).toBeVisible()
    await expect(page.getByText(/invalid email/i)).toBeVisible()
  })
})

test.describe("Authentication", () => {
  test("redirects to login when unauthenticated", async ({ page }) => {
    await page.goto("/dashboard")
    await expect(page).toHaveURL("/login")
  })

  test("logs out successfully", async ({ page, authenticatedPage }) => {
    await page.goto("/dashboard")
    await page.getByRole("button", { name: /account menu/i }).click()
    await page.getByRole("menuitem", { name: /sign out/i }).click()

    await expect(page).toHaveURL("/login")
    await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible()
  })
})
```

### Instant navigation assertion (`@next/playwright`)

Next.js 16 ships `instant()` from `@next/playwright` to assert that a navigation was client-side (no full reload):

```ts
// pnpm add -D @next/playwright
import { instant } from "@next/playwright"
import { test, expect } from "./fixtures/auth.fixture"

test("navigates to settings without full reload", async ({ page, authenticatedPage }) => {
  await page.goto("/dashboard")

  const nav = instant(page)                               // start watching
  await page.getByRole("link", { name: /settings/i }).click()
  await nav                                               // resolves when instant nav completes

  await expect(page).toHaveURL("/settings")
})
```

Use `instant()` only when testing client-side navigation performance — not for all link tests.
```

---

## Part 7 — Mocking Patterns

### Mock a module

```tsx
// Mock a module completely
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    back: vi.fn(),
  }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/",
}))

// Mock a module partially — keep real implementation, override one export
vi.mock("@/lib/api-client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api-client")>()
  return {
    ...actual,
    apiClient: {
      ...actual.apiClient,
      get: vi.fn(),
    },
  }
})
```

### Mock timers

```tsx
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

describe("polling behavior", () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it("polls every 10 seconds", async () => {
    const fetchSpy = vi.fn().mockResolvedValue({ status: "running" })
    render(<JobStatus fetch={fetchSpy} jobId="job_01" />)

    // Initial fetch
    await waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(1))

    // Advance 10 seconds
    await act(async () => {
      vi.advanceTimersByTime(10_000)
    })

    expect(fetchSpy).toHaveBeenCalledTimes(2)
  })
})
```

### Mock IntersectionObserver (for infinite scroll)

```tsx
// src/test/setup.ts — add to global setup
const mockIntersectionObserver = vi.fn().mockImplementation((callback) => ({
  observe: vi.fn().mockImplementation((el) => {
    callback([{ isIntersecting: true, target: el }])
  }),
  unobserve: vi.fn(),
  disconnect: vi.fn(),
}))

Object.defineProperty(window, "IntersectionObserver", {
  writable: true,
  value: mockIntersectionObserver,
})
```

---

## Part 8 — Snapshot Testing

Use snapshots sparingly — only for components where the exact structure matters (rich text output, complex SVG, email templates). Never for components that change frequently.

```tsx
// Use inline snapshots — they live in the test file, not a separate folder
it("renders the error state correctly", () => {
  const { container } = render(<ErrorDisplay error={new Error("Not found")} />)

  expect(container.firstChild).toMatchInlineSnapshot(`
    <div class="flex flex-col items-center gap-3 py-12 text-center">
      <svg .../>
      <p class="font-medium">Something went wrong</p>
      <p class="text-sm text-muted-foreground">Not found</p>
    </div>
  `)
})
```

**Snapshot rules:**
1. Prefer inline snapshots over external `.snap` files
2. Never snapshot entire page components — too brittle
3. If a snapshot update is needed, review the diff carefully before accepting
4. Never commit auto-updated snapshots without reading them

---

## Query Priority (Most to Least Preferred)

Always query in this order. Only fall back to the next option when the preferred one genuinely does not apply.

| Priority | Query | Use when |
|----------|-------|---------|
| 1 | `getByRole` | Interactive elements (button, link, input, combobox, etc.) |
| 2 | `getByLabelText` | Form fields with labels |
| 3 | `getByPlaceholderText` | Inputs with placeholder only (no label) |
| 4 | `getByText` | Non-interactive text content |
| 5 | `getByDisplayValue` | Select/input current value |
| 6 | `getByAltText` | Images |
| 7 | `getByTitle` | Title attribute |
| 8 | `getByTestId` | Only when no semantic alternative exists |

**Rule:** `getByTestId` is the escape hatch — not the default. If you find yourself using it often, the component is not accessible enough.

---

## Anti-Patterns

### Never test implementation details
```tsx
// WRONG — tests internal state
expect(component.state("isLoading")).toBe(true)

// WRONG — tests function was called internally
const spy = vi.spyOn(component.instance(), "fetchData")
expect(spy).toHaveBeenCalled()

// RIGHT — test what the user sees
expect(screen.getByTestId("spinner")).toBeInTheDocument()
```

### Never use act() manually unless React tells you to
```tsx
// WRONG — wrapping everything in act() manually
act(() => {
  fireEvent.click(button)
})

// RIGHT — userEvent handles act() internally
await user.click(button)
```

### Never use fireEvent when userEvent will do
```tsx
// WRONG — fireEvent doesn't simulate full browser event sequence
fireEvent.change(input, { target: { value: "hello" } })

// RIGHT — userEvent simulates real keyboard input
await user.type(input, "hello")
```

### Never assert on styles or class names
```tsx
// WRONG — tests implementation, breaks on refactor
expect(button).toHaveClass("bg-blue-500")

// RIGHT — test visible behavior
expect(button).toBeDisabled()
expect(button).toHaveAttribute("aria-pressed", "true")
```

### Never use waitFor for things that happen synchronously
```tsx
// WRONG — unnecessary async
await waitFor(() => expect(screen.getByText("Hello")).toBeInTheDocument())

// RIGHT — synchronous query is enough
expect(screen.getByText("Hello")).toBeInTheDocument()
```

### Never share QueryClient between tests
```tsx
// WRONG — cached data from one test bleeds into another
const queryClient = new QueryClient()

describe("...", () => {
  it("test 1", () => { render(<C />, { wrapper: Wrapper }) })
  it("test 2", () => { render(<C />, { wrapper: Wrapper }) })  // sees test 1's cache
})

// RIGHT — fresh QueryClient per test via createTestWrapper()
it("test 1", () => { render(<C />, { wrapper: createTestWrapper() }) })
it("test 2", () => { render(<C />, { wrapper: createTestWrapper() }) })
```

---

## Testing Checklist

Before marking any feature's tests complete, verify:

- [ ] Unit tests exist for all utils, validators, and reducers
- [ ] Hook tests cover: initial state, state transitions, error cases, throws outside provider
- [ ] Component tests cover: renders correctly, primary interaction, loading state, error state, empty state
- [ ] Form tests cover: empty submit (validation errors), invalid input, valid submit, loading during submit, reset after success
- [ ] Integration test covers the full feature happy path and the API error state
- [ ] MSW v3 server setup uses `onUnhandledFrame` (not `onUnhandledRequest`) and `await server.close()`
- [ ] MSW handler exists for every endpoint the feature calls
- [ ] No `getByTestId` used where a semantic query would work
- [ ] No `fireEvent` — only `userEvent`
- [ ] No shared `QueryClient` across tests — `createTestWrapper()` used per test
- [ ] E2E test covers the most critical user journey for this feature
- [ ] `pnpm test:coverage` passes the 80% threshold
