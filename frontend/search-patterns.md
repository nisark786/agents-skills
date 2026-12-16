# Search Patterns

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

Algolia-first search for Next.js 16 App Router. Debounced input, URL sync, faceted filtering, result highlighting.

## Stack decision

| Option | Use when |
|---|---|
| **Algolia** | Default — managed, best relevance, generous free tier |
| **Typesense** | Self-hosting required — same API shape, swap the client |
| **Postgres full-text search** | Simple needs, no external service, <100k records |

---

## Part 1 — Setup

```bash
pnpm add algoliasearch
```

```ts
// src/lib/algolia.ts
import { algoliasearch } from 'algoliasearch'

// Client (browser) — search-only key, safe to expose via NEXT_PUBLIC_
export const searchClient = algoliasearch(
  process.env.NEXT_PUBLIC_ALGOLIA_APP_ID!,
  process.env.NEXT_PUBLIC_ALGOLIA_SEARCH_KEY!
)

// Server — admin key for indexing, NEVER in NEXT_PUBLIC_
export const adminClient = algoliasearch(
  process.env.ALGOLIA_APP_ID!,
  process.env.ALGOLIA_ADMIN_KEY!
)

export const INDICES = {
  products: 'products',
  articles: 'articles',
} as const
```

---

## Part 2 — Indexing via Server Actions

Call `indexProduct` / `removeFromIndex` inside every mutation action — never batch re-index.

```ts
// features/products/actions/syncToAlgolia.ts
'use server'
import { adminClient, INDICES } from '@/lib/algolia'

export async function indexProduct(productId: string) {
  const product = await db.product.findUnique({ where: { id: productId } })
  if (!product) return

  await adminClient.saveObject({
    indexName: INDICES.products,
    body: {
      objectID: product.id, // required by Algolia
      name: product.name,
      description: product.description,
      price: product.price,
      category: product.category,
      status: product.status,
    },
  })
}

export async function removeFromIndex(productId: string) {
  await adminClient.deleteObject({
    indexName: INDICES.products,
    objectID: productId,
  })
}
```

Wire into every mutation:

```ts
// features/products/actions/createProduct.ts
export async function createProduct(formData: FormData): Promise<ActionResult> {
  const product = await db.product.create({ data: ... })
  await indexProduct(product.id) // keep index in sync
  revalidateTag('products', 'max')
  return ok({ id: product.id })
}

export async function deleteProduct(id: string): Promise<ActionResult> {
  await db.product.delete({ where: { id } })
  await removeFromIndex(id) // remove from index immediately
  revalidateTag('products', 'max')
  return ok(undefined)
}
```

---

## Part 3 — useDebounce hook

```ts
// src/hooks/useDebounce.ts
import { useState, useEffect } from 'react'

export function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}
```

---

## Part 4 — Search hook with TanStack Query

```ts
// features/search/hooks/useProductSearch.ts
import { useQuery } from '@tanstack/react-query'
import { useDebounce } from '@/hooks/useDebounce'
import { searchClient, INDICES } from '@/lib/algolia'

export function useProductSearch(query: string, filters?: string) {
  const debouncedQuery = useDebounce(query, 300)

  return useQuery({
    queryKey: ['search', 'products', debouncedQuery, filters],
    queryFn: async () => {
      if (!debouncedQuery.trim()) return { hits: [], nbHits: 0 }
      const { results } = await searchClient.search([{
        indexName: INDICES.products,
        query: debouncedQuery,
        params: {
          filters,
          hitsPerPage: 20,
          attributesToHighlight: ['name', 'description'],
          attributesToSnippet: ['description:20'],
        },
      }])
      return results[0]
    },
    staleTime: 1000 * 30,
    enabled: debouncedQuery.length > 0,
  })
}
```

---

## Part 5 — Search bar with URL sync

```tsx
// features/search/components/SearchBar.tsx
'use client'
import { useRouter, usePathname, useSearchParams } from 'next/navigation'
import { useCallback, useTransition } from 'react'
import { useProductSearch } from '../hooks/useProductSearch'

export function SearchBar() {
  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()
  const [isPending, startTransition] = useTransition()
  const query = searchParams.get('q') ?? ''
  const { data, isLoading } = useProductSearch(query)

  const handleSearch = useCallback((term: string) => {
    const params = new URLSearchParams(searchParams.toString())
    if (term) {
      params.set('q', term)
      params.set('page', '1') // reset pagination on new search
    } else {
      params.delete('q')
    }
    startTransition(() => {
      router.push(`${pathname}?${params.toString()}`, { scroll: false })
    })
  }, [router, pathname, searchParams])

  return (
    <div role="search">
      <label htmlFor="search-input" className="sr-only">Search products</label>
      <input
        id="search-input"
        type="search"
        defaultValue={query}
        onChange={e => handleSearch(e.target.value)}
        placeholder="Search products..."
        aria-busy={isLoading || isPending}
        autoComplete="off"
      />
      {data && (
        <div role="status" className="sr-only" aria-live="polite">
          {data.nbHits} results for {query}
        </div>
      )}
    </div>
  )
}
```

---

## Part 6 — Result highlighting

Treat search results and indexed text as untrusted, even when supplied by a search vendor. Never pass raw provider markup to dangerouslySetInnerHTML. Prefer plain-text rendering with explicit match ranges supplied by a trusted parsing layer. Render snippets and fallback text as normal React text, which React escapes.

```tsx
type Segment = { text: string; matched: boolean }

export function HighlightedText({ segments }: { segments: Segment[] }) {
  return <span>{segments.map((segment, i) =>
    segment.matched
      ? <mark key={i} className="bg-yellow-100 text-black">{segment.text}</mark>
      : <span key={i}>{segment.text}</span>
  )}</span>
}

// Fallback when verified match ranges are unavailable:
// <HighlightedText segments={[{ text: hit.name, matched: false }]} />
```

If a provider returns markup instead of ranges, use its version-verified safe highlighter or parse and sanitize with a maintained allowlist sanitizer configured for emphasis elements only, no attributes or URLs. Do not implement HTML sanitization with regex. Test hostile indexed markup, malformed markup and plain-text fallbacks. [OWASP XSS prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

---

## Part 7 — Faceted filtering

All filters live in the URL. Build the Algolia filter string from URL params:

```ts
// features/search/lib/buildAlgoliaFilters.ts
export function buildAlgoliaFilters(params: URLSearchParams): string {
  const filters: string[] = []
  const category = params.get('category')
  if (category) {
    const safeCategory = category.replace(/"/g, '')
    filters.push(`category:"${safeCategory}"`)
  }
  const minPrice = params.get('minPrice')
  const maxPrice = params.get('maxPrice')
  if (minPrice || maxPrice) {
    filters.push(`price:${minPrice ?? 0} TO ${maxPrice ?? 999999}`)
  }
  const status = params.get('status')
  if (status) {
    const safeStatus = status.replace(/"/g, '')
    filters.push(`status:"${safeStatus}"`)
  }
  return filters.join(' AND ')
}
```

```tsx
// features/search/components/CategoryFilter.tsx
'use client'
import { useRouter, useSearchParams } from 'next/navigation'

export function CategoryFilter({ facets }: { facets: Record<string, number> }) {
  const router = useRouter()
  const searchParams = useSearchParams()
  const activeCategory = searchParams.get('category')

  function setCategory(category: string | null) {
    const params = new URLSearchParams(searchParams.toString())
    if (category) params.set('category', category)
    else params.delete('category')
    params.set('page', '1')
    router.push(`?${params.toString()}`, { scroll: false })
  }

  return (
    <fieldset>
      <legend className="font-medium text-sm mb-2">Category</legend>
      <label className="flex items-center gap-2 cursor-pointer">
        <input
          type="radio"
          name="category"
          value=""
          checked={!activeCategory}
          onChange={() => setCategory(null)}
        />
        All
      </label>
      {Object.entries(facets).map(([cat, count]) => (
        <label key={cat} className="flex items-center gap-2 cursor-pointer">
          <input
            type="radio"
            name="category"
            value={cat}
            checked={activeCategory === cat}
            onChange={() => setCategory(cat)}
          />
          {cat} <span className="text-muted-foreground">({count})</span>
        </label>
      ))}
    </fieldset>
  )
}
```

---

## Part 8 — SSR first results in Server Components

```tsx
// app/products/page.tsx
import { adminClient, INDICES } from '@/lib/algolia'
import { buildAlgoliaFilters } from '@/features/search/lib/buildAlgoliaFilters'

export default async function ProductsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string>>
}) {
  const params = new URLSearchParams(await searchParams as any)
  const q = params.get('q') ?? ''
  const filters = buildAlgoliaFilters(params)

  const { results } = await adminClient.search([{
    indexName: INDICES.products,
    query: q,
    params: { filters, hitsPerPage: 20, facets: ['category', 'status'] },
  }])

  const result = results[0]

  return (
    <div className="flex gap-8">
      <aside>
        <CategoryFilter facets={(result as any).facets?.category ?? {}} />
      </aside>
      <main>
        <SearchBar />
        <ProductResults initialHits={(result as any).hits} nbHits={(result as any).nbHits} />
      </main>
    </div>
  )
}
```

---

## Part 9 — Postgres full-text search (no external service)

For simple cases under ~100k records:

```ts
// Use Prisma's fullTextSearch preview feature, or raw SQL:
export async function searchProducts(query: string) {
  return db.$queryRaw`
    SELECT id, name, description, price
    FROM products
    WHERE to_tsvector('english', name || ' ' || description)
       @@ plainto_tsquery('english', ${query})
    ORDER BY ts_rank(
      to_tsvector('english', name || ' ' || description),
      plainto_tsquery('english', ${query})
    ) DESC
    LIMIT 20
  `
}
```

Add index in migration:
```sql
CREATE INDEX products_fts_idx ON products
USING GIN (to_tsvector('english', name || ' ' || description));
```

Switch to Algolia when: query latency >200ms, need typo-tolerance, or need faceting.

---

## Anti-patterns

- Admin API key in client bundle (`NEXT_PUBLIC_ALGOLIA_ADMIN_KEY`) — instant account compromise
- No debounce on search input — fires a request on every keystroke
- Full re-index on every mutation — use `saveObject` / `deleteObject` incrementally
- Not syncing Algolia on mutations — index goes stale silently
- Storing search results in Zustand — use TanStack Query
- Missing `role="search"` on the container — screen readers cannot landmark the search region
- Not resetting page to 1 on new query — users land on page 3 of new results

---

## Checklist

- [ ] Admin API key in server-only env var (no `NEXT_PUBLIC_` prefix)
- [ ] Search input debounced at 300ms
- [ ] Query synced to URL (`?q=`)
- [ ] All facet selections synced to URL
- [ ] Page resets to 1 on new query or filter change
- [ ] `role="search"` on search container
- [ ] `role="status"` + `aria-live="polite"` for result count announcement
- [ ] `_highlightResult` / `_snippetResult` rendered in result rows
- [ ] `indexProduct` called in every create/update action
- [ ] `removeFromIndex` called in every delete action
