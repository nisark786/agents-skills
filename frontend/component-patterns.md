# Component Patterns Skill

## Purpose
This skill defines how every React component in this codebase is written, structured, and composed. These are not suggestions — they are the rules every agent and developer follows. Consistent patterns eliminate decision fatigue, prevent bugs, and make components predictable to read, test, and extend.

---

## The Four Component Tiers

Every component belongs to exactly one tier. Never mix responsibilities across tiers.

| Tier | Location | Responsibility | Imports from |
|------|----------|----------------|--------------|
| **Primitive** | `src/components/ui/` | Single-purpose, unstyled or base-styled (shadcn) | Nothing internal |
| **Shared** | `src/components/shared/` | Composed from primitives, used in 2+ features | `ui/` only |
| **Feature** | `src/features/<name>/components/` | Feature-specific UI with business context | `ui/`, `shared/`, own feature |
| **Page** | `src/app/**/page.tsx` | Orchestrates layout and feature components | Features via `index.ts` |

**Rule:** imports only flow downward through the tiers. A primitive never imports a shared component. A shared component never imports a feature component. A page never reaches into a feature's internals.

---

## Component File Structure

Every component follows this exact structure — no exceptions:

```tsx
// 1. External imports (sorted by eslint-plugin-import)
import { useState } from "react"

import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"
import type { SomeType } from "@/types/some-type"

// 2. Variants (CVA) — only if the component has visual variants
const cardVariants = cva("...", {
  variants: { ... },
  defaultVariants: { ... },
})

// 3. Props interface — always explicit, never inline
interface CardProps extends VariantProps<typeof cardVariants> {
  title: string
  description?: string
  className?: string
  children?: React.ReactNode
  onAction?: () => void
}

// 4. Component — named function, never arrow function at top level
export function Card({ title, description, className, children, onAction, variant }: CardProps) {
  // 5. Hooks first (in order: state, refs, context, derived, effects)
  const [isExpanded, setIsExpanded] = useState(false)

  // 6. Derived values / handlers
  const handleToggle = () => setIsExpanded((prev) => !prev)

  // 7. Early returns (guards)
  if (!title) return null

  // 8. Render
  return (
    <div className={cn(cardVariants({ variant }), className)}>
      ...
    </div>
  )
}

// 9. Display name — required for all components
Card.displayName = "Card"
```

---

## Naming Rules

| Thing | Convention | Example |
|-------|-----------|---------|
| Component file | PascalCase | `UserCard.tsx` |
| Component function | PascalCase | `function UserCard()` |
| Props interface | `ComponentNameProps` | `UserCardProps` |
| Hook file | camelCase with `use` prefix | `useUserCard.ts` |
| Utility/helper | camelCase | `formatUserName.ts` |
| Constants | SCREAMING_SNAKE | `MAX_RETRY_COUNT` |
| Event handlers | `handle` + event name | `handleSubmit`, `handleClick` |
| Boolean props | `is` / `has` / `can` prefix | `isLoading`, `hasError`, `canEdit` |

---

## Pattern 1 — Component Variants with CVA

Use CVA for any component that has more than one visual state. Never use ternaries in `className` for multi-variant components.

```tsx
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"

const buttonVariants = cva(
  // Base classes — always applied
  "inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/90",
        destructive: "bg-destructive text-destructive-foreground hover:bg-destructive/90",
        outline: "border border-input bg-background hover:bg-accent hover:text-accent-foreground",
        ghost: "hover:bg-accent hover:text-accent-foreground",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        sm: "h-8 px-3 text-xs",
        md: "h-9 px-4",
        lg: "h-10 px-6",
        icon: "h-9 w-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "md",
    },
  },
)

interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  isLoading?: boolean
}

export function Button({ className, variant, size, isLoading, children, disabled, ...props }: ButtonProps) {
  return (
    <button
      className={cn(buttonVariants({ variant, size }), className)}
      disabled={disabled || isLoading}
      {...props}
    >
      {isLoading ? <Spinner className="h-4 w-4" /> : children}
    </button>
  )
}

Button.displayName = "Button"

export { buttonVariants }
```

**Rule:** Always export both the component AND the variants function. This lets other components compose variant styles.

---

## Pattern 2 — Compound Components

Use when a component has multiple related sub-parts that share implicit state. This is the right pattern for Cards, Dialogs, Tabs, Menus, and Accordions.

```tsx
import { createContext, useContext, useState, type ReactNode } from "react"

import { cn } from "@/lib/utils"

// 1. Context — typed, throws if used outside provider
interface AccordionContextValue {
  openItem: string | null
  setOpenItem: (id: string | null) => void
}

const AccordionContext = createContext<AccordionContextValue | null>(null)

function useAccordion() {
  const context = useContext(AccordionContext)
  if (!context) throw new Error("useAccordion must be used within <Accordion>")
  return context
}

// 2. Root — owns the state
interface AccordionProps {
  children: ReactNode
  className?: string
  defaultOpen?: string
}

function AccordionRoot({ children, className, defaultOpen = null }: AccordionProps) {
  const [openItem, setOpenItem] = useState<string | null>(defaultOpen)

  return (
    <AccordionContext value={{ openItem, setOpenItem }}>
      <div className={cn("divide-y divide-border", className)}>{children}</div>
    </AccordionContext>
  )
}

// 3. Sub-components — each reads from context
interface AccordionItemProps {
  id: string
  title: string
  children: ReactNode
  className?: string
}

function AccordionItem({ id, title, children, className }: AccordionItemProps) {
  const { openItem, setOpenItem } = useAccordion()
  const isOpen = openItem === id

  return (
    <div className={cn("py-4", className)}>
      <button
        aria-expanded={isOpen}
        className="flex w-full items-center justify-between text-left font-medium"
        onClick={() => setOpenItem(isOpen ? null : id)}
      >
        {title}
        <ChevronDown className={cn("h-4 w-4 transition-transform", isOpen && "rotate-180")} />
      </button>
      {isOpen && <div className="mt-3 text-sm text-muted-foreground">{children}</div>}
    </div>
  )
}

// 4. Attach sub-components to root using namespace pattern
export const Accordion = Object.assign(AccordionRoot, {
  Item: AccordionItem,
})
```

**Usage:**
```tsx
<Accordion defaultOpen="item-1">
  <Accordion.Item id="item-1" title="What is this?">
    Answer goes here.
  </Accordion.Item>
  <Accordion.Item id="item-2" title="How does it work?">
    More details here.
  </Accordion.Item>
</Accordion>
```

**When to use:** 2+ related sub-parts that share state or context. Do NOT use for simple components — it adds complexity.

---

## Pattern 3 — Controlled vs Uncontrolled

Always support both modes for form-adjacent components. Use the `value` + `defaultValue` + `onChange` convention.

```tsx
interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
  // If value is provided → controlled. If defaultValue → uncontrolled.
}

export function Input({ label, error, className, id, ...props }: InputProps) {
  const inputId = id ?? label?.toLowerCase().replace(/\s+/g, "-")

  return (
    <div className="flex flex-col gap-1.5">
      {label && (
        <label className="text-sm font-medium leading-none" htmlFor={inputId}>
          {label}
        </label>
      )}
      <input
        aria-describedby={error ? `${inputId}-error` : undefined}
        aria-invalid={!!error}
        className={cn(
          "flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm transition-colors",
          "placeholder:text-muted-foreground",
          "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
          "disabled:cursor-not-allowed disabled:opacity-50",
          error && "border-destructive focus-visible:ring-destructive",
          className,
        )}
        id={inputId}
        {...props}
      />
      {error && (
        <p className="text-xs text-destructive" id={`${inputId}-error`}>
          {error}
        </p>
      )}
    </div>
  )
}
```

---

## Pattern 4 — Render Props / Slot Pattern

Use when a component needs to render user-provided UI in a specific slot without knowing what that UI is. Prefer this over `renderSomething` prop names.

```tsx
interface PageHeaderProps {
  title: string
  description?: string
  action?: React.ReactNode   // ← slot, not a callback
  breadcrumb?: React.ReactNode
}

export function PageHeader({ title, description, action, breadcrumb }: PageHeaderProps) {
  return (
    <div className="flex items-start justify-between pb-6">
      <div className="space-y-1">
        {breadcrumb}
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {description && <p className="text-muted-foreground">{description}</p>}
      </div>
      {action && <div className="ml-4 shrink-0">{action}</div>}
    </div>
  )
}
```

**Usage:**
```tsx
<PageHeader
  action={<Button onClick={handleCreate}>New Item</Button>}
  description="Manage your team members"
  title="Team"
/>
```

---

## Pattern 5 — Loading, Error, and Empty States

Every data-fetching component must handle all four states: loading, error, empty, and data. Never show nothing.

```tsx
interface UserListProps {
  users: User[]
  isLoading: boolean
  error: Error | null
  onRetry?: () => void
}

export function UserList({ users, isLoading, error }: UserListProps) {
  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton className="h-16 w-full rounded-lg" key={i} />
        ))}
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center gap-3 py-12 text-center">
        <AlertCircle className="h-10 w-10 text-destructive" />
        <p className="text-sm text-muted-foreground">Failed to load users. {error.message}</p>
        <Button size="sm" variant="outline" onClick={onRetry}>
          Try again
        </Button>
      </div>
    )
  }

  if (users.length === 0) {
    return (
      <div className="flex flex-col items-center gap-3 py-12 text-center">
        <Users className="h-10 w-10 text-muted-foreground" />
        <p className="text-sm text-muted-foreground">No users yet.</p>
      </div>
    )
  }

  return (
    <ul className="space-y-3">
      {users.map((user) => (
        <UserCard key={user.id} user={user} />
      ))}
    </ul>
  )
}
```

**Rule:** skeleton count must match approximate real data count. Never use a spinner where a skeleton fits.

---

## Pattern 6 — Error Boundary

Every feature-level route must be wrapped in an error boundary. Create one per feature, not one global one.

```tsx
"use client"

import { Component, type ErrorInfo, type ReactNode } from "react"

import { Button } from "@/components/ui/button"

interface ErrorBoundaryProps {
  children: ReactNode
  fallback?: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
  error: Error | null
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Replace with your error tracking service (e.g., Sentry)
    console.error("ErrorBoundary caught:", error, info.componentStack)
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null })
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback

      return (
        <div className="flex flex-col items-center gap-4 py-16 text-center">
          <p className="font-medium">Something went wrong.</p>
          <p className="text-sm text-muted-foreground">{this.state.error?.message}</p>
          <Button variant="outline" onClick={this.handleReset}>
            Try again
          </Button>
        </div>
      )
    }

    return this.props.children
  }
}
```

**Usage in feature routes:**
```tsx
// src/app/dashboard/page.tsx
export default function DashboardPage() {
  return (
    <ErrorBoundary>
      <Suspense fallback={<DashboardSkeleton />}>
        <Dashboard />
      </Suspense>
    </ErrorBoundary>
  )
}
```

---

## Pattern 7 — Performance: When to Memoize

### React Compiler (Next.js 16+)

React Compiler is stable in Next.js 16 (`reactCompiler: true` in `next.config.ts`). When enabled, the compiler automatically applies memoization — you do NOT need `React.memo`, `useMemo`, or `useCallback` for performance. Only add manual memoization for correctness (referential identity required by a third-party lib) or when the compiler cannot infer the boundary.

```ts
// next.config.ts
const nextConfig: NextConfig = {
  reactCompiler: true,
}
```

If React Compiler is not enabled in your project, follow the manual memoization rules below.

---

**Default: do not memoize.** Premature memoization adds complexity without benefit. Apply only when these exact conditions are met:

| Tool | When to use | When NOT to use |
|------|-------------|-----------------|
| `React.memo` | Component re-renders with same props AND render is measurably expensive | Most components — React is fast |
| `useMemo` | Expensive calculation (sort/filter of 1000+ items) that runs on every render | Simple derived values (`fullName = first + last`) |
| `useCallback` | Callback passed to a memoized child component | Callbacks used only within the same component |

```tsx
// WRONG — useMemo on a trivial operation
const fullName = useMemo(() => `${first} ${last}`, [first, last])

// RIGHT — plain derivation
const fullName = `${first} ${last}`

// WRONG — useCallback without a memoized child
const handleClick = useCallback(() => setCount(c => c + 1), [])

// RIGHT — useCallback only when passed to React.memo child
const MemoizedChild = React.memo(function Child({ onClick }: { onClick: () => void }) {
  return <button onClick={onClick}>Click</button>
})

function Parent() {
  const handleClick = useCallback(() => setCount((c) => c + 1), [])
  return <MemoizedChild onClick={handleClick} />
}
```

---

## Pattern 8 — Accessible Components

Every interactive component must meet these requirements. No exceptions.

```tsx
// Every button must have accessible text
<button aria-label="Close dialog">
  <X className="h-4 w-4" />
</button>

// Every form field must have a label
<label htmlFor="email">Email</label>
<input id="email" type="email" />

// Every image must have alt text
<img alt="User avatar for John" src={user.avatar} />

// Dynamic content changes must announce themselves
<div aria-live="polite" aria-atomic="true">
  {statusMessage}
</div>

// Focus management after modal open
useEffect(() => {
  if (isOpen) {
    firstFocusableRef.current?.focus()
  }
}, [isOpen])

// Keyboard navigation for custom interactive elements
<div
  aria-expanded={isOpen}
  aria-haspopup="listbox"
  role="combobox"
  tabIndex={0}
  onKeyDown={(e) => {
    if (e.key === "Enter" || e.key === " ") setIsOpen(true)
    if (e.key === "Escape") setIsOpen(false)
  }}
/>
```

**Checklist for every interactive component:**
- [ ] Has accessible label (visible or `aria-label`)
- [ ] Focus is visible (never `outline: none` without custom `:focus-visible`)
- [ ] Keyboard-operable (Enter/Space activates, Escape closes)
- [ ] Screen reader role is correct (`role="dialog"`, `role="listbox"`, etc.)
- [ ] Error states announced with `aria-live` or `aria-describedby`

---

## Pattern 9 — Component Testing

Every component in `src/components/shared/` and `src/features/*/components/` must have a test file at `ComponentName.test.tsx` in the same folder.

```tsx
// UserCard.test.tsx
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { UserCard } from "./UserCard"
import { mockUser } from "@/test/fixtures/user"

describe("UserCard", () => {
  it("renders user name and email", () => {
    render(<UserCard user={mockUser} />)

    expect(screen.getByText(mockUser.name)).toBeInTheDocument()
    expect(screen.getByText(mockUser.email)).toBeInTheDocument()
  })

  it("calls onEdit when edit button clicked", async () => {
    const onEdit = vi.fn()
    const user = userEvent.setup()

    render(<UserCard onEdit={onEdit} user={mockUser} />)
    await user.click(screen.getByRole("button", { name: /edit/i }))

    expect(onEdit).toHaveBeenCalledWith(mockUser.id)
    expect(onEdit).toHaveBeenCalledTimes(1)
  })

  it("shows loading skeleton when isLoading is true", () => {
    render(<UserCard isLoading user={mockUser} />)

    expect(screen.queryByText(mockUser.name)).not.toBeInTheDocument()
    expect(screen.getByTestId("user-card-skeleton")).toBeInTheDocument()
  })
})
```

**Testing rules:**
1. Query by role first (`getByRole`), then label, then text — never by class or test id unless no semantic alternative exists
2. Use `userEvent` not `fireEvent` — it simulates real user interaction
3. Test behavior, not implementation — never test `useState` values directly
4. One `describe` per component, one `it` per distinct behavior
5. Mock at the module boundary, not inside the component

---

## Pattern 10 — forwardRef Components

Any component that wraps a native HTML element that callers might need to ref must use `forwardRef`.

```tsx
import { forwardRef } from "react"

import { cn } from "@/lib/utils"

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  error?: string
}

const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ label, error, className, id, ...props }, ref) => {
    const textareaId = id ?? label?.toLowerCase().replace(/\s+/g, "-")

    return (
      <div className="flex flex-col gap-1.5">
        {label && (
          <label className="text-sm font-medium" htmlFor={textareaId}>
            {label}
          </label>
        )}
        <textarea
          ref={ref}
          aria-invalid={!!error}
          className={cn(
            "flex min-h-20 w-full rounded-md border border-input bg-background px-3 py-2 text-sm",
            "placeholder:text-muted-foreground",
            "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
            "disabled:cursor-not-allowed disabled:opacity-50",
            error && "border-destructive",
            className,
          )}
          id={textareaId}
          {...props}
        />
        {error && <p className="text-xs text-destructive">{error}</p>}
      </div>
    )
  },
)

Textarea.displayName = "Textarea"

export { Textarea }
```

**Rule:** Always set `displayName` on `forwardRef` components — React DevTools and error messages depend on it.

---

## React 19 Patterns

### useEffectEvent()

Stable in React 19.3. Extracts non-reactive logic from effects — the event handler always sees the latest values without being a dependency.

```ts
import { useEffectEvent } from 'react'

function useAnalytics(url: string) {
  const logVisit = useEffectEvent((currentUser: User) => {
    analytics.log({ url, user: currentUser.id }) // url is reactive, currentUser is not
  })

  useEffect(() => {
    logVisit(getCurrentUser())
  }, [url]) // only re-runs when url changes — not on every user change
}
```

Use `useEffectEvent` to separate reactive triggers (things the effect watches) from non-reactive reads (things the event just needs at call time). Do NOT use as a general `useCallback` replacement — only use inside effects.

---

### `<Activity>` Component

Stable in React 19.3. Keeps hidden content mounted with `display: none` while preserving state. Better than conditional rendering for tab-like UIs where you need to maintain scroll position, form state, or avoid remounting expensive trees.

```tsx
import { Activity } from 'react'

function TabPanel({ activeTab }: { activeTab: string }) {
  return (
    <>
      <Activity mode={activeTab === 'profile' ? 'visible' : 'hidden'}>
        <ProfileTab />
      </Activity>
      <Activity mode={activeTab === 'settings' ? 'visible' : 'hidden'}>
        <SettingsTab />
      </Activity>
    </>
  )
}
```

Use `<Activity mode="hidden">` instead of `{condition && <Component />}` when you need to preserve the component's state across tab switches.

---

### `<ViewTransition>` Component

Stable in React 19.3. Wraps content that should animate during React state transitions. Pairs with Next.js 16 Instant Navigations for page transition animations.

```tsx
import { ViewTransition } from 'react'

function AnimatedList({ items }: { items: Item[] }) {
  return (
    <ViewTransition>
      <ul>
        {items.map(item => (
          <li key={item.id}>{item.name}</li>
        ))}
      </ul>
    </ViewTransition>
  )
}
```

```css
::view-transition-old(root) { animation: fade-out 150ms ease; }
::view-transition-new(root) { animation: fade-in 150ms ease; }
@media (prefers-reduced-motion: reduce) {
  ::view-transition-old(root),
  ::view-transition-new(root) { animation: none; }
}
```

Always add `prefers-reduced-motion` guard in CSS when using View Transitions.

---

### Fragment Refs

Stable in React 19.3. Refs can now attach to fragments — useful for measuring groups of elements.

```tsx
import { useRef } from 'react'

function MeasuredGroup() {
  const ref = useRef<Element[]>(null)
  return (
    <div ref={ref}>
      <>
        <span>First</span>
        <span>Second</span>
      </>
    </div>
  )
}
```

---

## Anti-Patterns — Never Do These

### Never use index as key
```tsx
// WRONG
{items.map((item, i) => <Card key={i} item={item} />)}

// RIGHT
{items.map((item) => <Card key={item.id} item={item} />)}
```

### Never put logic in JSX
```tsx
// WRONG
<div>
  {users.filter(u => u.active).sort((a, b) => a.name.localeCompare(b.name)).map(u => <User key={u.id} user={u} />)}
</div>

// RIGHT
const activeUsers = users.filter((u) => u.active).sort((a, b) => a.name.localeCompare(b.name))
return (
  <div>
    {activeUsers.map((u) => <User key={u.id} user={u} />)}
  </div>
)
```

### Never default export components
```tsx
// WRONG — hard to refactor, breaks fast-refresh in some cases
export default function UserCard() {}

// RIGHT — named export always
export function UserCard() {}
```

### Never use `React.FC` or `React.FunctionComponent`
```tsx
// WRONG — FC implicitly adds children prop, hides return type flexibility
const Card: React.FC<CardProps> = ({ title }) => {}

// RIGHT — plain function with explicit props
function Card({ title }: CardProps) {}
```

### Never spread unknown props onto DOM elements without filtering
```tsx
// WRONG — passes isLoading to <div>, triggers DOM warning
function Card({ isLoading, ...props }: CardProps) {
  return <div {...props} />
}

// RIGHT — only spread HTML-safe props
function Card({ isLoading, onAction, className, children, ...htmlProps }: CardProps) {
  return <div className={className} {...htmlProps}>{children}</div>
}
```

### Never put side effects in render
```tsx
// WRONG
function Component() {
  localStorage.setItem("visited", "true") // runs every render
  return <div />
}

// RIGHT
function Component() {
  useEffect(() => {
    localStorage.setItem("visited", "true")
  }, [])
  return <div />
}
```

---

## Component Creation Checklist

Before marking a component complete, verify every item:

- [ ] File named PascalCase, component is a named function (not arrow, not default export)
- [ ] Props interface named `ComponentNameProps`, all types explicit (no `any`)
- [ ] `className` prop accepted and merged with `cn()`
- [ ] `displayName` set
- [ ] All four states handled: loading, error, empty, data
- [ ] All interactive elements are keyboard-accessible
- [ ] All images have `alt` text
- [ ] All form fields have associated `label`
- [ ] Test file exists with at minimum: renders correctly, handles primary interaction, handles error state
- [ ] No index used as `key`
- [ ] No logic in JSX (extracted to variable above return)
- [ ] `forwardRef` used if wrapping a native element
