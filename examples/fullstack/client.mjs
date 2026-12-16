export function parseError(status, payload) {
  const detail = payload?.error;
  const message = status < 500 && typeof detail?.message === "string"
    ? detail.message : "An unexpected error occurred";
  const fieldErrors = Object.create(null);
  if (status === 422 && typeof detail?.field === "string" && typeof detail.message === "string") {
    fieldErrors[detail.field] = [detail.message];
  }
  return { status, message, code: typeof detail?.code === "string" ? detail.code : undefined,
    requestId: typeof payload?.request_id === "string" ? payload.request_id : undefined, fieldErrors };
}
export async function api(path, token, options = {}) {
  if (!path.startsWith("/api/v1/items") || path.startsWith("//")) throw new Error("Unsupported API route");
  const headers = new Headers(options.headers);
  headers.set("Authorization", "Bearer " + token);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers, redirect: "error" });
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw parseError(response.status, payload);
  return payload;
}
