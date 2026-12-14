# Accessibility Skill

## Purpose
This skill defines how every UI in this application is built to be accessible. The standard is WCAG 2.2 AA — not aspirational, not optional. Every component, every interaction, every piece of dynamic content must meet it. Accessibility is not a feature added at the end — it is a constraint applied from the first line of markup.

---

## The Accessibility Stack

| Tool | Role |
|------|------|
| **Semantic HTML** | First and strongest accessibility layer — no ARIA needed when HTML is correct |
| **Radix UI / shadcn** | Headless primitives with built-in ARIA — use these before writing custom widgets |
| **axe-core / @axe-core/react** | Automated detection of ~40% of WCAG violations in development |
| **eslint-plugin-jsx-a11y** | Lint-time accessibility errors |
| **Playwright** | Keyboard navigation tests in CI |

---

## The Accessibility Decision Tree

Before writing any interactive component:

```
1. Does a native HTML element do this?
   YES → use the native element. Never replace button with div.
   NO  → continue

2. Does Radix UI / shadcn have this component?
   YES → use it. ARIA is already correct.
   NO  → continue

3. Build custom component with full ARIA pattern:
   - correct role
   - correct aria-* attributes
   - keyboard interactions per the ARIA Authoring Practices Guide
   - focus management
```

---

## Part 1 — Semantic HTML (The Foundation)

Semantic HTML gives browsers and screen readers structural meaning for free, with no ARIA required.

```tsx
// WRONG — div soup
<div onClick={handleSubmit}>Submit</div>
<div className="heading">Page Title</div>
<div className="nav">
  <div onClick={() => navigate("/home")}>Home</div>
</div>

// RIGHT — semantic HTML
<button type="submit" onClick={handleSubmit}>Submit</button>
<h1>Page Title</h1>
<nav aria-label="Main navigation">
  <a href="/home">Home</a>
</nav>
```

### Heading hierarchy

One `<h1>` per page. Never skip heading levels. The outline must make sense read in order.

```tsx
// WRONG — skips h2, uses headings for visual size
<h1>Dashboard</h1>
<h4>Recent Activity</h4>  {/* visual style, skipped h2/h3 */}

// RIGHT — logical hierarchy
<h1>Dashboard</h1>
  <h2>Overview</h2>
    <h3>Revenue</h3>
    <h3>Users</h3>
  <h2>Recent Activity</h2>
```

### Landmark regions

Every page must have these landmarks so screen reader users can jump between sections:

```tsx
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      {/* Skip link — first focusable element, allows keyboard users to skip nav */}
      <a
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-background focus:p-3 focus:text-sm focus:font-medium focus:ring-2 focus:ring-ring"
        href="#main-content"
      >
        Skip to main content
      </a>

      <header role="banner">
        <nav aria-label="Main navigation">
          {/* primary navigation */}
        </nav>
      </header>

      <main id="main-content" tabIndex={-1}>  {/* tabIndex={-1} so href="#main-content" can focus it */}
        {children}
      </main>

      <footer role="contentinfo">
        {/* footer content */}
      </footer>
    </>
  )
}
```

---

## Part 2 — ARIA: When to Use, When Not to Use

**Rule:** No ARIA is better than bad ARIA. Use ARIA only when semantic HTML is not enough.

### ARIA rules of thumb

```
1. Never use a role that a native element already provides.
   <button> not <div role="button">

2. All interactive ARIA roles must be operable by keyboard.
   role="button" → Enter and Space must trigger it
   role="link"   → Enter must trigger it

3. All interactive ARIA roles must have an accessible name.
   Either visible text, aria-label, or aria-labelledby.

4. aria-hidden="true" removes the element from the accessibility tree entirely.
   Use for decorative icons, not for hiding things temporarily.

5. Don't use aria-required when HTML required already works.
   Don't use aria-disabled when HTML disabled already works.
```

### Naming interactive elements

Every interactive element needs an accessible name. In order of preference:

```tsx
// 1. Visible text — best, no extra attributes needed
<button>Save changes</button>

// 2. aria-labelledby — references visible text elsewhere
<div aria-labelledby="dialog-title" role="dialog">
  <h2 id="dialog-title">Confirm deletion</h2>
</div>

// 3. aria-label — for icon-only buttons with no visible text
<button aria-label="Close dialog">
  <X aria-hidden="true" className="h-4 w-4" />
</button>

// 4. aria-describedby — supplementary description (not the name)
<input
  aria-describedby="email-hint"
  id="email"
  type="email"
/>
<p id="email-hint">We will never share your email.</p>
```

---

## Part 3 — Keyboard Navigation

Every interactive element must be reachable and operable by keyboard alone.

### Focus styles

Never remove focus outlines. Replace with a visible custom style.

```css
/* globals.css */
/* Remove browser default, replace with our own */
*:focus {
  outline: none;
}

*:focus-visible {
  outline: 2px solid hsl(var(--ring));
  outline-offset: 2px;
  border-radius: var(--radius);
}
```

```tsx
// In Tailwind — always include focus-visible styles on interactive elements
<button className="rounded-md px-4 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2">
  Click me
</button>
```

### Keyboard event patterns

```tsx
// Standard keyboard interactions per element type
function InteractiveCard({ onSelect, onDelete }: Props) {
  return (
    <div
      aria-selected={isSelected}
      role="option"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault()  // prevent page scroll on Space
          onSelect()
        }
        if (e.key === "Delete" || e.key === "Backspace") {
          onDelete()
        }
      }}
    >
      {/* content */}
    </div>
  )
}

// Arrow key navigation for lists/grids
function MenuList({ items }: { items: MenuItem[] }) {
  const [focusedIndex, setFocusedIndex] = useState(0)
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([])

  function handleKeyDown(e: React.KeyboardEvent, index: number) {
    if (e.key === "ArrowDown") {
      e.preventDefault()
      const next = (index + 1) % items.length
      setFocusedIndex(next)
      itemRefs.current[next]?.focus()
    }
    if (e.key === "ArrowUp") {
      e.preventDefault()
      const prev = (index - 1 + items.length) % items.length
      setFocusedIndex(prev)
      itemRefs.current[prev]?.focus()
    }
    if (e.key === "Home") {
      e.preventDefault()
      setFocusedIndex(0)
      itemRefs.current[0]?.focus()
    }
    if (e.key === "End") {
      e.preventDefault()
      const last = items.length - 1
      setFocusedIndex(last)
      itemRefs.current[last]?.focus()
    }
  }

  return (
    <ul role="listbox">
      {items.map((item, index) => (
        <li key={item.id}>
          <button
            ref={(el) => { itemRefs.current[index] = el }}
            aria-selected={index === focusedIndex}
            role="option"
            tabIndex={index === focusedIndex ? 0 : -1}  // roving tabindex
            onKeyDown={(e) => handleKeyDown(e, index)}
          >
            {item.label}
          </button>
        </li>
      ))}
    </ul>
  )
}
```

### Tab order

```tsx
// tabIndex values:
// -1 = not in tab order, but programmatically focusable
// 0  = in natural tab order (position in DOM)
// >0 = NEVER use — breaks natural tab order for all users

// WRONG — positive tabIndex breaks tab flow
<button tabIndex={2}>Submit</button>

// RIGHT — rely on DOM order for tab sequence
// Rearrange DOM if tab order is wrong, never use positive tabIndex
```

---

## Part 4 — Focus Management

When UI changes state (modal opens, route changes, error appears), focus must move to the right place.

### Modal / Dialog focus

```tsx
// src/components/shared/accessible-dialog.tsx
"use client"

import { useEffect, useRef } from "react"
import { createPortal } from "react-dom"

interface DialogProps {
  isOpen: boolean
  onClose: () => void
  title: string
  children: React.ReactNode
}

export function AccessibleDialog({ isOpen, onClose, title, children }: DialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (isOpen) {
      // Remember what had focus before the dialog opened
      triggerRef.current = document.activeElement as HTMLElement

      // Move focus into the dialog
      const firstFocusable = dialogRef.current?.querySelector<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
      )
      firstFocusable?.focus()
    } else {
      // Return focus to the trigger when dialog closes
      triggerRef.current?.focus()
    }
  }, [isOpen])

  // Trap focus within the dialog
  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Escape") {
      onClose()
      return
    }

    if (e.key !== "Tab") return

    const focusable = dialogRef.current?.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    )
    if (!focusable?.length) return

    const first = focusable[0]!
    const last = focusable[focusable.length - 1]!

    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  if (!isOpen) return null

  return createPortal(
    <>
      {/* Backdrop */}
      <div
        aria-hidden="true"
        className="fixed inset-0 z-40 bg-black/50"
        onClick={onClose}
      />
      {/* Dialog */}
      <div
        ref={dialogRef}
        aria-labelledby="dialog-title"
        aria-modal="true"
        className="fixed left-1/2 top-1/2 z-50 -translate-x-1/2 -translate-y-1/2 rounded-lg bg-background p-6 shadow-lg"
        role="dialog"
        onKeyDown={handleKeyDown}
      >
        <h2 className="text-lg font-semibold" id="dialog-title">{title}</h2>
        {children}
      </div>
    </>,
    document.body,
  )
}
```

**Rule:** Always use shadcn Dialog (which uses Radix Dialog) — it handles all of this. Write custom focus management only when no primitive exists.

### Route change focus

```tsx
// src/components/shared/route-focus-manager.tsx
"use client"

import { usePathname } from "next/navigation"
import { useEffect, useRef } from "react"

export function RouteFocusManager() {
  const pathname = usePathname()
  const isFirstRender = useRef(true)
  const announcerRef = useRef<HTMLParagraphElement>(null)

  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false
      return
    }

    // On route change: focus the main heading or main content
    const heading = document.querySelector<HTMLElement>("h1")
    if (heading) {
      heading.tabIndex = -1
      heading.focus()
    } else {
      document.querySelector<HTMLElement>("#main-content")?.focus()
    }

    // Announce the page title to screen readers
    if (announcerRef.current) {
      announcerRef.current.textContent = ""
      setTimeout(() => {
        if (announcerRef.current) {
          announcerRef.current.textContent = document.title
        }
      }, 100)
    }
  }, [pathname])

  return (
    <p
      ref={announcerRef}
      aria-live="polite"
      aria-atomic="true"
      className="sr-only"
    />
  )
}
```

---

## Part 5 — Live Regions (Dynamic Content)

When content changes without a page load, screen readers must be told.

```tsx
// Status messages — polite (waits for user to finish current action)
<div aria-atomic="true" aria-live="polite" className="sr-only" role="status">
  {statusMessage}
</div>

// Error alerts — assertive (interrupts immediately)
<div aria-atomic="true" aria-live="assertive" role="alert">
  {errorMessage}
</div>

// Practical pattern — a toast announcer
// src/components/shared/toast-announcer.tsx
"use client"

import { useEffect, useRef, useState } from "react"

export function ToastAnnouncer({ message }: { message: string | null }) {
  const [announced, setAnnounced] = useState("")

  useEffect(() => {
    if (message) {
      setAnnounced("")  // reset first so the same message re-announces
      const id = setTimeout(() => setAnnounced(message), 50)
      return () => clearTimeout(id)
    }
  }, [message])

  return (
    <div
      aria-atomic="true"
      aria-live="polite"
      aria-relevant="additions text"
      className="sr-only"
    >
      {announced}
    </div>
  )
}

// Loading state announcement
<div aria-live="polite" className="sr-only">
  {isLoading ? "Loading users, please wait." : "Users loaded."}
</div>
```

### aria-live values

| Value | Behaviour | Use for |
|-------|-----------|---------|
| `polite` | Announces when user is idle | Status updates, success messages, non-critical changes |
| `assertive` | Announces immediately, interrupts | Errors, urgent alerts |
| `off` | Never announces | (default — invisible updates) |

---

## Part 6 — Images and Media

```tsx
// Informative image — describes what it shows
<Image alt="Bar chart showing revenue growth of 42% from Q1 to Q2 2024" src={chartImage} />

// Decorative image — contributes no information
<Image alt="" aria-hidden="true" src={decorativeBg} />

// Icon with adjacent text — hide the icon
<span>
  <Star aria-hidden="true" className="h-4 w-4" />
  Featured
</span>

// Icon-only button — label the button, not the icon
<button aria-label="Remove item from cart">
  <Trash aria-hidden="true" className="h-4 w-4" />
</button>

// SVG inline — either title or aria-hidden
// Informative SVG
<svg aria-label="Warning" role="img">
  <title>Warning</title>
  {/* paths */}
</svg>

// Decorative SVG
<svg aria-hidden="true" focusable="false">
  {/* paths */}
</svg>

// Video — captions required, no autoplay with sound
<video controls>
  <source src="demo.mp4" type="video/mp4" />
  <track
    default
    kind="captions"
    label="English captions"
    src="captions-en.vtt"
    srcLang="en"
  />
  Your browser does not support video.
</video>
```

---

## Part 7 — Colour and Contrast

Minimum contrast ratios (WCAG 2.2 AA):
- **Normal text** (< 18pt): 4.5:1
- **Large text** (≥ 18pt bold or ≥ 24pt): 3:1
- **UI components** (borders, icons): 3:1
- **Disabled elements**: exempt

```tsx
// Never convey information through colour alone
// Always pair colour with another indicator

// WRONG — colour only
<span className="text-green-500">Active</span>
<span className="text-red-500">Inactive</span>

// RIGHT — colour + text label + icon
<span className="flex items-center gap-1 text-green-600">
  <CheckCircle aria-hidden="true" className="h-4 w-4" />
  Active
</span>
<span className="flex items-center gap-1 text-destructive">
  <XCircle aria-hidden="true" className="h-4 w-4" />
  Inactive
</span>

// Form error — colour + icon + text
<p className="flex items-center gap-1 text-sm text-destructive" role="alert">
  <AlertCircle aria-hidden="true" className="h-4 w-4" />
  {error.message}
</p>

// Badge variants — always include visible label
<Badge className="bg-green-100 text-green-800">Active</Badge>
<Badge className="bg-red-100 text-red-800">Inactive</Badge>
<Badge className="bg-yellow-100 text-yellow-800">Pending</Badge>
```

### Contrast checking in Tailwind

```ts
// Design token colours defined in globals.css @theme block must meet 4.5:1 on their background
// Check any custom colour at https://webaim.org/resources/contrastchecker/

// Utility to check in tests (install: pnpm add -D color-contrast-checker)
import ColorContrastChecker from "color-contrast-checker"

const checker = new ColorContrastChecker()
// WCAG AA normal text
expect(checker.isLevelAA("#1a1a1a", "#ffffff", 16)).toBe(true)
```

---

## Part 8 — Motion and Animation

Respect the user's motion preference. Excessive animation causes nausea for users with vestibular disorders.

```css
/* globals.css */
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

```tsx
// In React — read the preference and apply conditionally
function useReducedMotion(): boolean {
  const [reducedMotion, setReducedMotion] = useState(false)

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)")
    setReducedMotion(mq.matches)
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches)
    mq.addEventListener("change", handler)
    return () => mq.removeEventListener("change", handler)
  }, [])

  return reducedMotion
}

// Use in animated components
function AnimatedCard({ children }: { children: React.ReactNode }) {
  const reducedMotion = useReducedMotion()

  return (
    <motion.div
      animate={{ opacity: 1, y: 0 }}
      initial={{ opacity: 0, y: reducedMotion ? 0 : 20 }}  // skip translate if reduced
      transition={{ duration: reducedMotion ? 0 : 0.3 }}
    >
      {children}
    </motion.div>
  )
}
```

---

## Part 9 — Common ARIA Patterns

### Disclosure (show/hide)

```tsx
function Disclosure({ title, children }: { title: string; children: React.ReactNode }) {
  const [isOpen, setIsOpen] = useState(false)
  const contentId = useId()

  return (
    <div>
      <button
        aria-controls={contentId}
        aria-expanded={isOpen}
        className="flex w-full items-center justify-between"
        type="button"
        onClick={() => setIsOpen((o) => !o)}
      >
        {title}
        <ChevronDown
          aria-hidden="true"
          className={cn("h-4 w-4 transition-transform", isOpen && "rotate-180")}
        />
      </button>
      <div hidden={!isOpen} id={contentId}>
        {children}
      </div>
    </div>
  )
}
```

### Tabs

```tsx
function Tabs({ tabs }: { tabs: { id: string; label: string; content: React.ReactNode }[] }) {
  const [activeTab, setActiveTab] = useState(tabs[0]!.id)

  function handleKeyDown(e: React.KeyboardEvent, index: number) {
    if (e.key === "ArrowRight") {
      const next = tabs[(index + 1) % tabs.length]!
      setActiveTab(next.id)
    }
    if (e.key === "ArrowLeft") {
      const prev = tabs[(index - 1 + tabs.length) % tabs.length]!
      setActiveTab(prev.id)
    }
    if (e.key === "Home") setActiveTab(tabs[0]!.id)
    if (e.key === "End") setActiveTab(tabs[tabs.length - 1]!.id)
  }

  return (
    <div>
      <div aria-label="Content sections" role="tablist">
        {tabs.map((tab, index) => (
          <button
            key={tab.id}
            aria-controls={`panel-${tab.id}`}
            aria-selected={activeTab === tab.id}
            id={`tab-${tab.id}`}
            role="tab"
            tabIndex={activeTab === tab.id ? 0 : -1}
            onClick={() => setActiveTab(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, index)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {tabs.map((tab) => (
        <div
          key={tab.id}
          aria-labelledby={`tab-${tab.id}`}
          hidden={activeTab !== tab.id}
          id={`panel-${tab.id}`}
          role="tabpanel"
          tabIndex={0}
        >
          {tab.content}
        </div>
      ))}
    </div>
  )
}
```

**Rule:** Use Radix UI Tabs instead of this custom pattern — this exists only to show the ARIA model.

### Status / Progress indicators

```tsx
// Spinner with accessible label
<div aria-label="Loading users" aria-live="polite" role="status">
  <Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" />
  <span className="sr-only">Loading users, please wait.</span>
</div>

// Progress bar
<div aria-label="Upload progress" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
  <div className="h-2 rounded-full bg-primary" style={{ width: `${progress}%` }} />
  <span className="sr-only">{progress}% uploaded</span>
</div>

// Indeterminate progress (unknown duration)
<div aria-label="Processing" aria-valuetext="In progress" role="progressbar">
  <div className="h-2 animate-pulse rounded-full bg-primary" />
  <span className="sr-only">Processing, please wait.</span>
</div>
```

### Notification / Toast

```tsx
// src/components/shared/notification.tsx
interface NotificationProps {
  message: string
  type: "success" | "error" | "warning" | "info"
  onDismiss: () => void
}

const TYPE_CONFIG = {
  success: { icon: CheckCircle, label: "Success", className: "bg-green-50 text-green-800" },
  error: { icon: XCircle, label: "Error", className: "bg-red-50 text-red-800" },
  warning: { icon: AlertTriangle, label: "Warning", className: "bg-yellow-50 text-yellow-800" },
  info: { icon: Info, label: "Info", className: "bg-blue-50 text-blue-800" },
}

export function Notification({ message, type, onDismiss }: NotificationProps) {
  const { icon: Icon, label, className } = TYPE_CONFIG[type]

  return (
    <div
      aria-atomic="true"
      aria-live={type === "error" ? "assertive" : "polite"}
      className={cn("flex items-start gap-3 rounded-lg p-4", className)}
      role={type === "error" ? "alert" : "status"}
    >
      <Icon aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
      <div className="flex-1">
        <p className="sr-only">{label}:</p>
        <p className="text-sm">{message}</p>
      </div>
      <button
        aria-label="Dismiss notification"
        className="shrink-0 opacity-70 hover:opacity-100"
        type="button"
        onClick={onDismiss}
      >
        <X aria-hidden="true" className="h-4 w-4" />
      </button>
    </div>
  )
}
```

---

## Part 10 — Screen Reader Utilities

```tsx
// sr-only — visually hidden but accessible to screen readers
// Built into Tailwind: className="sr-only"

// Equivalent CSS:
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border-width: 0;
}

// Use cases:
// 1. Additional context for icon-only buttons
<button onClick={deleteItem}>
  <Trash aria-hidden="true" className="h-4 w-4" />
  <span className="sr-only">Delete {item.name}</span>
</button>

// 2. Supplementary information for tables
<table>
  <caption className="sr-only">Monthly revenue report for 2024</caption>
  <thead>...</thead>
</table>

// 3. Count for grouped items
<button aria-label="Cart">
  <ShoppingCart aria-hidden="true" />
  <span aria-label={`${count} items`} className="rounded-full bg-primary px-1.5 text-xs text-primary-foreground">
    {count}
  </span>
</button>

// 4. Distinguish duplicate link text
{articles.map((article) => (
  <article key={article.id}>
    <h2>{article.title}</h2>
    <a href={article.url}>
      Read more
      <span className="sr-only"> about {article.title}</span>
    </a>
  </article>
))}
```

---

## Part 11 — Tables

```tsx
<table>
  <caption className="sr-only">User accounts — {users.length} results</caption>
  <thead>
    <tr>
      <th scope="col">Name</th>
      <th scope="col">Email</th>
      <th scope="col">Role</th>
      <th scope="col">
        <span className="sr-only">Actions</span>  {/* no visible heading for action column */}
      </th>
    </tr>
  </thead>
  <tbody>
    {users.map((user) => (
      <tr key={user.id}>
        <td>{user.name}</td>
        <td>{user.email}</td>
        <td>
          <Badge>{user.role}</Badge>
        </td>
        <td>
          <button aria-label={`Edit ${user.name}`}>
            <Pencil aria-hidden="true" />
          </button>
          <button aria-label={`Delete ${user.name}`}>
            <Trash aria-hidden="true" />
          </button>
        </td>
      </tr>
    ))}
  </tbody>
</table>
```

**Table rules:**
1. Always use `<th scope="col">` for column headers
2. Always include a `<caption>` — use `sr-only` if design doesn't want visible caption
3. Action buttons in tables must have unique `aria-label` including the row item name

---

## Part 12 — Testing Accessibility

### Automated testing with axe

```bash
pnpm add -D @axe-core/react
```

```tsx
// src/test/setup.ts — add axe to test setup
import { configureAxe, toHaveNoViolations } from "jest-axe"

expect.extend(toHaveNoViolations)
```

```tsx
// In component tests
import { axe } from "jest-axe"
import { render } from "@testing-library/react"

it("has no accessibility violations", async () => {
  const { container } = render(<UserCard user={mockUser} />)
  const results = await axe(container)
  expect(results).toHaveNoViolations()
})

// For forms
it("form has no accessibility violations", async () => {
  const { container } = render(<CreateUserForm />)
  const results = await axe(container)
  expect(results).toHaveNoViolations()
})
```

### Keyboard navigation tests (Playwright)

```ts
// e2e/accessibility.spec.ts
import { test, expect } from "@playwright/test"

test("can navigate the entire page by keyboard", async ({ page }) => {
  await page.goto("/dashboard")

  // Skip link appears on first Tab
  await page.keyboard.press("Tab")
  await expect(page.getByText("Skip to main content")).toBeFocused()

  // Skip link works
  await page.keyboard.press("Enter")
  await expect(page.locator("#main-content")).toBeFocused()
})

test("dialog traps focus correctly", async ({ page }) => {
  await page.goto("/users")
  await page.getByRole("button", { name: /new user/i }).click()

  // Dialog opens — focus is inside
  const dialog = page.getByRole("dialog")
  await expect(dialog).toBeVisible()

  // Tab through all focusable elements in the dialog
  const focusableCount = await dialog.locator(
    'button, input, select, textarea, [tabindex="0"]',
  ).count()

  for (let i = 0; i < focusableCount; i++) {
    await page.keyboard.press("Tab")
  }

  // After cycling through all — focus wraps back inside dialog, not to page
  const focused = page.locator(":focus")
  await expect(dialog.locator(":focus")).toBeTruthy()

  // Escape closes dialog
  await page.keyboard.press("Escape")
  await expect(dialog).not.toBeVisible()
})

test("form validation errors are announced", async ({ page }) => {
  await page.goto("/users/new")

  // Submit empty form
  await page.getByRole("button", { name: /create/i }).click()

  // Error message is in the DOM with correct role
  const errorMessage = page.getByRole("alert").first()
  await expect(errorMessage).toBeVisible()
})
```

---

## Anti-Patterns

### Never use div or span for interactive elements
```tsx
// WRONG — no keyboard access, no role, no ARIA
<div onClick={handleClick} className="cursor-pointer">
  Click me
</div>

// RIGHT — native element with correct semantics
<button type="button" onClick={handleClick}>
  Click me
</button>
```

### Never hide content with visibility: hidden or display: none for screen readers only
```tsx
// WRONG — hides from everyone including screen readers
<span style={{ display: "none" }}>Additional context</span>

// RIGHT — visually hidden but accessible
<span className="sr-only">Additional context</span>
```

### Never use placeholder as a label
```tsx
// WRONG — placeholder disappears when typing, fails contrast
<input placeholder="Email address" type="email" />

// RIGHT — visible label, placeholder as hint
<label htmlFor="email">Email address</label>
<input id="email" placeholder="jane@example.com" type="email" />
```

### Never auto-play media with sound
```tsx
// WRONG — disorienting, violates WCAG 1.4.2
<video autoPlay src="intro.mp4" />

// RIGHT — user controls playback
<video controls src="intro.mp4">
  <track default kind="captions" label="English" src="captions.vtt" srcLang="en" />
</video>
```

### Never open links in a new tab without warning
```tsx
// WRONG — unexpected context switch
<a href="https://docs.example.com" target="_blank">Documentation</a>

// RIGHT — warn the user
<a href="https://docs.example.com" rel="noopener noreferrer" target="_blank">
  Documentation
  <ExternalLink aria-hidden="true" className="ml-1 inline h-3 w-3" />
  <span className="sr-only">(opens in new tab)</span>
</a>
```

### Never remove focus indicator
```tsx
// WRONG — invisible focus
<button className="focus:outline-none">Click</button>

// RIGHT — custom visible focus style
<button className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
  Click
</button>
```

---

## Accessibility Checklist

Before marking any component or feature complete:

**Structure:**
- [ ] One `<h1>` per page, heading levels never skipped
- [ ] Landmark regions present: `<header>`, `<main id="main-content">`, `<nav>`, `<footer>`
- [ ] Skip link is first focusable element, links to `#main-content`
- [ ] Route changes focus to `<h1>` and announce page title

**Keyboard:**
- [ ] Every interactive element reachable by Tab key
- [ ] No positive `tabIndex` values anywhere
- [ ] Focus indicator visible on all interactive elements (`focus-visible:ring-2`)
- [ ] Escape closes all modals, popovers, and drawers
- [ ] Arrow keys navigate within composite widgets (tabs, listbox, menu)
- [ ] Focus returns to trigger when modal/dialog closes

**Naming:**
- [ ] Every interactive element has an accessible name
- [ ] Icon-only buttons have `aria-label`
- [ ] Icons inside buttons/links have `aria-hidden="true"`
- [ ] Duplicate link text disambiguated with `sr-only` context

**Forms:**
- [ ] Every input has an associated `<label>` (not placeholder)
- [ ] Error messages linked via `aria-describedby` or `role="alert"`
- [ ] Required fields marked visually and in schema
- [ ] `autoComplete` on all standard fields

**Images:**
- [ ] Informative images have descriptive `alt` text
- [ ] Decorative images have `alt=""`  with `aria-hidden="true"`
- [ ] SVG icons have `aria-hidden="true"` and `focusable="false"`

**Dynamic content:**
- [ ] Loading states announced via `role="status"` and `aria-live="polite"`
- [ ] Error alerts use `role="alert"` and `aria-live="assertive"`
- [ ] Success messages announced via `aria-live="polite"`

**Colour and motion:**
- [ ] No information conveyed by colour alone
- [ ] Text contrast ≥ 4.5:1, UI components ≥ 3:1
- [ ] Animations respect `prefers-reduced-motion`
- [ ] No auto-playing audio or video

**Testing:**
- [ ] `axe` test on every component in test suite — zero violations
- [ ] Manual keyboard navigation test on every new interaction
- [ ] E2E keyboard test for critical flows

## WCAG 2.2 additions — mandatory for the recommended AA baseline

- Focused controls must not be entirely obscured by sticky headers, dialogs or banners (2.4.11).
- Provide single-pointer alternatives to drag gestures unless essential (2.5.7).
- Meet 24 × 24 CSS pixel minimum target-size or a documented exception (2.5.8).
- Keep help mechanisms in consistent order (3.2.6); avoid redundant entry in the same process (3.3.7).
- Support password managers and paste; do not require cognitive tests without an allowed alternative (3.3.8).
- Verify at zoom, with keyboard only, and with representative screen readers. Automated axe results alone do not prove conformance.

Reference: [WCAG 2.2](https://www.w3.org/TR/WCAG22/).
