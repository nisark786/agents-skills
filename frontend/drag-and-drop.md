# Drag and Drop

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

## Stack
- `@dnd-kit/core` — drag primitives
- `@dnd-kit/sortable` — sortable lists and grids
- `@dnd-kit/utilities` — CSS transform helpers
- Never use react-beautiful-dnd (unmaintained) or HTML5 drag API (poor accessibility)

```bash
pnpm add @dnd-kit/core @dnd-kit/sortable @dnd-kit/utilities
```

---

## Part 1 — Sortable list (most common pattern)

```tsx
// features/tasks/components/TaskList/SortableTaskList.tsx
'use client'
import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from '@dnd-kit/core'
import {
  SortableContext,
  sortableKeyboardCoordinates,
  verticalListSortingStrategy,
  arrayMove,
} from '@dnd-kit/sortable'
import { useState } from 'react'
import { SortableTaskItem } from './SortableTaskItem'
import { reorderTasks } from '../../actions/reorderTasks'

export function SortableTaskList({ initialTasks }: { initialTasks: Task[] }) {
  const [tasks, setTasks] = useState(initialTasks)

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 8 }, // prevent accidental drags
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates, // arrow keys to reorder
    })
  )

  async function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event
    if (!over || active.id === over.id) return

    const oldIndex = tasks.findIndex(t => t.id === active.id)
    const newIndex = tasks.findIndex(t => t.id === over.id)
    const reordered = arrayMove(tasks, oldIndex, newIndex)

    setTasks(reordered) // optimistic update
    await reorderTasks(reordered.map((t, i) => ({ id: t.id, order: i })))
  }

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      onDragEnd={handleDragEnd}
    >
      <SortableContext items={tasks.map(t => t.id)} strategy={verticalListSortingStrategy}>
        <ul aria-label="Task list — drag to reorder, use arrow keys">
          {tasks.map(task => (
            <SortableTaskItem key={task.id} task={task} />
          ))}
        </ul>
      </SortableContext>
    </DndContext>
  )
}
```

---

## Part 2 — Sortable item component

```tsx
// features/tasks/components/TaskList/SortableTaskItem.tsx
'use client'
import { useSortable } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { GripVertical } from 'lucide-react'

export function SortableTaskItem({ task }: { task: Task }) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: task.id })

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  }

  return (
    <li
      ref={setNodeRef}
      style={style}
      className={`flex items-center gap-2 rounded-md border bg-card p-3 ${
        isDragging ? 'opacity-50 shadow-lg z-10' : ''
      }`}
      {...attributes} // aria-* and role attributes from dnd-kit
    >
      {/* Drag handle — separate from item content */}
      <button
        {...listeners}
        className="cursor-grab active:cursor-grabbing p-1 touch-none text-muted-foreground hover:text-foreground"
        aria-label={`Drag to reorder ${task.title}`}
        tabIndex={-1} // keyboard reorder via arrow keys on the li, not this button
      >
        <GripVertical className="h-4 w-4" aria-hidden />
      </button>
      <span>{task.title}</span>
    </li>
  )
}
```

---

## Part 3 — Drag overlay (ghost element while dragging)

Always show a `DragOverlay` — users lose context of what they're dragging without it.

```tsx
// Updated SortableTaskList with DragOverlay
'use client'
import {
  DndContext,
  DragOverlay,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragStartEvent,
} from '@dnd-kit/core'
import { SortableContext, verticalListSortingStrategy, arrayMove } from '@dnd-kit/sortable'
import { useState } from 'react'

export function SortableTaskList({ initialTasks }: { initialTasks: Task[] }) {
  const [tasks, setTasks] = useState(initialTasks)
  const [activeTask, setActiveTask] = useState<Task | null>(null)

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
  )

  function handleDragStart({ active }: DragStartEvent) {
    setActiveTask(tasks.find(t => t.id === active.id) ?? null)
  }

  async function handleDragEnd(event: DragEndEvent) {
    setActiveTask(null)
    const { active, over } = event
    if (!over || active.id === over.id) return

    const oldIndex = tasks.findIndex(t => t.id === active.id)
    const newIndex = tasks.findIndex(t => t.id === over.id)
    const reordered = arrayMove(tasks, oldIndex, newIndex)

    setTasks(reordered)
    await reorderTasks(reordered.map((t, i) => ({ id: t.id, order: i })))
  }

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
      onDragCancel={() => setActiveTask(null)}
    >
      <SortableContext items={tasks.map(t => t.id)} strategy={verticalListSortingStrategy}>
        <ul aria-label="Task list — drag to reorder, use arrow keys">
          {tasks.map(task => (
            <SortableTaskItem key={task.id} task={task} />
          ))}
        </ul>
      </SortableContext>

      {/* Ghost element following cursor — no drag handles inside */}
      <DragOverlay>
        {activeTask && (
          <div className="flex items-center gap-2 rounded-md border bg-card p-3 shadow-xl opacity-90">
            <span>{activeTask.title}</span>
          </div>
        )}
      </DragOverlay>

      {/* Screen reader announcement */}
      <div role="status" aria-live="assertive" className="sr-only">
        {activeTask ? `Dragging ${activeTask.title}` : ''}
      </div>
    </DndContext>
  )
}
```

---

## Part 4 — Kanban board (drag between columns)

```tsx
// features/kanban/components/KanbanBoard.tsx
'use client'
import {
  DndContext,
  DragOverlay,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from '@dnd-kit/core'
import { SortableContext, sortableKeyboardCoordinates, verticalListSortingStrategy, arrayMove } from '@dnd-kit/sortable'
import { useState } from 'react'

type Column = { id: string; title: string; items: KanbanItem[] }

function findColumnByItemId(columns: Column[], itemId: string) {
  return columns.find(col => col.items.some(item => item.id === itemId))
}

function moveItemBetweenColumns(
  columns: Column[],
  itemId: string,
  fromColId: string,
  toColId: string
): Column[] {
  return columns.map(col => {
    if (col.id === fromColId) {
      return { ...col, items: col.items.filter(i => i.id !== itemId) }
    }
    if (col.id === toColId) {
      const item = columns.find(c => c.id === fromColId)?.items.find(i => i.id === itemId)
      return item ? { ...col, items: [...col.items, item] } : col
    }
    return col
  })
}

export function KanbanBoard({ initialColumns }: { initialColumns: Column[] }) {
  const [columns, setColumns] = useState(initialColumns)
  const [activeItem, setActiveItem] = useState<KanbanItem | null>(null)

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 8 },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  )

  function handleDragStart({ active }: DragStartEvent) {
    const col = findColumnByItemId(columns, active.id as string)
    setActiveItem(col?.items.find(i => i.id === active.id) ?? null)
  }

  function handleDragOver({ active, over }: DragOverEvent) {
    if (!over) return
    const activeColId = findColumnByItemId(columns, active.id as string)?.id
    const overColId =
      over.data.current?.sortable?.containerId ??
      findColumnByItemId(columns, over.id as string)?.id

    if (!activeColId || !overColId || activeColId === overColId) return
    setColumns(prev => moveItemBetweenColumns(prev, active.id as string, activeColId, overColId))
  }

  async function handleDragEnd({ active, over }: DragEndEvent) {
    setActiveItem(null)
    if (!over || active.id === over.id) return
    // If over.id matches a column id (dropped onto empty column), handleDragOver already moved it
    await persistKanbanOrder(columns)
  }

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      onDragStart={handleDragStart}
      onDragOver={handleDragOver}
      onDragEnd={handleDragEnd}
      onDragCancel={() => setActiveItem(null)}
    >
      <div className="flex gap-4 overflow-x-auto pb-4">
        {columns.map(column => (
          <div key={column.id} className="w-72 shrink-0">
            <h2 className="mb-2 font-semibold">{column.title}</h2>
            <SortableContext
              id={column.id}
              items={column.items.map(i => i.id)}
              strategy={verticalListSortingStrategy}
            >
              <ul className="min-h-16 space-y-2 rounded-lg bg-muted/50 p-2">
                {column.items.map(item => (
                  <SortableKanbanItem key={item.id} item={item} />
                ))}
              </ul>
            </SortableContext>
          </div>
        ))}
      </div>

      <DragOverlay>
        {activeItem && (
          <div className="rounded-md border bg-card p-3 shadow-xl opacity-90">
            {activeItem.title}
          </div>
        )}
      </DragOverlay>

      <div role="status" aria-live="assertive" className="sr-only">
        {activeItem ? `Dragging ${activeItem.title}` : ''}
      </div>
    </DndContext>
  )
}
```

---

## Part 5 — File drop zone

For OS file drops, use native drag events — dnd-kit handles component-to-component only.

```tsx
// features/files/components/DropZone.tsx
'use client'
import { useState } from 'react'
import { Upload } from 'lucide-react'

type DropZoneProps = {
  onDrop: (files: File[]) => void
  accept?: string
  multiple?: boolean
}

export function DropZone({ onDrop, accept, multiple = false }: DropZoneProps) {
  const [isDragOver, setIsDragOver] = useState(false)

  return (
    <div
      role="region"
      aria-label="File drop zone"
      aria-describedby="drop-instructions"
      onDragOver={e => { e.preventDefault(); setIsDragOver(true) }}
      onDragEnter={e => { e.preventDefault(); setIsDragOver(true) }}
      onDragLeave={e => {
        // Only clear when leaving the zone entirely (not a child)
        if (!e.currentTarget.contains(e.relatedTarget as Node)) setIsDragOver(false)
      }}
      onDrop={e => {
        e.preventDefault()
        setIsDragOver(false)
        onDrop(Array.from(e.dataTransfer.files))
      }}
      className={`rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
        isDragOver ? 'border-primary bg-primary/5' : 'border-muted hover:border-muted-foreground/50'
      }`}
    >
      <Upload className="mx-auto mb-2 h-8 w-8 text-muted-foreground" aria-hidden />
      <p id="drop-instructions" className="text-sm text-muted-foreground">
        Drop files here, or{' '}
        <label className="cursor-pointer text-primary underline hover:no-underline">
          browse
          <input
            type="file"
            className="sr-only"
            accept={accept}
            multiple={multiple}
            onChange={e => onDrop(Array.from(e.target.files ?? []))}
          />
        </label>
      </p>
    </div>
  )
}
```

---

## Part 6 — Keyboard accessibility requirements

dnd-kit's `sortableKeyboardCoordinates` handles:
- `Space` / `Enter` — pick up / drop item
- Arrow keys — move item up/down/left/right
- `Escape` — cancel drag

**Always include both sensors:**

```tsx
const sensors = useSensors(
  useSensor(PointerSensor, {
    activationConstraint: { distance: 8 }, // prevent accidental drags on click
  }),
  useSensor(KeyboardSensor, {
    coordinateGetter: sortableKeyboardCoordinates,
  })
)
```

**Always announce drag state via `aria-live`:**

```tsx
<div role="status" aria-live="assertive" className="sr-only">
  {activeItem ? `Dragging ${activeItem.title}. Use arrow keys to move, Space to drop, Escape to cancel.` : ''}
</div>
```

**Touch support** — `touch-none` on drag handles prevents scroll conflict on mobile:
```tsx
<button {...listeners} className="touch-none cursor-grab">
```

---

## Part 7 — Persist order via Server Action

```ts
// features/tasks/actions/reorderTasks.ts
'use server'
import { requireServerSession } from '@/lib/auth'
import { ok, fail } from '@/lib/action-result'
import { revalidateTag } from 'next/cache'

export async function reorderTasks(
  items: { id: string; order: number }[]
): Promise<ActionResult> {
  const session = await requireServerSession()

  // Verify ownership before updating
  const taskIds = items.map(i => i.id)
  const tasks = await db.task.findMany({
    where: { id: { in: taskIds }, userId: session.user.id },
  })
  if (tasks.length !== items.length) return fail('Unauthorized')

  await db.$transaction(
    items.map(({ id, order }) =>
      db.task.update({ where: { id }, data: { order } })
    )
  )

  revalidateTag('tasks', 'max')
  return ok(undefined)
}
```

---

## Anti-patterns

- **HTML5 drag API** — accessibility is broken, use dnd-kit
- **react-beautiful-dnd** — unmaintained since 2022, use dnd-kit
- **Saving order on `onDragOver`** — fires constantly, save only on `onDragEnd`
- **Missing `KeyboardSensor`** — keyboard users cannot reorder without it
- **Drag handle with `tabIndex={0}`** — arrow key navigation belongs on the list item (`useSortable` attributes), not the handle button
- **No `DragOverlay`** — users lose visual context of the item being dragged
- **No `activationConstraint`** — `PointerSensor` without it triggers on every click
- **`touch-none` missing on handle** — iOS scroll and drag conflict without it

---

## Checklist

- [ ] Both `PointerSensor` (with `distance: 8`) and `KeyboardSensor` configured
- [ ] `DragOverlay` renders ghost element during drag
- [ ] `aria-live="assertive"` region announces drag state to screen readers
- [ ] Drag handle has `touch-none` class
- [ ] Order persisted via Server Action on `onDragEnd` only
- [ ] Server Action verifies ownership before updating order
- [ ] Optimistic `setItems` applied before `await reorderTasks()`
- [ ] `onDragCancel` resets active item and re-fetches if needed
