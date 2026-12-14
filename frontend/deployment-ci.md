# Deployment & CI Skill

## Purpose
This skill defines the full pipeline from a pushed commit to a running production deployment — CI checks, environment management, build optimisation, deployment targets, preview environments, monitoring, and rollback. Every step is automated. Nothing that can be scripted is done manually.

---

## Pipeline Overview

```
Push / PR
  │
  ├── CI Pipeline (GitHub Actions)
  │     ├── Type check          → tsc --noEmit
  │     ├── Lint                → eslint
  │     ├── Format check        → prettier --check
  │     ├── Unit + integration  → vitest run
  │     ├── Build               → next build
  │     ├── Bundle size check   → size-limit
  │     └── E2E (on PR)         → playwright
  │
  ├── Preview deploy (every PR)   → Vercel preview URL
  │     └── Lighthouse CI on preview
  │
  └── Production deploy (main)    → Vercel / Docker
        └── Post-deploy health check
```

**Rule:** The build never reaches production if any CI step fails. Every check is a gate, not advisory.

---

## Part 1 — Environment Management

### Environment files

```
.env.example        ← committed — documents all variables, no values
.env.local          ← gitignored — local development values
.env.test           ← committed — safe values for test runner
.env.staging        ← NOT committed — set in Vercel/CI secrets
.env.production     ← NOT committed — set in Vercel/CI secrets
```

```bash
# .env.example — every variable documented, no secrets
NEXT_PUBLIC_API_URL=https://your-api.com/api
NEXT_PUBLIC_APP_URL=https://your-app.com
NEXT_PUBLIC_SENTRY_DSN=
NEXT_PUBLIC_GA_ID=

AUTH_SECRET=
AUTH_GITHUB_ID=
AUTH_GITHUB_SECRET=
AUTH_GOOGLE_ID=
AUTH_GOOGLE_SECRET=

DATABASE_URL=
REDIS_URL=

# .env.test — safe, non-secret values for CI
NEXT_PUBLIC_API_URL=http://localhost:3001/api
NEXT_PUBLIC_APP_URL=http://localhost:3000
AUTH_SECRET=test-secret-do-not-use-in-production
```

### Validated environment (enforced at startup)

```ts
// src/config/env.ts — fails fast if variables are missing
import { z } from "zod"

const clientSchema = z.object({
  NEXT_PUBLIC_API_URL: z.string().url({ error: "NEXT_PUBLIC_API_URL must be a valid URL" }),
  NEXT_PUBLIC_APP_URL: z.string().url({ error: "NEXT_PUBLIC_APP_URL must be a valid URL" }),
  NEXT_PUBLIC_SENTRY_DSN: z.string().optional(),
})

const serverSchema = z.object({
  AUTH_SECRET: z.string().min(32, { error: "AUTH_SECRET must be at least 32 characters" }),
  NODE_ENV: z.enum(["development", "test", "production"]).default("development"),
})

// Client variables — available in browser
const clientEnv = clientSchema.safeParse({
  NEXT_PUBLIC_API_URL: process.env["NEXT_PUBLIC_API_URL"],
  NEXT_PUBLIC_APP_URL: process.env["NEXT_PUBLIC_APP_URL"],
  NEXT_PUBLIC_SENTRY_DSN: process.env["NEXT_PUBLIC_SENTRY_DSN"],
})

if (!clientEnv.success) {
  console.error("Missing client environment variables:")
  console.error(clientEnv.error.flatten().fieldErrors)
  throw new Error("Invalid client environment configuration")
}

// Server variables — available server-side only
const serverEnv = serverSchema.safeParse(process.env)

if (typeof window === "undefined" && !serverEnv.success) {
  console.error("Missing server environment variables:")
  console.error(serverEnv.error.flatten().fieldErrors)
  throw new Error("Invalid server environment configuration")
}

export const env = {
  ...clientEnv.data,
  ...(typeof window === "undefined" ? serverEnv.data ?? {} : {}),
}
```

---

## Part 2 — Next.js Build Configuration

```ts
// next.config.ts
import type { NextConfig } from "next"
import bundleAnalyzer from "@next/bundle-analyzer"

const withBundleAnalyzer = bundleAnalyzer({
  enabled: process.env["ANALYZE"] === "true",
})

const config: NextConfig = {
  // Fail the build on any TypeScript or ESLint error — no warnings in production
  typescript: { ignoreBuildErrors: false },
  eslint: { ignoreDuringBuilds: false },

  // Image optimisation
  images: {
    formats: ["image/avif", "image/webp"],
    remotePatterns: [
      {
        protocol: "https",
        hostname: process.env["NEXT_PUBLIC_CDN_HOSTNAME"] ?? "cdn.example.com",
      },
    ],
  },

  // HTTP security headers
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Frame-Options",           value: "DENY" },
          { key: "X-Content-Type-Options",    value: "nosniff" },
          { key: "X-XSS-Protection",          value: "1; mode=block" },
          { key: "Referrer-Policy",           value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy",        value: "camera=(), microphone=(), geolocation=()" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains; preload",
          },
          {
            key: "Content-Security-Policy",
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-inline' 'unsafe-eval'",   // tighten after audit
              "style-src 'self' 'unsafe-inline'",
              "img-src 'self' data: blob: https:",
              "font-src 'self'",
              "connect-src 'self' https:",
              "frame-ancestors 'none'",
            ].join("; "),
          },
        ],
      },
    ]
  },

  // Redirect www → non-www in production
  async redirects() {
    return process.env["NODE_ENV"] === "production"
      ? [
          {
            source: "/:path*",
            has: [{ type: "host", value: "www.example.com" }],
            destination: "https://example.com/:path*",
            permanent: true,
          },
        ]
      : []
  },

  // Compression
  compress: true,

  // Output — standalone for Docker, default for Vercel
  output: process.env["DOCKER_BUILD"] === "true" ? "standalone" : undefined,

  // Logging
  logging: {
    fetches: { fullUrl: process.env["NODE_ENV"] === "development" },
  },
}

export default withBundleAnalyzer(config)
```

---

## Part 3 — CI Pipeline (GitHub Actions)

### Main CI workflow — runs on every push

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true   # cancel stale runs when new commits push

jobs:
  validate:
    name: Type check, lint, format
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: pnpm/action-setup@v4
        with:
          version: 9

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - name: Install dependencies
        run: pnpm install --frozen-lockfile

      # Use the compiler supported by the locked dependency matrix.
      - name: Type check
        run: pnpm tsc --noEmit

      # pnpm lint calls the lint script — ensure it is "eslint src --ext .ts,.tsx"
      # (next lint was removed in Next.js 16; run ESLint directly instead)
      - name: Lint
        run: pnpm lint

      - name: Format check
        run: pnpm format:check

  test:
    name: Unit & integration tests
    runs-on: ubuntu-latest
    needs: validate
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - name: Install dependencies
        run: pnpm install --frozen-lockfile

      - name: Run tests with coverage
        run: pnpm test:coverage
        env:
          NODE_ENV: test

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          token: ${{ secrets.CODECOV_TOKEN }}
          fail_ci_if_error: false

  build:
    name: Build
    runs-on: ubuntu-latest
    needs: validate
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - name: Install dependencies
        run: pnpm install --frozen-lockfile

      - name: Build
        run: pnpm build
        env:
          NEXT_PUBLIC_API_URL: ${{ secrets.STAGING_API_URL }}
          NEXT_PUBLIC_APP_URL: ${{ secrets.STAGING_APP_URL }}
          AUTH_SECRET: ${{ secrets.AUTH_SECRET }}

      - name: Check bundle sizes
        run: pnpm size-limit

      # Cache build output for E2E job
      - uses: actions/upload-artifact@v4
        with:
          name: next-build
          path: .next/
          retention-days: 1

  e2e:
    name: E2E tests
    runs-on: ubuntu-latest
    needs: build
    if: github.event_name == 'pull_request'   # only on PRs, not every push
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - name: Install dependencies
        run: pnpm install --frozen-lockfile

      - name: Download build
        uses: actions/download-artifact@v4
        with:
          name: next-build
          path: .next/

      - name: Install Playwright browsers
        run: pnpm exec playwright install --with-deps chromium

      - name: Run E2E tests
        run: pnpm exec playwright test
        env:
          E2E_BASE_URL: http://localhost:3000
          NEXT_PUBLIC_API_URL: ${{ secrets.STAGING_API_URL }}

      - uses: actions/upload-artifact@v4
        if: failure()
        with:
          name: playwright-report
          path: playwright-report/
          retention-days: 7
```

### Bundle size enforcement

```ts
// .size-limit.ts
import type { SizeLimitConfig } from "size-limit"

const config: SizeLimitConfig = [
  {
    name: "Main bundle (JS)",
    path: ".next/static/chunks/pages/*.js",
    limit: "250 kB",
    gzip: true,
  },
  {
    name: "First load JS",
    path: ".next/static/chunks/framework-*.js",
    limit: "100 kB",
    gzip: true,
  },
]

export default config
```

```bash
pnpm add -D size-limit @size-limit/file
```

Add to `package.json`:
```json
{
  "scripts": {
    "size-limit": "size-limit"
  }
}
```

### Lighthouse CI

```yaml
# .github/workflows/lighthouse.yml
name: Lighthouse CI

on:
  pull_request:
    branches: [main]

jobs:
  lighthouse:
    name: Lighthouse
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - name: Install dependencies
        run: pnpm install --frozen-lockfile

      - name: Build
        run: pnpm build
        env:
          NEXT_PUBLIC_API_URL: ${{ secrets.STAGING_API_URL }}
          AUTH_SECRET: ${{ secrets.AUTH_SECRET }}

      - name: Run Lighthouse CI
        run: |
          pnpm dlx @lhci/cli@latest autorun
        env:
          LHCI_GITHUB_APP_TOKEN: ${{ secrets.LHCI_GITHUB_APP_TOKEN }}
```

```js
// lighthouserc.cjs
module.exports = {
  ci: {
    collect: {
      startServerCommand: "pnpm start",
      url: ["http://localhost:3000/", "http://localhost:3000/login"],
      numberOfRuns: 3,
    },
    assert: {
      assertions: {
        "categories:performance":    ["error", { minScore: 0.9 }],
        "categories:accessibility":  ["error", { minScore: 0.9 }],
        "categories:best-practices": ["error", { minScore: 0.9 }],
        "categories:seo":            ["warn",  { minScore: 0.9 }],
        "first-contentful-paint":    ["error", { maxNumericValue: 2000 }],
        "largest-contentful-paint":  ["error", { maxNumericValue: 2500 }],
        "cumulative-layout-shift":   ["error", { maxNumericValue: 0.1 }],
        "total-blocking-time":       ["error", { maxNumericValue: 300 }],
      },
    },
    upload: {
      target: "lhci",
      serverBaseUrl: process.env["LHCI_SERVER_URL"],
    },
  },
}
```

---

## Part 4 — Vercel Deployment

### Project setup

```json
// vercel.json
{
  "framework": "nextjs",
  "buildCommand": "pnpm build",
  "installCommand": "pnpm install --frozen-lockfile",
  "outputDirectory": ".next",
  "regions": ["iad1"],
  "env": {
    "NEXT_PUBLIC_API_URL": "@api-url-production",
    "AUTH_SECRET": "@auth-secret"
  },
  "headers": [
    {
      "source": "/api/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "no-store" }
      ]
    },
    {
      "source": "/_next/static/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }
      ]
    }
  ]
}
```

### Preview deployments (automatic on every PR)

Vercel creates a preview URL for every PR automatically. Configure environment variables per environment in the Vercel dashboard:

| Environment | Variables source | URL pattern |
|-------------|-----------------|-------------|
| Development | `.env.local` | `localhost:3000` |
| Preview | Vercel Preview env vars | `<branch>-<project>.vercel.app` |
| Production | Vercel Production env vars | `yourdomain.com` |

### Post-deploy health check

```yaml
# .github/workflows/post-deploy.yml
name: Post-deploy health check

on:
  deployment_status:

jobs:
  health-check:
    name: Health check
    runs-on: ubuntu-latest
    if: github.event.deployment_status.state == 'success'
    steps:
      - name: Check deployment health
        run: |
          URL="${{ github.event.deployment_status.target_url }}"
          echo "Checking $URL"

          # Retry up to 5 times with 10s delay
          for i in {1..5}; do
            STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$URL")
            if [ "$STATUS" = "200" ]; then
              echo "Health check passed (HTTP $STATUS)"
              exit 0
            fi
            echo "Attempt $i failed (HTTP $STATUS), retrying in 10s..."
            sleep 10
          done

          echo "Health check failed after 5 attempts"
          exit 1
```

---

## Part 5 — Docker Deployment

Use when deploying to AWS ECS, GCP Cloud Run, Railway, Fly.io, or any container platform.

```dockerfile
# Dockerfile
FROM node:20-alpine AS base
RUN corepack enable && corepack prepare pnpm@latest --activate

# ── Dependencies ───────────────────────────────────────────────────────────
FROM base AS deps
WORKDIR /app
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

# ── Builder ────────────────────────────────────────────────────────────────
FROM base AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

# Build args for public env vars baked at build time
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_APP_URL
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_APP_URL=$NEXT_PUBLIC_APP_URL
ENV DOCKER_BUILD=true
ENV NEXT_TELEMETRY_DISABLED=1

RUN pnpm build

# ── Runner ─────────────────────────────────────────────────────────────────
FROM base AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

# Create non-root user — never run as root in production
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

# Copy only the standalone output — smallest possible image
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

RUN apk add --no-cache curl

USER nextjs

EXPOSE 3000
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:3000/api/health || exit 1

CMD ["node", "server.js"]
```

```yaml
# docker-compose.yml — local Docker testing
services:
  app:
    build:
      context: .
      args:
        NEXT_PUBLIC_API_URL: http://localhost:3001/api
        NEXT_PUBLIC_APP_URL: http://localhost:3000
    ports:
      - "3000:3000"
    environment:
      AUTH_SECRET: local-dev-secret-replace-in-production
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

### Health check endpoint

```ts
// src/app/api/health/route.ts
import { NextResponse } from "next/server"

export async function GET() {
  return NextResponse.json(
    {
      status: "ok",
      timestamp: new Date().toISOString(),
      version: process.env["npm_package_version"] ?? "unknown",
    },
    {
      status: 200,
      headers: { "Cache-Control": "no-store" },
    },
  )
}
```

```dockerfile
# .dockerignore
.git
.github
node_modules
.next
.env*
!.env.example
*.md
Dockerfile
docker-compose.yml
playwright-report
coverage
```

---

## Part 6 — Docker CI/CD Workflow

```yaml
# .github/workflows/docker-deploy.yml
name: Build and deploy Docker image

on:
  push:
    branches: [main]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  build-and-push:
    name: Build and push image
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    steps:
      - uses: actions/checkout@v4

      - name: Log in to container registry
        uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
          tags: |
            type=ref,event=branch
            type=sha,prefix=sha-
            type=raw,value=latest,enable=${{ github.ref == 'refs/heads/main' }}

      - name: Build and push
        uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          build-args: |
            NEXT_PUBLIC_API_URL=${{ secrets.PROD_API_URL }}
            NEXT_PUBLIC_APP_URL=${{ secrets.PROD_APP_URL }}
          cache-from: type=gha
          cache-to:   type=gha,mode=max

  deploy:
    name: Deploy to production
    runs-on: ubuntu-latest
    needs: build-and-push
    environment: production   # requires manual approval in GitHub

    steps:
      - name: Deploy to server
        # Replace with your platform's deploy command
        run: |
          curl -X POST "${{ secrets.DEPLOY_WEBHOOK_URL }}" \
            -H "Authorization: Bearer ${{ secrets.DEPLOY_TOKEN }}" \
            -H "Content-Type: application/json" \
            -d '{"image": "ghcr.io/${{ github.repository }}:sha-${{ github.sha }}"}'

      - name: Wait for deployment
        run: sleep 30

      - name: Health check
        run: |
          curl -f "${{ secrets.PROD_APP_URL }}/api/health" || exit 1
```

---

## Part 7 — Secrets Management

### Rules

1. **Never commit secrets** — `.env`, `.env.local`, `.env.production` are gitignored
2. **Never log secrets** — no `console.log(process.env)` in any environment
3. **Never hardcode secrets** — not even in test files
4. **Rotate secrets** when a developer leaves or a breach is suspected
5. **Separate secrets per environment** — staging and production use different values

### GitHub Actions secrets structure

```
Repository secrets (all environments):
  AUTH_SECRET                   ← shared base secret for JWT signing
  CODECOV_TOKEN

Environment: staging
  STAGING_API_URL
  STAGING_APP_URL
  DATABASE_URL_STAGING

Environment: production
  PROD_API_URL
  PROD_APP_URL
  DATABASE_URL_PRODUCTION
  DEPLOY_WEBHOOK_URL
  DEPLOY_TOKEN
  LHCI_GITHUB_APP_TOKEN
```

### Secret scanning prevention

```yaml
# .github/workflows/secret-scan.yml
name: Secret scan

on: [push, pull_request]

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0   # full history for scanning

      - name: Scan for secrets
        uses: trufflesecurity/trufflehog@v3
        with:
          path: ./
          base: ${{ github.event.repository.default_branch }}
          extra_args: --only-verified
```

---

## Part 8 — Dependency Management

```yaml
# .github/dependabot.yml
version: 2
updates:
  - package-ecosystem: npm
    directory: /
    schedule:
      interval: weekly
      day: monday
      time: "09:00"
    open-pull-requests-limit: 10
    groups:
      # Group patch updates to reduce PR noise
      patch-updates:
        update-types: ["patch"]
      # Group Next.js and React ecosystem updates
      nextjs-ecosystem:
        patterns:
          - "next"
          - "react"
          - "react-dom"
          - "@types/react*"

  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
```

---

## Part 9 — Release Strategy

### Branch model

```
main          ← production. Protected. Requires PR + CI pass + 1 review.
develop       ← staging. Auto-deploys to staging environment.
feature/*     ← feature branches. Auto-deploys preview on PR.
fix/*         ← bug fixes.
release/*     ← release branches when needed.
```

### Conventional commits → automatic changelog

```bash
pnpm add -D semantic-release @semantic-release/changelog @semantic-release/git
```

```json
// .releaserc.json
{
  "branches": ["main"],
  "plugins": [
    "@semantic-release/commit-analyzer",
    "@semantic-release/release-notes-generator",
    ["@semantic-release/changelog", { "changelogFile": "CHANGELOG.md" }],
    "@semantic-release/npm",
    ["@semantic-release/git", {
      "assets": ["CHANGELOG.md", "package.json"],
      "message": "chore(release): ${nextRelease.version}"
    }],
    "@semantic-release/github"
  ]
}
```

```yaml
# .github/workflows/release.yml
name: Release

on:
  push:
    branches: [main]

jobs:
  release:
    name: Release
    runs-on: ubuntu-latest
    permissions:
      contents: write
      issues: write
      pull-requests: write

    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - uses: pnpm/action-setup@v4
        with:
          version: 9

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: pnpm

      - name: Install dependencies
        run: pnpm install --frozen-lockfile

      - name: Release
        run: pnpm exec semantic-release
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          NPM_TOKEN: ${{ secrets.NPM_TOKEN }}
```

---

## Part 10 — Monitoring and Observability

### Sentry source maps

```ts
// next.config.ts — upload source maps to Sentry so stack traces are readable
import { withSentryConfig } from "@sentry/nextjs"

const nextConfig = { /* your config */ }

export default withSentryConfig(nextConfig, {
  org: process.env["SENTRY_ORG"],
  project: process.env["SENTRY_PROJECT"],
  silent: true,
  widenClientFileUpload: true,
  reactComponentAnnotation: { enabled: true },
  tunnelRoute: "/monitoring",   // avoid ad-blockers
  hideSourceMaps: true,         // do not expose source maps to browsers
  disableLogger: true,
})
```

### Runtime error rate alerting (Sentry)

Configure in Sentry dashboard:
- Alert: error rate > 1% of sessions → PagerDuty / Slack
- Alert: new issue with 10+ occurrences in 1 hour → Slack
- Alert: performance regression (LCP > 4s) → Slack

### Uptime monitoring

Add to `vercel.json` or external service (Better Uptime, Checkly):

```ts
// src/app/api/health/route.ts — extend with dependency checks
import { NextResponse } from "next/server"

export async function GET() {
  const checks = await Promise.allSettled([
    checkDatabase(),
    checkExternalApi(),
  ])

  const isHealthy = checks.every((c) => c.status === "fulfilled")

  return NextResponse.json(
    {
      status: isHealthy ? "ok" : "degraded",
      timestamp: new Date().toISOString(),
      checks: {
        database: checks[0]?.status === "fulfilled" ? "ok" : "fail",
        externalApi: checks[1]?.status === "fulfilled" ? "ok" : "fail",
      },
    },
    {
      status: isHealthy ? 200 : 503,
      headers: { "Cache-Control": "no-store" },
    },
  )
}

async function checkDatabase(): Promise<void> {
  // Ping your DB — throw on failure
}

async function checkExternalApi(): Promise<void> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 3000)
  try {
    await fetch(`${process.env["NEXT_PUBLIC_API_URL"]}/health`, {
      signal: controller.signal,
    })
  } finally {
    clearTimeout(timeout)
  }
}
```

---

## Part 11 — Rollback

### Vercel rollback (instant)

```bash
# List recent deployments
vercel ls

# Promote a previous deployment to production
vercel promote <deployment-url>
```

### Docker rollback

```bash
# Re-deploy the previous image tag
docker pull ghcr.io/your-org/your-app:sha-<previous-sha>
docker tag ghcr.io/your-org/your-app:sha-<previous-sha> ghcr.io/your-org/your-app:latest
# Then trigger your deploy webhook with the previous SHA
```

### Git rollback (last resort)

```bash
# Revert the offending commit
git revert <commit-sha>
git push origin main
# CI runs, deploys the revert
```

**Rule:** Never `git push --force` to main. Always use `git revert` — it creates a new commit, keeps history intact, and re-runs CI.

---

## Anti-Patterns

### Never commit secrets or `.env` files
```bash
# WRONG — committed .env
git add .env && git commit -m "add env"

# RIGHT — .env* in .gitignore, secrets in CI/CD environment variables
echo ".env*" >> .gitignore
echo "!.env.example" >> .gitignore
```

### Never use `ignoreBuildErrors: true` in production
```ts
// WRONG — TypeScript errors silently ship
typescript: { ignoreBuildErrors: true }

// RIGHT — fail the build on errors
typescript: { ignoreBuildErrors: false }
```

### Never deploy without running CI
```bash
# WRONG — skipping CI for "urgent" fixes
git push --force origin main

# RIGHT — even hot fixes go through CI
# A 2-minute CI run is cheaper than a 2-hour incident
```

### Never skip the lockfile on install
```yaml
# WRONG — may install different versions than local
- run: pnpm install

# RIGHT — deterministic install
- run: pnpm install --frozen-lockfile
```

### Never run E2E tests on every push
```yaml
# WRONG — E2E on every commit to main makes CI 10 minutes long
on: [push]

# RIGHT — E2E only on PRs, run unit tests on every push
e2e:
  if: github.event_name == 'pull_request'
```

### Never put NEXT_PUBLIC_ variables in server-only secrets
```yaml
# WRONG — NEXT_PUBLIC_ variables are baked into the bundle at build time
# They are not secret — anyone can read them from the browser
secrets:
  NEXT_PUBLIC_API_URL: ${{ secrets.SECRET_API_URL }}  # pointless

# RIGHT — only truly secret values go in secrets
# NEXT_PUBLIC_ values can be in environment variables directly
env:
  NEXT_PUBLIC_API_URL: https://api.example.com
secrets:
  AUTH_SECRET: ${{ secrets.AUTH_SECRET }}  # never public
```

---

## Deployment Checklist

Before every production deployment:

**Code quality:**
- [ ] All CI checks pass: type check, lint, format, tests, build
- [ ] Bundle size within limits (size-limit passes)
- [ ] No `console.log`, `debugger`, or `TODO` in changed files
- [ ] No `ignoreBuildErrors: true` in `next.config.ts`

**Environment:**
- [ ] All required environment variables set in deployment target
- [ ] No secrets in source code or `.env` files committed
- [ ] `.env.example` updated if new variables were added
- [ ] `src/config/env.ts` schema updated for new variables

**Security:**
- [ ] Security headers present in `next.config.ts`
- [ ] No new npm packages with known vulnerabilities (`pnpm audit`)
- [ ] Authentication enforced on all new protected routes
- [ ] CORS configuration reviewed if new API routes added

**Performance:**
- [ ] Lighthouse CI passes (performance ≥ 90)
- [ ] No new synchronous data fetches blocking page render
- [ ] New images use `next/image` with `sizes` prop

**Operations:**
- [ ] `/api/health` returns 200 on the target environment
- [ ] Sentry source maps uploading (verify in Sentry releases)
- [ ] Rollback plan identified (previous deploy SHA noted)
- [ ] On-call engineer aware of deployment window


## Release safety gate

Pin third-party actions to reviewed full commit SHAs; default to read-only GITHUB_TOKEN, elevate only per job, use OIDC for cloud credentials, and never run untrusted PR code with deployment secrets. Verify immutable image digests, SBOM/provenance and dependency scanning. Deploy gradually using health/SLO signals; rehearse rollback and backwards-compatible database migrations. Use reviewed revert PRs rather than direct pushes to protected main. Node 22 in examples is illustrative; use a maintained LTS compatible with the locked toolchain.
