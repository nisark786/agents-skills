# Storybook 8 — Component Documentation & Testing

## Stack
- Storybook 8 with Vite builder (`@storybook/nextjs-vite`)
- `@storybook/addon-interactions` + `@storybook/test` for interaction testing
- `msw-storybook-addon` for API mocking
- `storybook-addon-a11y` for accessibility checks
- Chromatic for visual regression CI

---

## Part 1 — Setup

```bash
pnpm dlx storybook@latest init --builder vite
# msw-storybook-addon v2+ is required for MSW v3 compatibility — always pin this package
# v1 is MSW v2-only and will silently fail with MSW v3
pnpm add -D @storybook/addon-interactions @storybook/test chromatic storybook-addon-a11y msw-storybook-addon@^2.0.0
```

```ts
// .storybook/main.ts
import type { StorybookConfig } from '@storybook/nextjs-vite'

const config: StorybookConfig = {
  stories: ['../src/**/*.stories.@(ts|tsx)'],
  addons: [
    '@storybook/addon-links',
    '@storybook/addon-essentials',
    '@storybook/addon-interactions',
    'storybook-addon-a11y',
  ],
  framework: {
    name: '@storybook/nextjs-vite',
    options: {},
  },
}
export default config
```

```ts
// .storybook/preview.ts
import type { Preview } from '@storybook/react'
import { initialize, mswLoader } from 'msw-storybook-addon'
import '../src/app/globals.css'

initialize()

const preview: Preview = {
  loaders: [mswLoader],
  parameters: {
    controls: { matchers: { color: /(background|color)$/i, date: /Date$/ } },
    a11y: { config: { rules: [{ id: 'color-contrast', enabled: true }] } },
  },
  tags: ['autodocs'],
}
export default preview
```

---

## Part 2 — File structure

One `.stories.tsx` file per component. Co-locate with the component — never in a separate `__stories__` folder.

```
src/
└── features/
    └── products/
        └── components/
            └── ProductCard/
                ├── ProductCard.tsx
                ├── ProductCard.stories.tsx
                └── index.ts
```

---

## Part 3 — Story anatomy

```tsx
// ProductCard.stories.tsx
import type { Meta, StoryObj } from '@storybook/react'
import { expect, userEvent, within } from '@storybook/test'
import { ProductCard } from './ProductCard'

const meta = {
  title: 'Features/Products/ProductCard',
  component: ProductCard,
  tags: ['autodocs'],
  args: {
    product: {
      id: '1',
      name: 'Sample Product',
      price: 29.99,
      status: 'active',
      imageUrl: 'https://placehold.co/300x200',
    },
    onAddToCart: fn(),
  },
} satisfies Meta<typeof ProductCard>

export default meta
type Story = StoryObj<typeof meta>

export const Default: Story = {}

export const OutOfStock: Story = {
  args: {
    product: { ...meta.args.product, status: 'out_of_stock' },
  },
}

export const Loading: Story = {
  args: { isLoading: true },
}

export const LongName: Story = {
  args: {
    product: {
      ...meta.args.product,
      name: 'This Is A Very Long Product Name That Should Truncate Correctly',
    },
  },
}
```

Title convention: `Area/Feature/ComponentName` — matches the sidebar hierarchy in Storybook.

---

## Part 4 — Interaction tests

Every interactive component must have at least one `play` story covering its primary interaction.

```tsx
import { fn } from '@storybook/test'

export const AddToCartFlow: Story = {
  args: {
    onAddToCart: fn(),
  },
  play: async ({ canvasElement, args }) => {
    const canvas = within(canvasElement)

    const button = canvas.getByRole('button', { name: /add to cart/i })
    await userEvent.click(button)

    await expect(args.onAddToCart).toHaveBeenCalledWith(args.product.id)
    await expect(button).toHaveTextContent('Added')
    await expect(button).toBeDisabled()
  },
}
```

Rules:
- Use `fn()` from `@storybook/test` for callback args (not `vi.fn()`)
- Always `await` userEvent calls
- Assert both the callback and the resulting UI state

---

## Part 5 — Mocking providers and API calls

**Provider decorator:**
```tsx
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const meta = {
  decorators: [
    Story => (
      <QueryClientProvider client={new QueryClient()}>
        <Story />
      </QueryClientProvider>
    ),
  ],
} satisfies Meta<typeof ProductsTable>
```

**MSW handler per story:**
```tsx
import { http, HttpResponse } from 'msw'

export const WithData: Story = {
  parameters: {
    msw: {
      handlers: [
        http.get('/api/products', () =>
          HttpResponse.json({ items: [mockProduct], total: 1 })
        ),
      ],
    },
  },
}

export const WithError: Story = {
  parameters: {
    msw: {
      handlers: [
        http.get('/api/products', () =>
          HttpResponse.json({ message: 'Server error' }, { status: 500 })
        ),
      ],
    },
  },
}
```

Rule: Never hardcode API responses in component code. Always use MSW handlers in stories.

---

## Part 6 — Accessibility stories

Every component must have an `Accessible` story. The `storybook-addon-a11y` addon runs axe automatically on every story — this story exists to verify the component in its accessible default state.

```tsx
export const Accessible: Story = {
  parameters: {
    a11y: { disable: false },
  },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement)
    // Verify the component renders with correct roles
    await expect(canvas.getByRole('article')).toBeInTheDocument()
  },
}
```

---

## Part 7 — Chromatic CI

```yaml
# .github/workflows/chromatic.yml
name: Chromatic
on: push
jobs:
  chromatic:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0  # required for Chromatic baseline comparison
      - uses: pnpm/action-setup@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'pnpm'
      - run: pnpm install --frozen-lockfile
      - name: Run Chromatic
        uses: chromaui/action@latest
        with:
          projectToken: ${{ secrets.CHROMATIC_PROJECT_TOKEN }}
          exitZeroOnChanges: true  # visual changes require manual review, don't block CI
```

`exitZeroOnChanges: true` — visual diffs are surfaced in the Chromatic UI for review. CI never fails on a visual change alone; only on broken interaction tests or build errors.

---

## Part 8 — Scripts

```json
{
  "scripts": {
    "storybook": "storybook dev -p 6006",
    "build-storybook": "storybook build",
    "test-storybook": "test-storybook --url http://localhost:6006"
  }
}
```

Run interaction tests in CI:
```yaml
- name: Build Storybook
  run: pnpm build-storybook
- name: Serve and test
  run: |
    pnpm dlx concurrently -k -s first -n "SB,TEST" \
      "pnpm dlx http-server storybook-static --port 6006 --silent" \
      "pnpm dlx wait-on tcp:6006 && pnpm test-storybook"
```

---

## Anti-patterns
- Stories in a `__stories__` directory — always co-locate with the component
- Testing implementation details (internal state, refs, private methods)
- No `play` function on interactive components
- Hardcoded API responses in component code — use MSW handlers
- Skipping accessibility stories
- Using `vi.fn()` instead of `fn()` from `@storybook/test`

---

## Checklist
- [ ] One `.stories.tsx` per component, in the same folder
- [ ] `tags: ['autodocs']` on meta for automatic docs page
- [ ] Default + all visual variant states covered
- [ ] At least one `play` story per interactive component
- [ ] MSW handler for every story that triggers an API call
- [ ] `Accessible` story on every component
- [ ] `CHROMATIC_PROJECT_TOKEN` set as repository secret
- [ ] Chromatic workflow runs on push
