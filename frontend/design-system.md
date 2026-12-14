# Design System Skill

## Purpose
This skill defines the visual language of the application — tokens, typography, color, spacing, component variants, dark mode, and responsive breakpoints. The design system exists so that every UI decision is made once and reused everywhere. Consistency is not aesthetic preference — it is a maintenance and accessibility requirement.

---

## Design System Principles

1. **Tokens over raw values** — never write `#1a1a1a`, write `text-foreground`
2. **Semantic names over visual names** — `bg-destructive` not `bg-red-500`
3. **One place to change** — updating a token updates every component that uses it
4. **System before custom** — always reach for a design token before writing a custom value
5. **Dark mode by default** — every token has a light and dark value from day one

---

## Architecture

```
Design System
  ├── src/app/globals.css        ← CSS custom properties (tokens)
  ├── tailwind.config.ts         ← maps tokens to Tailwind classes
  ├── src/lib/utils.ts           ← cn() utility
  └── src/components/
      ├── ui/                    ← shadcn primitives (never edited directly)
      └── shared/                ← composed components built on the system
```

---

## Part 1 — Tailwind Configuration & Design Tokens

Tailwind v4 uses CSS-first configuration via `@theme` blocks in `globals.css`. Every token becomes a CSS custom property AND a Tailwind utility automatically — no duplication between CSS and config.

### CSS-first configuration

Define design tokens directly in `globals.css` using `@theme`. Every token becomes
a CSS custom property AND a Tailwind utility automatically.

```css
/* globals.css */
@import "tailwindcss";

@theme {
  /* Colors — these become both CSS vars AND Tailwind classes */
  --color-brand: oklch(0.53 0.12 118.34);
  --color-brand-foreground: oklch(0.98 0 0);

  /* Typography */
  --font-sans: "Inter", ui-sans-serif, system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, monospace;

  /* Spacing */
  --spacing-sidebar: 16rem;
  --spacing-header: 3.5rem;

  /* Border radius */
  --radius-sm: 0.25rem;
  --radius-md: 0.375rem;
  --radius-lg: 0.5rem;
  --radius-xl: 0.75rem;
}

/* Semantic tokens (light mode) */
:root {
  --background: oklch(1 0 0);
  --foreground: oklch(0.09 0 0);
  --primary: var(--color-brand);
  --primary-foreground: var(--color-brand-foreground);
  /* ... rest of semantic tokens */
}

/* Dark mode */
.dark {
  --background: oklch(0.09 0 0);
  --foreground: oklch(0.98 0 0);
  /* ... */
}
```

With this approach, `tailwind.config.ts` only needs to reference your CSS file — no token duplication:

```ts
// tailwind.config.ts (minimal — tokens live in CSS)
import type { Config } from 'tailwindcss'

export default {
  content: ['./src/**/*.{ts,tsx}'],
  darkMode: ['class'],
} satisfies Config
```

Tokens defined in `@theme` are available as:
- Tailwind utilities: `bg-brand`, `text-brand-foreground`, `w-sidebar`, `h-header`
- CSS variables: `var(--color-brand)`, `var(--spacing-sidebar)`
- No duplication between CSS and config needed

---

## Part 2 — Typography System

```tsx
// Typography scale — applied via Tailwind utility classes, never custom CSS
// All sizes map to the type scale below

// Display — hero sections, landing pages
<h1 className="text-4xl font-bold tracking-tight lg:text-5xl">
  Page Title
</h1>

// Page heading — top of every page
<h1 className="text-2xl font-bold tracking-tight">
  Users
</h1>

// Section heading
<h2 className="text-xl font-semibold">
  Recent activity
</h2>

// Card / sub-section heading
<h3 className="text-base font-semibold">
  Card title
</h3>

// Body text — default
<p className="text-sm text-foreground">
  Standard body text for most content.
</p>

// Supporting / secondary text
<p className="text-sm text-muted-foreground">
  Secondary text, descriptions, metadata.
</p>

// Label — form labels, column headers
<span className="text-sm font-medium">
  Label
</span>

// Caption / metadata
<span className="text-xs text-muted-foreground">
  Timestamps, counts, helper text.
</span>

// Code
<code className="font-mono text-sm">
  const value = 42
</code>
```

### Typography component (for prose content)

```tsx
// src/components/shared/typography.tsx
import { cn } from "@/lib/utils"

type TypographyVariant =
  | "h1" | "h2" | "h3" | "h4"
  | "p" | "lead" | "large" | "small" | "muted" | "code"

const VARIANT_STYLES: Record<TypographyVariant, string> = {
  h1:    "scroll-m-20 text-4xl font-bold tracking-tight lg:text-5xl",
  h2:    "scroll-m-20 text-3xl font-semibold tracking-tight",
  h3:    "scroll-m-20 text-2xl font-semibold tracking-tight",
  h4:    "scroll-m-20 text-xl font-semibold tracking-tight",
  p:     "leading-7 [&:not(:first-child)]:mt-6",
  lead:  "text-xl text-muted-foreground",
  large: "text-lg font-semibold",
  small: "text-sm font-medium leading-none",
  muted: "text-sm text-muted-foreground",
  code:  "relative rounded bg-muted px-[0.3rem] py-[0.2rem] font-mono text-sm font-semibold",
}

const VARIANT_ELEMENT: Record<TypographyVariant, keyof JSX.IntrinsicElements> = {
  h1: "h1", h2: "h2", h3: "h3", h4: "h4",
  p: "p", lead: "p", large: "p", small: "p", muted: "p", code: "code",
}

interface TypographyProps {
  variant: TypographyVariant
  children: React.ReactNode
  className?: string
  as?: keyof JSX.IntrinsicElements
}

export function Typography({ variant, children, className, as }: TypographyProps) {
  const Tag = (as ?? VARIANT_ELEMENT[variant]) as keyof JSX.IntrinsicElements
  return (
    <Tag className={cn(VARIANT_STYLES[variant], className)}>
      {children}
    </Tag>
  )
}
```

---

## Part 3 — Colour Usage Rules

**Semantic tokens — always use these in components:**

| Token | Use for |
|-------|---------|
| `bg-background` | Page background |
| `bg-card` | Card surfaces |
| `bg-muted` | Subtle backgrounds, disabled states, code blocks |
| `bg-accent` | Hover states, selected items |
| `bg-primary` | Primary action buttons, key UI |
| `bg-secondary` | Secondary buttons, chips |
| `bg-destructive` | Delete actions, error states |
| `bg-success` | Confirmation, completed states |
| `bg-warning` | Caution, partial states |
| `bg-info` | Informational highlights |
| `text-foreground` | Primary body text |
| `text-muted-foreground` | Secondary text, placeholders, descriptions |
| `text-primary-foreground` | Text on primary background |
| `border-border` | Standard borders |
| `border-input` | Form control borders |
| `ring-ring` | Focus rings |

```tsx
// WRONG — raw colour value
<div className="bg-zinc-900 text-white">

// WRONG — raw Tailwind colour scale
<div className="bg-red-500 text-white">

// RIGHT — semantic token
<div className="bg-primary text-primary-foreground">

// WRONG — hardcoded for one mode only
<div className="bg-white text-gray-900">

// RIGHT — works in both light and dark
<div className="bg-background text-foreground">
```

### Status colour convention

```tsx
// Consistent status colours across the app
const STATUS_STYLES = {
  active:   "bg-success/10 text-success border-success/20",
  inactive: "bg-muted text-muted-foreground border-transparent",
  pending:  "bg-warning/10 text-warning border-warning/20",
  error:    "bg-destructive/10 text-destructive border-destructive/20",
  info:     "bg-info/10 text-info border-info/20",
} as const

// Usage
<Badge className={cn("border", STATUS_STYLES[user.status])}>
  {user.status}
</Badge>
```

---

## Part 4 — Spacing and Layout System

Always use the spacing scale — never arbitrary values.

```tsx
// Page layout — consistent horizontal padding
<main className="mx-auto max-w-[var(--content-max-width)] px-page-x py-page-y">
  {children}
</main>

// Section spacing
<section className="space-y-section">
  <h2>Section heading</h2>
  {/* content */}
</section>

// Card internal spacing — always consistent
<div className="rounded-lg border bg-card p-6">
  <h3 className="mb-1 font-semibold">{title}</h3>
  <p className="text-sm text-muted-foreground">{description}</p>
</div>

// Stack (vertical spacing between items)
<div className="space-y-6">   {/* large gap — between sections */}
<div className="space-y-4">   {/* medium gap — between form fields, list items */}
<div className="space-y-2">   {/* small gap — between label and input, tight items */}
<div className="space-y-1">   {/* tight gap — between heading and subheading */}

// Row (horizontal spacing)
<div className="flex items-center gap-4">  {/* between unrelated items */}
<div className="flex items-center gap-2">  {/* between related items (icon + label) */}
<div className="flex items-center gap-1">  {/* between tightly coupled items */}
```

### App shell layout tokens

```tsx
// src/components/shared/app-shell.tsx
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar — width controlled by token */}
      <aside className="w-sidebar shrink-0 border-r bg-card">
        <AppSidebar />
      </aside>

      {/* Main area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Header — height controlled by token */}
        <header className="flex h-header shrink-0 items-center border-b bg-card px-6">
          <AppHeader />
        </header>

        {/* Scrollable content */}
        <main
          className="flex-1 overflow-y-auto px-page-x py-page-y"
          id="main-content"
          tabIndex={-1}
        >
          {children}
        </main>
      </div>
    </div>
  )
}
```

---

## Part 5 — Dark Mode

### Implementation

```tsx
// src/app/layout.tsx — wrap with ThemeProvider
import { ThemeProvider } from "@/components/shared/theme-provider"

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          disableTransitionOnChange
          enableSystem
        >
          {children}
        </ThemeProvider>
      </body>
    </html>
  )
}
```

```tsx
// src/components/shared/theme-provider.tsx
"use client"

import { ThemeProvider as NextThemesProvider } from "next-themes"
import type { ThemeProviderProps } from "next-themes"

export function ThemeProvider({ children, ...props }: ThemeProviderProps) {
  return <NextThemesProvider {...props}>{children}</NextThemesProvider>
}
```

```tsx
// src/components/shared/theme-toggle.tsx
"use client"

import { Moon, Sun } from "lucide-react"
import { useTheme } from "next-themes"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export function ThemeToggle() {
  const { setTheme, theme } = useTheme()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button aria-label="Toggle theme" size="icon" variant="ghost">
          <Sun
            aria-hidden="true"
            className="h-[1.2rem] w-[1.2rem] rotate-0 scale-100 transition-all dark:-rotate-90 dark:scale-0"
          />
          <Moon
            aria-hidden="true"
            className="absolute h-[1.2rem] w-[1.2rem] rotate-90 scale-0 transition-all dark:rotate-0 dark:scale-100"
          />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => setTheme("light")}>Light</DropdownMenuItem>
        <DropdownMenuItem onClick={() => setTheme("dark")}>Dark</DropdownMenuItem>
        <DropdownMenuItem onClick={() => setTheme("system")}>System</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
```

**Dark mode rules:**
1. `suppressHydrationWarning` on `<html>` — prevents hydration mismatch from theme class
2. `disableTransitionOnChange` — prevents flash of wrong theme on load
3. Never use `media` strategy — always `class` strategy for user override support
4. Never hardcode light/dark colours — always use CSS variable tokens

---

## Part 6 — Responsive Design

### Breakpoints (Tailwind defaults — do not change)

| Prefix | Min-width | Typical use |
|--------|-----------|-------------|
| (none) | 0px | Mobile first — base styles |
| `sm:` | 640px | Large mobile / small tablet |
| `md:` | 768px | Tablet portrait |
| `lg:` | 1024px | Tablet landscape / small desktop |
| `xl:` | 1280px | Desktop |
| `2xl:` | 1536px | Large desktop |

### Mobile-first patterns

```tsx
// WRONG — desktop first, overrides for mobile
<div className="grid grid-cols-3 sm:grid-cols-1">

// RIGHT — mobile first, upgrade for wider screens
<div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">

// Responsive typography
<h1 className="text-2xl font-bold md:text-3xl lg:text-4xl">

// Responsive layout — stack on mobile, side by side on desktop
<div className="flex flex-col gap-6 lg:flex-row">
  <aside className="w-full lg:w-64 lg:shrink-0">{/* sidebar */}</aside>
  <main className="flex-1">{/* content */}</main>
</div>

// Hide/show at breakpoints
<div className="hidden md:block">Desktop only</div>
<div className="block md:hidden">Mobile only</div>

// Responsive padding
<div className="px-4 md:px-6 lg:px-8">
```

### Responsive sidebar pattern

```tsx
// Mobile: drawer. Desktop: persistent sidebar.
"use client"

import { useState } from "react"
import { Menu } from "lucide-react"
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet"

export function ResponsiveLayout({ children }: { children: React.ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Desktop sidebar */}
      <aside className="hidden w-sidebar shrink-0 border-r bg-card lg:block">
        <AppSidebar />
      </aside>

      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-header items-center border-b bg-card px-4 lg:px-6">
          {/* Mobile hamburger */}
          <Sheet open={sidebarOpen} onOpenChange={setSidebarOpen}>
            <SheetTrigger asChild>
              <Button
                aria-label="Open navigation"
                className="mr-2 lg:hidden"
                size="icon"
                variant="ghost"
              >
                <Menu aria-hidden="true" className="h-5 w-5" />
              </Button>
            </SheetTrigger>
            <SheetContent className="p-0" side="left">
              <AppSidebar onNavigate={() => setSidebarOpen(false)} />
            </SheetContent>
          </Sheet>

          <AppHeader />
        </header>

        <main className="flex-1 overflow-y-auto px-4 py-6 lg:px-page-x lg:py-page-y">
          {children}
        </main>
      </div>
    </div>
  )
}
```

---

## Part 7 — Component Variants (CVA Reference)

Standard variant patterns used across the system. All new components follow this structure.

```tsx
// Intent variants — consistent across all components that use them
const intentVariants = {
  default:     "bg-primary text-primary-foreground hover:bg-primary/90",
  secondary:   "bg-secondary text-secondary-foreground hover:bg-secondary/80",
  destructive: "bg-destructive text-destructive-foreground hover:bg-destructive/90",
  success:     "bg-success text-success-foreground hover:bg-success/90",
  warning:     "bg-warning text-warning-foreground hover:bg-warning/90",
  ghost:       "hover:bg-accent hover:text-accent-foreground",
  outline:     "border border-input bg-background hover:bg-accent hover:text-accent-foreground",
  link:        "text-primary underline-offset-4 hover:underline",
}

// Size variants — consistent across all components
const sizeVariants = {
  xs:   "h-7 px-2 text-xs",
  sm:   "h-8 px-3 text-sm",
  md:   "h-9 px-4 text-sm",
  lg:   "h-10 px-6 text-base",
  xl:   "h-12 px-8 text-base",
  icon: "h-9 w-9",
}

// Badge/chip variants
const badgeVariants = cva(
  "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors",
  {
    variants: {
      variant: {
        default:     "border-transparent bg-primary text-primary-foreground",
        secondary:   "border-transparent bg-secondary text-secondary-foreground",
        destructive: "border-transparent bg-destructive text-destructive-foreground",
        success:     "border-transparent bg-success text-success-foreground",
        warning:     "border-transparent bg-warning text-warning-foreground",
        info:        "border-transparent bg-info text-info-foreground",
        outline:     "text-foreground",
      },
    },
    defaultVariants: { variant: "default" },
  },
)
```

---

## Part 8 — Icon System

```tsx
// Always use lucide-react — it is tree-shakeable and matches the design system
import { Plus, Trash2, Pencil, Search, ChevronDown } from "lucide-react"

// Icon sizes — match to context
<Plus className="h-3 w-3" />   {/* 12px — badge, chip, tight spaces */}
<Plus className="h-4 w-4" />   {/* 16px — inline with text, buttons */}
<Plus className="h-5 w-5" />   {/* 20px — standalone icons, nav items */}
<Plus className="h-6 w-6" />   {/* 24px — headers, featured actions */}
<Plus className="h-8 w-8" />   {/* 32px — empty state icons */}
<Plus className="h-10 w-10" /> {/* 40px — large empty state, hero */}
<Plus className="h-12 w-12" /> {/* 48px — illustration-scale icons */}

// All icons that are purely decorative must have aria-hidden="true"
<Trash2 aria-hidden="true" className="h-4 w-4" />

// Stroke width — do not change from the lucide default (1.5)
// Changing strokeWidth on individual icons breaks visual consistency

// Icon with label — right way to pair
<span className="flex items-center gap-2">
  <Users aria-hidden="true" className="h-4 w-4 text-muted-foreground" />
  <span>Team members</span>
</span>
```

---

## Part 9 — Animation and Transitions

```tsx
// Duration tokens — use these durations, not arbitrary values
// Instant:    0ms   — no animation (reduced motion)
// Fast:       150ms — micro-interactions (hover, focus)
// Normal:     200ms — component enter/exit (dropdown, tooltip)
// Slow:       300ms — panel slides, modal enter
// Deliberate: 500ms — page-level transitions (use rarely)

// Tailwind transition utilities
className="transition-colors duration-150"      // colour changes on hover
className="transition-opacity duration-150"     // fade in/out
className="transition-transform duration-200"   // scale, translate
className="transition-all duration-200"         // multiple properties (use sparingly)

// Easing
className="ease-out"    // elements entering (decelerate into position)
className="ease-in"     // elements leaving (accelerate out)
className="ease-in-out" // bidirectional (pulsing, loaders)

// Pre-built animations from Tailwind config
className="animate-fade-in"
className="animate-zoom-in"
className="animate-slide-in-bottom"
className="animate-spin"
className="animate-pulse"
className="animate-bounce"

// Always gate non-essential animations
<div className={cn(
  "transition-transform duration-200",
  "motion-safe:hover:scale-105",   // only animates if no motion preference
)}>
```

---

## Part 10 — shadcn/ui Customisation

### Customise component styles

shadcn components are copied into `src/components/ui/` — they can be edited directly.

```tsx
// src/components/ui/button.tsx — edit the variants to match your brand
const buttonVariants = cva(
  // Edit base classes — but keep focus-visible and disabled styles
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:     "bg-primary text-primary-foreground shadow hover:bg-primary/90",
        destructive: "bg-destructive text-destructive-foreground shadow-sm hover:bg-destructive/90",
        outline:     "border border-input bg-background shadow-sm hover:bg-accent hover:text-accent-foreground",
        secondary:   "bg-secondary text-secondary-foreground shadow-sm hover:bg-secondary/80",
        ghost:       "hover:bg-accent hover:text-accent-foreground",
        link:        "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "h-9 px-4 py-2",
        sm:      "h-8 rounded-md px-3 text-xs",
        lg:      "h-10 rounded-md px-8",
        icon:    "h-9 w-9",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
)
```

### Add a new component from shadcn

```bash
# Always install via CLI — never copy-paste manually
pnpm dlx shadcn@latest add <component-name>

# Examples:
pnpm dlx shadcn@latest add calendar
pnpm dlx shadcn@latest add data-table
pnpm dlx shadcn@latest add chart
```

**Rule:** Never edit files in `src/components/ui/` to add business logic. Wrap them in `src/components/shared/` instead.

---

## Part 11 — Design System Consistency Rules

```tsx
// 1. Borders — always use border-border, never border-gray-200
<div className="border border-border" />

// 2. Dividers — always use Separator from shadcn
import { Separator } from "@/components/ui/separator"
<Separator className="my-4" />

// 3. Focus rings — always ring-ring, ring-offset-background
<input className="focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background" />

// 4. Disabled states — always opacity-50 + pointer-events-none, not custom colours
<button className="disabled:pointer-events-none disabled:opacity-50" />

// 5. Truncation — always with title for accessibility
<span className="max-w-[200px] truncate" title={fullText}>
  {fullText}
</span>

// 6. Empty states — always center-aligned, with icon + heading + description
<div className="flex flex-col items-center justify-center gap-3 py-16 text-center">
  <Icon className="h-10 w-10 text-muted-foreground" />
  <h3 className="font-semibold">No items yet</h3>
  <p className="text-sm text-muted-foreground">Create your first item to get started.</p>
  <Button size="sm">Create item</Button>
</div>

// 7. Loading skeletons — match the shape of real content
<div className="space-y-3">
  <Skeleton className="h-5 w-48" />           {/* matches heading */}
  <Skeleton className="h-4 w-full" />          {/* matches body line */}
  <Skeleton className="h-4 w-3/4" />          {/* shorter last line */}
</div>

// 8. Card layout — always rounded-lg border bg-card shadow-sm
<div className="rounded-lg border bg-card p-6 shadow-sm">
```

---

## Anti-Patterns

### Never use raw hex or RGB values
```tsx
// WRONG
<div style={{ color: "#6b7280" }} />
<div className="text-[#6b7280]" />

// RIGHT
<div className="text-muted-foreground" />
```

### Never mix spacing systems
```tsx
// WRONG — mixing Tailwind scale with arbitrary values
<div className="mt-5 mb-[18px] px-[13px]">

// RIGHT — stay on the scale
<div className="mt-5 mb-4 px-3">
```

### Never override tokens with inline styles for theming
```tsx
// WRONG — breaks dark mode
<div style={{ background: "white", color: "black" }}>

// RIGHT — use tokens that adapt to the current theme
<div className="bg-background text-foreground">
```

### Never add new raw Tailwind colours without adding them as tokens
```tsx
// WRONG — bypasses the token system, breaks dark mode
<div className="bg-zinc-800 text-zinc-100">

// RIGHT — add to @theme in globals.css, then use the token
// In globals.css @theme block: --color-brand: oklch(0.53 0.12 118.34);
// Tailwind v4 auto-generates: bg-brand, text-brand, border-brand, etc.
<div className="bg-brand text-brand-foreground">
```

### Never hardcode layout dimensions
```tsx
// WRONG — if the sidebar width changes, every hardcoded value must update
<main className="ml-64">

// RIGHT — use the token
<main className="ml-sidebar">
```

---

## Design System Checklist

Before marking any UI work complete:

**Tokens:**
- [ ] No raw hex, RGB, or Tailwind colour scale values in component files
- [ ] All colours use semantic tokens (`bg-primary`, `text-muted-foreground`, etc.)
- [ ] No hardcoded dimensions — layout sizes use token-based spacing classes

**Typography:**
- [ ] One `<h1>` per page, heading levels never skipped
- [ ] Body text uses `text-sm` by default, `text-base` only for prose
- [ ] Secondary text uses `text-muted-foreground`, not raw grey values

**Spacing:**
- [ ] Internal card padding always `p-6` (or `p-4` for compact variants)
- [ ] Form field gaps always `space-y-4`
- [ ] Section gaps always `space-y-6` or `space-y-section`

**Dark mode:**
- [ ] Every component tested in dark mode — no hardcoded light-only colours
- [ ] `suppressHydrationWarning` on `<html>`
- [ ] ThemeProvider wraps root layout with `attribute="class"`

**Responsive:**
- [ ] Mobile-first classes — base styles for mobile, `md:`/`lg:` for wider
- [ ] No content overflows on 375px viewport (iPhone SE)
- [ ] Sidebar hidden on mobile, accessible via Sheet drawer

**Icons:**
- [ ] All icons from `lucide-react` — no other icon libraries
- [ ] Decorative icons have `aria-hidden="true"`
- [ ] Icon sizes match context from the size reference

**Animation:**
- [ ] All transitions use token durations (150ms, 200ms, 300ms)
- [ ] Non-essential animations use `motion-safe:` prefix
- [ ] No animations on interactive state changes that would impair reading
