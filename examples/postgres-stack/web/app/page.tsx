import type { paths } from "./api-types"
export const dynamic = "force-dynamic"
type Items = paths["/api/v1/items"]["get"]["responses"][200]["content"]["application/json"]
export default async function Page() {
  const origin = process.env.API_URL ?? "http://127.0.0.1:8000"
  const response = await fetch(new URL("/api/v1/items",origin), {
    cache:"no-store", redirect:"error",
    headers:{Authorization:"Bearer demo-alice","X-Tenant-ID":"00000000-0000-4000-8000-000000000001"},
    signal: AbortSignal.timeout(5000)
  })
  if (!response.ok) return <main><h1>Items unavailable</h1><p role="alert">Request failed.</p></main>
  const value: unknown = await response.json()
  if (!Array.isArray(value) || !value.every(x => x && typeof x.id==="string" && typeof x.name==="string")) throw new Error("Invalid API response")
  const items: Items = value
  return <main><h1>Local tenant items</h1><p>Demo identity only.</p><ul>{items.map(item=><li key={item.id}>{item.name}</li>)}</ul></main>
}
