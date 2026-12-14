# Internationalisation

next-intl for i18n in Next.js 16 App Router.

## Stack

- `next-intl` — routing, translations, formatting
- Locale detection via `proxy.ts`
- Translation files: JSON per locale per namespace

---

## Part 1 — Folder structure

```
src/
├── i18n/
│   ├── routing.ts        # Locale config
│   ├── request.ts        # Per-request config
│   └── navigation.ts     # Typed Link, useRouter, redirect
├── messages/
│   ├── en/
│   │   ├── common.json
│   │   ├── auth.json
│   │   └── products.json
│   └── fr/
│       ├── common.json
│       ├── auth.json
│       └── products.json
app/
└── [locale]/
    ├── layout.tsx
    └── page.tsx
```

---

## Part 2 — Locale config

```ts
// src/i18n/routing.ts
import { defineRouting } from 'next-intl/routing'

export const routing = defineRouting({
  locales: ['en', 'fr', 'de'],
  defaultLocale: 'en',
  localePrefix: 'as-needed', // en has no prefix; /fr/..., /de/...
})
```

```ts
// src/i18n/navigation.ts — always import from here, never from next/navigation directly
import { createNavigation } from 'next-intl/navigation'
import { routing } from './routing'

export const { Link, redirect, useRouter, usePathname, getPathname } =
  createNavigation(routing)
```

---

## Part 3 — Request config

```ts
// src/i18n/request.ts
import { getRequestConfig } from 'next-intl/server'
import { routing } from './routing'

export default getRequestConfig(async ({ requestLocale }) => {
  let locale = await requestLocale
  if (!locale || !routing.locales.includes(locale as any)) {
    locale = routing.defaultLocale
  }
  return {
    locale,
    messages: {
      common: (await import(`../../messages/${locale}/common.json`)).default,
      auth: (await import(`../../messages/${locale}/auth.json`)).default,
      products: (await import(`../../messages/${locale}/products.json`)).default,
    },
  }
})
```

---

## Part 4 — proxy.ts (locale routing)

```ts
// proxy.ts
import createMiddleware from 'next-intl/middleware'
import { routing } from '@/i18n/routing'

export const proxy = createMiddleware(routing)

export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
}
```

---

## Part 5 — Root layout

```tsx
// app/[locale]/layout.tsx
import { NextIntlClientProvider } from 'next-intl'
import { getMessages } from 'next-intl/server'
import { notFound } from 'next/navigation'
import { routing } from '@/i18n/routing'

export function generateStaticParams() {
  return routing.locales.map(locale => ({ locale }))
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ locale: string }>
}) {
  const { locale } = await params
  if (!routing.locales.includes(locale as any)) notFound()
  const messages = await getMessages()
  const RTL_LOCALES = ['ar', 'he', 'fa']
  return (
    <html lang={locale} dir={RTL_LOCALES.includes(locale) ? 'rtl' : 'ltr'}>
      <body>
        <NextIntlClientProvider messages={messages}>
          {children}
        </NextIntlClientProvider>
      </body>
    </html>
  )
}
```

---

## Part 6 — Translation files

```json
// messages/en/products.json
{
  "title": "Products",
  "count": "{count, plural, =0 {No products} one {# product} other {# products}}",
  "filters": {
    "search": "Search products",
    "category": "Category"
  },
  "errors": {
    "notFound": "Product not found",
    "loadFailed": "Failed to load products"
  }
}
```

Rules:
- Group by feature/namespace — one file per feature per locale
- Use ICU message format for plurals and interpolation
- Never hardcode user-facing strings in components

---

## Part 7 — Using translations

**Server Component:**

```tsx
import { getTranslations } from 'next-intl/server'

export default async function ProductsPage() {
  const t = await getTranslations('products')
  return (
    <div>
      <h1>{t('title')}</h1>
      <p>{t('count', { count: 42 })}</p>
    </div>
  )
}
```

**Client Component:**

```tsx
'use client'
import { useTranslations } from 'next-intl'

export function SearchInput() {
  const t = useTranslations('products.filters')
  return <input placeholder={t('search')} />
}
```

---

## Part 8 — Navigation

```tsx
// Always use from @/i18n/navigation — not next/navigation
import { Link, useRouter, redirect } from '@/i18n/navigation'

// Link automatically prefixes locale
<Link href="/products">Products</Link>
// → /products (en), /fr/products (fr)
```

```ts
// Redirect in Server Actions
import { redirect } from '@/i18n/navigation'
redirect('/dashboard') // locale-aware
```

---

## Part 9 — Number, date, and currency formatting

```tsx
import { useFormatter } from 'next-intl'

export function PriceDisplay({ amount }: { amount: number }) {
  const format = useFormatter()
  return (
    <span>
      {format.number(amount, { style: 'currency', currency: 'USD' })}
    </span>
  )
}

// Date formatting
{format.dateTime(new Date(), { dateStyle: 'long' })}

// Relative time
// Warning: relativeTime() computes "5 minutes ago" at render time and can
// cause hydration mismatches (server and client render at different moments).
// Add suppressHydrationWarning to the element, or use a client-only component.
<span suppressHydrationWarning>
  {format.relativeTime(new Date(Date.now() - 1000 * 60 * 5))}
</span>
// → "5 minutes ago"
```

---

## Part 10 — RTL support

```tsx
// layout.tsx — set dir based on locale
const rtlLocales = ['ar', 'he', 'fa']
<html lang={locale} dir={rtlLocales.includes(locale) ? 'rtl' : 'ltr'}>
```

```css
/* Use logical properties — work in both LTR and RTL */
.card {
  margin-inline-start: 1rem;       /* not margin-left */
  padding-inline: 1.5rem;          /* not padding-left/right */
  border-inline-start: 2px solid;  /* not border-left */
}
```

---

## Part 11 — Type safety for translation keys

```ts
// Add to src/global.d.ts for autocomplete on t() keys
import en from '../messages/en/common.json'

type Messages = typeof en
declare global {
  interface IntlMessages extends Messages {}
}
```

---

## Anti-patterns

- Importing from `next/navigation` instead of `@/i18n/navigation` — breaks locale prefixing
- Hardcoded strings in components
- One giant `messages/en.json` — use namespaces per feature
- `useTranslations` in Server Components — use `getTranslations` instead
- Not setting `dir` in `<html>` for RTL locales
- Using CSS directional properties (`margin-left`) instead of logical properties (`margin-inline-start`)

---

## Checklist

- [ ] `proxy.ts` uses `next-intl/middleware`
- [ ] All navigation uses `@/i18n/navigation`, not `next/navigation`
- [ ] Translation files split by feature namespace
- [ ] Plurals use ICU format
- [ ] `<html dir>` set for RTL locales
- [ ] CSS uses logical properties
- [ ] `generateStaticParams` exports all locales
- [ ] Type definitions added for autocomplete
