# Forms & Validation Skill

## Purpose
This skill defines how every form in this application is built, validated, and submitted. The stack is React Hook Form + Zod — always, without exception. Never use `useState` for form fields, never build custom validation logic, never use a different form library.

---

## The Stack and Why

| Tool | Role | Why |
|------|------|-----|
| **React Hook Form** | Form state, registration, submission | Uncontrolled by default — zero re-renders per keystroke |
| **Zod v4** | Schema definition and validation | Type-safe, composable, single source of truth for types |
| **@hookform/resolvers** | Bridge between RHF and Zod | Runs Zod schema on form values |
| **shadcn/ui Form** | Accessible form components | Wires aria attributes, error messages, label associations |

---

## Part 1 — Schema Design

The Zod schema is the most important part of a form. Define it first, before writing any JSX. The schema defines the shape of valid data — the form enforces it.

### Schema file location

```
src/features/<name>/
└── validators.ts     ← all Zod schemas for this feature
```

### Basic schema

```ts
// src/features/users/validators.ts
import { z } from "zod"

export const createUserSchema = z.object({
  name: z
    .string()
    .min(2, "Name must be at least 2 characters")
    .max(50, "Name must be under 50 characters")
    .trim(),
  email: z
    .string()
    .email("Enter a valid email address")
    .toLowerCase(),
  role: z.enum(["admin", "editor", "viewer"], {
    error: "Select a role",
  }),
  age: z
    .number({ error: "Age must be a number" })
    .int("Age must be a whole number")
    .min(18, "Must be at least 18")
    .max(120, "Invalid age"),
})

// Always derive the type — never write it manually
export type CreateUserFormValues = z.infer<typeof createUserSchema>
```

### Cross-field validation (refinements)

```ts
export const changePasswordSchema = z
  .object({
    currentPassword: z.string().min(1, "Current password is required"),
    newPassword: z
      .string()
      .min(8, "Password must be at least 8 characters")
      .regex(/[A-Z]/, "Must contain at least one uppercase letter")
      .regex(/[0-9]/, "Must contain at least one number"),
    confirmPassword: z.string().min(1, "Confirm your password"),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    error: "Passwords do not match",
    path: ["confirmPassword"],  // which field gets the error
  })
  .refine((data) => data.newPassword !== data.currentPassword, {
    error: "New password must be different from current password",
    path: ["newPassword"],
  })

export type ChangePasswordFormValues = z.infer<typeof changePasswordSchema>
```

### Conditional fields

```ts
export const shippingSchema = z
  .object({
    shippingType: z.enum(["standard", "express", "pickup"]),
    addressLine1: z.string().optional(),
    addressLine2: z.string().optional(),
    city: z.string().optional(),
    pickupLocation: z.string().optional(),
  })
  .superRefine((data, ctx) => {
    if (data.shippingType !== "pickup") {
      if (!data.addressLine1) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: "Address is required for delivery",
          path: ["addressLine1"],
        })
      }
      if (!data.city) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: "City is required for delivery",
          path: ["city"],
        })
      }
    }
    if (data.shippingType === "pickup" && !data.pickupLocation) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: "Select a pickup location",
        path: ["pickupLocation"],
      })
    }
  })
```

### Schema composition

```ts
// Build schemas from reusable pieces
const addressSchema = z.object({
  line1: z.string().min(1, "Address is required"),
  line2: z.string().optional(),
  city: z.string().min(1, "City is required"),
  postCode: z.string().regex(/^\d{5}(-\d{4})?$/, "Invalid post code"),
  country: z.string().length(2, "Use 2-letter country code"),
})

const contactSchema = z.object({
  name: z.string().min(2),
  email: z.string().email(),
  phone: z.string().regex(/^\+?[\d\s\-().]{7,}$/, "Invalid phone number").optional(),
})

// Compose into a larger schema
export const checkoutSchema = z.object({
  contact: contactSchema,
  shipping: addressSchema,
  billing: addressSchema.optional(),  // optional block
  useSameAddress: z.boolean().default(true),
})

export type CheckoutFormValues = z.infer<typeof checkoutSchema>
```

### Zod v4 — New APIs

```ts
// Top-level shorthand functions (preferred in Zod v4)
z.email()     // instead of z.string().email()
z.url()       // instead of z.string().url()
z.uuid()      // instead of z.string().uuid()
// Method chaining still works: z.string().min(3).email()

// z.stringbool() — parses "true"/"false"/"1"/"0" to boolean (great for env vars and query params)
const schema = z.object({
  enabled: z.stringbool(),
})

// z.prettifyError() — human-readable error output for debugging
const result = schema.safeParse(data)
if (!result.success) {
  console.error(z.prettifyError(result.error))
}

// Zod Mini — 85% smaller bundle via tree-shakable API
// import { z } from 'zod/mini'
// API is identical — only use when bundle size is a critical concern
```

---

## Part 2 — Basic Form Setup

```tsx
// src/features/users/components/CreateUserForm.tsx
"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"

import { Button } from "@/components/ui/button"
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { useCreateUser } from "@/features/users/api/users.queries"
import { createUserSchema, type CreateUserFormValues } from "@/features/users/validators"

interface CreateUserFormProps {
  onSuccess?: () => void
}

export function CreateUserForm({ onSuccess }: CreateUserFormProps) {
  const { mutate: createUser, isPending } = useCreateUser()

  const form = useForm<CreateUserFormValues>({
    resolver: zodResolver(createUserSchema),
    defaultValues: {
      name: "",
      email: "",
      role: "viewer",
    },
    mode: "onBlur",        // validate on field blur — not on every keystroke
    reValidateMode: "onChange", // re-validate on change once a field has an error
  })

  function handleSubmit(values: CreateUserFormValues) {
    createUser(values, {
      onSuccess: () => {
        form.reset()
        onSuccess?.()
      },
      onError: (error) => {
        // Map server validation errors back to fields
        if (error.fieldErrors.email) {
          form.setError("email", {
            type: "server",
            message: error.fieldErrors.email[0],
          })
        }
        if (error.fieldErrors._form) {
          form.setError("root", {
            type: "server",
            message: error.fieldErrors._form[0],
          })
        }
      },
    })
  }

  return (
    <Form {...form}>
      <form className="space-y-6" onSubmit={form.handleSubmit(handleSubmit)}>

        {/* Root-level error (non-field server error) */}
        {form.formState.errors.root && (
          <p className="rounded-md bg-destructive/10 p-3 text-sm text-destructive" role="alert">
            {form.formState.errors.root.message}
          </p>
        )}

        <FormField
          control={form.control}
          name="name"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Name</FormLabel>
              <FormControl>
                <Input autoComplete="name" placeholder="Jane Smith" {...field} />
              </FormControl>
              <FormDescription>Your full name as it will appear on your profile.</FormDescription>
              <FormMessage />
            </FormItem>
          )}
        />

        <FormField
          control={form.control}
          name="email"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Email</FormLabel>
              <FormControl>
                <Input autoComplete="email" placeholder="jane@example.com" type="email" {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />

        <FormField
          control={form.control}
          name="role"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Role</FormLabel>
              <Select defaultValue={field.value} onValueChange={field.onChange}>
                <FormControl>
                  <SelectTrigger>
                    <SelectValue placeholder="Select a role" />
                  </SelectTrigger>
                </FormControl>
                <SelectContent>
                  <SelectItem value="viewer">Viewer</SelectItem>
                  <SelectItem value="editor">Editor</SelectItem>
                  <SelectItem value="admin">Admin</SelectItem>
                </SelectContent>
              </Select>
              <FormMessage />
            </FormItem>
          )}
        />

        <Button className="w-full" disabled={isPending} type="submit">
          {isPending ? "Creating..." : "Create User"}
        </Button>
      </form>
    </Form>
  )
}
```

---

## Part 3 — Field Patterns

A reference for every common field type.

### Text, Email, Password

```tsx
// Text
<Input autoComplete="name" placeholder="Jane Smith" type="text" {...field} />

// Email
<Input autoComplete="email" placeholder="jane@example.com" type="email" {...field} />

// Password with show/hide toggle
function PasswordInput({ field }: { field: ControllerRenderProps }) {
  const [show, setShow] = useState(false)
  return (
    <div className="relative">
      <Input
        autoComplete="current-password"
        type={show ? "text" : "password"}
        {...field}
      />
      <Button
        aria-label={show ? "Hide password" : "Show password"}
        className="absolute right-2 top-1/2 -translate-y-1/2"
        size="icon"
        type="button"
        variant="ghost"
        onClick={() => setShow((s) => !s)}
      >
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </Button>
    </div>
  )
}
```

### Textarea

```tsx
<Textarea
  className="min-h-32 resize-y"
  maxLength={500}
  placeholder="Describe your project..."
  {...field}
/>
<p className="text-xs text-muted-foreground text-right">
  {field.value?.length ?? 0}/500
</p>
```

### Checkbox

```tsx
<FormField
  control={form.control}
  name="acceptTerms"
  render={({ field }) => (
    <FormItem className="flex flex-row items-start gap-3 space-y-0">
      <FormControl>
        <Checkbox
          checked={field.value}
          onCheckedChange={field.onChange}
        />
      </FormControl>
      <div className="space-y-1 leading-none">
        <FormLabel>Accept terms and conditions</FormLabel>
        <FormDescription>
          You agree to our <a className="underline" href="/terms">Terms of Service</a>.
        </FormDescription>
        <FormMessage />
      </div>
    </FormItem>
  )}
/>
```

### Radio Group

```tsx
<FormField
  control={form.control}
  name="plan"
  render={({ field }) => (
    <FormItem className="space-y-3">
      <FormLabel>Plan</FormLabel>
      <FormControl>
        <RadioGroup
          className="flex flex-col gap-2"
          value={field.value}
          onValueChange={field.onChange}
        >
          {[
            { value: "free", label: "Free", description: "Up to 3 projects" },
            { value: "pro", label: "Pro", description: "Unlimited projects" },
            { value: "enterprise", label: "Enterprise", description: "Custom limits" },
          ].map((plan) => (
            <FormItem className="flex items-center gap-3 space-y-0" key={plan.value}>
              <FormControl>
                <RadioGroupItem value={plan.value} />
              </FormControl>
              <FormLabel className="font-normal">
                <span className="font-medium">{plan.label}</span>
                <span className="ml-2 text-muted-foreground">{plan.description}</span>
              </FormLabel>
            </FormItem>
          ))}
        </RadioGroup>
      </FormControl>
      <FormMessage />
    </FormItem>
  )}
/>
```

### Number input

```tsx
// Zod expects a number; HTML inputs always give strings — coerce at the schema level
const schema = z.object({
  quantity: z.coerce
    .number({ error: "Enter a number" })
    .int("Must be a whole number")
    .min(1, "Minimum 1")
    .max(99, "Maximum 99"),
})

// In the field — use type="number" with min/max for UX, schema enforces correctness
<Input min={1} max={99} step={1} type="number" {...field} />
```

### File input

```tsx
// Zod v4 — built-in z.file() replaces z.custom<FileList>() chains
const uploadSchema = z.object({
  avatar: z
    .file()
    .min(1, { error: "Select a file" })
    .max(5 * 1024 * 1024, { error: "File must be under 5MB" })
    .type(["image/jpeg", "image/png", "image/webp"], { error: "Only JPEG, PNG, or WebP allowed" }),
})

// In the field
<FormField
  control={form.control}
  name="avatar"
  render={({ field: { onChange, value, ...field } }) => (
    <FormItem>
      <FormLabel>Avatar</FormLabel>
      <FormControl>
        <Input
          accept="image/jpeg,image/png,image/webp"
          type="file"
          onChange={(e) => onChange(e.target.files?.[0])}
          {...field}
        />
      </FormControl>
      <FormMessage />
    </FormItem>
  )}
/>
```

### Date input

```tsx
// Use native date input — works everywhere, no library needed for simple cases
const schema = z.object({
  startDate: z
    .string()
    .min(1, "Start date is required")
    .refine((v) => !isNaN(Date.parse(v)), "Invalid date"),
  endDate: z.string().optional(),
})
  .refine(
    (data) => !data.endDate || new Date(data.endDate) >= new Date(data.startDate),
    { error: "End date must be after start date", path: ["endDate"] },
  )

// In the field
<Input min={new Date().toISOString().split("T")[0]} type="date" {...field} />
```

### Combobox / Autocomplete

```tsx
<FormField
  control={form.control}
  name="country"
  render={({ field }) => (
    <FormItem className="flex flex-col">
      <FormLabel>Country</FormLabel>
      <Popover>
        <PopoverTrigger asChild>
          <FormControl>
            <Button
              className="w-full justify-between font-normal"
              role="combobox"
              variant="outline"
            >
              {field.value
                ? countries.find((c) => c.value === field.value)?.label
                : "Select country"}
              <ChevronsUpDown className="ml-2 h-4 w-4 opacity-50" />
            </Button>
          </FormControl>
        </PopoverTrigger>
        <PopoverContent className="w-full p-0">
          <Command>
            <CommandInput placeholder="Search countries..." />
            <CommandList>
              <CommandEmpty>No country found.</CommandEmpty>
              <CommandGroup>
                {countries.map((country) => (
                  <CommandItem
                    key={country.value}
                    value={country.value}
                    onSelect={() => {
                      field.onChange(country.value)
                    }}
                  >
                    <Check
                      className={cn(
                        "mr-2 h-4 w-4",
                        country.value === field.value ? "opacity-100" : "opacity-0",
                      )}
                    />
                    {country.label}
                  </CommandItem>
                ))}
              </CommandGroup>
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
      <FormMessage />
    </FormItem>
  )}
/>
```

---

## Part 4 — Dynamic Field Arrays

```tsx
// src/features/team/components/InviteTeamForm.tsx
import { useFieldArray, useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { z } from "zod"
import { Plus, Trash2 } from "lucide-react"

const inviteTeamSchema = z.object({
  invites: z
    .array(
      z.object({
        email: z.string().email("Invalid email"),
        role: z.enum(["editor", "viewer"]),
      }),
    )
    .min(1, "Add at least one team member")
    .max(10, "Maximum 10 invites at once"),
})

type InviteTeamFormValues = z.infer<typeof inviteTeamSchema>

export function InviteTeamForm() {
  const form = useForm<InviteTeamFormValues>({
    resolver: zodResolver(inviteTeamSchema),
    defaultValues: {
      invites: [{ email: "", role: "viewer" }],
    },
  })

  const { fields, append, remove } = useFieldArray({
    control: form.control,
    name: "invites",
  })

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(handleSubmit)}>
        <div className="space-y-3">
          {fields.map((field, index) => (
            <div className="flex gap-2" key={field.id}>  {/* always use field.id — not index */}
              <FormField
                control={form.control}
                name={`invites.${index}.email`}
                render={({ field }) => (
                  <FormItem className="flex-1">
                    <FormControl>
                      <Input placeholder="colleague@example.com" type="email" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name={`invites.${index}.role`}
                render={({ field }) => (
                  <FormItem>
                    <Select defaultValue={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger className="w-32">
                          <SelectValue />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        <SelectItem value="editor">Editor</SelectItem>
                        <SelectItem value="viewer">Viewer</SelectItem>
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <Button
                aria-label={`Remove invite ${index + 1}`}
                disabled={fields.length === 1}
                size="icon"
                type="button"
                variant="ghost"
                onClick={() => remove(index)}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          ))}
        </div>

        {form.formState.errors.invites?.root && (
          <p className="text-sm text-destructive">{form.formState.errors.invites.root.message}</p>
        )}

        <Button
          className="mt-3"
          disabled={fields.length >= 10}
          type="button"
          variant="outline"
          onClick={() => append({ email: "", role: "viewer" })}
        >
          <Plus className="mr-2 h-4 w-4" />
          Add another
        </Button>

        <Button className="mt-4 w-full" type="submit">
          Send invites
        </Button>
      </form>
    </Form>
  )
}
```

---

## Part 5 — Multi-Step Forms

```tsx
// src/features/onboarding/components/OnboardingForm.tsx
"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

// Each step has its own schema
const step1Schema = z.object({
  name: z.string().min(2, "Name is required"),
  email: z.string().email("Invalid email"),
})

const step2Schema = z.object({
  company: z.string().min(1, "Company name is required"),
  role: z.string().min(1, "Job role is required"),
  teamSize: z.enum(["1", "2-10", "11-50", "51-200", "200+"]),
})

const step3Schema = z.object({
  plan: z.enum(["free", "pro", "enterprise"]),
  billingCycle: z.enum(["monthly", "annual"]),
})

// Combined schema for final submission
const onboardingSchema = step1Schema.merge(step2Schema).merge(step3Schema)
type OnboardingFormValues = z.infer<typeof onboardingSchema>

const STEPS = [
  { id: 1, title: "Account", schema: step1Schema },
  { id: 2, title: "Company", schema: step2Schema },
  { id: 3, title: "Plan", schema: step3Schema },
]

export function OnboardingForm() {
  const [currentStep, setCurrentStep] = useState(0)
  const step = STEPS[currentStep]!

  const form = useForm<OnboardingFormValues>({
    resolver: zodResolver(onboardingSchema),
    defaultValues: {
      name: "", email: "", company: "", role: "",
      teamSize: "1", plan: "free", billingCycle: "monthly",
    },
    mode: "onBlur",
  })

  async function handleNext() {
    // Validate only the current step's fields
    const stepFields = Object.keys(step.schema.shape) as (keyof OnboardingFormValues)[]
    const isValid = await form.trigger(stepFields)
    if (isValid) setCurrentStep((s) => s + 1)
  }

  function handleBack() {
    setCurrentStep((s) => s - 1)
  }

  function handleSubmit(values: OnboardingFormValues) {
    // All steps valid — submit the full form
    submitOnboarding(values)
  }

  const isLastStep = currentStep === STEPS.length - 1

  return (
    <div>
      {/* Step indicator */}
      <nav aria-label="Onboarding steps">
        <ol className="flex gap-4">
          {STEPS.map((s, i) => (
            <li
              key={s.id}
              className={cn(
                "flex items-center gap-2 text-sm",
                i < currentStep && "text-primary",
                i === currentStep && "font-medium text-primary",
                i > currentStep && "text-muted-foreground",
              )}
              aria-current={i === currentStep ? "step" : undefined}
            >
              <span className={cn(
                "flex h-6 w-6 items-center justify-center rounded-full border text-xs",
                i <= currentStep && "border-primary bg-primary text-primary-foreground",
              )}>
                {i < currentStep ? <Check className="h-3 w-3" /> : s.id}
              </span>
              {s.title}
            </li>
          ))}
        </ol>
      </nav>

      <Form {...form}>
        <form onSubmit={form.handleSubmit(handleSubmit)}>
          {/* Render fields for the current step only */}
          {currentStep === 0 && <Step1Fields form={form} />}
          {currentStep === 1 && <Step2Fields form={form} />}
          {currentStep === 2 && <Step3Fields form={form} />}

          <div className="mt-6 flex justify-between">
            {currentStep > 0 && (
              <Button type="button" variant="outline" onClick={handleBack}>
                Back
              </Button>
            )}
            {isLastStep ? (
              <Button disabled={form.formState.isSubmitting} type="submit">
                {form.formState.isSubmitting ? "Setting up..." : "Get started"}
              </Button>
            ) : (
              <Button type="button" onClick={handleNext}>
                Continue
              </Button>
            )}
          </div>
        </form>
      </Form>
    </div>
  )
}
```

---

## Part 6 — Async Validation

```ts
// Validate uniqueness against the server
const registerSchema = z.object({
  username: z
    .string()
    .min(3, "At least 3 characters")
    .max(20, "At most 20 characters")
    .regex(/^[a-zA-Z0-9_]+$/, "Letters, numbers, and underscores only"),
  email: z.string().email("Invalid email"),
})

// Async validation runs in the form's validate function, not in Zod
// Use setError after blur to check server-side uniqueness

function RegistrationForm() {
  const form = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
    mode: "onBlur",
  })

  async function validateUsername(username: string) {
    const errors = form.formState.errors.username
    if (errors) return  // Zod already found an error — don't hit the server

    try {
      const { available } = await checkUsernameAvailability(username)
      if (!available) {
        form.setError("username", {
          type: "server",
          message: "This username is already taken",
        })
      }
    } catch {
      // Network error — do not block the user
    }
  }

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(handleSubmit)}>
        <FormField
          control={form.control}
          name="username"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Username</FormLabel>
              <FormControl>
                <Input
                  {...field}
                  onBlur={(e) => {
                    field.onBlur()  // call RHF's blur handler first
                    validateUsername(e.target.value)
                  }}
                />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
      </form>
    </Form>
  )
}
```

---

## Part 7 — Form Performance

React Hook Form is uncontrolled by default — inputs do not re-render on every keystroke. Preserve this behaviour.

### watch vs getValues

```tsx
// WRONG — watch() subscribes the component to re-render on every change to that field
const name = form.watch("name")  // re-renders on every keystroke

// RIGHT — getValues() reads the current value without subscribing
function handleSomething() {
  const name = form.getValues("name")  // no re-render
}

// USE watch() only when the UI must react to live field changes
// (e.g., showing a preview, conditional rendering based on another field's value)
const shippingType = form.watch("shippingType")

return (
  <>
    <ShippingTypeField />
    {shippingType !== "pickup" && <AddressFields />}
  </>
)
```

### Isolate re-renders with Controller

```tsx
// When one field's change should not re-render others —
// wrap each field in its own Controller so only that field re-renders

import { Controller } from "react-hook-form"

<Controller
  control={form.control}
  name="plan"
  render={({ field }) => (
    <PlanPicker value={field.value} onChange={field.onChange} />
  )}
/>
```

### Avoid expensive components in forms

```tsx
// WRONG — RichTextEditor re-renders on every form state change
<FormField
  control={form.control}
  name="description"
  render={({ field }) => (
    <RichTextEditor {...field} />  // entire editor re-renders when any other field changes
  )}
/>

// RIGHT — memoize stable components in forms
const MemoizedEditor = React.memo(RichTextEditor)

<FormField
  control={form.control}
  name="description"
  render={({ field }) => (
    <MemoizedEditor {...field} />
  )}
/>
```

---

## Part 8 — Form State Patterns

```tsx
const {
  formState: {
    errors,          // validation errors per field
    isSubmitting,    // true during handleSubmit execution
    isSubmitSuccessful, // true after successful submit
    isDirty,         // true if any field has been changed
    dirtyFields,     // object: which fields are dirty
    touchedFields,   // object: which fields have been blurred
    isValid,         // true if no errors (use with mode: "onChange")
  }
} = form

// Confirm before closing if form has unsaved changes
useEffect(() => {
  const handleBeforeUnload = (e: BeforeUnloadEvent) => {
    if (isDirty) {
      e.preventDefault()
    }
  }
  window.addEventListener("beforeunload", handleBeforeUnload)
  return () => window.removeEventListener("beforeunload", handleBeforeUnload)
}, [isDirty])

// Reset to new default values (e.g., after loading data)
useEffect(() => {
  if (userData) {
    form.reset({
      name: userData.name,
      email: userData.email,
      role: userData.role,
    })
  }
}, [userData, form])

// Reset to original defaults
<Button
  disabled={!isDirty}
  type="button"
  variant="outline"
  onClick={() => form.reset()}
>
  Discard changes
</Button>
```

---

## Part 9 — Edit Forms (Pre-populated Data)

```tsx
// src/features/users/components/EditUserForm.tsx
"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useEffect } from "react"
import { useForm } from "react-hook-form"

import { useUpdateUser } from "@/features/users/api/users.queries"
import { useUser } from "@/features/users/api/users.queries"
import { updateUserSchema, type UpdateUserFormValues } from "@/features/users/validators"
import type { User } from "@/features/users/types"

interface EditUserFormProps {
  userId: string
  onSuccess?: () => void
}

export function EditUserForm({ userId, onSuccess }: EditUserFormProps) {
  const { data: user, isLoading } = useUser(userId)
  const { mutate: updateUser, isPending } = useUpdateUser()

  const form = useForm<UpdateUserFormValues>({
    resolver: zodResolver(updateUserSchema),
    defaultValues: {
      name: "",
      email: "",
      role: "viewer",
    },
  })

  // Populate form when data loads — reset() sets defaultValues for dirty tracking
  useEffect(() => {
    if (user) {
      form.reset({
        name: user.name,
        email: user.email,
        role: user.role,
      })
    }
  }, [user, form])

  if (isLoading) return <FormSkeleton />

  function handleSubmit(values: UpdateUserFormValues) {
    updateUser(
      { id: userId, payload: values },
      {
        onSuccess: () => {
          form.reset(values)  // reset with submitted values — clears dirty state
          onSuccess?.()
        },
      },
    )
  }

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(handleSubmit)}>
        {/* fields */}
        <div className="flex justify-end gap-2">
          <Button
            disabled={!form.formState.isDirty}
            type="button"
            variant="outline"
            onClick={() => form.reset()}
          >
            Discard
          </Button>
          <Button disabled={isPending || !form.formState.isDirty} type="submit">
            {isPending ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </Form>
  )
}
```

---

## Part 10 — Accessibility Requirements

Every form field must meet these requirements:

```tsx
// Every field has an associated label (via FormLabel + htmlFor wired by shadcn Form)
// Never skip FormLabel — use sr-only if visually hidden

// Required fields
<FormLabel>
  Email <span aria-hidden="true" className="text-destructive">*</span>
</FormLabel>

// Error messages linked to their field
// shadcn FormMessage handles this via aria-describedby automatically

// Fieldset for grouped fields (checkboxes, radios)
<fieldset>
  <legend className="text-sm font-medium">Notification preferences</legend>
  {/* checkboxes */}
</fieldset>

// Live validation feedback announced to screen readers
// shadcn FormMessage uses role="alert" on error — do not override this

// Autocomplete attributes on every standard field
<Input autoComplete="given-name" name="firstName" />
<Input autoComplete="family-name" name="lastName" />
<Input autoComplete="email" name="email" type="email" />
<Input autoComplete="current-password" name="password" type="password" />
<Input autoComplete="new-password" name="newPassword" type="password" />
<Input autoComplete="tel" name="phone" type="tel" />
<Input autoComplete="street-address" name="address" />
<Input autoComplete="postal-code" name="postCode" />

// Focus the first error after failed submission
useEffect(() => {
  const firstError = Object.keys(form.formState.errors)[0]
  if (firstError) {
    form.setFocus(firstError as keyof FormValues)
  }
}, [form.formState.submitCount])
```

---

## Anti-Patterns

### Never use useState for form fields
```tsx
// WRONG — re-renders on every keystroke, no validation integration
const [email, setEmail] = useState("")
const [password, setPassword] = useState("")

// RIGHT — React Hook Form, uncontrolled
const form = useForm({ resolver: zodResolver(schema) })
```

### Never define the schema inside the component
```tsx
// WRONG — new schema object created on every render
function MyForm() {
  const schema = z.object({ name: z.string() })  // recreated every render
  const form = useForm({ resolver: zodResolver(schema) })
}

// RIGHT — schema defined outside the component, in validators.ts
// MyForm.tsx
import { mySchema } from "./validators"
const form = useForm({ resolver: zodResolver(mySchema) })
```

### Never use watch() for values only needed in event handlers
```tsx
// WRONG — subscribes the component to re-render on every change
const email = form.watch("email")
function handleSomething() { sendEmail(email) }

// RIGHT — read on demand, no subscription
function handleSomething() {
  const email = form.getValues("email")
  sendEmail(email)
}
```

### Never duplicate Zod type as a TypeScript interface
```tsx
// WRONG — duplicate definition that can drift
interface CreateUserFormValues {
  name: string
  email: string
  role: "admin" | "editor" | "viewer"
}

// RIGHT — single source of truth
export type CreateUserFormValues = z.infer<typeof createUserSchema>
```

### Never ignore server validation errors
```tsx
// WRONG — mutation error goes nowhere
mutate(values, { onError: (error) => console.error(error) })

// RIGHT — map server errors back to fields
mutate(values, {
  onError: (error) => {
    Object.entries(error.fieldErrors).forEach(([field, messages]) => {
      form.setError(field as keyof FormValues, {
        type: "server",
        message: messages[0],
      })
    })
  },
})
```

### Never disable the submit button based on isValid alone
```tsx
// WRONG — disabled before the user has touched anything (bad UX)
<Button disabled={!form.formState.isValid}>Submit</Button>

// RIGHT — only disable during active submission
<Button disabled={form.formState.isSubmitting}>
  {form.formState.isSubmitting ? "Saving..." : "Save"}
</Button>

// For edit forms — also check isDirty
<Button disabled={isPending || !form.formState.isDirty}>Save changes</Button>
```

---

## Forms & Validation Checklist

Before marking any form complete, verify:

**Schema:**
- [ ] Schema defined in `validators.ts`, outside the component
- [ ] Type derived with `z.infer<typeof schema>` — not written manually
- [ ] Cross-field validation uses `.refine()` or `.superRefine()` with explicit `path`
- [ ] Number fields use `z.coerce.number()` — HTML inputs always return strings
- [ ] File fields validate type and size in Zod

**Form setup:**
- [ ] `mode: "onBlur"` and `reValidateMode: "onChange"` configured
- [ ] `defaultValues` set for every field — no undefined defaults
- [ ] `form.reset(values)` called after successful edit — clears dirty state

**Fields:**
- [ ] Every field has `FormLabel` (or `className="sr-only"` if visually hidden)
- [ ] Every standard field has correct `autoComplete` attribute
- [ ] Password fields have show/hide toggle
- [ ] `useFieldArray` uses `field.id` as key — never index

**Submission:**
- [ ] Submit button shows loading state and is disabled during `isPending`
- [ ] Server errors mapped back to fields via `form.setError`
- [ ] Root-level server errors shown via `form.formState.errors.root`
- [ ] Form reset after successful creation

**Performance:**
- [ ] `watch()` only used where live re-render is needed — `getValues()` elsewhere
- [ ] Heavy components in forms wrapped in `React.memo`

**Accessibility:**
- [ ] Required fields marked visually and with schema (`.min(1)`)
- [ ] `fieldset` + `legend` used for grouped checkboxes/radios
- [ ] First error field focused after failed submission via `form.setFocus`
