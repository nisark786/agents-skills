# Data Tables

Use native accessible tables for straightforward displays. For complex tables consider TanStack Table v8 with an existing server data strategy. Preserve accessible project components.

## Stack decision

| Rows | Data source | Approach |
|------|-------------|----------|
| < 100 | Static / client-fetched | Client-side `getSortedRowModel`, `getFilteredRowModel` |
| 100+ | Server | `manualSorting`, `manualPagination`, `manualFiltering` + TanStack Query |

Treat row counts above as examples. Use server operations for partial datasets and access control. Client sorting is appropriate only for a complete, authorized and bounded result.

---

## Part 1 — Column definitions

Define columns in a separate file. Never inline in the table component.

```tsx
// features/products/components/ProductsTable/columns.tsx
import { createColumnHelper } from '@tanstack/react-table'
import type { Product } from '@/features/products/types'

const columnHelper = createColumnHelper<Product>()

export const columns = [
  columnHelper.display({
    id: 'select',
    header: ({ table }) => (
      <input
        type="checkbox"
        checked={table.getIsAllPageRowsSelected()}
        onChange={table.getToggleAllPageRowsSelectedHandler()}
        aria-label="Select all rows"
      />
    ),
    cell: ({ row }) => (
      <input
        type="checkbox"
        checked={row.getIsSelected()}
        onChange={row.getToggleSelectedHandler()}
        aria-label={`Select ${row.original.name}`}
      />
    ),
  }),
  columnHelper.accessor('name', {
    header: 'Name',
    cell: info => info.getValue(),
    enableSorting: true,
  }),
  columnHelper.accessor('price', {
    header: 'Price',
    cell: info => `$${info.getValue().toFixed(2)}`,
    enableSorting: true,
  }),
  columnHelper.accessor('status', {
    header: 'Status',
    cell: info => <StatusBadge status={info.getValue()} />,
    enableSorting: false,
  }),
  columnHelper.display({
    id: 'actions',
    header: 'Actions',
    cell: ({ row }) => <ProductRowActions product={row.original} />,
  }),
]
```

---

## Part 2 — Server-side table component

```tsx
// features/products/components/ProductsTable/ProductsTable.tsx
'use client'
import {
  useReactTable,
  getCoreRowModel,
  flexRender,
  type SortingState,
  type PaginationState,
  type ColumnFiltersState,
  type Table,
} from '@tanstack/react-table'
import { useState } from 'react'
import { useProducts } from '../../hooks/useProducts'
import { columns } from './columns'

export function ProductsTable({ scope }: { scope: string }) {
  const [sorting, setSorting] = useState<SortingState>([])
  const [pagination, setPagination] = useState<PaginationState>({
    pageIndex: 0,
    pageSize: 20,
  })
  const [columnFilters, setColumnFilters] = useState<ColumnFiltersState>([])
  const [rowSelection, setRowSelection] = useState({})

  const { data, isLoading } = useProducts(scope, {
    page: pagination.pageIndex,
    pageSize: pagination.pageSize,
    sortBy: sorting[0]?.id,
    sortDir: sorting[0]?.desc ? 'desc' : 'asc',
    filters: columnFilters,
  })

  const table = useReactTable({
    data: data?.items ?? [],
    columns,
    rowCount: data?.total ?? 0,
    state: { sorting, pagination, columnFilters, rowSelection },
    onSortingChange: setSorting,
    onPaginationChange: setPagination,
    onColumnFiltersChange: setColumnFilters,
    onRowSelectionChange: setRowSelection,
    getCoreRowModel: getCoreRowModel(),
    manualSorting: true,
    manualPagination: true,
    manualFiltering: true,
    getRowId: row => row.id,
  })

  return (
    <div>
      <TableToolbar table={table} />
      <div className="relative overflow-x-auto rounded-md border">
        <table className="w-full text-sm">
          <thead>
            {table.getHeaderGroups().map(headerGroup => (
              <tr key={headerGroup.id} className="border-b bg-muted/50">
                {headerGroup.headers.map(header => (
                  <th
                    key={header.id}
                    className="px-4 py-3 text-left font-medium"
                    aria-sort={
                      header.column.getIsSorted() === 'asc'
                        ? 'ascending'
                        : header.column.getIsSorted() === 'desc'
                          ? 'descending'
                          : undefined
                    }
                  >
                    {header.isPlaceholder ? null : (
                      <button
                        onClick={header.column.getToggleSortingHandler()}
                        disabled={!header.column.getCanSort()}
                        className="flex items-center gap-1"
                      >
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        {header.column.getIsSorted() === 'asc' && ' ↑'}
                        {header.column.getIsSorted() === 'desc' && ' ↓'}
                      </button>
                    )}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {isLoading ? (
              Array.from({ length: pagination.pageSize }).map((_, i) => (
                <tr key={i} className="border-b">
                  {columns.map((_, j) => (
                    <td key={j} className="px-4 py-3">
                      <div className="h-4 w-full animate-pulse rounded bg-muted" />
                    </td>
                  ))}
                </tr>
              ))
            ) : table.getRowModel().rows.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="px-4 py-8 text-center text-muted-foreground"
                >
                  No results.
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map(row => (
                <tr
                  key={row.id}
                  className="border-b hover:bg-muted/50"
                  data-state={row.getIsSelected() ? 'selected' : undefined}
                >
                  {row.getVisibleCells().map(cell => (
                    <td key={cell.id} className="px-4 py-3">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <TablePagination table={table} total={data?.total ?? 0} />
    </div>
  )
}
```

---

## Part 3 — Pagination component

```tsx
function TablePagination({ table, total }: { table: Table<any>; total: number }) {
  return (
    <div className="flex items-center justify-between py-4">
      <p className="text-sm text-muted-foreground">
        {table.getFilteredSelectedRowModel().rows.length} of {total} row(s) selected
      </p>
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted-foreground">
          Page {table.getState().pagination.pageIndex + 1} of {table.getPageCount()}
        </span>
        <Button
          variant="outline"
          size="sm"
          onClick={() => table.previousPage()}
          disabled={!table.getCanPreviousPage()}
        >
          Previous
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => table.nextPage()}
          disabled={!table.getCanNextPage()}
        >
          Next
        </Button>
      </div>
    </div>
  )
}
```

---

## Part 4 — Toolbar with search and bulk actions

```tsx
import type { Product } from '@/features/products/types'
import type { Table } from '@tanstack/react-table'

function TableToolbar({ table }: { table: Table<Product> }) {
  const selectedCount = table.getFilteredSelectedRowModel().rows.length

  return (
    <div className="flex items-center justify-between py-4">
      <input
        placeholder="Search products..."
        value={(table.getColumn('name')?.getFilterValue() as string) ?? ''}
        onChange={e => table.getColumn('name')?.setFilterValue(e.target.value)}
        className="max-w-sm"
        aria-label="Search products"
      />
      {selectedCount > 0 && (
        <div className="flex items-center gap-2">
          <span className="text-sm">{selectedCount} selected</span>
          <Button
            variant="destructive"
            size="sm"
            onClick={() => handleBulkDelete(table)}
          >
            Delete selected
          </Button>
        </div>
      )}
    </div>
  )
}
```

---

## Part 5 — Export to CSV

Distinguish export of the current page from all matching rows. For all matches, authorize on the server and rerun the scoped filter with bounded streaming or a durable job. Recheck access before download. Allowlist columns, enforce row limits and use a CSV serializer with correct quoting for commas, quotes and line breaks. JSON serialization does not encode CSV correctly. Handle spreadsheet formula interpretation for untrusted values, including leading whitespace and control characters. Prefer typed spreadsheet text cells when reliable literal rendering is required. Test the result with the target reader. Audit the operation without logging records.

## Part 6 — TanStack Query hook

```ts
// features/products/hooks/useProducts.ts
import { useQuery } from '@tanstack/react-query'
import { productKeys } from '../api/productKeys'
import { getProducts } from '../api/products.api'
import type { ProductTableParams } from '../types'

export function useProducts(scope: string, params: ProductTableParams) {
  return useQuery({
    queryKey: productKeys.table(scope, params),
    queryFn: () => getProducts(params),
    staleTime: 1000 * 30,
  })
}
```

Use a non-secret visibility scope covering actor, tenant and permission generation. Recreate the table on scope changes to reset row selection. Cancel and remove old private queries. Server authorization remains mandatory on every access. Query keys include the scope and normalized inputs:
```ts
// features/products/api/productKeys.ts
export const productKeys = {
  all: ['products'] as const,
  table: (scope: string, params: ProductTableParams) => ['products', scope, 'table', params] as const,
  detail: (scope: string, id: string) => ['products', scope, 'detail', id] as const,
}
```

---

## Part 7 — Column visibility toggle

```tsx
function ColumnVisibilityToggle({ table }: { table: Table<any> }) {
  return (
    <div className="flex gap-2">
      {table.getAllLeafColumns()
        .filter(col => col.id !== 'select' && col.id !== 'actions')
        .map(column => (
          <label key={column.id} className="flex items-center gap-1 text-sm">
            <input
              type="checkbox"
              checked={column.getIsVisible()}
              onChange={column.getToggleVisibilityHandler()}
            />
            {column.id}
          </label>
        ))}
    </div>
  )
}
```

---

## Anti-patterns

- Replacing an established accessible table library without a demonstrated need
- Sorting only a partial page when the user expects sorting across all results
- **Array index as row ID** — always `getRowId: row => row.id`
- **Missing `aria-sort`** on the actively sorted column
- Retaining previous rows across a permission, account or tenant change
- **Putting column definitions inline** in the component — always a separate `columns.ts` file

---

## Checklist

- [ ] `getRowId` uses a stable unique ID, not array index
- [ ] `manualSorting`, `manualPagination`, `manualFiltering` all `true` for server data
- [ ] No stale private content after switching identity
- [ ] `aria-sort` only on the actively sorted header
- [ ] Loading state uses skeleton rows, not a spinner that replaces the table
- [ ] Row selection checkboxes have `aria-label`
- [ ] Column definitions in a separate file
- [ ] Query key factory includes all params
