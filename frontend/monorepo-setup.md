# Monorepo Setup

pnpm + Turborepo monorepo for Next.js 16 projects.

## When to use a monorepo

Use when: 2+ apps share UI components, config, or types. Single-app projects stay as single repos.

---

## Part 1 — Repository structure

```
my-monorepo/
├── apps/
│   ├── web/          # Main Next.js app
│   └── docs/         # Optional docs site
├── packages/
│   ├── ui/           # Shared component library (@repo/ui)
│   ├── config/       # Shared configs (@repo/config)
│   └── types/        # Shared TypeScript types (@repo/types)
├── pnpm-workspace.yaml
├── turbo.json
├── package.json      # Root — devDeps only, no code
└── tsconfig.json     # Root base tsconfig
```

---

## Part 2 — pnpm workspace setup

```yaml
# pnpm-workspace.yaml
packages:
  - 'apps/*'
  - 'packages/*'
```

```json
// package.json (root)
{
  "name": "my-monorepo",
  "private": true,
  "scripts": {
    "build": "turbo build",
    "dev": "turbo dev",
    "lint": "turbo lint",
    "typecheck": "turbo typecheck",
    "test": "turbo test",
    "clean": "turbo clean && rm -rf node_modules"
  },
  "devDependencies": {
    "turbo": "^2.0.0",
    "typescript": "^7.0.0"
  },
  "engines": {
    "node": ">=20.9.0",
    "pnpm": ">=9.0.0"
  }
}
```

---

## Part 3 — Turborepo config

```json
// turbo.json
{
  "$schema": "https://turbo.build/schema.json",
  "ui": "tui",
  "tasks": {
    "build": {
      "dependsOn": ["^build"],
      "inputs": ["$TURBO_DEFAULT$", ".env*"],
      "outputs": [".next/**", "!.next/cache/**", "dist/**"]
    },
    "dev": {
      "cache": false,
      "persistent": true
    },
    "lint": {
      "dependsOn": ["^lint"]
    },
    "typecheck": {
      "dependsOn": ["^typecheck"]
    },
    "test": {
      "dependsOn": ["^build"],
      "outputs": ["coverage/**"]
    },
    "clean": {
      "cache": false
    }
  }
}
```

---

## Part 4 — Shared TypeScript config

```json
// tsconfig.json (root base)
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022"],
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "skipLibCheck": true,
    "esModuleInterop": true,
    "resolveJsonModule": true
  }
}
```

```json
// packages/config/tsconfig.nextjs.json — extend in Next.js apps
{
  "extends": "../../tsconfig.json",
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "ES2022"],
    "jsx": "preserve",
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": { "@/*": ["./src/*"] }
  }
}
```

App usage:

```json
// apps/web/tsconfig.json
{
  "extends": "@repo/config/tsconfig.nextjs.json",
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx"],
  "exclude": ["node_modules"]
}
```

> **Note:** `moduleResolution: "NodeNext"` requires file extensions on relative imports (e.g. `./utils.js` not `./utils`). TypeScript 7 (native Go port) enforces this strictly. If migrating from an older config, run `tsc --noEmit` and fix any `TS2835` errors before merging.

---

## Part 5 — Shared ESLint config

The `@repo/config` package must list its own dependencies — `@eslint/js` and `typescript-eslint` are not hoisted by default in strict pnpm mode:

```json
// packages/config/package.json
{
  "name": "@repo/config",
  "version": "0.0.0",
  "private": true,
  "exports": {
    "./eslint": "./eslint.config.ts",
    "./tsconfig.nextjs.json": "./tsconfig.nextjs.json"
  },
  "scripts": {
    "typecheck": "tsc --noEmit",
    "lint": "eslint ."
  },
  "devDependencies": {
    "@eslint/js": "^9.0.0",
    "typescript-eslint": "^8.0.0",
    "typescript": "^7.0.0"
  }
}
```

```ts
// packages/config/eslint.config.ts
import js from '@eslint/js'
import tseslint from 'typescript-eslint'

export const baseConfig = tseslint.config(
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
)

export const nextjsConfig = tseslint.config(
  ...baseConfig,
  // Next.js specific rules
)
```

Usage in apps:

```ts
// apps/web/eslint.config.ts
import { nextjsConfig } from '@repo/config/eslint'
export default nextjsConfig
```

---

## Part 6 — @repo/ui package

```json
// packages/ui/package.json
{
  "name": "@repo/ui",
  "version": "0.0.0",
  "private": true,
  "exports": {
    "./button": "./src/button/index.ts",
    "./card": "./src/card/index.ts"
  },
  "scripts": {
    "typecheck": "tsc --noEmit",
    "lint": "eslint src"
  },
  "peerDependencies": {
    "react": "^19.0.0",
    "react-dom": "^19.0.0"
  },
  "devDependencies": {
    "@repo/config": "workspace:*",
    "typescript": "^7.0.0"
  }
}
```

Export pattern — named exports only, no barrel `index.ts` at root:

```ts
// packages/ui/src/button/index.ts
export { Button } from './Button'
export type { ButtonProps } from './Button'
```

Consuming in apps:

```ts
// apps/web/src/components/...
import { Button } from '@repo/ui/button'
```

---

## Part 7 — @repo/types package

```json
// packages/types/package.json
{
  "name": "@repo/types",
  "version": "0.0.0",
  "private": true,
  "exports": {
    ".": "./src/index.ts"
  }
}
```

```ts
// packages/types/src/index.ts
export type { User, Role, Permission } from './user'
export type { Product, Category } from './product'
// Shared domain types used across apps and packages
```

---

## Part 8 — Adding a new app

```bash
# 1. Scaffold
cd apps
pnpm create next-app@latest my-new-app --typescript --tailwind --app --src-dir --import-alias "@/*"

# 2. Update package.json name
# "name": "my-new-app" → "name": "@repo/my-new-app"

# 3. Add shared deps
cd my-new-app
pnpm add @repo/ui @repo/types @repo/config

# 4. Update tsconfig.json to extend @repo/config/tsconfig.nextjs.json

# 5. Run from root to verify
cd ../..
pnpm dev --filter=@repo/my-new-app
```

---

## Part 9 — Running tasks

```bash
# All apps
pnpm build
pnpm dev      # all apps in parallel

# Specific app
pnpm dev --filter=@repo/web
pnpm build --filter=@repo/web

# Affected only (changed packages + their dependents)
pnpm build --filter=...[HEAD^1]
```

---

## Anti-patterns

- Shared `node_modules` hoisting conflicts — use `pnpm` strict mode
- Barrel `index.ts` in `@repo/ui` root — use named exports per component
- Putting app-specific code in shared packages
- Circular dependencies between packages
- Running `pnpm install` from inside a package directory — always from root

---

## Checklist

- [ ] `pnpm-workspace.yaml` lists `apps/*` and `packages/*`
- [ ] `turbo.json` has correct `dependsOn` for build ordering
- [ ] All packages have `"private": true` and `workspace:*` for internal deps
- [ ] `@repo/ui` exports per-component (no barrel root)
- [ ] Root `package.json` has no app code — devDeps only
- [ ] `@repo/config/package.json` lists `@eslint/js` and `typescript-eslint` as devDependencies
- [ ] `pnpm install --frozen-lockfile` works from root
