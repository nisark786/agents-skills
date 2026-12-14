# Frontend React Project Setup Skill

## Purpose
This skill sets up a production-grade React frontend project from zero to fully configured. Follow every step in order. Do not skip steps. Each step has a verification checkpoint — confirm it passes before moving to the next.

## Stack defaults — verify project requirements
- **Framework**: Next.js 16 (App Router)
- **Language**: TypeScript (strict mode)
- **Styling**: Tailwind CSS v4
- **Components**: shadcn/ui
- **State (client)**: Zustand
- **State (server/async)**: TanStack Query v5
- **Forms**: React Hook Form + Zod
- **Testing**: Vitest + React Testing Library + Playwright
- **Linting**: ESLint + Prettier + Husky + lint-staged
- **Package manager**: pnpm for new projects unless existing tooling dictates otherwise

---

## Pre-Setup Checklist

Inspect existing project requirements first; ask only unresolved consequential questions:

1. **Project name** — kebab-case (e.g. `my-app`)
2. **Deployment target** — Vercel / Docker / static CDN?
3. **Auth required?** — yes → select one identity authority; no → skip
4. **API type** — REST, GraphQL, or tRPC?
5. **Is this a monorepo?** — yes → use Turborepo; no → proceed below

**Environment requirement:** select a maintained Node LTS compatible with the complete locked dependency matrix; verify with `node -v` and package engines/peer dependencies.

If any answer is unknown, use these defaults:
- Deployment: Vercel
- Auth: no
- API: REST
- Monorepo: no

---

## Step 1 — Scaffold the Project

```bash
pnpm create next-app@latest <project-name> \
  --typescript \
  --tailwind \
  --eslint \
  --app \
  --src-dir \
  --import-alias "@/*"
```

**After running:**
```bash
cd <project-name>
```

> **Turbopack is the default bundler in Next.js 16.** `next dev` starts with Turbopack automatically. Use `next dev --webpack` only if a dependency is incompatible with Turbopack.

**Checkpoint:** `ls src/` must show `app/` folder. `cat tsconfig.json` must show `"strict": true`.

---

## Step 2 — Upgrade TypeScript Config to Maximum Strictness

Open `tsconfig.json` and replace the `compilerOptions` with:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "esnext"],
    "allowJs": false,
    "skipLibCheck": true,
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noImplicitReturns": true,
    "noFallthroughCasesInSwitch": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "exactOptionalPropertyTypes": true,
    "forceConsistentCasingInFileNames": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "preserve",
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": {
      "@/*": ["./src/*"],
      "@/components/*": ["./src/components/*"],
      "@/features/*": ["./src/features/*"],
      "@/lib/*": ["./src/lib/*"],
      "@/hooks/*": ["./src/hooks/*"],
      "@/store/*": ["./src/store/*"],
      "@/types/*": ["./src/types/*"],
      "@/config/*": ["./src/config/*"]
    }
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"],
  "exclude": ["node_modules"]
}
```

**Checkpoint:** `pnpm tsc --noEmit` must pass with zero errors.

---

## Step 3 — Set Up ESLint

Install additional plugins:

```bash
pnpm add -D \
  @typescript-eslint/eslint-plugin \
  @typescript-eslint/parser \
  eslint-plugin-import \
  eslint-plugin-jsx-a11y \
  eslint-plugin-react \
  eslint-plugin-react-hooks \
  eslint-config-prettier
```

Replace `eslint.config.mjs` with:

```js
import { dirname } from "path"
import { fileURLToPath } from "url"
import { FlatCompat } from "@eslint/eslintrc"

const __filename = fileURLToPath(import.meta.url)
const __dirname = dirname(__filename)

const compat = new FlatCompat({ baseDirectory: __dirname })

const eslintConfig = [
  ...compat.extends(
    "next/core-web-vitals",
    "next/typescript",
    "plugin:jsx-a11y/recommended",
    "prettier"
  ),
  {
    rules: {
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
      "@typescript-eslint/consistent-type-imports": ["error", { prefer: "type-imports" }],
      "@typescript-eslint/no-explicit-any": "error",
      "import/order": [
        "error",
        {
          groups: ["builtin", "external", "internal", "parent", "sibling", "index"],
          "newlines-between": "always",
          alphabetize: { order: "asc" }
        }
      ],
      "no-console": ["warn", { allow: ["warn", "error"] }],
      "react/self-closing-comp": "error",
      "react/jsx-sort-props": ["warn", { callbacksLast: true, shorthandFirst: true }]
    }
  }
]

export default eslintConfig
```

**Checkpoint:** `pnpm eslint src/` must pass with zero errors.

---

## Step 4 — Set Up Prettier

Create `.prettierrc`:

```json
{
  "semi": false,
  "singleQuote": false,
  "trailingComma": "all",
  "printWidth": 100,
  "tabWidth": 2,
  "useTabs": false,
  "bracketSpacing": true,
  "bracketSameLine": false,
  "arrowParens": "always",
  "endOfLine": "lf",
  "plugins": ["prettier-plugin-tailwindcss"]
}
```

Create `.prettierignore`:

```
.next/
node_modules/
pnpm-lock.yaml
*.generated.ts
```

Install Prettier and Tailwind plugin:

```bash
pnpm add -D prettier prettier-plugin-tailwindcss
```

**Checkpoint:** `pnpm prettier --check src/` must pass or report only fixable whitespace.

---

## Step 5 — Set Up Husky + lint-staged + Commitlint

```bash
pnpm add -D husky lint-staged @commitlint/cli @commitlint/config-conventional
pnpm exec husky init
```

Replace `.husky/pre-commit` with:

```bash
#!/usr/bin/env sh
pnpm exec lint-staged
```

Create `.husky/commit-msg`:

```bash
#!/usr/bin/env sh
pnpm exec commitlint --edit $1
```

Add to `package.json`:

```json
{
  "lint-staged": {
    "*.{ts,tsx}": [
      "eslint --fix",
      "prettier --write"
    ],
    "*.{json,md,css}": [
      "prettier --write"
    ]
  }
}
```

Create `commitlint.config.ts`:

```ts
export default {
  extends: ["@commitlint/config-conventional"],
  rules: {
    "type-enum": [
      2,
      "always",
      ["feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert"]
    ],
    "subject-case": [2, "always", "lower-case"],
    "header-max-length": [2, "always", 100]
  }
}
```

**Checkpoint:** Make a test commit — it must run lint-staged and pass. A commit message like `bad commit` must be rejected; `feat: add setup` must pass.

---

## Step 6 — Install Core Dependencies

```bash
pnpm add \
  zustand \
  @tanstack/react-query \
  @tanstack/react-query-devtools \
  react-hook-form \
  @hookform/resolvers \
  zod \
  axios \
  clsx \
  tailwind-merge \
  class-variance-authority \
  lucide-react \
  next-themes
```

Key version requirements (Dec 2026):
- `zustand` → v5 (`import { create } from 'zustand'` — named export, no default)
- `zod` → v4 (error messages use `{ error: "..." }` not `{ message: "..." }`)
- TypeScript: use the supported compiler selected by the project lockfile and framework peer range. Do not force a major upgrade. For a new scaffold inspect `pnpm view typescript version` and framework support before pinning.

**Checkpoint:** `pnpm tsc --noEmit` still passes.

---

## Step 7 — Install and Configure shadcn/ui

```bash
pnpm dlx shadcn@latest init
```

When prompted:
- Style: **New York**
- Base color: **Zinc**
- CSS variables: **yes**

Add the most-used base components:

```bash
pnpm dlx shadcn@latest add button input label form card dialog sheet toast badge skeleton avatar dropdown-menu separator
```

**Checkpoint:** `src/components/ui/` must contain the added component files.

---

## Step 8 — Create the Folder Structure

Run these commands to create the full folder scaffold:

```bash
mkdir -p src/features/.keep
mkdir -p src/hooks
mkdir -p src/lib
mkdir -p src/store
mkdir -p src/types
mkdir -p src/config
mkdir -p src/components/shared
```

Create `src/lib/utils.ts` (replaces the one shadcn created if present):

```ts
import { type ClassValue, clsx } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDate(date: Date | string, locale = "en-US"): string {
  return new Intl.DateTimeFormat(locale, {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date(date))
}

export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}
```

Create `src/config/env.ts` for validated environment variables:

```ts
import { z } from "zod"

const envSchema = z.object({
  NEXT_PUBLIC_API_URL: z.string().url(),
  NODE_ENV: z.enum(["development", "production", "test"]).default("development"),
})

const parsed = envSchema.safeParse(process.env)

if (!parsed.success) {
  console.error("Invalid environment variables:", parsed.error.flatten().fieldErrors)
  throw new Error("Invalid environment variables — check .env.local")
}

export const env = parsed.data
```

Create `.env.local`:

```
NEXT_PUBLIC_API_URL=http://localhost:3001/api
```

Create `.env.example` (commit this, not `.env.local`):

```
NEXT_PUBLIC_API_URL=https://your-api.com/api
```

**Checkpoint:** `src/` tree must match the structure defined in the Architecture section below.

---

## Step 9 — Create the API Client Layer

Create `src/lib/api-client.ts`:

```ts
import axios, { type AxiosError, type AxiosResponse } from "axios"

import { env } from "@/config/env"

export const apiClient = axios.create({
  baseURL: env.NEXT_PUBLIC_API_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 10_000,
  withCredentials: true, // Better Auth uses HttpOnly cookies — sent automatically
})

apiClient.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      if (typeof window !== "undefined") {
        window.location.href = "/login"
      }
    }
    return Promise.reject(error)
  },
)
```

---

## Step 10 — Set Up TanStack Query Provider

Create `src/components/shared/query-provider.tsx`:

```tsx
"use client"

import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { ReactQueryDevtools } from "@tanstack/react-query-devtools"
import { useState, type ReactNode } from "react"

interface QueryProviderProps {
  children: ReactNode
}

export function QueryProvider({ children }: QueryProviderProps) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000,
            retry: (failureCount, error) => {
              if ((error as { status?: number }).status === 404) return false
              return failureCount < 2
            },
          },
        },
      }),
  )

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <ReactQueryDevtools initialIsOpen={false} />
    </QueryClientProvider>
  )
}
```

Update `src/app/layout.tsx` to wrap with the provider:

```tsx
import type { Metadata } from "next"
import { Geist, Geist_Mono } from "next/font/google"

import { QueryProvider } from "@/components/shared/query-provider"

import "./globals.css"

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] })
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] })

export const metadata: Metadata = {
  title: "App",
  description: "App description",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${geistSans.variable} ${geistMono.variable} antialiased`}>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  )
}
```

**Checkpoint:** `pnpm dev` must start without errors. Browser must show the default Next.js page.

---

## Step 11 — Set Up Vitest

```bash
pnpm add -D vitest@^5.0.0 @vitest/coverage-v8@^5.0.0 @vitejs/plugin-react jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event msw@^3.0.0
```

> **MSW v3 requires Node.js 22+.** If your environment runs Node 20, pin `msw@^2.0.0` instead.

Create `vitest.config.ts` (Vitest v5 format):

```ts
import react from "@vitejs/plugin-react"
import { resolve } from "path"
import { defineConfig } from "vitest/config"

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    coverage: {
      provider: "v8",
      reporter: ["text", "lcov"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: [
        "src/components/ui/**",
        "src/test/**",
        "**/*.d.ts",
        "**/*.config.*",
        "**/*.stories.{ts,tsx}",
      ],
      thresholds: {
        lines: 80,
        functions: 80,
        branches: 80,
        statements: 80,
      },
    },
  },
  resolve: {
    alias: { "@": resolve(__dirname, "./src") },
  },
})
```

Create `src/test/setup.ts`:

```ts
import "@testing-library/jest-dom"
```

Add to `package.json` scripts:

```json
{
  "scripts": {
    "test": "vitest",
    "test:ui": "vitest --ui",
    "test:coverage": "vitest run --coverage"
  }
}
```

**Checkpoint:** `pnpm test` must launch Vitest in watch mode without errors.

---

## Step 12 — Update package.json Scripts

Update `next.config.ts` only with supported, measured compiler options:

```ts
import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  reactCompiler: true,       // stable in Next.js 16 — automatic memoization
  // Enable optional TypeScript CLI integration only if supported by this installed Next.js version.
  images: {
    remotePatterns: [],      // use remotePatterns — images.domains is deprecated
  },
}

export default nextConfig
```

Ensure `package.json` has all these scripts:

```json
{
  "scripts": {
    "dev": "next dev",
    "build": "next build",
    "start": "next start",
    "lint": "eslint src/",
    "lint:fix": "eslint src/ --fix",
    "format": "prettier --write src/",
    "format:check": "prettier --check src/",
    "type-check": "tsc --noEmit",
    "test": "vitest",
    "test:ui": "vitest --ui",
    "test:coverage": "vitest run --coverage",
    "validate": "pnpm type-check && pnpm lint && pnpm format:check && pnpm test run"
  }
}
```

**Final Checkpoint:** Run `pnpm validate` — all four checks must pass.

---

## Final Architecture

After completing all steps, `src/` must look like this:

```
src/
├── app/
│   ├── layout.tsx
│   ├── page.tsx
│   └── globals.css
├── components/
│   ├── ui/              ← shadcn primitives (never edit directly)
│   └── shared/          ← composed components used across features
│       └── query-provider.tsx
├── features/            ← one folder per product feature (add as needed)
├── hooks/               ← global reusable hooks
├── lib/
│   ├── utils.ts
│   └── api-client.ts
├── store/               ← Zustand stores (add as needed)
├── types/               ← global TypeScript types
├── config/
│   └── env.ts
└── test/
    └── setup.ts
```

---

## Feature Scaffold (use this every time you add a feature)

When adding a new feature (e.g., `auth`, `dashboard`, `products`), always create this structure:

```
src/features/<feature-name>/
├── components/      ← UI components specific to this feature
├── hooks/           ← hooks specific to this feature (e.g., useAuth)
├── api/             ← API call functions for this feature
├── store/           ← Zustand slice for this feature (if needed)
├── types.ts         ← TypeScript types for this feature
└── index.ts         ← public exports only — never import internals from outside
```

Rule: **other features and pages import only from `index.ts`** — never from internal paths.

---

## Common Mistakes to Avoid

1. **Never import from `src/components/ui/` in feature files** — always compose through `src/components/shared/` or the feature's own `components/`
2. **Never put business logic in page files** — pages orchestrate, features contain logic
3. **Never use `any`** — use `unknown` and narrow the type
4. **Never commit `.env.local`** — only `.env.example`
5. **Never skip the `index.ts` barrel** in a feature — it enforces the public API boundary
6. **Never mix Tailwind classes with inline styles** — pick one
7. **Never import a feature from another feature** — shared logic goes to `src/lib/` or `src/hooks/`


## Version compatibility gate

Use a maintained Node LTS that satisfies every selected dependency's engines field; align local, CI and image runtime versions. Verify Next.js, React, TypeScript, MSW and test-runner peer dependencies before upgrading. A versioned lockfile and successful typecheck/build/test matrix are required; optional compiler flags and canary features must not be assumed stable.
